-- migrations/008_accounting_foundation_guards.sql
-- Accounting Foundation Hardening:
-- 1. Fix ACC-105 group/postable conflict (keep ACC-301 & ACC-301-2 untouched)
-- 2. Enforce CHECK: group/header accounts cannot be postable
-- 3. Trigger on journal_entry_lines: block posting to any group/non-postable account
-- 4. Trigger on chart_of_accounts: block changing account_type/normal_balance or making group after postings exist

UPDATE public.chart_of_accounts
SET is_postable = FALSE
WHERE is_group = TRUE AND is_postable = TRUE;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'chk_coa_group_not_postable'
          AND conrelid = 'public.chart_of_accounts'::regclass
    ) THEN
        ALTER TABLE public.chart_of_accounts
            ADD CONSTRAINT chk_coa_group_not_postable
            CHECK (NOT (COALESCE(is_group, FALSE) AND COALESCE(is_postable, FALSE)));
    END IF;
END $$;

CREATE OR REPLACE FUNCTION public.fn_guard_postable_account()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
DECLARE
    v_is_group boolean;
    v_is_postable boolean;
    v_code text;
    v_name text;
BEGIN
    SELECT is_group, is_postable, account_code, account_name
    INTO v_is_group, v_is_postable, v_code, v_name
    FROM public.chart_of_accounts
    WHERE id = NEW.account_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (COA Guard): الحساب (%) غير موجود في شجرة الحسابات.', NEW.account_id
            USING ERRCODE = 'foreign_key_violation';
    END IF;

    IF COALESCE(v_is_group, FALSE) OR NOT COALESCE(v_is_postable, FALSE) THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (COA Guard): محظور الترحيل على الحساب التجميعي/الرئيسي [% - %] لأنه غير قابل للحركة.', v_code, v_name
            USING ERRCODE = 'check_violation';
    END IF;

    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_postable_account ON public.journal_entry_lines;
CREATE TRIGGER trg_guard_postable_account
    BEFORE INSERT OR UPDATE OF account_id ON public.journal_entry_lines
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_postable_account();

CREATE OR REPLACE FUNCTION public.fn_guard_coa_type_immutability()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
BEGIN
    IF (OLD.account_type IS DISTINCT FROM NEW.account_type)
       OR (OLD.normal_balance IS DISTINCT FROM NEW.normal_balance)
       OR (COALESCE(OLD.is_group, FALSE) = FALSE AND COALESCE(NEW.is_group, FALSE) = TRUE) THEN
        IF EXISTS (SELECT 1 FROM public.journal_entry_lines WHERE account_id = OLD.id LIMIT 1) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (COA Immutability): لا يمكن تغيير نوع أو طبيعة الحساب [% - %] أو تحويله لحساب تجميعي بعد وجود حركات مالية عليه.', OLD.account_code, OLD.account_name
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_coa_type_immutability ON public.chart_of_accounts;
CREATE TRIGGER trg_guard_coa_type_immutability
    BEFORE UPDATE ON public.chart_of_accounts
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_coa_type_immutability();
