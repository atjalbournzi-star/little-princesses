# services/pg/pg_payment_allocations.py
# Multi-Invoice Payment Allocation Engine (Manual & FIFO, Deadlock-Safe ASC Lock, Reversal Release)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id
from .decimal_math import DEC_0, DEC_4, DEC_6, to_dec, resolve_base_currency
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_alloc_queries import (
    INACTIVE_STATUSES, classify_voucher_type, build_order_open_info,
    select_fifo_candidate_ids, list_payment_allocations_query, update_order_payment_progress,
)
from .pg_purchase_settlement import get_purchase_settlement_summary, sync_purchase_payment_status


def _lock_invoices_asc(cur, inv_type, inv_ids, party_id, base_curr):
    sorted_ids = sorted(set(inv_ids))
    if not sorted_ids:
        return {}
    if inv_type == "order":
        cur.execute(
            "SELECT id, customer_id, currency, exchange_rate, total_amount, paid_amount, status "
            "FROM public.orders WHERE id = ANY(%s) ORDER BY id ASC FOR UPDATE;",
            (sorted_ids,),
        )
        out = {}
        for r in (cur.fetchall() or []):
            if clean_str(r.get("status")).lower() in INACTIVE_STATUSES:
                raise ValueError(f"لا يمكن التخصيص على طلب ملغى ({r['id']})")
            if party_id and r.get("customer_id") != party_id:
                raise ValueError(f"تعارض الطرف: الطلب ({r['id']}) لا يتبع نفس عميل السند")
            out[r["id"]] = build_order_open_info(r, base_curr)
        return out

    cur.execute(
        "SELECT id, supplier_id, receipt_status FROM public.purchases WHERE id = ANY(%s) ORDER BY id ASC FOR UPDATE;",
        (sorted_ids,),
    )
    out = {}
    for r in (cur.fetchall() or []):
        if clean_str(r.get("receipt_status")).lower() in INACTIVE_STATUSES:
            raise ValueError(f"لا يمكن التخصيص على فاتورة مشتريات ملغاة ({r['id']})")
        if party_id and r.get("supplier_id") != party_id:
            raise ValueError(f"تعارض الطرف: فاتورة المشتريات ({r['id']}) لا تتبع نفس مورد السند")
        s = get_purchase_settlement_summary(cur, r["id"])
        out[r["id"]] = {
            "id": r["id"], "party_id": r.get("supplier_id"), "currency": s["currency"],
            "rate": s["exchange_rate"], "total_orig": s["net_payable_orig"], "paid_orig": s["paid_orig"],
            "rem_orig": s["remaining_orig"], "rem_base": s["remaining_yer"],
        }
    return out


def _apply_single_allocation(cur, pay, inv_type, inv_info, alloc_orig, alloc_base, notes, uid):
    if alloc_orig <= DEC_0 or alloc_base <= DEC_0:
        raise ValueError("مبلغ التخصيص يجب أن يكون أكبر من الصفر")
    if alloc_orig > to_dec(inv_info["rem_orig"] + DEC_4) or alloc_base > to_dec(inv_info["rem_base"] + DEC_4):
        raise ValueError(
            f"مخالفة Over-Allocation: المبلغ ({alloc_orig}) يتجاوز المتبقي على الفاتورة {inv_info['id']} ({inv_info['rem_orig']})"
        )
    alloc_id = generate_id("ALLOC")
    cur.execute(
        "INSERT INTO public.payment_allocations "
        "(id, payment_id, invoice_type, invoice_id, allocated_amount, allocated_base_amount, notes, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
        "ON CONFLICT (tenant_id, payment_id, invoice_type, invoice_id) DO UPDATE SET "
        "allocated_amount = payment_allocations.allocated_amount + EXCLUDED.allocated_amount, "
        "allocated_base_amount = payment_allocations.allocated_base_amount + EXCLUDED.allocated_base_amount, "
        "notes = COALESCE(NULLIF(EXCLUDED.notes, ''), payment_allocations.notes) "
        "RETURNING id, payment_id, invoice_type, invoice_id, allocated_amount, allocated_base_amount;",
        (alloc_id, pay["id"], inv_type, inv_info["id"], alloc_orig, alloc_base, notes, uid),
    )
    saved = dict(cur.fetchone())
    if inv_type == "order":
        new_st = update_order_payment_progress(cur, inv_info["id"], to_dec(inv_info["paid_orig"] + alloc_orig), inv_info["total_orig"])
    else:
        new_st = sync_purchase_payment_status(cur, inv_info["id"])
    saved["payment_status"] = new_st
    return saved


