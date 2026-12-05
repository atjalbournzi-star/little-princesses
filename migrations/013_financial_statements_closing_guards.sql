-- migrations/013_financial_statements_closing_guards.sql
-- Phase 5: Cost Centers on Journal Lines, Reversal Linkage, DB Fiscal Period Guard & Strict Journal Immutability

ALTER TABLE public.journal_entry_lines
    ADD COLUMN IF NOT EXISTS cost_center_id VARCHAR(64)
    REFERENCES public.cost_centers(id) ON DELETE RESTRICT;

ALTER TABLE public.journal_entries
    ADD COLUMN IF NOT EXISTS reversed_entry_id VARCHAR(64)
    REFERENCES public.journal_entries(id) ON DELETE RESTRICT;

CREATE UNIQUE INDEX IF NOT EXISTS uq_journal_entries_reversed_entry_id
    ON public.journal_entries (reversed_entry_id)
    WHERE reversed_entry_id IS NOT NULL AND status IN ('Posted', 'Reversed');

CREATE INDEX IF NOT EXISTS idx_journal_entry_lines_cost_center
    ON public.journal_entry_lines (cost_center_id)
    WHERE cost_center_id IS NOT NULL;

CREATE OR REPLACE FUNCTION public.fn_guard_journal_fiscal_period()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_has_periods boolean;
    v_period_key text;
    v_is_locked boolean;
BEGIN
    IF COALESCE(NEW.status, 'Posted') IN ('Draft', 'Cancelled') THEN
        RETURN NEW;
    END IF;
    SELECT EXISTS(SELECT 1 FROM public.fiscal_periods LIMIT 1) INTO v_has_periods;
    IF NOT v_has_periods THEN
        RETURN NEW;
    END IF;
    SELECT period_key, is_locked
    INTO v_period_key, v_is_locked
    FROM public.fiscal_periods
    WHERE (start_date <= NEW.entry_date::date AND end_date >= NEW.entry_date::date)
       OR period_key = TO_CHAR(NEW.entry_date::date, 'YYYY-MM')
    LIMIT 1;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (DB Period Guard): التاريخ (%) يقع خارج السنة المالية المفتوحة ولا توجد فترة محاسبية معرفة له.', NEW.entry_date::date
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF COALESCE(v_is_locked, FALSE) THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (DB Period Guard): الفترة المحاسبية (%) مغلقة ولا يمكن الترحيل فيها.', v_period_key
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_journal_fiscal_period ON public.journal_entries;
CREATE TRIGGER trg_guard_journal_fiscal_period
    BEFORE INSERT ON public.journal_entries
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_journal_fiscal_period();

CREATE OR REPLACE FUNCTION public.fn_guard_journal_entries_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.status IN ('Posted', 'Reversed') THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Immutability): محظور نهائياً حذف القيد المحاسبي المرحّل أو المعكوس رقم % (المعرف: %). السجلات المالية غير قابلة للحذف.', OLD.entry_no, OLD.id
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN OLD;
    ELSIF TG_OP = 'UPDATE' THEN
        IF OLD.status = 'Reversed' THEN
            IF NEW.status IS DISTINCT FROM 'Reversed'
               OR (OLD.amount IS DISTINCT FROM NEW.amount) OR (OLD.total_amount IS DISTINCT FROM NEW.total_amount)
               OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount) OR (OLD.currency IS DISTINCT FROM NEW.currency)
               OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate) OR (OLD.debit_account_id IS DISTINCT FROM NEW.debit_account_id)
               OR (OLD.credit_account_id IS DISTINCT FROM NEW.credit_account_id) OR (OLD.entry_date IS DISTINCT FROM NEW.entry_date)
               OR (OLD.entry_no IS DISTINCT FROM NEW.entry_no) OR (OLD.reversed_entry_id IS DISTINCT FROM NEW.reversed_entry_id) THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Immutability): القيد المعكوس % مجمد تماماً ولا يقبل أي تعديل مالي.', OLD.entry_no
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
        ELSIF OLD.status = 'Posted' THEN
            IF (NEW.status IS DISTINCT FROM 'Posted' AND NEW.status IS DISTINCT FROM 'Reversed') THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Immutability): القيد المرحّل % لا يمكن تحويله إلا إلى Reversed عبر قيد عكسي.', OLD.entry_no
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
            IF (OLD.entry_no IS DISTINCT FROM NEW.entry_no) OR (OLD.entry_date IS DISTINCT FROM NEW.entry_date)
               OR (OLD.debit_account_id IS DISTINCT FROM NEW.debit_account_id) OR (OLD.credit_account_id IS DISTINCT FROM NEW.credit_account_id)
               OR (OLD.amount IS DISTINCT FROM NEW.amount) OR (OLD.total_amount IS DISTINCT FROM NEW.total_amount)
               OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount) OR (OLD.currency IS DISTINCT FROM NEW.currency)
               OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate)
               OR (OLD.reversed_entry_id IS NOT NULL AND OLD.reversed_entry_id IS DISTINCT FROM NEW.reversed_entry_id) THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Immutability): محظور تعديل بيانات القيد المرحّل %. يجب استخدام القيد العكسي الرسمي.', OLD.entry_no
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
        END IF;
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$fn$;

CREATE OR REPLACE FUNCTION public.fn_guard_journal_lines_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_status text;
    v_entry_no text;
BEGIN
    IF TG_OP = 'DELETE' THEN
        SELECT status, entry_no INTO v_status, v_entry_no FROM public.journal_entries WHERE id = OLD.entry_id;
        IF v_status IN ('Posted', 'Reversed') THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Immutability): محظور نهائياً حذف أسطر القيد المرحّل أو المعكوس رقم % (معرف القيد: %).', v_entry_no, OLD.entry_id
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN OLD;
    ELSIF TG_OP = 'UPDATE' THEN
        SELECT status, entry_no INTO v_status, v_entry_no FROM public.journal_entries WHERE id = OLD.entry_id;
        IF v_status IN ('Posted', 'Reversed') THEN
            IF (OLD.account_id IS DISTINCT FROM NEW.account_id) OR (OLD.debit IS DISTINCT FROM NEW.debit)
               OR (OLD.credit IS DISTINCT FROM NEW.credit) OR (OLD.debit_base IS DISTINCT FROM NEW.debit_base)
               OR (OLD.credit_base IS DISTINCT FROM NEW.credit_base) OR (OLD.entry_id IS DISTINCT FROM NEW.entry_id)
               OR (OLD.cost_center_id IS DISTINCT FROM NEW.cost_center_id) THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Immutability): محظور تعديل مبالغ أو حسابات أو مركز تكلفة أسطر القيد المرحّل رقم %.', v_entry_no
                    USING ERRCODE = 'integrity_constraint_violation';
            END IF;
        END IF;
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$fn$;
