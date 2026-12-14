-- migrations/034_rollback.sql
-- Symmetric rollback for Wave 27 (PG15 Gate 7 & PG17.6 compatible)

-- 1. Restore single-column idx_<sch>_<tbl>_tid indexes matching Migration 021 convention
DO $$
DECLARE
    r RECORD;
    v_idx_name TEXT;
BEGIN
    FOR r IN
        SELECT c.table_schema AS sch, c.table_name AS tbl
        FROM information_schema.columns c
        JOIN information_schema.tables t
          ON t.table_schema = c.table_schema AND t.table_name = c.table_name
        WHERE c.table_schema IN ('public', 'marketing', 'studio')
          AND t.table_type = 'BASE TABLE'
          AND c.column_name = 'tenant_id'
          AND NOT (c.table_schema = 'public' AND c.table_name IN ('tenants', 'schema_migrations_ledger'))
    LOOP
        v_idx_name := left('idx_' || r.sch || '_' || r.tbl || '_tid', 63);
        EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON %I.%I (tenant_id)', v_idx_name, r.sch, r.tbl);
    END LOOP;
END $$;

-- 2. Drop 4 GIN trigram search indexes
DROP INDEX IF EXISTS public.idx_w27_audit_logs_details_trgm;
DROP INDEX IF EXISTS public.idx_w27_products_model_name_trgm;
DROP INDEX IF EXISTS public.idx_w27_customers_phone_trgm;
DROP INDEX IF EXISTS public.idx_w27_customers_name_trgm;

-- 3. Drop 7 targeted composite, partial & expression indexes
DROP INDEX IF EXISTS public.idx_w27_employees_tenant_lower_name;
DROP INDEX IF EXISTS public.idx_w27_tenants_lower_subdomain;
DROP INDEX IF EXISTS public.idx_w27_users_tenant_lower_username;
DROP INDEX IF EXISTS public.idx_w27_audit_logs_tenant_id_desc;
DROP INDEX IF EXISTS public.idx_w27_children_tenant_cust_created;
DROP INDEX IF EXISTS public.idx_w27_order_items_tenant_order_id;
DROP INDEX IF EXISTS public.idx_w27_exp_tx_tenant_created;

-- 4. Drop 11 currency FK indexes
DROP INDEX IF EXISTS public.idx_fk_w27_purchases_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_products_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_payroll_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_payments_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_orders_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_je_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_fixed_assets_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_expenses_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_employees_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_cheques_tenant_currency;
DROP INDEX IF EXISTS public.idx_fk_w27_coa_tenant_currency;

-- 4B. Drop PG15 single-column FK indexes if created by Wave 27
DROP INDEX IF EXISTS public.idx_fk_w27_tailor_comm_po_id;
DROP INDEX IF EXISTS public.idx_fk_w27_fitting_tailor_id;
DROP INDEX IF EXISTS public.idx_fk_w27_qi_prod_order_id;
DROP INDEX IF EXISTS public.idx_fk_w27_payments_customer_id;
DROP INDEX IF EXISTS public.idx_fk_w27_po_order_id;
DROP INDEX IF EXISTS public.idx_fk_w27_orders_customer_id;
DROP INDEX IF EXISTS public.idx_fk_w27_measurements_child_id;
DROP INDEX IF EXISTS public.idx_fk_w27_measurements_customer_id;
DROP INDEX IF EXISTS public.idx_fk_w27_children_customer_id;
