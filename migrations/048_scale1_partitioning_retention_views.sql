-- migrations/048_scale1_partitioning_retention_views.sql
-- Wave SCALE1: Long-Term Partitioned Retention Archive, OLTP HOT/Autovacuum Tuning,
-- Covering Indexes & Tenant-Isolated Analytical Materialized Views (PG15 + PG17.6, 2x Idempotent)

SET LOCAL lock_timeout = '5s';

-- ============================================================================
-- 1. Data Retention Policies Table (Tenant-Scoped + Hard Allowlist Guard)
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.data_retention_policies (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    target_table VARCHAR(128) NOT NULL,
    retention_days INTEGER NOT NULL DEFAULT 90 CHECK (retention_days >= 7 AND retention_days <= 3650),
    batch_size INTEGER NOT NULL DEFAULT 500 CHECK (batch_size >= 10 AND batch_size <= 5000),
    archive_before_delete BOOLEAN NOT NULL DEFAULT TRUE,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    last_run_at TIMESTAMPTZ,
    last_processed_count INTEGER NOT NULL DEFAULT 0 CHECK (last_processed_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_scale1_retention_tenant_table UNIQUE (tenant_id, target_table),
    CONSTRAINT chk_scale1_retention_allowlist CHECK (
        target_table IN (
            'public.idempotency_keys',
            'public.sync_outbox',
            'public.sync_cloud_inbox',
            'marketing.raw_platform_events'
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_scale1_ret_pol_tenant_enabled
    ON public.data_retention_policies (tenant_id, is_enabled, target_table);

ALTER TABLE public.data_retention_policies ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_retention_policies FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS lp_tenant_isolation ON public.data_retention_policies;
CREATE POLICY lp_tenant_isolation ON public.data_retention_policies
    FOR ALL
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    );

DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.data_retention_policies;
CREATE POLICY lp_readonly_tenant_select ON public.data_retention_policies
    FOR SELECT
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    );

-- ============================================================================
-- 2. Declarative Range-Partitioned Cold Archive Table + Auto-Partition Helper
-- ============================================================================
CREATE TABLE IF NOT EXISTS public.data_retention_archive (
    archive_id BIGINT GENERATED ALWAYS AS IDENTITY,
    tenant_id VARCHAR(64) NOT NULL REFERENCES public.tenants(id) ON DELETE RESTRICT,
    source_table VARCHAR(128) NOT NULL,
    source_pk VARCHAR(255) NOT NULL,
    source_created_at TIMESTAMPTZ,
    archived_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload_json JSONB NOT NULL,
    PRIMARY KEY (archived_at, archive_id)
) PARTITION BY RANGE (archived_at);

CREATE INDEX IF NOT EXISTS idx_scale1_ret_arch_tenant_src
    ON public.data_retention_archive (tenant_id, source_table, archived_at DESC);

ALTER TABLE public.data_retention_archive ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.data_retention_archive FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS lp_tenant_isolation ON public.data_retention_archive;
CREATE POLICY lp_tenant_isolation ON public.data_retention_archive
    FOR ALL
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    );

DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.data_retention_archive;
CREATE POLICY lp_readonly_tenant_select ON public.data_retention_archive
    FOR SELECT
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id::text = current_setting('app.current_tenant_id', true)
    );

CREATE OR REPLACE FUNCTION public.fn_ensure_retention_partitions(p_months_ahead INTEGER DEFAULT 3)
RETURNS INTEGER
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $$
DECLARE
    v_months INTEGER := GREATEST(1, LEAST(COALESCE(p_months_ahead, 3), 24));
    v_i INTEGER;
    v_start TIMESTAMPTZ;
    v_end TIMESTAMPTZ;
    v_part_name TEXT;
    v_created INTEGER := 0;
    v_def_name TEXT := 'data_retention_archive_default';
    v_target TEXT;
