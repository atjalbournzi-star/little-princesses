-- migrations/040_rollback.sql
-- Rollback Wave 35 (MFG3 / IAS 2): Standard BOM Items, Production Variance Logs & ACC-510
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TRIGGER IF EXISTS trg_guard_prod_variance_immutability ON public.production_variance_logs;
DROP FUNCTION IF EXISTS public.fn_guard_prod_variance_immutability();
DROP TABLE IF EXISTS public.production_variance_logs;
DROP TABLE IF EXISTS public.product_bom_items;

DO $$
BEGIN
    IF to_regclass('public.chart_of_accounts') IS NOT NULL
       AND to_regclass('public.journal_entry_lines') IS NOT NULL THEN
        DELETE FROM public.chart_of_accounts a
        WHERE a.id = 'ACC-510'
          AND COALESCE(a.current_balance, 0) = 0
          AND NOT EXISTS (
              SELECT 1 FROM public.journal_entry_lines l WHERE l.account_id = a.id
          );
    END IF;
END
$$;
