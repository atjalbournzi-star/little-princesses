-- migrations/008_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_coa_type_immutability ON public.chart_of_accounts;
DROP FUNCTION IF EXISTS public.fn_guard_coa_type_immutability();
DROP TRIGGER IF EXISTS trg_guard_postable_account ON public.journal_entry_lines;
DROP FUNCTION IF EXISTS public.fn_guard_postable_account();
ALTER TABLE public.chart_of_accounts DROP CONSTRAINT IF EXISTS chk_coa_group_not_postable;
