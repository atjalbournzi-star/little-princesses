-- Rollback 023: Drop Wave 12 Composite RLS Performance Indexes

DROP INDEX IF EXISTS public.idx_prod_orders_tenant_status_stage;
DROP INDEX IF EXISTS public.idx_audit_logs_tenant_created;
DROP INDEX IF EXISTS public.idx_payments_tenant_customer_order;
DROP INDEX IF EXISTS public.idx_purchases_tenant_date;
DROP INDEX IF EXISTS public.idx_orders_tenant_date_created;
DROP INDEX IF EXISTS public.idx_inv_txns_tenant_created;
DROP INDEX IF EXISTS public.idx_coa_tenant_group_code;
DROP INDEX IF EXISTS public.idx_jel_tenant_entry_acc;
DROP INDEX IF EXISTS public.idx_jel_tenant_acc_entry;
DROP INDEX IF EXISTS public.idx_je_tenant_status_date;
