# tests/audit/test_disaster_recovery_drill.py
# Wave 14 Permanent Disaster Recovery & Forced-Kill Resilience Drill (DR1 - #38/38)
# Part 1: Full Multi-Schema + Media Backup, Tamper Rejection, Isolated Wipe & Atomic Restore (100% SHA-256 + RTO/RPO)
# Part 2: Real OS SIGKILL + pg_terminate_backend Mid-Transaction Drop + Idempotency Stale-Lock TTL Recovery
# Architectural Standards: Strictly <= 220 lines per file

import datetime
import hashlib
import json
import os
import shutil
import tempfile
import time
import uuid
from decimal import Decimal
from unittest.mock import patch
import psycopg2
import db_client
from app import app as erp_app
from scripts.backup_erp_daily import run_erp_backup
from services.pg.pg_backup_service import verify_and_restore_backup
from services.security.jwt_keys import get_jwks_document
from tests.audit.test_disaster_recovery_helpers import (
    DR_TID,
    compute_tenant_fingerprint,
    provision_dr_tenant,
    seed_dr_workload,
    spawn_crash_worker,
    wipe_dr_tenant,
)
from tests.audit.test_multitenancy_pentest_helpers import (
    PNG_1X1,
    assert_no_pentest_leftovers,
    load_satellite_test_client,
)


def _assert_trial_balance_zero_diff(tid: str):
    with db_client.get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(debit_base), 0) AS dr, COALESCE(SUM(credit_base), 0) AS cr "
            "FROM public.journal_entry_lines;"
        )
        row = cur.fetchone()
        cnt = int(row["cnt"])
        dr, cr = Decimal(str(row["dr"])), Decimal(str(row["cr"]))
        assert cnt >= 4, f"Expected >=4 journal lines for DR tenant, got {cnt}"
        assert dr > Decimal("0") and dr == cr, f"Trial balance unbalanced after restore: dr={dr} cr={cr}"
        return dr


def _verify_tampered_archive_rejected(zip_path: str, bdir: str, tid: str):
    tampered_name = "LP_ERP_Backup_TAMPERED_1BYTE.zip"
    tampered_path = os.path.join(bdir, tid, tampered_name)
    raw = bytearray(open(zip_path, "rb").read())
    mid = len(raw) // 2
    raw[mid] ^= 0xFF
    with open(tampered_path, "wb") as fh:
        fh.write(raw)
    shutil.copy2(zip_path + ".sha256", tampered_path + ".sha256")
    bad_res = verify_and_restore_backup({"file_name": tampered_name, "execute": True}, tenant_id=tid, backup_dir=bdir)
    assert bad_res.get("success") is False and not bad_res.get("restored"), f"Tampered archive was accepted: {bad_res}"
    os.remove(tampered_path)
    os.remove(tampered_path + ".sha256")


