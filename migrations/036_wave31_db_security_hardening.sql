-- migrations/036_wave31_db_security_hardening.sql
-- Wave 31: Enterprise DB Security Hardening (PostgREST Lockdown, Least-Privilege, lp_readonly_reporting)
-- Compatible with PostgreSQL 15 (CI Gate 7) & Supabase PostgreSQL 17.6  100% 2x Idempotent

-- 1. Drop overly permissive Supabase anon/authenticated RLS policies
DO $$
BEGIN
    IF to_regclass('public.currencies') IS NOT NULL THEN
        EXECUTE 'DROP POLICY IF EXISTS anon_read_currencies ON public.currencies';
    END IF;
    IF to_regclass('public.product_variants') IS NOT NULL THEN
        EXECUTE 'DROP POLICY IF EXISTS anon_read_active_product_variants ON public.product_variants';
    END IF;
    IF to_regclass('public.products') IS NOT NULL THEN
        EXECUTE 'DROP POLICY IF EXISTS anon_read_active_products ON public.products';
    END IF;
    IF to_regclass('public.standard_size_matrices') IS NOT NULL THEN
        EXECUTE 'DROP POLICY IF EXISTS authenticated_read_standard_size_matrices ON public.standard_size_matrices';
    END IF;
    IF to_regclass('studio.garment_measurements_studio') IS NOT NULL THEN
        EXECUTE 'DROP POLICY IF EXISTS authenticated_all_garment_measurements_studio ON studio.garment_measurements_studio';
    END IF;
END
$$;

-- 2. Lock down PUBLIC, anon, authenticated on non-extension ERP objects; preserve lp_app_tenant grants
DO $$
DECLARE
    v_sch TEXT;
    v_role TEXT;
    rel RECORD;
    fn RECORD;
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        FOREACH v_sch IN ARRAY ARRAY['public', 'marketing', 'studio'] LOOP
            IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = v_sch) THEN
                EXECUTE format('GRANT USAGE ON SCHEMA %I TO lp_app_tenant', v_sch);
            END IF;
        END LOOP;
    END IF;

    -- Tables & Views (exclude extension-owned objects)
    FOR rel IN
        SELECT n.nspname AS sch, c.relname AS obj
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('public', 'marketing', 'studio')
          AND c.relkind IN ('r', 'p', 'v', 'm')
          AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype = 'e')
    LOOP
        EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE %I.%I FROM PUBLIC', rel.sch, rel.obj);
        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE %I.%I FROM %I', rel.sch, rel.obj, v_role);
            END IF;
        END LOOP;
    END LOOP;

    -- Sequences (exclude extension-owned objects)
    FOR rel IN
        SELECT n.nspname AS sch, c.relname AS obj
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('public', 'marketing', 'studio')
          AND c.relkind = 'S'
          AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype = 'e')
    LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE %I.%I TO lp_app_tenant', rel.sch, rel.obj);
        END IF;
        EXECUTE format('REVOKE ALL PRIVILEGES ON SEQUENCE %I.%I FROM PUBLIC', rel.sch, rel.obj);
        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL PRIVILEGES ON SEQUENCE %I.%I FROM %I', rel.sch, rel.obj, v_role);
            END IF;
        END LOOP;
    END LOOP;

    -- Revoke schema USAGE on non-public schemas from anon/authenticated
    FOREACH v_sch IN ARRAY ARRAY['marketing', 'studio'] LOOP
        IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = v_sch) THEN
            FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
                IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                    EXECUTE format('REVOKE USAGE ON SCHEMA %I FROM %I', v_sch, v_role);
                END IF;
            END LOOP;
        END IF;
    END LOOP;

    -- User Functions (exclude extension functions like pg_trgm)
    FOR fn IN
        SELECT n.nspname AS sch, p.proname AS fname, pg_get_function_identity_arguments(p.oid) AS args
        FROM pg_proc p
        JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname IN ('public', 'marketing', 'studio')
          AND p.prokind = 'f'
          AND NOT EXISTS (SELECT 1 FROM pg_depend dep WHERE dep.objid = p.oid AND dep.deptype = 'e')
    LOOP
        EXECUTE format('REVOKE ALL ON FUNCTION %I.%I(%s) FROM PUBLIC', fn.sch, fn.fname, fn.args);
        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL ON FUNCTION %I.%I(%s) FROM %I', fn.sch, fn.fname, fn.args, v_role);
            END IF;
        END LOOP;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT EXECUTE ON FUNCTION %I.%I(%s) TO lp_app_tenant', fn.sch, fn.fname, fn.args);
        END IF;
    END LOOP;
