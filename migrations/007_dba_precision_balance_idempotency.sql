-- migrations/007_dba_precision_balance_idempotency.sql
-- Phase 2 DBA & CPA Hardening:
-- 1. Upgrade remaining financial/quantity columns to NUMERIC(18,4) / (14,4) / (12,6)
-- 2. Harden purchases.warehouse_id FK to ON DELETE RESTRICT
-- 3. Tighten fn_guard_journal_entry_balance to exact 0.0000 balance & positive sum
-- 4. Add partial UNIQUE index on journal_entries(ref_type, ref_id) for active single-post docs

ALTER TABLE public.customers
    ALTER COLUMN total_amount TYPE NUMERIC(18,4),
    ALTER COLUMN deposit_amount TYPE NUMERIC(18,4),
    ALTER COLUMN paid_amount TYPE NUMERIC(18,4),
    ALTER COLUMN remaining_amount TYPE NUMERIC(18,4);

ALTER TABLE public.orders
    ALTER COLUMN quantity TYPE NUMERIC(14,4),
    ALTER COLUMN delivery_fee TYPE NUMERIC(18,4),
    ALTER COLUMN deposit_amount TYPE NUMERIC(18,4);

ALTER TABLE public.order_items
    ALTER COLUMN quantity TYPE NUMERIC(14,4),
    ALTER COLUMN total_amount TYPE NUMERIC(18,4),
    ALTER COLUMN paid_amount TYPE NUMERIC(18,4),
    ALTER COLUMN remaining_amount TYPE NUMERIC(18,4);

ALTER TABLE public.expenses
    ALTER COLUMN subtotal_amount TYPE NUMERIC(18,4),
    ALTER COLUMN tax_amount TYPE NUMERIC(18,4),
    ALTER COLUMN discount_amount TYPE NUMERIC(18,4),
    ALTER COLUMN net_amount TYPE NUMERIC(18,4);

ALTER TABLE public.expense_transactions
    ALTER COLUMN subtotal_amount TYPE NUMERIC(18,4),
    ALTER COLUMN tax_amount TYPE NUMERIC(18,4),
    ALTER COLUMN discount_amount TYPE NUMERIC(18,4),
    ALTER COLUMN net_amount TYPE NUMERIC(18,4),
    ALTER COLUMN amount TYPE NUMERIC(18,4),
    ALTER COLUMN exchange_rate TYPE NUMERIC(12,6),
    ALTER COLUMN base_amount TYPE NUMERIC(18,4);

ALTER TABLE public.employee_advances
    ALTER COLUMN amount TYPE NUMERIC(18,4);

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'purchases_warehouse_id_fkey'
          AND conrelid = 'public.purchases'::regclass
          AND confdeltype <> 'r'
    ) THEN
        ALTER TABLE public.purchases DROP CONSTRAINT purchases_warehouse_id_fkey;
        ALTER TABLE public.purchases
            ADD CONSTRAINT purchases_warehouse_id_fkey
            FOREIGN KEY (warehouse_id) REFERENCES public.warehouses(id) ON DELETE RESTRICT;
    END IF;
END $$;

CREATE OR REPLACE FUNCTION public.fn_guard_journal_entry_balance()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
DECLARE
    v_entry_ids text[] := ARRAY[]::text[];
    v_eid text;
    v_status text;
    v_entry_no text;
    v_count int;
    v_deb numeric;
    v_crd numeric;
    v_deb_base numeric;
    v_crd_base numeric;
BEGIN
    IF TG_TABLE_NAME = 'journal_entry_lines' THEN
        IF TG_OP = 'INSERT' THEN
            v_entry_ids := ARRAY[NEW.entry_id];
        ELSIF TG_OP = 'UPDATE' THEN
            IF NEW.entry_id IS DISTINCT FROM OLD.entry_id THEN
                v_entry_ids := ARRAY[NEW.entry_id, OLD.entry_id];
            ELSE
                v_entry_ids := ARRAY[NEW.entry_id];
            END IF;
        ELSIF TG_OP = 'DELETE' THEN
            v_entry_ids := ARRAY[OLD.entry_id];
        END IF;
    ELSIF TG_TABLE_NAME = 'journal_entries' THEN
        v_entry_ids := ARRAY[NEW.id];
    END IF;

    FOREACH v_eid IN ARRAY v_entry_ids
    LOOP
        IF v_eid IS NULL THEN
            CONTINUE;
        END IF;

        SELECT status, entry_no INTO v_status, v_entry_no
        FROM public.journal_entries
        WHERE id = v_eid;

        IF NOT FOUND THEN
            CONTINUE;
        END IF;

        IF v_status IS NULL OR v_status NOT IN ('Draft', 'Cancelled') THEN
            SELECT
                COUNT(*),
                COALESCE(SUM(debit), 0.0000),
                COALESCE(SUM(credit), 0.0000),
                COALESCE(SUM(debit_base), 0.0000),
                COALESCE(SUM(credit_base), 0.0000)
            INTO
                v_count, v_deb, v_crd, v_deb_base, v_crd_base
            FROM public.journal_entry_lines
            WHERE entry_id = v_eid;

            IF v_count < 2 THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (Double-Entry Guard): القيد % (%) يجب أن يتضمن سطرين محاسبيين على الأقل (العدد الحالي: %)',
                    v_entry_no, v_eid, v_count
                    USING ERRCODE = 'check_violation';
            END IF;

            IF v_deb_base <= 0.0000 OR v_crd_base <= 0.0000 THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (Double-Entry Guard): القيد % (%) يجب أن يكون بمبلغ موجب أكبر من الصفر بالعملة الأساسية',
                    v_entry_no, v_eid
                    USING ERRCODE = 'check_violation';
            END IF;

            IF v_deb <> v_crd THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (Double-Entry Guard): القيد % (%) غير متزن! المدين (%) != الدائن (%). الفارق: %',
                    v_entry_no, v_eid, v_deb, v_crd, (v_deb - v_crd)
                    USING ERRCODE = 'check_violation';
            END IF;

            IF v_deb_base <> v_crd_base THEN
                RAISE EXCEPTION 'المخالفة المحاسبية (Double-Entry Guard): القيد % (%) غير متزن بالعملة الأساسية! المدين (%) != الدائن (%). الفارق: %',
                    v_entry_no, v_eid, v_deb_base, v_crd_base, (v_deb_base - v_crd_base)
                    USING ERRCODE = 'check_violation';
            END IF;
        END IF;
    END LOOP;

    RETURN NULL;
END;
$function$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_journal_entries_active_doc_ref
    ON public.journal_entries (ref_type, ref_id)
    WHERE status = 'Posted'
      AND ref_id IS NOT NULL
      AND ref_id <> ''
      AND ref_type IN ('Purchase', 'POSSale', 'POSCOGS', 'POSReturn', 'SalesDelivery', 'Expense');
