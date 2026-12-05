-- migrations/021_rollback.sql
-- Rollback for Wave 10B: Multi-Tenancy Foundation & PostgreSQL RLS
BEGIN;

-- 1. Drop Wave 10B RLS policies & revert views security_invoker
DO $$
DECLARE r RECORD;
BEGIN
    FOR r IN SELECT schemaname AS sch, viewname AS vw FROM pg_views WHERE schemaname IN ('public', 'marketing', 'studio') LOOP
        EXECUTE format('ALTER VIEW %I.%I SET (security_invoker = false)', r.sch, r.vw);
    END LOOP;
    FOR r IN
        SELECT n.nspname AS sch, c.relname AS tbl
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind = 'r' AND n.nspname IN ('public', 'marketing', 'studio')
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON %I.%I', r.sch, r.tbl);
        EXECUTE format('DROP POLICY IF EXISTS lp_tenant_self_read ON %I.%I', r.sch, r.tbl);
        EXECUTE format('ALTER TABLE %I.%I NO FORCE ROW LEVEL SECURITY', r.sch, r.tbl);
    END LOOP;
END $$;

-- 2. Revert 9 standalone UNIQUE indexes
DROP INDEX IF EXISTS marketing.idx_marketing_attribution_camp_model;
CREATE UNIQUE INDEX idx_marketing_attribution_camp_model ON marketing.attribution_records USING btree (campaign_id, model_type);
DROP INDEX IF EXISTS marketing.idx_marketing_raw_events_idempotency;
CREATE UNIQUE INDEX idx_marketing_raw_events_idempotency ON marketing.raw_platform_events USING btree (idempotency_key) WHERE (idempotency_key IS NOT NULL);
DROP INDEX IF EXISTS public.uq_asset_depreciation_asset_period_posted;
CREATE UNIQUE INDEX uq_asset_depreciation_asset_period_posted ON public.asset_depreciation_entries USING btree (asset_id, period_key) WHERE ((status)::text = 'Posted'::text);
DROP INDEX IF EXISTS public.uq_bsl_matched_jline;
CREATE UNIQUE INDEX uq_bsl_matched_jline ON public.bank_statement_lines USING btree (matched_journal_line_id) WHERE (matched_journal_line_id IS NOT NULL);
DROP INDEX IF EXISTS public.uq_journal_entries_active_doc_ref;
CREATE UNIQUE INDEX uq_journal_entries_active_doc_ref ON public.journal_entries USING btree (ref_type, ref_id) WHERE (((status)::text = 'Posted'::text) AND (ref_id IS NOT NULL) AND ((ref_id)::text <> ''::text) AND ((ref_type)::text = ANY ((ARRAY['Purchase'::character varying, 'POSSale'::character varying, 'POSCOGS'::character varying, 'POSReturn'::character varying, 'SalesDelivery'::character varying, 'Expense'::character varying])::text[])));
DROP INDEX IF EXISTS public.uq_journal_entries_reversed_entry_id;
CREATE UNIQUE INDEX uq_journal_entries_reversed_entry_id ON public.journal_entries USING btree (reversed_entry_id) WHERE ((reversed_entry_id IS NOT NULL) AND ((status)::text = ANY ((ARRAY['Posted'::character varying, 'Reversed'::character varying])::text[])));
DROP INDEX IF EXISTS public.uq_piece_rate_order_worker_stage;
CREATE UNIQUE INDEX uq_piece_rate_order_worker_stage ON public.piece_rate_logs USING btree (production_order_id, COALESCE(worker_id, worker_name), COALESCE(fn_canonical_stage((stage_id)::text), (stage_id)::text)) WHERE ((production_order_id IS NOT NULL) AND ((payment_status IS NULL) OR (lower((payment_status)::text) <> 'cancelled'::text)));
DROP INDEX IF EXISTS public.uq_suppliers_phone;
CREATE UNIQUE INDEX uq_suppliers_phone ON public.suppliers USING btree (phone) WHERE ((phone IS NOT NULL) AND ((phone)::text <> ''::text));
DROP INDEX IF EXISTS public.uq_tailor_commissions_order_stage;
CREATE UNIQUE INDEX uq_tailor_commissions_order_stage ON public.tailor_commissions USING btree (production_order_id, COALESCE(employee_id, employee_name), COALESCE(fn_canonical_stage((stage)::text), (stage)::text)) WHERE ((production_order_id IS NOT NULL) AND ((status IS NULL) OR (lower((status)::text) <> 'cancelled'::text)));

