-- migrations/053_rollback.sql
-- Clean rollback for Wave BI1 tables and additive operational helper columns

SET LOCAL lock_timeout = '5s';
SET LOCAL search_path = public, pg_temp;

DROP TABLE IF EXISTS public.bi_anomaly_alerts CASCADE;
DROP TABLE IF EXISTS public.bi_seasonal_multipliers CASCADE;
DROP TABLE IF EXISTS public.bi_stage_capacity_profiles CASCADE;

ALTER TABLE public.employees DROP COLUMN IF EXISTS daily_capacity_minutes;
ALTER TABLE public.products DROP COLUMN IF EXISTS standard_labor_minutes;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS safety_stock;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS lead_time_days;
ALTER TABLE public.inventory DROP COLUMN IF EXISTS reorder_point;
