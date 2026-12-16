# tests/audit/test_dr2_pitr_zero_downtime.py
# Wave 44 Permanent Gate 5 Check #66 (DR2): PITR / WAL Readiness, LSN Advancement,
# Live Concurrent Expand-Contract Migration & Zero-Downtime Policy Gate (<= 200 lines)

import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from psycopg2 import sql

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import db_client
from scripts.audit_zero_downtime_migrations import audit_all_migrations, audit_sql_text


def _verify_pitr_wal_readiness() -> tuple[str, str]:
    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")
        cur.execute("""
            SELECT
                (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) AS is_super,
                current_setting('wal_level') AS wal_level,
                current_setting('archive_mode') AS archive_mode,
                current_setting('archive_command') AS archive_cmd,
                current_setting('max_wal_senders')::int AS max_wal_senders,
                current_setting('full_page_writes') AS full_page_writes,
                current_setting('checkpoint_timeout') AS ckpt_to,
                pg_is_in_recovery() AS in_recovery,
                pg_current_wal_lsn()::text AS lsn_before;
        """)
        cfg = dict(cur.fetchone())

    assert cfg["wal_level"] in ("replica", "logical"), f"PITR incompatible wal_level: {cfg['wal_level']}"
    assert cfg["full_page_writes"] == "on", f"Crash recovery unsafe full_page_writes: {cfg['full_page_writes']}"
    assert cfg["max_wal_senders"] >= 2, f"Insufficient max_wal_senders for WAL replication: {cfg['max_wal_senders']}"
    assert not cfg["in_recovery"], "Primary DB unexpectedly in recovery mode"
    assert cfg["lsn_before"], "Unable to read pg_current_wal_lsn()"

    arch_tag = f"arch={cfg['archive_mode']}"
    if cfg["archive_mode"] in ("on", "always"):
        assert (cfg["archive_cmd"] or "").strip() not in ("", "(disabled)"), "archive_mode=on without archive_command"
        with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
            cur.execute("SELECT archived_count, failed_count, last_archived_time, last_failed_time FROM pg_stat_archiver;")
            arc = dict(cur.fetchone())
        assert int(arc["archived_count"] or 0) >= 1, f"WAL archiver has 0 archived segments: {arc}"
        if int(arc["failed_count"] or 0) > 0:
            assert arc["last_archived_time"] and (
                not arc["last_failed_time"] or arc["last_archived_time"] >= arc["last_failed_time"]
            ), f"WAL archiver failing continuously: {arc}"
        arch_tag = f"arch=on(archived={arc['archived_count']},failed={arc['failed_count']})"
    elif cfg["is_super"]:
        rp_name = f"dr2_pitr_probe_{uuid.uuid4().hex[:8]}"
        with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
            cur.execute("SELECT pg_create_restore_point(%s)::text AS rp_lsn;", (rp_name,))
            rp_lsn = cur.fetchone()["rp_lsn"]
        assert rp_lsn, "pg_create_restore_point failed on superuser PG instance"
        arch_tag = f"restore_pt={rp_lsn}"

    return f"wal={cfg['wal_level']},fpw=on,senders={cfg['max_wal_senders']},{arch_tag}", cfg["lsn_before"]


def _verify_live_expand_contract_and_lsn(lsn_before: str) -> str:
    tbl = f"_dr2_zdt_probe_{uuid.uuid4().hex[:10]}"
    ident = sql.Identifier("public", tbl)
    stop_evt = threading.Event()
    read_errors: list[str] = []

    try:
        with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
            cur.execute("SET LOCAL lock_timeout = '3s'; SET LOCAL statement_timeout = '10s';")
            cur.execute(sql.SQL(
                "CREATE TABLE {} (id BIGINT PRIMARY KEY, label TEXT NOT NULL, amount NUMERIC(18,4) NOT NULL DEFAULT 0);"
            ).format(ident))
            cur.execute(sql.SQL(
                "INSERT INTO {} (id, label, amount) SELECT g, 'row_' || g, (g * 10)::NUMERIC(18,4) FROM generate_series(1, 50) g;"
            ).format(ident))

        def _reader(_worker_id: int) -> int:
            reads = 0
            while not stop_evt.is_set() and reads < 25:
                try:
                    with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
                        cur.execute("SET LOCAL lock_timeout = '2s';")
                        cur.execute(sql.SQL("SELECT COUNT(*) AS c, COALESCE(SUM(amount), 0) AS s FROM {};").format(ident))
                        row = cur.fetchone()
                        assert int(row["c"]) == 50, f"Unexpected probe row count: {row}"
                    reads += 1
                except Exception as exc:
                    read_errors.append(f"{type(exc).__name__}: {exc}")
                    break
            return reads

        ddl_steps = (
            sql.SQL("ALTER TABLE {} ADD COLUMN status VARCHAR(32) NOT NULL DEFAULT 'active';").format(ident),
            sql.SQL("ALTER TABLE {} ADD CONSTRAINT {} CHECK (amount >= 0) NOT VALID;").format(ident, sql.Identifier(f"chk_{tbl}_amt")),
            sql.SQL("ALTER TABLE {} VALIDATE CONSTRAINT {};").format(ident, sql.Identifier(f"chk_{tbl}_amt")),
            sql.SQL("UPDATE {} SET status = 'verified' WHERE id <= 25;").format(ident),
            sql.SQL("ALTER TABLE {} DROP COLUMN status;").format(ident),
        )

        with ThreadPoolExecutor(max_workers=3) as ex:
            futs = [ex.submit(_reader, i) for i in range(3)]
            try:
                for stmt in ddl_steps:
                    with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
                        cur.execute("SET LOCAL lock_timeout = '2s'; SET LOCAL statement_timeout = '10s';")
                        cur.execute(stmt)
            finally:
                stop_evt.set()
            total_reads = sum(f.result() for f in futs)

        assert not read_errors, f"Concurrent reader errors during Expand-Contract: {read_errors[:3]}"
        assert total_reads >= 3, f"Expected concurrent reader completions >= 3, got {total_reads}"

        with db_client.get_db_cursor(commit=False, system_bypass=True) as cur:
            cur.execute("SELECT pg_wal_lsn_diff(pg_current_wal_lsn(), %s::pg_lsn)::bigint AS diff;", (lsn_before,))
            lsn_diff = int(cur.fetchone()["diff"])
        assert lsn_diff > 0, f"WAL LSN did not advance after committed transactions: diff={lsn_diff}"
        return f"lsn_diff=+{lsn_diff}B,zdt_ddl=5/5,live_reads={total_reads}(err=0)"
    finally:
        with db_client.get_db_cursor(commit=True, system_bypass=True) as cur:
            cur.execute("SET LOCAL lock_timeout = '3s';")
            cur.execute(sql.SQL("DROP TABLE IF EXISTS {};").format(ident))
            cur.execute("SELECT to_regclass(%s) AS reg;", (f"public.{tbl}",))
            assert cur.fetchone()["reg"] is None, f"DR2 zero-pollution violated: {tbl} still exists"


