-- migrations/017_rollback.sql
ALTER TABLE public.order_items DROP CONSTRAINT IF EXISTS chk_order_items_vat_valid;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS tax_amount, DROP COLUMN IF EXISTS tax_rate, DROP COLUMN IF EXISTS tax_category;
ALTER TABLE public.purchase_items DROP CONSTRAINT IF EXISTS chk_purchase_items_vat_valid;
ALTER TABLE public.purchase_items DROP COLUMN IF EXISTS tax_amount, DROP COLUMN IF EXISTS tax_rate, DROP COLUMN IF EXISTS tax_category;
ALTER TABLE public.purchases DROP CONSTRAINT IF EXISTS chk_purchases_tax_nonneg;
ALTER TABLE public.purchases DROP COLUMN IF EXISTS tax_amount;
DELETE FROM public.chart_of_accounts WHERE id IN ('ACC-109', 'ACC-204');