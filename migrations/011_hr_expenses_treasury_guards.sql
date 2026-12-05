-- migrations/011_hr_expenses_treasury_guards.sql
-- IFRS Immutability Guards for Expenses, Payroll, Payroll Runs, Advances, Payments, and Employees

CREATE OR REPLACE FUNCTION public.fn_guard_expense_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_old text := LOWER(COALESCE(OLD.status, ''));
    v_new text;
    v_allow_rev boolean := (COALESCE(current_setting('app.allow_expense_reversal', true), '') = 'on');
    v_fin_changed boolean;
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF v_old IN ('posted', 'paid', 'reversed')
           OR EXISTS (SELECT 1 FROM public.journal_entries WHERE ref_type = 'Expense' AND ref_id IN (OLD.id, OLD.expense_no) LIMIT 1) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Expense Guard): محظور الحذف الفيزيائي للمصروف المرحّل أو المعكوس [%].', OLD.expense_no
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;
    v_new := LOWER(COALESCE(NEW.status, ''));
    IF v_old = 'reversed' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Expense Guard): المصروف المعكوس [%] مقفل نهائياً ضد أي تعديل.', OLD.expense_no
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF v_old IN ('posted', 'paid') THEN
        v_fin_changed := (OLD.amount IS DISTINCT FROM NEW.amount) OR (OLD.subtotal_amount IS DISTINCT FROM NEW.subtotal_amount)
            OR (OLD.discount_amount IS DISTINCT FROM NEW.discount_amount) OR (OLD.tax_amount IS DISTINCT FROM NEW.tax_amount)
            OR (OLD.net_amount IS DISTINCT FROM NEW.net_amount) OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount)
            OR (OLD.currency IS DISTINCT FROM NEW.currency) OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate)
            OR (OLD.account_id IS DISTINCT FROM NEW.account_id) OR (OLD.source_account_id IS DISTINCT FROM NEW.source_account_id)
            OR (OLD.date IS DISTINCT FROM NEW.date);
        IF v_allow_rev AND v_new = 'reversed' AND NOT v_fin_changed THEN RETURN NEW; END IF;
        IF v_fin_changed OR (OLD.status IS DISTINCT FROM NEW.status) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Expense Guard): المصروف المرحّل [%] مقفل ضد التعديل المباشر؛ استخدم القيد العكسي.', OLD.expense_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_expense_immutability ON public.expenses;
CREATE TRIGGER trg_guard_expense_immutability BEFORE UPDATE OR DELETE ON public.expenses
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_expense_immutability();

DROP TRIGGER IF EXISTS trg_guard_expense_tx_immutability ON public.expense_transactions;
CREATE TRIGGER trg_guard_expense_tx_immutability BEFORE UPDATE OR DELETE ON public.expense_transactions
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_expense_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_payroll_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_paid boolean := (COALESCE(OLD.status, '') LIKE '%تم الصرف%' OR LOWER(COALESCE(OLD.status, '')) IN ('paid', 'disbursed', 'posted'));
BEGIN
    IF NOT v_paid THEN
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        RETURN NEW;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Payroll Guard): محظور الحذف الفيزيائي لراتب مصروف [%] للشهر [%].', OLD.employee_name, OLD.month
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF (OLD.basic_salary IS DISTINCT FROM NEW.basic_salary) OR (OLD.allowances IS DISTINCT FROM NEW.allowances)
       OR (OLD.deductions IS DISTINCT FROM NEW.deductions) OR (OLD.net_salary IS DISTINCT FROM NEW.net_salary)
       OR (OLD.employee_id IS DISTINCT FROM NEW.employee_id) OR (OLD.month IS DISTINCT FROM NEW.month)
       OR (OLD.currency IS DISTINCT FROM NEW.currency) OR (OLD.status IS DISTINCT FROM NEW.status) THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Payroll Guard): سجل الراتب المصروف للموظف [%] لشهر [%] مقفل ضد التعديل المباشر.', OLD.employee_name, OLD.month
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_payroll_immutability ON public.payroll;
CREATE TRIGGER trg_guard_payroll_immutability BEFORE UPDATE OR DELETE ON public.payroll
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_payroll_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_payroll_run_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_paid boolean := (COALESCE(OLD.status, '') LIKE '%تم الصرف%' OR LOWER(COALESCE(OLD.status, '')) IN ('paid', 'disbursed', 'posted') OR OLD.disbursed_at IS NOT NULL);
    v_append boolean := (COALESCE(current_setting('app.allow_payroll_run_append', true), '') = 'on');
