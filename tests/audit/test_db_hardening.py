# tests/audit/test_db_hardening.py
# DB1: PostgreSQL Hygiene, Leading FK Indexes, MVCC Timeouts, Search Path Pinning & Multi-Schema FORCE RLS
# Architectural Standards: Strictly <= 220 lines, 100% Read-Only (Zero-Pollution)

from pathlib import Path

from services.pg.db_pool import get_db_cursor
from tests.audit.wave26_constraints_verifier import verify_wave26_if_applied
from tests.audit.wave27_perf_verifier import verify_wave27_if_applied
from tests.audit.wave28_concurrency_verifier import verify_wave28_if_applied

MIG_DIR = Path(__file__).resolve().parents[2] / "migrations"
SCHEMAS = ("public", "marketing", "studio")
EXPECTED_FKS = {
    "fk_w22_payroll_items_employee", "fk_w22_piece_rate_po",
    "fk_w22_custody_customer", "fk_w22_custody_order",
    "fk_w22_fitting_customer", "fk_w22_fitting_order",
}
EXPECTED_INDEXES = {
    "idx_fk_w22_tax_notes_orig_order", "idx_fk_w22_tax_notes_customer",
    "idx_fk_w22_tax_notes_jv", "idx_fk_w22_je_reversed_entry",
    "idx_fk_w22_ade_asset_id", "idx_fk_w22_bsl_matched_jline",
    "idx_fk_w22_wh_stock_wh_id", "idx_fk_w22_payroll_items_emp",
    "idx_fk_w22_piece_rate_po", "idx_fk_w22_custody_customer",
    "idx_fk_w22_custody_order", "idx_fk_w22_fitting_customer",
    "idx_fk_w22_fitting_order",
}
EXPECTED_W25_FKS = {
    "fk_w25_inv_txns_variant", "fk_w25_order_items_variant", "fk_w25_orders_variant",
    "fk_w25_orders_exchange_ref", "fk_w25_order_stages_order", "fk_w25_order_stages_order_item",
    "fk_w25_po_customer", "fk_w25_po_variant", "fk_w25_custody_order_item",
    "fk_w25_custody_prod_order", "fk_w25_measurements_product", "fk_w25_payroll_items_payment",
    "fk_w25_tailor_comm_prod_order", "fk_w25_mkt_comments_parent",
}
EXPECTED_W25_INDEXES = {
    "idx_fk_w25_orders_variant_id", "idx_fk_w25_orders_exchange_ref",
    "idx_fk_w25_order_stages_order_id", "idx_fk_w25_order_stages_order_item_id",
    "idx_fk_w25_po_customer_id", "idx_fk_w25_po_variant_id", "idx_fk_w25_custody_order_item",
    "idx_fk_w25_measurements_product_id", "idx_fk_w25_payroll_items_payment_id",
    "idx_fk_w25_mkt_comments_parent_id",
}


def _verify_session_mvcc_and_rls_role() -> tuple[str, str, str, str]:
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT current_user AS usr, current_setting('lock_timeout') AS lt, "
            "current_setting('idle_in_transaction_session_timeout') AS it, "
            "current_setting('search_path') AS sp;"
        )
        row = cur.fetchone()
    usr, lt, it, sp = str(row["usr"]), str(row["lt"]), str(row["it"]), str(row["sp"])
    assert usr == "lp_app_tenant", f"Expected lp_app_tenant role, got {usr}"
    assert lt not in ("0", "0ms", ""), f"lock_timeout not enforced: {lt}"
    assert it not in ("0", "0ms", ""), f"idle_in_transaction_session_timeout not enforced: {it}"
    assert sp == "public, pg_temp", f"Unexpected session search_path: {sp}"
    return usr, lt, it, sp


def _verify_migration_rollback_parity() -> int:
    ups = sorted(p.name[:3] for p in MIG_DIR.glob("[0-9][0-9][0-9]_*.sql") if not p.name.endswith("_rollback.sql"))
    rbs = sorted(p.name[:3] for p in MIG_DIR.glob("[0-9][0-9][0-9]_rollback.sql"))
    missing = sorted(set(ups) - set(rbs))
    assert not missing and {"029", "030", "031", "032", "033", "034", "035", "036", "037", "038", "039", "040", "041", "042", "043", "044", "045", "046", "047", "048", "049", "050", "051", "052", "053"}.issubset(ups), f"Migration rollback parity broken: missing={missing}"
    return len(ups)


