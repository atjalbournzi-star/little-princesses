-- migrations/047_rollback.sql
-- Rollback Wave 43 (PERF4): Distributed Rate Limit Buckets (2x Idempotent)

SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DROP FUNCTION IF EXISTS public.fn_check_rate_limit(VARCHAR, INTEGER, INTEGER);
DROP FUNCTION IF EXISTS public.fn_purge_expired_rate_limits(INTEGER);
DROP INDEX IF EXISTS public.idx_rate_limit_buckets_expires_at;
DROP TABLE IF EXISTS public.rate_limit_buckets;
