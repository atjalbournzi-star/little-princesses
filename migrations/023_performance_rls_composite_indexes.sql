-- Migration 023: Wave 12 Performance Hardening - Composite RLS Indexes
-- All indexes lead with tenant_id to guarantee direct Index Scans under RLS isolation.

CREATE INDEX IF NOT EXISTS idx_je_tenant_status_date
    ON public.journal_entries (tenant_id, status, entry_date, created_at, id);

CREATE INDEX IF NOT EXISTS idx_jel_tenant_acc_entry
    ON public.journal_entry_lines (tenant_id, account_id, entry_id);

CREATE INDEX IF NOT EXISTS idx_jel_tenant_entry_acc
    ON public.journal_entry_lines (tenant_id, entry_id, account_id);

CREATE INDEX IF NOT EXISTS idx_coa_tenant_group_code
    ON public.chart_of_accounts (tenant_id, is_group, account_code);

CREATE INDEX IF NOT EXISTS idx_inv_txns_tenant_created
    ON public.inventory_transactions (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_orders_tenant_date_created
    ON public.orders (tenant_id, order_date DESC, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_purchases_tenant_date
    ON public.purchases (tenant_id, invoice_date DESC);

CREATE INDEX IF NOT EXISTS idx_payments_tenant_customer_order
    ON public.payments (tenant_id, customer_id, order_id);

CREATE INDEX IF NOT EXISTS idx_audit_logs_tenant_created
    ON public.audit_logs (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_prod_orders_tenant_status_stage
    ON public.production_orders (tenant_id, status, stage);
