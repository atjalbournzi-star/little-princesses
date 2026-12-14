"""
services/pg/pg_tax_notes.py
Wave 20B (Z-04): Immutable ZATCA Credit & Debit Notes linked to Original Orders,
Double-Entry GL (ACC-104 / ACC-401 / ACC-204), Customer AR Balance Sync, and TLV QR.
"""

from datetime import datetime, timezone
from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, DEC_6, to_dec, resolve_base_currency
from .account_resolver import resolve_receivables_account, resolve_sales_revenue_account
from .journal_lines_helper import post_journal_entry_atomic
from .pg_sequences import get_next_sequence_number
from .pg_vat import normalize_vat_spec, resolve_output_vat_account
from .pg_audit import log_audit_event
from .zatca_tlv import encode_zatca_tlv

_CANCELLED = ("cancelled", "canceled", "draft", "ملغي", "ملغى")
_NOTE_TYPES = {
    "CREDIT": "CREDIT_NOTE", "CREDIT_NOTE": "CREDIT_NOTE", "CN": "CREDIT_NOTE",
    "DEBIT": "DEBIT_NOTE", "DEBIT_NOTE": "DEBIT_NOTE", "DN": "DEBIT_NOTE", "TDN": "DEBIT_NOTE",
}
_NUM_FIELDS = ("exchange_rate", "tax_rate", "subtotal", "tax_amount", "total_amount", "net_base", "tax_base", "base_amount")
_COMP_FIELDS = ("company_name", "phone", "address", "tax_number", "commercial_register", "vat_enabled")


def _serialize_note(row):
    d = dict(row)
    for k in _NUM_FIELDS:
        if d.get(k) is not None:
            d[k] = float(d[k])
    for k in ("note_date", "created_at"):
        if d.get(k) is not None:
            d[k] = str(d[k])
    return d


def _fetch_company_tax_info(cur):
    cur.execute("SELECT company_name, phone, address, tax_number, commercial_register, vat_enabled FROM public.company_profile WHERE id = 1 LIMIT 1;")
    row = cur.fetchone()
    if not row:
        return {"company_name": "Little Princesses", "phone": "", "address": "", "tax_number": "", "commercial_register": "", "vat_enabled": False}
    return {k: (bool(row[k]) if k == "vat_enabled" else (row[k] or "")) for k in _COMP_FIELDS}


def get_tax_notes(params=None):
    p = params or {}
    clauses, vals = ["1=1"], []
    if clean_str(p.get("order_id")):
        ref = clean_str(p.get("order_id"))
        clauses.append("(tn.original_order_id = %s OR tn.original_order_no = %s)")
        vals.extend([ref, ref])
    if clean_str(p.get("note_type")):
        nt = _NOTE_TYPES.get(clean_str(p.get("note_type")).upper())
        if nt:
            clauses.append("tn.note_type = %s")
            vals.append(nt)
    if clean_str(p.get("start_date")):
        clauses.append("tn.note_date >= %s::date")
        vals.append(clean_str(p.get("start_date")))
    if clean_str(p.get("end_date")):
        clauses.append("tn.note_date <= %s::date")
        vals.append(clean_str(p.get("end_date")))
    sql = (
        "SELECT tn.*, c.name AS customer_name, j.entry_no AS journal_entry_no "
        "FROM public.tax_notes tn "
        "LEFT JOIN public.customers c ON c.id = tn.customer_id "
        "LEFT JOIN public.journal_entries j ON j.id = tn.journal_entry_id "
        f"WHERE {' AND '.join(clauses)} ORDER BY tn.note_date DESC, tn.created_at DESC LIMIT 200;"
    )
    with get_db_cursor(commit=False) as cur:
        cur.execute(sql, tuple(vals))
        return [_serialize_note(r) for r in cur.fetchall()]


