-- migrations/051_eco1a_zatca_onboarding_and_ksa_pricing.sql
-- Wave ECO1A: ZATCA Live Onboarding Vault, Compliance Gateway Logs & KSA Cross-Border Price Lists
-- Hardened: FORCE RLS, Locked ACLs, PG15 + PG17.6 compatible, 2x Idempotent

SET LOCAL lock_timeout = '5s';

CREATE TABLE IF NOT EXISTS public.zatca_credentials (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    environment VARCHAR(24) NOT NULL DEFAULT 'sandbox',
    org_identifier VARCHAR(32) NOT NULL,
    org_name VARCHAR(160) NOT NULL,
    org_unit VARCHAR(120) NOT NULL DEFAULT 'Main Branch',
    common_name VARCHAR(120) NOT NULL,
    egs_serial_number VARCHAR(160) NOT NULL,
    invoice_type_flags VARCHAR(4) NOT NULL DEFAULT '1100',
    location_address VARCHAR(160) NOT NULL DEFAULT 'Riyadh',
    industry_category VARCHAR(120) NOT NULL DEFAULT 'Apparel Retail',
    csr_pem TEXT NOT NULL,
    private_key_enc TEXT NOT NULL,
    ccsid_cert_enc TEXT,
    ccsid_secret_enc TEXT,
    ccsid_request_id VARCHAR(128),
    pcsid_cert_enc TEXT,
    pcsid_secret_enc TEXT,
    pcsid_request_id VARCHAR(128),
    status VARCHAR(32) NOT NULL DEFAULT 'CSR_GENERATED',
    updated_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1a_zatca_cred_tenant_env UNIQUE (tenant_id, environment),
    CONSTRAINT chk_eco1a_zatca_cred_env CHECK (environment IN ('mock', 'sandbox', 'simulation', 'production')),
    CONSTRAINT chk_eco1a_zatca_cred_flags CHECK (invoice_type_flags ~ '^[01]{4}$'),
    CONSTRAINT chk_eco1a_zatca_cred_vat CHECK (org_identifier ~ '^3[0-9]{13}3$'),
    CONSTRAINT chk_eco1a_zatca_cred_status CHECK (status IN ('CSR_GENERATED', 'CCSID_ACTIVE', 'PCSID_ACTIVE', 'REVOKED'))
);

CREATE INDEX IF NOT EXISTS idx_eco1a_zatca_cred_tenant_status
    ON public.zatca_credentials (tenant_id, status, environment);

CREATE TABLE IF NOT EXISTS public.zatca_gateway_logs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    environment VARCHAR(24) NOT NULL,
    operation VARCHAR(32) NOT NULL,
    invoice_uuid VARCHAR(64),
    invoice_hash VARCHAR(128),
    http_status INTEGER NOT NULL DEFAULT 0,
    outcome VARCHAR(32) NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    warnings_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    errors_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_response_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    cleared_xml TEXT,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_eco1a_zatca_log_env CHECK (environment IN ('mock', 'sandbox', 'simulation', 'production')),
    CONSTRAINT chk_eco1a_zatca_log_op CHECK (operation IN ('COMPLIANCE_CSID', 'PRODUCTION_CSID', 'CLEARANCE', 'REPORTING', 'COMPLIANCE_CHECK')),
    CONSTRAINT chk_eco1a_zatca_log_outcome CHECK (outcome IN ('SUCCESS', 'WARNING', 'REJECTED', 'RETRY_PENDING', 'CIRCUIT_OPEN', 'DEAD_LETTER', 'FLAG_OFF')),
    CONSTRAINT chk_eco1a_zatca_log_http CHECK (http_status >= 0 AND http_status <= 599),
    CONSTRAINT chk_eco1a_zatca_log_retry CHECK (retry_count >= 0),
    CONSTRAINT chk_eco1a_zatca_log_latency CHECK (latency_ms >= 0)
);

