-- migrations/039_rollback.sql
-- Rollback Wave 34 (AR1): Credit Limits, Payment Terms, Invoice Due Dates & Payment Allocations
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TABLE IF EXISTS public.payment_allocations;
DROP INDEX IF EXISTS public.idx_w34_orders_tenant_due;
DROP INDEX IF EXISTS public.idx_w34_purchases_tenant_due;

DO $$
BEGIN
    IF to_regclass('public.customers') IS NOT NULL THEN
        ALTER TABLE public.customers DROP CONSTRAINT IF EXISTS chk_w34_customers_credit_terms;
        ALTER TABLE public.customers DROP COLUMN IF EXISTS credit_limit;
        ALTER TABLE public.customers DROP COLUMN IF EXISTS payment_terms_days;
    END IF;
    IF to_regclass('public.suppliers') IS NOT NULL THEN
        ALTER TABLE public.suppliers DROP CONSTRAINT IF EXISTS chk_w34_suppliers_credit_terms;
        ALTER TABLE public.suppliers DROP COLUMN IF EXISTS credit_limit;
        ALTER TABLE public.suppliers DROP COLUMN IF EXISTS payment_terms_days;
    END IF;
    IF to_regclass('public.orders') IS NOT NULL THEN
        ALTER TABLE public.orders DROP COLUMN IF EXISTS due_date;
    END IF;
    IF to_regclass('public.purchases') IS NOT NULL THEN
        ALTER TABLE public.purchases DROP COLUMN IF EXISTS due_date;
    END IF;
END
$$;
