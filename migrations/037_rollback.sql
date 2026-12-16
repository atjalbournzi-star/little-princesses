-- ============================================================================
-- Rollback 037: Wave 32 - Production Readiness Role Guards & Autovacuum Tuning
-- ============================================================================
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        ALTER ROLE lp_app_tenant RESET statement_timeout;
        ALTER ROLE lp_app_tenant RESET lock_timeout;
        ALTER ROLE lp_app_tenant RESET idle_in_transaction_session_timeout;
    END IF;
END
$$;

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
                'ALTER TABLE %s RESET ('
                'autovacuum_vacuum_scale_factor, '
                'autovacuum_vacuum_threshold, '
                'autovacuum_analyze_scale_factor, '
                'autovacuum_analyze_threshold)',
                target_tbl
            );
        END IF;
    END LOOP;
END
$$;
