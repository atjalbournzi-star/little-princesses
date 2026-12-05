-- migrations/011_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_expense_immutability ON public.expenses;
DROP TRIGGER IF EXISTS trg_guard_expense_tx_immutability ON public.expense_transactions;
DROP FUNCTION IF EXISTS public.fn_guard_expense_immutability();
DROP TRIGGER IF EXISTS trg_guard_payroll_immutability ON public.payroll;
DROP FUNCTION IF EXISTS public.fn_guard_payroll_immutability();
DROP TRIGGER IF EXISTS trg_guard_payroll_run_immutability ON public.payroll_runs;
DROP FUNCTION IF EXISTS public.fn_guard_payroll_run_immutability();
DROP TRIGGER IF EXISTS trg_guard_payment_voucher_immutability ON public.payments;
DROP FUNCTION IF EXISTS public.fn_guard_payment_voucher_immutability();
DROP TRIGGER IF EXISTS trg_guard_advance_immutability ON public.employee_advances;
DROP FUNCTION IF EXISTS public.fn_guard_advance_immutability();
