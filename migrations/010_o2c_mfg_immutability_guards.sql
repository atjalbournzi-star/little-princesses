-- migrations/010_o2c_mfg_immutability_guards.sql
-- IFRS & IAS 2 Immutability Guards for Orders, Order Items, and Production Orders:
-- 1. Block Hard Delete of Delivered/Returned/Cancelled orders or orders with posted journals/payments
-- 2. Block direct mutation of Delivered/Returned/Cancelled order financials/status (except controlled transitions)
-- 3. Block direct UPDATE/DELETE of order_items belonging to Delivered/Returned/Cancelled orders
-- 4. Block Hard Delete of production_orders with active/cleared WIP, Completed/Delivered status, or linked logs

CREATE OR REPLACE FUNCTION public.fn_guard_order_immutability()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
DECLARE
    v_old_st text := LOWER(COALESCE(OLD.status, ''));
    v_old_pst text := LOWER(COALESCE(OLD.production_status, ''));
    v_is_terminal boolean;
    v_is_delivered boolean;
    v_allow_tx boolean := (COALESCE(current_setting('app.allow_order_transition', true), '') = 'on');
BEGIN
    v_is_terminal := (v_old_st IN ('returned', 'مرتجع', 'مرتجعة', 'cancelled', 'canceled', 'ملغى', 'ملغي'))
                     OR (v_old_pst IN ('returned', 'مرتجع', 'cancelled', 'canceled', 'ملغى'));
    v_is_delivered := (v_old_st IN ('delivered', 'تم التسليم', 'completed', 'مكتمل'))
                      OR (v_old_pst IN ('delivered', 'تم التسليم', 'completed'));

    IF TG_OP = 'DELETE' THEN
        IF v_is_delivered OR v_is_terminal
           OR EXISTS (SELECT 1 FROM public.journal_entries WHERE ref_id IN (OLD.id, OLD.order_no) LIMIT 1)
           OR EXISTS (SELECT 1 FROM public.payments WHERE order_id = OLD.id LIMIT 1) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS O2C Guard): محظور الحذف الفيزيائي للطلب/الفاتورة [%] لارتباطها بسجلات مالية أو حالة نهائية.', OLD.order_no
                USING ERRCODE = 'restrict_violation';
        END IF;
        RETURN OLD;
    END IF;

    IF v_is_terminal THEN
        IF (OLD.status IS DISTINCT FROM NEW.status)
           OR (OLD.production_status IS DISTINCT FROM NEW.production_status)
           OR (OLD.customer_id IS DISTINCT FROM NEW.customer_id)
           OR (OLD.order_date IS DISTINCT FROM NEW.order_date)
           OR (OLD.currency IS DISTINCT FROM NEW.currency)
           OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate)
           OR (OLD.subtotal IS DISTINCT FROM NEW.subtotal)
           OR (OLD.discount IS DISTINCT FROM NEW.discount)
           OR (OLD.tax IS DISTINCT FROM NEW.tax)
           OR (OLD.total_amount IS DISTINCT FROM NEW.total_amount)
           OR (OLD.paid_amount IS DISTINCT FROM NEW.paid_amount)
           OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS O2C Guard): الفاتورة/الطلب [%] في حالة نهائية (مرتجع/ملغى) ومقفلة ضد أي تعديل.', OLD.order_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
        RETURN NEW;
    END IF;

    IF v_is_delivered AND NOT v_allow_tx THEN
        IF (OLD.status IS DISTINCT FROM NEW.status)
           OR (OLD.production_status IS DISTINCT FROM NEW.production_status)
           OR (OLD.customer_id IS DISTINCT FROM NEW.customer_id)
           OR (OLD.order_date IS DISTINCT FROM NEW.order_date)
           OR (OLD.currency IS DISTINCT FROM NEW.currency)
           OR (OLD.exchange_rate IS DISTINCT FROM NEW.exchange_rate)
           OR (OLD.subtotal IS DISTINCT FROM NEW.subtotal)
           OR (OLD.discount IS DISTINCT FROM NEW.discount)
           OR (OLD.tax IS DISTINCT FROM NEW.tax)
           OR (OLD.total_amount IS DISTINCT FROM NEW.total_amount)
           OR (OLD.paid_amount IS DISTINCT FROM NEW.paid_amount)
           OR (OLD.base_amount IS DISTINCT FROM NEW.base_amount) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS O2C Guard): الفاتورة/الطلب المسلّم [%] مقفل ضد التعديل المباشر؛ استخدم المرتجع أو الاستبدال أو عكس التسليم.', OLD.order_no
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;

    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_order_immutability ON public.orders;
