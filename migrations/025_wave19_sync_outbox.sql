-- migrations/025_wave19_sync_outbox.sql
-- Wave 19A: Deterministic Local-First Outbox, Cloud Idempotent Ledger & Node Sync State (RLS-Isolated)
BEGIN;

CREATE TABLE IF NOT EXISTS public.sync_outbox (
    id BIGSERIAL PRIMARY KEY,
    event_id VARCHAR(64) NOT NULL,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    node_id VARCHAR(64) NOT NULL DEFAULT 'LOCAL-NODE-01',
    entity_type VARCHAR(64) NOT NULL,
    entity_id VARCHAR(128) NOT NULL,
    operation VARCHAR(32) NOT NULL CHECK (operation IN ('UPSERT', 'DELETE', 'MEDIA_UPLOAD', 'SNAPSHOT')),
    idempotency_key VARCHAR(128) NOT NULL,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload_sha256 VARCHAR(64) NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'IN_FLIGHT', 'SYNCED', 'FAILED', 'DEAD_LETTER')),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 8 CHECK (max_attempts >= 1),
    next_retry_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    synced_at TIMESTAMPTZ,
    UNIQUE (tenant_id, event_id),
    UNIQUE (tenant_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS public.sync_applied_events (
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    idempotency_key VARCHAR(128) NOT NULL,
    event_id VARCHAR(64) NOT NULL,
    source_node_id VARCHAR(64) NOT NULL,
    entity_type VARCHAR(64) NOT NULL,
    entity_id VARCHAR(128) NOT NULL,
    payload_sha256 VARCHAR(64) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS public.sync_node_state (
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE CASCADE,
    node_id VARCHAR(64) NOT NULL,
    node_role VARCHAR(16) NOT NULL DEFAULT 'local' CHECK (node_role IN ('local', 'cloud')),
    is_online BOOLEAN NOT NULL DEFAULT FALSE,
    last_online_at TIMESTAMPTZ,
    last_sync_at TIMESTAMPTZ,
    last_error TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, node_id)
);

CREATE INDEX IF NOT EXISTS idx_sync_outbox_tenant_status_retry
    ON public.sync_outbox (tenant_id, status, next_retry_at ASC, id ASC);

CREATE INDEX IF NOT EXISTS idx_sync_outbox_tenant_created
    ON public.sync_outbox (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_sync_applied_tenant_at
    ON public.sync_applied_events (tenant_id, applied_at DESC);

GRANT SELECT, INSERT, UPDATE, DELETE ON public.sync_outbox TO lp_app_tenant;
GRANT USAGE, SELECT ON SEQUENCE public.sync_outbox_id_seq TO lp_app_tenant;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.sync_applied_events TO lp_app_tenant;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.sync_node_state TO lp_app_tenant;

ALTER TABLE public.sync_outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sync_outbox FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS lp_tenant_isolation ON public.sync_outbox;
CREATE POLICY lp_tenant_isolation ON public.sync_outbox
    AS PERMISSIVE FOR ALL TO lp_app_tenant
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    );

ALTER TABLE public.sync_applied_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sync_applied_events FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS lp_tenant_isolation ON public.sync_applied_events;
CREATE POLICY lp_tenant_isolation ON public.sync_applied_events
    AS PERMISSIVE FOR ALL TO lp_app_tenant
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    );

ALTER TABLE public.sync_node_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sync_node_state FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS lp_tenant_isolation ON public.sync_node_state;
CREATE POLICY lp_tenant_isolation ON public.sync_node_state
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