BEGIN
    IF to_regclass('public.' || v_def_name) IS NULL THEN
        EXECUTE format(
            'CREATE TABLE public.%I PARTITION OF public.data_retention_archive DEFAULT;',
            v_def_name
        );
        v_created := v_created + 1;
    END IF;

    FOR v_i IN 0..v_months LOOP
        v_start := date_trunc('month', CURRENT_TIMESTAMP) + make_interval(months => v_i);
        v_end := v_start + interval '1 month';
        v_part_name := 'data_retention_archive_' || to_char(v_start AT TIME ZONE 'UTC', 'YYYY_MM');
        IF to_regclass('public.' || v_part_name) IS NULL THEN
            EXECUTE format(
                'CREATE TABLE public.%I PARTITION OF public.data_retention_archive FOR VALUES FROM (%L) TO (%L);',
                v_part_name, v_start, v_end
            );
            v_created := v_created + 1;
        END IF;
    END LOOP;

    -- Enforce ENABLE + FORCE RLS, tenant policies & strict ACL on EVERY child partition (DB1 & SEC5 parity)
    FOR v_target IN
        SELECT c.relname
        FROM pg_inherits inh
        JOIN pg_class c ON c.oid = inh.inhrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE inh.inhparent = 'public.data_retention_archive'::regclass
          AND n.nspname = 'public'
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY;', v_target);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY;', v_target);
        EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON public.%I;', v_target);
        EXECUTE format(
            'CREATE POLICY lp_tenant_isolation ON public.%I FOR ALL '
            'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL '
            'AND tenant_id::text = current_setting(''app.current_tenant_id'', true)) '
            'WITH CHECK (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL '
            'AND tenant_id::text = current_setting(''app.current_tenant_id'', true));',
            v_target
        );
        EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.%I;', v_target);
        EXECUTE format(
            'CREATE POLICY lp_readonly_tenant_select ON public.%I FOR SELECT '
            'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL '
            'AND tenant_id::text = current_setting(''app.current_tenant_id'', true));',
            v_target
        );
        EXECUTE format('REVOKE ALL ON TABLE public.%I FROM PUBLIC;', v_target);
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
            EXECUTE format('REVOKE ALL ON TABLE public.%I FROM anon;', v_target);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
            EXECUTE format('REVOKE ALL ON TABLE public.%I FROM authenticated;', v_target);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT SELECT, INSERT ON TABLE public.%I TO lp_app_tenant;', v_target);
        END IF;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
            EXECUTE format('GRANT SELECT ON TABLE public.%I TO lp_readonly_reporting;', v_target);
        END IF;
    END LOOP;

    RETURN v_created;
END;
$$;

SELECT public.fn_ensure_retention_partitions(3);

-- ============================================================================
-- 3. Atomic Bounded-Batch Retention Function with Hard Denylist Protection
-- ============================================================================
CREATE OR REPLACE FUNCTION public.fn_run_retention_maintenance(
    p_tenant_id VARCHAR,
    p_target_table VARCHAR,
    p_batch_size INTEGER DEFAULT 500,
    p_retention_days INTEGER DEFAULT 90,
    p_dry_run BOOLEAN DEFAULT FALSE
)
RETURNS TABLE(archived_count INTEGER, deleted_count INTEGER, target_name TEXT, dry_run BOOLEAN)
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $$
DECLARE
    v_tbl TEXT := lower(btrim(COALESCE(p_target_table, '')));
    v_batch INTEGER := GREATEST(1, LEAST(COALESCE(p_batch_size, 500), 5000));
    v_days INTEGER := GREATEST(1, LEAST(COALESCE(p_retention_days, 90), 3650));
    v_cutoff TIMESTAMPTZ := CURRENT_TIMESTAMP - make_interval(days => v_days);
    v_arch INTEGER := 0;
    v_del INTEGER := 0;