BEGIN
    IF NOT v_paid THEN
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        RETURN NEW;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Payroll Guard): محظور حذف مسير الرواتب المصروف [%].', OLD.run_no
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF NOT v_append THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Payroll Guard): مسير الرواتب المصروف [%] مقفل ضد التعديل المباشر.', OLD.run_no
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_payroll_run_immutability ON public.payroll_runs;
CREATE TRIGGER trg_guard_payroll_run_immutability BEFORE UPDATE OR DELETE ON public.payroll_runs
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_payroll_run_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_payment_voucher_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_old text := LOWER(COALESCE(OLD.status, ''));
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF v_old IN ('confirmed', 'posted', 'reversed', 'cancelled')
           OR EXISTS (SELECT 1 FROM public.journal_entries WHERE ref_id IN (OLD.id, OLD.payment_no) LIMIT 1) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Treasury Guard): محظور الحذف الفيزيائي للسند المالي [%]; استخدم الإلغاء العكسي.', OLD.payment_no
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;
    IF v_old = 'reversed' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Treasury Guard): السند المالي المعكوس [%] مقفل نهائياً ضد التعديل.', OLD.payment_no
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF v_old IN ('confirmed', 'posted') THEN
        IF (OLD.amount IS DISTINCT FROM NEW.amount) OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount)
           OR (OLD.currency IS DISTINCT FROM NEW.currency) OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate)
           OR (OLD.payment_type IS DISTINCT FROM NEW.payment_type) OR (OLD.account_id IS DISTINCT FROM NEW.account_id)
           OR (OLD.target_account_id IS DISTINCT FROM NEW.target_account_id) OR (OLD.date IS DISTINCT FROM NEW.date)
           OR (OLD.customer_id IS DISTINCT FROM NEW.customer_id) OR (OLD.supplier_id IS DISTINCT FROM NEW.supplier_id)
           OR (OLD.invoice_id IS DISTINCT FROM NEW.invoice_id) OR (OLD.order_id IS DISTINCT FROM NEW.order_id) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Treasury Guard): السند المالي المؤكد [%] مقفل ضد تعديل المبالغ أو الحسابات؛ استخدم الإلغاء العكسي.', OLD.payment_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_payment_voucher_immutability ON public.payments;
CREATE TRIGGER trg_guard_payment_voucher_immutability BEFORE UPDATE OR DELETE ON public.payments
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_payment_voucher_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_advance_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_old text := LOWER(COALESCE(OLD.status, 'active'));
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Advance Guard): محظور الحذف الفيزيائي لسلفة الموظف [%].', OLD.employee_name
            USING ERRCODE = 'restrict_violation';
    END IF;
    IF v_old IN ('settled', 'deducted', 'closed') THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Advance Guard): السلفة المسددة للموظف [%] مقفلة نهائياً ضد التعديل.', OLD.employee_name
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF (OLD.amount IS DISTINCT FROM NEW.amount) OR (OLD.employee_id IS DISTINCT FROM NEW.employee_id)
       OR (OLD.currency IS DISTINCT FROM NEW.currency) OR (OLD.advance_date IS DISTINCT FROM NEW.advance_date)
       OR (COALESCE(NEW.remaining_amount, 0) < 0)
       OR (COALESCE(NEW.remaining_amount, 0) > COALESCE(OLD.remaining_amount, OLD.amount)) THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Advance Guard): محظور تعديل أصل السلفة أو زيادة المتبقي للموظف [%].', OLD.employee_name
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_advance_immutability ON public.employee_advances;
CREATE TRIGGER trg_guard_advance_immutability BEFORE UPDATE OR DELETE ON public.employee_advances
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_advance_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_employee_deletion()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF EXISTS (SELECT 1 FROM public.piece_rate_logs WHERE worker_id = OLD.id)
       OR EXISTS (SELECT 1 FROM public.tailor_commissions WHERE employee_id = OLD.id)
       OR EXISTS (SELECT 1 FROM public.payroll WHERE employee_id = OLD.id)
       OR EXISTS (SELECT 1 FROM public.payroll_items WHERE employee_id = OLD.id)
       OR EXISTS (SELECT 1 FROM public.employee_advances WHERE employee_id = OLD.id) THEN
        RAISE EXCEPTION 'المخالفة التشغيلية: لا يمكن حذف الموظف (%) لوجود سجلات رواتب أو سلف أو أجور قطع مرتبطة به.', OLD.name
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RETURN OLD;
END;
$fn$;

ALTER TABLE public.expense_transactions DROP CONSTRAINT IF EXISTS expense_transactions_status_check;
ALTER TABLE public.expense_transactions
    ADD CONSTRAINT expense_transactions_status_check
    CHECK (LOWER(COALESCE(status, 'draft')) IN ('draft', 'pending', 'posted', 'paid', 'approved', 'rejected', 'cancelled', 'canceled', 'reversed'));
