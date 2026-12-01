-- migrations/003_consolidate_runtime_ddl_and_media_columns.sql
-- Consolidates all former runtime DDL (ensure_*_schema) into a single versioned,
-- idempotent migration, and adds Object Storage expansion columns (Expand phase).

BEGIN;

-- 1. Products, Measurements, Customers, Orders, Order Items, Order Stages, Production Orders
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS target_segment VARCHAR(50) DEFAULT 'kids';
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS barcode VARCHAR(100);
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS colors JSONB DEFAULT '[]'::jsonb;
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS approved_colors JSONB DEFAULT '[]'::jsonb;
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS image TEXT;
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS image_data TEXT;
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS image_url TEXT;
ALTER TABLE public.products ADD COLUMN IF NOT EXISTS image_storage_path TEXT;

CREATE TABLE IF NOT EXISTS public.product_categories (
    id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) UNIQUE NOT NULL,
    created_by VARCHAR(64),
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS model_id VARCHAR(100);
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS product_id VARCHAR(100);
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS selected_color VARCHAR(100);
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS color VARCHAR(100);
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS dress_color VARCHAR(100);
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS model_image TEXT;
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS model_img TEXT;
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS image_url TEXT;
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS fabrics_data JSONB DEFAULT '[]'::jsonb;
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS total_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.measurements ADD COLUMN IF NOT EXISTS price NUMERIC(18, 4) DEFAULT 0.0000;

ALTER TABLE public.customers ADD COLUMN IF NOT EXISTS selected_color VARCHAR(100);
ALTER TABLE public.customers ADD COLUMN IF NOT EXISTS model_id VARCHAR(100);
ALTER TABLE public.customers ADD COLUMN IF NOT EXISTS model_image TEXT;
ALTER TABLE public.customers ADD COLUMN IF NOT EXISTS total_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.customers ADD COLUMN IF NOT EXISTS deposit_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.customers ADD COLUMN IF NOT EXISTS paid_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.customers ADD COLUMN IF NOT EXISTS remaining_amount NUMERIC(18, 4) DEFAULT 0.0000;

ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS delivery_fee NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS delivery_payment_mode VARCHAR(30) DEFAULT 'DIRECT_TO_COURIER';
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS model_id VARCHAR(100);
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS selected_color VARCHAR(100);
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS color VARCHAR(100);
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS model_image TEXT;
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS image_url TEXT;
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS image_storage_path TEXT;
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS deposit_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.orders ADD COLUMN IF NOT EXISTS fabrics_data JSONB DEFAULT '[]'::jsonb;

ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS model_id VARCHAR(100);
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS selected_color VARCHAR(100);
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS color VARCHAR(100);
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS model_image TEXT;
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS image_url TEXT;
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS image_storage_path TEXT;
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS product_name VARCHAR(255);
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS fabrics_data JSONB DEFAULT '[]'::jsonb;
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS measurement_id VARCHAR(64);
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS total_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS paid_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.order_items ADD COLUMN IF NOT EXISTS remaining_amount NUMERIC(18, 4) DEFAULT 0.0000;

ALTER TABLE public.order_stages ADD COLUMN IF NOT EXISTS order_id VARCHAR(64);
ALTER TABLE public.order_stages ADD COLUMN IF NOT EXISTS order_item_id VARCHAR(64);
ALTER TABLE public.order_stages ADD COLUMN IF NOT EXISTS wage NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.order_stages ADD COLUMN IF NOT EXISTS rate NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.order_stages ADD COLUMN IF NOT EXISTS stage_fee NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.order_stages ADD COLUMN IF NOT EXISTS status VARCHAR(30) DEFAULT 'Pending';

ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS customer_id VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS customer_name VARCHAR(255);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS measurements_spec JSONB DEFAULT '{}'::jsonb;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS total_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS deposit_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS remaining_amount NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS cutter_id VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS tailor_id VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS embroiderer_id VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS finisher_id VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS packager_id VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS packager_name VARCHAR(255);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS packager_wage NUMERIC(18, 4) DEFAULT 0.0000;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS packaging_due_date DATE;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS fabrics_data JSONB DEFAULT '[]'::jsonb;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS model_id VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS selected_color VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS color VARCHAR(100);
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS model_image TEXT;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS product_image TEXT;
ALTER TABLE public.production_orders ADD COLUMN IF NOT EXISTS image_storage_path TEXT;