BEGIN
    IF NULLIF(btrim(COALESCE(p_tenant_id, '')), '') IS NULL THEN
        RAISE EXCEPTION 'SCALE1_TENANT_REQUIRED: tenant_id must not be empty' USING ERRCODE = 'P0001';
    END IF;

    -- Hard Denylist: Immutable accounting, audit, inventory, fiscal, FX, IC & ZATCA ledgers
    IF v_tbl IN (
        'journal_entries', 'public.journal_entries',
        'journal_entry_lines', 'public.journal_entry_lines',
        'audit_logs', 'public.audit_logs',
        'inventory_transactions', 'public.inventory_transactions',
        'fiscal_periods', 'public.fiscal_periods',
        'fx_revaluation_runs', 'public.fx_revaluation_runs',
        'intercompany_transfers', 'public.intercompany_transfers',
        'zatca_invoice_chain', 'public.zatca_invoice_chain',
        'orders', 'public.orders',
        'payments', 'public.payments',
        'purchases', 'public.purchases',
        'expenses', 'public.expenses'
    ) THEN
        RAISE EXCEPTION 'SCALE1_IMMUTABLE_TABLE_DENIED: retention/purge forbidden on %', v_tbl USING ERRCODE = 'P0001';
    END IF;

    IF v_tbl = 'idempotency_keys' THEN v_tbl := 'public.idempotency_keys';
    ELSIF v_tbl = 'sync_outbox' THEN v_tbl := 'public.sync_outbox';
    ELSIF v_tbl = 'sync_cloud_inbox' THEN v_tbl := 'public.sync_cloud_inbox';
    ELSIF v_tbl = 'raw_platform_events' THEN v_tbl := 'marketing.raw_platform_events';
    END IF;

    IF v_tbl NOT IN (
        'public.idempotency_keys',
        'public.sync_outbox',
        'public.sync_cloud_inbox',
        'marketing.raw_platform_events'
    ) THEN
        RAISE EXCEPTION 'SCALE1_UNAPPROVED_TABLE: % is outside retention allowlist', v_tbl USING ERRCODE = 'P0001';
    END IF;

    IF to_regclass(v_tbl) IS NULL THEN
        RETURN QUERY SELECT 0, 0, v_tbl, p_dry_run;
        RETURN;
    END IF;

    IF NOT p_dry_run THEN
        PERFORM public.fn_ensure_retention_partitions(3);
    END IF;

    IF v_tbl = 'public.idempotency_keys' THEN
        IF p_dry_run THEN
            SELECT COUNT(*)::INTEGER INTO v_del
            FROM (
                SELECT 1 FROM public.idempotency_keys
                WHERE tenant_id = p_tenant_id AND created_at < v_cutoff
                ORDER BY created_at ASC LIMIT v_batch
            ) sub;
        ELSE
            WITH picked AS (
                SELECT tenant_id, idempotency_key, created_at, to_jsonb(k.*) AS row_doc
                FROM public.idempotency_keys k
                WHERE k.tenant_id = p_tenant_id AND k.created_at < v_cutoff
                ORDER BY k.created_at ASC
                LIMIT v_batch
                FOR UPDATE SKIP LOCKED
            ),
            ins AS (
                INSERT INTO public.data_retention_archive (tenant_id, source_table, source_pk, source_created_at, payload_json)
                SELECT tenant_id, v_tbl, idempotency_key, created_at, row_doc FROM picked
                RETURNING 1
            ),
            del AS (
                DELETE FROM public.idempotency_keys t
                USING picked p
                WHERE t.tenant_id = p.tenant_id AND t.idempotency_key = p.idempotency_key
                RETURNING 1
            )
            SELECT (SELECT COUNT(*)::INTEGER FROM ins), (SELECT COUNT(*)::INTEGER FROM del)
            INTO v_arch, v_del;
        END IF;
    ELSIF v_tbl = 'public.sync_outbox' THEN
        IF p_dry_run THEN
            SELECT COUNT(*)::INTEGER INTO v_del
            FROM (
                SELECT 1 FROM public.sync_outbox
                WHERE tenant_id = p_tenant_id AND status = 'SYNCED' AND created_at < v_cutoff
                ORDER BY created_at ASC LIMIT v_batch
            ) sub;
        ELSE
            WITH picked AS (
                SELECT id, tenant_id, created_at, to_jsonb(o.*) AS row_doc
                FROM public.sync_outbox o
                WHERE o.tenant_id = p_tenant_id AND o.status = 'SYNCED' AND o.created_at < v_cutoff
                ORDER BY o.created_at ASC
                LIMIT v_batch
                FOR UPDATE SKIP LOCKED
            ),
            ins AS (
                INSERT INTO public.data_retention_archive (tenant_id, source_table, source_pk, source_created_at, payload_json)
                SELECT tenant_id, v_tbl, id::text, created_at, row_doc FROM picked
                RETURNING 1
            ),
            del AS (
                DELETE FROM public.sync_outbox t
                USING picked p
                WHERE t.id = p.id
                RETURNING 1
            )
            SELECT (SELECT COUNT(*)::INTEGER FROM ins), (SELECT COUNT(*)::INTEGER FROM del)
            INTO v_arch, v_del;
        END IF;
    ELSIF v_tbl = 'public.sync_cloud_inbox' THEN
        IF p_dry_run THEN
            SELECT COUNT(*)::INTEGER INTO v_del
            FROM (
                SELECT 1 FROM public.sync_cloud_inbox
                WHERE tenant_id = p_tenant_id AND status IN ('APPLIED', 'REJECTED', 'MERGED', 'DUPLICATE') AND created_at < v_cutoff
                ORDER BY created_at ASC LIMIT v_batch
            ) sub;
        ELSE
            WITH picked AS (
                SELECT id, tenant_id, created_at, to_jsonb(i.*) AS row_doc
                FROM public.sync_cloud_inbox i
                WHERE i.tenant_id = p_tenant_id AND i.status IN ('APPLIED', 'REJECTED', 'MERGED', 'DUPLICATE') AND i.created_at < v_cutoff
                ORDER BY i.created_at ASC
                LIMIT v_batch
                FOR UPDATE SKIP LOCKED
            ),
            ins AS (
                INSERT INTO public.data_retention_archive (tenant_id, source_table, source_pk, source_created_at, payload_json)
                SELECT tenant_id, v_tbl, id::text, created_at, row_doc FROM picked
                RETURNING 1
            ),
            del AS (
                DELETE FROM public.sync_cloud_inbox t
                USING picked p
                WHERE t.id = p.id
                RETURNING 1
            )
            SELECT (SELECT COUNT(*)::INTEGER FROM ins), (SELECT COUNT(*)::INTEGER FROM del)
            INTO v_arch, v_del;
        END IF;
    ELSIF v_tbl = 'marketing.raw_platform_events' THEN
        IF p_dry_run THEN
            SELECT COUNT(*)::INTEGER INTO v_del
            FROM (
                SELECT 1 FROM marketing.raw_platform_events
                WHERE tenant_id = p_tenant_id AND status IN ('processed', 'PROCESSED', 'ignored', 'IGNORED') AND received_at < v_cutoff
                ORDER BY received_at ASC LIMIT v_batch
            ) sub;
        ELSE
            WITH picked AS (
                SELECT event_id, tenant_id, received_at, to_jsonb(m.*) AS row_doc
                FROM marketing.raw_platform_events m
                WHERE m.tenant_id = p_tenant_id AND m.status IN ('processed', 'PROCESSED', 'ignored', 'IGNORED') AND m.received_at < v_cutoff
                ORDER BY m.received_at ASC
                LIMIT v_batch
                FOR UPDATE SKIP LOCKED
            ),
            ins AS (
                INSERT INTO public.data_retention_archive (tenant_id, source_table, source_pk, source_created_at, payload_json)
                SELECT tenant_id, v_tbl, event_id, received_at, row_doc FROM picked
                RETURNING 1
            ),
            del AS (
                DELETE FROM marketing.raw_platform_events t
                USING picked p
                WHERE t.event_id = p.event_id
                RETURNING 1
            )
            SELECT (SELECT COUNT(*)::INTEGER FROM ins), (SELECT COUNT(*)::INTEGER FROM del)
            INTO v_arch, v_del;
        END IF;
    END IF;

    IF NOT p_dry_run THEN
        UPDATE public.data_retention_policies
        SET last_run_at = CURRENT_TIMESTAMP,
            last_processed_count = v_del,
            updated_at = CURRENT_TIMESTAMP
        WHERE tenant_id = p_tenant_id AND target_table = v_tbl;
    END IF;

    RETURN QUERY SELECT v_arch, v_del, v_tbl, p_dry_run;
