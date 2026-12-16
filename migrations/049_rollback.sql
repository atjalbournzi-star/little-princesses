-- migrations/049_rollback.sql
-- Clean rollback for Wave SRE1 (public.feature_flags)

SET LOCAL lock_timeout = '5s';

DROP TABLE IF EXISTS public.feature_flags CASCADE;
