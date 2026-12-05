# tests/audit/sim/sim_ops.py
# Stateful Randomized Daily Operations (Purchases, POS, Vouchers, Expenses, Transfers, Adjustments, Advances)

from decimal import Decimal
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_purchase_return import return_purchase_items
from services.pg.pg_purchase_settlement import get_purchase_settlement_summary
from services.pg.pg_vouchers import add_voucher
from services.pg.pg_vouchers_reverse import reverse_voucher
from services.pg.pg_orders_write import add_order
from services.pg.pg_pos_return import return_pos_order_atomic
from services.pg.pg_pos_exchange import exchange_pos_size_atomic
from services.pg.pg_expenses import add_expense, approve_expense_atomic
from services.pg.pg_expenses_post import reverse_expense_atomic
from services.pg.pg_advances import add_advance
from services.pg.pg_warehouses import transfer_warehouse_stock
from services.pg.pg_inventory_adjust import adjust_inventory


def bump_stat(state, key):
    state["stats"]["valid_ok"] += 1
    state["stats"]["by_type"][key] = state["stats"]["by_type"].get(key, 0) + 1


def _avail_stock(inv_id, wh_id):
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COALESCE(quantity - COALESCE(reserved_qty, 0), 0) AS av FROM public.warehouse_stock WHERE inventory_id = %s AND warehouse_id = %s;", (inv_id, wh_id))
        r = cur.fetchone()
        return to_dec(r["av"]) if r else DEC_0


def get_pur_remaining(pur_id):
    with get_db_cursor(commit=False) as cur:
        s = get_purchase_settlement_summary(cur, pur_id) or {}
        for k, v in s.items():
            if ("rem" in k.lower() or "due" in k.lower()) and v is not None:
                return to_dec(v)
        return DEC_0


def _variant_stock(var_id):
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COALESCE(stock_qty, 0) AS q FROM public.product_variants WHERE id = %s;", (var_id,))
        r = cur.fetchone()
        return to_dec(r["q"]) if r else DEC_0


