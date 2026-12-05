-- migrations/012_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_backdated_inventory_txn ON public.inventory_transactions;
DROP FUNCTION IF EXISTS public.fn_guard_backdated_inventory_txn();
DROP TRIGGER IF EXISTS trg_guard_inventory_transaction_immutability ON public.inventory_transactions;
DROP FUNCTION IF EXISTS public.fn_guard_inventory_transaction_immutability();
DROP TRIGGER IF EXISTS trg_guard_inventory_deletion ON public.inventory;
DROP FUNCTION IF EXISTS public.fn_guard_inventory_deletion();
DROP TRIGGER IF EXISTS trg_guard_warehouse_immutability ON public.warehouses;
DROP FUNCTION IF EXISTS public.fn_guard_warehouse_immutability();
DROP TRIGGER IF EXISTS trg_guard_warehouse_stock_active ON public.warehouse_stock;
DROP FUNCTION IF EXISTS public.fn_guard_warehouse_stock_active();
ALTER TABLE public.inventory_transactions DROP CONSTRAINT IF EXISTS chk_inv_txn_qty_nonzero;
ALTER TABLE public.inventory_transactions DROP CONSTRAINT IF EXISTS chk_inv_txn_unit_cost_non_negative;
