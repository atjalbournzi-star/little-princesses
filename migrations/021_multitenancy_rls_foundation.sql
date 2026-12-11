-- migrations/021_multitenancy_rls_foundation.sql
-- Wave 10B: Atomic Multi-Tenancy Foundation (Role, tenant_id, Composite Keys/Uniques, PostgreSQL RLS)
BEGIN;

-- 1. Restricted application role (NOBYPASSRLS) granted to postgres for SET LOCAL ROLE
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        CREATE ROLE lp_app_tenant NOLOGIN NOBYPASSRLS;
    ELSE
        ALTER ROLE lp_app_tenant NOLOGIN NOBYPASSRLS;
    END IF;
END $$;
GRANT lp_app_tenant TO postgres;
GRANT USAGE ON SCHEMA public, marketing, studio TO lp_app_tenant;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public, marketing, studio TO lp_app_tenant;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public, marketing, studio TO lp_app_tenant;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public, marketing, studio TO lp_app_tenant;
ALTER DEFAULT PRIVILEGES IN SCHEMA public, marketing, studio GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO lp_app_tenant;
ALTER DEFAULT PRIVILEGES IN SCHEMA public, marketing, studio GRANT USAGE, SELECT ON SEQUENCES TO lp_app_tenant;
ALTER DEFAULT PRIVILEGES IN SCHEMA public, marketing, studio GRANT EXECUTE ON FUNCTIONS TO lp_app_tenant;

-- 2. Seed primary tenant (TENANT-01)
INSERT INTO public.tenants (id, name, subdomain, plan, currency, status, is_active)
VALUES ('TENANT-01', 'Little Princesses', 'little-princesses', 'Enterprise', 'YER', 'active', TRUE)
ON CONFLICT (id) DO UPDATE
SET subdomain = COALESCE(public.tenants.subdomain, EXCLUDED.subdomain),
    status = 'active',
    is_active = TRUE;

-- 3. Standardize tenant_id VARCHAR(64) NOT NULL + FK + dynamic default + index across all 76 data tables
DO $$
DECLARE
    r RECORD;
    v_has_col BOOLEAN;
    v_has_null BOOLEAN;
    v_fk_name TEXT;
    v_idx_name TEXT;
