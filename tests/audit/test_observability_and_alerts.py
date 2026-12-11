# tests/audit/test_observability_and_alerts.py
# Wave 17 Permanent Gate: Structured JSON Logs, PII Masking, Real /ready Probes & Alerting
# Architectural Standards: Strictly <= 220 lines per file

import json
import logging
import os
import tempfile
import psycopg2
from flask import jsonify
import db_client
from app import create_app
from services.observability import (
    clear_log_context, configure_structured_logging, emit_critical_alert,
    register_alert_sink, register_readiness_probe, reset_alert_state,
    set_log_context, unregister_alert_sink, unregister_readiness_probe,
)
from services.security.token_auth import generate_auth_token


def _detach_temp_log_handlers(loggers, log_file: str):
    for lg in loggers:
        keep = []
        for h in list(lg.handlers):
            if getattr(h, "_erp_log_file", None) == log_file:
                try:
                    h.flush()
                    h.close()
                except Exception:
                    pass
            else:
                keep.append(h)
        lg.handlers = keep


def run_obs1_structured_logs_tracing_and_pii_masking():
    """OBS1: Verifies JSON logs (400/401/403/500 + DB/Queue faults), trace/user/tenant & PII redaction."""
    admin_tok = generate_auth_token({"id": "USR-000001", "username": "admin", "role": "admin", "tenant_id": "TENANT-01"})
    entry_tok = generate_auth_token({"id": "USR-000004", "username": "cashier", "role": "data_entry", "tenant_id": "TENANT-01"})
    secret_dsn = "postgresql://postgres:Sup3rS3cr3tPass@db.internal:5432/prod_erp"
    secret_pwd, secret_tok = "MyUltraSecretPass99!", "tok_live_secret_abcdef123456"
    secret_card, secret_phone = "4532015112830366", "+967777987654"

    flask_app = create_app()
    flask_app.config["PROPAGATE_EXCEPTIONS"] = False

    @flask_app.route("/api/v1/obs-test/bad-request", methods=["POST"])
    def _obs_bad_req():
        return jsonify({"success": False, "error": "Invalid invoice payload"}), 400

    @flask_app.route("/api/v1/obs-test/crash-500", methods=["GET"])
    def _obs_crash_500():
        raise RuntimeError(
            f"DB fail {secret_dsn} password={secret_pwd} Bearer {secret_tok} "
            f"card_number={secret_card} phone={secret_phone}"
        )

    captured_alerts = []
    sink = captured_alerts.append
    reset_alert_state()
    register_alert_sink(sink)
    watched = [flask_app.logger, *(logging.getLogger(n) for n in ("erp.http", "erp.observability", "erp.alerts", "db_client"))]

    with tempfile.TemporaryDirectory() as tmpdir:
        log_file = os.path.join(tmpdir, "erp_obs_test.jsonl")
        configure_structured_logging(flask_app, log_file=log_file)
        try:
            client = flask_app.test_client()
            r401 = client.get("/api/v1/accounting/periods", headers={"X-Request-ID": "obs-trace-401"})
            assert r401.status_code == 401 and r401.headers.get("X-Request-ID") == "obs-trace-401"

            r403 = client.get("/api/accounting/periods", headers={"Authorization": f"Bearer {entry_tok}", "X-Request-ID": "obs-trace-403"})
            assert r403.status_code == 403 and r403.headers.get("X-Request-ID") == "obs-trace-403"

            r400 = client.post("/api/v1/obs-test/bad-request", json={"amount": -5}, headers={"Authorization": f"Bearer {admin_tok}", "X-Request-ID": "obs-trace-400"})
            assert r400.status_code == 400 and r400.headers.get("X-Request-ID") == "obs-trace-400"

            r500 = client.get("/api/v1/obs-test/crash-500", headers={"Authorization": f"Bearer {admin_tok}", "X-Request-ID": "obs-trace-500"})
            assert r500.status_code == 500
            body500 = r500.get_data(as_text=True)
            assert (r500.get_json() or {}).get("trace_id") == "obs-trace-500"
            for leaked in (secret_pwd, secret_tok, secret_card, secret_phone, "Sup3rS3cr3tPass", "Traceback"):
                assert leaked not in body500, f"500 response leaked secret: {leaked}"

            set_log_context(trace_id="obs-queue-fail", tenant_id="TENANT-01", user_id="worker-nlp")
            logging.getLogger("db_client").error("Simulated DB drop on %s token=%s", secret_dsn, admin_tok)
            logging.getLogger("erp.observability").error(
                "Simulated queue job failure password=%s card=%s", secret_pwd, secret_card,
                extra={"event": "queue_job_failed", "error_reason": "poison_event"},
            )
            clear_log_context()

            _detach_temp_log_handlers(watched, log_file)
            raw_log = open(log_file, "r", encoding="utf-8").read()
            records = [json.loads(line) for line in raw_log.splitlines() if line.strip()]
            assert len(records) >= 6, f"Expected >=6 JSON log lines, got {len(records)}"

            by_trace = {}
            for rec in records:
                if rec.get("trace_id"):
                    by_trace.setdefault(rec["trace_id"], []).append(rec)

            assert any(r.get("status_code") == 401 and r.get("error_reason") for r in by_trace.get("obs-trace-401", []))
            assert any(r.get("status_code") == 403 and r.get("user_id") == "USR-000004" and r.get("tenant_id") == "TENANT-01" for r in by_trace.get("obs-trace-403", []))
            assert any(r.get("status_code") == 400 and r.get("user_id") == "USR-000001" and r.get("error_reason") for r in by_trace.get("obs-trace-400", []))
            assert any(r.get("stack_trace") and r.get("user_id") == "USR-000001" and r.get("tenant_id") == "TENANT-01" for r in by_trace.get("obs-trace-500", []))
            assert any(r.get("event") == "queue_job_failed" and r.get("tenant_id") == "TENANT-01" for r in by_trace.get("obs-queue-fail", []))

            for secret in (secret_pwd, secret_tok, secret_card, secret_phone, "Sup3rS3cr3tPass", admin_tok, entry_tok):
                assert secret not in raw_log, f"PII/Secret leaked into log file: {secret[:12]}"
            assert "[REDACTED" in raw_log and "[REDACTED_DSN]" in raw_log and "[REDACTED_CARD]" in raw_log
            assert any(a.get("category") in ("UNHANDLED_HTTP_500", "UNHANDLED_EXCEPTION") for a in captured_alerts)
        finally:
            _detach_temp_log_handlers(watched, log_file)
            unregister_alert_sink(sink)
            clear_log_context()
            reset_alert_state()

    return "json_logs=400/401/403/500+db+queue=OK, trace_user_tenant=100%, pii_secret_masking=100%"