def _run_part1_backup_and_isolated_restore(erp_client, studio_client, mkt_client, ctx: dict, seeded: dict, tmp_dir: str):
    tid, hdrs, auth = ctx["tid"], ctx["headers"], ctx["auth"]
    bdir = os.path.join(tmp_dir, "backups")
    pre_dr = _assert_trial_balance_zero_diff(tid)
    pre_fp = compute_tenant_fingerprint(tid)
    assert pre_fp["media_count"] >= 2, f"Expected >=2 media files in DR tenant, got {pre_fp}"

    last_write_utc = datetime.datetime.now(datetime.timezone.utc)
    bk = run_erp_backup(backup_dir=bdir, max_keep=5, tenant_id=tid)
    assert bk["success"] and bk["media_count"] == pre_fp["media_count"]
    bname = os.path.basename(bk["zip_path"])

    # RPO: time gap between last committed business write and signed backup completion
    rpo_secs = max(0.0, round((datetime.datetime.now(datetime.timezone.utc) - last_write_utc).total_seconds(), 3))

    # Reject 1-byte corrupted archive before touching DB/disk
    _verify_tampered_archive_rejected(bk["zip_path"], bdir, tid)

    # Catastrophic wipe of isolated tenant DB + storage files
    wipe_dr_tenant(tid)
    wiped_fp = compute_tenant_fingerprint(tid)
    assert wiped_fp["total_rows"] == 0 and wiped_fp["media_count"] == 0, f"Tenant not wiped cleanly: {wiped_fp}"

    # Full atomic restore + RTO measurement
    restored = verify_and_restore_backup({"file_name": bname, "execute": True}, tenant_id=tid, backup_dir=bdir)
    assert restored.get("success") is True and restored.get("restored") is True, f"Restore failed: {restored}"
    rto_secs = float(restored["rto_seconds"])

    # 100% SHA-256 fingerprint match across all 3 schemas + media
    post_fp = compute_tenant_fingerprint(tid)
    assert post_fp["db_sha256"] == pre_fp["db_sha256"], f"DB SHA-256 mismatch! pre={pre_fp['table_counts']} post={post_fp['table_counts']}"
    assert post_fp["media_sha256"] == pre_fp["media_sha256"], "Media SHA-256 mismatch after restore!"
    assert post_fp["total_rows"] == pre_fp["total_rows"] and post_fp["media_count"] == pre_fp["media_count"]
    post_dr = _assert_trial_balance_zero_diff(tid)
    assert post_dr == pre_dr, f"Trial balance sum drifted: pre={pre_dr} post={post_dr}"

    # Live application endpoints verification (Arabic UTF-8, rawMm=640, PNG bytes, webhooks)
    r_custs = erp_client.get("/api/customers", headers=hdrs)
    assert r_custs.status_code == 200 and any("أميرة التعافي الملكي" in str(c.get("name") or "") for c in (r_custs.get_json().get("customers") or []))
    r_ords = erp_client.get("/api/orders", headers=hdrs)
    assert r_ords.status_code == 200 and len(r_ords.get_json().get("orders") or r_ords.get_json().get("data") or []) >= 1
    r_inv = erp_client.get("/api/inventory", headers=hdrs)
    assert r_inv.status_code == 200 and len(r_inv.get_json().get("inventory") or r_inv.get_json().get("data") or []) >= 1
    r_st = studio_client.get(f"/api/v1/studio/{seeded['order_id']}", headers=hdrs)
    assert r_st.status_code == 200, r_st.get_data(as_text=True)
    st_row = r_st.get_json().get("data") or r_st.get_json().get("session") or {}
    assert st_row["measurements_data"][0]["rawMm"] == 640 and st_row["measurements_data"][0]["nameAr"] == "محيط الصدر"
    r_img = studio_client.get(seeded["studio_media_url"], headers=auth)
    assert r_img.status_code == 200 and r_img.get_data() == PNG_1X1
    r_mkt = mkt_client.get("/api/v1/marketing/webhooks", headers=hdrs)
    assert r_mkt.status_code == 200 and len(r_mkt.get_json().get("data") or []) >= 1
    return rto_secs, rpo_secs, restored["restored_rows"], restored["restored_media"]