END
$$;

-- 3. Least-Privilege Hardening on Sovereign System Tables for lp_app_tenant
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        IF to_regclass('public.schema_migrations_ledger') IS NOT NULL THEN
            REVOKE INSERT, UPDATE, DELETE ON TABLE public.schema_migrations_ledger FROM lp_app_tenant;
        END IF;
        IF to_regclass('public.audit_logs') IS NOT NULL THEN
            REVOKE UPDATE, DELETE ON TABLE public.audit_logs FROM lp_app_tenant;
        END IF;
        IF to_regclass('public.tenants') IS NOT NULL THEN
            REVOKE INSERT, UPDATE, DELETE ON TABLE public.tenants FROM lp_app_tenant;
        END IF;
    END IF;
END
$$;

-- 4. Isolated Read-Only Reporting Role (lp_readonly_reporting) with Fail-Closed RLS
DO $$
DECLARE
    v_sch TEXT;
    rel RECORD;
    v_secret_tables TEXT[] := ARRAY[
        'public.users',
        'public.idempotency_keys',
        'public.schema_migrations_ledger',
        'marketing.tenant_webhook_configs',
        'marketing.marketing_platforms'
    ];
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        CREATE ROLE lp_readonly_reporting NOLOGIN NOBYPASSRLS NOCREATEDB NOCREATEROLE;
    END IF;
    ALTER ROLE lp_readonly_reporting NOLOGIN NOBYPASSRLS NOCREATEDB NOCREATEROLE;
    ALTER ROLE lp_readonly_reporting SET search_path = public, pg_temp;
    ALTER ROLE lp_readonly_reporting SET statement_timeout = '15s';
    ALTER ROLE lp_readonly_reporting SET lock_timeout = '5s';
    EXECUTE format('GRANT lp_readonly_reporting TO %I', current_user);

    FOREACH v_sch IN ARRAY ARRAY['public', 'marketing', 'studio'] LOOP
        IF EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = v_sch) THEN
            EXECUTE format('GRANT USAGE ON SCHEMA %I TO lp_readonly_reporting', v_sch);
        END IF;
    END LOOP;

    FOR rel IN
        SELECT n.nspname AS sch, c.relname AS tbl
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('public', 'marketing', 'studio')
          AND c.relkind IN ('r', 'p', 'v')
          AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype = 'e')
    LOOP
        IF (rel.sch || '.' || rel.tbl) = ANY(v_secret_tables) THEN
            EXECUTE format('REVOKE ALL ON TABLE %I.%I FROM lp_readonly_reporting', rel.sch, rel.tbl);
        ELSE
            EXECUTE format('GRANT SELECT ON TABLE %I.%I TO lp_readonly_reporting', rel.sch, rel.tbl);
        END IF;
    END LOOP;

    FOR rel IN
        SELECT n.nspname AS sch, c.relname AS tbl
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('public', 'marketing', 'studio')
          AND c.relkind IN ('r', 'p')
          AND EXISTS (
              SELECT 1 FROM information_schema.columns col
              WHERE col.table_schema = n.nspname AND col.table_name = c.relname AND col.column_name = 'tenant_id'
          )
    LOOP
        IF NOT ((rel.sch || '.' || rel.tbl) = ANY(v_secret_tables)) THEN
            EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON %I.%I', rel.sch, rel.tbl);
            EXECUTE format(
                'CREATE POLICY lp_readonly_tenant_select ON %I.%I FOR SELECT TO lp_readonly_reporting '
                'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL '
                'AND tenant_id::text = current_setting(''app.current_tenant_id'', true))',
                rel.sch, rel.tbl
            );
        END IF;
    END LOOP;

    IF to_regclass('public.tenants') IS NOT NULL THEN
        EXECUTE 'DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.tenants';
        EXECUTE
            'CREATE POLICY lp_readonly_tenant_select ON public.tenants FOR SELECT TO lp_readonly_reporting '
            'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL '
            'AND id::text = current_setting(''app.current_tenant_id'', true))';
    END IF;
END
$$;
