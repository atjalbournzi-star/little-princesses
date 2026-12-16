-- migrations/045_rollback.sql
-- Rollback Wave 40 (ZATCA3): ZATCA Phase 2 E-Invoicing Ledger (2x Idempotent)
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TABLE IF EXISTS public.zatca_invoice_chain;
DROP FUNCTION IF EXISTS public.fn_guard_zatca_chain_immutability();
DROP FUNCTION IF EXISTS public.fn_zatca_chain_before_insert();