def _build_allocation_plan(cur, mode, data, inv_type, party_id, avail_orig, avail_base, pay_rate, base_curr):
    if mode == "fifo":
        cand_ids = select_fifo_candidate_ids(cur, inv_type, party_id)
        locked = _lock_invoices_asc(cur, inv_type, cand_ids, party_id, base_curr)
        plan, rem_p, rem_b = [], avail_orig, avail_base
        for iid in cand_ids:
            if rem_p <= DEC_0:
                break
            info = locked[iid]
            if info["rem_orig"] <= DEC_0:
                continue
            take_o = min(rem_p, info["rem_orig"])
            take_b = min(rem_b, to_dec(take_o * pay_rate), info["rem_base"])
            plan.append((iid, take_o, take_b))
            rem_p, rem_b = to_dec(rem_p - take_o), to_dec(rem_b - take_b)
        return locked, plan

    raw_items = data.get("allocations") or []
    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("قائمة التخصيصات (allocations) مطلوبة في الوضع اليدوي")
    req_ids = [clean_str(x.get("invoice_id") or x.get("order_id") or x.get("purchase_id")) for x in raw_items]
    if any(not x for x in req_ids):
        raise ValueError("كل بند تخصيص يجب أن يحتوي على invoice_id صالح")
    locked = _lock_invoices_asc(cur, inv_type, req_ids, party_id, base_curr)
    if len(locked) != len(set(req_ids)):
        missing = sorted(set(req_ids) - set(locked.keys()))
        raise ValueError(f"فواتير غير موجودة للتخصيص: {', '.join(missing)}")
    plan, tot_o, tot_b = [], DEC_0, DEC_0
    for item, iid in zip(raw_items, req_ids):
        ao = to_dec(item.get("allocated_amount") or item.get("amount"))
        ab = to_dec(item.get("allocated_base_amount")) if item.get("allocated_base_amount") is not None else to_dec(ao * pay_rate)
        tot_o, tot_b = to_dec(tot_o + ao), to_dec(tot_b + ab)
        plan.append((iid, ao, ab))
    if tot_o > to_dec(avail_orig + DEC_4) or tot_b > to_dec(avail_base + DEC_4):
        raise ValueError(f"مخالفة Over-Allocation: مجموع التخصيصات ({tot_o}) يتجاوز المتاح في السند ({avail_orig})")
    return locked, plan


