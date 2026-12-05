-- migrations/013_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_journal_fiscal_period ON public.journal_entries;
DROP FUNCTION IF EXISTS public.fn_guard_journal_fiscal_period();
DROP INDEX IF EXISTS public.uq_journal_entries_reversed_entry_id;
DROP INDEX IF EXISTS public.idx_journal_entry_lines_cost_center;
ALTER TABLE public.journal_entries DROP COLUMN IF EXISTS reversed_entry_id;
ALTER TABLE public.journal_entry_lines DROP COLUMN IF EXISTS cost_center_id;
