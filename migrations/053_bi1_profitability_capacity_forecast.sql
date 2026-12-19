-- migrations/053_bi1_profitability_capacity_forecast.sql
-- Wave BI1: Executive Unit Economics, Atelier Capacity Planning, Seasonal Forecasting & Anomaly Radar
-- Hardened: Additive-Only, FORCE RLS, Locked ACLs, SET search_path, PG15 + PG17.6 compatible, 2x Idempotent

SET LOCAL lock_timeout = '5s';
SET LOCAL search_path = public, pg_temp;

ALTER TABLE public.inventory ADD COLUMN IF NOT EXISTS reorder_point NUMERIC(14, 4) DEFAULT 0.0000;
ALTER TABLE public.inventory ADD COLUMN IF NOT EXISTS lead_time_days INTEGER DEFAULT 7;
ALTER TABLE public.inventory ADD COLUMN IF NOT EXISTS safety_stock NUMERIC(14, 4) DEFAULT 0.0000;
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS standard_labor_minutes INTEGER DEFAULT 180;
ALTER TABLE public.employees ADD COLUMN IF NOT EXISTS daily_capacity_minutes INTEGER DEFAULT 480;

CREATE TABLE IF NOT EXISTS public.bi_stage_capacity_profiles (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    category_code VARCHAR(64) NOT NULL DEFAULT 'DEFAULT',
    stage_code VARCHAR(32) NOT NULL,
    standard_minutes_per_piece INTEGER NOT NULL DEFAULT 60,
    default_daily_minutes INTEGER NOT NULL DEFAULT 480,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_bi1_stage_prof_tenant_cat_stg UNIQUE (tenant_id, category_code, stage_code),
    CONSTRAINT chk_bi1_stage_code CHECK (stage_code IN ('cutting', 'sewing', 'embroidery', 'finishing', 'packaging')),
    CONSTRAINT chk_bi1_std_mins_pos CHECK (standard_minutes_per_piece > 0 AND default_daily_minutes > 0)
);

CREATE INDEX IF NOT EXISTS idx_bi1_stage_prof_tenant
    ON public.bi_stage_capacity_profiles (tenant_id, category_code);

CREATE TABLE IF NOT EXISTS public.bi_seasonal_multipliers (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    season_code VARCHAR(48) NOT NULL,
    season_name_ar VARCHAR(120) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    demand_multiplier NUMERIC(8, 4) NOT NULL DEFAULT 1.0000,
    capacity_buffer_days INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_bi1_season_tenant_code UNIQUE (tenant_id, season_code),
    CONSTRAINT chk_bi1_season_dates CHECK (end_date >= start_date),
    CONSTRAINT chk_bi1_season_mult CHECK (demand_multiplier >= 0.2500 AND demand_multiplier <= 5.0000),
    CONSTRAINT chk_bi1_season_buf CHECK (capacity_buffer_days >= 0 AND capacity_buffer_days <= 30)
);

CREATE INDEX IF NOT EXISTS idx_bi1_seasons_tenant_dates
    ON public.bi_seasonal_multipliers (tenant_id, is_active, start_date, end_date);

CREATE TABLE IF NOT EXISTS public.bi_anomaly_alerts (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    fingerprint VARCHAR(96) NOT NULL,
    anomaly_type VARCHAR(48) NOT NULL,
    severity VARCHAR(16) NOT NULL DEFAULT 'MEDIUM',
    entity_type VARCHAR(32) NOT NULL,
    entity_id VARCHAR(64) NOT NULL,
    metric_value NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    baseline_value NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    deviation_pct NUMERIC(10, 4) NOT NULL DEFAULT 0.0000,
    title_ar VARCHAR(180) NOT NULL,
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(24) NOT NULL DEFAULT 'OPEN',
    detected_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMPTZ,
    resolved_by VARCHAR(64),
    CONSTRAINT uq_bi1_anomaly_tenant_fp UNIQUE (tenant_id, fingerprint),
    CONSTRAINT chk_bi1_anomaly_type CHECK (anomaly_type IN (
        'EXCEPTIONAL_DISCOUNT', 'ABNORMAL_SCRAP_SPIKE', 'SIZE_RETURN_SPIKE',
        'AR_COLLECTION_SLOWDOWN', 'VARIABLE_EXPENSE_JUMP'
    )),
    CONSTRAINT chk_bi1_anomaly_sev CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    CONSTRAINT chk_bi1_anomaly_status CHECK (status IN ('OPEN', 'ACKNOWLEDGED', 'DISMISSED'))
);

CREATE INDEX IF NOT EXISTS idx_bi1_anomalies_tenant_status
    ON public.bi_anomaly_alerts (tenant_id, status, detected_at DESC);

DO $$
DECLARE
    v_tbl TEXT; v_seq TEXT; v_role TEXT;
BEGIN
    FOREACH v_tbl IN ARRAY ARRAY[
        'bi_stage_capacity_profiles',
        'bi_seasonal_multipliers',
        'bi_anomaly_alerts'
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
