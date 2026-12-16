-- migrations/044_rollback.sql
-- Rollback Wave 39 (HR3 / IAS 19): HR Accruals, Payroll Items Lock & COA Provision Accounts
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TRIGGER IF EXISTS trg_guard_payroll_item_immutability ON public.payroll_items;
DROP FUNCTION IF EXISTS public.fn_guard_payroll_item_immutability();

DROP TRIGGER IF EXISTS trg_guard_hr_accrual_immutability ON public.hr_accrual_entries;
DROP FUNCTION IF EXISTS public.fn_guard_hr_accrual_immutability();
DROP TABLE IF EXISTS public.hr_accrual_entries;

ALTER TABLE public.payroll_items DROP COLUMN IF EXISTS payslip_snapshot;
ALTER TABLE public.payroll_items DROP COLUMN IF EXISTS payslip_hash;

ALTER TABLE public.employees DROP CONSTRAINT IF EXISTS chk_w39_emp_leave_bal_nonneg;
ALTER TABLE public.employees DROP CONSTRAINT IF EXISTS chk_w39_emp_leave_days_nonneg;
ALTER TABLE public.employees DROP CONSTRAINT IF EXISTS chk_w39_emp_eosb_nonneg;
ALTER TABLE public.employees DROP CONSTRAINT IF EXISTS chk_w39_emp_annual_leave_nonneg;
ALTER TABLE public.employees DROP COLUMN IF EXISTS leave_accrued_balance;
ALTER TABLE public.employees DROP COLUMN IF EXISTS leave_accrued_days;
ALTER TABLE public.employees DROP COLUMN IF EXISTS eosb_accrued_balance;
ALTER TABLE public.employees DROP COLUMN IF EXISTS annual_leave_days;

DO $$
BEGIN
    IF to_regclass('public.chart_of_accounts') IS NOT NULL
       AND to_regclass('public.journal_entry_lines') IS NOT NULL THEN
        DELETE FROM public.chart_of_accounts a
        WHERE a.id IN ('ACC-205', 'ACC-206', 'ACC-511')
          AND COALESCE(a.current_balance, 0) = 0
          AND NOT EXISTS (
              SELECT 1 FROM public.journal_entry_lines l WHERE l.account_id = a.id
          );
    END IF;
END
$$;