def _verify_pillar1_naming_searchpath_and_dedup(cur):
    cur.execute("""
        SELECT
            (SELECT COUNT(*) FROM information_schema.columns
             WHERE table_schema = ANY(%s) AND (table_name ~ '[A-Z[:space:]-]' OR column_name ~ '[A-Z[:space:]-]')) AS bad_cols,
            (SELECT COUNT(*) FROM pg_indexes
             WHERE schemaname = ANY(%s) AND indexname ~ '[A-Z[:space:]-]') AS bad_idx,
            (SELECT COUNT(*) FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
             WHERE n.nspname = ANY(%s) AND c.conname ~ '[A-Z[:space:]-]') AS bad_con,
            (SELECT COUNT(*) FROM pg_get_keywords() kw
             WHERE kw.catcode = 'R' AND (
                 EXISTS (SELECT 1 FROM information_schema.tables t WHERE t.table_schema = ANY(%s) AND t.table_type = 'BASE TABLE' AND t.table_name = kw.word)
                 OR EXISTS (SELECT 1 FROM information_schema.columns c WHERE c.table_schema = ANY(%s) AND c.column_name = kw.word)
             )) AS reserved_r;
    """, (list(SCHEMAS), list(SCHEMAS), list(SCHEMAS), list(SCHEMAS), list(SCHEMAS)))
    nm = cur.fetchone()
    assert all(int(nm[k]) == 0 for k in ("bad_cols", "bad_idx", "bad_con", "reserved_r")), f"Naming violation: {dict(nm)}"

    cur.execute("""
        SELECT n.nspname || '.' || p.proname AS fn
        FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = ANY(%s) AND p.prokind IN ('f', 'p')
          AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
          AND NOT EXISTS (SELECT 1 FROM unnest(COALESCE(p.proconfig, ARRAY[]::text[])) cfg WHERE starts_with(cfg, 'search_path='));
    """, (list(SCHEMAS),))
    unpinned = [r["fn"] for r in cur.fetchall()]
    assert not unpinned, f"Functions without pinned search_path: {unpinned[:10]}"

    cur.execute("""
        SELECT n.nspname || '.' || t.relname AS tbl, array_agg(c.relname ORDER BY c.relname) AS dups
        FROM pg_index i JOIN pg_class t ON t.oid = i.indrelid JOIN pg_class c ON c.oid = i.indexrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE n.nspname = ANY(%s) AND i.indisvalid
        GROUP BY n.nspname, t.relname, i.indkey::text, COALESCE(pg_get_expr(i.indpred, i.indrelid), '')
        HAVING COUNT(*) > 1;
    """, (list(SCHEMAS),))
    dups = [(r["tbl"], r["dups"]) for r in cur.fetchall()]
    assert not dups, f"Exact duplicate indexes detected: {dups}"

    cur.execute("""
        SELECT nspname FROM pg_namespace WHERE nspname = ANY(%s)
          AND (has_schema_privilege('public', oid, 'CREATE') OR has_schema_privilege('lp_app_tenant', oid, 'CREATE'));
    """, (list(SCHEMAS),))
    unsafe_acl = [r["nspname"] for r in cur.fetchall()]
    assert not unsafe_acl, f"Unsafe CREATE privilege on schemas: {unsafe_acl}"


def _verify_wave25_if_applied(cur) -> str:
    cur.execute("SELECT to_regclass('public.schema_migrations_ledger') AS tbl;")
    if not cur.fetchone()["tbl"]:
        return "w25=pending"
    cur.execute("SELECT 1 FROM public.schema_migrations_ledger WHERE version = '032';")
    if not cur.fetchone():
        return "w25=pending"
    cur.execute(
        "SELECT c.conname FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace "
        "WHERE n.nspname = ANY(%s) AND c.contype = 'f' AND c.convalidated = TRUE AND c.conname = ANY(%s);",
        (list(SCHEMAS), list(EXPECTED_W25_FKS)),
    )
    fks = {r["conname"] for r in cur.fetchall()}
    assert fks == EXPECTED_W25_FKS, f"Missing/unvalidated W25 FKs: {sorted(EXPECTED_W25_FKS - fks)}"
    cur.execute(
        "SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = ANY(%s) AND i.indisvalid = TRUE AND c.relname = ANY(%s);",
        (list(SCHEMAS), list(EXPECTED_W25_INDEXES)),
    )
    idxs = {r["relname"] for r in cur.fetchall()}
    assert idxs == EXPECTED_W25_INDEXES, f"Missing/invalid W25 indexes: {sorted(EXPECTED_W25_INDEXES - idxs)}"
    return f"w25_fks={len(fks)}/14, w25_idx={len(idxs)}/10"


