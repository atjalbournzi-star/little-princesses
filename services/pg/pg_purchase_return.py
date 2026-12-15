# services/pg/pg_purchase_return.py
# Partial Purchase Return / Debit Note with Exact Landed-Cost Decimal Reversal & Subledger Sync

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .domain_predicates import is_cancelled_receipt
from .coa_guards import find_active_postable_account
from .decimal_math import DEC_0, DEC_6, to_dec, resolve_base_currency
from .account_resolver import resolve_payables_account, resolve_inventory_account, resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_purchase_settlement import sync_purchase_payment_status, get_purchase_settlement_summary
from .pg_audit import log_audit_event, resolve_active_user_id
from services.security import assert_period_open


def _parse_return_items(data):
    raw_items = data.get("items")
    if isinstance(raw_items, list) and len(raw_items) > 0:
        parsed = []
        for it in raw_items:
            qty = to_dec(it.get("qty") or it.get("quantity") or 0)
            if qty <= DEC_0:
                raise ValueError("كمية المرتجع يجب أن تكون أكبر من الصفر")
            parsed.append({
                "purchase_item_id": clean_str(it.get("purchase_item_id") or it.get("id") or ""),
                "inventory_id": clean_str(it.get("inventory_id") or ""),
                "item_name": clean_str(it.get("item_name") or it.get("name") or ""),
                "qty": qty,
            })
        return parsed
    qty = to_dec(data.get("qty") or data.get("quantity") or 0)
    if qty <= DEC_0:
        raise ValueError("يرجى تحديد صنف واحد على الأقل بكمية مرتجع أكبر من الصفر")
    return [{
        "purchase_item_id": clean_str(data.get("purchase_item_id") or ""),
        "inventory_id": clean_str(data.get("inventory_id") or ""),
        "item_name": clean_str(data.get("item_name") or data.get("name") or ""),
        "qty": qty,
    }]


def _resolve_return_variance_account(cur, base_curr):
    acc_id = find_active_postable_account(
        cur, "account_code LIKE '5%%' OR account_type IN ('تكلفة المبيعات', 'مصروفات', 'COGS', 'Expenses')",
        "CASE WHEN account_category = 'COGS' OR account_code LIKE '501%%' THEN 0 ELSE 1 END, account_code ASC",
        error_msg="لا يوجد حساب فروقات تكلفة/مبيعات فعال في دليل الحسابات",
    )
    return resolve_leaf_account(cur, acc_id, base_curr)


