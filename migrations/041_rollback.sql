-- migrations/041_rollback.sql
-- Rollback Wave 36 (AUD2): Tamper-Evident Hash-Chained Audit Log
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP TRIGGER IF EXISTS trg_chain_audit_logs_before_insert ON public.audit_logs;
DROP INDEX IF EXISTS public.uq_w36_audit_logs_tenant_chain_seq;
DROP FUNCTION IF EXISTS public.fn_chain_audit_logs_before_insert();
DROP FUNCTION IF EXISTS public.fn_compute_audit_row_hash(TEXT, BIGINT, TEXT, BIGINT, TEXT, TEXT, TEXT, JSONB, JSONB, TEXT, TEXT, TEXT, TEXT, TEXT, TIMESTAMPTZ);

DO $$
BEGIN
    IF to_regclass('public.audit_logs') IS NOT NULL THEN
        ALTER TABLE public.audit_logs DROP COLUMN IF EXISTS row_hash;
        ALTER TABLE public.audit_logs DROP COLUMN IF EXISTS prev_hash;
        ALTER TABLE public.audit_logs DROP COLUMN IF EXISTS chain_seq;
    END IF;
END
$$;
