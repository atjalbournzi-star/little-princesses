-- migrations/050_ops_ux1_notifications_and_search.sql
-- Wave OPS_UX1: Event-Driven WhatsApp Customer Notification Templates & Idempotent Logs (FORCE RLS, PG15 + PG17.6, 2x Idempotent)

SET LOCAL lock_timeout = '5s';

CREATE TABLE IF NOT EXISTS public.customer_notification_templates (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    stage_key VARCHAR(64) NOT NULL,
    template_name VARCHAR(120) NOT NULL,
    body_ar TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    quiet_start_hour SMALLINT NOT NULL DEFAULT 22 CHECK (quiet_start_hour >= 0 AND quiet_start_hour <= 23),
    quiet_end_hour SMALLINT NOT NULL DEFAULT 8 CHECK (quiet_end_hour >= 0 AND quiet_end_hour <= 23),
    updated_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_ops_ux1_notif_tpl_tenant_stage UNIQUE (tenant_id, stage_key),
    CONSTRAINT chk_ops_ux1_tpl_stage_fmt CHECK (stage_key ~ '^[a-z0-9][a-z0-9_.-]{1,63}$')
);

CREATE INDEX IF NOT EXISTS idx_ops_ux1_notif_tpl_tenant_active
    ON public.customer_notification_templates (tenant_id, is_active, stage_key);

CREATE TABLE IF NOT EXISTS public.customer_notification_logs (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    order_id VARCHAR(64),
    customer_id VARCHAR(64),
    stage_key VARCHAR(64) NOT NULL,
    channel VARCHAR(32) NOT NULL DEFAULT 'whatsapp',
    delivery_mode VARCHAR(32) NOT NULL DEFAULT 'cloud_api',
    phone_masked VARCHAR(32) NOT NULL,
    phone_hash VARCHAR(64) NOT NULL,
    idempotency_key VARCHAR(128) NOT NULL,
    message_preview TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'QUEUED',
    provider_message_id VARCHAR(128),
    error_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMPTZ,
    CONSTRAINT uq_ops_ux1_notif_log_tenant_idem UNIQUE (tenant_id, idempotency_key),
    CONSTRAINT chk_ops_ux1_notif_log_status CHECK (status IN ('QUEUED', 'SENT', 'SKIPPED_QUIET_HOURS', 'SKIPPED_OPT_OUT', 'SKIPPED_FLAG_OFF', 'FAILED', 'MANUAL_LINK'))
);

CREATE INDEX IF NOT EXISTS idx_ops_ux1_notif_log_tenant_order
    ON public.customer_notification_logs (tenant_id, order_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_ops_ux1_notif_log_tenant_status
    ON public.customer_notification_logs (tenant_id, status, created_at DESC);

DO $$
DECLARE
    v_tbl TEXT;
    v_seq TEXT;
    v_role TEXT;
BEGIN
    FOREACH v_tbl IN ARRAY ARRAY['customer_notification_templates', 'customer_notification_logs'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', v_tbl);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY;', v_tbl);

        EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON public.%I;', v_tbl);
        EXECUTE format(
            'CREATE POLICY lp_tenant_isolation ON public.%I FOR ALL USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true)) WITH CHECK (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true));',
            v_tbl
        );

        EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.%I;', v_tbl);
        EXECUTE format(
            'CREATE POLICY lp_readonly_tenant_select ON public.%I FOR SELECT USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true));',
            v_tbl
        );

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