END;
$$;

-- ============================================================================
-- 4. OLTP Storage Tuning: Fillfactor & Autovacuum for HOT Updates & Anti-Bloat
-- ============================================================================
DO $$
BEGIN
    IF to_regclass('public.orders') IS NOT NULL THEN
        ALTER TABLE public.orders SET (
            fillfactor = 85,
            autovacuum_vacuum_scale_factor = 0.05,
            autovacuum_vacuum_threshold = 50,
            autovacuum_analyze_scale_factor = 0.02,
            autovacuum_analyze_threshold = 25
        );
    END IF;
    IF to_regclass('public.production_orders') IS NOT NULL THEN
        ALTER TABLE public.production_orders SET (
            fillfactor = 85,
            autovacuum_vacuum_scale_factor = 0.05,
            autovacuum_vacuum_threshold = 50,
            autovacuum_analyze_scale_factor = 0.02,
            autovacuum_analyze_threshold = 25
        );
    END IF;
    IF to_regclass('public.warehouse_stock') IS NOT NULL THEN
        ALTER TABLE public.warehouse_stock SET (
            fillfactor = 85,
            autovacuum_vacuum_scale_factor = 0.05,
            autovacuum_vacuum_threshold = 50,
            autovacuum_analyze_scale_factor = 0.02,
            autovacuum_analyze_threshold = 25
        );
    END IF;
    IF to_regclass('public.chart_of_accounts') IS NOT NULL THEN
        ALTER TABLE public.chart_of_accounts SET (
            fillfactor = 85,
            autovacuum_vacuum_scale_factor = 0.05,
            autovacuum_vacuum_threshold = 50,
            autovacuum_analyze_scale_factor = 0.02,
            autovacuum_analyze_threshold = 25
        );
    END IF;
    IF to_regclass('public.customers') IS NOT NULL THEN
        ALTER TABLE public.customers SET (
            fillfactor = 90,
            autovacuum_vacuum_scale_factor = 0.05,
            autovacuum_vacuum_threshold = 50,
            autovacuum_analyze_scale_factor = 0.02,
            autovacuum_analyze_threshold = 25
        );
    END IF;
    IF to_regclass('public.suppliers') IS NOT NULL THEN
        ALTER TABLE public.suppliers SET (
            fillfactor = 90,
            autovacuum_vacuum_scale_factor = 0.05,
            autovacuum_vacuum_threshold = 50,
            autovacuum_analyze_scale_factor = 0.02,
            autovacuum_analyze_threshold = 25
        );
    END IF;
    IF to_regclass('public.number_sequences') IS NOT NULL THEN
        ALTER TABLE public.number_sequences SET (
            fillfactor = 80,
            autovacuum_vacuum_scale_factor = 0.02,
            autovacuum_vacuum_threshold = 25,
            autovacuum_analyze_scale_factor = 0.02,
            autovacuum_analyze_threshold = 25
        );
    END IF;
