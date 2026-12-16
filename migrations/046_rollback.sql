-- migrations/046_rollback.sql
-- Rollback Wave 42 (IC1): Multi-Branch & Intercompany Consolidation (2x Idempotent)

SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TABLE IF EXISTS public.intercompany_transfers;
DROP FUNCTION IF EXISTS public.fn_guard_intercompany_immutability();

ALTER TABLE public.journal_entries DROP CONSTRAINT IF EXISTS fk_w42_je_branch_id;
ALTER TABLE public.journal_entry_lines DROP CONSTRAINT IF EXISTS fk_w42_jel_branch_id;
ALTER TABLE public.warehouses DROP CONSTRAINT IF EXISTS fk_w42_warehouses_branch_id;

DROP INDEX IF EXISTS public.idx_fk_w42_je_branch_id;
DROP INDEX IF EXISTS public.idx_fk_w42_jel_branch_id;
DROP INDEX IF EXISTS public.idx_w42_jel_tenant_branch_acct;
DROP INDEX IF EXISTS public.idx_fk_w42_warehouses_branch_id;

ALTER TABLE public.journal_entries DROP COLUMN IF EXISTS branch_id;
ALTER TABLE public.journal_entry_lines DROP COLUMN IF EXISTS branch_id;
ALTER TABLE public.warehouses DROP COLUMN IF EXISTS branch_id;

DROP TABLE IF EXISTS public.branches;

DELETE FROM public.chart_of_accounts
WHERE account_category IN ('Intercompany_Receivable', 'Intercompany_Payable')
  AND id NOT IN (SELECT account_id FROM public.journal_entry_lines);
