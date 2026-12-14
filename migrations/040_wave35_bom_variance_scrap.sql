-- migrations/040_wave35_bom_variance_scrap.sql
-- Wave 35 (MFG3 / IAS 2): Standard BOM Items, Production Scrap & Variance Logs, Immutability Guard & COA ACC-510
-- Compatible with PG15 (CI Gate 7) & Supabase PG17.6 | 2x Idempotent | Zero-Downtime Safe
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';

CREATE TABLE IF NOT EXISTS public.product_bom_items (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    product_id VARCHAR(64) NOT NULL REFERENCES public.products(id) ON DELETE RESTRICT,
    inventory_id VARCHAR(64) NOT NULL REFERENCES public.inventory(id) ON DELETE RESTRICT,
    age_size VARCHAR(32) NOT NULL DEFAULT 'DEFAULT',
    standard_qty NUMERIC(18, 4) NOT NULL CHECK (standard_qty > 0),
    allowable_scrap_pct NUMERIC(8, 4) NOT NULL DEFAULT 0.0000 CHECK (allowable_scrap_pct >= 0 AND allowable_scrap_pct <= 100),
    unit VARCHAR(32) NOT NULL DEFAULT 'متر',
    notes TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, product_id, inventory_id, age_size)
);

CREATE INDEX IF NOT EXISTS idx_fk_w35_bom_product_id
    ON public.product_bom_items (product_id);

CREATE INDEX IF NOT EXISTS idx_fk_w35_bom_inventory_id
    ON public.product_bom_items (inventory_id);

CREATE TABLE IF NOT EXISTS public.production_variance_logs (
    id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL DEFAULT COALESCE(NULLIF(current_setting('app.current_tenant_id'::text, true), ''::text), 'TENANT-01'::text)
        REFERENCES public.tenants(id) ON DELETE RESTRICT,
    production_order_id VARCHAR(64) NOT NULL REFERENCES public.production_orders(id) ON DELETE RESTRICT,
    inventory_id VARCHAR(64) NOT NULL REFERENCES public.inventory(id) ON DELETE RESTRICT,
    pieces_count INT NOT NULL DEFAULT 1 CHECK (pieces_count > 0),
    unit_cost NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (unit_cost >= 0),
    standard_qty NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (standard_qty >= 0),
    allowable_scrap_qty NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (allowable_scrap_qty >= 0),
    actual_qty NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (actual_qty >= 0),
    scrap_qty NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (scrap_qty >= 0 AND scrap_qty <= actual_qty),
    normal_scrap_cost NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (normal_scrap_cost >= 0),
    abnormal_scrap_cost NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (abnormal_scrap_cost >= 0),
    material_usage_variance NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    expensed_variance_cost NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (expensed_variance_cost >= 0),
    journal_entry_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    status VARCHAR(16) NOT NULL DEFAULT 'POSTED' CHECK (status IN ('POSTED', 'REVERSED')),
    notes TEXT,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_w35_var_logs_tenant_po_inv_posted
    ON public.production_variance_logs (tenant_id, production_order_id, inventory_id)
    WHERE status = 'POSTED';

CREATE INDEX IF NOT EXISTS idx_fk_w35_var_po_id
    ON public.production_variance_logs (production_order_id);

CREATE INDEX IF NOT EXISTS idx_fk_w35_var_inv_id
    ON public.production_variance_logs (inventory_id);

CREATE INDEX IF NOT EXISTS idx_fk_w35_var_je_id
    ON public.production_variance_logs (journal_entry_id);

CREATE OR REPLACE FUNCTION public.fn_guard_prod_variance_immutability()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = public, pg_temp
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF COALESCE(OLD.status, '') IN ('POSTED', 'REVERSED') OR OLD.journal_entry_id IS NOT NULL THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 2 Variance Guard): محظور حذف سجل انحراف التصنيع المرحّل [%] نهائياً.', OLD.id
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF COALESCE(OLD.status, '') IN ('POSTED', 'REVERSED') THEN
        IF (OLD.production_order_id IS DISTINCT FROM NEW.production_order_id)
           OR (OLD.inventory_id IS DISTINCT FROM NEW.inventory_id)
           OR (OLD.standard_qty IS DISTINCT FROM NEW.standard_qty)
           OR (OLD.actual_qty IS DISTINCT FROM NEW.actual_qty)
           OR (OLD.scrap_qty IS DISTINCT FROM NEW.scrap_qty)
           OR (OLD.normal_scrap_cost IS DISTINCT FROM NEW.normal_scrap_cost)
           OR (OLD.abnormal_scrap_cost IS DISTINCT FROM NEW.abnormal_scrap_cost)
           OR (OLD.material_usage_variance IS DISTINCT FROM NEW.material_usage_variance)
           OR (OLD.expensed_variance_cost IS DISTINCT FROM NEW.expensed_variance_cost)
           OR (OLD.journal_entry_id IS DISTINCT FROM NEW.journal_entry_id)
           OR (OLD.tenant_id IS DISTINCT FROM NEW.tenant_id)
           OR (OLD.status = 'REVERSED' AND NEW.status IS DISTINCT FROM 'REVERSED') THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 2 Variance Guard): سجل انحراف التصنيع المرحّل [%] مقفل ضد التعديل.', OLD.id
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_prod_variance_immutability ON public.production_variance_logs;
CREATE TRIGGER trg_guard_prod_variance_immutability
    BEFORE UPDATE OR DELETE ON public.production_variance_logs
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_prod_variance_immutability();