CREATE INDEX IF NOT EXISTS idx_eco1a_zatca_log_tenant_env_created
    ON public.zatca_gateway_logs (tenant_id, environment, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_eco1a_zatca_log_tenant_outcome
    ON public.zatca_gateway_logs (tenant_id, outcome, created_at DESC);

CREATE TABLE IF NOT EXISTS public.price_lists (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    code VARCHAR(48) NOT NULL,
    name_ar VARCHAR(120) NOT NULL,
    market_code VARCHAR(8) NOT NULL DEFAULT 'SA',
    currency VARCHAR(3) NOT NULL DEFAULT 'SAR',
    tax_regime VARCHAR(24) NOT NULL DEFAULT 'SA_LOCAL_15',
    vat_rate NUMERIC(6, 4) NOT NULL DEFAULT 0.1500,
    fx_rate_from_base NUMERIC(18, 6) NOT NULL DEFAULT 1.000000,
    default_shipping_fee NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    default_customs_pct NUMERIC(6, 4) NOT NULL DEFAULT 0.0000,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    updated_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1a_price_list_tenant_code UNIQUE (tenant_id, code),
    CONSTRAINT chk_eco1a_price_list_code_fmt CHECK (code ~ '^[a-z0-9][a-z0-9_-]{1,47}$'),
    CONSTRAINT chk_eco1a_price_list_market CHECK (market_code IN ('SA', 'YE', 'GCC')),
    CONSTRAINT chk_eco1a_price_list_currency CHECK (currency IN ('SAR', 'YER', 'USD')),
    CONSTRAINT chk_eco1a_price_list_regime CHECK (tax_regime IN ('SA_LOCAL_15', 'EXPORT_0', 'YE_EXEMPT_0')),
    CONSTRAINT chk_eco1a_price_list_vat CHECK (vat_rate >= 0 AND vat_rate <= 1),
    CONSTRAINT chk_eco1a_price_list_fx CHECK (fx_rate_from_base > 0),
    CONSTRAINT chk_eco1a_price_list_ship CHECK (default_shipping_fee >= 0),
    CONSTRAINT chk_eco1a_price_list_customs CHECK (default_customs_pct >= 0 AND default_customs_pct <= 1)
);

CREATE INDEX IF NOT EXISTS idx_eco1a_price_list_tenant_market
    ON public.price_lists (tenant_id, market_code, is_active);

CREATE TABLE IF NOT EXISTS public.price_list_items (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    price_list_id BIGINT NOT NULL REFERENCES public.price_lists(id) ON DELETE CASCADE,
    sku VARCHAR(64) NOT NULL,
    product_name_ar VARCHAR(160) NOT NULL,
    age_group VARCHAR(32) NOT NULL DEFAULT '2-13y',
    garment_type VARCHAR(24) NOT NULL DEFAULT 'ready',
    base_cost_amount NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    list_price_net NUMERIC(14, 2) NOT NULL,
    shipping_addon NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    customs_duty NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    vat_amount NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    final_price_gross NUMERIC(14, 2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1a_price_item_list_sku_age UNIQUE (tenant_id, price_list_id, sku, age_group),
    CONSTRAINT chk_eco1a_price_item_gtype CHECK (garment_type IN ('ready', 'atelier')),
    CONSTRAINT chk_eco1a_price_item_nonneg CHECK (
        base_cost_amount >= 0 AND list_price_net >= 0 AND shipping_addon >= 0
        AND customs_duty >= 0 AND vat_amount >= 0 AND final_price_gross >= 0
    )
);

CREATE INDEX IF NOT EXISTS idx_eco1a_price_item_list_id ON public.price_list_items (price_list_id);
CREATE INDEX IF NOT EXISTS idx_eco1a_price_item_tenant_sku ON public.price_list_items (tenant_id, sku, age_group);

DO $$
DECLARE
    v_tbl TEXT; v_seq TEXT; v_role TEXT;
BEGIN
    FOREACH v_tbl IN ARRAY ARRAY['zatca_credentials', 'zatca_gateway_logs', 'price_lists', 'price_list_items'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', v_tbl);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY;', v_tbl);
        EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON public.%I;', v_tbl);
        EXECUTE format('CREATE POLICY lp_tenant_isolation ON public.%I FOR ALL USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true)) WITH CHECK (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true));', v_tbl);
        EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.%I;', v_tbl);
        EXECUTE format('CREATE POLICY lp_readonly_tenant_select ON public.%I FOR SELECT USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true));', v_tbl);
        v_seq := v_tbl || '_id_seq';
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC;', v_tbl);
        EXECUTE format('REVOKE ALL ON SEQUENCE public.%I FROM PUBLIC;', v_seq);
        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL ON TABLE public.%I FROM %I;', v_tbl, v_role);
                EXECUTE format('REVOKE ALL ON SEQUENCE public.%I FROM %I;', v_seq, v_role);
            END IF;
        END LOOP;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO lp_app_tenant;', v_tbl);
            EXECUTE format('GRANT USAGE, SELECT ON SEQUENCE public.%I TO lp_app_tenant;', v_seq);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
            EXECUTE format('GRANT SELECT ON TABLE public.%I TO lp_readonly_reporting;', v_tbl);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'postgres') THEN
            EXECUTE format('DROP POLICY IF EXISTS postgres_all_%I ON public.%I;', v_tbl, v_tbl);
            EXECUTE format('CREATE POLICY postgres_all_%I ON public.%I FOR ALL TO postgres USING (true) WITH CHECK (true);', v_tbl, v_tbl);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
            EXECUTE format('DROP POLICY IF EXISTS service_role_all_%I ON public.%I;', v_tbl, v_tbl);
            EXECUTE format('CREATE POLICY service_role_all_%I ON public.%I FOR ALL TO service_role USING (true) WITH CHECK (true);', v_tbl, v_tbl);
        END IF;
    END LOOP;
END;
$$;