BEGIN
    FOR r IN
        SELECT n.nspname AS sch, c.relname AS tbl
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind = 'r'
          AND n.nspname IN ('public', 'marketing', 'studio')
          AND NOT (n.nspname = 'public' AND c.relname = 'tenants')
        ORDER BY n.nspname, c.relname
    LOOP
        SELECT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = r.sch AND table_name = r.tbl AND column_name = 'tenant_id'
        ) INTO v_has_col;
        IF NOT v_has_col THEN
            EXECUTE format('ALTER TABLE %I.%I ADD COLUMN tenant_id VARCHAR(64) NOT NULL DEFAULT ''TENANT-01''', r.sch, r.tbl);
        ELSE
            EXECUTE format('SELECT EXISTS (SELECT 1 FROM %I.%I WHERE tenant_id IS NULL OR BTRIM(tenant_id) = '''')', r.sch, r.tbl) INTO v_has_null;
            IF v_has_null THEN
                EXECUTE format('ALTER TABLE %I.%I DISABLE TRIGGER USER', r.sch, r.tbl);
                EXECUTE format('UPDATE %I.%I SET tenant_id = ''TENANT-01'' WHERE tenant_id IS NULL OR BTRIM(tenant_id) = ''''', r.sch, r.tbl);
                EXECUTE format('ALTER TABLE %I.%I ENABLE TRIGGER USER', r.sch, r.tbl);
            END IF;
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = r.sch AND table_name = r.tbl AND column_name = 'tenant_id'
                  AND (data_type <> 'character varying' OR COALESCE(character_maximum_length, 0) <> 64)
            ) THEN
                EXECUTE format('ALTER TABLE %I.%I ALTER COLUMN tenant_id TYPE VARCHAR(64)', r.sch, r.tbl);
            END IF;
            EXECUTE format('ALTER TABLE %I.%I ALTER COLUMN tenant_id SET NOT NULL', r.sch, r.tbl);
        END IF;
        EXECUTE format('ALTER TABLE %I.%I ALTER COLUMN tenant_id SET DEFAULT COALESCE(NULLIF(current_setting(''app.current_tenant_id'', true), ''''), ''TENANT-01'')', r.sch, r.tbl);
        v_fk_name := left('fk_' || r.tbl || '_tenant_id', 63);
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint c JOIN pg_class cl ON cl.oid = c.conrelid JOIN pg_namespace ns ON ns.oid = cl.relnamespace
            WHERE ns.nspname = r.sch AND cl.relname = r.tbl AND c.conname = v_fk_name
        ) THEN
            EXECUTE format('ALTER TABLE %I.%I ADD CONSTRAINT %I FOREIGN KEY (tenant_id) REFERENCES public.tenants(id) ON DELETE RESTRICT', r.sch, r.tbl, v_fk_name);
        END IF;
        v_idx_name := left('idx_' || r.sch || '_' || r.tbl || '_tid', 63);
        EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON %I.%I (tenant_id)', v_idx_name, r.sch, r.tbl);
    END LOOP;
END $$;

-- 4. Convert 11 currencies(code) FKs & 9 natural/non-serial PKs to composite (tenant_id, ...)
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

ALTER TABLE public.currencies DROP CONSTRAINT IF EXISTS currencies_pkey, ADD CONSTRAINT currencies_pkey PRIMARY KEY (tenant_id, code);
ALTER TABLE public.fiscal_periods DROP CONSTRAINT IF EXISTS fiscal_periods_pkey, ADD CONSTRAINT fiscal_periods_pkey PRIMARY KEY (tenant_id, period_key);
ALTER TABLE public.idempotency_keys DROP CONSTRAINT IF EXISTS idempotency_keys_pkey, ADD CONSTRAINT idempotency_keys_pkey PRIMARY KEY (tenant_id, idempotency_key);
ALTER TABLE public.number_sequences DROP CONSTRAINT IF EXISTS number_sequences_pkey, ADD CONSTRAINT number_sequences_pkey PRIMARY KEY (tenant_id, sequence_key);
ALTER TABLE public.system_settings DROP CONSTRAINT IF EXISTS system_settings_pkey, ADD CONSTRAINT system_settings_pkey PRIMARY KEY (tenant_id, key);
ALTER TABLE marketing.ai_daily_briefs DROP CONSTRAINT IF EXISTS ai_daily_briefs_pkey, ADD CONSTRAINT ai_daily_briefs_pkey PRIMARY KEY (tenant_id, brief_date);
ALTER TABLE marketing.attribution_sync_log DROP CONSTRAINT IF EXISTS attribution_sync_log_pkey, ADD CONSTRAINT attribution_sync_log_pkey PRIMARY KEY (tenant_id, idempotency_key);
ALTER TABLE marketing.capability_matrix DROP CONSTRAINT IF EXISTS capability_matrix_pkey, ADD CONSTRAINT capability_matrix_pkey PRIMARY KEY (tenant_id, platform);
DO $$
DECLARE v_pk TEXT;
BEGIN
    SELECT conname INTO v_pk FROM pg_constraint WHERE conrelid = 'public.company_profile'::regclass AND contype = 'p';
    IF v_pk IS NOT NULL THEN EXECUTE format('ALTER TABLE public.company_profile DROP CONSTRAINT %I', v_pk); END IF;
    ALTER TABLE public.company_profile ADD CONSTRAINT company_profile_pkey PRIMARY KEY (tenant_id, id);
END $$;

ALTER TABLE public.chart_of_accounts ADD CONSTRAINT chart_of_accounts_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.cheques ADD CONSTRAINT cheques_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.employees ADD CONSTRAINT employees_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.expenses ADD CONSTRAINT expenses_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.fixed_assets ADD CONSTRAINT fixed_assets_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.journal_entries ADD CONSTRAINT journal_entries_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.orders ADD CONSTRAINT orders_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.payments ADD CONSTRAINT payments_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.payroll ADD CONSTRAINT payroll_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.products ADD CONSTRAINT products_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;
ALTER TABLE public.purchases ADD CONSTRAINT purchases_currency_fkey FOREIGN KEY (tenant_id, currency) REFERENCES public.currencies(tenant_id, code) ON DELETE RESTRICT;

-- 5. Convert 31 tenant-scoped UNIQUE constraints (public.tenants.tenants_subdomain_key stays globally unique)
ALTER TABLE marketing.ai_comment_nlp DROP CONSTRAINT IF EXISTS ai_comment_nlp_comment_id_key, ADD CONSTRAINT ai_comment_nlp_comment_id_key UNIQUE (tenant_id, comment_id);
ALTER TABLE marketing.ai_scoring_weights DROP CONSTRAINT IF EXISTS ai_scoring_weights_weight_name_key, ADD CONSTRAINT ai_scoring_weights_weight_name_key UNIQUE (tenant_id, weight_name);
ALTER TABLE marketing.marketing_platforms DROP CONSTRAINT IF EXISTS marketing_platforms_platform_name_key, ADD CONSTRAINT marketing_platforms_platform_name_key UNIQUE (tenant_id, platform_name);
ALTER TABLE marketing.raw_platform_events DROP CONSTRAINT IF EXISTS raw_platform_events_idempotency_key_key, ADD CONSTRAINT raw_platform_events_idempotency_key_key UNIQUE (tenant_id, idempotency_key);
ALTER TABLE public.bank_reconciliations DROP CONSTRAINT IF EXISTS bank_reconciliations_recon_no_key, ADD CONSTRAINT bank_reconciliations_recon_no_key UNIQUE (tenant_id, recon_no);
ALTER TABLE public.chart_of_accounts DROP CONSTRAINT IF EXISTS chart_of_accounts_account_code_key, ADD CONSTRAINT chart_of_accounts_account_code_key UNIQUE (tenant_id, account_code);
ALTER TABLE public.cheques DROP CONSTRAINT IF EXISTS cheques_cheque_no_key, ADD CONSTRAINT cheques_cheque_no_key UNIQUE (tenant_id, cheque_no);
ALTER TABLE public.cost_centers DROP CONSTRAINT IF EXISTS cost_centers_code_key, ADD CONSTRAINT cost_centers_code_key UNIQUE (tenant_id, code);
ALTER TABLE public.customer_material_custody DROP CONSTRAINT IF EXISTS customer_material_custody_custody_no_key, ADD CONSTRAINT customer_material_custody_custody_no_key UNIQUE (tenant_id, custody_no);
ALTER TABLE public.customers DROP CONSTRAINT IF EXISTS customers_phone_key, ADD CONSTRAINT customers_phone_key UNIQUE (tenant_id, phone);
ALTER TABLE public.expenses DROP CONSTRAINT IF EXISTS expenses_expense_no_key, ADD CONSTRAINT expenses_expense_no_key UNIQUE (tenant_id, expense_no);
ALTER TABLE public.fixed_assets DROP CONSTRAINT IF EXISTS fixed_assets_asset_code_key, ADD CONSTRAINT fixed_assets_asset_code_key UNIQUE (tenant_id, asset_code);
ALTER TABLE public.inventory DROP CONSTRAINT IF EXISTS inventory_item_code_key, ADD CONSTRAINT inventory_item_code_key UNIQUE (tenant_id, item_code);
ALTER TABLE public.job_roles DROP CONSTRAINT IF EXISTS job_roles_role_code_key, ADD CONSTRAINT job_roles_role_code_key UNIQUE (tenant_id, role_code);
ALTER TABLE public.job_roles DROP CONSTRAINT IF EXISTS job_roles_role_key_key, ADD CONSTRAINT job_roles_role_key_key UNIQUE (tenant_id, role_key);
ALTER TABLE public.journal_entries DROP CONSTRAINT IF EXISTS journal_entries_entry_no_key, ADD CONSTRAINT journal_entries_entry_no_key UNIQUE (tenant_id, entry_no);
ALTER TABLE public.orders DROP CONSTRAINT IF EXISTS orders_order_no_key, ADD CONSTRAINT orders_order_no_key UNIQUE (tenant_id, order_no);
ALTER TABLE public.payments DROP CONSTRAINT IF EXISTS payments_payment_no_key, ADD CONSTRAINT payments_payment_no_key UNIQUE (tenant_id, payment_no);
ALTER TABLE public.payroll DROP CONSTRAINT IF EXISTS payroll_payroll_no_key, ADD CONSTRAINT payroll_payroll_no_key UNIQUE (tenant_id, payroll_no);
ALTER TABLE public.payroll_runs DROP CONSTRAINT IF EXISTS payroll_runs_run_no_key, ADD CONSTRAINT payroll_runs_run_no_key UNIQUE (tenant_id, run_no);
ALTER TABLE public.product_categories DROP CONSTRAINT IF EXISTS product_categories_name_key, ADD CONSTRAINT product_categories_name_key UNIQUE (tenant_id, name);
ALTER TABLE public.product_variants DROP CONSTRAINT IF EXISTS product_variants_barcode_key, ADD CONSTRAINT product_variants_barcode_key UNIQUE (tenant_id, barcode);
ALTER TABLE public.product_variants DROP CONSTRAINT IF EXISTS product_variants_sku_key, ADD CONSTRAINT product_variants_sku_key UNIQUE (tenant_id, sku);
ALTER TABLE public.production_orders DROP CONSTRAINT IF EXISTS production_orders_production_order_no_key, ADD CONSTRAINT production_orders_production_order_no_key UNIQUE (tenant_id, production_order_no);
ALTER TABLE public.products DROP CONSTRAINT IF EXISTS products_sku_key, ADD CONSTRAINT products_sku_key UNIQUE (tenant_id, sku);
ALTER TABLE public.purchases DROP CONSTRAINT IF EXISTS purchases_invoice_no_key, ADD CONSTRAINT purchases_invoice_no_key UNIQUE (tenant_id, invoice_no);
ALTER TABLE public.quality_settings DROP CONSTRAINT IF EXISTS quality_settings_metric_code_key, ADD CONSTRAINT quality_settings_metric_code_key UNIQUE (tenant_id, metric_code);
ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_email_key, ADD CONSTRAINT users_email_key UNIQUE (tenant_id, email);
ALTER TABLE public.users DROP CONSTRAINT IF EXISTS users_username_key, ADD CONSTRAINT users_username_key UNIQUE (tenant_id, username);
ALTER TABLE public.warehouse_stock DROP CONSTRAINT IF EXISTS uq_warehouse_item, ADD CONSTRAINT uq_warehouse_item UNIQUE (tenant_id, warehouse_id, inventory_id);
ALTER TABLE public.warehouses DROP CONSTRAINT IF EXISTS warehouses_code_key, ADD CONSTRAINT warehouses_code_key UNIQUE (tenant_id, code);

-- 6. Convert 9 standalone UNIQUE indexes to composite (tenant_id, ...)
DROP INDEX IF EXISTS marketing.idx_marketing_attribution_camp_model;
CREATE UNIQUE INDEX idx_marketing_attribution_camp_model ON marketing.attribution_records USING btree (tenant_id, campaign_id, model_type);
DROP INDEX IF EXISTS marketing.idx_marketing_raw_events_idempotency;
CREATE UNIQUE INDEX idx_marketing_raw_events_idempotency ON marketing.raw_platform_events USING btree (tenant_id, idempotency_key) WHERE (idempotency_key IS NOT NULL);
DROP INDEX IF EXISTS public.uq_asset_depreciation_asset_period_posted;
CREATE UNIQUE INDEX uq_asset_depreciation_asset_period_posted ON public.asset_depreciation_entries USING btree (tenant_id, asset_id, period_key) WHERE ((status)::text = 'Posted'::text);
DROP INDEX IF EXISTS public.uq_bsl_matched_jline;
CREATE UNIQUE INDEX uq_bsl_matched_jline ON public.bank_statement_lines USING btree (tenant_id, matched_journal_line_id) WHERE (matched_journal_line_id IS NOT NULL);
DROP INDEX IF EXISTS public.uq_journal_entries_active_doc_ref;
CREATE UNIQUE INDEX uq_journal_entries_active_doc_ref ON public.journal_entries USING btree (tenant_id, ref_type, ref_id) WHERE (((status)::text = 'Posted'::text) AND (ref_id IS NOT NULL) AND ((ref_id)::text <> ''::text) AND ((ref_type)::text = ANY ((ARRAY['Purchase'::character varying, 'POSSale'::character varying, 'POSCOGS'::character varying, 'POSReturn'::character varying, 'SalesDelivery'::character varying, 'Expense'::character varying])::text[])));
DROP INDEX IF EXISTS public.uq_journal_entries_reversed_entry_id;
CREATE UNIQUE INDEX uq_journal_entries_reversed_entry_id ON public.journal_entries USING btree (tenant_id, reversed_entry_id) WHERE ((reversed_entry_id IS NOT NULL) AND ((status)::text = ANY ((ARRAY['Posted'::character varying, 'Reversed'::character varying])::text[])));
DROP INDEX IF EXISTS public.uq_piece_rate_order_worker_stage;
CREATE UNIQUE INDEX uq_piece_rate_order_worker_stage ON public.piece_rate_logs USING btree (tenant_id, production_order_id, COALESCE(worker_id, worker_name), COALESCE(fn_canonical_stage((stage_id)::text), (stage_id)::text)) WHERE ((production_order_id IS NOT NULL) AND ((payment_status IS NULL) OR (lower((payment_status)::text) <> 'cancelled'::text)));
DROP INDEX IF EXISTS public.uq_suppliers_phone;
CREATE UNIQUE INDEX uq_suppliers_phone ON public.suppliers USING btree (tenant_id, phone) WHERE ((phone IS NOT NULL) AND ((phone)::text <> ''::text));
DROP INDEX IF EXISTS public.uq_tailor_commissions_order_stage;
CREATE UNIQUE INDEX uq_tailor_commissions_order_stage ON public.tailor_commissions USING btree (tenant_id, production_order_id, COALESCE(employee_id, employee_name), COALESCE(fn_canonical_stage((stage)::text), (stage)::text)) WHERE ((production_order_id IS NOT NULL) AND ((status IS NULL) OR (lower((status)::text) <> 'cancelled'::text)));

-- 7. Enforce RLS across all 77 tables & security_invoker on all views
DO $$
DECLARE r RECORD;
BEGIN
    FOR r IN
        SELECT n.nspname AS sch, c.relname AS tbl
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind = 'r' AND n.nspname IN ('public', 'marketing', 'studio')
    LOOP
        EXECUTE format('ALTER TABLE %I.%I ENABLE ROW LEVEL SECURITY', r.sch, r.tbl);
        EXECUTE format('ALTER TABLE %I.%I FORCE ROW LEVEL SECURITY', r.sch, r.tbl);
        IF r.sch = 'public' AND r.tbl = 'tenants' THEN
            EXECUTE 'DROP POLICY IF EXISTS lp_tenant_self_read ON public.tenants';
            EXECUTE 'CREATE POLICY lp_tenant_self_read ON public.tenants AS PERMISSIVE FOR SELECT TO lp_app_tenant USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND id = current_setting(''app.current_tenant_id'', true))';
        ELSE
            EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON %I.%I', r.sch, r.tbl);
            EXECUTE format('CREATE POLICY lp_tenant_isolation ON %I.%I AS PERMISSIVE FOR ALL TO lp_app_tenant USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id = current_setting(''app.current_tenant_id'', true)) WITH CHECK (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id = current_setting(''app.current_tenant_id'', true))', r.sch, r.tbl);
        END IF;
    END LOOP;
    FOR r IN SELECT schemaname AS sch, viewname AS vw FROM pg_views WHERE schemaname IN ('public', 'marketing', 'studio') LOOP
        EXECUTE format('ALTER VIEW %I.%I SET (security_invoker = true)', r.sch, r.vw);
    END LOOP;
END $$;

COMMIT;