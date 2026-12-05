-- migrations/018_quality_evaluations.sql
-- Persistent Master Quality Evaluations table (replaces EVAL-OK stub in QA_ROUTES)

CREATE TABLE IF NOT EXISTS public.quality_evaluations (
    id VARCHAR(64) PRIMARY KEY,
    record_date DATE NOT NULL DEFAULT CURRENT_DATE,
    evaluation_type VARCHAR(50) NOT NULL DEFAULT 'Customer',
    entity_type VARCHAR(50) NOT NULL DEFAULT 'Product',
    entity_id VARCHAR(64),
    entity_name VARCHAR(150),
    department VARCHAR(100),
    related_product_id VARCHAR(64) REFERENCES public.products(id) ON DELETE SET NULL,
    related_order_id VARCHAR(64) REFERENCES public.orders(id) ON DELETE SET NULL,
    related_customer_id VARCHAR(64) REFERENCES public.customers(id) ON DELETE SET NULL,
    related_employee_id VARCHAR(64) REFERENCES public.employees(id) ON DELETE SET NULL,
    related_supplier_id VARCHAR(64) REFERENCES public.suppliers(id) ON DELETE SET NULL,
    related_material_id VARCHAR(64),
    quality_criteria TEXT,
    metric_code VARCHAR(50) NOT NULL DEFAULT 'OQS',
    score NUMERIC(10, 2) NOT NULL DEFAULT 5.00,
    max_score NUMERIC(10, 2) NOT NULL DEFAULT 5.00,
    percentage NUMERIC(6, 2) NOT NULL DEFAULT 100.00,
    status VARCHAR(30) NOT NULL DEFAULT 'Active',
    severity VARCHAR(30) NOT NULL DEFAULT 'Low',
    comment TEXT,
    root_cause TEXT,
    corrective_action TEXT,
    responsible_id VARCHAR(100),
    cost NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_quality_evaluations_date ON public.quality_evaluations (record_date DESC);
CREATE INDEX IF NOT EXISTS idx_quality_evaluations_entity ON public.quality_evaluations (entity_type, metric_code);