def _verify_zdt_auditor_and_ci_contracts() -> str:
    failures, checked, legacy = audit_all_migrations()
    assert not failures, f"Zero-Downtime migration audit failed: {failures[:5]}"

    bad_cases = (
        ("no_lock_timeout", "ALTER TABLE public.orders ADD COLUMN x TEXT;", "lock_timeout"),
        ("concurrently", "SET LOCAL lock_timeout='3s'; CREATE INDEX CONCURRENTLY idx_x ON public.orders(id);", "CONCURRENTLY"),
        ("not_null_no_def", "SET LOCAL lock_timeout='3s'; ALTER TABLE public.orders ADD COLUMN x TEXT NOT NULL;", "NOT NULL without DEFAULT"),
        ("volatile_def", "SET LOCAL lock_timeout='3s'; ALTER TABLE public.orders ADD COLUMN x DOUBLE PRECISION NOT NULL DEFAULT random();", "volatile DEFAULT"),
        ("alter_type", "SET LOCAL lock_timeout='3s'; ALTER TABLE public.orders ALTER COLUMN status TYPE VARCHAR(64);", "ALTER COLUMN ... TYPE"),
        ("con_no_not_valid", "SET LOCAL lock_timeout='3s'; ALTER TABLE public.orders ADD CONSTRAINT chk_x CHECK (total_amount >= 0);", "NOT VALID"),
        ("drop_used_col", "-- ALLOW_LOCK_REASON: test\nSET LOCAL lock_timeout='3s'; ALTER TABLE public.users DROP COLUMN username;", "referenced in runtime Python"),
    )
    for lbl, sample_sql, needle in bad_cases:
        errs = audit_sql_text(sample_sql, check_code_refs=True)
        assert any(needle in e for e in errs), f"ZDT auditor missed {lbl}: got {errs}"

    clean_sql = (
        "SET LOCAL lock_timeout = '3s';\n"
        "ALTER TABLE public.orders ADD COLUMN safe_note TEXT NOT NULL DEFAULT '';\n"
        "ALTER TABLE public.orders ADD CONSTRAINT chk_safe_note CHECK (length(safe_note) <= 200) NOT VALID;\n"
        "ALTER TABLE public.orders VALIDATE CONSTRAINT chk_safe_note;\n"
    )
    clean_errs = audit_sql_text(clean_sql, check_code_refs=True)
    assert not clean_errs, f"ZDT auditor false positive on valid Expand-Contract SQL: {clean_errs}"

    ci_txt = (_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    dr_txt = (_ROOT / ".github" / "workflows" / "scheduled-dr-backup.yml").read_text(encoding="utf-8")
    assert "scripts/audit_zero_downtime_migrations.py" in ci_txt, "ci.yml Gate 7 missing audit_zero_downtime_migrations.py"
    for req in ("--schema=public", "--schema=marketing", "--schema=studio", "pg_restore", "AES256"):
        assert req in dr_txt, f"scheduled-dr-backup.yml missing DR contract token: {req}"
    return f"zdt_migs={checked}(legacy={legacy},new=0),neg_tests=7/7,ci_gate7=True,dr_wf=True"


def run_dr2_pitr_wal_recovery_and_zero_downtime_mig():
    """DR2 (#66): PITR/WAL Readiness, LSN Advancement, Live Expand-Contract & Gate 7 ZDT Policy."""
    wal_tag, lsn_before = _verify_pitr_wal_readiness()
    zdt_live_tag = _verify_live_expand_contract_and_lsn(lsn_before)
    aud_tag = _verify_zdt_auditor_and_ci_contracts()
    return f"DR2_PASS ({wal_tag} | {zdt_live_tag} | {aud_tag} | ZERO_POLLUTION=True)"


if __name__ == "__main__":
    print(run_dr2_pitr_wal_recovery_and_zero_downtime_mig())
