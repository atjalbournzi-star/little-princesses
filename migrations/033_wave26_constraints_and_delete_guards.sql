-- migrations/033_wave26_constraints_and_delete_guards.sql
-- Wave 26: Hard-DB Data Integrity Shield
--   1) Convert 5 financial/legal ON DELETE CASCADE FKs to ON DELETE RESTRICT
--   2) Add & validate 20 CHECK constraints across previously unchecked tables
--   3) Enforce NOT NULL on 30 critical columns with safe default-preserving backfill
--   4) Add 13 partial leading B-Tree indexes for unindexed user-reference FKs
-- 100% Idempotent & Compatible with PostgreSQL 15 (CI Gate 7) and PostgreSQL 17.6 (Supabase)

-- 1. Convert 5 critical financial/legal FKs from ON DELETE CASCADE -> ON DELETE RESTRICT
DO $$
DECLARE
    rec RECORD;
    cur_del "char";
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('journal_entry_lines', 'journal_entry_lines_entry_id_fkey',     'entry_id',       'public.journal_entries(id)'),
            ('order_items',         'order_items_order_id_fkey',             'order_id',       'public.orders(id)'),
            ('purchase_items',      'purchase_items_purchase_id_fkey',       'purchase_id',    'public.purchases(id)'),
            ('payroll_items',       'payroll_items_payroll_run_id_fkey',     'payroll_run_id', 'public.payroll_runs(id)'),
            ('tax_notes',           'tax_notes_tenant_id_fkey',              'tenant_id',      'public.tenants(id)')
        ) AS t(tbl, cname, col, ref_target)
    LOOP
        IF to_regclass(format('public.%I', rec.tbl)) IS NOT NULL THEN
            SELECT c.confdeltype INTO cur_del
            FROM pg_constraint c
            JOIN pg_class cl ON cl.oid = c.conrelid
            JOIN pg_namespace ns ON ns.oid = cl.relnamespace
            WHERE ns.nspname = 'public' AND cl.relname = rec.tbl AND c.conname = rec.cname AND c.contype = 'f';

            IF cur_del IS DISTINCT FROM 'r' THEN
                EXECUTE format('ALTER TABLE public.%I DROP CONSTRAINT IF EXISTS %I', rec.tbl, rec.cname);
                EXECUTE format(
                    'ALTER TABLE public.%I ADD CONSTRAINT %I FOREIGN KEY (%I) REFERENCES %s ON DELETE RESTRICT NOT VALID',
                    rec.tbl, rec.cname, rec.col, rec.ref_target
                );
                EXECUTE format('ALTER TABLE public.%I VALIDATE CONSTRAINT %I', rec.tbl, rec.cname);
            END IF;
        END IF;
    END LOOP;
END $$;

