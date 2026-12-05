-- migrations/020_rollback.sql
-- Rollback for Wave 7C column type unification
BEGIN;

ALTER TABLE public.employee_advances ALTER COLUMN employee_id TYPE TEXT;
ALTER TABLE public.payroll_items ALTER COLUMN employee_id TYPE VARCHAR;
ALTER TABLE public.tailor_commissions ALTER COLUMN employee_id TYPE VARCHAR(100);
ALTER TABLE public.customer_material_custody ALTER COLUMN customer_id TYPE TEXT;
ALTER TABLE public.customer_material_custody ALTER COLUMN order_id TYPE TEXT;
ALTER TABLE public.fitting_alterations ALTER COLUMN customer_id TYPE VARCHAR(100);
ALTER TABLE public.fitting_alterations ALTER COLUMN order_id TYPE VARCHAR(100);
ALTER TABLE public.production_orders ALTER COLUMN customer_id TYPE VARCHAR(100);
ALTER TABLE public.measurements ALTER COLUMN product_id TYPE VARCHAR(100);
ALTER TABLE public.products ALTER COLUMN currency TYPE VARCHAR(30);
ALTER TABLE public.expense_transactions ALTER COLUMN currency TYPE VARCHAR;
ALTER TABLE public.payroll_runs ALTER COLUMN currency TYPE VARCHAR;
ALTER TABLE marketing.attribution_order_facts ALTER COLUMN currency TYPE VARCHAR(16);

COMMIT;
