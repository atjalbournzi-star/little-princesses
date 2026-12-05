-- migrations/016_cheques_and_bank_reconciliation.sql
-- Phase B (Treasury): Cheques Lifecycle (Received -> Deposited -> Cleared/Bounced) & Bank Reconciliation

INSERT INTO public.chart_of_accounts (
    id, account_code, account_name, account_name_en, account_type,
    account_category, parent_account_id, parent_account_code, level,
    is_group, is_postable, normal_balance, currency, is_active
) VALUES
    ('ACC-103', '103', 'الشيكات وأوراق القبض', 'Cheques & Notes Receivable', 'أصول', 'Cheques', 'ACC-1', '1', 2, TRUE, FALSE, 'Debit', 'YER', TRUE),
    ('ACC-103-1', '103.01', 'شيكات مستلمة بالخزينة', 'Cheques Received on Hand', 'أصول', 'Cheques_On_Hand', 'ACC-103', '103', 3, FALSE, TRUE, 'Debit', 'YER', TRUE),
    ('ACC-103-2', '103.02', 'شيكات برسم التحصيل بالبنك', 'Cheques Under Collection', 'أصول', 'Cheques_Under_Collection', 'ACC-103', '103', 3, FALSE, TRUE, 'Debit', 'YER', TRUE),
    ('ACC-509', '509', 'عمولات ومصاريف بنكية', 'Bank Charges & Commissions', 'مصروفات', 'Bank_Charges', 'ACC-5', '5', 2, FALSE, TRUE, 'Debit', 'YER', TRUE)
ON CONFLICT (account_code) DO NOTHING;

INSERT INTO public.number_sequences (id, entity, sequence_key, prefix, current_number, padding, description) VALUES
    ('SEQ-CHQ', 'cheques', 'CHQ', 'CHQ-', 0, 6, 'تسلسل حافظة الشيكات'),
    ('SEQ-BREC', 'bank_reconciliations', 'BREC', 'BREC-', 0, 6, 'تسلسل التسويات البنكية')
ON CONFLICT (sequence_key) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.cheques (
    id VARCHAR(64) PRIMARY KEY,
    cheque_no VARCHAR(64) NOT NULL UNIQUE,
    cheque_number VARCHAR(80) NOT NULL,
    drawer_name VARCHAR(200) NOT NULL,
    bank_name VARCHAR(150) NOT NULL,
    customer_id VARCHAR(64) REFERENCES public.customers(id) ON DELETE RESTRICT,
    bank_account_id VARCHAR(64) REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    counter_account_id VARCHAR(64) NOT NULL REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    currency VARCHAR(10) NOT NULL REFERENCES public.currencies(code) ON DELETE RESTRICT,
    exchange_rate NUMERIC(12, 6) NOT NULL DEFAULT 1.000000 CHECK (exchange_rate > 0),
    amount NUMERIC(18, 4) NOT NULL CHECK (amount > 0),
    base_amount NUMERIC(18, 4) NOT NULL CHECK (base_amount > 0),
    issue_date DATE NOT NULL,
    due_date DATE NOT NULL,
    deposit_date DATE,
    cleared_date DATE,
    bounced_date DATE,
    bounce_reason TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'Received' CHECK (status IN ('Received', 'Deposited', 'Cleared', 'Bounced')),
    receive_jv_id VARCHAR(64) NOT NULL REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    deposit_jv_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    final_jv_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    notes TEXT,
    created_by VARCHAR(64) REFERENCES public.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.bank_reconciliations (
    id VARCHAR(64) PRIMARY KEY,
    recon_no VARCHAR(64) NOT NULL UNIQUE,
    bank_account_id VARCHAR(64) NOT NULL REFERENCES public.chart_of_accounts(id) ON DELETE RESTRICT,
    statement_date DATE NOT NULL,
    opening_statement_balance NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    closing_statement_balance NUMERIC(18, 4) NOT NULL,
    book_balance_before NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    book_balance_after NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    deposits_in_transit NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    outstanding_withdrawals NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    adjustments_total NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    difference NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
    matched_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft', 'Reconciled')),
    notes TEXT,
    created_by VARCHAR(64) REFERENCES public.users(id) ON DELETE SET NULL,
    reconciled_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS public.bank_statement_lines (
    id VARCHAR(64) PRIMARY KEY,
    reconciliation_id VARCHAR(64) NOT NULL REFERENCES public.bank_reconciliations(id) ON DELETE RESTRICT,
    line_date DATE NOT NULL,
    description TEXT NOT NULL,
    reference VARCHAR(120),
    debit_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (debit_amount >= 0),
    credit_amount NUMERIC(18, 4) NOT NULL DEFAULT 0.0000 CHECK (credit_amount >= 0),
    line_type VARCHAR(30) NOT NULL DEFAULT 'Transaction' CHECK (line_type IN ('Transaction', 'Bank_Fee', 'Bank_Interest')),
    match_status VARCHAR(20) NOT NULL DEFAULT 'Unmatched' CHECK (match_status IN ('Unmatched', 'Matched', 'Adjusted')),
    matched_journal_line_id VARCHAR(64) REFERENCES public.journal_entry_lines(id) ON DELETE RESTRICT,
    adjustment_jv_id VARCHAR(64) REFERENCES public.journal_entries(id) ON DELETE RESTRICT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_bsl_one_side CHECK (
        (debit_amount > 0 AND credit_amount = 0) OR (credit_amount > 0 AND debit_amount = 0)
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_bsl_matched_jline
    ON public.bank_statement_lines (matched_journal_line_id)
    WHERE matched_journal_line_id IS NOT NULL;

CREATE OR REPLACE FUNCTION public.fn_guard_cheques_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (Cheque Guard): محظور حذف الشيك [%] فيزيائياً بعد تسجيله.', OLD.cheque_no
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF TG_OP = 'UPDATE' THEN
        IF OLD.status IN ('Cleared', 'Bounced') THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (Cheque Guard): الشيك [%] بحالة نهائية (%) ولا يقبل أي تعديل.', OLD.cheque_no, OLD.status
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        IF (OLD.cheque_no IS DISTINCT FROM NEW.cheque_no)
           OR (OLD.cheque_number IS DISTINCT FROM NEW.cheque_number)
           OR (OLD.amount IS DISTINCT FROM NEW.amount)
           OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount)
           OR (OLD.currency IS DISTINCT FROM NEW.currency)
           OR (OLD.receive_jv_id IS DISTINCT FROM NEW.receive_jv_id) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (Cheque Guard): البيانات الأساسية للشيك [%] مقفلة ضد التعديل المباشر.', OLD.cheque_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_cheques_immutability ON public.cheques;
CREATE TRIGGER trg_guard_cheques_immutability
    BEFORE UPDATE OR DELETE ON public.cheques
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_cheques_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_bank_recon_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'DELETE' AND OLD.status = 'Reconciled' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (Bank Recon Guard): محظور حذف التسوية البنكية المعتمدة [%].', OLD.recon_no
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status = 'Reconciled' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (Bank Recon Guard): التسوية البنكية المعتمدة [%] مقفلة ضد التعديل.', OLD.recon_no
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_bank_recon_immutability ON public.bank_reconciliations;
CREATE TRIGGER trg_guard_bank_recon_immutability
    BEFORE UPDATE OR DELETE ON public.bank_reconciliations
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_bank_recon_immutability();