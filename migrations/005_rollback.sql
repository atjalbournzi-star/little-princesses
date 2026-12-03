-- migrations/005_rollback.sql
-- Safe Rollback for 005_seed_marketing_defaults.sql

BEGIN;

DROP TABLE IF EXISTS marketing.attribution_sync_log;
DROP TABLE IF EXISTS marketing.attribution_order_facts;
DROP INDEX IF EXISTS marketing.idx_marketing_attribution_camp_model;

DROP INDEX IF EXISTS public.idx_orders_campaign_id;
ALTER TABLE public.orders DROP COLUMN IF EXISTS campaign_id;

COMMIT;
