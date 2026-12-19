-- migrations/052_eco1b_shipping_cod_portal_capi.sql
-- Wave ECO1B: Shipping Carriers, COD Settlement Batches, Shipments, Replay-Safe Webhooks & Zero-Leak Tracking Tokens
-- Hardened: FORCE RLS, Locked ACLs, Indexed FKs, PG15 + PG17.6 compatible, 2x Idempotent

SET LOCAL lock_timeout = '5s';

CREATE TABLE IF NOT EXISTS public.shipping_carriers (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    code VARCHAR(32) NOT NULL,
    name_ar VARCHAR(120) NOT NULL,
    adapter_type VARCHAR(24) NOT NULL DEFAULT 'local',
    webhook_secret_enc TEXT,
    cod_clearing_account_id VARCHAR(64),
    shipping_expense_account_id VARCHAR(64),
    default_fee NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    currency VARCHAR(3) NOT NULL DEFAULT 'SAR',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1b_carrier_tenant_code UNIQUE (tenant_id, code),
    CONSTRAINT chk_eco1b_carrier_code_fmt CHECK (code ~ '^[a-z0-9][a-z0-9_-]{1,31}$'),
    CONSTRAINT chk_eco1b_carrier_adapter CHECK (adapter_type IN ('local', 'smsa', 'aramex', 'jt')),
    CONSTRAINT chk_eco1b_carrier_curr CHECK (currency IN ('SAR', 'YER', 'USD')),
    CONSTRAINT chk_eco1b_carrier_fee CHECK (default_fee >= 0)
);

CREATE INDEX IF NOT EXISTS idx_eco1b_carrier_tenant_active
    ON public.shipping_carriers (tenant_id, is_active, adapter_type);

CREATE TABLE IF NOT EXISTS public.cod_settlement_batches (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    batch_no VARCHAR(64) NOT NULL,
    carrier_id BIGINT NOT NULL REFERENCES public.shipping_carriers(id) ON DELETE RESTRICT,
    settlement_date DATE NOT NULL DEFAULT CURRENT_DATE,
    bank_account_id VARCHAR(64) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'SAR',
    shipment_count INTEGER NOT NULL DEFAULT 0,
    total_cod_collected NUMERIC(14, 2) NOT NULL,
    total_shipping_fees NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    net_bank_amount NUMERIC(14, 2) NOT NULL,
    journal_entry_id VARCHAR(64),
    bank_reference VARCHAR(120),
    status VARCHAR(24) NOT NULL DEFAULT 'POSTED',
    notes TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1b_cod_batch_tenant_no UNIQUE (tenant_id, batch_no),
    CONSTRAINT chk_eco1b_cod_batch_curr CHECK (currency IN ('SAR', 'YER', 'USD')),
    CONSTRAINT chk_eco1b_cod_batch_status CHECK (status IN ('POSTED', 'REVERSED')),
    CONSTRAINT chk_eco1b_cod_batch_amounts CHECK (
        shipment_count > 0 AND total_cod_collected > 0 AND total_shipping_fees >= 0
        AND net_bank_amount = (total_cod_collected - total_shipping_fees)
    )
);

CREATE INDEX IF NOT EXISTS idx_eco1b_cod_batch_carrier_id
    ON public.cod_settlement_batches (carrier_id);

CREATE INDEX IF NOT EXISTS idx_eco1b_cod_batch_tenant_carrier_date
    ON public.cod_settlement_batches (tenant_id, carrier_id, settlement_date DESC);

