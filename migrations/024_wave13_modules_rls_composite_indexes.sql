-- Migration 024: Wave 13A Performance Hardening - All-Modules Composite RLS Indexes
-- Covers CRM, Orders, Purchases, Vouchers/Treasury, HR/Payroll, Quality, Marketing, and Studio.
-- All indexes lead with tenant_id to guarantee direct Index Scans under RLS isolation.

-- 1. Customers (CRM)
CREATE INDEX IF NOT EXISTS idx_customers_tenant_created
    ON public.customers (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_children_tenant_customer
    ON public.children (tenant_id, customer_id);

CREATE INDEX IF NOT EXISTS idx_measurements_tenant_customer
    ON public.measurements (tenant_id, customer_id, created_at DESC);

-- 2. Sales Orders & Production Stages
CREATE INDEX IF NOT EXISTS idx_orders_tenant_customer_created
    ON public.orders (tenant_id, customer_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_orders_tenant_status_created
    ON public.orders (tenant_id, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_order_items_tenant_order
    ON public.order_items (tenant_id, order_id);

CREATE INDEX IF NOT EXISTS idx_order_stages_tenant_prod_order
    ON public.order_stages (tenant_id, production_order_id);

CREATE INDEX IF NOT EXISTS idx_order_stages_tenant_order
    ON public.order_stages (tenant_id, order_id);

-- 3. Purchases & Inventory Reference Lookup
CREATE INDEX IF NOT EXISTS idx_purchases_tenant_supplier_date
    ON public.purchases (tenant_id, supplier_id, invoice_date DESC);

CREATE INDEX IF NOT EXISTS idx_purchase_items_tenant_purchase
    ON public.purchase_items (tenant_id, purchase_id, id);

CREATE INDEX IF NOT EXISTS idx_inv_txns_tenant_ref
    ON public.inventory_transactions (tenant_id, reference_id);

-- 4. Financial Vouchers, Treasury & Expenses
CREATE INDEX IF NOT EXISTS idx_payments_tenant_created
    ON public.payments (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_payments_tenant_supplier_date
    ON public.payments (tenant_id, supplier_id, date DESC);

CREATE INDEX IF NOT EXISTS idx_je_tenant_created
    ON public.journal_entries (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_expenses_tenant_date_created
    ON public.expenses (tenant_id, date DESC, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_cheques_tenant_status_created
    ON public.cheques (tenant_id, status, created_at DESC);

-- 5. HR, Payroll & Commissions
CREATE INDEX IF NOT EXISTS idx_employees_tenant_created
    ON public.employees (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_payroll_tenant_emp_date
    ON public.payroll (tenant_id, employee_id, payment_date DESC);

CREATE INDEX IF NOT EXISTS idx_payroll_items_tenant_run
    ON public.payroll_items (tenant_id, payroll_run_id);

CREATE INDEX IF NOT EXISTS idx_emp_advances_tenant_emp_status
    ON public.employee_advances (tenant_id, employee_id, status);

CREATE INDEX IF NOT EXISTS idx_tailor_comm_tenant_emp_status
    ON public.tailor_commissions (tenant_id, employee_id, status);

-- 6. Quality Management
CREATE INDEX IF NOT EXISTS idx_qi_tenant_created
    ON public.quality_inspections (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_qd_tenant_created
    ON public.quality_defects (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_qc_tenant_created
    ON public.quality_complaints (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_qa_tenant_created
    ON public.quality_actions (tenant_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_qeval_tenant_created
    ON public.quality_evaluations (tenant_id, created_at DESC);

-- 7. Marketing & Measurement Studio
CREATE INDEX IF NOT EXISTS idx_mkt_campaigns_tenant_status_created
    ON marketing.campaigns (tenant_id, status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_mkt_content_tenant_camp_created
    ON marketing.content (tenant_id, campaign_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_mkt_comments_tenant_content_created
    ON marketing.comments (tenant_id, content_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_mkt_conv_tenant_cust_created
    ON marketing.conversations (tenant_id, customer_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_mkt_messages_tenant_conv
    ON marketing.messages (tenant_id, conversation_id);

CREATE INDEX IF NOT EXISTS idx_mkt_attr_facts_tenant_camp
    ON marketing.attribution_order_facts (tenant_id, campaign_id);

CREATE INDEX IF NOT EXISTS idx_studio_meas_tenant_cust_created
    ON studio.garment_measurements_studio (tenant_id, customer_id, created_at DESC);