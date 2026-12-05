-- migrations/014_internal_controls_audit_and_boundaries.sql
-- Phase 6: Audit Trail Immutability Trigger & Strict Numeric Boundary CHECK Constraints

CREATE OR REPLACE FUNCTION public.fn_guard_audit_logs_immutability()
RETURNS trigger LANGUAGE plpgsql AS $fn$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        RAISE EXCEPTION 'المخالفة الرقابية (Audit Immutability): محظور نهائياً تعديل أي سجل في سجل التدقيق (audit_logs) رقم [%].', OLD.id
            USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    IF TG_OP = 'DELETE' THEN
        IF COALESCE(current_setting('app.allow_audit_test_cleanup', true), '') = 'on' THEN
            RETURN OLD;
        END IF;
        RAISE EXCEPTION 'المخالفة الرقابية (Audit Immutability): محظور نهائياً حذف أي سجل من سجل التدقيق (audit_logs) رقم [%].', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NULL;
END;
$fn$;

DROP TRIGGER IF EXISTS trg_guard_audit_logs_immutability ON public.audit_logs;
CREATE TRIGGER trg_guard_audit_logs_immutability
    BEFORE UPDATE OR DELETE ON public.audit_logs
    FOR EACH ROW EXECUTE FUNCTION public.fn_guard_audit_logs_immutability();

ALTER TABLE public.purchases DROP CONSTRAINT IF EXISTS chk_purchases_amounts_valid;
ALTER TABLE public.purchases ADD CONSTRAINT chk_purchases_amounts_valid CHECK (
    COALESCE(quantity, 0) >= 0
    AND COALESCE(unit_price, 0) >= 0
    AND COALESCE(original_amount, 0) >= 0
    AND COALESCE(discount, 0) >= 0
    AND COALESCE(shipping_cost, 0) >= 0
    AND COALESCE(transfer_fee, 0) >= 0
    AND COALESCE(amount_yer, 0) >= 0
    AND COALESCE(grand_total_yer, 0) >= 0
    AND COALESCE(exchange_rate, 1) > 0
);

ALTER TABLE public.purchase_items DROP CONSTRAINT IF EXISTS chk_purchase_items_valid;
ALTER TABLE public.purchase_items ADD CONSTRAINT chk_purchase_items_valid CHECK (
    quantity > 0 AND unit_price >= 0 AND total_price >= 0
);

ALTER TABLE public.orders DROP CONSTRAINT IF EXISTS chk_orders_amounts_valid;
ALTER TABLE public.orders ADD CONSTRAINT chk_orders_amounts_valid CHECK (
    COALESCE(quantity, 0) >= 0
    AND COALESCE(subtotal, 0) >= 0
    AND COALESCE(discount, 0) >= 0
    AND COALESCE(tax, 0) >= 0
    AND COALESCE(total_amount, 0) >= 0
    AND COALESCE(paid_amount, 0) >= 0
    AND COALESCE(base_amount, 0) >= 0
    AND COALESCE(exchange_rate, 1) > 0
);

ALTER TABLE public.order_items DROP CONSTRAINT IF EXISTS chk_order_items_valid;
ALTER TABLE public.order_items ADD CONSTRAINT chk_order_items_valid CHECK (
    quantity > 0
    AND COALESCE(unit_price, 0) >= 0
    AND COALESCE(total_price, 0) >= 0
    AND COALESCE(cost_price, 0) >= 0
);

ALTER TABLE public.expenses DROP CONSTRAINT IF EXISTS chk_expenses_amounts_valid;
ALTER TABLE public.expenses ADD CONSTRAINT chk_expenses_amounts_valid CHECK (
    amount >= 0
    AND COALESCE(base_amount, 0) >= 0
    AND COALESCE(subtotal_amount, 0) >= 0
    AND COALESCE(discount_amount, 0) >= 0
    AND COALESCE(tax_amount, 0) >= 0
    AND COALESCE(net_amount, 0) >= 0
    AND COALESCE(exchange_rate, 1) > 0
);

ALTER TABLE public.expense_transactions DROP CONSTRAINT IF EXISTS chk_expense_tx_amounts_valid;
ALTER TABLE public.expense_transactions ADD CONSTRAINT chk_expense_tx_amounts_valid CHECK (
    amount >= 0
    AND COALESCE(base_amount, 0) >= 0
    AND COALESCE(subtotal_amount, 0) >= 0
    AND COALESCE(discount_amount, 0) >= 0
    AND COALESCE(tax_amount, 0) >= 0
    AND COALESCE(net_amount, 0) >= 0
    AND COALESCE(exchange_rate, 1) > 0
);
