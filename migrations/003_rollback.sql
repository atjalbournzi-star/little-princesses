-- migrations/003_rollback.sql
-- Safe reversible rollback for Object Storage expansion columns added in 003.
-- Does NOT drop legacy tables or financial columns to preserve historical data.

BEGIN;

ALTER TABLE public.products DROP COLUMN IF EXISTS image_storage_path;
ALTER TABLE public.orders DROP COLUMN IF EXISTS image_storage_path;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS image_storage_path;
ALTER TABLE public.production_orders DROP COLUMN IF EXISTS image_storage_path;
ALTER TABLE public.customer_material_custody DROP COLUMN IF EXISTS reference_image_url;
ALTER TABLE public.customer_material_custody DROP COLUMN IF EXISTS image_storage_path;

COMMIT;
