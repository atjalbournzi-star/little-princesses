-- migrations/038_rollback.sql
-- Rollback Wave 33 (IAS 21): Unrealized FX Revaluation Runs & Accounts
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TRIGGER IF EXISTS trg_guard_fx_reval_runs_immutability ON public.fx_revaluation_runs;
DROP FUNCTION IF EXISTS public.fn_guard_fx_reval_runs_immutability();
DROP TABLE IF EXISTS public.fx_revaluation_runs;

DO $$
BEGIN
    IF to_regclass('public.chart_of_accounts') IS NOT NULL
       AND to_regclass('public.journal_entry_lines') IS NOT NULL THEN
        DELETE FROM public.chart_of_accounts a
        WHERE a.id IN ('ACC-402-2', 'ACC-506-2')
          AND COALESCE(a.current_balance, 0) = 0
          AND NOT EXISTS (
              SELECT 1 FROM public.journal_entry_lines l WHERE l.account_id = a.id
          );
    END IF;
END
$$;