END;
$$;

-- ============================================================================
-- 5. Covering Indexes (INCLUDE) for Index-Only Scans & Retention Cleanup
--    (Zero duplicates vs existing indexes; avoids volatile columns on hot OLTP)
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_scale1_jel_tb_cover
    ON public.journal_entry_lines (tenant_id, account_id, entry_id)
    INCLUDE (debit_base, credit_base);

CREATE INDEX IF NOT EXISTS idx_scale1_je_posted_cover
    ON public.journal_entries (tenant_id, status, entry_date, id)
    INCLUDE (entry_no, currency, ref_type);

CREATE INDEX IF NOT EXISTS idx_scale1_inv_txns_val_cover
    ON public.inventory_transactions (tenant_id, warehouse_id, inventory_id, transaction_date DESC)
    INCLUDE (quantity, unit_cost, total_cost, transaction_type);

CREATE INDEX IF NOT EXISTS idx_scale1_orders_cust_date_cover
    ON public.orders (tenant_id, customer_id, order_date DESC)
    INCLUDE (order_no, total_amount, base_amount, due_date, currency);

CREATE INDEX IF NOT EXISTS idx_scale1_orders_date_kpi_cover
    ON public.orders (tenant_id, order_date DESC, id)
    INCLUDE (customer_id, total_amount, base_amount, due_date);

CREATE INDEX IF NOT EXISTS idx_scale1_audit_chain_cover
    ON public.audit_logs (tenant_id, chain_seq DESC)
    INCLUDE (prev_hash, row_hash, entity_type, action)
    WHERE (chain_seq IS NOT NULL);

CREATE INDEX IF NOT EXISTS idx_scale1_idemp_tenant_created
    ON public.idempotency_keys (tenant_id, created_at);

CREATE INDEX IF NOT EXISTS idx_scale1_outbox_synced_cleanup
    ON public.sync_outbox (tenant_id, created_at)
    WHERE (status = 'SYNCED');

DO $$
BEGIN
    IF to_regclass('public.sync_cloud_inbox') IS NOT NULL THEN
        CREATE INDEX IF NOT EXISTS idx_scale1_inbox_status_created
            ON public.sync_cloud_inbox (tenant_id, status, created_at);
    END IF;
    IF to_regclass('marketing.raw_platform_events') IS NOT NULL THEN
        CREATE INDEX IF NOT EXISTS idx_scale1_mkt_raw_cleanup
            ON marketing.raw_platform_events (tenant_id, status, received_at);
    END IF;
