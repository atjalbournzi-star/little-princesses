-- migrations/048_rollback.sql
-- Full Symmetric Rollback for Wave SCALE1 (048_scale1_partitioning_retention_views.sql)

SET LOCAL lock_timeout = '5s';

DROP VIEW IF EXISTS public.v_scale1_inventory_snapshot;
DROP VIEW IF EXISTS public.v_scale1_monthly_gl_summary;
DROP VIEW IF EXISTS public.v_scale1_daily_sales_kpi;

DROP FUNCTION IF EXISTS public.fn_read_mv_inventory_snapshot();
DROP FUNCTION IF EXISTS public.fn_read_mv_monthly_gl_summary();
DROP FUNCTION IF EXISTS public.fn_read_mv_daily_sales_kpi();

DROP MATERIALIZED VIEW IF EXISTS public.mv_scale1_inventory_snapshot;
DROP MATERIALIZED VIEW IF EXISTS public.mv_scale1_monthly_gl_summary;
DROP MATERIALIZED VIEW IF EXISTS public.mv_scale1_daily_sales_kpi;

DROP INDEX IF EXISTS marketing.idx_scale1_mkt_raw_cleanup;
DROP INDEX IF EXISTS public.idx_scale1_inbox_status_created;
DROP INDEX IF EXISTS public.idx_scale1_outbox_synced_cleanup;
DROP INDEX IF EXISTS public.idx_scale1_idemp_tenant_created;
DROP INDEX IF EXISTS public.idx_scale1_audit_chain_cover;
DROP INDEX IF EXISTS public.idx_scale1_orders_date_kpi_cover;
DROP INDEX IF EXISTS public.idx_scale1_orders_cust_date_cover;
DROP INDEX IF EXISTS public.idx_scale1_inv_txns_val_cover;
DROP INDEX IF EXISTS public.idx_scale1_je_posted_cover;
DROP INDEX IF EXISTS public.idx_scale1_jel_tb_cover;

DO $$
DECLARE
    v_tbl TEXT;
BEGIN
    FOREACH v_tbl IN ARRAY ARRAY[
        'public.orders',
        'public.production_orders',
        'public.warehouse_stock',
        'public.chart_of_accounts',
        'public.customers',
        'public.suppliers',
        'public.number_sequences'
    ] LOOP
        IF to_regclass(v_tbl) IS NOT NULL THEN
            EXECUTE format(
                'ALTER TABLE %s RESET (fillfactor, autovacuum_vacuum_scale_factor, autovacuum_vacuum_threshold, autovacuum_analyze_scale_factor, autovacuum_analyze_threshold);',
                v_tbl
            );
        END IF;
    END LOOP;
END;
$$;

DROP FUNCTION IF EXISTS public.fn_run_retention_maintenance(VARCHAR, VARCHAR, INTEGER, INTEGER, BOOLEAN);
DROP FUNCTION IF EXISTS public.fn_ensure_retention_partitions(INTEGER);

DROP TABLE IF EXISTS public.data_retention_archive CASCADE;
DROP TABLE IF EXISTS public.data_retention_policies CASCADE;
