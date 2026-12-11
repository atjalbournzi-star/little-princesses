# tests/migration_gate/run_migration_rollback_gate.py
# Wave 16 Orchestrator: Ephemeral PG15 Baseline -> Seed -> Upgrade -> Reconcile -> Idempotency -> API/RLS/Shields -> Rollback -> Re-Upgrade
# Architectural Standards: Strictly <= 220 lines per file

import glob
import hashlib
import os
import sys
from pathlib import Path
import psycopg2

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tests.migration_gate.seed_legacy_data import seed_legacy_baseline
from tests.migration_gate.verify_reconciliation import (
    assert_reconciliation,
    verify_four_hard_shields,
    verify_live_api_and_multitenant_rls,
)

MIG_DIR = ROOT_DIR / "migrations"
ARMOR_DIR = ROOT_DIR / "sql" / "armor"
BOOTSTRAP_SQL = ROOT_DIR / "tests" / "migration_gate" / "pg15_bootstrap.sql"
SCHEMA_SQL = ROOT_DIR / "schema_postgresql.sql"


def _assert_strict_local_isolation() -> str:
    mode = os.getenv("DB_MODE", "").strip().lower()
    cloud_url = os.getenv("DATABASE_URL", "").strip()
    local_url = os.getenv("LOCAL_DATABASE_URL", "").strip()
    assert mode == "local", f"SAFETY ABORT: Wave 16 requires DB_MODE=local (got {mode!r})"
    assert not cloud_url, "SAFETY ABORT: Cloud DATABASE_URL MUST be empty during Wave 16!"
    assert local_url and ("127.0.0.1" in local_url or "localhost" in local_url), (
        f"SAFETY ABORT: LOCAL_DATABASE_URL must point to localhost/127.0.0.1 (got {local_url!r})"
    )
    return local_url


def _exec_sql_file(conn, path: Path):
    sql_text = path.read_text(encoding="utf-8")
    try:
        with conn.cursor() as cur:
            cur.execute(sql_text)
        conn.commit()
    except Exception as exc:
        conn.rollback()
        raise RuntimeError(f"SQL execution failed in {path.name}: {exc}") from exc


def _discover_migrations():
    ups = sorted(
        Path(p) for p in glob.glob(str(MIG_DIR / "[0-9][0-9][0-9]_*.sql"))
        if not p.endswith("_rollback.sql")
    )
    rbs = sorted(Path(p) for p in glob.glob(str(MIG_DIR / "[0-9][0-9][0-9]_rollback.sql")))
    up_nums = [p.name[:3] for p in ups]
    rb_nums = [p.name[:3] for p in rbs]
    missing_rb = sorted(set(up_nums) - set(rb_nums))
    assert not missing_rb, f"Missing rollback scripts for migrations: {missing_rb}"
    return ups, list(reversed(rbs))


def _ensure_ledger(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS public.schema_migrations_ledger (
                version VARCHAR(16) PRIMARY KEY,
                filename VARCHAR(255) NOT NULL,
                sha256 VARCHAR(64) NOT NULL,
                applied_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)
    conn.commit()


def _apply_upgrade_pipeline(conn, ups: list, run_armor: bool, use_ledger: bool, verify_raw_idempotency: bool = False):
    _ensure_ledger(conn)
    armor_files = [
        ARMOR_DIR / name for name in (
            "01_shield1_double_entry_guard.sql",
            "02_shield2_ifrs_immutability.sql",
            "03_shield3_hard_uniqueness.sql",
            "04_shield4_zero_neg_stock_fk.sql",
            "05_shield5_rls_hardening.sql",
            "07_shield_idempotency_and_periods.sql",
            "08_phase2_ias2_wip_setup.sql",
        ) if (ARMOR_DIR / name).exists()
    ]
    applied_count = 0
    for mig in ups:
        ver = mig.name[:3]
        digest = hashlib.sha256(mig.read_bytes()).hexdigest()
        if use_ledger:
            with conn.cursor() as cur:
                cur.execute("SELECT sha256 FROM public.schema_migrations_ledger WHERE version = %s", (ver,))
                row = cur.fetchone()
            if row:
                assert row[0] == digest, f"Checksum mismatch for already-applied migration {mig.name}"
                continue
        _exec_sql_file(conn, mig)
        if verify_raw_idempotency:
            _exec_sql_file(conn, mig)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO public.schema_migrations_ledger (version, filename, sha256) VALUES (%s, %s, %s) "
                "ON CONFLICT (version) DO UPDATE SET sha256 = EXCLUDED.sha256, applied_at = CURRENT_TIMESTAMP",
                (ver, mig.name, digest),
            )
        conn.commit()
        applied_count += 1
        if run_armor and ver == "003":
            for af in armor_files:
                _exec_sql_file(conn, af)
            print(f"  [APPLIED] {len(armor_files)} Hard Armor SQL files after 003.", flush=True)
    if verify_raw_idempotency:
        print(f"  [IDEMPOTENT] Raw 2x execution passed for {applied_count} migrations.", flush=True)
    return applied_count