-- 2. Add & Validate 20 CHECK constraints (NOT VALID -> VALIDATE CONSTRAINT, idempotent)
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('currencies',                'chk_w26_currencies_rate_positive',  'exchange_rate > 0'),
            ('fiscal_periods',            'chk_w26_fiscal_periods_date_range', 'end_date >= start_date'),
            ('users',                     'chk_w26_users_role_ssot',           'role IN (''platform_super_admin'',''admin'',''accountant'',''workshop_manager'',''data_entry'',''sales_rep'',''tailor'')'),
            ('number_sequences',          'chk_w26_num_seq_valid',             'current_number >= 0 AND padding >= 1 AND padding <= 20'),
            ('products',                  'chk_w26_products_pricing_nonneg',   'base_price >= 0 AND cost_price >= 0 AND COALESCE(labor_cost,0) >= 0 AND COALESCE(packaging_cost,0) >= 0 AND COALESCE(fabric_cost,0) >= 0 AND COALESCE(min_stock,0) >= 0'),
            ('production_orders',         'chk_w26_po_progress_wages_dates',   'COALESCE(progress,0) >= 0 AND COALESCE(progress,0) <= 100 AND COALESCE(pieces_count,1) > 0 AND COALESCE(tailor_wage,0) >= 0 AND COALESCE(cutter_wage,0) >= 0 AND COALESCE(embroiderer_wage,0) >= 0 AND COALESCE(finisher_wage,0) >= 0 AND COALESCE(packager_wage,0) >= 0 AND COALESCE(total_amount,0) >= 0 AND COALESCE(deposit_amount,0) >= 0 AND (quality_score IS NULL OR quality_score >= 0) AND (due_date IS NULL OR start_date IS NULL OR due_date >= start_date)'),
            ('order_stages',              'chk_w26_order_stages_wages_qa',     'COALESCE(wage,0) >= 0 AND COALESCE(rate,0) >= 0 AND COALESCE(stage_fee,0) >= 0 AND (qa_score IS NULL OR (qa_score >= 0 AND qa_score <= 100))'),
            ('employees',                 'chk_w26_employees_salary_nonneg',   'salary >= 0'),
            ('employee_advances',         'chk_w26_emp_advances_valid',        'amount > 0 AND (remaining_amount IS NULL OR (remaining_amount >= 0 AND remaining_amount <= amount))'),
            ('payroll',                   'chk_w26_payroll_amounts_nonneg',    'basic_salary >= 0 AND allowances >= 0 AND deductions >= 0 AND COALESCE(net_salary,0) >= 0 AND COALESCE(pieces_count,0) >= 0'),
            ('payroll_runs',              'chk_w26_payroll_runs_totals_nonneg','COALESCE(total_gross,0) >= 0 AND COALESCE(total_deductions,0) >= 0 AND COALESCE(total_net,0) >= 0'),
            ('payroll_items',             'chk_w26_payroll_items_amounts_nonneg','COALESCE(base_amount,0) >= 0 AND COALESCE(piece_rate_total,0) >= 0 AND COALESCE(incentives,0) >= 0 AND COALESCE(deductions,0) >= 0 AND COALESCE(advances_recovered,0) >= 0 AND COALESCE(net_payable,0) >= 0 AND COALESCE(pieces_count,0) >= 0'),
            ('tailor_commissions',        'chk_w26_tailor_comm_valid',         'COALESCE(wage_amount,0) >= 0 AND COALESCE(pieces_count,1) > 0 AND (quality_score IS NULL OR quality_score >= 0)'),
            ('customer_material_custody', 'chk_w26_custody_qty_valid',         'received_qty > 0 AND COALESCE(leftover_returned_qty,0) >= 0 AND COALESCE(leftover_returned_qty,0) <= received_qty'),
            ('fitting_alterations',       'chk_w26_fitting_charge_nonneg',     'COALESCE(charge_amount,0) >= 0 AND (target_date IS NULL OR ticket_date IS NULL OR target_date >= ticket_date)'),
            ('quality_inspections',       'chk_w26_qi_counts_valid',           'quantity_checked >= 0 AND quantity_passed >= 0 AND quantity_failed >= 0 AND (quantity_passed + quantity_failed) <= quantity_checked'),
            ('quality_defects',           'chk_w26_qd_qty_costs_valid',        'COALESCE(affected_quantity,1) > 0 AND COALESCE(rework_cost,0) >= 0 AND COALESCE(waste_cost,0) >= 0 AND COALESCE(return_cost,0) >= 0 AND COALESCE(total_cost,0) >= 0'),
            ('quality_returns',           'chk_w26_qr_amounts_nonneg',         'COALESCE(refund_amount,0) >= 0 AND COALESCE(replacement_cost,0) >= 0'),
            ('quality_evaluations',       'chk_w26_qe_scores_valid',           'score >= 0 AND max_score > 0 AND score <= max_score AND percentage >= 0 AND percentage <= 100 AND cost >= 0'),
            ('customers',                 'chk_w26_customers_nonneg',          'COALESCE(children_count,0) >= 0 AND COALESCE(total_amount,0) >= 0 AND COALESCE(deposit_amount,0) >= 0 AND COALESCE(paid_amount,0) >= 0')
        ) AS t(tbl, cname, expr)
    LOOP
        IF to_regclass(format('public.%I', rec.tbl)) IS NOT NULL
           AND NOT EXISTS (
               SELECT 1 FROM pg_constraint c
               JOIN pg_class cl ON cl.oid = c.conrelid
               JOIN pg_namespace ns ON ns.oid = cl.relnamespace
               WHERE ns.nspname = 'public' AND cl.relname = rec.tbl AND c.conname = rec.cname
           )
        THEN
            EXECUTE format('ALTER TABLE public.%I ADD CONSTRAINT %I CHECK (%s) NOT VALID', rec.tbl, rec.cname, rec.expr);
            EXECUTE format('ALTER TABLE public.%I VALIDATE CONSTRAINT %I', rec.tbl, rec.cname);
        END IF;
    END LOOP;
END $$;

