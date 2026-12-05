-- migrations/010_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_production_order_immutability ON public.production_orders;
DROP FUNCTION IF EXISTS public.fn_guard_production_order_immutability();
DROP TRIGGER IF EXISTS trg_guard_order_items_immutability ON public.order_items;
DROP FUNCTION IF EXISTS public.fn_guard_order_items_immutability();
DROP TRIGGER IF EXISTS trg_guard_order_immutability ON public.orders;
DROP FUNCTION IF EXISTS public.fn_guard_order_immutability();
