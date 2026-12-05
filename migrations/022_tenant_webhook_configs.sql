-- migrations/022_tenant_webhook_configs.sql
-- Wave 10C: Per-Tenant Webhook HMAC Secrets & Pre-Transaction Resolver (marketing schema)
BEGIN;

CREATE TABLE IF NOT EXISTS marketing.tenant_webhook_configs (
    tenant_id VARCHAR(64) PRIMARY KEY REFERENCES public.tenants(id) ON DELETE CASCADE,
    tenant_slug VARCHAR(100) NOT NULL UNIQUE,
    webhook_secret VARCHAR(255) NOT NULL DEFAULT '',
    verify_token VARCHAR(255) NOT NULL DEFAULT '',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO marketing.tenant_webhook_configs (tenant_id, tenant_slug, webhook_secret, verify_token, is_active)
SELECT id, COALESCE(NULLIF(BTRIM(subdomain), ''), LOWER(id)), '', '', COALESCE(is_active, TRUE)
FROM public.tenants
ON CONFLICT (tenant_id) DO NOTHING;

GRANT SELECT, INSERT, UPDATE, DELETE ON marketing.tenant_webhook_configs TO lp_app_tenant;
ALTER TABLE marketing.tenant_webhook_configs ENABLE ROW LEVEL SECURITY;
ALTER TABLE marketing.tenant_webhook_configs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS lp_tenant_isolation ON marketing.tenant_webhook_configs;
CREATE POLICY lp_tenant_isolation ON marketing.tenant_webhook_configs
    AS PERMISSIVE FOR ALL TO lp_app_tenant
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    );

CREATE OR REPLACE FUNCTION marketing.fn_resolve_webhook_config(p_tenant_ref VARCHAR)
RETURNS TABLE (
    tenant_id VARCHAR,
    tenant_slug VARCHAR,
    webhook_secret VARCHAR,
    verify_token VARCHAR,
    is_active BOOLEAN
)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = marketing, pg_temp
AS $$
    SELECT c.tenant_id, c.tenant_slug, c.webhook_secret, c.verify_token, c.is_active
    FROM marketing.tenant_webhook_configs c
    WHERE c.tenant_id = BTRIM(p_tenant_ref)
       OR LOWER(c.tenant_slug) = LOWER(BTRIM(p_tenant_ref))
    LIMIT 1;
$$;

REVOKE ALL ON FUNCTION marketing.fn_resolve_webhook_config(VARCHAR) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION marketing.fn_resolve_webhook_config(VARCHAR) TO lp_app_tenant, postgres;

COMMIT;