END;
$$;

-- ============================================================================
-- 6. Analytical Materialized Views + Fail-Closed Security-Barrier View Layer
--    (Direct MV access revoked; Views enforce security_invoker=true for SEC5)
-- ============================================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS public.mv_scale1_daily_sales_kpi AS
SELECT
    o.tenant_id,
    o.order_date,
    COUNT(*)::BIGINT AS order_count,
    COALESCE(SUM(o.base_amount), 0)::NUMERIC(18,4) AS gross_sales_base,
    COALESCE(SUM(o.total_amount), 0)::NUMERIC(18,4) AS gross_total_orig,
    COALESCE(SUM(o.paid_amount), 0)::NUMERIC(18,4) AS paid_total_orig,
    CURRENT_TIMESTAMP AS refreshed_at
FROM public.orders o
WHERE o.order_date IS NOT NULL
  AND LOWER(COALESCE(o.status, '')) NOT IN ('cancelled', 'ملغي', 'ملغى')
GROUP BY o.tenant_id, o.order_date
WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS uq_mv_scale1_daily_sales_kpi
    ON public.mv_scale1_daily_sales_kpi (tenant_id, order_date);

CREATE MATERIALIZED VIEW IF NOT EXISTS public.mv_scale1_monthly_gl_summary AS
SELECT
    l.tenant_id,
    date_trunc('month', j.entry_date)::DATE AS period_month,
    l.account_id,
    COUNT(*)::BIGINT AS line_count,
    COALESCE(SUM(l.debit_base), 0)::NUMERIC(18,4) AS total_debit_base,
    COALESCE(SUM(l.credit_base), 0)::NUMERIC(18,4) AS total_credit_base,
    COALESCE(SUM(l.debit_base - l.credit_base), 0)::NUMERIC(18,4) AS net_base,
    CURRENT_TIMESTAMP AS refreshed_at
FROM public.journal_entry_lines l
JOIN public.journal_entries j ON j.id = l.entry_id AND j.tenant_id = l.tenant_id
WHERE j.status IN ('Posted', 'Reversed')
  AND j.entry_date IS NOT NULL
GROUP BY l.tenant_id, date_trunc('month', j.entry_date)::DATE, l.account_id
WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS uq_mv_scale1_monthly_gl_summary
    ON public.mv_scale1_monthly_gl_summary (tenant_id, period_month, account_id);

CREATE MATERIALIZED VIEW IF NOT EXISTS public.mv_scale1_inventory_snapshot AS
SELECT
    ws.tenant_id,
    ws.warehouse_id,
    COUNT(DISTINCT ws.inventory_id)::BIGINT AS sku_count,
    COALESCE(SUM(ws.quantity), 0)::NUMERIC(18,4) AS total_qty,
    COALESCE(SUM(COALESCE(ws.reserved_qty, 0)), 0)::NUMERIC(18,4) AS reserved_qty,
    COALESCE(SUM(ws.quantity * COALESCE(i.unit_cost, 0)), 0)::NUMERIC(18,4) AS estimated_value_base,
    CURRENT_TIMESTAMP AS refreshed_at
FROM public.warehouse_stock ws
LEFT JOIN public.inventory i ON i.id = ws.inventory_id AND i.tenant_id = ws.tenant_id
WHERE ws.warehouse_id IS NOT NULL
GROUP BY ws.tenant_id, ws.warehouse_id
WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS uq_mv_scale1_inventory_snapshot
    ON public.mv_scale1_inventory_snapshot (tenant_id, warehouse_id);

