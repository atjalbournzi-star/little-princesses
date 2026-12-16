-- migrations/042_wave37_budgets_variance_control.sql
-- Wave 37 (BUD1): Operating Budgets, Cost-Center Variance Control & Immutable Budget Transfers
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

CREATE TABLE IF NOT EXISTS public.budgets (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    budget_code VARCHAR(64) NOT NULL,
    name VARCHAR(200) NOT NULL,
    fiscal_year INT NOT NULL CHECK (fiscal_year BETWEEN 2020 AND 2100),
    control_mode VARCHAR(20) NOT NULL DEFAULT 'ADVISORY'
        CHECK (control_mode IN ('OFF', 'ADVISORY', 'HARD_BLOCK')),
    status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
        CHECK (status IN ('DRAFT', 'ACTIVE', 'CLOSED')),
    currency VARCHAR(16) NOT NULL DEFAULT 'YER',
    notes TEXT,
    created_by VARCHAR(64),
    approved_by VARCHAR(64),
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, budget_code)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_w37_budgets_one_active_per_year
    ON public.budgets (tenant_id, fiscal_year)
    WHERE status = 'ACTIVE';

CREATE TABLE IF NOT EXISTS public.budget_lines (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    budget_id VARCHAR(64) NOT NULL REFERENCES public.budgets(id) ON DELETE CASCADE,
    account_id VARCHAR(64) NOT NULL REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    cost_center_id VARCHAR(64) REFERENCES public.cost_centers(id) ON DELETE RESTRICT,
    period_month INT NOT NULL CHECK (period_month BETWEEN 1 AND 12),
    planned_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (planned_amount >= 0),
    revised_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (revised_amount >= 0),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_w37_budget_lines_scope
    ON public.budget_lines (tenant_id, budget_id, account_id, COALESCE(cost_center_id, '__ALL__'), period_month);

CREATE INDEX IF NOT EXISTS idx_fk_w37_budget_lines_budget_id
    ON public.budget_lines (budget_id);

CREATE INDEX IF NOT EXISTS idx_fk_w37_budget_lines_account_id
    ON public.budget_lines (account_id);

CREATE INDEX IF NOT EXISTS idx_fk_w37_budget_lines_cc_id
    ON public.budget_lines (cost_center_id);

CREATE TABLE IF NOT EXISTS public.budget_transfers (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    budget_id VARCHAR(64) NOT NULL REFERENCES public.budgets(id) ON DELETE RESTRICT,
    from_line_id VARCHAR(64) NOT NULL REFERENCES public.budget_lines(id) ON DELETE RESTRICT,
    to_line_id VARCHAR(64) NOT NULL REFERENCES public.budget_lines(id) ON DELETE RESTRICT,
    amount NUMERIC(18, 4) NOT NULL CHECK (amount > 0),
    reason TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (from_line_id <> to_line_id)
);

CREATE INDEX IF NOT EXISTS idx_w37_budget_transfers_tenant_budget
    ON public.budget_transfers (tenant_id, budget_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_fk_w37_budget_transfers_budget_id
    ON public.budget_transfers (budget_id);

CREATE INDEX IF NOT EXISTS idx_fk_w37_budget_transfers_from_line
    ON public.budget_transfers (from_line_id);

CREATE INDEX IF NOT EXISTS idx_fk_w37_budget_transfers_to_line
    ON public.budget_transfers (to_line_id);

CREATE OR REPLACE FUNCTION public.fn_guard_budget_transfer_immutability()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'DELETE' AND current_setting('app.allow_audit_test_cleanup', true) = 'on' THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'Budget transfer ledger record [%] is immutable and cannot be modified or deleted.', OLD.id
        USING ERRCODE = 'restrict_violation';
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_budget_transfer_immutability ON public.budget_transfers;
CREATE TRIGGER trg_guard_budget_transfer_immutability
    BEFORE UPDATE OR DELETE ON public.budget_transfers
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_budget_transfer_immutability();

ALTER TABLE public.budgets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.budgets FORCE ROW LEVEL SECURITY;
ALTER TABLE public.budget_lines ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.budget_lines FORCE ROW LEVEL SECURITY;
ALTER TABLE public.budget_transfers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.budget_transfers FORCE ROW LEVEL SECURITY;

DO $$
DECLARE
    v_role TEXT;
    v_tbl TEXT;
BEGIN
    REVOKE ALL ON FUNCTION public.fn_guard_budget_transfer_immutability() FROM PUBLIC;
    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_guard_budget_transfer_immutability() FROM %I', v_role);
        END IF;
    END LOOP;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT EXECUTE ON FUNCTION public.fn_guard_budget_transfer_immutability() TO lp_app_tenant;
    END IF;

    FOREACH v_tbl IN ARRAY ARRAY['budgets', 'budget_lines', 'budget_transfers'] LOOP
        EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM PUBLIC', v_tbl);

        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM %I', v_tbl, v_role);
            END IF;
        END LOOP;

        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO lp_app_tenant', v_tbl);
            EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON public.%I', v_tbl);
            EXECUTE format(
                'CREATE POLICY lp_tenant_isolation ON public.%I FOR ALL TO lp_app_tenant '
                'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true)) '
                'WITH CHECK (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true))',
                v_tbl
            );
        END IF;

        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
            EXECUTE format('GRANT SELECT ON TABLE public.%I TO lp_readonly_reporting', v_tbl);
            EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.%I', v_tbl);
            EXECUTE format(
                'CREATE POLICY lp_readonly_tenant_select ON public.%I FOR SELECT TO lp_readonly_reporting '
                'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true))',
                v_tbl
            );
        END IF;
    END LOOP;
END
$$;