-- 3. Enforce NOT NULL on 30 critical columns (safe backfill only if NULL exists)
DO $$
DECLARE
    rec RECORD;
    is_null TEXT;
    has_null BOOLEAN;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('orders',               'status',        '''Active'''),
            ('journal_entries',      'status',        '''Posted'''),
            ('payments',             'status',        '''Confirmed'''),
            ('expenses',             'status',        '''Paid'''),
            ('expenses',             'tax_amount',    '0.0000'),
            ('expense_transactions', 'status',        '''draft'''),
            ('expense_transactions', 'currency',      '''YER'''),
            ('expense_transactions', 'exchange_rate', '1.000000'),
            ('expense_transactions', 'amount',        '0.0000'),
            ('expense_transactions', 'tax_amount',    '0.0000'),
            ('expense_transactions', 'created_at',    'CURRENT_TIMESTAMP'),
            ('customers',            'status',        '''Active'''),
            ('products',             'status',        '''Active'''),
            ('production_orders',    'status',        '''In Progress'''),
            ('production_orders',    'stage',         '''Preparation'''),
            ('order_stages',         'status',        '''Pending'''),
            ('order_stages',         'created_at',    'CURRENT_TIMESTAMP'),
            ('payroll',              'status',        '''Draft'''),
            ('payroll_runs',         'status',        '''معلق'''),
            ('payroll_runs',         'currency',      '''YER'''),
            ('payroll_runs',         'created_at',    'CURRENT_TIMESTAMP'),
            ('payroll_items',        'created_at',    'CURRENT_TIMESTAMP'),
            ('employee_advances',    'status',        '''active'''),
            ('employee_advances',    'currency',      '''YER'''),
            ('employee_advances',    'created_at',    'CURRENT_TIMESTAMP'),
            ('tenants',              'status',        '''active'''),
            ('tenants',              'currency',      '''YER'''),
            ('warehouses',           'created_at',    'CURRENT_TIMESTAMP'),
            ('cost_centers',         'created_at',    'CURRENT_TIMESTAMP'),
            ('product_categories',   'created_at',    'CURRENT_TIMESTAMP')
        ) AS t(tbl, col, fallback_expr)
    LOOP
        SELECT is_nullable INTO is_null
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = rec.tbl AND column_name = rec.col;

        IF is_null = 'YES' THEN
            EXECUTE format('SELECT EXISTS (SELECT 1 FROM public.%I WHERE %I IS NULL)', rec.tbl, rec.col) INTO has_null;
            IF has_null THEN
                EXECUTE format('UPDATE public.%I SET %I = %s WHERE %I IS NULL', rec.tbl, rec.col, rec.fallback_expr, rec.col);
            END IF;
            EXECUTE format('ALTER TABLE public.%I ALTER COLUMN %I SET NOT NULL', rec.tbl, rec.col);
        END IF;
    END LOOP;
END $$;

-- 4. Add 13 partial leading B-Tree indexes for unindexed user-reference FKs
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('asset_depreciation_entries', 'created_by',  'idx_fk_w26_ade_created_by'),
            ('bank_reconciliations',       'created_by',  'idx_fk_w26_bank_recon_created_by'),
            ('chart_of_accounts',          'created_by',  'idx_fk_w26_coa_created_by'),
            ('cheques',                    'created_by',  'idx_fk_w26_cheques_created_by'),
            ('customers',                  'created_by',  'idx_fk_w26_customers_created_by'),
            ('expense_transactions',       'approved_by', 'idx_fk_w26_exp_tx_approved_by'),
            ('expenses',                   'created_by',  'idx_fk_w26_expenses_created_by'),
            ('fixed_assets',               'created_by',  'idx_fk_w26_fixed_assets_created_by'),
            ('inventory_transactions',     'created_by',  'idx_fk_w26_inv_txns_created_by'),
            ('journal_entries',            'created_by',  'idx_fk_w26_je_created_by'),
            ('orders',                     'created_by',  'idx_fk_w26_orders_created_by'),
            ('payments',                   'created_by',  'idx_fk_w26_payments_created_by'),
            ('products',                   'created_by',  'idx_fk_w26_products_created_by')
        ) AS t(tbl, col, iname)
    LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = rec.tbl AND column_name = rec.col
        ) THEN
            EXECUTE format(
                'CREATE INDEX IF NOT EXISTS %I ON public.%I (%I) WHERE %I IS NOT NULL',
                rec.iname, rec.tbl, rec.col, rec.col
            );
        END IF;
    END LOOP;
END $$;