-- 3. Revert 31 UNIQUE constraints
ALTER TABLE marketing.ai_comment_nlp DROP CONSTRAINT IF EXISTS ai_comment_nlp_comment_id_key, ADD CONSTRAINT ai_comment_nlp_comment_id_key UNIQUE (comment_id);
ALTER TABLE marketing.ai_scoring_weights DROP CONSTRAINT IF EXISTS ai_scoring_weights_weight_name_key, ADD CONSTRAINT ai_scoring_weights_weight_name_key UNIQUE (weight_name);
ALTER TABLE marketing.marketing_platforms DROP CONSTRAINT IF EXISTS marketing_platforms_platform_name_key, ADD CONSTRAINT marketing_platforms_platform_name_key UNIQUE (platform_name);
ALTER TABLE marketing.raw_platform_events DROP CONSTRAINT IF EXISTS raw_platform_events_idempotency_key_key, ADD CONSTRAINT raw_platform_events_idempotency_key_key UNIQUE (idempotency_key);
ALTER TABLE public.bank_reconciliations DROP CONSTRAINT IF EXISTS bank_reconciliations_recon_no_key, ADD CONSTRAINT bank_reconciliations_recon_no_key UNIQUE (recon_no);
ALTER TABLE public.chart_of_accounts DROP CONSTRAINT IF EXISTS chart_of_accounts_account_code_key, ADD CONSTRAINT chart_of_accounts_account_code_key UNIQUE (account_code);
ALTER TABLE public.cheques DROP CONSTRAINT IF EXISTS cheques_cheque_no_key, ADD CONSTRAINT cheques_cheque_no_key UNIQUE (cheque_no);
ALTER TABLE public.cost_centers DROP CONSTRAINT IF EXISTS cost_centers_code_key, ADD CONSTRAINT cost_centers_code_key UNIQUE (code);
ALTER TABLE public.customer_material_custody DROP CONSTRAINT IF EXISTS customer_material_custody_custody_no_key, ADD CONSTRAINT customer_material_custody_custody_no_key UNIQUE (custody_no);
ALTER TABLE public.customers DROP CONSTRAINT IF EXISTS customers_phone_key, ADD CONSTRAINT customers_phone_key UNIQUE (phone);
ALTER TABLE public.expenses DROP CONSTRAINT IF EXISTS expenses_expense_no_key, ADD CONSTRAINT expenses_expense_no_key UNIQUE (expense_no);
ALTER TABLE public.fixed_assets DROP CONSTRAINT IF EXISTS fixed_assets_asset_code_key, ADD CONSTRAINT fixed_assets_asset_code_key UNIQUE (asset_code);
ALTER TABLE public.inventory DROP CONSTRAINT IF EXISTS inventory_item_code_key, ADD CONSTRAINT inventory_item_code_key UNIQUE (item_code);
ALTER TABLE public.job_roles DROP CONSTRAINT IF EXISTS job_roles_role_code_key, ADD CONSTRAINT job_roles_role_code_key UNIQUE (role_code);
ALTER TABLE public.job_roles DROP CONSTRAINT IF EXISTS job_roles_role_key_key, ADD CONSTRAINT job_roles_role_key_key UNIQUE (role_key);
ALTER TABLE public.journal_entries DROP CONSTRAINT IF EXISTS journal_entries_entry_no_key, ADD CONSTRAINT journal_entries_entry_no_key UNIQUE (entry_no);
ALTER TABLE public.orders DROP CONSTRAINT IF EXISTS orders_order_no_key, ADD CONSTRAINT orders_order_no_key UNIQUE (order_no);
ALTER TABLE public.payments DROP CONSTRAINT IF EXISTS payments_payment_no_key, ADD CONSTRAINT payments_payment_no_key UNIQUE (payment_no);
ALTER TABLE public.payroll DROP CONSTRAINT IF EXISTS payroll_payroll_no_key, ADD CONSTRAINT payroll_payroll_no_key UNIQUE (payroll_no);
ALTER TABLE public.payroll_runs DROP CONSTRAINT IF EXISTS payroll_runs_run_no_key, ADD CONSTRAINT payroll_runs_run_no_key UNIQUE (run_no);
ALTER TABLE public.product_categories DROP CONSTRAINT IF EXISTS product_categories_name_key, ADD CONSTRAINT product_categories_name_key UNIQUE (name);
ALTER TABLE public.product_variants DROP CONSTRAINT IF EXISTS product_variants_barcode_key, ADD CONSTRAINT product_variants_barcode_key UNIQUE (barcode);
ALTER TABLE public.product_variants DROP CONSTRAINT IF EXISTS product_variants_sku_key, ADD CONSTRAINT product_variants_sku_key UNIQUE (sku);
ALTER TABLE public.production_orders DROP CONSTRAINT IF EXISTS production_orders_production_order_no_key, ADD CONSTRAINT production_orders_production_order_no_key UNIQUE (production_order_no);
ALTER TABLE public.products DROP CONSTRAINT IF EXISTS products_sku_key, ADD CONSTRAINT products_sku_key UNIQUE (sku);
ALTER TABLE public.purchases DROP CONSTRAINT IF EXISTS purchases_invoice_no_key, ADD CONSTRAINT purchases_invoice_no_key UNIQUE (invoice_no);
ALTER TABLE public.quality_settings DROP CONSTRAINT IF EXISTS quality_settings_metric_code_key, ADD CONSTRAINT quality_settings_metric_code_key UNIQUE (metric_code);
ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_email_key, ADD CONSTRAINT users_email_key UNIQUE (email);
ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_username_key, ADD CONSTRAINT users_username_key UNIQUE (username);
ALTER TABLE public.warehouse_stock DROP CONSTRAINT IF EXISTS uq_warehouse_item, ADD CONSTRAINT uq_warehouse_item UNIQUE (warehouse_id, inventory_id);
ALTER TABLE public.warehouses DROP CONSTRAINT IF EXISTS warehouses_code_key, ADD CONSTRAINT warehouses_code_key UNIQUE (code);

