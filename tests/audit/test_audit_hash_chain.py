# tests/audit/test_audit_hash_chain.py
# Wave 36 Permanent Audit Check #56 (AUD2): Concurrent Hash-Chain Integrity, Tamper Proof & Auditor Export
# Architectural Standards: Strictly <= 200 lines, ZERO_POLLUTION=True

import hashlib
import json
import zipfile
from concurrent.futures import ThreadPoolExecutor
from services.pg.db_pool import get_db_cursor
from services.pg.pg_audit import log_audit_event
from services.pg.pg_audit_chain import verify_audit_chain_integrity
from services.pg.pg_auditor_export import build_auditor_package, build_auditor_package_zip

_TEST_ENTITY = "AUD2_HASH_CHAIN_TEST"


def _emit_concurrent_event(idx):
    details = '=HYPERLINK("http://evil.local","click")' if idx == 0 else f"AUD2 concurrent event #{idx}"
    return log_audit_event(
        entity_type=_TEST_ENTITY,
        entity_id=f"AUD2-ITEM-{idx:02d}",
        action="VERIFY_CHAIN",
        old_values={"step": idx},
        new_values={"step": idx + 1, "note": "+SUM(A1:A2)" if idx == 1 else "ok"},
        document_no=f"AUD2-{idx:02d}",
        details=details,
    )


def run_aud2_hash_chained_audit_log_and_export():
    """Verifies concurrency-safe hash chaining, Superuser tamper detection, SHA-256 export & zero pollution."""
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT CURRENT_DATE::text AS db_today;")
        today = cur.fetchone()["db_today"]
        pre_chain = verify_audit_chain_integrity(cur=cur)
        assert pre_chain["valid"], f"Pre-flight audit chain invalid: {pre_chain}"
        pre_head_seq = int(pre_chain["head_seq"] or 0)
        pre_total = int(pre_chain["total_count"])
        tid = pre_chain["tenant_id"]
        cur.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM public.audit_logs;")
        pre_max_id = int(cur.fetchone()["max_id"])
        cur.execute("SELECT last_value, is_called FROM public.audit_logs_id_seq;")
        pre_seq_state = dict(cur.fetchone())

    inserted_ids = []
    try:
        # 1. Concurrency stress test (12 events across 4 parallel workers -> zero forks, zero gaps)
        with ThreadPoolExecutor(max_workers=4) as pool:
            inserted_ids = [x for x in pool.map(_emit_concurrent_event, range(12)) if x]
        assert len(inserted_ids) == 12, f"Expected 12 concurrent audit logs, got {len(inserted_ids)}"

        post_chain = verify_audit_chain_integrity()
        assert post_chain["valid"], f"Post-concurrency chain broken: {post_chain}"
        assert post_chain["head_seq"] == pre_head_seq + 12, f"Chain seq fork/gap: {post_chain['head_seq']} vs {pre_head_seq + 12}"

        with get_db_cursor(commit=False) as cur:
            cur.execute(
                "SELECT id, chain_seq, prev_hash, row_hash FROM public.audit_logs "
                "WHERE id > %s AND entity_type = %s ORDER BY chain_seq ASC;",
                (pre_max_id, _TEST_ENTITY),
            )
            new_rows = [dict(r) for r in cur.fetchall()]
        seqs = [int(r["chain_seq"]) for r in new_rows]
        assert seqs == list(range(pre_head_seq + 1, pre_head_seq + 13)), f"Non-consecutive chain_seq: {seqs}"
        target_id = new_rows[len(new_rows) // 2]["id"]

        # 2. Simulate rogue Superuser tampering inside SAVEPOINT -> ROLLBACK and prove immediate detection
        with get_db_cursor(commit=False, system_bypass=True) as sys_cur:
            try:
                sys_cur.execute("SAVEPOINT sp_aud2_tamper;")
                sys_cur.execute("ALTER TABLE public.audit_logs DISABLE TRIGGER trg_guard_audit_logs_immutability;")
                sys_cur.execute("UPDATE public.audit_logs SET details = 'TAMPERED_BY_SUPERUSER' WHERE id = %s;", (target_id,))
                tampered_res = verify_audit_chain_integrity(cur=sys_cur, tenant_id=tid)
                assert not tampered_res["valid"], "Hash chain failed to detect direct Superuser row tampering!"
                assert tampered_res["broken_at_id"] == target_id, f"Wrong broken_at_id: {tampered_res}"
                assert tampered_res["reason"] == "row_hash_tampered", f"Unexpected tamper reason: {tampered_res}"
                sys_cur.execute("ROLLBACK TO SAVEPOINT sp_aud2_tamper;")
            finally:
                sys_cur.connection.rollback()

        # 3. Verify External Auditor Export Package (Formula Injection safety + SHA-256 manifest + ZIP)
        pkg = build_auditor_package(start_date=today, end_date=today)
        manifest = pkg["manifest"]
        files = pkg["files"]
        assert manifest["chain_integrity_valid"] is True and manifest["trial_balance_balanced"] is True
        assert "'=HYPERLINK" in files["audit_logs_chain.csv"], "CSV Formula Injection was not neutralized!"

        digest_lines = []
        for entry in manifest["files"]:
            fname = entry["filename"]
            actual_sha = hashlib.sha256(files[fname].encode("utf-8")).hexdigest()
            assert actual_sha == entry["sha256"], f"Manifest SHA-256 mismatch for {fname}"
            digest_lines.append(f"{fname}:{actual_sha}")
        assert hashlib.sha256("\n".join(digest_lines).encode("utf-8")).hexdigest() == manifest["package_sha256"]

        zbuf, zname, zmanifest = build_auditor_package_zip(start_date=today, end_date=today)
        assert zname.endswith(".zip") and zmanifest["package_sha256"] == manifest["package_sha256"]
        with zipfile.ZipFile(zbuf, "r") as zf:
            z_names = set(zf.namelist())
            assert {"manifest.json", "audit_logs_chain.csv", "trial_balance.json", "chart_of_accounts.csv"}.issubset(z_names)
            parsed_m = json.loads(zf.read("manifest.json").decode("utf-8"))
            assert parsed_m["package_sha256"] == manifest["package_sha256"]
    finally:
        with get_db_cursor(commit=True, system_bypass=True) as cl_cur:
            cl_cur.execute("SET LOCAL app.allow_audit_test_cleanup = 'on';")
            cl_cur.execute("DELETE FROM public.audit_logs WHERE id > %s AND entity_type = %s;", (pre_max_id, _TEST_ENTITY))
            cl_cur.execute(
                "SELECT setval('public.audit_logs_id_seq', %s, %s);",
                (pre_seq_state["last_value"], pre_seq_state["is_called"]),
            )
        final_chain = verify_audit_chain_integrity()
        assert final_chain["valid"] and final_chain["total_count"] == pre_total, f"Zero-pollution audit chain drift: {final_chain}"

    return f"ConcurrentChain(12/12,gapless)+TamperDetected(id={target_id})+ExportManifestSHA256+CSV_FormulaSafe+ZERO_POLLUTION=True"
