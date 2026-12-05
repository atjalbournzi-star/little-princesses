-- migrations/009_p2p_immutability_guards.sql
-- IFRS Immutability Guards for Posted Purchases & Purchase Items:
-- 1. Block Hard Delete of Received/Posted purchases
-- 2. Block mutating financial/quantity/party columns of Received/Posted purchases
-- 3. Block UPDATE/DELETE on purchase_items belonging to Received/Posted purchases

CREATE OR REPLACE FUNCTION public.fn_guard_posted_purchase_immutability()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.receipt_status IN ('Received', 'Posted') THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS P2P Guard): محظور الحذف الفيزيائي لفاتورة المشتريات المرحّلة [%]; استخدم الإلغاء العكسي أو الإشعار الدائن.', OLD.invoice_no
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;

    IF OLD.receipt_status IN ('Received', 'Posted') THEN
        IF (OLD.supplier_id IS DISTINCT FROM NEW.supplier_id)
           OR (OLD.warehouse_id IS DISTINCT FROM NEW.warehouse_id)
           OR (OLD.invoice_date IS DISTINCT FROM NEW.invoice_date)
           OR (OLD.currency IS DISTINCT FROM NEW.currency)
           OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate)
           OR (OLD.quantity IS DISTINCT FROM NEW.quantity)
           OR (OLD.unit_price IS DISTINCT FROM NEW.unit_price)
           OR (OLD.original_amount IS DISTINCT FROM NEW.original_amount)
           OR (OLD.discount IS DISTINCT FROM NEW.discount)
           OR (OLD.shipping_cost IS DISTINCT FROM NEW.shipping_cost)
           OR (OLD.transfer_fee IS DISTINCT FROM NEW.transfer_fee)
           OR (OLD.amount_yer IS DISTINCT FROM NEW.amount_yer)
           OR (OLD.grand_total_yer IS DISTINCT FROM NEW.grand_total_yer)
           OR (OLD.payment_method IS DISTINCT FROM NEW.payment_method) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS P2P Guard): الفاتورة المرحّلة [%] مقفلة ضد التعديل المباشر للكميات أو المبالغ؛ استخدم مرتجع المشتريات أو الإلغاء العكسي.', OLD.invoice_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_posted_purchase_immutability ON public.purchases;
CREATE TRIGGER trg_guard_posted_purchase_immutability
    BEFORE UPDATE OR DELETE ON public.purchases
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_posted_purchase_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_posted_purchase_items_immutability()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
DECLARE
    v_status text;
    v_inv_no text;
BEGIN
    SELECT receipt_status, invoice_no INTO v_status, v_inv_no
    FROM public.purchases WHERE id = OLD.purchase_id;

    IF v_status IN ('Received', 'Posted') THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS P2P Guard): بنود فاتورة المشتريات المرحّلة [%] مقفلة ضد التعديل أو الحذف المباشر.', v_inv_no
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_posted_purchase_items_immutability ON public.purchase_items;
CREATE TRIGGER trg_guard_posted_purchase_items_immutability
    BEFORE UPDATE OR DELETE ON public.purchase_items
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_posted_purchase_items_immutability();