-- 4. Revert 11 currencies FKs & 9 PKs
ALTER TABLE public.chart_of_accounts DROP CONSTRAINT IF EXISTS chart_of_accounts_currency_fkey;
ALTER TABLE public.cheques DROP CONSTRAINT IF EXISTS cheques_currency_fkey;
ALTER TABLE public.employees DROP CONSTRAINT IF EXISTS employees_currency_fkey;
ALTER TABLE public.expenses DROP CONSTRAINT IF EXISTS expenses_currency_fkey;
ALTER TABLE public.fixed_assets DROP CONSTRAINT IF EXISTS fixed_assets_currency_fkey;
ALTER TABLE public.journal_entries DROP CONSTRAINT IF EXISTS journal_entries_currency_fkey;
ALTER TABLE public.orders DROP CONSTRAINT IF EXISTS orders_currency_fkey;
ALTER TABLE public.payments DROP CONSTRAINT IF EXISTS payments_currency_fkey;
ALTER TABLE public.payroll DROP CONSTRAINT IF EXISTS payroll_currency_fkey;
ALTER TABLE public.products DROP CONSTRAINT IF EXISTS products_currency_fkey;
ALTER TABLE public.purchases DROP CONSTRAINT IF EXISTS purchases_currency_fkey;

ALTER TABLE public.currencies DROP CONSTRAINT IF EXISTS currencies_pkey, ADD CONSTRAINT currencies_pkey PRIMARY KEY (code);
ALTER TABLE public.fiscal_periods DROP CONSTRAINT IF EXISTS fiscal_periods_pkey, ADD CONSTRAINT fiscal_periods_pkey PRIMARY KEY (period_key);
ALTER TABLE public.idempotency_keys DROP CONSTRAINT IF EXISTS idempotency_keys_pkey, ADD CONSTRAINT idempotency_keys_pkey PRIMARY KEY (idempotency_key);
ALTER TABLE public.number_sequences DROP CONSTRAINT IF EXISTS number_sequences_pkey, ADD CONSTRAINT number_sequences_pkey PRIMARY KEY (sequence_key);
ALTER TABLE public.system_settings DROP CONSTRAINT IF EXISTS system_settings_pkey, ADD CONSTRAINT system_settings_pkey PRIMARY KEY (key);
ALTER TABLE public.company_profile DROP CONSTRAINT IF EXISTS company_profile_pkey, ADD CONSTRAINT company_profile_pkey PRIMARY KEY (id);
ALTER TABLE marketing.ai_daily_briefs DROP CONSTRAINT IF EXISTS ai_daily_briefs_pkey, ADD CONSTRAINT ai_daily_briefs_pkey PRIMARY KEY (brief_date);
ALTER TABLE marketing.attribution_sync_log DROP CONSTRAINT IF EXISTS attribution_sync_log_pkey, ADD CONSTRAINT attribution_sync_log_pkey PRIMARY KEY (idempotency_key);
ALTER TABLE marketing.capability_matrix DROP CONSTRAINT IF EXISTS capability_matrix_pkey, ADD CONSTRAINT capability_matrix_pkey PRIMARY KEY (platform);

