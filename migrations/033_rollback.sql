-- migrations/033_rollback.sql
-- Symmetric rollback for Wave 26 (PG15 Gate 7 & PG17.6 compatible)

-- 1. Drop 13 partial FK indexes
DROP INDEX IF EXISTS public.idx_fk_w26_products_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_payments_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_orders_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_je_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_inv_txns_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_fixed_assets_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_expenses_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_exp_tx_approved_by;
DROP INDEX IF EXISTS public.idx_fk_w26_customers_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_cheques_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_coa_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_bank_recon_created_by;
DROP INDEX IF EXISTS public.idx_fk_w26_ade_created_by;

-- 2. Revert NOT NULL on the 30 columns hardened in Wave 26
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('product_categories',   'created_at'),
            ('cost_centers',         'created_at'),
            ('warehouses',           'created_at'),
            ('tenants',              'currency'),
            ('tenants',              'status'),
            ('employee_advances',    'created_at'),
            ('employee_advances',    'currency'),
            ('employee_advances',    'status'),
            ('payroll_items',        'created_at'),
            ('payroll_runs',         'created_at'),
            ('payroll_runs',         'currency'),
            ('payroll_runs',         'status'),
            ('payroll',              'status'),
            ('order_stages',         'created_at'),
            ('order_stages',         'status'),
            ('production_orders',    'stage'),
            ('production_orders',    'status'),
            ('products',             'status'),
            ('customers',            'status'),
            ('expense_transactions', 'created_at'),
            ('expense_transactions', 'tax_amount'),
            ('expense_transactions', 'amount'),
            ('expense_transactions', 'exchange_rate'),
            ('expense_transactions', 'currency'),
            ('expense_transactions', 'status'),
            ('expenses',             'tax_amount'),
            ('expenses',             'status'),
            ('payments',             'status'),
            ('journal_entries',      'status'),
            ('orders',               'status')
        ) AS t(tbl, col)
    LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = rec.tbl AND column_name = rec.col
        ) THEN
            EXECUTE format('ALTER TABLE public.%I ALTER COLUMN %I DROP NOT NULL', rec.tbl, rec.col);
        END IF;
    END LOOP;
END $$;

-- 3. Drop all 20 Wave 26 CHECK constraints
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('customers',                 'chk_w26_customers_nonneg'),
            ('quality_evaluations',       'chk_w26_qe_scores_valid'),
            ('quality_returns',           'chk_w26_qr_amounts_nonneg'),
            ('quality_defects',           'chk_w26_qd_qty_costs_valid'),
            ('quality_inspections',       'chk_w26_qi_counts_valid'),
            ('fitting_alterations',       'chk_w26_fitting_charge_nonneg'),
            ('customer_material_custody', 'chk_w26_custody_qty_valid'),
            ('tailor_commissions',        'chk_w26_tailor_comm_valid'),
            ('payroll_items',             'chk_w26_payroll_items_amounts_nonneg'),
            ('payroll_runs',              'chk_w26_payroll_runs_totals_nonneg'),
            ('payroll',                   'chk_w26_payroll_amounts_nonneg'),
            ('employee_advances',         'chk_w26_emp_advances_valid'),
            ('employees',                 'chk_w26_employees_salary_nonneg'),
            ('order_stages',              'chk_w26_order_stages_wages_qa'),
            ('production_orders',         'chk_w26_po_progress_wages_dates'),
            ('products',                  'chk_w26_products_pricing_nonneg'),
            ('number_sequences',          'chk_w26_num_seq_valid'),
            ('users',                     'chk_w26_users_role_ssot'),
            ('fiscal_periods',            'chk_w26_fiscal_periods_date_range'),
            ('currencies',                'chk_w26_currencies_rate_positive')
        ) AS t(tbl, cname)
    LOOP
        IF to_regclass(format('public.%I', rec.tbl)) IS NOT NULL THEN
            EXECUTE format('ALTER TABLE public.%I DROP CONSTRAINT IF EXISTS %I', rec.tbl, rec.cname);
        END IF;
    END LOOP;
END $$;

-- 4. Restore the 5 FKs back to ON DELETE CASCADE
DO $$
DECLARE
    rec RECORD;
    cur_del "char";
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('tax_notes',           'tax_notes_tenant_id_fkey',              'tenant_id',      'public.tenants(id)'),
            ('payroll_items',       'payroll_items_payroll_run_id_fkey',     'payroll_run_id', 'public.payroll_runs(id)'),
            ('purchase_items',      'purchase_items_purchase_id_fkey',       'purchase_id',    'public.purchases(id)'),
            ('order_items',         'order_items_order_id_fkey',             'order_id',       'public.orders(id)'),
            ('journal_entry_lines', 'journal_entry_lines_entry_id_fkey',     'entry_id',       'public.journal_entries(id)')
        ) AS t(tbl, cname, col, ref_target)
    LOOP
        IF to_regclass(format('public.%I', rec.tbl)) IS NOT NULL THEN
            SELECT c.confdeltype INTO cur_del
            FROM pg_constraint c
            JOIN pg_class cl ON cl.oid = c.conrelid
            JOIN pg_namespace ns ON ns.oid = cl.relnamespace
            WHERE ns.nspname = 'public' AND cl.relname = rec.tbl AND c.conname = rec.cname AND c.contype = 'f';

            IF cur_del = 'r' THEN
                EXECUTE format('ALTER TABLE public.%I DROP CONSTRAINT IF EXISTS %I', rec.tbl, rec.cname);
                EXECUTE format(
                    'ALTER TABLE public.%I ADD CONSTRAINT %I FOREIGN KEY (%I) REFERENCES %s ON DELETE CASCADE NOT VALID',
                    rec.tbl, rec.cname, rec.col, rec.ref_target
                );
                EXECUTE format('ALTER TABLE public.%I VALIDATE CONSTRAINT %I', rec.tbl, rec.cname);
            END IF;
        END IF;
    END LOOP;
END $$;
