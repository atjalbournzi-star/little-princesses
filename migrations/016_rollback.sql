-- migrations/016_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_bank_recon_immutability ON public.bank_reconciliations;
DROP FUNCTION IF EXISTS public.fn_guard_bank_recon_immutability();
DROP TRIGGER IF EXISTS trg_guard_cheques_immutability ON public.cheques;
DROP FUNCTION IF EXISTS public.fn_guard_cheques_immutability();
DROP INDEX IF EXISTS public.uq_bsl_matched_jline;
DROP TABLE IF EXISTS public.bank_statement_lines;
DROP TABLE IF EXISTS public.bank_reconciliations;
DROP TABLE IF EXISTS public.cheques;
DELETE FROM public.number_sequences WHERE sequence_key IN ('CHQ', 'BREC');
DELETE FROM public.chart_of_accounts WHERE id IN ('ACC-103-1', 'ACC-103-2', 'ACC-103', 'ACC-509');