-- migrations/029_wave22_db_audit_hardening.sql
-- Wave 22: Enterprise PostgreSQL Audit Hardening (PG15 CI & PG17 Supabase compatible)
-- Covers: 100% TIMESTAMPTZ, Bounded Financial NUMERIC(18,4), 7 Verified Financial FKs, 14 Leading FK Indexes
-- Architectural Note: Low-cardinality reference FKs (created_by / currency) are intentionally not indexed to avoid write amplification.
BEGIN;

-- 1) Pillar 2: Convert remaining TIMESTAMP WITHOUT TIME ZONE columns to TIMESTAMPTZ (100% idempotent)
DO $$
DECLARE
    col_name TEXT;
BEGIN
    FOREACH col_name IN ARRAY ARRAY['created_at', 'closed_at'] LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'customer_material_custody'
              AND column_name = col_name AND data_type = 'timestamp without time zone'
        ) THEN
            EXECUTE format(
                'ALTER TABLE public.customer_material_custody ALTER COLUMN %I TYPE TIMESTAMPTZ USING %I AT TIME ZONE ''UTC'';',
                col_name, col_name
            );
        END IF;
    END LOOP;
END $$;

-- 2) Pillar 2: Enforce bounded precision on unconstrained financial/score NUMERIC columns
DO $$
DECLARE
    spec RECORD;
BEGIN
    FOR spec IN SELECT * FROM (VALUES
        ('payroll_items', 'base_amount', 'NUMERIC(18,4)'),
        ('payroll_items', 'piece_rate_total', 'NUMERIC(18,4)'),
        ('payroll_items', 'incentives', 'NUMERIC(18,4)'),
        ('payroll_items', 'deductions', 'NUMERIC(18,4)'),
        ('payroll_items', 'advances_recovered', 'NUMERIC(18,4)'),
        ('payroll_items', 'net_payable', 'NUMERIC(18,4)'),
        ('payroll_runs', 'total_gross', 'NUMERIC(18,4)'),
        ('payroll_runs', 'total_deductions', 'NUMERIC(18,4)'),
        ('payroll_runs', 'total_net', 'NUMERIC(18,4)'),
        ('piece_rate_logs', 'piece_rate_amount', 'NUMERIC(18,4)'),
        ('production_orders', 'cutter_wage', 'NUMERIC(18,4)'),
        ('production_orders', 'embroiderer_wage', 'NUMERIC(18,4)'),
        ('production_orders', 'finisher_wage', 'NUMERIC(18,4)'),
        ('order_stages', 'qa_score', 'NUMERIC(5,2)')
    ) AS t(tbl, col, target_type) LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = spec.tbl AND column_name = spec.col
              AND data_type = 'numeric' AND (numeric_precision IS NULL OR numeric_scale IS NULL)
        ) THEN
            EXECUTE format(
                'ALTER TABLE public.%I ALTER COLUMN %I TYPE %s USING %I::%s;',
                spec.tbl, spec.col, spec.target_type, spec.col, spec.target_type
            );
        END IF;
    END LOOP;
END $$;

-- 3) Pillar 3 & 4: Add 7 verified financial/operational Foreign Keys (NOT VALID then VALIDATE)
DO $$
DECLARE
    fk RECORD;
BEGIN
    FOR fk IN SELECT * FROM (VALUES
        ('payroll_items', 'fk_w22_payroll_items_employee', 'employee_id', 'employees', 'id', 'RESTRICT'),
        ('piece_rate_logs', 'fk_w22_piece_rate_po', 'production_order_id', 'production_orders', 'id', 'RESTRICT'),
        ('customer_material_custody', 'fk_w22_custody_customer', 'customer_id', 'customers', 'id', 'RESTRICT'),
        ('customer_material_custody', 'fk_w22_custody_order', 'order_id', 'orders', 'id', 'RESTRICT'),
        ('fitting_alterations', 'fk_w22_fitting_customer', 'customer_id', 'customers', 'id', 'RESTRICT'),
        ('fitting_alterations', 'fk_w22_fitting_order', 'order_id', 'orders', 'id', 'RESTRICT'),
        ('payments', 'fk_w22_payments_rev_entry', 'reversal_entry_id', 'journal_entries', 'id', 'SET NULL')
    ) AS t(tbl, conname, col, ref_tbl, ref_col, on_del) LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = fk.tbl AND column_name = fk.col
        ) AND NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE connamespace = 'public'::regnamespace AND conname = fk.conname
        ) THEN
            EXECUTE format(
                'ALTER TABLE public.%I ADD CONSTRAINT %I FOREIGN KEY (%I) REFERENCES public.%I(%I) ON DELETE %s NOT VALID;',
                fk.tbl, fk.conname, fk.col, fk.ref_tbl, fk.ref_col, fk.on_del
            );
            EXECUTE format(
                'ALTER TABLE public.%I VALIDATE CONSTRAINT %I;',
                fk.tbl, fk.conname
            );
        END IF;
    END LOOP;
END $$;

-- 4) Pillar 5: Create 14 leading B-Tree FK indexes (7 existing unindexed operational FKs + 7 new FKs)
CREATE INDEX IF NOT EXISTS idx_fk_w22_tax_notes_orig_order ON public.tax_notes (original_order_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_tax_notes_customer ON public.tax_notes (customer_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_tax_notes_jv ON public.tax_notes (journal_entry_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_je_reversed_entry ON public.journal_entries (reversed_entry_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_ade_asset_id ON public.asset_depreciation_entries (asset_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_bsl_matched_jline ON public.bank_statement_lines (matched_journal_line_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_wh_stock_wh_id ON public.warehouse_stock (warehouse_id);

CREATE INDEX IF NOT EXISTS idx_fk_w22_payroll_items_emp ON public.payroll_items (employee_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_piece_rate_po ON public.piece_rate_logs (production_order_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_custody_customer ON public.customer_material_custody (customer_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_custody_order ON public.customer_material_custody (order_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_fitting_customer ON public.fitting_alterations (customer_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_fitting_order ON public.fitting_alterations (order_id);
CREATE INDEX IF NOT EXISTS idx_fk_w22_payments_rev_entry ON public.payments (reversal_entry_id);

COMMIT;