CREATE TABLE IF NOT EXISTS public.shipments (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    order_id VARCHAR(64) NOT NULL,
    carrier_id BIGINT NOT NULL REFERENCES public.shipping_carriers(id) ON DELETE RESTRICT,
    tracking_no VARCHAR(96) NOT NULL,
    waybill_url TEXT,
    status VARCHAR(24) NOT NULL DEFAULT 'CREATED',
    garment_type VARCHAR(24) NOT NULL DEFAULT 'ready',
    is_cod BOOLEAN NOT NULL DEFAULT TRUE,
    cod_amount NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    shipping_fee NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    rto_fee NUMERIC(14, 2) NOT NULL DEFAULT 0.00,
    currency VARCHAR(3) NOT NULL DEFAULT 'SAR',
    cod_collected_at TIMESTAMPTZ,
    settled_at TIMESTAMPTZ,
    settlement_batch_id BIGINT REFERENCES public.cod_settlement_batches(id) ON DELETE RESTRICT,
    cod_journal_entry_id VARCHAR(64),
    rto_journal_entry_id VARCHAR(64),
    credit_note_id VARCHAR(64),
    updated_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1b_shipment_tenant_tracking UNIQUE (tenant_id, tracking_no),
    CONSTRAINT chk_eco1b_shipment_status CHECK (status IN ('CREATED', 'PICKED_UP', 'IN_TRANSIT', 'DELIVERED', 'RTO')),
    CONSTRAINT chk_eco1b_shipment_gtype CHECK (garment_type IN ('ready', 'atelier')),
    CONSTRAINT chk_eco1b_shipment_curr CHECK (currency IN ('SAR', 'YER', 'USD')),
    CONSTRAINT chk_eco1b_shipment_nonneg CHECK (cod_amount >= 0 AND shipping_fee >= 0 AND rto_fee >= 0)
);

CREATE INDEX IF NOT EXISTS idx_eco1b_shipment_carrier_id
    ON public.shipments (carrier_id);

CREATE INDEX IF NOT EXISTS idx_eco1b_shipment_batch_id
    ON public.shipments (settlement_batch_id);

CREATE INDEX IF NOT EXISTS idx_eco1b_shipment_tenant_order
    ON public.shipments (tenant_id, order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_eco1b_shipment_tenant_cod_open
    ON public.shipments (tenant_id, carrier_id, status)
    WHERE is_cod = TRUE AND settled_at IS NULL;

CREATE TABLE IF NOT EXISTS public.shipping_webhook_events (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    carrier_id BIGINT NOT NULL REFERENCES public.shipping_carriers(id) ON DELETE RESTRICT,
    event_id VARCHAR(128) NOT NULL,
    tracking_no VARCHAR(96) NOT NULL,
    mapped_status VARCHAR(24) NOT NULL,
    payload_sha256 VARCHAR(64) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1b_wh_tenant_carrier_event UNIQUE (tenant_id, carrier_id, event_id),
    CONSTRAINT chk_eco1b_wh_status CHECK (mapped_status IN ('CREATED', 'PICKED_UP', 'IN_TRANSIT', 'DELIVERED', 'RTO'))
);

CREATE INDEX IF NOT EXISTS idx_eco1b_wh_carrier_id
    ON public.shipping_webhook_events (carrier_id);

CREATE TABLE IF NOT EXISTS public.order_tracking_tokens (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    order_id VARCHAR(64) NOT NULL,
    token_hash VARCHAR(64) NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    last_accessed_at TIMESTAMPTZ,
    access_count INTEGER NOT NULL DEFAULT 0,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_eco1b_track_token_hash UNIQUE (token_hash),
    CONSTRAINT chk_eco1b_track_hash_hex CHECK (token_hash ~ '^[a-f0-9]{64}$'),
    CONSTRAINT chk_eco1b_track_access_cnt CHECK (access_count >= 0)
);

CREATE INDEX IF NOT EXISTS idx_eco1b_track_tenant_order
    ON public.order_tracking_tokens (tenant_id, order_id, created_at DESC);

DO $$
DECLARE
    v_tbl TEXT; v_seq TEXT; v_role TEXT;
BEGIN
    FOREACH v_tbl IN ARRAY ARRAY[
        'shipping_carriers',
        'cod_settlement_batches',
        'shipments',
        'shipping_webhook_events',
        'order_tracking_tokens'
    ] LOOP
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
