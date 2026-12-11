-- migrations/001_rollback.sql
-- Safe Rollback for Migration 001: Luxury Apparel Ready-to-Wear Products & POS Matrix

BEGIN;

DROP INDEX IF EXISTS public.idx_inv_txns_variant_id;
DROP INDEX IF EXISTS public.idx_order_items_variant_id;

ALTER TABLE public.orders DROP COLUMN IF EXISTS exchange_ref_order_id;
ALTER TABLE public.orders DROP COLUMN IF EXISTS split_payment_details;
ALTER TABLE public.orders DROP COLUMN IF EXISTS gift_wrap_fee;
ALTER TABLE public.orders DROP COLUMN IF EXISTS gift_wrap;

ALTER TABLE public.inventory_transactions DROP COLUMN IF EXISTS variant_id;

ALTER TABLE public.order_items DROP COLUMN IF EXISTS cost_price;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS barcode;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS sku;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS color_name;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS age_size;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS variant_id;

DROP TABLE IF EXISTS public.product_variants CASCADE;

ALTER TABLE public.inventory DROP COLUMN IF EXISTS care_notes;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS season_collection;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS style_code;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS selling_price;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS image_url;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS item_type;

COMMIT;