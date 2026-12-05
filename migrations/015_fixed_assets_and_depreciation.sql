-- migrations/015_fixed_assets_and_depreciation.sql
-- Phase 7 (IAS 16): Fixed Assets Register, Straight-Line Monthly Depreciation & Disposal Guards

INSERT INTO public.chart_of_accounts (
    id, account_code, account_name, account_name_en, account_type,
    account_category, parent_account_id, parent_account_code, level,
    is_group, is_postable, normal_balance, currency, is_active
) VALUES
    ('ACC-108', '108', 'مجمع إهلاك الأصول الثابتة', 'Accumulated Depreciation - Fixed Assets', 'أصول', 'Accumulated_Depreciation', 'ACC-1', '1', 2, FALSE, TRUE, 'Credit', 'YER', TRUE),
    ('ACC-507', '507', 'مصروف إهلاك الأصول الثابتة', 'Depreciation Expense', 'مصروفات', 'Depreciation_Expense', 'ACC-5', '5', 2, FALSE, TRUE, 'Debit', 'YER', TRUE),
    ('ACC-403', '403', 'أرباح استبعاد وبيع الأصول الثابتة', 'Gain on Disposal of Fixed Assets', 'إيرادات', 'Asset_Disposal_Gain', 'ACC-4', '4', 2, FALSE, TRUE, 'Credit', 'YER', TRUE),
    ('ACC-508', '508', 'خسائر استبعاد وبيع الأصول الثابتة', 'Loss on Disposal of Fixed Assets', 'مصروفات', 'Asset_Disposal_Loss', 'ACC-5', '5', 2, FALSE, TRUE, 'Debit', 'YER', TRUE)
ON CONFLICT (account_code) DO NOTHING;

INSERT INTO public.number_sequences (id, entity, sequence_key, prefix, current_number, padding, description)
VALUES ('SEQ-FA', 'fixed_assets', 'FA', 'FA-', 0, 6, 'تسلسل بطاقات الأصول الثابتة')
ON CONFLICT (sequence_key) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.fixed_assets (
    id VARCHAR(64) PRIMARY KEY,
    asset_code VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL DEFAULT 'ماكينات ومعدات',
    acquisition_date DATE NOT NULL,
    depreciation_start_date DATE NOT NULL,
    acquisition_cost NUMERIC(18, 4) NOT NULL,
    salvage_value NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    useful_life_months INTEGER NOT NULL,
    depreciation_method VARCHAR(30) NOT NULL DEFAULT 'STRAIGHT_LINE',
    currency VARCHAR(10) NOT NULL REFERENCES public.currencies(code) ON DELETE RESTRICT,
    exchange_rate NUMERIC(12, 6) NOT NULL DEFAULT 1.000000,
    base_cost NUMERIC(18, 4) NOT NULL,
    base_salvage_value NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    accumulated_depreciation NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    net_book_value NUMERIC(18, 4) NOT NULL,
    asset_account_id VARCHAR(64) NOT NULL REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    accum_depr_account_id VARCHAR(64) NOT NULL REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    depr_expense_account_id VARCHAR(64) NOT NULL REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    payment_account_id VARCHAR(64) REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    cost_center_id VARCHAR(64) REFERENCES public.cost_centers(id) ON DELETE RESTRICT,
    acquisition_jv_id VARCHAR(64) NOT NULL REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    status VARCHAR(25) NOT NULL DEFAULT 'Active',
    disposal_date DATE,
    disposal_proceeds NUMERIC(18, 4),
    disposal_gain_loss NUMERIC(18, 4),
    disposal_jv_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    disposal_notes TEXT,
    notes TEXT,
    created_by VARCHAR(64) REFERENCES public.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_fixed_assets_cost_and_cap CHECK (
        acquisition_cost > 0
        AND base_cost > 0
        AND salvage_value >= 0
        AND base_salvage_value >= 0
        AND salvage_value < acquisition_cost
        AND base_salvage_value < base_cost
        AND useful_life_months > 0
        AND exchange_rate > 0
        AND accumulated_depreciation >= 0
        AND accumulated_depreciation <= (base_cost - base_salvage_value)
        AND net_book_value = (base_cost - accumulated_depreciation)
        AND depreciation_method IN ('STRAIGHT_LINE')
        AND status IN ('Active', 'Fully_Depreciated', 'Disposed')
    )
);

