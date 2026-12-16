-- migrations/041_wave36_audit_hash_chain.sql
-- Wave 36 (AUD2): Tamper-Evident Hash-Chained Audit Log (Zero-Extension pg_catalog.sha256 + Advisory Lock)
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DO $$
BEGIN
    IF to_regclass('public.audit_logs') IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'audit_logs' AND column_name = 'chain_seq'
        ) THEN
            ALTER TABLE public.audit_logs ADD COLUMN chain_seq BIGINT;
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'audit_logs' AND column_name = 'prev_hash'
        ) THEN
            ALTER TABLE public.audit_logs ADD COLUMN prev_hash VARCHAR(64);
        ELSIF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'audit_logs' AND column_name = 'prev_hash' AND udt_name = 'bpchar'
        ) THEN
            ALTER TABLE public.audit_logs ALTER COLUMN prev_hash TYPE VARCHAR(64) USING btrim(prev_hash);
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'audit_logs' AND column_name = 'row_hash'
        ) THEN
            ALTER TABLE public.audit_logs ADD COLUMN row_hash VARCHAR(64);
        ELSIF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'audit_logs' AND column_name = 'row_hash' AND udt_name = 'bpchar'
        ) THEN
            ALTER TABLE public.audit_logs ALTER COLUMN row_hash TYPE VARCHAR(64) USING btrim(row_hash);
        END IF;
    END IF;
END
$$;

DROP FUNCTION IF EXISTS public.fn_compute_audit_row_hash(TEXT, BIGINT, TEXT, BIGINT, TEXT, TEXT, TEXT, JSONB, JSONB, TEXT, TEXT, TEXT, TEXT, TEXT, TIMESTAMPTZ);

CREATE OR REPLACE FUNCTION public.fn_compute_audit_row_hash(
    p_tenant_id TEXT,
    p_chain_seq BIGINT,
    p_prev_hash TEXT,
    p_id BIGINT,
    p_entity_type TEXT,
    p_entity_id TEXT,
    p_action TEXT,
    p_old_values JSONB,
    p_new_values JSONB,
    p_user_id TEXT,
    p_user_name TEXT,
    p_document_no TEXT,
    p_details TEXT,
    p_ip_address TEXT,
    p_created_at TIMESTAMPTZ
)
RETURNS VARCHAR(64)
LANGUAGE sql
IMMUTABLE
SET search_path = public, pg_temp
AS $function$
    SELECT pg_catalog.encode(
        pg_catalog.sha256(
            pg_catalog.convert_to(
                pg_catalog.concat_ws(
                    '|',
                    'LP_AUDIT_V1',
                    COALESCE(p_tenant_id, ''),
                    COALESCE(p_chain_seq::text, ''),
                    COALESCE(p_prev_hash, ''),
                    COALESCE(p_id::text, ''),
                    COALESCE(p_entity_type, ''),
                    COALESCE(p_entity_id, ''),
                    COALESCE(p_action, ''),
                    COALESCE(p_old_values::text, ''),
                    COALESCE(p_new_values::text, ''),
                    COALESCE(p_user_id, ''),
                    COALESCE(p_user_name, ''),
                    COALESCE(p_document_no, ''),
                    COALESCE(p_details, ''),
                    COALESCE(p_ip_address, ''),
                    COALESCE(pg_catalog.to_char(p_created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'), '')
                ),
                'UTF8'
            )
        ),
        'hex'
    )::varchar(64);
$function$;

CREATE OR REPLACE FUNCTION public.fn_chain_audit_logs_before_insert()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
DECLARE
    v_tenant TEXT;
    v_prev_seq BIGINT;
    v_prev_hash VARCHAR(64);
BEGIN
    v_tenant := COALESCE(
        NULLIF(NEW.tenant_id, ''),
        COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01')
    );
    NEW.tenant_id := v_tenant;
    NEW.created_at := COALESCE(NEW.created_at, CURRENT_TIMESTAMP);
    NEW.timestamp := COALESCE(NEW.timestamp, NEW.created_at);

    PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('lp_audit_chain:' || v_tenant));

    SELECT chain_seq, row_hash
    INTO v_prev_seq, v_prev_hash
    FROM public.audit_logs
    WHERE tenant_id = v_tenant AND chain_seq IS NOT NULL
    ORDER BY chain_seq DESC
    LIMIT 1;

    NEW.chain_seq := COALESCE(v_prev_seq, 0) + 1;
    NEW.prev_hash := COALESCE(v_prev_hash, repeat('0', 64)::varchar(64));
    NEW.row_hash := public.fn_compute_audit_row_hash(
        NEW.tenant_id, NEW.chain_seq, NEW.prev_hash, NEW.id,
        NEW.entity_type, NEW.entity_id, NEW.action,
        NEW.old_values, NEW.new_values, NEW.user_id, NEW.user_name,
        NEW.document_no, NEW.details, NEW.ip_address, NEW.created_at
    );
    RETURN NEW;
END;
$function$;

DO $$
DECLARE
    v_has_guard BOOLEAN;
    v_tenant RECORD;
    v_row RECORD;
    v_seq BIGINT;
    v_prev VARCHAR(64);
    v_hash VARCHAR(64);
BEGIN
    IF to_regclass('public.audit_logs') IS NULL THEN
        RETURN;
    END IF;

    IF EXISTS (SELECT 1 FROM public.audit_logs WHERE chain_seq IS NULL OR row_hash IS NULL OR prev_hash IS NULL) THEN
        SELECT EXISTS (
            SELECT 1 FROM pg_trigger
            WHERE tgrelid = 'public.audit_logs'::regclass AND tgname = 'trg_guard_audit_logs_immutability'
        ) INTO v_has_guard;

        IF v_has_guard THEN
            EXECUTE 'ALTER TABLE public.audit_logs DISABLE TRIGGER trg_guard_audit_logs_immutability';
        END IF;

        FOR v_tenant IN
            SELECT DISTINCT tenant_id FROM public.audit_logs
            WHERE chain_seq IS NULL OR row_hash IS NULL OR prev_hash IS NULL
            ORDER BY tenant_id ASC
        LOOP
            PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('lp_audit_chain:' || v_tenant.tenant_id));

            SELECT COALESCE(MAX(chain_seq), 0) INTO v_seq
            FROM public.audit_logs
            WHERE tenant_id = v_tenant.tenant_id AND chain_seq IS NOT NULL AND row_hash IS NOT NULL;

            IF v_seq > 0 THEN
                SELECT row_hash INTO v_prev
                FROM public.audit_logs
                WHERE tenant_id = v_tenant.tenant_id AND chain_seq = v_seq
                LIMIT 1;
            ELSE
                v_prev := repeat('0', 64)::varchar(64);
            END IF;

            FOR v_row IN
                SELECT id, tenant_id, entity_type, entity_id, action, old_values, new_values,
                       user_id, user_name, document_no, details, ip_address, created_at
                FROM public.audit_logs
                WHERE tenant_id = v_tenant.tenant_id
                  AND (chain_seq IS NULL OR row_hash IS NULL OR prev_hash IS NULL)
                ORDER BY id ASC
            LOOP
                v_seq := v_seq + 1;
                v_hash := public.fn_compute_audit_row_hash(
                    v_row.tenant_id, v_seq, v_prev, v_row.id,
                    v_row.entity_type, v_row.entity_id, v_row.action,
                    v_row.old_values, v_row.new_values, v_row.user_id, v_row.user_name,
                    v_row.document_no, v_row.details, v_row.ip_address, v_row.created_at
                );
                UPDATE public.audit_logs
                SET chain_seq = v_seq, prev_hash = v_prev, row_hash = v_hash
                WHERE id = v_row.id;
                v_prev := v_hash;
            END LOOP;
        END LOOP;

        IF v_has_guard THEN
            EXECUTE 'ALTER TABLE public.audit_logs ENABLE TRIGGER trg_guard_audit_logs_immutability';
        END IF;
    END IF;
