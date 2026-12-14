-- migrations/044_wave39_hr_accruals_payslip_lock.sql
-- Wave 39 (HR3 / IAS 19): EOSB & Leave Accruals, Immutable Payslip Lock (payroll_items) & COA Provisions
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'employees' AND column_name = 'hire_date') THEN
        ALTER TABLE public.employees ADD COLUMN hire_date DATE;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'employees' AND column_name = 'annual_leave_days') THEN
        ALTER TABLE public.employees ADD COLUMN annual_leave_days NUMERIC(6, 2) NOT NULL DEFAULT 30.00;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'employees' AND column_name = 'eosb_accrued_balance') THEN
        ALTER TABLE public.employees ADD COLUMN eosb_accrued_balance NUMERIC(18, 4) NOT NULL DEFAULT 0.0000;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'employees' AND column_name = 'leave_accrued_days') THEN
        ALTER TABLE public.employees ADD COLUMN leave_accrued_days NUMERIC(8, 2) NOT NULL DEFAULT 0.00;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'employees' AND column_name = 'leave_accrued_balance') THEN
        ALTER TABLE public.employees ADD COLUMN leave_accrued_balance NUMERIC(18, 4) NOT NULL DEFAULT 0.0000;
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_w39_emp_annual_leave_nonneg' AND conrelid = 'public.employees'::regclass) THEN
        ALTER TABLE public.employees ADD CONSTRAINT chk_w39_emp_annual_leave_nonneg CHECK (annual_leave_days >= 0 AND annual_leave_days <= 365);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_w39_emp_eosb_nonneg' AND conrelid = 'public.employees'::regclass) THEN
        ALTER TABLE public.employees ADD CONSTRAINT chk_w39_emp_eosb_nonneg CHECK (eosb_accrued_balance >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_w39_emp_leave_days_nonneg' AND conrelid = 'public.employees'::regclass) THEN
        ALTER TABLE public.employees ADD CONSTRAINT chk_w39_emp_leave_days_nonneg CHECK (leave_accrued_days >= 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_w39_emp_leave_bal_nonneg' AND conrelid = 'public.employees'::regclass) THEN
        ALTER TABLE public.employees ADD CONSTRAINT chk_w39_emp_leave_bal_nonneg CHECK (leave_accrued_balance >= 0);
    END IF;

    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'payroll_items' AND column_name = 'payslip_hash') THEN
        ALTER TABLE public.payroll_items ADD COLUMN payslip_hash VARCHAR(64);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'payroll_items' AND column_name = 'payslip_snapshot') THEN
        ALTER TABLE public.payroll_items ADD COLUMN payslip_snapshot JSONB;
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.hr_accrual_entries (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    period_key VARCHAR(16) NOT NULL,
    employee_id VARCHAR(64) NOT NULL REFERENCES public.employees(id) ON DELETE RESTRICT,
    accrual_type VARCHAR(16) NOT NULL CHECK (accrual_type IN ('EOSB', 'LEAVE')),
    entry_kind VARCHAR(16) NOT NULL DEFAULT 'ACCRUAL' CHECK (entry_kind IN ('ACCRUAL', 'SETTLEMENT', 'REVERSAL')),
    service_months NUMERIC(10, 2) NOT NULL DEFAULT 0.00 CHECK (service_months >= 0),
    days_delta NUMERIC(8, 2) NOT NULL DEFAULT 0.00,
    amount_base NUMERIC(18, 4) NOT NULL CHECK (amount_base >= 0),
    cost_center_id VARCHAR(64) REFERENCES public.cost_centers(id) ON DELETE RESTRICT,
    journal_entry_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    payment_id VARCHAR(64) REFERENCES public.payments(id) ON DELETE RESTRICT,
    status VARCHAR(16) NOT NULL DEFAULT 'POSTED' CHECK (status IN ('POSTED', 'REVERSED')),
    notes TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_w39_hr_accruals_posted_period
    ON public.hr_accrual_entries (tenant_id, period_key, employee_id, accrual_type)
    WHERE status = 'POSTED' AND entry_kind = 'ACCRUAL';

CREATE INDEX IF NOT EXISTS idx_fk_w39_hr_accruals_employee_id
    ON public.hr_accrual_entries (employee_id);

CREATE INDEX IF NOT EXISTS idx_fk_w39_hr_accruals_cc_id
    ON public.hr_accrual_entries (cost_center_id);

CREATE INDEX IF NOT EXISTS idx_fk_w39_hr_accruals_je_id
    ON public.hr_accrual_entries (journal_entry_id);

CREATE INDEX IF NOT EXISTS idx_fk_w39_hr_accruals_pay_id
    ON public.hr_accrual_entries (payment_id);

CREATE OR REPLACE FUNCTION public.fn_guard_hr_accrual_immutability()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF COALESCE(OLD.status, '') IN ('POSTED', 'REVERSED') OR OLD.journal_entry_id IS NOT NULL THEN
            RAISE EXCEPTION 'IAS 19 HR Accrual Guard: cannot delete posted accrual entry [%].', OLD.id
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF COALESCE(OLD.status, '') IN ('POSTED', 'REVERSED') THEN
        IF (OLD.period_key IS DISTINCT FROM NEW.period_key)
           OR (OLD.employee_id IS DISTINCT FROM NEW.employee_id)
           OR (OLD.accrual_type IS DISTINCT FROM NEW.accrual_type)
           OR (OLD.entry_kind IS DISTINCT FROM NEW.entry_kind)
           OR (OLD.service_months IS DISTINCT FROM NEW.service_months)
           OR (OLD.days_delta IS DISTINCT FROM NEW.days_delta)
           OR (OLD.amount_base IS DISTINCT FROM NEW.amount_base)
           OR (OLD.journal_entry_id IS DISTINCT FROM NEW.journal_entry_id)
           OR (OLD.payment_id IS DISTINCT FROM NEW.payment_id)
           OR (OLD.tenant_id IS DISTINCT FROM NEW.tenant_id)
           OR (OLD.status = 'REVERSED' AND NEW.status IS DISTINCT FROM 'REVERSED') THEN
            RAISE EXCEPTION 'IAS 19 HR Accrual Guard: posted accrual entry [%] is immutable.', OLD.id
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_hr_accrual_immutability ON public.hr_accrual_entries;
CREATE TRIGGER trg_guard_hr_accrual_immutability
    BEFORE UPDATE OR DELETE ON public.hr_accrual_entries
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_hr_accrual_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_payroll_item_immutability()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
DECLARE
    v_locked BOOLEAN := FALSE;
BEGIN
    v_locked := (
        COALESCE(OLD.payment_status, '') LIKE '%تم الصرف%'
        OR LOWER(COALESCE(OLD.payment_status, '')) IN ('paid', 'disbursed', 'posted', 'approved')
        OR OLD.payment_id IS NOT NULL
        OR EXISTS (
            SELECT 1 FROM public.payroll_runs r
            WHERE r.id = OLD.payroll_run_id
              AND (
                  COALESCE(r.status, '') LIKE '%تم الصرف%'
                  OR LOWER(COALESCE(r.status, '')) IN ('paid', 'disbursed', 'posted', 'approved')
                  OR r.disbursed_at IS NOT NULL
              )
        )
    );
    IF NOT v_locked THEN
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        RETURN NEW;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'IFRS Payslip Guard: cannot delete approved/paid payroll_item [%].', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF (OLD.payroll_run_id IS DISTINCT FROM NEW.payroll_run_id)
       OR (OLD.employee_id IS DISTINCT FROM NEW.employee_id)
       OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount)
       OR (OLD.piece_rate_total IS DISTINCT FROM NEW.piece_rate_total)
       OR (OLD.incentives IS DISTINCT FROM NEW.incentives)
       OR (OLD.deductions IS DISTINCT FROM NEW.deductions)
       OR (OLD.advances_recovered IS DISTINCT FROM NEW.advances_recovered)
       OR (OLD.net_payable IS DISTINCT FROM NEW.net_payable)
       OR (OLD.payment_status IS DISTINCT FROM NEW.payment_status)
       OR (OLD.payment_id IS DISTINCT FROM NEW.payment_id)
       OR (OLD.voucher_no IS DISTINCT FROM NEW.voucher_no)
       OR (OLD.entry_no IS DISTINCT FROM NEW.entry_no)
       OR (OLD.pieces_count IS DISTINCT FROM NEW.pieces_count)
       OR (OLD.tenant_id IS DISTINCT FROM NEW.tenant_id)
       OR (OLD.payslip_hash IS NOT NULL AND OLD.payslip_hash IS DISTINCT FROM NEW.payslip_hash)
       OR (OLD.payslip_snapshot IS NOT NULL AND OLD.payslip_snapshot IS DISTINCT FROM NEW.payslip_snapshot) THEN
        RAISE EXCEPTION 'IFRS Payslip Guard: approved/paid payroll_item [%] is immutable.', OLD.id
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_payroll_item_immutability ON public.payroll_items;
CREATE TRIGGER trg_guard_payroll_item_immutability
    BEFORE UPDATE OR DELETE ON public.payroll_items
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_payroll_item_immutability();