ALTER TABLE public.product_bom_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_bom_items FORCE ROW LEVEL SECURITY;
ALTER TABLE public.production_variance_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.production_variance_logs FORCE ROW LEVEL SECURITY;

DO $$
DECLARE
    v_role TEXT;
    v_tbl TEXT;
BEGIN
    REVOKE ALL ON FUNCTION public.fn_guard_prod_variance_immutability() FROM PUBLIC;

    FOREACH v_tbl IN ARRAY ARRAY['product_bom_items', 'production_variance_logs'] LOOP
        EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM PUBLIC', v_tbl);

        FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
                EXECUTE format('REVOKE ALL PRIVILEGES ON TABLE public.%I FROM %I', v_tbl, v_role);
            END IF;
        END LOOP;

        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
            EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.%I TO lp_app_tenant', v_tbl);
            EXECUTE format('DROP POLICY IF EXISTS lp_tenant_isolation ON public.%I', v_tbl);
            EXECUTE format(
                'CREATE POLICY lp_tenant_isolation ON public.%I FOR ALL TO lp_app_tenant '
                'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true)) '
                'WITH CHECK (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true))',
                v_tbl
            );
        END IF;

        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_readonly_reporting') THEN
            EXECUTE format('GRANT SELECT ON TABLE public.%I TO lp_readonly_reporting', v_tbl);
            EXECUTE format('DROP POLICY IF EXISTS lp_readonly_tenant_select ON public.%I', v_tbl);
            EXECUTE format(
                'CREATE POLICY lp_readonly_tenant_select ON public.%I FOR SELECT TO lp_readonly_reporting '
                'USING (NULLIF(current_setting(''app.current_tenant_id'', true), '''') IS NOT NULL AND tenant_id::text = current_setting(''app.current_tenant_id'', true))',
                v_tbl
            );
        END IF;
    END LOOP;

    FOREACH v_role IN ARRAY ARRAY['anon', 'authenticated'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = v_role) THEN
            EXECUTE format('REVOKE ALL ON FUNCTION public.fn_guard_prod_variance_immutability() FROM %I', v_role);
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant') THEN
        GRANT EXECUTE ON FUNCTION public.fn_guard_prod_variance_immutability() TO lp_app_tenant;
    END IF;
END
$$;

-- Seed IAS 2 Abnormal Scrap & Manufacturing Variance Expense Account (ACC-510)
DO $$
BEGIN
    IF to_regclass('public.chart_of_accounts') IS NOT NULL
       AND EXISTS (SELECT 1 FROM public.chart_of_accounts WHERE id = 'ACC-5') THEN
        INSERT INTO public.chart_of_accounts (
            id, account_code, account_name, account_name_en, account_type,
            account_category, parent_account_id, parent_account_code, level,
            is_group, is_postable, is_active, normal_balance, currency
        ) VALUES (
            'ACC-510', '510', 'انحرافات التصنيع والهالك غير الطبيعي',
            'Manufacturing Variance & Abnormal Scrap (IAS 2)', 'مصروفات',
            'Manufacturing_Variance', 'ACC-5', '5', 2,
            FALSE, TRUE, TRUE, 'Debit', 'YER'
        ) ON CONFLICT DO NOTHING;
    END IF;
END
$$;