def _run_part2_forced_kill_and_stale_lock_recovery(erp_client, ctx: dict, today: str, tmp_dir: str):
    tid, hdrs = ctx["tid"], ctx["headers"]
    idem_key = f"dr-kill-{uuid.uuid4().hex[:10]}"
    payload = {"category": "تعافي بعد القتل القسري", "subtotal_amount": 850, "date": today}
    body_str = json.dumps(payload, separators=(",", ":"))
    req_hash = hashlib.sha256(f"POST:/api/expenses:{body_str}".encode("utf-8")).hexdigest()
    ghost_cid_1 = f"CUST-GHOST-KILL-{uuid.uuid4().hex[:6]}"
    ghost_cid_2 = f"CUST-GHOST-TERM-{uuid.uuid4().hex[:6]}"
    ready_file = os.path.join(tmp_dir, "worker_ready.json")

    # 1. Real OS SIGKILL mid-transaction + locked idempotency key
    proc, killed_pid = spawn_crash_worker(tid, idem_key, "/api/expenses", req_hash, ghost_cid_1, ready_file)
    proc.kill()
    proc.wait(timeout=10)

    # 2. Forced PostgreSQL backend termination (pg_terminate_backend) mid-transaction
    dsn, _ = db_client.get_active_database_url()
    victim_conn = psycopg2.connect(dsn)
    try:
        vcur = victim_conn.cursor()
        vcur.execute("SELECT pg_backend_pid();")
        term_pid = int(vcur.fetchone()[0])
        vcur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
        vcur.execute("INSERT INTO public.customers (id, name, phone, status) VALUES (%s, 'عميل منقطع', '770000001', 'Active');", (ghost_cid_2,))
        with db_client.get_db_cursor(commit=True, system_bypass=True) as obs:
            obs.execute("SELECT pg_terminate_backend(%s);", (term_pid,))
    finally:
        try:
            victim_conn.close()
        except Exception:
            pass

    # Wait briefly for PostgreSQL to finalize rolled-back backends, then verify zero locks & zero ghost data
    time.sleep(0.6)
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM pg_locks WHERE pid = ANY(%s);", ([killed_pid, term_pid],))
        assert int(cur.fetchone()["c"]) == 0, "Lingering pg_locks detected after SIGKILL/pg_terminate_backend!"
    with db_client.get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM public.customers WHERE id = ANY(%s);", ([ghost_cid_1, ghost_cid_2],))
        assert int(cur.fetchone()["c"]) == 0, "Half-posted uncommitted rows leaked after crash/drop!"

    # 3. Stale Lock Recovery TTL: 409 while within active TTL (120s), then 200 OK once TTL (1.0s) elapsed + idempotent replay
    with patch.dict(os.environ, {"IDEMPOTENCY_STALE_LOCK_TTL_SECS": "120"}, clear=False):
        r_early = erp_client.post("/api/expenses", headers={**hdrs, "Idempotency-Key": idem_key}, data=body_str, content_type="application/json")
        assert r_early.status_code == 409, f"Expected 409 while lock active, got {r_early.status_code}: {r_early.get_data(as_text=True)}"
    time.sleep(1.5)
    with patch.dict(os.environ, {"IDEMPOTENCY_STALE_LOCK_TTL_SECS": "1.0"}, clear=False):
        r_rec = erp_client.post("/api/expenses", headers={**hdrs, "Idempotency-Key": idem_key}, data=body_str, content_type="application/json")
        assert r_rec.status_code == 200, f"Stale-lock recovery failed: {r_rec.status_code} {r_rec.get_data(as_text=True)}"
        exp_id = (r_rec.get_json().get("data") or {}).get("id")
        r_replay = erp_client.post("/api/expenses", headers={**hdrs, "Idempotency-Key": idem_key}, data=body_str, content_type="application/json")
        assert r_replay.status_code == 200 and (r_replay.get_json().get("data") or {}).get("id") == exp_id
    _assert_trial_balance_zero_diff(tid)


def run_dr1_disaster_recovery_and_crash_drill():
    """Executes full DR1 drill: isolated backup/restore + tamper block + SIGKILL/PG drop + Stale Lock TTL recovery."""
    erp_client = erp_app.test_client()
    jwks_doc = get_jwks_document()
    ctx = provision_dr_tenant(erp_client)
    tmp_dir = tempfile.mkdtemp(prefix="lp_dr1_drill_")
    try:
        with patch.dict(os.environ, {"STORAGE_PROVIDER": "local"}, clear=False):
            studio_client = load_satellite_test_client("measurement-studio", jwks_doc)
            mkt_client = load_satellite_test_client("marketing-growth", jwks_doc)
            seeded = seed_dr_workload(erp_client, studio_client, mkt_client, ctx)
            rto, rpo, rows_n, media_n = _run_part1_backup_and_isolated_restore(erp_client, studio_client, mkt_client, ctx, seeded, tmp_dir)
            _run_part2_forced_kill_and_stale_lock_recovery(erp_client, ctx, seeded["today"], tmp_dir)
        return f"sha256_match=100%, rows={rows_n}, media={media_n}, tamper_blocked=PASS, RTO={rto}s, RPO={rpo}s, sigkill_pgdrop_locks=0, stale_lock_ttl=PASS"
    finally:
        wipe_dr_tenant(DR_TID, extra_dirs=(tmp_dir,))
        assert_no_pentest_leftovers((DR_TID,))


if __name__ == "__main__":
    print("[DR1]", run_dr1_disaster_recovery_and_crash_drill())