END
$$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_w36_audit_logs_tenant_chain_seq
    ON public.audit_logs (tenant_id, chain_seq)
    WHERE chain_seq IS NOT NULL;

DROP TRIGGER IF EXISTS trg_chain_audit_logs_before_insert ON public.audit_logs;
CREATE TRIGGER trg_chain_audit_logs_before_insert
    BEFORE INSERT ON public.audit_logs
    FOR EACH ROW EXECUTE FUNCTION public.fn_chain_audit_logs_before_insert();

DO $$
DECLARE
    v_role TEXT;
BEGIN
    REVOKE ALL ON FUNCTION public.fn_compute_audit_row_hash(TEXT, BIGINT, TEXT, BIGINT, TEXT, TEXT, TEXT, JSONB, JSONB, TEXT, TEXT, TEXT, TEXT, TEXT, TIMESTAMPTZ) FROM PUBLIC;
    REVOKE ALL ON FUNCTION public.fn_chain_audit_logs_before_insert() FROM PUBLIC;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_compute_audit_row_hash(TEXT, BIGINT, TEXT, BIGINT, TEXT, TEXT, TEXT, JSONB, JSONB, TEXT, TEXT, TEXT, TEXT, TEXT, TIMESTAMPTZ) FROM %I', v_role);
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_chain_audit_logs_before_insert() FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT EXECUTE ON FUNCTION public.fn_compute_audit_row_hash(TEXT, BIGINT, TEXT, BIGINT, TEXT, TEXT, TEXT, JSONB, JSONB, TEXT, TEXT, TEXT, TEXT, TEXT, TIMESTAMPTZ) TO lp_app_tenant;
        GRANT EXECUTE ON FUNCTION public.fn_chain_audit_logs_before_insert() TO lp_app_tenant;
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        GRANT EXECUTE ON FUNCTION public.fn_compute_audit_row_hash(TEXT, BIGINT, TEXT, BIGINT, TEXT, TEXT, TEXT, JSONB, JSONB, TEXT, TEXT, TEXT, TEXT, TEXT, TIMESTAMPTZ) TO lp_readonly_reporting;
    END IF;
END
$$;