def _apply_rollbacks(conn, rollbacks: list):
    for rb in rollbacks:
        ver = rb.name[:3]
        _exec_sql_file(conn, rb)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM public.schema_migrations_ledger WHERE version = %s", (ver,))
        conn.commit()
    print(f"  [ROLLED BACK] {len(rollbacks)} rollback scripts executed cleanly (024 -> 001).", flush=True)


def main():
    dsn = _assert_strict_local_isolation()
    ups, rollbacks = _discover_migrations()
    print(f"=== WAVE 16 GATE: {len(ups)} Migrations & {len(rollbacks)} Rollbacks Discovered ===", flush=True)

    conn = psycopg2.connect(dsn, connect_timeout=15)
    try:
        print("[1/7] Bootstrapping baseline schema_postgresql.sql + pg15_bootstrap.sql...", flush=True)
        _exec_sql_file(conn, SCHEMA_SQL)
        _exec_sql_file(conn, BOOTSTRAP_SQL)

        print("[2/7] Seeding live interconnected legacy baseline data...", flush=True)
        with conn.cursor() as cur:
            baseline = seed_legacy_baseline(cur)
        conn.commit()
        print(f"  [SEEDED] {len(baseline['counts'])} tables | Trial Balance={baseline['debit_base']} YER", flush=True)

        print("[3/7] Upgrading 001..024 + Hard Armor over live legacy data...", flush=True)
        applied = _apply_upgrade_pipeline(conn, ups, run_armor=True, use_ledger=True, verify_raw_idempotency=True)
        assert applied == len(ups), f"Expected {len(ups)} applied migrations, got {applied}"
        with conn.cursor() as cur:
            assert_reconciliation(cur, baseline, stage="POST-UPGRADE-1")

        print("[4/7] Verifying migration idempotency (ledger re-run + direct 021..024 re-run)...", flush=True)
        reapplied = _apply_upgrade_pipeline(conn, ups, run_armor=False, use_ledger=True)
        assert reapplied == 0, f"Idempotency ledger failed: re-applied {reapplied} migrations!"
        for m in ups:
            if int(m.name[:3]) >= 21:
                _exec_sql_file(conn, m)
        with conn.cursor() as cur:
            assert_reconciliation(cur, baseline, stage="POST-IDEMPOTENCY")

        print("[5/7] Verifying 4 Hard Shields + Live Flask API + 2-Tenant RLS Isolation...", flush=True)
        verify_four_hard_shields(conn)
        verify_live_api_and_multitenant_rls()
        with conn.cursor() as cur:
            assert_reconciliation(cur, baseline, stage="POST-API-AND-RLS")

        print("[6/7] Executing reverse rollback (024 -> 001) & verifying legacy data intact...", flush=True)
        _apply_rollbacks(conn, rollbacks)
        with conn.cursor() as cur:
            assert_reconciliation(cur, baseline, stage="POST-ROLLBACK")

        print("[7/7] Re-upgrading (001 -> 024) round-trip & verifying clean convergence...", flush=True)
        re_up = _apply_upgrade_pipeline(conn, ups, run_armor=False, use_ledger=True)
        assert re_up == len(ups), f"Re-upgrade mismatch: {re_up} != {len(ups)}"
        with conn.cursor() as cur:
            assert_reconciliation(cur, baseline, stage="POST-RE-UPGRADE")
        verify_four_hard_shields(conn)

        print("\n[SUCCESS] WAVE 16 MIGRATION, UPGRADE & ROLLBACK GATE PASSED 100%!", flush=True)
    finally:
        conn.close()


if __name__ == "__main__":
    main()