def allocate_payment(payload, actor=None, cur=None):
    """Allocates one Receipt/Payment voucher across multiple invoices (manual or FIFO) with deadlock-safe locking."""
    data = (payload or {}).get("data") or (payload or {})
    pay_ref = clean_str(data.get("payment_id") or data.get("voucher_id") or data.get("payment_no"))
    if not pay_ref:
        raise ValueError("معرف السند (payment_id) مطلوب للتخصيص")
    mode = clean_str(data.get("mode") or ("fifo" if not data.get("allocations") else "manual")).lower()
    notes = clean_str(data.get("notes") or "")

    def _run(c):
        base_curr = resolve_base_currency(c)
        uid = resolve_active_user_id(c, clean_str(actor or data.get("user_id") or ""))
        c.execute("SELECT * FROM public.payments WHERE id = %s OR payment_no = %s LIMIT 1 FOR UPDATE;", (pay_ref, pay_ref))
        pay = c.fetchone()
        if not pay:
            raise ValueError(f"السند ({pay_ref}) غير موجود")
        if clean_str(pay.get("status")).lower() in INACTIVE_STATUSES:
            raise ValueError(f"لا يمكن تخصيص سند ملغى أو معكوس ({pay.get('payment_no') or pay['id']})")

        inv_type = classify_voucher_type(pay.get("payment_type"))
        party_id = pay.get("customer_id") if inv_type == "order" else pay.get("supplier_id")
        pay_rate = to_dec(pay.get("exchange_rate") or 1, DEC_6)
        pay_rate = pay_rate if pay_rate > DEC_0 else Decimal("1.000000")
        c.execute(
            "SELECT COALESCE(SUM(allocated_amount), 0) AS a_amt, COALESCE(SUM(allocated_base_amount), 0) AS a_base "
            "FROM public.payment_allocations WHERE payment_id = %s;",
            (pay["id"],),
        )
        ex = c.fetchone() or {}
        avail_o = max(DEC_0, to_dec(to_dec(pay.get("amount")) - to_dec(ex.get("a_amt"))))
        avail_b = max(DEC_0, to_dec(to_dec(pay.get("base_amount")) - to_dec(ex.get("a_base"))))
        if avail_o <= DEC_0 or avail_b <= DEC_0:
            raise ValueError("السند مخصص بالكامل ولا يوجد رصيد متاح للتخصيص")

        locked, plan = _build_allocation_plan(c, mode, data, inv_type, party_id, avail_o, avail_b, pay_rate, base_curr)
        results = [_apply_single_allocation(c, pay, inv_type, locked[iid], ao, ab, notes, uid) for iid, ao, ab in plan]
        log_audit_event(
            entity_type="payment_allocations", entity_id=pay["id"], action="INSERT",
            new_values={"payment_id": pay["id"], "mode": mode, "count": len(results)},
            user_id=uid, document_no=pay.get("payment_no") or pay["id"],
            details=f"تخصيص السند {pay.get('payment_no') or pay['id']} على {len(results)} فاتورة ({mode})", cur=c,
        )
        return {
            "payment_id": pay["id"], "invoice_type": inv_type, "mode": mode,
            "allocations": [{**r, "allocated_amount": float(to_dec(r["allocated_amount"])), "allocated_base_amount": float(to_dec(r["allocated_base_amount"]))} for r in results],
            "allocated_count": len(results),
        }

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=True) as c:
        return _run(c)


def release_allocations_for_payment(cur, payment_id):
    """Atomically deletes allocations for a reversed payment and recomputes affected invoice statuses."""
    cur.execute(
        "SELECT id, invoice_type, invoice_id, allocated_amount FROM public.payment_allocations "
        "WHERE payment_id = %s ORDER BY invoice_type ASC, invoice_id ASC FOR UPDATE;",
        (payment_id,),
    )
    rows = cur.fetchall() or []
    if not rows:
        return 0
    cur.execute("DELETE FROM public.payment_allocations WHERE payment_id = %s;", (payment_id,))
    ord_deltas, pur_ids = {}, []
    for r in rows:
        if r["invoice_type"] == "order":
            ord_deltas[r["invoice_id"]] = to_dec(ord_deltas.get(r["invoice_id"], DEC_0) + to_dec(r["allocated_amount"]))
        else:
            pur_ids.append(r["invoice_id"])
    for oid in sorted(ord_deltas.keys()):
        cur.execute("SELECT id, total_amount, paid_amount FROM public.orders WHERE id = %s LIMIT 1 FOR UPDATE;", (oid,))
        o = cur.fetchone()
        if o:
            update_order_payment_progress(cur, oid, to_dec(to_dec(o["paid_amount"]) - ord_deltas[oid]), o["total_amount"])
    for pid in sorted(set(pur_ids)):
        cur.execute("SELECT id FROM public.purchases WHERE id = %s LIMIT 1 FOR UPDATE;", (pid,))
        if cur.fetchone():
            sync_purchase_payment_status(cur, pid)
    return len(rows)


def list_payment_allocations(params=None, cur=None):
    return list_payment_allocations_query(params=params, cur=cur)
