-- migrations/014_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_audit_logs_immutability ON public.audit_logs;
DROP FUNCTION IF EXISTS public.fn_guard_audit_logs_immutability();
ALTER TABLE public.purchases DROP CONSTRAINT IF EXISTS chk_purchases_amounts_valid;
ALTER TABLE public.purchase_items DROP CONSTRAINT IF EXISTS chk_purchase_items_valid;
ALTER TABLE public.orders DROP CONSTRAINT IF EXISTS chk_orders_amounts_valid;
ALTER TABLE public.order_items DROP CONSTRAINT IF EXISTS chk_order_items_valid;
ALTER TABLE public.expenses DROP CONSTRAINT IF EXISTS chk_expenses_amounts_valid;
ALTER TABLE public.expense_transactions DROP CONSTRAINT IF EXISTS chk_expense_tx_amounts_valid;
