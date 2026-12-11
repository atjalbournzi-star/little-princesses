-- migrations/002_rollback.sql
-- Safe Rollback for Migration 002: Bespoke & MTO Tailoring Foundation (Size Matrices & CMT Custody)

BEGIN;

ALTER TABLE public.production_orders DROP COLUMN IF EXISTS standard_size_disclaimer;
ALTER TABLE public.production_orders DROP COLUMN IF EXISTS custom_design_title;
ALTER TABLE public.production_orders DROP COLUMN IF EXISTS size_adjustments_json;
ALTER TABLE public.production_orders DROP COLUMN IF EXISTS size_matrix_id;
ALTER TABLE public.production_orders DROP COLUMN IF EXISTS sizing_mode;
ALTER TABLE public.production_orders DROP COLUMN IF EXISTS material_source;
ALTER TABLE public.production_orders DROP COLUMN IF EXISTS item_mode;

ALTER TABLE public.order_items DROP COLUMN IF EXISTS standard_size_disclaimer;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS custom_design_title;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS size_adjustments_json;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS size_matrix_id;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS sizing_mode;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS material_source;
ALTER TABLE public.order_items DROP COLUMN IF EXISTS item_mode;

ALTER TABLE public.products DROP COLUMN IF EXISTS fulfillment_mode;

ALTER TABLE public.measurements DROP COLUMN IF EXISTS extra_measurements_json;
ALTER TABLE public.measurements DROP COLUMN IF EXISTS arm_circ;
ALTER TABLE public.measurements DROP COLUMN IF EXISTS hip_circ;
ALTER TABLE public.measurements DROP COLUMN IF EXISTS target_segment;
ALTER TABLE public.measurements DROP COLUMN IF EXISTS wearer_type;

DELETE FROM public.number_sequences WHERE sequence_key = 'CMT';

DROP TABLE IF EXISTS public.customer_material_custody CASCADE;
DROP TABLE IF EXISTS public.standard_size_matrices CASCADE;

COMMIT;