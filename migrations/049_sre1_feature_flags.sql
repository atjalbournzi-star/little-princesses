-- migrations/049_sre1_feature_flags.sql
-- Wave SRE1: Tenant-Scoped Feature Flags with FORCE RLS, Rollout Control & Strict ACL (PG15 + PG17.6, 2x Idempotent)

SET LOCAL lock_timeout = '5s';

CREATE TABLE IF NOT EXISTS public.feature_flags (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    flag_key VARCHAR(100) NOT NULL,
    is_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    rollout_pct SMALLINT NOT NULL DEFAULT 100 CHECK (rollout_pct >= 0 AND rollout_pct <= 100),
    description TEXT,
    config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_sre1_feature_flags_tenant_key UNIQUE (tenant_id, flag_key),
    CONSTRAINT chk_sre1_feature_flag_key_fmt CHECK (flag_key ~ '^[a-z0-9][a-z0-9_.-]{1,99}$')
);

CREATE INDEX IF NOT EXISTS idx_sre1_feature_flags_tenant_enabled
    ON public.feature_flags (tenant_id, is_enabled, flag_key);

ALTER TABLE public.feature_flags ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feature_flags FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS lp_tenant_isolation ON public.feature_flags;
CREATE POLICY lp_tenant_isolation ON public.feature_flags
    FOR ALL
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    );

DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.feature_flags;
CREATE POLICY lp_readonly_tenant_select ON public.feature_flags
    FOR SELECT
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    );

DO $$
DECLARE
    v_role TEXT;
BEGIN
    REVOKE ALL ON TABLE public.feature_flags FROM PUBLIC;
    REVOKE ALL ON SEQUENCE public.feature_flags_id_seq FROM PUBLIC;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL ON TABLE public.feature_flags FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON SEQUENCE public.feature_flags_id_seq FROM %I;', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.feature_flags TO lp_app_tenant;
        GRANT USAGE, SELECT ON SEQUENCE public.feature_flags_id_seq TO lp_app_tenant;
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        GRANT SELECT ON TABLE public.feature_flags TO lp_readonly_reporting;
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'postgres') THEN
        DROP POLICY IF EXISTS postgres_all_feature_flags ON public.feature_flags;
        CREATE POLICY postgres_all_feature_flags ON public.feature_flags FOR ALL TO postgres USING (true) WITH CHECK (true);
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        DROP POLICY IF EXISTS service_role_all_feature_flags ON public.feature_flags;
        CREATE POLICY service_role_all_feature_flags ON public.feature_flags FOR ALL TO service_role USING (true) WITH CHECK (true);
    END IF;
END;
$$;
