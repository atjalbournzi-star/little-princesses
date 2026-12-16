-- migrations/050_rollback.sql
-- Clean rollback for Wave OPS_UX1 notification tables

SET LOCAL lock_timeout = '5s';

DROP TABLE IF EXISTS public.customer_notification_logs CASCADE;
DROP TABLE IF EXISTS public.customer_notification_templates CASCADE;
