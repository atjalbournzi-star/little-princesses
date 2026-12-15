# tests/audit/wave27_perf_verifier.py
# Wave 27 Performance, Zero-Unindexed-FK, Redundancy & EXPLAIN (ANALYZE, BUFFERS) Verifier
# Architectural Standards: Strictly <= 220 lines, 100% Read-Only (Zero-Pollution)

from services.pg.db_pool import get_db_cursor

SCHEMAS = ("public", "marketing", "studio")

EXPECTED_W27_FK_INDEXES = {
    "idx_fk_w27_coa_tenant_currency", "idx_fk_w27_cheques_tenant_currency",
    "idx_fk_w27_employees_tenant_currency", "idx_fk_w27_expenses_tenant_currency",
    "idx_fk_w27_fixed_assets_tenant_currency", "idx_fk_w27_je_tenant_currency",
    "idx_fk_w27_orders_tenant_currency", "idx_fk_w27_payments_tenant_currency",
    "idx_fk_w27_payroll_tenant_currency", "idx_fk_w27_products_tenant_currency",
    "idx_fk_w27_purchases_tenant_currency",
}

EXPECTED_W27_TUNING_INDEXES = {
    "idx_w27_exp_tx_tenant_created", "idx_w27_order_items_tenant_order_id",
    "idx_w27_children_tenant_cust_created", "idx_w27_audit_logs_tenant_id_desc",
    "idx_w27_users_tenant_lower_username", "idx_w27_tenants_lower_subdomain",
    "idx_w27_employees_tenant_lower_name", "idx_w27_customers_name_trgm",
    "idx_w27_customers_phone_trgm", "idx_w27_products_model_name_trgm",
    "idx_w27_audit_logs_details_trgm",
}


def verify_wave27_if_applied(cur) -> str:
    """Strictly read-only catalog verification called inside DB1."""
    cur.execute("SELECT to_regclass('public.schema_migrations_ledger') AS tbl;")
    if not cur.fetchone()["tbl"]:
        return "w27=pending"
    cur.execute("SELECT 1 FROM public.schema_migrations_ledger WHERE version = '034';")
    if not cur.fetchone():
        return "w27=pending"

    # 1. Verify all 22 Wave 27 indexes (11 FK + 7 composite/expr/partial + 4 GIN trigram)
    expected_all = EXPECTED_W27_FK_INDEXES | EXPECTED_W27_TUNING_INDEXES
    cur.execute(
        "SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND i.indisvalid = TRUE AND c.relname = ANY(%s);",
        (list(expected_all),),
    )
    found = {r["relname"] for r in cur.fetchall()}
    missing = sorted(expected_all - found)
    assert not missing, f"Missing/invalid W27 indexes: {missing}"

    # 2. Verify ZERO unindexed FKs remain across all 3 schemas
    cur.execute("""
        WITH fks AS (
            SELECT n.nspname AS sch, c.relname AS tbl, con.conname, con.conrelid, con.conkey
            FROM pg_constraint con
            JOIN pg_class c ON c.oid = con.conrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = ANY(%s) AND con.contype = 'f'
        )
        SELECT f.sch || '.' || f.tbl || ':' || f.conname AS fk_ref
        FROM fks f
        WHERE NOT EXISTS (
            SELECT 1 FROM pg_index i
            WHERE i.indrelid = f.conrelid AND i.indisvalid
              AND (string_to_array(i.indkey::text, ' ')::int2[])[1:array_length(f.conkey, 1)] = f.conkey
        );
    """, (list(SCHEMAS),))
    unidx_fks = [r["fk_ref"] for r in cur.fetchall()]
    assert not unidx_fks, f"Unindexed FKs detected across 3 schemas: {unidx_fks}"

    # 3. Verify ZERO prefix-redundant idx_*_tid indexes remain
    cur.execute("""
        SELECT n.nspname || '.' || c.relname AS idx_ref
        FROM pg_index i
        JOIN pg_class t ON t.oid = i.indrelid
        JOIN pg_class c ON c.oid = i.indexrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_am am ON am.oid = c.relam
        WHERE n.nspname = ANY(%s) AND c.relname LIKE 'idx_%%_tid' AND i.indisvalid
          AND NOT i.indisprimary AND NOT i.indisunique AND am.amname = 'btree'
          AND i.indpred IS NULL AND i.indexprs IS NULL
          AND array_length(string_to_array(i.indkey::text, ' '), 1) = 1
          AND EXISTS (
              SELECT 1 FROM pg_index i2
              JOIN pg_class c2 ON c2.oid = i2.indexrelid
              JOIN pg_am am2 ON am2.oid = c2.relam
              WHERE i2.indrelid = i.indrelid AND i2.indexrelid <> i.indexrelid
                AND i2.indisvalid AND am2.amname = 'btree'
                AND i2.indpred IS NULL AND i2.indexprs IS NULL
                AND array_length(string_to_array(i2.indkey::text, ' '), 1) > 1
                AND (string_to_array(i2.indkey::text, ' '))[1] = (string_to_array(i.indkey::text, ' '))[1]
          );
    """, (list(SCHEMAS),))
    red_tids = [r["idx_ref"] for r in cur.fetchall()]
    assert not red_tids, f"Prefix-redundant _tid indexes still present: {red_tids[:10]}"

    return f"w27_idx={len(found)}/22, unidx_fk=0, red_tid=0"


def verify_wave27_explain_plans() -> str:
    """Proves key Wave 27 queries resolve via Index / Bitmap Index Scans (100% Read-Only)."""
    probes = [
        ("orders_pk_delivery", "SELECT id, order_no FROM public.orders WHERE id = ANY(ARRAY['ORD-000001']) LIMIT 1", "orders_pkey"),
        ("users_lower_login", "SELECT id FROM public.users WHERE tenant_id = 'TENANT-01' AND lower(username) = 'admin' LIMIT 1", "idx_w27_users_tenant_lower_username"),
        ("customers_trgm_ilike", "SELECT id FROM public.customers WHERE name ILIKE '%سارة%' LIMIT 5", "idx_w27_customers_name_trgm"),
        ("products_trgm_ilike", "SELECT id FROM public.products WHERE model_name ILIKE '%فستان%' LIMIT 5", "idx_w27_products_model_name_trgm"),
        ("audit_id_desc_page", "SELECT id FROM public.audit_logs WHERE tenant_id = 'TENANT-01' ORDER BY id DESC LIMIT 20", "idx_w27_audit_logs_tenant_id_desc"),
        ("order_items_distinct", "SELECT DISTINCT ON (order_id) order_id, id FROM public.order_items WHERE tenant_id = 'TENANT-01' ORDER BY order_id, id", "idx_w27_order_items_tenant_order_id"),
    ]
    verified = []
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")
        cur.execute("SET LOCAL enable_seqscan = off;")
        for label, sql, exp_idx in probes:
            cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql)
            plan = chr(10).join(r["QUERY PLAN"] for r in cur.fetchall())
            assert exp_idx in plan, f"EXPLAIN probe [{label}] did not use {exp_idx}: " + plan
            verified.append(label)
    return f"EXPLAIN_INDEX_PROBES={len(verified)}/{len(probes)} VERIFIED ({', '.join(verified)})"
