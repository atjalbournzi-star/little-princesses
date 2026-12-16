-- migrations/052_rollback.sql
-- Clean rollback for Wave ECO1B Shipping, COD, Webhook & Tracking Portal tables

SET LOCAL lock_timeout = '5s';

DROP TABLE IF EXISTS public.order_tracking_tokens CASCADE;
DROP TABLE IF EXISTS public.shipping_webhook_events CASCADE;
DROP TABLE IF EXISTS public.shipments CASCADE;
DROP TABLE IF EXISTS public.cod_settlement_batches CASCADE;
DROP TABLE IF EXISTS public.shipping_carriers CASCADE;
