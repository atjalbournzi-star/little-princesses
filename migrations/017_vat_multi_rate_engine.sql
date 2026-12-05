-- migrations/017_vat_multi_rate_engine.sql
-- Phase C: Multi-Rate VAT Engine (STANDARD 15%, EXEMPT 0%, ZERO_RATED 0%) & VAT Control Accounts

INSERT INTO public.chart_of_accounts (
    id, account_code, account_name, account_name_en, account_type,
    account_category, parent_account_id, parent_account_code, level,
    is_group, is_postable, normal_balance, currency, is_active
) VALUES
    ('ACC-109', '109', 'ضريبة القيمة المضافة - مدخلات (مستردة)', 'Input VAT Receivable', 'أصول', 'Input_VAT', 'ACC-1', '1', 2, FALSE, TRUE, 'Debit', 'YER', TRUE),
    ('ACC-204', '204', 'ضريبة القيمة المضافة - مخرجات (مستحقة)', 'Output VAT Payable', 'خصوم', 'Output_VAT', 'ACC-2', '2', 2, FALSE, TRUE, 'Credit', 'YER', TRUE)
ON CONFLICT (account_code) DO NOTHING;

ALTER TABLE public.purchases
    ADD COLUMN IF NOT EXISTS tax_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000;
ALTER TABLE public.purchases DROP CONSTRAINT IF EXISTS chk_purchases_tax_nonneg;
ALTER TABLE public.purchases ADD CONSTRAINT chk_purchases_tax_nonneg CHECK (tax_amount >= 0);

ALTER TABLE public.purchase_items
    ADD COLUMN IF NOT EXISTS tax_category VARCHAR(20) NOT NULL DEFAULT 'EXEMPT',
    ADD COLUMN IF NOT EXISTS tax_rate NUMERIC(6, 4) NOT NULL DEFAULT 0.0000,
    ADD COLUMN IF NOT EXISTS tax_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000;
ALTER TABLE public.purchase_items DROP CONSTRAINT IF EXISTS chk_purchase_items_vat_valid;
ALTER TABLE public.purchase_items ADD CONSTRAINT chk_purchase_items_vat_valid CHECK (
    tax_category IN ('STANDARD', 'EXEMPT', 'ZERO_RATED')
    AND tax_rate >= 0 AND tax_rate <= 1
    AND tax_amount >= 0
);

ALTER TABLE public.order_items
    ADD COLUMN IF NOT EXISTS tax_category VARCHAR(20) NOT NULL DEFAULT 'EXEMPT',
    ADD COLUMN IF NOT EXISTS tax_rate NUMERIC(6, 4) NOT NULL DEFAULT 0.0000,
    ADD COLUMN IF NOT EXISTS tax_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000;
ALTER TABLE public.order_items DROP CONSTRAINT IF EXISTS chk_order_items_vat_valid;
ALTER TABLE public.order_items ADD CONSTRAINT chk_order_items_vat_valid CHECK (
    tax_category IN ('STANDARD', 'EXEMPT', 'ZERO_RATED')
    AND tax_rate >= 0 AND tax_rate <= 1
    AND tax_amount >= 0
);