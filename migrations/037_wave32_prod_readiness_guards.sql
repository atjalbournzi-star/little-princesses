-- ============================================================================
-- Migration 037: Wave 32 - Production Readiness Role Guards & Autovacuum Tuning
-- Gate 7 Safe (Transaction-Block Compatible, PG15 + PG17.6, Lock-Bounded)
-- ============================================================================
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

-- 1. Enforce defensive timeouts on non-BYPASSRLS runtime role (lp_app_tenant)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        ALTER ROLE lp_app_tenant SET statement_timeout = '15s';
        ALTER ROLE lp_app_tenant SET lock_timeout = '5s';
        ALTER ROLE lp_app_tenant SET idle_in_transaction_session_timeout = '30s';
    END IF;
END
$$;

-- 2. Aggressive Autovacuum/Autoanalyze tuning for high-churn tables
DO $$
DECLARE
    target_tbl text;
    high_churn_tables text[] := ARRAY[
        'public.audit_logs',
        'public.idempotency_keys',
        'public.sync_outbox',
        'public.sync_cloud_inbox',
        'public.number_sequences',
        'marketing.raw_platform_events'
    ];
BEGIN
    FOREACH target_tbl IN ARRAY high_churn_tables LOOP
        IF to_regclass(target_tbl) IS NOT NULL THEN
            EXECUTE format(
                'ALTER TABLE %s SET ('
                'autovacuum_vacuum_scale_factor = 0.05, '
                'autovacuum_vacuum_threshold = 50, '
                'autovacuum_analyze_scale_factor = 0.02, '
                'autovacuum_analyze_threshold = 25)',
                target_tbl
            );
        END IF;
    END LOOP;
END
$$;
