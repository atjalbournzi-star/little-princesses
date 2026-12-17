-- migrations/047_wave43_distributed_rate_limits.sql
-- Wave 43 (PERF4): Distributed PostgreSQL Rate Limit Buckets & Atomic Window Checker
-- Zero-Downtime, 2x Idempotent, FORCE RLS, Least-Privilege RBAC & Pinned search_path

SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

CREATE TABLE IF NOT EXISTS public.rate_limit_buckets (
    bucket_key   VARCHAR(160) NOT NULL,
    window_start TIMESTAMPTZ  NOT NULL,
    hit_count    INTEGER      NOT NULL DEFAULT 1,
    expires_at   TIMESTAMPTZ  NOT NULL,
    PRIMARY KEY (bucket_key, window_start),
    CONSTRAINT chk_w43_rl_hit_count_nonneg CHECK (hit_count >= 0)
);

CREATE INDEX IF NOT EXISTS idx_rate_limit_buckets_expires_at
    ON public.rate_limit_buckets (expires_at);

CREATE OR REPLACE FUNCTION public.fn_check_rate_limit(
    p_key         VARCHAR(160),
    p_limit       INTEGER,
    p_window_secs INTEGER
)
RETURNS TABLE (
    allowed      BOOLEAN,
    current_hits INTEGER,
    remaining    INTEGER,
    retry_after  INTEGER,
    reset_epoch  BIGINT
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_now             TIMESTAMPTZ := clock_timestamp();
    v_win             INTEGER     := GREATEST(1, COALESCE(p_window_secs, 60));
    v_lim             INTEGER     := GREATEST(1, COALESCE(p_limit, 60));
    v_epoch           BIGINT      := FLOOR(EXTRACT(EPOCH FROM v_now))::BIGINT;
    v_win_start_epoch BIGINT      := (v_epoch / v_win) * v_win;
    v_win_start       TIMESTAMPTZ := to_timestamp(v_win_start_epoch);
    v_expires         TIMESTAMPTZ := to_timestamp(v_win_start_epoch + v_win);
    v_hits            INTEGER;
BEGIN
    IF p_key IS NULL OR btrim(p_key) = '' THEN
        RAISE EXCEPTION 'rate_limit_key_required' USING ERRCODE = '22023';
    END IF;

    INSERT INTO public.rate_limit_buckets (bucket_key, window_start, hit_count, expires_at)
    VALUES (left(btrim(p_key), 160), v_win_start, 1, v_expires)
    ON CONFLICT (bucket_key, window_start)
    DO UPDATE SET
        hit_count  = public.rate_limit_buckets.hit_count + 1,
        expires_at = EXCLUDED.expires_at
    RETURNING public.rate_limit_buckets.hit_count INTO v_hits;

    IF random() < 0.02 THEN
        DELETE FROM public.rate_limit_buckets
        WHERE ctid IN (
            SELECT ctid FROM public.rate_limit_buckets
            WHERE expires_at < v_now
            LIMIT 200
        );
    END IF;

    allowed      := (v_hits <= v_lim);
    current_hits := v_hits;
    remaining    := GREATEST(0, v_lim - v_hits);
    reset_epoch  := v_win_start_epoch + v_win;
    retry_after  := CASE
        WHEN v_hits <= v_lim THEN 0
        ELSE GREATEST(1, ((v_win_start_epoch + v_win) - v_epoch)::INTEGER)
    END;
    RETURN NEXT;
END;
$$;

CREATE OR REPLACE FUNCTION public.fn_purge_expired_rate_limits(
    p_batch_limit INTEGER DEFAULT 1000
)
RETURNS INTEGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_deleted INTEGER;
BEGIN
    WITH victims AS (
        SELECT ctid FROM public.rate_limit_buckets
        WHERE expires_at <= clock_timestamp()
        LIMIT GREATEST(1, LEAST(COALESCE(p_batch_limit, 1000), 10000))
    )
    DELETE FROM public.rate_limit_buckets b
    USING victims v
    WHERE b.ctid = v.ctid;
    GET DIAGNOSTICS v_deleted = ROW_COUNT;
    RETURN v_deleted;
END;
$$;

DO $$
DECLARE
    v_role TEXT;
BEGIN
    ALTER TABLE public.rate_limit_buckets ENABLE ROW LEVEL SECURITY;
    ALTER TABLE public.rate_limit_buckets FORCE ROW LEVEL SECURITY;
    REVOKE ALL PRIVILEGES ON TABLE public.rate_limit_buckets FROM PUBLIC;

    REVOKE ALL ON FUNCTION public.fn_check_rate_limit(VARCHAR, INTEGER, INTEGER) FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.fn_purge_expired_rate_limits(INTEGER) FROM PUBLIC;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated', 'lp_readonly_reporting', 'lp_app_tenant'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.rate_limit_buckets FROM %I', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_check_rate_limit(VARCHAR, INTEGER, INTEGER) FROM %I', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_purge_expired_rate_limits(INTEGER) FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT EXECUTE ON FUNCTION public.fn_check_rate_limit(VARCHAR, INTEGER, INTEGER) TO lp_app_tenant;
        GRANT EXECUTE ON FUNCTION public.fn_purge_expired_rate_limits(INTEGER) TO lp_app_tenant;
    END IF;
END;
$$;
