-- migrations/034_wave27_perf_indexes_and_tuning.sql
-- Wave 27: Full-Stack PostgreSQL Performance, Redundancy Cleanup & Search Indexing
--   1) Add 11 composite FK indexes for (tenant_id, currency) -> 0 unindexed FKs across all 3 schemas
--   2) Add 7 targeted RLS-aligned composite, partial, and Sargable expression indexes
--   3) Enable pg_trgm & add 4 GIN trigram indexes for Arabic/code ILIKE '%...%' search
--   4) Drop prefix-redundant single-column idx_*_tid indexes covered by wider (tenant_id, ...) B-Tree indexes
-- 100% Idempotent & Compatible with PostgreSQL 15 (CI Gate 7) and PostgreSQL 17.6 (Supabase)

-- 1. Close remaining 11 unindexed composite currency FKs across public schema
CREATE INDEX IF NOT EXISTS idx_fk_w27_coa_tenant_currency
    ON public.chart_of_accounts (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_cheques_tenant_currency
    ON public.cheques (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_employees_tenant_currency
    ON public.employees (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_expenses_tenant_currency
    ON public.expenses (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_fixed_assets_tenant_currency
    ON public.fixed_assets (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_je_tenant_currency
    ON public.journal_entries (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_orders_tenant_currency
    ON public.orders (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_payments_tenant_currency
    ON public.payments (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_payroll_tenant_currency
    ON public.payroll (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_products_tenant_currency
    ON public.products (tenant_id, currency);
CREATE INDEX IF NOT EXISTS idx_fk_w27_purchases_tenant_currency
    ON public.purchases (tenant_id, currency);

-- 1B. Ensure leading B-Tree indexes exist for 9 single-column FKs absent from fresh PG15 schema
--     (skips automatically when a valid leading non-partial index already exists -> 0 duplicates on Supabase)
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT * FROM (VALUES
            ('children',            'customer_id',         'idx_fk_w27_children_customer_id'),
            ('measurements',        'customer_id',         'idx_fk_w27_measurements_customer_id'),
            ('measurements',        'child_id',            'idx_fk_w27_measurements_child_id'),
            ('orders',              'customer_id',         'idx_fk_w27_orders_customer_id'),
            ('production_orders',   'order_id',            'idx_fk_w27_po_order_id'),
            ('payments',            'customer_id',         'idx_fk_w27_payments_customer_id'),
            ('quality_inspections', 'production_order_id', 'idx_fk_w27_qi_prod_order_id'),
            ('fitting_alterations', 'assigned_tailor_id',  'idx_fk_w27_fitting_tailor_id'),
            ('tailor_commissions',  'production_order_id', 'idx_fk_w27_tailor_comm_po_id')
        ) AS t(tbl, col, iname)
    LOOP
        IF to_regclass(format('public.%I', rec.tbl)) IS NOT NULL
           AND EXISTS (
               SELECT 1 FROM pg_attribute a
               JOIN pg_class cl ON cl.oid = a.attrelid
               JOIN pg_namespace ns ON ns.oid = cl.relnamespace
               WHERE ns.nspname = 'public' AND cl.relname = rec.tbl AND a.attname = rec.col AND NOT a.attisdropped
           )
           AND NOT EXISTS (
               SELECT 1
               FROM pg_index i
               JOIN pg_class cl ON cl.oid = i.indrelid
               JOIN pg_namespace ns ON ns.oid = cl.relnamespace
               JOIN pg_attribute a ON a.attrelid = cl.oid AND a.attname = rec.col AND NOT a.attisdropped
               WHERE ns.nspname = 'public' AND cl.relname = rec.tbl
                 AND i.indisvalid AND i.indpred IS NULL
                 AND (string_to_array(i.indkey::text, ' ')::int2[])[1] = a.attnum
           )
        THEN
            EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON public.%I (%I)', rec.iname, rec.tbl, rec.col);
        END IF;
    END LOOP;
END $$;

-- 2. Targeted RLS-aligned composite, partial & Sargable expression indexes
CREATE INDEX IF NOT EXISTS idx_w27_exp_tx_tenant_created
    ON public.expense_transactions (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_w27_order_items_tenant_order_id
    ON public.order_items (tenant_id, order_id, id);

CREATE INDEX IF NOT EXISTS idx_w27_children_tenant_cust_created
    ON public.children (tenant_id, customer_id, created_at ASC)
    WHERE status <> 'Deleted';

CREATE INDEX IF NOT EXISTS idx_w27_audit_logs_tenant_id_desc
    ON public.audit_logs (tenant_id, id DESC);

CREATE INDEX IF NOT EXISTS idx_w27_users_tenant_lower_username
    ON public.users (tenant_id, lower(username));

CREATE INDEX IF NOT EXISTS idx_w27_tenants_lower_subdomain
    ON public.tenants (lower(subdomain))
    WHERE subdomain IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_w27_employees_tenant_lower_name
    ON public.employees (tenant_id, lower(btrim(name)));

-- 3. Enable pg_trgm (portable across Supabase extensions schema & local PG15) + 4 GIN trigram indexes
DO $$
DECLARE
    ext_ns TEXT;
    rec RECORD;
BEGIN
    SELECT n.nspname INTO ext_ns
    FROM pg_extension e
    JOIN pg_namespace n ON n.oid = e.extnamespace
    WHERE e.extname = 'pg_trgm';

    IF ext_ns IS NULL THEN
        IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'extensions') THEN
            EXECUTE 'CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions';
            ext_ns := 'extensions';
        ELSE
            EXECUTE 'CREATE SCHEMA IF NOT EXISTS extensions';
            EXECUTE 'CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA extensions';
            ext_ns := 'extensions';
        END IF;
    END IF;

    FOR rec IN
        SELECT * FROM (VALUES
            ('customers',  'name',       'idx_w27_customers_name_trgm'),
            ('customers',  'phone',      'idx_w27_customers_phone_trgm'),
            ('products',   'model_name', 'idx_w27_products_model_name_trgm'),
            ('audit_logs', 'details',    'idx_w27_audit_logs_details_trgm')
        ) AS t(tbl, col, iname)
    LOOP
        IF to_regclass(format('public.%I', rec.tbl)) IS NOT NULL THEN
            EXECUTE format(
                'CREATE INDEX IF NOT EXISTS %I ON public.%I USING gin (%I %I.gin_trgm_ops)',
                rec.iname, rec.tbl, rec.col, ext_ns
            );
        END IF;
    END LOOP;
END $$;

-- 4. Drop prefix-redundant single-column idx_*_tid indexes when covered by a wider valid B-Tree index
DO $$
DECLARE
    rec RECORD;
BEGIN
    FOR rec IN
        SELECT n.nspname AS sch, c.relname AS idx_name
        FROM pg_index i
        JOIN pg_class t ON t.oid = i.indrelid
        JOIN pg_class c ON c.oid = i.indexrelid
        JOIN pg_namespace n ON n.oid = t.relnamespace
        JOIN pg_am am ON am.oid = c.relam
        WHERE n.nspname IN ('public', 'marketing', 'studio')
          AND c.relname LIKE 'idx_%_tid'
          AND i.indisvalid
          AND NOT i.indisprimary
          AND NOT i.indisunique
          AND am.amname = 'btree'
          AND i.indpred IS NULL
          AND i.indexprs IS NULL
          AND array_length(string_to_array(i.indkey::text, ' '), 1) = 1
          AND EXISTS (
              SELECT 1
              FROM pg_index i2
              JOIN pg_class c2 ON c2.oid = i2.indexrelid
              JOIN pg_am am2 ON am2.oid = c2.relam
              WHERE i2.indrelid = i.indrelid
                AND i2.indexrelid <> i.indexrelid
                AND i2.indisvalid
                AND am2.amname = 'btree'
                AND i2.indpred IS NULL
                AND i2.indexprs IS NULL
                AND array_length(string_to_array(i2.indkey::text, ' '), 1) > 1
                AND (string_to_array(i2.indkey::text, ' '))[1] = (string_to_array(i.indkey::text, ' '))[1]
          )
    LOOP
        EXECUTE format('DROP INDEX IF EXISTS %I.%I', rec.sch, rec.idx_name);
    END LOOP;
END $$;
