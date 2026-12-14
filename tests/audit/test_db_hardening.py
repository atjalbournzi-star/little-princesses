# tests/audit/test_db_hardening.py
# DB1: 10-Pillar PostgreSQL Schema Hygiene, Leading FK Indexes, MVCC Timeouts & Multi-Schema FORCE RLS
# Architectural Standards: Strictly <= 140 lines, 100% Read-Only (Zero-Pollution)

from pathlib import Path
from services.pg.db_pool import get_db_cursor

MIG_DIR = Path(__file__).resolve().parents[2] / "migrations"
EXPECTED_FKS = {
    "fk_w22_payroll_items_employee", "fk_w22_piece_rate_po",
    "fk_w22_custody_customer", "fk_w22_custody_order",
    "fk_w22_fitting_customer", "fk_w22_fitting_order",
    "fk_w22_payments_rev_entry",
}
EXPECTED_INDEXES = {
    "idx_fk_w22_tax_notes_orig_order", "idx_fk_w22_tax_notes_customer",
    "idx_fk_w22_tax_notes_jv", "idx_fk_w22_je_reversed_entry",
    "idx_fk_w22_ade_asset_id", "idx_fk_w22_bsl_matched_jline",
    "idx_fk_w22_wh_stock_wh_id", "idx_fk_w22_payroll_items_emp",
    "idx_fk_w22_piece_rate_po", "idx_fk_w22_custody_customer",
    "idx_fk_w22_custody_order", "idx_fk_w22_fitting_customer",
    "idx_fk_w22_fitting_order", "idx_fk_w22_payments_rev_entry",
}


def _verify_session_mvcc_and_rls_role() -> tuple[str, str, str]:
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT current_user AS usr, current_setting('lock_timeout') AS lt, "
            "current_setting('idle_in_transaction_session_timeout') AS it;"
        )
        row = cur.fetchone()
    usr, lt, it = str(row["usr"]), str(row["lt"]), str(row["it"])
    assert usr == "lp_app_tenant", f"Expected lp_app_tenant role, got {usr}"
    assert lt not in ("0", "0ms", ""), f"lock_timeout not enforced: {lt}"
    assert it not in ("0", "0ms", ""), f"idle_in_transaction_session_timeout not enforced: {it}"
    return usr, lt, it


def _verify_migration_rollback_parity() -> int:
    ups = sorted(p.name[:3] for p in MIG_DIR.glob("[0-9][0-9][0-9]_*.sql") if not p.name.endswith("_rollback.sql"))
    rbs = sorted(p.name[:3] for p in MIG_DIR.glob("[0-9][0-9][0-9]_rollback.sql"))
    missing = sorted(set(ups) - set(rbs))
    assert not missing and "029" in ups, f"Migration rollback parity broken: missing={missing}"
    return len(ups)


def run_db1_schema_hygiene_indexes_and_timeouts():
    usr, lt, it = _verify_session_mvcc_and_rls_role()
    mig_cnt = _verify_migration_rollback_parity()

    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")

        cur.execute("""
            SELECT COUNT(*) AS bad_names FROM information_schema.columns
            WHERE table_schema = 'public' AND (table_name ~ '[A-Z[:space:]-]' OR column_name ~ '[A-Z[:space:]-]');
        """)
        assert int(cur.fetchone()["bad_names"]) == 0, "Non-snake_case identifiers found in public"

        cur.execute("""
            SELECT
                (SELECT COUNT(*) FROM information_schema.columns c
                 JOIN information_schema.tables t USING (table_schema, table_name)
                 WHERE c.table_schema='public' AND t.table_type='BASE TABLE' AND c.data_type IN ('real','double precision')) AS floats,
                (SELECT COUNT(*) FROM information_schema.columns c
                 JOIN information_schema.tables t USING (table_schema, table_name)
                 WHERE c.table_schema='public' AND t.table_type='BASE TABLE' AND c.data_type='timestamp without time zone') AS ts_notz,
                (SELECT COUNT(*) FROM information_schema.columns c
                 JOIN information_schema.tables t USING (table_schema, table_name)
                 WHERE c.table_schema='public' AND t.table_type='BASE TABLE' AND c.data_type='numeric'
                   AND (c.numeric_precision IS NULL OR c.numeric_scale IS NULL)) AS unbounded_num;
        """)
        st = cur.fetchone()
        assert int(st["floats"]) == 0 and int(st["ts_notz"]) == 0 and int(st["unbounded_num"]) == 0, f"Type hygiene regression: {dict(st)}"

        cur.execute("""
            SELECT conname FROM pg_constraint
            WHERE connamespace = 'public'::regnamespace AND contype = 'f' AND convalidated = TRUE AND conname = ANY(%s);
        """, (list(EXPECTED_FKS),))
        found_fks = {r["conname"] for r in cur.fetchall()}
        assert found_fks == EXPECTED_FKS, f"Missing/unvalidated W22 FKs: {sorted(EXPECTED_FKS - found_fks)}"

        cur.execute("""
            SELECT c.relname FROM pg_index i
            JOIN pg_class c ON c.oid = i.indexrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND i.indisvalid = TRUE AND c.relname = ANY(%s);
        """, (list(EXPECTED_INDEXES),))
        found_idx = {r["relname"] for r in cur.fetchall()}
        assert found_idx == EXPECTED_INDEXES, f"Missing/invalid W22 indexes: {sorted(EXPECTED_INDEXES - found_idx)}"

        cur.execute("""
            SELECT n.nspname || '.' || c.relname AS fq
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relkind = 'r' AND n.nspname IN ('public', 'marketing', 'studio')
              AND EXISTS (SELECT 1 FROM information_schema.columns col
                          WHERE col.table_schema = n.nspname AND col.table_name = c.relname AND col.column_name = 'tenant_id')
              AND (NOT c.relrowsecurity OR NOT c.relforcerowsecurity);
        """)
        weak_rls = [r["fq"] for r in cur.fetchall()]
        assert not weak_rls, f"Tables missing ENABLE+FORCE RLS: {weak_rls}"

    return f"role={usr}(lock={lt},idle={it}), ts_notz=0, unbounded_num=0, fks=7/7, idx=14/14, force_rls=100%, migs={mig_cnt}/{mig_cnt}"