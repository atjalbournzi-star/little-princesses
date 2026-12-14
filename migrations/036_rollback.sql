-- migrations/036_rollback.sql
-- Symmetrical rollback for Wave 31 (DB Security Hardening & lp_readonly_reporting)

DO $$
DECLARE
    pol RECORD;
BEGIN
    FOR pol IN
        SELECT schemaname, tablename
        FROM pg_policies
        WHERE schemaname IN ('public', 'marketing', 'studio')
          AND policyname = 'lp_readonly_tenant_select'
    LOOP
        EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON %I.%I', pol.schemaname, pol.tablename);
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        DROP OWNED BY lp_readonly_reporting;
        DROP ROLE IF EXISTS lp_readonly_reporting;
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        IF to_regclass('public.schema_migrations_ledger') IS NOT NULL THEN
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.schema_migrations_ledger TO lp_app_tenant;
        END IF;
        IF to_regclass('public.audit_logs') IS NOT NULL THEN
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.audit_logs TO lp_app_tenant;
        END IF;
        IF to_regclass('public.tenants') IS NOT NULL THEN
            GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.tenants TO lp_app_tenant;
        END IF;
    END IF;
END
$$;

DELETE FROM public.schema_migrations_ledger WHERE version = '036';