CREATE TRIGGER trg_guard_order_immutability
    BEFORE UPDATE OR DELETE ON public.orders
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_order_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_order_items_immutability()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
DECLARE
    v_st text;
    v_pst text;
    v_ono text;
    v_is_terminal boolean;
    v_is_delivered boolean;
    v_allow_tx boolean := (COALESCE(current_setting('app.allow_order_transition', true), '') = 'on');
BEGIN
    SELECT LOWER(COALESCE(status, '')), LOWER(COALESCE(production_status, '')), order_no
    INTO v_st, v_pst, v_ono
    FROM public.orders WHERE id = OLD.order_id;

    IF NOT FOUND THEN
        IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
        RETURN NEW;
    END IF;

    v_is_terminal := (v_st IN ('returned', 'مرتجع', 'مرتجعة', 'cancelled', 'canceled', 'ملغى', 'ملغي'))
                     OR (v_pst IN ('returned', 'مرتجع', 'cancelled', 'canceled', 'ملغى'));
    v_is_delivered := (v_st IN ('delivered', 'تم التسليم', 'completed', 'مكتمل'))
                      OR (v_pst IN ('delivered', 'تم التسليم', 'completed'));

    IF v_is_terminal THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IFRS O2C Guard): بنود الفاتورة/الطلب [%] مقفلة لأنها مرتجعة أو ملغاة.', v_ono
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;

    IF v_is_delivered AND NOT v_allow_tx THEN
        IF TG_OP = 'DELETE'
           OR (OLD.product_id IS DISTINCT FROM NEW.product_id)
           OR (OLD.variant_id IS DISTINCT FROM NEW.variant_id)
           OR (OLD.quantity IS DISTINCT FROM NEW.quantity)
           OR (OLD.unit_price IS DISTINCT FROM NEW.unit_price)
           OR (OLD.cost_price IS DISTINCT FROM NEW.cost_price)
           OR (OLD.total_price IS DISTINCT FROM NEW.total_price)
           OR (OLD.total_amount IS DISTINCT FROM NEW.total_amount) THEN
            RAISE EXCEPTION 'المخالفة المحاسبية (IFRS O2C Guard): بنود الفاتورة/الطلب المسلّم [%] مقفلة ضد التعديل أو الحذف المباشر.', v_ono
                USING ERRCODE = 'integrity_constraint_violation';
        END IF;
    END IF;

    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_order_items_immutability ON public.order_items;
CREATE TRIGGER trg_guard_order_items_immutability
    BEFORE UPDATE OR DELETE ON public.order_items
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_order_items_immutability();

CREATE OR REPLACE FUNCTION public.fn_guard_production_order_immutability()
RETURNS trigger
LANGUAGE plpgsql
AS $function$
BEGIN
    IF COALESCE(OLD.wip_material_cost, 0) > 0
       OR COALESCE(OLD.wip_labor_cost, 0) > 0
       OR COALESCE(OLD.wip_overhead_cost, 0) > 0
       OR COALESCE(OLD.wip_cleared_amount, 0) > 0
       OR LOWER(COALESCE(OLD.status, '')) IN ('completed', 'delivered')
       OR EXISTS (SELECT 1 FROM public.piece_rate_logs WHERE production_order_id IN (OLD.id, OLD.production_order_no) LIMIT 1)
       OR EXISTS (SELECT 1 FROM public.inventory_transactions WHERE reference_id IN (OLD.id, OLD.production_order_no) LIMIT 1) THEN
        RAISE EXCEPTION 'المخالفة المحاسبية (IAS 2 WIP Guard): محظور الحذف الفيزيائي لأمر التشغيل [%] لوجود تكاليف WIP أو حركات مخزنية أو حالة مكتملة.', OLD.production_order_no
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN OLD;
END;
$function$;

DROP TRIGGER IF EXISTS trg_guard_production_order_immutability ON public.production_orders;
CREATE TRIGGER trg_guard_production_order_immutability
    BEFORE DELETE ON public.production_orders
    FOR EACH ROW
    EXECUTE FUNCTION public.fn_guard_production_order_immutability();