ALTER TABLE public.hr_accrual_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.hr_accrual_entries FORCE ROW LEVEL SECURITY;

DO $$
DECLARE
    v_role TEXT;
    v_fn TEXT;
BEGIN
    FOREACH v_fn IN ARRAY ARRAY['fn_guard_hr_accrual_immutability', 'fn_guard_payroll_item_immutability'] LOOP
        EXECUTE format('REVOKE ALL ON FUNCTION public.%I() FROM PUBLIC', v_fn);
        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL ON FUNCTION public.%I() FROM %I', v_fn, v_role);
            END IF;
        END LOOP;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT EXECUTE ON FUNCTION public.%I() TO lp_app_tenant', v_fn);
        END IF;
    END LOOP;

    REVOKE ALL PRIVILEGES ON TABLE public.hr_accrual_entries FROM PUBLIC;
    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.hr_accrual_entries FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.hr_accrual_entries TO lp_app_tenant;
        DROP POLICY IF EXISTS lp_tenant_isolation ON public.hr_accrual_entries;
        CREATE POLICY lp_tenant_isolation ON public.hr_accrual_entries FOR ALL TO lp_app_tenant
            USING (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true))
            WITH CHECK (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true));
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        GRANT SELECT ON TABLE public.hr_accrual_entries TO lp_readonly_reporting;
        DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.hr_accrual_entries;
        CREATE POLICY lp_readonly_tenant_select ON public.hr_accrual_entries FOR SELECT TO lp_readonly_reporting
            USING (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true));
    END IF;
