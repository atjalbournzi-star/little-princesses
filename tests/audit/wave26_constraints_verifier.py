# tests/audit/wave26_constraints_verifier.py
# Wave 26 Hard-DB Data Integrity Verifier (Read-Only Catalog Checks + Rollback-Only Enforcement Probes)
# Architectural Standards: Strictly <= 220 lines, 100% Zero-Pollution

import psycopg2
from services.pg.db_pool import get_db_cursor

EXPECTED_W26_RESTRICT_FKS = {
    "journal_entry_lines_entry_id_fkey",
    "order_items_order_id_fkey",
    "purchase_items_purchase_id_fkey",
    "payroll_items_payroll_run_id_fkey",
    "tax_notes_tenant_id_fkey",
}

EXPECTED_W26_CHECKS = {
    "chk_w26_currencies_rate_positive", "chk_w26_fiscal_periods_date_range",
    "chk_w26_users_role_ssot", "chk_w26_num_seq_valid",
    "chk_w26_products_pricing_nonneg", "chk_w26_po_progress_wages_dates",
    "chk_w26_order_stages_wages_qa", "chk_w26_employees_salary_nonneg",
    "chk_w26_emp_advances_valid", "chk_w26_payroll_amounts_nonneg",
    "chk_w26_payroll_runs_totals_nonneg", "chk_w26_payroll_items_amounts_nonneg",
    "chk_w26_tailor_comm_valid", "chk_w26_custody_qty_valid",
    "chk_w26_fitting_charge_nonneg", "chk_w26_qi_counts_valid",
    "chk_w26_qd_qty_costs_valid", "chk_w26_qr_amounts_nonneg",
    "chk_w26_qe_scores_valid", "chk_w26_customers_nonneg",
}

EXPECTED_W26_NOT_NULL = {
    ("orders", "status"), ("journal_entries", "status"), ("payments", "status"),
    ("expenses", "status"), ("expenses", "tax_amount"),
    ("expense_transactions", "status"), ("expense_transactions", "currency"),
    ("expense_transactions", "exchange_rate"), ("expense_transactions", "amount"),
    ("expense_transactions", "tax_amount"), ("expense_transactions", "created_at"),
    ("customers", "status"), ("products", "status"),
    ("production_orders", "status"), ("production_orders", "stage"),
    ("order_stages", "status"), ("order_stages", "created_at"),
    ("payroll", "status"), ("payroll_runs", "status"), ("payroll_runs", "currency"),
    ("payroll_runs", "created_at"), ("payroll_items", "created_at"),
    ("employee_advances", "status"), ("employee_advances", "currency"),
    ("employee_advances", "created_at"), ("tenants", "status"), ("tenants", "currency"),
    ("warehouses", "created_at"), ("cost_centers", "created_at"),
    ("product_categories", "created_at"),
}

EXPECTED_W26_INDEX_SPECS = (
    ("asset_depreciation_entries", "created_by",  "idx_fk_w26_ade_created_by"),
    ("bank_reconciliations",       "created_by",  "idx_fk_w26_bank_recon_created_by"),
    ("chart_of_accounts",          "created_by",  "idx_fk_w26_coa_created_by"),
    ("cheques",                    "created_by",  "idx_fk_w26_cheques_created_by"),
    ("customers",                  "created_by",  "idx_fk_w26_customers_created_by"),
    ("expense_transactions",       "approved_by", "idx_fk_w26_exp_tx_approved_by"),
    ("expenses",                   "created_by",  "idx_fk_w26_expenses_created_by"),
    ("fixed_assets",               "created_by",  "idx_fk_w26_fixed_assets_created_by"),
    ("inventory_transactions",     "created_by",  "idx_fk_w26_inv_txns_created_by"),
    ("journal_entries",            "created_by",  "idx_fk_w26_je_created_by"),
    ("orders",                     "created_by",  "idx_fk_w26_orders_created_by"),
    ("payments",                   "created_by",  "idx_fk_w26_payments_created_by"),
    ("products",                   "created_by",  "idx_fk_w26_products_created_by"),
)