CREATE OR REPLACE FUNCTION public.fn_read_mv_daily_sales_kpi()
RETURNS TABLE(
    tenant_id VARCHAR,
    order_date DATE,
    order_count BIGINT,
    gross_sales_base NUMERIC(18,4),
    gross_total_orig NUMERIC(18,4),
    paid_total_orig NUMERIC(18,4),
    refreshed_at TIMESTAMPTZ
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_tid TEXT := NULLIF(current_setting('app.current_tenant_id', true), '');
BEGIN
    IF v_tid IS NULL THEN
        RETURN;
    END IF;
    RETURN QUERY
    SELECT m.tenant_id, m.order_date, m.order_count, m.gross_sales_base,
           m.gross_total_orig, m.paid_total_orig, m.refreshed_at
    FROM public.mv_scale1_daily_sales_kpi m
    WHERE m.tenant_id::text = v_tid;
END;
$$;

CREATE OR REPLACE FUNCTION public.fn_read_mv_monthly_gl_summary()
RETURNS TABLE(
    tenant_id VARCHAR,
    period_month DATE,
    account_id VARCHAR,
    line_count BIGINT,
    total_debit_base NUMERIC(18,4),
    total_credit_base NUMERIC(18,4),
    net_base NUMERIC(18,4),
    refreshed_at TIMESTAMPTZ
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_tid TEXT := NULLIF(current_setting('app.current_tenant_id', true), '');
BEGIN
    IF v_tid IS NULL THEN
        RETURN;
    END IF;
    RETURN QUERY
    SELECT m.tenant_id, m.period_month, m.account_id, m.line_count,
           m.total_debit_base, m.total_credit_base, m.net_base, m.refreshed_at
    FROM public.mv_scale1_monthly_gl_summary m
    WHERE m.tenant_id::text = v_tid;
END;
$$;

CREATE OR REPLACE FUNCTION public.fn_read_mv_inventory_snapshot()
RETURNS TABLE(
    tenant_id VARCHAR,
    warehouse_id VARCHAR,
    sku_count BIGINT,
    total_qty NUMERIC(18,4),
    reserved_qty NUMERIC(18,4),
    estimated_value_base NUMERIC(18,4),
    refreshed_at TIMESTAMPTZ
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_tid TEXT := NULLIF(current_setting('app.current_tenant_id', true), '');
BEGIN
    IF v_tid IS NULL THEN
        RETURN;
    END IF;
    RETURN QUERY
    SELECT m.tenant_id, m.warehouse_id, m.sku_count, m.total_qty,
           m.reserved_qty, m.estimated_value_base, m.refreshed_at
    FROM public.mv_scale1_inventory_snapshot m
    WHERE m.tenant_id::text = v_tid;
END;
$$;

CREATE OR REPLACE VIEW public.v_scale1_daily_sales_kpi
    WITH (security_invoker = true, security_barrier = true) AS
SELECT * FROM public.fn_read_mv_daily_sales_kpi();

CREATE OR REPLACE VIEW public.v_scale1_monthly_gl_summary
    WITH (security_invoker = true, security_barrier = true) AS
SELECT * FROM public.fn_read_mv_monthly_gl_summary();

CREATE OR REPLACE VIEW public.v_scale1_inventory_snapshot
    WITH (security_invoker = true, security_barrier = true) AS
SELECT * FROM public.fn_read_mv_inventory_snapshot();

-- ============================================================================
-- 7. Strict Least-Privilege ACL Lockdown (SEC5 & PostgREST Zero-Leak Parity)
-- ============================================================================
DO $$
DECLARE
    v_role TEXT;
BEGIN
    REVOKE ALL ON TABLE public.data_retention_policies FROM PUBLIC;
    REVOKE ALL ON TABLE public.data_retention_archive FROM PUBLIC;
    REVOKE ALL ON TABLE public.mv_scale1_daily_sales_kpi FROM PUBLIC;
    REVOKE ALL ON TABLE public.mv_scale1_monthly_gl_summary FROM PUBLIC;
    REVOKE ALL ON TABLE public.mv_scale1_inventory_snapshot FROM PUBLIC;
    REVOKE ALL ON TABLE public.v_scale1_daily_sales_kpi FROM PUBLIC;
    REVOKE ALL ON TABLE public.v_scale1_monthly_gl_summary FROM PUBLIC;
    REVOKE ALL ON TABLE public.v_scale1_inventory_snapshot FROM PUBLIC;

    REVOKE ALL ON FUNCTION public.fn_ensure_retention_partitions(INTEGER) FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.fn_run_retention_maintenance(VARCHAR, VARCHAR, INTEGER, INTEGER, BOOLEAN) FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.fn_read_mv_daily_sales_kpi() FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.fn_read_mv_monthly_gl_summary() FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.fn_read_mv_inventory_snapshot() FROM PUBLIC;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL ON TABLE public.data_retention_policies FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON TABLE public.data_retention_archive FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON TABLE public.mv_scale1_daily_sales_kpi FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON TABLE public.mv_scale1_monthly_gl_summary FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON TABLE public.mv_scale1_inventory_snapshot FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON TABLE public.v_scale1_daily_sales_kpi FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON TABLE public.v_scale1_monthly_gl_summary FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON TABLE public.v_scale1_inventory_snapshot FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_ensure_retention_partitions(INTEGER) FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_run_retention_maintenance(VARCHAR, VARCHAR, INTEGER, INTEGER, BOOLEAN) FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_read_mv_daily_sales_kpi() FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_read_mv_monthly_gl_summary() FROM %I;', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_read_mv_inventory_snapshot() FROM %I;', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        REVOKE ALL ON TABLE public.mv_scale1_daily_sales_kpi FROM lp_app_tenant;
        REVOKE ALL ON TABLE public.mv_scale1_monthly_gl_summary FROM lp_app_tenant;
        REVOKE ALL ON TABLE public.mv_scale1_inventory_snapshot FROM lp_app_tenant;
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.data_retention_policies TO lp_app_tenant;
        GRANT USAGE, SELECT ON SEQUENCE public.data_retention_policies_id_seq TO lp_app_tenant;
        GRANT SELECT, INSERT ON TABLE public.data_retention_archive TO lp_app_tenant;
        GRANT SELECT ON TABLE public.v_scale1_daily_sales_kpi TO lp_app_tenant;
        GRANT SELECT ON TABLE public.v_scale1_monthly_gl_summary TO lp_app_tenant;
        GRANT SELECT ON TABLE public.v_scale1_inventory_snapshot TO lp_app_tenant;
        GRANT EXECUTE ON FUNCTION public.fn_read_mv_daily_sales_kpi() TO lp_app_tenant;
        GRANT EXECUTE ON FUNCTION public.fn_read_mv_monthly_gl_summary() TO lp_app_tenant;
        GRANT EXECUTE ON FUNCTION public.fn_read_mv_inventory_snapshot() TO lp_app_tenant;
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        REVOKE ALL ON TABLE public.mv_scale1_daily_sales_kpi FROM lp_readonly_reporting;
        REVOKE ALL ON TABLE public.mv_scale1_monthly_gl_summary FROM lp_readonly_reporting;
        REVOKE ALL ON TABLE public.mv_scale1_inventory_snapshot FROM lp_readonly_reporting;
        GRANT SELECT ON TABLE public.data_retention_policies TO lp_readonly_reporting;
        GRANT SELECT ON TABLE public.data_retention_archive TO lp_readonly_reporting;
        GRANT SELECT ON TABLE public.v_scale1_daily_sales_kpi TO lp_readonly_reporting;
        GRANT SELECT ON TABLE public.v_scale1_monthly_gl_summary TO lp_readonly_reporting;
        GRANT SELECT ON TABLE public.v_scale1_inventory_snapshot TO lp_readonly_reporting;
        GRANT EXECUTE ON FUNCTION public.fn_read_mv_daily_sales_kpi() TO lp_readonly_reporting;
        GRANT EXECUTE ON FUNCTION public.fn_read_mv_monthly_gl_summary() TO lp_readonly_reporting;
        GRANT EXECUTE ON FUNCTION public.fn_read_mv_inventory_snapshot() TO lp_readonly_reporting;
    END IF;

    -- Ensure owner/service_role explicit policies on new tables (matching cloud conventions)
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'postgres') THEN
        DROP POLICY IF EXISTS postgres_all_data_retention_policies ON public.data_retention_policies;
        CREATE POLICY postgres_all_data_retention_policies ON public.data_retention_policies FOR ALL TO postgres USING (true) WITH CHECK (true);
        DROP POLICY IF EXISTS postgres_all_data_retention_archive ON public.data_retention_archive;
        CREATE POLICY postgres_all_data_retention_archive ON public.data_retention_archive FOR ALL TO postgres USING (true) WITH CHECK (true);
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        DROP POLICY IF EXISTS service_role_all_data_retention_policies ON public.data_retention_policies;
        CREATE POLICY service_role_all_data_retention_policies ON public.data_retention_policies FOR ALL TO service_role USING (true) WITH CHECK (true);
        DROP POLICY IF EXISTS service_role_all_data_retention_archive ON public.data_retention_archive;
        CREATE POLICY service_role_all_data_retention_archive ON public.data_retention_archive FOR ALL TO service_role USING (true) WITH CHECK (true);
    END IF;
END;
$$;
