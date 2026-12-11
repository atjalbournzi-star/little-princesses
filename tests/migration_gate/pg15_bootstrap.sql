-- tests/migration_gate/pg15_bootstrap.sql
-- Ephemeral PostgreSQL 15 Bootstrap: Extensions, Supabase Roles & 10 Base Tables Missing from schema_postgresql.sql
-- Strictly <= 220 lines | Runs ONLY against isolated local PG15 CI container

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

DO $$
DECLARE r TEXT;
BEGIN
    FOREACH r IN ARRAY ARRAY['anon', 'authenticated', 'service_role'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
            EXECUTE format('CREATE ROLE %I NOLOGIN', r);
        END IF;
    END LOOP;
END $$;

-- 10 Base Tables present in production prior to Migration 001
CREATE TABLE IF NOT EXISTS public.warehouses (
    id VARCHAR(64) PRIMARY KEY,
    code VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    location TEXT,
    account_id VARCHAR(64) REFERENCES public.chart_of_accounts(id),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.warehouse_stock (
    id VARCHAR(64) PRIMARY KEY,
    warehouse_id VARCHAR(64) NOT NULL REFERENCES public.warehouses(id) ON DELETE CASCADE,
    inventory_id VARCHAR(64) NOT NULL REFERENCES public.inventory(id) ON DELETE RESTRICT,
    quantity NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    reserved_qty NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    available_qty NUMERIC(18, 4) DEFAULT 0.0000,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_warehouse_item UNIQUE (warehouse_id, inventory_id)
);

CREATE TABLE IF NOT EXISTS public.cost_centers (
    id VARCHAR(64) PRIMARY KEY,
    code VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    parent_id VARCHAR(64),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.order_stages (
    id VARCHAR(64) PRIMARY KEY,
    production_order_id VARCHAR(64),
    order_id VARCHAR(64),
    order_item_id VARCHAR(64),
    stage_name VARCHAR(100),
    stg_key VARCHAR(64),
    status VARCHAR(30) DEFAULT 'Pending',
    production_status VARCHAR(30),
    wage NUMERIC(18, 4) DEFAULT 0.0000,
    rate NUMERIC(18, 4) DEFAULT 0.0000,
    stage_fee NUMERIC(18, 4) DEFAULT 0.0000,
    qa_status VARCHAR(30),
    qa_score NUMERIC(6, 2),
    qa_notes TEXT,
    qa_inspected_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.piece_rate_logs (
    id VARCHAR(64) PRIMARY KEY,
    worker_id VARCHAR(64),
    worker_name VARCHAR(255),
    production_order_id VARCHAR(64),
    stage_id VARCHAR(64),
    piece_rate_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    pieces_count INT NOT NULL DEFAULT 1,
    payment_status VARCHAR(40) DEFAULT 'Pending',
    qa_status VARCHAR(40),
    paid_at TIMESTAMPTZ,
    voucher_no VARCHAR(100),
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.tailor_commissions (
    id VARCHAR(64) PRIMARY KEY,
    production_order_id VARCHAR(64),
    order_no VARCHAR(100),
    order_date DATE,
    employee_id TEXT,
    employee_name VARCHAR(255),
    role VARCHAR(64),
    stage VARCHAR(64),
    product_name VARCHAR(255),
    child_name VARCHAR(255),
    production_type VARCHAR(50),
    pieces_count INT DEFAULT 1,
    wage_amount NUMERIC(18, 4) DEFAULT 0.0000,
    status VARCHAR(40) DEFAULT 'Pending',
    quality_score NUMERIC(6, 2),
    quality_notes TEXT,
    is_on_time BOOLEAN DEFAULT TRUE,
    target_due_date DATE,
    approved_by VARCHAR(64),
    approved_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    paid_at TIMESTAMPTZ,
    payout_voucher_no VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.employee_advances (
    id VARCHAR(64) PRIMARY KEY,
    employee_id TEXT,
    employee_name VARCHAR(255),
    advance_date DATE DEFAULT CURRENT_DATE,
    amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    remaining_amount NUMERIC(18, 4),
    month_deduction NUMERIC(18, 4) DEFAULT 0.0000,
    currency VARCHAR(20) DEFAULT 'YER',
    payment_method VARCHAR(50),
    cash_account_id VARCHAR(64),
    status VARCHAR(30) DEFAULT 'Active',
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.payroll_runs (
    id VARCHAR(64) PRIMARY KEY,
    run_no VARCHAR(100) UNIQUE NOT NULL,
    month VARCHAR(20),
    run_date DATE DEFAULT CURRENT_DATE,
    currency VARCHAR(20) DEFAULT 'YER',
    total_gross NUMERIC(18, 4) DEFAULT 0.0000,
    total_deductions NUMERIC(18, 4) DEFAULT 0.0000,
    total_net NUMERIC(18, 4) DEFAULT 0.0000,
    status VARCHAR(40) DEFAULT 'Draft',
    disbursed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.payroll_items (
    id VARCHAR(64) PRIMARY KEY,
    payroll_run_id VARCHAR(64) REFERENCES public.payroll_runs(id) ON DELETE CASCADE,
    employee_id TEXT,
    base_amount NUMERIC(18, 4) DEFAULT 0.0000,
    piece_rate_total NUMERIC(18, 4) DEFAULT 0.0000,
    pieces_count INT DEFAULT 0,
    incentives NUMERIC(18, 4) DEFAULT 0.0000,
    deductions NUMERIC(18, 4) DEFAULT 0.0000,
    advances_recovered NUMERIC(18, 4) DEFAULT 0.0000,
    net_payable NUMERIC(18, 4) DEFAULT 0.0000,
    payment_status VARCHAR(40) DEFAULT 'Pending',
    payment_id VARCHAR(64),
    voucher_no VARCHAR(100),
    entry_no VARCHAR(100),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.expense_transactions (
    id VARCHAR(64) PRIMARY KEY,
    expense_no VARCHAR(100) UNIQUE,
    date DATE DEFAULT CURRENT_DATE,
    category VARCHAR(100),
    beneficiary VARCHAR(255),
    account_id VARCHAR(64),
    source_account_id VARCHAR(64),
    cost_center VARCHAR(100),
    cost_center_id VARCHAR(64),
    branch_id VARCHAR(64),
    currency VARCHAR(20) DEFAULT 'YER',
    exchange_rate NUMERIC(18, 6) DEFAULT 1.000000,
    amount NUMERIC(18, 4) DEFAULT 0.0000,
    subtotal_amount NUMERIC(18, 4) DEFAULT 0.0000,
    discount_amount NUMERIC(18, 4) DEFAULT 0.0000,
    tax_amount NUMERIC(18, 4) DEFAULT 0.0000,
    net_amount NUMERIC(18, 4) DEFAULT 0.0000,
    base_amount NUMERIC(18, 4) DEFAULT 0.0000,
    payment_method VARCHAR(50),
    reference_no VARCHAR(100),
    attachment_url TEXT,
    notes TEXT,
    status VARCHAR(30) DEFAULT 'Draft',
    created_by VARCHAR(64),
    approved_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Baseline additive columns expected by Armor & Migrations 001..024
ALTER TABLE public.tenants ADD COLUMN IF NOT EXISTS subdomain VARCHAR(100) UNIQUE;
ALTER TABLE public.tenants ADD COLUMN IF NOT EXISTS plan VARCHAR(50) DEFAULT 'Enterprise';
ALTER TABLE public.tenants ADD COLUMN IF NOT EXISTS currency VARCHAR(10) DEFAULT 'YER';
ALTER TABLE public.tenants ADD COLUMN IF NOT EXISTS status VARCHAR(30) DEFAULT 'active';
ALTER TABLE public.tenants ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT TRUE;
ALTER TABLE public.inventory ADD COLUMN IF NOT EXISTS type VARCHAR(50) DEFAULT 'raw_material';
ALTER TABLE public.inventory ADD COLUMN IF NOT EXISTS reserved_qty NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.inventory_transactions ADD COLUMN IF NOT EXISTS warehouse_id VARCHAR(64);
ALTER TABLE public.payments ADD COLUMN IF NOT EXISTS target_account_id VARCHAR(64);
ALTER TABLE public.expenses ADD COLUMN IF NOT EXISTS subtotal_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.expenses ADD COLUMN IF NOT EXISTS discount_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.expenses ADD COLUMN IF NOT EXISTS tax_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.expenses ADD COLUMN IF NOT EXISTS net_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.expenses ADD COLUMN IF NOT EXISTS source_account_id VARCHAR(64);
ALTER TABLE public.journal_entries ADD COLUMN IF NOT EXISTS reversed_entry_id VARCHAR(64);
ALTER TABLE public.journal_entries ADD COLUMN IF NOT EXISTS cost_center_id VARCHAR(64);
ALTER TABLE public.journal_entry_lines ADD COLUMN IF NOT EXISTS cost_center_id VARCHAR(64);
ALTER TABLE public.company_profile ADD COLUMN IF NOT EXISTS fiscal_date VARCHAR(30) DEFAULT '2026-01-01';
ALTER TABLE public.company_profile ADD COLUMN IF NOT EXISTS theme_mode VARCHAR(20) DEFAULT 'light';
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS phone VARCHAR(30);
ALTER TABLE public.system_settings ADD COLUMN IF NOT EXISTS category VARCHAR(50);
ALTER TABLE public.system_settings ADD COLUMN IF NOT EXISTS description TEXT;
