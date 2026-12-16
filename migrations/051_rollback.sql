-- migrations/051_rollback.sql
-- Clean rollback for Wave ECO1A ZATCA Onboarding & KSA Pricing tables

SET LOCAL lock_timeout = '5s';

DROP TABLE IF EXISTS public.price_list_items CASCADE;
DROP TABLE IF EXISTS public.price_lists CASCADE;
DROP TABLE IF EXISTS public.zatca_gateway_logs CASCADE;
DROP TABLE IF EXISTS public.zatca_credentials CASCADE;