def verify_wave26_if_applied(cur) -> str:
    """Strictly read-only catalog verification called inside DB1."""
    cur.execute("SELECT to_regclass('public.schema_migrations_ledger') AS tbl;")
    if not cur.fetchone()["tbl"]:
        return "w26=pending"
    cur.execute("SELECT 1 FROM public.schema_migrations_ledger WHERE version = '033';")
    if not cur.fetchone():
        return "w26=pending"

    cur.execute(
        "SELECT conname FROM pg_constraint WHERE connamespace = 'public'::regnamespace "
        "AND contype = 'f' AND confdeltype = 'r' AND convalidated = TRUE AND conname = ANY(%s);",
        (list(EXPECTED_W26_RESTRICT_FKS),),
    )
    rfks = {r["conname"] for r in cur.fetchall()}
    assert rfks == EXPECTED_W26_RESTRICT_FKS, f"W26 RESTRICT FKs mismatch: {sorted(EXPECTED_W26_RESTRICT_FKS - rfks)}"

    cur.execute(
        "SELECT conname FROM pg_constraint WHERE connamespace = 'public'::regnamespace "
        "AND contype = 'c' AND convalidated = TRUE AND conname = ANY(%s);",
        (list(EXPECTED_W26_CHECKS),),
    )
    chks = {r["conname"] for r in cur.fetchall()}
    assert chks == EXPECTED_W26_CHECKS, f"W26 CHECKs missing/unvalidated: {sorted(EXPECTED_W26_CHECKS - chks)}"

    cur.execute(
        "SELECT table_name, column_name, is_nullable FROM information_schema.columns "
        "WHERE table_schema = 'public';"
    )
    all_cols = cur.fetchall()
    existing_cols = {(r["table_name"], r["column_name"]) for r in all_cols}
    nn_live = {(r["table_name"], r["column_name"]) for r in all_cols if r["is_nullable"] == "NO"}
    missing_nn = sorted(EXPECTED_W26_NOT_NULL - nn_live)
    assert not missing_nn, f"W26 NOT NULL columns missing: {missing_nn}"

    expected_idxs = {iname for tbl, col, iname in EXPECTED_W26_INDEX_SPECS if (tbl, col) in existing_cols}
    assert len(expected_idxs) >= 12, f"Unexpectedly few W26 FK index targets: {len(expected_idxs)}"
    cur.execute(
        "SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
        "JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND i.indisvalid = TRUE AND c.relname = ANY(%s);",
        (list(expected_idxs),),
    )
    idxs = {r["relname"] for r in cur.fetchall()}
    assert idxs == expected_idxs, f"W26 FK indexes missing: {sorted(expected_idxs - idxs)}"

    return f"w26_restrict={len(rfks)}/5, w26_chk={len(chks)}/20, w26_nn=30/30, w26_idx={len(idxs)}/{len(expected_idxs)}"


def verify_wave26_live_enforcement() -> str:
    """Proves PostgreSQL rejects bad writes inside an auto-rolled-back transaction (0 pollution)."""
    probes = [
        ("invalid_role", "INSERT INTO public.users (id, username, password_hash, full_name, role) VALUES ('W26-U1', 'w26_bad_role', 'x', 'Bad', 'super_hacker');"),
        ("neg_currency_rate", "INSERT INTO public.currencies (code, name, symbol, exchange_rate) VALUES ('W26', 'BadCur', 'X', -1);"),
        ("bad_period_dates", "INSERT INTO public.fiscal_periods (period_key, start_date, end_date) VALUES ('2099-99', '2099-12-31', '2099-01-01');"),
        ("neg_employee_salary", "INSERT INTO public.employees (id, name, role, salary, currency) VALUES ('W26-E1', 'BadEmp', 'tailor', -50, 'YER');"),
        ("adv_rem_gt_amount", "INSERT INTO public.employee_advances (id, amount, remaining_amount) VALUES ('W26-A1', 100, 150);"),
        ("null_customer_status", "INSERT INTO public.customers (id, name, phone, status) VALUES ('W26-C1', 'NullStat', '0000000000', NULL);"),
        ("qi_passed_gt_checked", "INSERT INTO public.quality_inspections (id, quantity_checked, quantity_passed, quantity_failed, inspection_result) VALUES ('W26-Q1', 2, 3, 0, 'Pass');"),
    ]
    blocked = 0
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        for idx, (label, sql) in enumerate(probes, 1):
            cur.execute(f"SAVEPOINT sp_w26_{idx};")
            try:
                cur.execute(sql)
                raise AssertionError(f"Wave 26 probe FAILED (bad write accepted): {label}")
            except psycopg2.Error:
                cur.execute(f"ROLLBACK TO SAVEPOINT sp_w26_{idx};")
                blocked += 1
    return f"LIVE_ENFORCEMENT_PROBES={blocked}/{len(probes)} BLOCKED (ZERO_POLLUTION)"