END
$$;

-- Seed IAS 19 Employee Benefit Provision & Expense Accounts (ACC-205, ACC-206, ACC-511)
DO $$
BEGIN
    IF to_regclass('public.chart_of_accounts') IS NOT NULL THEN
        IF EXISTS (SELECT 1 FROM public.chart_of_accounts WHERE id = 'ACC-2') THEN
            INSERT INTO public.chart_of_accounts (
                id, account_code, account_name, account_name_en, account_type,
                account_category, parent_account_id, parent_account_code, level,
                is_group, is_postable, is_active, normal_balance, currency
            ) VALUES
            (
                'ACC-205', '205', 'مخصص مكافأة نهاية الخدمة (IAS 19)',
                'End of Service Benefits Provision (IAS 19)', 'خصوم',
                'EOSB_Provision', 'ACC-2', '2', 2, FALSE, TRUE, TRUE, 'Credit', 'YER'
            ),
            (
                'ACC-206', '206', 'مخصص الإجازات السنوية المستحقة (IAS 19)',
                'Accrued Annual Leave Provision (IAS 19)', 'خصوم',
                'Leave_Provision', 'ACC-2', '2', 2, FALSE, TRUE, TRUE, 'Credit', 'YER'
            )
            ON CONFLICT DO NOTHING;
        END IF;

        IF EXISTS (SELECT 1 FROM public.chart_of_accounts WHERE id = 'ACC-5') THEN
            INSERT INTO public.chart_of_accounts (
                id, account_code, account_name, account_name_en, account_type,
                account_category, parent_account_id, parent_account_code, level,
                is_group, is_postable, is_active, normal_balance, currency
            ) VALUES (
                'ACC-511', '511', 'مصروف مخصصات الموظفين (نهاية الخدمة والإجازات - IAS 19)',
                'Employee Benefits Accrual Expense (IAS 19)', 'مصروفات',
                'Employee_Benefits_Expense', 'ACC-5', '5', 2, FALSE, TRUE, TRUE, 'Debit', 'YER'
            )
            ON CONFLICT DO NOTHING;
        END IF;
    END IF;
END
$$;
