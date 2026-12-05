-- migrations/020_column_type_unification.sql
-- Wave 7C: Unify key column types (VARCHAR(64) for IDs, VARCHAR(10) for currency) on non-view-blocked tables
BEGIN;

ALTER TABLE public.employee_advances ALTER COLUMN employee_id TYPE VARCHAR(64);
ALTER TABLE public.payroll_items ALTER COLUMN employee_id TYPE VARCHAR(64);
ALTER TABLE public.tailor_commissions ALTER COLUMN employee_id TYPE VARCHAR(64);
ALTER TABLE public.customer_material_custody ALTER COLUMN customer_id TYPE VARCHAR(64);
ALTER TABLE public.customer_material_custody ALTER COLUMN order_id TYPE VARCHAR(64);
ALTER TABLE public.fitting_alterations ALTER COLUMN customer_id TYPE VARCHAR(64);
ALTER TABLE public.fitting_alterations ALTER COLUMN order_id TYPE VARCHAR(64);
ALTER TABLE public.production_orders ALTER COLUMN customer_id TYPE VARCHAR(64);
ALTER TABLE public.measurements ALTER COLUMN product_id TYPE VARCHAR(64);
ALTER TABLE public.products ALTER COLUMN currency TYPE VARCHAR(10);
ALTER TABLE public.expense_transactions ALTER COLUMN currency TYPE VARCHAR(10);
ALTER TABLE public.payroll_runs ALTER COLUMN currency TYPE VARCHAR(10);
ALTER TABLE marketing.attribution_order_facts ALTER COLUMN currency TYPE VARCHAR(10);

COMMIT;