def run_db1_schema_hygiene_indexes_and_timeouts():
    usr, lt, it, sp = _verify_session_mvcc_and_rls_role()
    mig_cnt = _verify_migration_rollback_parity()

    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")
        _verify_pillar1_naming_searchpath_and_dedup(cur)

        cur.execute("""
            SELECT
                (SELECT COUNT(*) FROM information_schema.columns c JOIN information_schema.tables t USING (table_schema, table_name)
                 WHERE c.table_schema = ANY(%s) AND t.table_type='BASE TABLE' AND c.data_type IN ('real','double precision')) AS floats,
                (SELECT COUNT(*) FROM information_schema.columns c JOIN information_schema.tables t USING (table_schema, table_name)
                 WHERE c.table_schema = ANY(%s) AND t.table_type='BASE TABLE' AND c.data_type='timestamp without time zone') AS ts_notz,
                (SELECT COUNT(*) FROM information_schema.columns c JOIN information_schema.tables t USING (table_schema, table_name)
                 WHERE c.table_schema = ANY(%s) AND t.table_type='BASE TABLE' AND c.data_type='numeric'
                   AND (c.numeric_precision IS NULL OR c.numeric_scale IS NULL)) AS unbounded_num,
                (SELECT COUNT(*) FROM information_schema.columns c JOIN information_schema.tables t USING (table_schema, table_name)
                 WHERE c.table_schema = ANY(%s) AND t.table_type='BASE TABLE' AND c.data_type='character') AS bpchar_cols;
        """, (list(SCHEMAS), list(SCHEMAS), list(SCHEMAS), list(SCHEMAS)))
        st = cur.fetchone()
        assert all(int(st[k]) == 0 for k in ("floats", "ts_notz", "unbounded_num", "bpchar_cols")), f"Type hygiene regression: {dict(st)}"

        cur.execute(
            "SELECT conname FROM pg_constraint WHERE connamespace = 'public'::regnamespace "
            "AND contype = 'f' AND convalidated = TRUE AND conname = ANY(%s);",
            (list(EXPECTED_FKS),),
        )
        found_fks = {r["conname"] for r in cur.fetchall()}
        assert found_fks == EXPECTED_FKS, f"Missing/unvalidated W22 FKs: {sorted(EXPECTED_FKS - found_fks)}"

        cur.execute(
            "SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname = 'public' AND i.indisvalid = TRUE AND c.relname = ANY(%s);",
            (list(EXPECTED_INDEXES),),
        )
        found_idx = {r["relname"] for r in cur.fetchall()}
        assert found_idx == EXPECTED_INDEXES, f"Missing/invalid W22 indexes: {sorted(EXPECTED_INDEXES - found_idx)}"

        cur.execute("""
            SELECT n.nspname || '.' || c.relname AS fq
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE c.relkind = 'r' AND n.nspname = ANY(%s)
              AND EXISTS (SELECT 1 FROM information_schema.columns col
                          WHERE col.table_schema = n.nspname AND col.table_name = c.relname AND col.column_name = 'tenant_id')
              AND (NOT c.relrowsecurity OR NOT c.relforcerowsecurity);
        """, (list(SCHEMAS),))
        weak_rls = [r["fq"] for r in cur.fetchall()]
        assert not weak_rls, f"Tables missing ENABLE+FORCE RLS: {weak_rls}"

        w25_tag = _verify_wave25_if_applied(cur)
        w26_tag = verify_wave26_if_applied(cur)
        w27_tag = verify_wave27_if_applied(cur)
        w28_tag = verify_wave28_if_applied(cur)

    return f"role={usr}(lock={lt},idle={it},sp={sp}), fns_pinned=100%, dup_idx=0, fks=6/6, idx=13/13, {w25_tag}, {w26_tag}, {w27_tag}, {w28_tag}, force_rls=100%, migs={mig_cnt}/{mig_cnt}"
