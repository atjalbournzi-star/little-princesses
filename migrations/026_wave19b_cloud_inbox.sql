-- migrations/026_wave19b_cloud_inbox.sql
-- Wave 19B: Cloud-to-Local Safe Inbox (Non-Colliding CLD/UUID Refs, Strict States & RLS Isolation)
BEGIN;

CREATE TABLE IF NOT EXISTS public.sync_cloud_inbox (
    id BIGSERIAL PRIMARY KEY,
    cloud_ref_id VARCHAR(64) NOT NULL
        CHECK (
            cloud_ref_id ~ '^CLD-[A-Za-z0-9_-]{4,60}$'
            OR cloud_ref_id ~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
        ),
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    source_node_id VARCHAR(64) NOT NULL DEFAULT 'CLOUD-EDGE-01',
    record_type VARCHAR(32) NOT NULL
        CHECK (record_type IN ('draft_order', 'studio_measurement', 'customer_lead')),
    idempotency_key VARCHAR(128) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload_sha256 VARCHAR(64) NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING_PULL'
        CHECK (status IN ('PENDING_PULL', 'PULLED', 'APPROVED', 'REJECTED')),
    local_entity_type VARCHAR(64),
    local_entity_id VARCHAR(128),
    reviewed_by VARCHAR(64),
    review_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    pulled_at TIMESTAMPTZ,
    reviewed_at TIMESTAMPTZ,
    UNIQUE (tenant_id, cloud_ref_id),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS idx_sync_cloud_inbox_tenant_status
    ON public.sync_cloud_inbox (tenant_id, status, created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_sync_cloud_inbox_tenant_type
    ON public.sync_cloud_inbox (tenant_id, record_type, status, id DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.sync_cloud_inbox TO lp_app_tenant;
GRANT USAGE, SELECT ON SEQUENCE public.sync_cloud_inbox_id_seq TO lp_app_tenant;

ALTER TABLE public.sync_cloud_inbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sync_cloud_inbox FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS lp_tenant_isolation ON public.sync_cloud_inbox;
CREATE POLICY lp_tenant_isolation ON public.sync_cloud_inbox
    AS PERMISSIVE FOR ALL TO lp_app_tenant
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    );

COMMIT;