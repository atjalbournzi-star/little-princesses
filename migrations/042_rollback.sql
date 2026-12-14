-- migrations/042_rollback.sql
-- Rollback Wave 37 (BUD1): Operating Budgets, Budget Lines & Immutable Transfers
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TRIGGER IF EXISTS trg_guard_budget_transfer_immutability ON public.budget_transfers;
DROP FUNCTION IF EXISTS public.fn_guard_budget_transfer_immutability();
DROP TABLE IF EXISTS public.budget_transfers;
DROP TABLE IF EXISTS public.budget_lines;
DROP TABLE IF EXISTS public.budgets;
