-- migrations/038_wave33_fx_revaluation.sql
-- Wave 33 (IAS 21): Unrealized FX Revaluation Runs Ledger, Immutability Guard & COA Accounts
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

CREATE TABLE IF NOT EXISTS public.fx_revaluation_runs (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE CASCADE,
    run_no VARCHAR(64) NOT NULL,
    revaluation_date DATE NOT NULL,
    reversal_date DATE,
    period_key VARCHAR(16) NOT NULL,
    base_currency VARCHAR(10) NOT NULL DEFAULT 'YER',
    closing_rates_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    items_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    total_gain_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (total_gain_base >= 0),
    total_loss_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (total_loss_base >= 0),
    journal_entry_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    auto_reversal_entry_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    status VARCHAR(16) NOT NULL DEFAULT 'POSTED' CHECK (status IN ('POSTED', 'REVERSED')),
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, run_no)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_fx_reval_runs_tenant_period_active
    ON public.fx_revaluation_runs (tenant_id, period_key)
    WHERE status = 'POSTED';

CREATE INDEX IF NOT EXISTS idx_fx_reval_runs_tenant_date
    ON public.fx_revaluation_runs (tenant_id, revaluation_date DESC, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_fk_w33_fx_reval_runs_je
    ON public.fx_revaluation_runs (journal_entry_id);

CREATE INDEX IF NOT EXISTS idx_fk_w33_fx_reval_runs_rev_je
    ON public.fx_revaluation_runs (auto_reversal_entry_id);

CREATE OR REPLACE FUNCTION public.fn_guard_fx_reval_runs_immutability()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF COALESCE(OLD.status, '') IN ('POSTED', 'REVERSED') OR OLD.journal_entry_id IS NOT NULL THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 21 FX Revaluation Guard): محظور حذف تشغيل إعادة التقييم المرحّل [%] نهائياً.', OLD.run_no
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF COALESCE(OLD.status, '') IN ('POSTED', 'REVERSED') THEN
        IF (OLD.run_no IS DISTINCT FROM NEW.run_no)
           OR (OLD.revaluation_date IS DISTINCT FROM NEW.revaluation_date)
           OR (OLD.period_key IS DISTINCT FROM NEW.period_key)
           OR (OLD.total_gain_base IS DISTINCT FROM NEW.total_gain_base)
           OR (OLD.total_loss_base IS DISTINCT FROM NEW.total_loss_base)
           OR (OLD.journal_entry_id IS DISTINCT FROM NEW.journal_entry_id)
           OR (OLD.auto_reversal_entry_id IS DISTINCT FROM NEW.auto_reversal_entry_id)
           OR (OLD.tenant_id IS DISTINCT FROM NEW.tenant_id)
           OR (OLD.status = 'REVERSED' AND NEW.status IS DISTINCT FROM 'REVERSED') THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 21 FX Revaluation Guard): سجل إعادة التقييم المرحّل [%] مقفل ضد التعديل.', OLD.run_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_fx_reval_runs_immutability ON public.fx_revaluation_runs;
CREATE TRIGGER trg_guard_fx_reval_runs_immutability
    BEFORE UPDATE OR DELETE ON public.fx_revaluation_runs
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_fx_reval_runs_immutability();

ALTER TABLE public.fx_revaluation_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.fx_revaluation_runs FORCE ROW LEVEL SECURITY;

DO $$
DECLARE
    v_role TEXT;
BEGIN
    REVOKE ALL PRIVILEGES ON TABLE public.fx_revaluation_runs FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.fn_guard_fx_reval_runs_immutability() FROM PUBLIC;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.fx_revaluation_runs FROM %I', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_guard_fx_reval_runs_immutability() FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT SELECT, INSERT, UPDATE ON TABLE public.fx_revaluation_runs TO lp_app_tenant;
        GRANT EXECUTE ON FUNCTION public.fn_guard_fx_reval_runs_immutability() TO lp_app_tenant;
        DROP POLICY IF EXISTS lp_tenant_isolation ON public.fx_revaluation_runs;
        CREATE POLICY lp_tenant_isolation ON public.fx_revaluation_runs
            FOR ALL TO lp_app_tenant
            USING (
                NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
                AND tenant_id::text = current_setting('app.current_tenant_id', true)
            )
            WITH CHECK (
                NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
                AND tenant_id::text = current_setting('app.current_tenant_id', true)
            );
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        GRANT SELECT ON TABLE public.fx_revaluation_runs TO lp_readonly_reporting;
        DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.fx_revaluation_runs;
        CREATE POLICY lp_readonly_tenant_select ON public.fx_revaluation_runs
            FOR SELECT TO lp_readonly_reporting
            USING (
                NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
                AND tenant_id::text = current_setting('app.current_tenant_id', true)
            );
    END IF;
END
$$;

-- Seed IAS 21 Unrealized FX Gain / Loss accounts if missing (PG15 + Supabase safe)
DO $$
BEGIN
    IF to_regclass('public.chart_of_accounts') IS NOT NULL
       AND EXISTS (SELECT 1 FROM public.chart_of_accounts WHERE id = 'ACC-4')
       AND EXISTS (SELECT 1 FROM public.chart_of_accounts WHERE id = 'ACC-5') THEN
        INSERT INTO public.chart_of_accounts (
            id, account_code, account_name, account_name_en, account_type,
            account_category, parent_account_id, parent_account_code, level,
            is_group, is_postable, is_active, normal_balance, currency
        ) VALUES (
            'ACC-402-2', '402.2', 'أرباح فروق أسعار الصرف غير المحققة',
            'Unrealized Foreign Exchange Gains (IAS 21)', 'إيرادات',
            'Exchange_Gain_Unrealized', 'ACC-4', '4', 2,
            FALSE, TRUE, TRUE, 'Credit', 'YER'
        ) ON CONFLICT DO NOTHING;

        INSERT INTO public.chart_of_accounts (
            id, account_code, account_name, account_name_en, account_type,
            account_category, parent_account_id, parent_account_code, level,
            is_group, is_postable, is_active, normal_balance, currency
        ) VALUES (
            'ACC-506-2', '506.2', 'خسائر فروق أسعار الصرف غير المحققة',
            'Unrealized Foreign Exchange Losses (IAS 21)', 'مصروفات',
            'Exchange_Loss_Unrealized', 'ACC-5', '5', 2,
            FALSE, TRUE, TRUE, 'Debit', 'YER'
        ) ON CONFLICT DO NOTHING;
    END IF;
END
$$;
