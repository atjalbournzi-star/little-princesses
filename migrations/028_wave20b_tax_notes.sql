-- migrations/028_wave20b_tax_notes.sql
-- Wave 20B (Z-04): Immutable ZATCA Credit & Debit Notes linked to Original Orders & GL (ACC-104/401/204)
BEGIN;

CREATE TABLE IF NOT EXISTS public.tax_notes (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE CASCADE,
    note_no VARCHAR(64) NOT NULL,
    note_type VARCHAR(16) NOT NULL CHECK (note_type IN ('CREDIT_NOTE', 'DEBIT_NOTE')),
    original_order_id VARCHAR(64) NOT NULL REFERENCES public.orders(id) ON DELETE RESTRICT,
    original_order_no VARCHAR(64) NOT NULL,
    customer_id VARCHAR(64) NOT NULL REFERENCES public.customers(id) ON DELETE RESTRICT,
    note_date DATE NOT NULL DEFAULT CURRENT_DATE,
    issued_at_iso VARCHAR(40) NOT NULL,
    currency VARCHAR(10) NOT NULL DEFAULT 'YER',
    exchange_rate NUMERIC(18, 6) NOT NULL DEFAULT 1.000000 CHECK (exchange_rate > 0),
    tax_category VARCHAR(24) NOT NULL DEFAULT 'STANDARD' CHECK (tax_category IN ('STANDARD', 'EXEMPT', 'ZERO_RATED')),
    tax_rate NUMERIC(6, 4) NOT NULL DEFAULT 0.1500 CHECK (tax_rate >= 0 AND tax_rate <= 1),
    subtotal NUMERIC(18, 4) NOT NULL CHECK (subtotal > 0),
    tax_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (tax_amount >= 0),
    total_amount NUMERIC(18, 4) NOT NULL CHECK (total_amount = subtotal + tax_amount),
    net_base NUMERIC(18, 4) NOT NULL CHECK (net_base > 0),
    tax_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (tax_base >= 0),
    base_amount NUMERIC(18, 4) NOT NULL CHECK (base_amount = net_base + tax_base),
    reason TEXT NOT NULL CHECK (length(trim(reason)) > 0),
    journal_entry_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    tlv_qr_base64 TEXT NOT NULL DEFAULT '',
    status VARCHAR(16) NOT NULL DEFAULT 'Posted' CHECK (status IN ('Posted', 'Reversed')),
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, note_no)
);

CREATE INDEX IF NOT EXISTS idx_tax_notes_tenant_date
    ON public.tax_notes (tenant_id, note_date DESC, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_tax_notes_tenant_order
    ON public.tax_notes (tenant_id, original_order_id, note_type);

CREATE OR REPLACE FUNCTION public.fn_guard_tax_notes_immutability()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF COALESCE(OLD.status, '') IN ('Posted', 'Reversed') OR OLD.journal_entry_id IS NOT NULL THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (ZATCA / IFRS Tax Note Guard): محظور الحذف الفيزيائي للإشعار الضريبي [%] لكونه مرحّلاً؛ أصدر إشعاراً معاكساً بدلاً منه.', OLD.note_no
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF COALESCE(OLD.status, '') IN ('Posted', 'Reversed') THEN
        IF (OLD.note_no IS DISTINCT FROM NEW.note_no) OR (OLD.note_type IS DISTINCT FROM NEW.note_type)
           OR (OLD.original_order_id IS DISTINCT FROM NEW.original_order_id) OR (OLD.original_order_no IS DISTINCT FROM NEW.original_order_no)
           OR (OLD.customer_id IS DISTINCT FROM NEW.customer_id) OR (OLD.note_date IS DISTINCT FROM NEW.note_date)
           OR (OLD.currency IS DISTINCT FROM NEW.currency) OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate)
           OR (OLD.tax_category IS DISTINCT FROM NEW.tax_category) OR (OLD.tax_rate IS DISTINCT FROM NEW.tax_rate)
           OR (OLD.subtotal IS DISTINCT FROM NEW.subtotal) OR (OLD.tax_amount IS DISTINCT FROM NEW.tax_amount)
           OR (OLD.total_amount IS DISTINCT FROM NEW.total_amount) OR (OLD.net_base IS DISTINCT FROM NEW.net_base)
           OR (OLD.tax_base IS DISTINCT FROM NEW.tax_base) OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount)
           OR (OLD.reason IS DISTINCT FROM NEW.reason) OR (OLD.journal_entry_id IS DISTINCT FROM NEW.journal_entry_id)
           OR (OLD.tlv_qr_base64 IS DISTINCT FROM NEW.tlv_qr_base64) OR (OLD.status IS DISTINCT FROM NEW.status)
           OR (OLD.tenant_id IS DISTINCT FROM NEW.tenant_id) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (ZATCA / IFRS Tax Note Guard): الإشعار الضريبي المرحّل [%] مقفل نهائياً ضد التعديل.', OLD.note_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_tax_notes_immutability ON public.tax_notes;
CREATE TRIGGER trg_guard_tax_notes_immutability
    BEFORE UPDATE OR DELETE ON public.tax_notes
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_tax_notes_immutability();

GRANT SELECT, INSERT, UPDATE, DELETE ON public.tax_notes TO lp_app_tenant;

ALTER TABLE public.tax_notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tax_notes FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS lp_tenant_isolation ON public.tax_notes;
CREATE POLICY lp_tenant_isolation ON public.tax_notes
    AS PERMISSIVE FOR ALL TO lp_app_tenant
    USING (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    )
    WITH CHECK (
        NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
        AND tenant_id = current_setting('app.current_tenant_id', true)
    );

INSERT INTO public.number_sequences (id, tenant_id, entity, sequence_key, prefix, current_number, padding, description)
SELECT
    CASE WHEN t.id = 'TENANT-01' THEN 'SEQ-CN' ELSE 'SEQ-' || t.id || '-CN' END,
    t.id, 'tax_notes', 'CN',
    CASE WHEN t.id = 'TENANT-01' THEN 'CN-' ELSE 'CN-' || upper(left(encode(sha256(t.id::bytea), 'hex'), 6)) || '-' END,
    0, 6, 'تسلسل إشعارات الدائن الضريبية (ZATCA Credit Notes)'
FROM public.tenants t
ON CONFLICT (tenant_id, sequence_key) DO NOTHING;

INSERT INTO public.number_sequences (id, tenant_id, entity, sequence_key, prefix, current_number, padding, description)
SELECT
    CASE WHEN t.id = 'TENANT-01' THEN 'SEQ-TDN' ELSE 'SEQ-' || t.id || '-TDN' END,
    t.id, 'tax_notes', 'TDN',
    CASE WHEN t.id = 'TENANT-01' THEN 'TDN-' ELSE 'TDN-' || upper(left(encode(sha256(t.id::bytea), 'hex'), 6)) || '-' END,
    0, 6, 'تسلسل إشعارات المدين الضريبية (ZATCA Debit Notes)'
FROM public.tenants t
ON CONFLICT (tenant_id, sequence_key) DO NOTHING;

COMMIT;