-- 2. Customer Material Custody (CMT) Object Storage Expand columns
ALTER TABLE public.customer_material_custody ADD COLUMN IF NOT EXISTS reference_image_url TEXT;
ALTER TABLE public.customer_material_custody ADD COLUMN IF NOT EXISTS image_storage_path TEXT;

-- 3. Warehouses, Purchases, Employee Advances, Job Roles, Sequences, Audit, Studio
ALTER TABLE public.warehouses ADD COLUMN IF NOT EXISTS account_id VARCHAR(64) REFERENCES public.chart_of_accounts(id);
CREATE INDEX IF NOT EXISTS idx_warehouses_account ON public.warehouses(account_id);
ALTER TABLE public.purchases ADD COLUMN IF NOT EXISTS warehouse_id VARCHAR(64) REFERENCES public.warehouses(id);
CREATE INDEX IF NOT EXISTS idx_purchases_warehouse ON public.purchases(warehouse_id);

ALTER TABLE public.employee_advances ADD COLUMN IF NOT EXISTS remaining_amount NUMERIC(18, 4);

CREATE TABLE IF NOT EXISTS public.job_roles (
    id VARCHAR(64) PRIMARY KEY,
    role_code VARCHAR(50) UNIQUE NOT NULL,
    role_key VARCHAR(50) UNIQUE NOT NULL,
    role_name VARCHAR(100) NOT NULL,
    display_name VARCHAR(150),
    department VARCHAR(100) NOT NULL DEFAULT 'المعمل والإنتاج',
    is_production BOOLEAN NOT NULL DEFAULT TRUE,
    wage_key VARCHAR(50),
    icon VARCHAR(20) DEFAULT '🧵',
    color VARCHAR(30) DEFAULT '#ec4899',
    sort_order INT DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.number_sequences (
    id VARCHAR(64),
    entity VARCHAR(50),
    sequence_key VARCHAR(50) PRIMARY KEY,
    prefix VARCHAR(20) NOT NULL,
    current_number BIGINT NOT NULL DEFAULT 0,
    padding INT NOT NULL DEFAULT 6,
    description VARCHAR(255),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.audit_logs (
    id BIGSERIAL PRIMARY KEY,
    entity_type VARCHAR(50) NOT NULL,
    entity_id VARCHAR(100) NOT NULL,
    action VARCHAR(50) NOT NULL,
    old_values JSONB,
    new_values JSONB,
    user_id VARCHAR(100),
    user_name VARCHAR(100),
    document_no VARCHAR(100),
    details TEXT,
    ip_address VARCHAR(45),
    timestamp TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);
ALTER TABLE public.audit_logs ADD COLUMN IF NOT EXISTS document_no VARCHAR(100);
ALTER TABLE public.audit_logs ADD COLUMN IF NOT EXISTS details TEXT;
ALTER TABLE public.audit_logs ADD COLUMN IF NOT EXISTS user_name VARCHAR(100);
CREATE INDEX IF NOT EXISTS idx_audit_entity ON public.audit_logs(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_doc_no ON public.audit_logs(document_no);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON public.audit_logs(created_at DESC);

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.tables
        WHERE table_schema = 'studio' AND table_name = 'garment_measurements_studio'
    ) THEN
        CREATE TABLE IF NOT EXISTS public.garment_measurements_studio (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            order_id VARCHAR(64) NULL,
            customer_id VARCHAR(64) NULL REFERENCES public.customers(id) ON DELETE SET NULL,
            customer_name VARCHAR(255),
            image_url TEXT,
            image_storage_path TEXT,
            a4_orientation VARCHAR(16) DEFAULT 'portrait',
            a4_corners JSONB NOT NULL DEFAULT '[]'::jsonb,
            homography_matrix JSONB NOT NULL DEFAULT '[]'::jsonb,
            measurements_data JSONB NOT NULL DEFAULT '[]'::jsonb,
            diagnostics JSONB DEFAULT '{}'::jsonb,
            preferred_unit VARCHAR(8) DEFAULT 'cm',
            status VARCHAR(32) DEFAULT 'draft',
            notes TEXT,
            created_by VARCHAR(100),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            is_deleted BOOLEAN DEFAULT FALSE
        );
    END IF;
END $$;

COMMIT;