ALTER TABLE public.chart_of_accounts ADD CONSTRAINT chart_of_accounts_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.cheques ADD CONSTRAINT cheques_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.employees ADD CONSTRAINT employees_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.expenses ADD CONSTRAINT expenses_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.fixed_assets ADD CONSTRAINT fixed_assets_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.journal_entries ADD CONSTRAINT journal_entries_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.orders ADD CONSTRAINT orders_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.payments ADD CONSTRAINT payments_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.payroll ADD CONSTRAINT payroll_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.products ADD CONSTRAINT products_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;
ALTER TABLE public.purchases ADD CONSTRAINT purchases_currency_fkey FOREIGN KEY (currency) REFERENCES public.currencies(code) ON DELETE RESTRICT;

-- 5. Drop tenant_id FKs, indexes & columns (preserve pre-existing expenses & expense_transactions columns)
DO $$
DECLARE r RECORD;
BEGIN
    FOR r IN
        SELECT n.nspname AS sch, c.relname AS tbl
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind = 'r' AND n.nspname IN ('public', 'marketing', 'studio')
          AND NOT (n.nspname = 'public' AND c.relname = 'tenants')
    LOOP
        EXECUTE format('ALTER TABLE %I.%I DROP CONSTRAINT IF EXISTS %I', r.sch, r.tbl, left('fk_' || r.tbl || '_tenant_id', 63));
        EXECUTE format('DROP INDEX IF EXISTS %I.%I', r.sch, left('idx_' || r.sch || '_' || r.tbl || '_tid', 63));
        IF NOT (r.sch = 'public' AND r.tbl IN ('expenses', 'expense_transactions')) THEN
            EXECUTE format('ALTER TABLE %I.%I DROP COLUMN IF EXISTS tenant_id', r.sch, r.tbl);
        END IF;
    END LOOP;
END $$;

-- 6. Revoke & drop lp_app_tenant role
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        ALTER DEFAULT PRIVILEGES IN SCHEMA public, marketing, studio REVOKE ALL ON TABLES FROM lp_app_tenant;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public, marketing, studio REVOKE ALL ON SEQUENCES FROM lp_app_tenant;
        ALTER DEFAULT PRIVILEGES IN SCHEMA public, marketing, studio REVOKE ALL ON FUNCTIONS FROM lp_app_tenant;
        REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public, marketing, studio FROM lp_app_tenant;
        REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public, marketing, studio FROM lp_app_tenant;
        REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA public, marketing, studio FROM lp_app_tenant;
        REVOKE USAGE ON SCHEMA public, marketing, studio FROM lp_app_tenant;
        REVOKE lp_app_tenant FROM postgres;
        DROP ROLE lp_app_tenant;
    END IF;
END $$;

COMMIT;