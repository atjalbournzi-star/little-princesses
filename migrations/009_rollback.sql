-- migrations/009_rollback.sql
DROP TRIGGER IF EXISTS trg_guard_posted_purchase_items_immutability ON public.purchase_items;
DROP FUNCTION IF EXISTS public.fn_guard_posted_purchase_items_immutability();
DROP TRIGGER IF EXISTS trg_guard_posted_purchase_immutability ON public.purchases;
DROP FUNCTION IF EXISTS public.fn_guard_posted_purchase_immutability();