def return_purchase_items(payload):
    """Issues a Debit Note / Partial Purchase Return at exact landed cost (IFRS compliant)."""
    data = payload.get("data") or payload
    p_ref = clean_str(data.get("purchase_id") or data.get("invoice_id") or data.get("invoice_no") or data.get("id") or "")
    if not p_ref:
        raise ValueError("معرف فاتورة المشتريات مطلوب لإصدار مرتجع مشتريات")
    req_items = _parse_return_items(data)
    ret_date = clean_str(data.get("return_date") or data.get("date")) or today_str()
    reason = clean_str(data.get("reason") or data.get("notes") or "مرتجع مشتريات / إشعار دائن")
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, ret_date)
        resolved_user = resolve_active_user_id(cur, raw_uid)
        base_curr = resolve_base_currency(cur)

        cur.execute("SELECT * FROM public.purchases WHERE id = %s OR invoice_no = %s LIMIT 1 FOR UPDATE;", (p_ref, p_ref))
        pur = cur.fetchone()
        if not pur:
            raise ValueError(f"فاتورة المشتريات ({p_ref}) غير موجودة")
        if is_cancelled_receipt(pur):
            raise ValueError(f"لا يمكن عمل مرتجع لفاتورة ملغاة ({pur['invoice_no']})")

        pur_id, inv_no = pur["id"], pur["invoice_no"]
        wh_id = pur.get("warehouse_id")
        supp_id = pur.get("supplier_id")
        supp_name = pur.get("supplier_name") or ""
        curr = clean_str(pur.get("currency") or base_curr)
        rate = to_dec(pur.get("exchange_rate") or 1, DEC_6) or Decimal("1.000000")

        cur.execute("SELECT account_id FROM public.warehouses WHERE id = %s LIMIT 1;", (wh_id,))
        wh_row = cur.fetchone()
        inv_acc = resolve_leaf_account(cur, (wh_row.get("account_id") if wh_row else None) or resolve_inventory_account(cur, wh_id), base_curr)
        ap_acc = resolve_leaf_account(cur, resolve_payables_account(cur), base_curr)

        cur.execute("SELECT * FROM public.purchase_items WHERE purchase_id = %s ORDER BY id ASC;", (pur_id,))
        pur_items = [dict(r) for r in cur.fetchall()]
        if not pur_items:
            raise ValueError(f"لا توجد بنود مسجلة لفاتورة المشتريات ({inv_no})")

        ret_no = get_next_sequence_number(cur, "PR", fallback_prefix="DN-")
        total_ret_yer, total_inv_credit_yer = DEC_0, DEC_0
        returned_lines = []

        matched_reqs = []
        for req in req_items:
            matched = next((pi for pi in pur_items if (req["purchase_item_id"] and pi["id"] == req["purchase_item_id"]) or (req["inventory_id"] and pi["inventory_id"] == req["inventory_id"]) or (req["item_name"] and pi["item_name"] == req["item_name"])), None)
            if not matched:
                raise ValueError(f"الصنف المطلوب إرجاعه غير موجود ضمن بنود الفاتورة ({inv_no})")
            matched_reqs.append((req, matched))
        matched_reqs.sort(key=lambda pair: str(pair[1].get("inventory_id") or ""))
        for req, matched in matched_reqs:

            inv_id = matched["inventory_id"]
            orig_qty = to_dec(matched["quantity"])
            ret_qty = req["qty"]

            cur.execute(
                "SELECT COALESCE(SUM(ABS(quantity)), 0) AS q FROM public.inventory_transactions "
                "WHERE reference_id = %s AND inventory_id = %s AND transaction_type = 'PURCHASE_RETURN';",
                (pur_id, inv_id),
            )
            already_ret = to_dec((cur.fetchone() or {}).get("q"))
            max_returnable = to_dec(orig_qty - already_ret)
            if ret_qty > max_returnable:
                raise ValueError(
                    f"كمية المرتجع ({ret_qty}) للصنف [{matched['item_name']}] تتجاوز الكمية القابلة للإرجاع ({max_returnable})"
                )

            cur.execute(
                "SELECT quantity, unit_cost, total_cost FROM public.inventory_transactions "
                "WHERE reference_id = %s AND inventory_id = %s AND transaction_type = 'PURCHASE_IN' "
                "ORDER BY created_at DESC LIMIT 1;",
                (pur_id, inv_id),
            )
            in_tx = cur.fetchone()
            landed_unit_yer = to_dec(in_tx["unit_cost"]) if in_tx else to_dec(to_dec(matched["unit_price"]) * rate)
            line_ret_yer = to_dec(ret_qty * landed_unit_yer)

            cur.execute("SELECT quantity, unit_cost FROM public.inventory WHERE id = %s FOR UPDATE;", (inv_id,))
            inv_row = cur.fetchone()
            cur.execute("SELECT quantity FROM public.warehouse_stock WHERE warehouse_id = %s AND inventory_id = %s FOR UPDATE;", (wh_id, inv_id))
            ws_row = cur.fetchone()
            avail_inv = to_dec((inv_row or {}).get("quantity"))
            avail_ws = to_dec((ws_row or {}).get("quantity"))
            if ret_qty > avail_inv or ret_qty > avail_ws:
                raise ValueError(f"الرصيد المخزني المتاح للصنف [{matched['item_name']}] ({min(avail_inv, avail_ws)}) أقل من كمية المرتجع ({ret_qty})")

            cur_wac = to_dec((inv_row or {}).get("unit_cost"))
            old_val_yer, new_inv_qty = to_dec(avail_inv * cur_wac), to_dec(avail_inv - ret_qty)
            if new_inv_qty > DEC_0 and old_val_yer >= line_ret_yer:
                inv_credit_yer, new_wac = line_ret_yer, to_dec((old_val_yer - line_ret_yer) / new_inv_qty)
            elif new_inv_qty <= DEC_0:
                inv_credit_yer, new_wac = old_val_yer, cur_wac
            else:
                inv_credit_yer, new_wac = to_dec(ret_qty * cur_wac), cur_wac

            cur.execute(
                "UPDATE public.inventory SET quantity = %s, unit_cost = %s, "
                "status = CASE WHEN %s <= 0 THEN 'OutOfStock' ELSE status END, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
                (new_inv_qty, new_wac, new_inv_qty, inv_id),
            )
            cur.execute(
                "UPDATE public.warehouse_stock SET quantity = quantity - %s, updated_at = CURRENT_TIMESTAMP "
                "WHERE warehouse_id = %s AND inventory_id = %s;",
                (ret_qty, wh_id, inv_id),
            )
            cur.execute(
                "INSERT INTO public.inventory_transactions "
                "(id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, notes, created_by) "
                "VALUES (%s, %s, %s, 'PURCHASE_RETURN', %s, %s, 'purchase_returns', %s, %s, %s);",
                (generate_id("ITXN"), inv_id, wh_id, -ret_qty, landed_unit_yer, pur_id, f"إشعار دائن {ret_no} لفاتورة {inv_no}: {reason}", resolved_user),
            )
            total_ret_yer = to_dec(total_ret_yer + line_ret_yer)
            total_inv_credit_yer = to_dec(total_inv_credit_yer + inv_credit_yer)
            returned_lines.append({
                "inventory_id": inv_id, "item_name": matched["item_name"],
                "returned_qty": float(ret_qty), "landed_unit_cost_yer": float(landed_unit_yer),
                "returned_total_yer": float(line_ret_yer),
            })

        total_ret_orig = to_dec(total_ret_yer / rate) if rate > DEC_0 else total_ret_yer
        inv_cr_orig = to_dec(total_inv_credit_yer / rate) if rate > DEC_0 else total_inv_credit_yer
        var_yer, var_orig = to_dec(total_ret_yer - total_inv_credit_yer), to_dec(total_ret_orig - inv_cr_orig)
        jv_id, jv_no = generate_id("JV"), get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
        desc = f"إشعار دائن / مرتجع مشتريات {ret_no} للفاتورة {inv_no} - {supp_name}"
        jv_tot_orig, jv_tot_yer = max(total_ret_orig, inv_cr_orig), max(total_ret_yer, total_inv_credit_yer)
        cur.execute(
            "INSERT INTO public.journal_entries "
            "(id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Purchase_Return', %s, %s, %s, 'Posted', %s, %s);",
            (jv_id, jv_no, ret_date, desc, ap_acc, inv_acc, jv_tot_orig, jv_tot_orig, jv_tot_yer, ret_no, curr, rate, f"{inv_no} | {reason}", resolved_user),
        )
        j_lines = [(ap_acc, f"تخفيض ذمة المورد ({supp_name}) - مرتجع {ret_no}", total_ret_orig, DEC_0, total_ret_yer, DEC_0)]
        if total_inv_credit_yer > DEC_0:
            j_lines.append((inv_acc, f"رد مخزون خامات - مرتجع {ret_no} لفاتورة {inv_no}", DEC_0, inv_cr_orig, DEC_0, total_inv_credit_yer))
        if var_yer != DEC_0:
            v_acc = _resolve_return_variance_account(cur, base_curr)
            j_lines.append((v_acc, f"فرق تكلفة مرتجع مشتريات {ret_no}", DEC_0 if var_yer > DEC_0 else abs(var_orig), var_orig if var_yer > DEC_0 else DEC_0, DEC_0 if var_yer > DEC_0 else abs(var_yer), var_yer if var_yer > DEC_0 else DEC_0))
        insert_sorted_journal_lines(cur, jv_id, j_lines)

        if supp_id:
            cur.execute("UPDATE public.suppliers SET current_balance = current_balance - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (total_ret_yer, supp_id))

        new_pay_status = sync_purchase_payment_status(cur, pur_id)
        settlement = get_purchase_settlement_summary(cur, pur_id)
        refresh_chart_balances_atomic(cur)
        log_audit_event(
            "purchase_returns", ret_no, "INSERT",
            new_values={"purchase_id": pur_id, "invoice_no": inv_no, "returned_yer": str(total_ret_yer), "jv_no": jv_no},
            user_id=resolved_user, document_no=ret_no, details=desc, cur=cur,
        )
        return {
            "success": True, "return_no": ret_no, "journal_entry_no": jv_no,
            "purchase_id": pur_id, "invoice_no": inv_no,
            "returned_total_yer": float(total_ret_yer), "payment_status": new_pay_status,
            "remaining_yer": float(settlement["remaining_yer"]), "items": returned_lines,
        }
