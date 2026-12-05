-- migrations/012_inventory_transfers_and_adjustments_guards.sql
-- IFRS/IAS 2 Immutability, Backdate & Integrity Guards for Inventory, Warehouses, Transfers, and Adjustments

DROP TRIGGER IF EXISTS trg_guard_inventory_transaction_immutability ON public.inventory_transactions;

ALTER TABLE public.inventory_transactions
    ADD COLUMN IF NOT EXISTS transaction_date DATE;

UPDATE public.inventory_transactions
SET transaction_date = COALESCE(transaction_date, (created_at AT TIME ZONE 'UTC')::date, CURRENT_DATE)
WHERE transaction_date IS NULL;

ALTER TABLE public.inventory_transactions
    ALTER COLUMN transaction_date SET DEFAULT CURRENT_DATE;

CREATE OR REPLACE FUNCTION public.fn_guard_inventory_transaction_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Inventory Guard): محظور الحذف الفيزيائي لحركة المخزون [% - %]؛ التصحيح يتم حصراً بحركة وقيد عكسي.', OLD.id, OLD.transaction_type
            USING ERRCODE = 'restrict_violation';
    END IF;
    RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Inventory Guard): حركة المخزون [% - %] مقفلة ضد التعديل المباشر؛ التصحيح يتم حصراً بحركة وقيد عكسي.', OLD.id, OLD.transaction_type
        USING ERRCODE = 'integrity_constraint_violation';
END;
$fn$;

CREATE TRIGGER trg_guard_inventory_transaction_immutability
    BEFORE UPDATE OR DELETE ON public.inventory_transactions
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_inventory_transaction_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_backdated_inventory_txn()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_last_out_date DATE;
    v_tx_type TEXT := UPPER(COALESCE(NEW.transaction_type, ''));
BEGIN
    NEW.transaction_date := COALESCE(NEW.transaction_date, CURRENT_DATE);
    IF NEW.inventory_id IS NOT NULL AND v_tx_type IN (
        'PURCHASE_IN', 'IN_PURCHASE', 'GAIN', 'IN_ADJUSTMENT', 'WASTAGE', 'OUT_WASTE', 'OUT_ADJUSTMENT'
    ) THEN
        SELECT MAX(COALESCE(transaction_date, (created_at AT TIME ZONE 'UTC')::date))
        INTO v_last_out_date
        FROM public.inventory_transactions
        WHERE inventory_id = NEW.inventory_id
          AND UPPER(COALESCE(transaction_type, '')) IN (
              'POS_SALE', 'OUT_SALE', 'PRODUCTION_CONSUMPTION', 'OUT_PRODUCTION', 'PRODUCTION_OUT'
          );
        IF v_last_out_date IS NOT NULL AND NEW.transaction_date < v_last_out_date THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IAS 2 Backdate Guard): محظور إدخال حركة مخزنية [%] بتاريخ سابق [%] قبل تاريخ آخر صرف/بيع مرحّل [%] على نفس الصنف؛ حمايةً لدقة تكلفة المبيعات (COGS) والمتوسط المرجح.',
                NEW.transaction_type, NEW.transaction_date, v_last_out_date
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_backdated_inventory_txn ON public.inventory_transactions;
CREATE TRIGGER trg_guard_backdated_inventory_txn
    BEFORE INSERT ON public.inventory_transactions
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_backdated_inventory_txn();

CREATE OR REPLACE FUNCTION public.fn_guard_inventory_deletion()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF COALESCE(OLD.quantity, 0) <> 0
       OR COALESCE(OLD.reserved_qty, 0) <> 0
       OR EXISTS (SELECT 1 FROM public.inventory_transactions WHERE inventory_id = OLD.id LIMIT 1)
       OR EXISTS (
           SELECT 1 FROM public.warehouse_stock
           WHERE inventory_id = OLD.id AND (COALESCE(quantity, 0) <> 0 OR COALESCE(reserved_qty, 0) <> 0)
           LIMIT 1
       )
       OR EXISTS (SELECT 1 FROM public.purchase_items WHERE inventory_id = OLD.id LIMIT 1) THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Inventory Guard): لا يمكن حذف الصنف المخزني [%] لوجود رصيد أو حركات مخزنية أو مشتريات مرتبطة به.', OLD.name
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN OLD;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_inventory_deletion ON public.inventory;
CREATE TRIGGER trg_guard_inventory_deletion
    BEFORE DELETE ON public.inventory
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_inventory_deletion();

CREATE OR REPLACE FUNCTION public.fn_guard_warehouse_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF EXISTS (
               SELECT 1 FROM public.warehouse_stock
               WHERE warehouse_id = OLD.id AND (COALESCE(quantity, 0) <> 0 OR COALESCE(reserved_qty, 0) <> 0)
               LIMIT 1
           )
           OR EXISTS (SELECT 1 FROM public.inventory_transactions WHERE warehouse_id = OLD.id LIMIT 1)
           OR (OLD.account_id IS NOT NULL AND EXISTS (SELECT 1 FROM public.journal_entry_lines WHERE account_id = OLD.account_id LIMIT 1)) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Warehouse Guard): لا يمكن حذف المستودع [%] لوجود رصيد أو حركات مخزنية أو قيود مالية مرتبطة به.', OLD.name
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;

    IF OLD.account_id IS NOT NULL AND NEW.account_id IS DISTINCT FROM OLD.account_id THEN
        IF EXISTS (SELECT 1 FROM public.journal_entry_lines WHERE account_id = OLD.account_id LIMIT 1) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS Warehouse Guard): لا يمكن فك أو تغيير الحساب المحاسبي للمستودع [%] بعد وجود قيود مالية عليه.', OLD.name
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_warehouse_immutability ON public.warehouses;
CREATE TRIGGER trg_guard_warehouse_immutability
    BEFORE UPDATE OR DELETE ON public.warehouses
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_warehouse_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_warehouse_stock_active()
RETURNS trigger LANGUAGE plpgsql AS $fn$
DECLARE
    v_is_active boolean;
    v_inbound boolean;
BEGIN
    v_inbound := (TG_OP = 'INSERT' AND COALESCE(NEW.quantity, 0) > 0)
                 OR (TG_OP = 'UPDATE' AND COALESCE(NEW.quantity, 0) > COALESCE(OLD.quantity, 0));
    IF v_inbound THEN
        SELECT COALESCE(is_active, FALSE) INTO v_is_active
        FROM public.warehouses
        WHERE id = NEW.warehouse_id;
        IF NOT COALESCE(v_is_active, FALSE) THEN
            RAISE EXCEPTION 'المخالفة التشغيلية (Warehouse Guard): لا يمكن توريد أو إضافة رصيد إلى مستودع معطّل [%].', NEW.warehouse_id
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_warehouse_stock_active ON public.warehouse_stock;
CREATE TRIGGER trg_guard_warehouse_stock_active
    BEFORE INSERT OR UPDATE ON public.warehouse_stock
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_warehouse_stock_active();

ALTER TABLE public.inventory_transactions DROP CONSTRAINT IF EXISTS chk_inv_txn_qty_nonzero;
ALTER TABLE public.inventory_transactions
    ADD CONSTRAINT chk_inv_txn_qty_nonzero CHECK (quantity <> 0);

ALTER TABLE public.inventory_transactions DROP CONSTRAINT IF EXISTS chk_inv_txn_unit_cost_non_negative;
ALTER TABLE public.inventory_transactions
    ADD CONSTRAINT chk_inv_txn_unit_cost_non_negative CHECK (unit_cost >= 0);
