-- migrations/029_rollback.sql
-- Reversible Rollback for Wave 22 Enterprise PostgreSQL Audit Hardening
BEGIN;

DROP INDEX IF EXISTS public.idx_fk_w22_piece_rate_worker;
DROP INDEX IF EXISTS public.idx_fk_w22_fitting_order;
DROP INDEX IF EXISTS public.idx_fk_w22_fitting_customer;
DROP INDEX IF EXISTS public.idx_fk_w22_custody_order;
DROP INDEX IF EXISTS public.idx_fk_w22_custody_customer;
DROP INDEX IF EXISTS public.idx_fk_w22_piece_rate_po;
DROP INDEX IF EXISTS public.idx_fk_w22_payroll_items_emp;

DROP INDEX IF EXISTS public.idx_fk_w22_wh_stock_wh_id;
DROP INDEX IF EXISTS public.idx_fk_w22_bsl_matched_jline;
DROP INDEX IF EXISTS public.idx_fk_w22_ade_asset_id;
DROP INDEX IF EXISTS public.idx_fk_w22_je_reversed_entry;
DROP INDEX IF EXISTS public.idx_fk_w22_tax_notes_jv;
DROP INDEX IF EXISTS public.idx_fk_w22_tax_notes_customer;
DROP INDEX IF EXISTS public.idx_fk_w22_tax_notes_orig_order;

ALTER TABLE IF EXISTS public.piece_rate_logs DROP CONSTRAINT IF EXISTS fk_w22_piece_rate_worker;
ALTER TABLE IF EXISTS public.fitting_alterations DROP CONSTRAINT IF EXISTS fk_w22_fitting_order;
ALTER TABLE IF EXISTS public.fitting_alterations DROP CONSTRAINT IF EXISTS fk_w22_fitting_customer;
ALTER TABLE IF EXISTS public.customer_material_custody DROP CONSTRAINT IF EXISTS fk_w22_custody_order;
ALTER TABLE IF EXISTS public.customer_material_custody DROP CONSTRAINT IF EXISTS fk_w22_custody_customer;
ALTER TABLE IF EXISTS public.piece_rate_logs DROP CONSTRAINT IF EXISTS fk_w22_piece_rate_po;
ALTER TABLE IF EXISTS public.payroll_items DROP CONSTRAINT IF EXISTS fk_w22_payroll_items_employee;

DO $$
DECLARE
    spec RECORD;
BEGIN
    FOR spec IN SELECT * FROM (VALUES
        ('payroll_items', 'base_amount'),
        ('payroll_items', 'piece_rate_total'),
        ('payroll_items', 'incentives'),
        ('payroll_items', 'deductions'),
        ('payroll_items', 'advances_recovered'),
        ('payroll_items', 'net_payable'),
        ('payroll_runs', 'total_gross'),
        ('payroll_runs', 'total_deductions'),
        ('payroll_runs', 'total_net'),
        ('piece_rate_logs', 'piece_rate_amount'),
        ('production_orders', 'cutter_wage'),
        ('production_orders', 'embroiderer_wage'),
        ('production_orders', 'finisher_wage'),
        ('order_stages', 'qa_score')
    ) AS t(tbl, col) LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = spec.tbl AND column_name = spec.col
              AND data_type = 'numeric' AND numeric_precision IS NOT NULL
        ) THEN
            EXECUTE format('ALTER TABLE public.%I ALTER COLUMN %I TYPE NUMERIC;', spec.tbl, spec.col);
        END IF;
    END LOOP;
END $$;

DO $$
DECLARE
    col_name TEXT;
BEGIN
    FOREACH col_name IN ARRAY ARRAY['created_at', 'closed_at'] LOOP
        IF EXISTS (
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'customer_material_custody'
              AND column_name = col_name AND data_type = 'timestamp with time zone'
        ) THEN
            EXECUTE format(
                'ALTER TABLE public.customer_material_custody ALTER COLUMN %I TYPE TIMESTAMP WITHOUT TIME ZONE USING %I AT TIME ZONE ''UTC'';',
                col_name, col_name
            );
        END IF;
    END LOOP;
END $$;

COMMIT;