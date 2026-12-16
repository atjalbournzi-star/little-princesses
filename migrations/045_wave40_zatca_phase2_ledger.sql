-- migrations/045_wave40_zatca_phase2_ledger.sql
-- Wave 40 (ZATCA3): ZATCA Phase 2 E-Invoicing Ledger (UBL 2.1 XML, ECDSA X.509, ICV/PIH Chain, Clearance/Reporting)
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe | FORCE RLS
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

CREATE TABLE IF NOT EXISTS public.zatca_invoice_chain (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01'),
    icv BIGINT NOT NULL CHECK (icv >= 1),
    invoice_uuid UUID NOT NULL,
    doc_type VARCHAR(3) NOT NULL CHECK (doc_type IN ('388', '381', '383')),
    doc_id VARCHAR(64) NOT NULL,
    doc_no VARCHAR(64) NOT NULL,
    invoice_hash VARCHAR(88) NOT NULL CHECK (char_length(invoice_hash) BETWEEN 44 AND 88),
    previous_invoice_hash VARCHAR(88) NOT NULL CHECK (char_length(previous_invoice_hash) BETWEEN 44 AND 88),
    xml_signed TEXT NOT NULL,
    xml_cleared TEXT,
    qr_phase2_tlv TEXT NOT NULL,
    submission_mode VARCHAR(16) NOT NULL CHECK (submission_mode IN ('REPORTING', 'CLEARANCE')),
    zatca_status VARCHAR(24) NOT NULL DEFAULT 'PENDING'
        CHECK (zatca_status IN ('PENDING', 'REPORTED', 'CLEARED', 'RETRY_PENDING', 'DEAD_LETTER', 'REJECTED')),
    zatca_response_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    retry_count INTEGER NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    next_retry_at TIMESTAMPTZ,
    submitted_at TIMESTAMPTZ,
    last_error TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_w40_zatca_chain_tenant_icv UNIQUE (tenant_id, icv),
    CONSTRAINT uq_w40_zatca_chain_tenant_uuid UNIQUE (tenant_id, invoice_uuid),
    CONSTRAINT uq_w40_zatca_chain_tenant_doc UNIQUE (tenant_id, doc_type, doc_id)
);

CREATE INDEX IF NOT EXISTS idx_w40_zatca_chain_pending
    ON public.zatca_invoice_chain (tenant_id, zatca_status, next_retry_at);

CREATE OR REPLACE FUNCTION public.fn_zatca_chain_before_insert()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
DECLARE
    v_tenant TEXT;
    v_last_icv BIGINT;
    v_last_hash VARCHAR(88);
    v_expected_icv BIGINT;
    v_expected_pih VARCHAR(88);
BEGIN
    v_tenant := COALESCE(
        NULLIF(NEW.tenant_id, ''),
        COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01')
    );
    NEW.tenant_id := v_tenant;
    NEW.created_at := COALESCE(NEW.created_at, CURRENT_TIMESTAMP);
    NEW.updated_at := COALESCE(NEW.updated_at, NEW.created_at);

    PERFORM pg_catalog.pg_advisory_xact_lock(
        pg_catalog.hashtext('lp_zatca_chain'),
        pg_catalog.hashtext(v_tenant)
    );

    SELECT icv, invoice_hash
    INTO v_last_icv, v_last_hash
    FROM public.zatca_invoice_chain
    WHERE tenant_id = v_tenant
    ORDER BY icv DESC
    LIMIT 1;

    v_expected_icv := COALESCE(v_last_icv, 0) + 1;
    v_expected_pih := COALESCE(
        v_last_hash,
        replace(
            pg_catalog.encode(
                pg_catalog.convert_to(
                    pg_catalog.encode(pg_catalog.sha256('0'::bytea), 'hex'),
                    'UTF8'
                ),
                'base64'
            ),
            E'\n',
            ''
        )
    )::varchar(88);

    IF NEW.icv IS DISTINCT FROM v_expected_icv THEN
        RAISE EXCEPTION 'ZATCA_ICV_GAP_OR_FORK: expected icv=%, got % for tenant %', v_expected_icv, NEW.icv, v_tenant
            USING ERRCODE = 'check_violation';
    END IF;

    IF NEW.previous_invoice_hash IS DISTINCT FROM v_expected_pih THEN
        RAISE EXCEPTION 'ZATCA_PIH_CHAIN_BROKEN: previous_invoice_hash mismatch at icv=% for tenant %', NEW.icv, v_tenant
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_zatca_chain_before_insert ON public.zatca_invoice_chain;
CREATE TRIGGER trg_zatca_chain_before_insert
    BEFORE INSERT ON public.zatca_invoice_chain
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_zatca_chain_before_insert();