CREATE TABLE IF NOT EXISTS public.asset_depreciation_entries (
    id VARCHAR(64) PRIMARY KEY,
    asset_id VARCHAR(64) NOT NULL REFERENCES public.fixed_assets(id) ON DELETE RESTRICT,
    period_key VARCHAR(10) NOT NULL,
    depreciation_date DATE NOT NULL,
    amount NUMERIC(18, 4) NOT NULL CHECK (amount > 0),
    accumulated_after NUMERIC(18, 4) NOT NULL CHECK (accumulated_after >= 0),
    net_book_value_after NUMERIC(18, 4) NOT NULL CHECK (net_book_value_after >= 0),
    journal_entry_id VARCHAR(64) NOT NULL REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    status VARCHAR(20) NOT NULL DEFAULT 'Posted' CHECK (status IN ('Posted', 'Reversed')),
    created_by VARCHAR(64) REFERENCES public.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_asset_depreciation_asset_period_posted
    ON public.asset_depreciation_entries (asset_id, period_key)
    WHERE status = 'Posted';

CREATE OR REPLACE FUNCTION public.fn_guard_fixed_assets_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IAS 16 Guard): محظور الحذف الفيزيائي للأصل الثابت [%]; استخدم عملية الاستبعاد/البيع الرسمي.', OLD.asset_code
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF OLD.status = 'Disposed' THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 16 Guard): الأصل الثابت المستبعد [%] مجمد تماماً ولا يقبل أي تعديل.', OLD.asset_code
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        IF (OLD.asset_code IS DISTINCT FROM NEW.asset_code)
           OR (OLD.acquisition_date IS DISTINCT FROM NEW.acquisition_date)
           OR (OLD.acquisition_cost IS DISTINCT FROM NEW.acquisition_cost)
           OR (OLD.base_cost IS DISTINCT FROM NEW.base_cost)
           OR (OLD.salvage_value IS DISTINCT FROM NEW.salvage_value)
           OR (OLD.base_salvage_value IS DISTINCT FROM NEW.base_salvage_value)
           OR (OLD.useful_life_months IS DISTINCT FROM NEW.useful_life_months)
           OR (OLD.asset_account_id IS DISTINCT FROM NEW.asset_account_id)
           OR (OLD.accum_depr_account_id IS DISTINCT FROM NEW.accum_depr_account_id)
           OR (OLD.depr_expense_account_id IS DISTINCT FROM NEW.depr_expense_account_id)
           OR (OLD.acquisition_jv_id IS DISTINCT FROM NEW.acquisition_jv_id) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 16 Guard): بيانات الاقتناء والتكلفة للأصل [%] مقفلة ضد التعديل المباشر.', OLD.asset_code
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_fixed_assets_immutability ON public.fixed_assets;
CREATE TRIGGER trg_guard_fixed_assets_immutability
    BEFORE UPDATE OR DELETE ON public.fixed_assets
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_fixed_assets_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_asset_depreciation_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IAS 16 Guard): محظور حذف قيد الإهلاك المسجل للفترة [%].', OLD.period_key
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF (OLD.asset_id IS DISTINCT FROM NEW.asset_id)
           OR (OLD.period_key IS DISTINCT FROM NEW.period_key)
           OR (OLD.amount IS DISTINCT FROM NEW.amount)
           OR (OLD.journal_entry_id IS DISTINCT FROM NEW.journal_entry_id) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 16 Guard): سجل الإهلاك المرحّل للفترة [%] مقفل ضد التعديل.', OLD.period_key
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_asset_depreciation_immutability ON public.asset_depreciation_entries;
CREATE TRIGGER trg_guard_asset_depreciation_immutability
    BEFORE UPDATE OR DELETE ON public.asset_depreciation_entries
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_asset_depreciation_immutability();