def get_tax_note_detail(note_ref):
    ref = clean_str(note_ref)
    if not ref:
        raise ValueError("معرّف الإشعار الضريبي مطلوب.")
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT tn.*, c.name AS customer_name, c.phone AS customer_phone, j.entry_no AS journal_entry_no "
            "FROM public.tax_notes tn LEFT JOIN public.customers c ON c.id = tn.customer_id "
            "LEFT JOIN public.journal_entries j ON j.id = tn.journal_entry_id "
            "WHERE tn.id = %s OR tn.note_no = %s LIMIT 1;",
            (ref, ref),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError(f"الإشعار الضريبي غير موجود: {ref}")
        return {"note": _serialize_note(row), "company": _fetch_company_tax_info(cur)}


def create_tax_note(payload, created_by=None):
    data = payload.get("data") if isinstance(payload, dict) and isinstance(payload.get("data"), dict) else (payload or {})
    order_ref = clean_str(data.get("original_order_id") or data.get("order_id") or data.get("order_no"))
    note_type = _NOTE_TYPES.get(clean_str(data.get("note_type") or data.get("type")).upper())
    reason = clean_str(data.get("reason"))
    note_date = clean_str(data.get("note_date") or data.get("date")) or today_str()
    actor = clean_str(created_by or data.get("created_by")) or None
    if not order_ref:
        raise ValueError("يجب تحديد رقم الفاتورة / الطلب الأصلي المرتبط بالإشعار.")
    if not note_type:
        raise ValueError("نوع الإشعار غير صالح (المقبول: CREDIT_NOTE أو DEBIT_NOTE).")
    if not reason:
        raise ValueError("سبب إصدار الإشعار الضريبي إلزامي وفق متطلبات ZATCA.")

    net_amt = to_dec(data.get("net_amount") if data.get("net_amount") not in (None, "") else data.get("subtotal"))
    if net_amt <= DEC_0:
        raise ValueError("المبلغ الصافي قبل الضريبة يجب أن يكون أكبر من صفر.")
    tax_cat, tax_rate = normalize_vat_spec(data.get("tax_category") or "STANDARD", data.get("tax_rate"))
    tax_amt = to_dec(net_amt * tax_rate) if tax_rate > DEC_0 else DEC_0
    total_amt = to_dec(net_amt + tax_amt)

    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT id, order_no, customer_id, currency, exchange_rate, total_amount, status "
            "FROM public.orders WHERE id = %s OR order_no = %s LIMIT 1 FOR UPDATE;",
            (order_ref, order_ref),
        )
        ord_row = cur.fetchone()
        if not ord_row:
            raise ValueError(f"الفاتورة / الطلب الأصلي غير موجود: {order_ref}")
        if clean_str(ord_row["status"]).lower() in _CANCELLED:
            raise ValueError(f"لا يمكن إصدار إشعار ضريبي لطلب ملغى أو مسودة ({ord_row['order_no']}).")
        cust_id = clean_str(ord_row["customer_id"])
        if not cust_id:
            raise ValueError("الطلب الأصلي غير مرتبط بعميل؛ لا يمكن الترحيل على ذمم العملاء (ACC-104).")

        if note_type == "CREDIT_NOTE":
            cur.execute(
                "SELECT COALESCE(SUM(total_amount), 0) AS credited FROM public.tax_notes "
                "WHERE original_order_id = %s AND note_type = 'CREDIT_NOTE' AND status = 'Posted';",
                (ord_row["id"],),
            )
            already, ord_tot = to_dec(cur.fetchone()["credited"]), to_dec(ord_row["total_amount"])
            if already + total_amt > ord_tot:
                avail = max(DEC_0, ord_tot - already)
                raise ValueError(f"قيمة الإشعار الدائن ({total_amt}) تتجاوز الرصيد القابل للاسترجاع للفاتورة {ord_row['order_no']} ({avail}).")

        base_curr = resolve_base_currency(cur)
        curr = clean_str(data.get("currency") or ord_row["currency"]) or base_curr
        raw_rate = data.get("exchange_rate") if data.get("exchange_rate") not in (None, "") else ord_row["exchange_rate"]
        ex_rate = Decimal("1.000000") if curr == base_curr else max(DEC_6, to_dec(raw_rate or 1, DEC_6))
        net_base, tax_base = to_dec(net_amt * ex_rate), to_dec(tax_amt * ex_rate)
        total_base = to_dec(net_base + tax_base)

        seq_key, seq_pfx = ("CN", "CN-") if note_type == "CREDIT_NOTE" else ("TDN", "TDN-")
        note_id, note_no = generate_id("TN"), get_next_sequence_number(cur, seq_key, fallback_prefix=seq_pfx)
        jv_id, jv_no = generate_id("JV"), get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
        ar_acc, rev_acc = resolve_receivables_account(cur), resolve_sales_revenue_account(cur)
        vat_acc = resolve_output_vat_account(cur, base_curr) if tax_amt > DEC_0 else None
        lbl = "إشعار دائن ضريبي" if note_type == "CREDIT_NOTE" else "إشعار مدين ضريبي"
        desc = f"{lbl} {note_no} مرتبط بالفاتورة {ord_row['order_no']}  {reason}"

        if note_type == "CREDIT_NOTE":
            lines = [(rev_acc, f"مدين - تخفيض إيرادات {note_no}", net_amt, DEC_0, net_base, DEC_0),
                     (ar_acc, f"دائن - تخفيض ذمة العميل {note_no}", DEC_0, total_amt, DEC_0, total_base)]
            if vat_acc:
                lines.append((vat_acc, f"مدين - عكس ضريبة مخرجات {note_no}", tax_amt, DEC_0, tax_base, DEC_0))
            dr_main, cr_main, ref_type, ar_delta = rev_acc, ar_acc, "TaxCreditNote", -total_base
        else:
            lines = [(ar_acc, f"مدين - زيادة ذمة العميل {note_no}", total_amt, DEC_0, total_base, DEC_0),
                     (rev_acc, f"دائن - إيراد إضافي {note_no}", DEC_0, net_amt, DEC_0, net_base)]
            if vat_acc:
                lines.append((vat_acc, f"دائن - ضريبة مخرجات إضافية {note_no}", DEC_0, tax_amt, DEC_0, tax_base))
            dr_main, cr_main, ref_type, ar_delta = ar_acc, rev_acc, "TaxDebitNote", total_base

        post_journal_entry_atomic(
            cur, entry_id=jv_id, entry_no=jv_no, entry_date=note_date, description=desc,
            debit_account_id=dr_main, credit_account_id=cr_main, amount=total_amt, total_amount=total_amt,
            base_amount=total_base, ref_type=ref_type, ref_id=note_id, currency=curr, exchange_rate=ex_rate,
            status="Posted", notes=reason, created_by=actor, lines=lines,
        )
        cur.execute("UPDATE public.customers SET current_balance = current_balance + %s WHERE id = %s;", (ar_delta, cust_id))

        comp = _fetch_company_tax_info(cur)
        issued_iso = f"{note_date}T{datetime.now(timezone.utc).strftime('%H:%M:%S')}Z"
        tlv_b64 = encode_zatca_tlv(comp["company_name"], comp["tax_number"], issued_iso, total_amt, tax_amt)
        cur.execute(
            "INSERT INTO public.tax_notes ("
            "id, note_no, note_type, original_order_id, original_order_no, customer_id, note_date, issued_at_iso, "
            "currency, exchange_rate, tax_category, tax_rate, subtotal, tax_amount, total_amount, net_base, tax_base, "
            "base_amount, reason, journal_entry_id, tlv_qr_base64, status, created_by"
            ") VALUES (%s,%s,%s,%s,%s,%s,%s::date,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'Posted',%s) RETURNING *;",
            (note_id, note_no, note_type, ord_row["id"], ord_row["order_no"], cust_id, note_date, issued_iso,
             curr, ex_rate, tax_cat, tax_rate, net_amt, tax_amt, total_amt, net_base, tax_base, total_base,
             reason, jv_id, tlv_b64, actor),
        )
        created = _serialize_note(cur.fetchone())
        created["journal_entry_no"] = jv_no
        log_audit_event("TAX_NOTE", note_id, "CREATE",
                        new_values={"note_no": note_no, "type": note_type, "order_no": ord_row["order_no"],
                                    "total_amount": float(total_amt), "tax_amount": float(tax_amt)}, cur=cur)
        return {"note": created, "company": comp}
