-- migrations/039_wave34_ar_credit_allocations.sql
-- Wave 34 (AR1): Credit Limits, Payment Terms, Invoice Due Dates & Multi-Invoice Payment Allocations
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

DO $$
BEGIN
    IF to_regclass('public.customers') IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'customers' AND column_name = 'credit_limit'
        ) THEN
            ALTER TABLE public.customers ADD COLUMN credit_limit NUMERIC(18, 4) DEFAULT NULL;
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'customers' AND column_name = 'payment_terms_days'
        ) THEN
            ALTER TABLE public.customers ADD COLUMN payment_terms_days INT NOT NULL DEFAULT 0;
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'public.customers'::regclass AND conname = 'chk_w34_customers_credit_terms'
        ) THEN
            ALTER TABLE public.customers
                ADD CONSTRAINT chk_w34_customers_credit_terms
                CHECK ((credit_limit IS NULL OR credit_limit >= 0) AND payment_terms_days >= 0);
        END IF;
    END IF;

    IF to_regclass('public.suppliers') IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'suppliers' AND column_name = 'credit_limit'
        ) THEN
            ALTER TABLE public.suppliers ADD COLUMN credit_limit NUMERIC(18, 4) DEFAULT NULL;
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'suppliers' AND column_name = 'payment_terms_days'
        ) THEN
            ALTER TABLE public.suppliers ADD COLUMN payment_terms_days INT NOT NULL DEFAULT 0;
        END IF;
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conrelid = 'public.suppliers'::regclass AND conname = 'chk_w34_suppliers_credit_terms'
        ) THEN
            ALTER TABLE public.suppliers
                ADD CONSTRAINT chk_w34_suppliers_credit_terms
                CHECK ((credit_limit IS NULL OR credit_limit >= 0) AND payment_terms_days >= 0);
        END IF;
    END IF;

    IF to_regclass('public.orders') IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'orders' AND column_name = 'due_date'
        ) THEN
            ALTER TABLE public.orders ADD COLUMN due_date DATE DEFAULT NULL;
        END IF;
    END IF;

    IF to_regclass('public.purchases') IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'purchases' AND column_name = 'due_date'
        ) THEN
            ALTER TABLE public.purchases ADD COLUMN due_date DATE DEFAULT NULL;
        END IF;
    END IF;
END
$$;

CREATE INDEX IF NOT EXISTS idx_w34_orders_tenant_due
    ON public.orders (tenant_id, due_date)
    WHERE due_date IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_w34_purchases_tenant_due
    ON public.purchases (tenant_id, due_date)
    WHERE due_date IS NOT NULL;

CREATE TABLE IF NOT EXISTS public.payment_allocations (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    payment_id VARCHAR(64) NOT NULL REFERENCES public.payments(id) ON DELETE RESTRICT,
    invoice_type VARCHAR(16) NOT NULL CHECK (invoice_type IN ('order', 'purchase')),
    invoice_id VARCHAR(64) NOT NULL,
    allocated_amount NUMERIC(18, 4) NOT NULL CHECK (allocated_amount > 0),
    allocated_base_amount NUMERIC(18, 4) NOT NULL CHECK (allocated_base_amount > 0),
    notes TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, payment_id, invoice_type, invoice_id)
);

CREATE INDEX IF NOT EXISTS idx_fk_w34_pay_alloc_payment_id
    ON public.payment_allocations (payment_id);

CREATE INDEX IF NOT EXISTS idx_w34_pay_alloc_tenant_invoice
    ON public.payment_allocations (tenant_id, invoice_type, invoice_id);

ALTER TABLE public.payment_allocations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payment_allocations FORCE ROW LEVEL SECURITY;

DO $$
DECLARE
    v_role TEXT;
BEGIN
    REVOKE ALL PRIVILEGES ON TABLE public.payment_allocations FROM PUBLIC;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.payment_allocations FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.payment_allocations TO lp_app_tenant;
        DROP POLICY IF EXISTS lp_tenant_isolation ON public.payment_allocations;
        CREATE POLICY lp_tenant_isolation ON public.payment_allocations
            FOR ALL TO lp_app_tenant
            USING (
                NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
                AND tenant_id::text = current_setting('app.current_tenant_id', true)
            )
            WITH CHECK (
                NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
                AND tenant_id::text = current_setting('app.current_tenant_id', true)
            );
    END IF;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
        GRANT SELECT ON TABLE public.payment_allocations TO lp_readonly_reporting;
        DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.payment_allocations;
        CREATE POLICY lp_readonly_tenant_select ON public.payment_allocations
            FOR SELECT TO lp_readonly_reporting
            USING (
                NULLIF(current_setting('app.current_tenant_id', true), '') IS NOT NULL
                AND tenant_id::text = current_setting('app.current_tenant_id', true)
            );
    END IF;
END
$$;