def run_valid_operation(state, dt, rng):
    fx = state["fx"]
    op = rng.choices(
        ["purchase", "sup_pay", "pur_ret", "pos_sale", "pos_ret", "pos_exch", "expense", "exp_rev", "treasury", "vch_rev", "transfer", "adjust", "advance"],
        weights=[20, 14, 6, 22, 5, 4, 12, 3, 8, 3, 8, 6, 4], k=1,
    )[0]

    if op == "purchase":
        sup, itm, wh = rng.choice(state["suppliers"]), rng.choice(state["items"]), rng.choice(state["warehouses"])
        qty, cost = Decimal(str(rng.randint(4, 15))), Decimal(str(rng.choice([250, 350, 500, 650, 800])))
        ship, is_credit = Decimal(str(rng.choice([0, 100, 200]))), (rng.random() < 0.65)
        pur = add_purchase({
            "supplier_name": sup["name"], "supplier_phone": sup["phone"], "invoice_date": dt,
            "currency": fx["base_curr"], "payment_method": "آجل" if is_credit else "نقد (كاش)",
            "shipping_cost": str(ship), "warehouse_id": wh["id"], "user_id": fx["user_id"],
            "items": [{"item_name": itm["name"], "unit": "متر", "qty": qty, "cost": cost}],
        })
        if is_credit:
            rec = {"id": pur["id"], "item_id": itm["id"], "item_name": itm["name"], "wh_id": wh["id"], "qty_rem": qty}
            state["credit_purchases"].append(rec)
            state["returnable_purchases"].append(rec)
        bump_stat(state, "purchase")
        return

    if op == "sup_pay" and state["credit_purchases"]:
        rec = rng.choice(state["credit_purchases"])
        rem = get_pur_remaining(rec["id"])
        if rem > Decimal("1.0000"):
            pay = rem if rng.random() < 0.45 else to_dec(rem * Decimal("0.5"))
            add_voucher({
                "voucher_type": "سند صرف", "amount": min(pay, rem), "currency": fx["base_curr"],
                "payment_method": "حوالة بنكية", "account_id": fx["bank_acc"],
                "invoice_id": rec["id"], "date": dt, "user_id": fx["user_id"], "notes": f"سداد مورد {rec['id']}",
            })
            if pay >= rem - Decimal("0.0100"):
                state["credit_purchases"].remove(rec)
            bump_stat(state, "supplier_payment")
            return
        state["credit_purchases"].remove(rec)

    if op == "pur_ret" and state["returnable_purchases"]:
        rec = rng.choice(state["returnable_purchases"])
        rem = get_pur_remaining(rec["id"])
        if min(rec["qty_rem"], _avail_stock(rec["item_id"], rec["wh_id"])) >= Decimal("1.0000") and rem > Decimal("1000.0000"):
            return_purchase_items({"purchase_id": rec["id"], "item_name": rec["item_name"], "qty": Decimal("1.0000"), "return_date": dt, "reason": "مرتجع تالف محاكاة"})
            rec["qty_rem"] = to_dec(rec["qty_rem"] - Decimal("1.0000"))
            if rec["qty_rem"] < Decimal("1.0000"):
                state["returnable_purchases"].remove(rec)
            bump_stat(state, "purchase_return")
            return

    if op == "pos_sale":
        v = rng.choice(state["variants"])
        if _variant_stock(v["id"]) >= Decimal("2.0000"):
            base_p = to_dec(v.get("selling_price") or 8500)
            disc = Decimal(str(rng.choice([0, 250, 500])))
            gift_wrap = rng.random() < 0.25
            gift_fee = Decimal("200.0000") if gift_wrap else DEC_0
            net_p = to_dec(base_p - disc + gift_fee)
            payload = {
                "is_pos": True, "order_date": dt, "user_id": fx["user_id"],
                "discount": disc, "gift_wrap": gift_wrap, "gift_wrap_fee": gift_fee,
                "items": [{"variant_id": v["id"], "quantity": 1, "unit_price": base_p}],
            }
            if rng.random() < 0.4:
                cash_p = to_dec(net_p * Decimal("0.5"))
                payload["split_payment_details"] = {"cash_amount": cash_p, "bank_amount": to_dec(net_p - cash_p), "bank_account_id": fx["bank_acc"]}
            else:
                payload["payment_method"] = "نقد (كاش)"
            sale = add_order(payload)
            state["pos_sales"].append({"id": sale["id"], "variant_id": v["id"]})
            bump_stat(state, "pos_sale")
            return

    if op == "pos_ret" and state["pos_sales"]:
        srec = state["pos_sales"].pop(rng.randrange(len(state["pos_sales"])))
        return_pos_order_atomic(srec["id"], {"reason": "مرتجع POS محاكاة", "return_date": dt, "user_id": fx["user_id"]})
        bump_stat(state, "pos_return")
        return

    if op == "pos_exch" and state["pos_sales"]:
        srec = state["pos_sales"].pop(rng.randrange(len(state["pos_sales"])))
        others = [v for v in state["variants"] if v["id"] != srec["variant_id"] and _variant_stock(v["id"]) >= Decimal("2.0000")]
        if others:
            nv = rng.choice(others)
            exchange_pos_size_atomic({"order_id": srec["id"], "old_variant_id": srec["variant_id"], "new_variant_id": nv["id"], "quantity": 1, "payment_method": "نقد (كاش)", "exchange_date": dt, "user_id": fx["user_id"]})
            bump_stat(state, "pos_exchange")
            return

    if op == "expense":
        sub, disc = Decimal(str(rng.choice([1500, 2500, 3200, 4500]))), Decimal(str(rng.choice([0, 100, 250])))
        tax = to_dec((sub - disc) * Decimal("0.05"))
        exp = add_expense({
            "category": rng.choice(["كهرباء ومياه", "إيجار الورشة", "صيانة وتسويق"]),
            "subtotal_amount": sub, "discount_amount": disc, "tax_amount": tax, "currency": fx["base_curr"], "date": dt,
            "status": "draft", "source_account_id": rng.choice([fx["cash_acc"], fx["bank_acc"]]), "user_id": fx["user_id"], "notes": f"مصروف محاكاة {dt}",
        })
        approve_expense_atomic({"id": exp["id"], "user_id": state["approver_id"]})
        state["posted_expenses"].append(exp["id"])
        bump_stat(state, "expense")
        return

    if op == "exp_rev" and state["posted_expenses"]:
        eid = state["posted_expenses"].pop(rng.randrange(len(state["posted_expenses"])))
        reverse_expense_atomic({"id": eid, "reason": "تصحيح مصروف محاكاة", "reversal_date": dt, "user_id": fx["user_id"]})
        bump_stat(state, "expense_reverse")
        return

    if op == "vch_rev" and state["treasury_vouchers"]:
        vid = state["treasury_vouchers"].pop(rng.randrange(len(state["treasury_vouchers"])))
        reverse_voucher({"id": vid, "reason": "عكس تحويل خزينة محاكاة", "reversal_date": dt, "user_id": fx["user_id"]})
        bump_stat(state, "voucher_reverse")
        return

    if op == "transfer":
        itm = rng.choice(state["items"])
        w_src, w_dst = rng.sample(state["warehouses"], 2)
        if _avail_stock(itm["id"], w_src["id"]) >= Decimal("3.0000"):
            transfer_warehouse_stock({"inventory_id": itm["id"], "from_warehouse_id": w_src["id"], "to_warehouse_id": w_dst["id"], "quantity": Decimal("2.0000"), "transfer_date": dt, "notes": "مناقلة محاكاة", "user_id": fx["user_id"]})
            bump_stat(state, "wh_transfer")
            return

    if op == "adjust":
        itm, wh = rng.choice(state["items"]), rng.choice(state["warehouses"])
        mode = "wastage" if _avail_stock(itm["id"], wh["id"]) >= Decimal("2.0000") and rng.random() < 0.5 else "gain"
        adjust_inventory({"item_id": itm["id"], "warehouse_id": wh["id"], "adj_type": mode, "variance_qty": Decimal("1.0000"), "date": dt, "reason": f"تسوية جردية ({mode})", "user_id": fx["user_id"]})
        bump_stat(state, f"inv_{mode}")
        return

    if op == "advance":
        emp, amt = rng.choice(state["employees"]), Decimal(str(rng.choice([1000, 1500, 2000])))
        add_advance({"emp_id": emp["id"], "emp_name": emp["name"], "amount": amt, "currency": fx["base_curr"], "account_id": fx["cash_acc"], "advance_date": dt, "month": dt[:7]})
        state["emp_adv_open"][emp["id"]] = to_dec(state["emp_adv_open"][emp["id"]] + amt)
        bump_stat(state, "emp_advance")
        return

    amt = Decimal(str(rng.choice([2500, 5000, 7500])))
    vch = add_voucher({"voucher_type": "سند قبض", "amount": amt, "currency": fx["base_curr"], "date": dt, "account_id": fx["cash_acc"], "target_account_id": fx["bank_acc"], "party_name": "تغذية خزينة محاكاة", "user_id": fx["user_id"]})
    state["treasury_vouchers"].append(vch["id"])
    bump_stat(state, "treasury_transfer")