CREATE OR REPLACE FUNCTION public.fn_guard_zatca_chain_immutability()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF current_user <> 'lp_app_tenant'
           AND COALESCE(current_setting('app.allow_zatca_test_cleanup', true), '') = 'on' THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'ZATCA_CHAIN_IMMUTABLE: physical deletion of ZATCA invoice chain records is prohibited'
            USING ERRCODE = 'restrict_violation';
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF NEW.id IS DISTINCT FROM OLD.id
           OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
           OR NEW.icv IS DISTINCT FROM OLD.icv
           OR NEW.invoice_uuid IS DISTINCT FROM OLD.invoice_uuid
           OR NEW.doc_type IS DISTINCT FROM OLD.doc_type
           OR NEW.doc_id IS DISTINCT FROM OLD.doc_id
           OR NEW.doc_no IS DISTINCT FROM OLD.doc_no
           OR NEW.invoice_hash IS DISTINCT FROM OLD.invoice_hash
           OR NEW.previous_invoice_hash IS DISTINCT FROM OLD.previous_invoice_hash
           OR NEW.xml_signed IS DISTINCT FROM OLD.xml_signed
           OR NEW.qr_phase2_tlv IS DISTINCT FROM OLD.qr_phase2_tlv
           OR NEW.submission_mode IS DISTINCT FROM OLD.submission_mode
           OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
            RAISE EXCEPTION 'ZATCA_CHAIN_IMMUTABLE: cryptographic chain fields cannot be modified after signing'
                USING ERRCODE = 'restrict_violation';
        END IF;

        IF OLD.zatca_status IN ('CLEARED', 'REPORTED') THEN
            RAISE EXCEPTION 'ZATCA_CHAIN_IMMUTABLE: finalized ZATCA status (%) cannot be modified', OLD.zatca_status
                USING ERRCODE = 'restrict_violation';
        END IF;

        NEW.updated_at := CURRENT_TIMESTAMP;
        RETURN NEW;
    END IF;

    RETURN NULL;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_zatca_chain_immutability ON public.zatca_invoice_chain;
CREATE TRIGGER trg_guard_zatca_chain_immutability
    BEFORE UPDATE OR DELETE ON public.zatca_invoice_chain
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_zatca_chain_immutability();

ALTER TABLE public.zatca_invoice_chain ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.zatca_invoice_chain FORCE ROW LEVEL SECURITY;

DO $$
DECLARE
    v_role TEXT;
    v_fn TEXT;
BEGIN
    FOREACH v_fn IN ARRAY ARRAY['fn_zatca_chain_before_insert', 'fn_guard_zatca_chain_immutability'] LOOP
        EXECUTE format('REVOKE ALL ON FUNCTION public.%I() FROM PUBLIC', v_fn);
        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL ON FUNCTION public.%I() FROM %I', v_fn, v_role);
            END IF;
        END LOOP;
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT EXECUTE ON FUNCTION public.%I() TO lp_app_tenant', v_fn);
        END IF;
    END LOOP;

    REVOKE ALL PRIVILEGES ON TABLE public.zatca_invoice_chain FROM PUBLIC;
    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.zatca_invoice_chain FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.zatca_invoice_chain TO lp_app_tenant;
        DROP POLICY IF EXISTS lp_tenant_isolation ON public.zatca_invoice_chain;
        CREATE POLICY lp_tenant_isolation ON public.zatca_invoice_chain FOR ALL TO lp_app_tenant
            USING (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true))
            WITH CHECK (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true));
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        GRANT SELECT ON TABLE public.zatca_invoice_chain TO lp_readonly_reporting;
        DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.zatca_invoice_chain;
        CREATE POLICY lp_readonly_tenant_select ON public.zatca_invoice_chain FOR SELECT TO lp_readonly_reporting
            USING (NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL AND tenant_id::text = current_setting('app.current_tenant_id', true));
    END IF;
END
$$;