def run_obs2_readiness_probes_and_critical_alerts():
    """OBS2: Verifies real /health & /ready (200 healthy, 503 on DB/queue failure) & throttled alerts."""
    flask_app = create_app()
    client = flask_app.test_client()
    alerts_seen = []
    sink = alerts_seen.append
    reset_alert_state()
    register_alert_sink(sink)
    orig_get_conn = db_client.get_db_connection
    try:
        rh = client.get("/api/v1/health")
        assert rh.status_code == 200 and (rh.get_json() or {}).get("status") == "ok"

        rr_ok = client.get("/api/v1/ready", headers={"X-Request-ID": "obs-ready-ok"})
        assert rr_ok.status_code == 200, f"Expected 200 from live /api/v1/ready, got {rr_ok.status_code}"
        j_ok = rr_ok.get_json() or {}
        assert j_ok.get("ready") is True and j_ok["checks"]["database"]["ok"] is True
        assert j_ok.get("trace_id") == "obs-ready-ok"

        def _broken_db_conn(*args, **kwargs):
            raise psycopg2.OperationalError("connection failed postgresql://admin:DbDownSecret88@10.0.0.5:5432/erp")

        db_client.get_db_connection = _broken_db_conn
        rr_db_fail = client.get("/api/v1/ready", headers={"X-Request-ID": "obs-ready-db503"})
        assert rr_db_fail.status_code == 503, f"Expected 503 on DB outage, got {rr_db_fail.status_code}"
        j_fail = rr_db_fail.get_json() or {}
        assert j_fail.get("ready") is False and j_fail["checks"]["database"]["ok"] is False
        assert "DbDownSecret88" not in rr_db_fail.get_data(as_text=True)
        assert any(a.get("category") == "READINESS_FAILURE" for a in alerts_seen)
        db_client.get_db_connection = orig_get_conn

        register_readiness_probe("background_queue", lambda: {"ok": False, "error": "worker_dead"})
        rr_q_fail = client.get("/ready")
        assert rr_q_fail.status_code == 503
        j_q = rr_q_fail.get_json() or {}
        assert j_q["checks"]["database"]["ok"] is True and j_q["checks"]["background_queue"]["ok"] is False
        unregister_readiness_probe("background_queue")
        assert client.get("/ready").status_code == 200

        a1 = emit_critical_alert(
            "BACKUP_JOB_FAILED", "Backup failed password=BackupPass42 card=4532015112830366",
            tenant_id="TENANT-01", fingerprint="backup:TENANT-01", throttle_seconds=60,
            details={"dsn": "postgresql://u:SecretBackup@host/db"},
        )
        a2 = emit_critical_alert(
            "BACKUP_JOB_FAILED", "Backup failed password=BackupPass42 card=4532015112830366",
            tenant_id="TENANT-01", fingerprint="backup:TENANT-01", throttle_seconds=60,
        )
        assert a1["dispatched"] is True and a1["throttled"] is False
        assert a2["dispatched"] is False and a2["throttled"] is True and a2["suppressed_count"] == 1
        a1_json = json.dumps(a1["alert"], ensure_ascii=False)
        for sec in ("BackupPass42", "4532015112830366", "SecretBackup"):
            assert sec not in a1_json, f"Alert payload leaked secret: {sec}"
    finally:
        db_client.get_db_connection = orig_get_conn
        unregister_readiness_probe("background_queue")
        unregister_alert_sink(sink)
        reset_alert_state()

    return "ready_live=200, db_outage=503, queue_outage=503, alert_dedup+masking=PASS"
