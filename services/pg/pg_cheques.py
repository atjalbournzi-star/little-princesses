# services/pg/pg_cheques.py
# Cheques Lifecycle Engine (Received -> Deposited -> Cleared / Bounced) with Balanced IFRS Journal Entries

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, DEC_6, to_dec, resolve_base_currency
from .account_resolver import (
    resolve_exchange_rate, resolve_leaf_account, resolve_account_id,
    resolve_receivables_account, resolve_bank_account_by_currency, normalize_currency_code,
)
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_audit import log_audit_event, resolve_active_user_id
from services.security import assert_period_open


def _resolve_chq_account(cur, code, category):
    cur.execute(
        "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
        "AND (account_code = %s OR account_category = %s) "
        "ORDER BY CASE WHEN account_code = %s THEN 0 ELSE 1 END LIMIT 1;",
        (code, category, code),
    )
    row = cur.fetchone()
    if not row:
        raise ValueError(f"لم يتم العثور على حساب الشيكات ({code}) في شجرة الحسابات؛ طبّق Migration 016.")
    return row["id"]


def _post_cheque_jv(cur, dt, desc, dr_acc, cr_acc, amt, base_amt, curr, rate, ref_id, notes, user_id):
    jv_id = generate_id("JV")
    jv_no = get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
    cur.execute(
        "INSERT INTO public.journal_entries "
        "(id, entry_no, entry_date, description, debit_account_id, credit_account_id, "
        "amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Cheque', %s, %s, %s, 'Posted', %s, %s);",
        (jv_id, jv_no, dt, desc, dr_acc, cr_acc, amt, amt, base_amt, ref_id, curr, rate, notes, user_id),
    )
    insert_sorted_journal_lines(cur, jv_id, [
        (dr_acc, f"مدين - {desc}", amt, DEC_0, base_amt, DEC_0),
        (cr_acc, f"دائن - {desc}", DEC_0, amt, DEC_0, base_amt),
    ])
    return jv_id, jv_no


def receive_cheque_atomic(payload):
    """استلام شيك من عميل: مدين (103.01 شيكات بالخزينة) / دائن (104 ذمم العملاء)"""
    data = payload.get("data") or payload
    chq_num = clean_str(data.get("cheque_number") or data.get("paper_no"))
    drawer = clean_str(data.get("drawer_name") or data.get("party_name") or "")
    bank_name = clean_str(data.get("bank_name") or "بنك تجاري")
    amt = to_dec(data.get("amount") or 0)
    if not chq_num:
        raise ValueError("رقم الشيك الورقي (cheque_number) مطلوب")
    if amt <= DEC_0:
        raise ValueError("مبلغ الشيك يجب أن يكون أكبر من الصفر")

    issue_dt = clean_str(data.get("issue_date") or data.get("date")) or today_str()
    due_dt = clean_str(data.get("due_date")) or issue_dt
    cust_id = clean_str(data.get("customer_id") or "") or None
    notes = clean_str(data.get("notes") or f"استلام شيك رقم {chq_num}")
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, issue_dt)
        user_id = resolve_active_user_id(cur, raw_uid)
        base_curr = resolve_base_currency(cur)
        curr = normalize_currency_code(clean_str(data.get("currency") or base_curr)) or base_curr
        rate = to_dec(resolve_exchange_rate(cur, curr, float(to_dec(data.get("exchange_rate") or 1))), DEC_6)
        rate = rate if rate > DEC_0 else Decimal("1.000000")
        base_amt = to_dec(amt * rate) if curr != base_curr else amt

        if cust_id:
            cur.execute("SELECT id, name FROM public.customers WHERE id = %s LIMIT 1 FOR UPDATE;", (cust_id,))
            crow = cur.fetchone()
            if not crow:
                raise ValueError(f"العميل المحدد ({cust_id}) غير موجود")
            if not drawer:
                drawer = crow["name"]
        if not drawer:
            raise ValueError("اسم الساحب/العميل (drawer_name) مطلوب")

        ar_acc = resolve_receivables_account(cur)
        raw_counter = clean_str(data.get("counter_account_id") or "")
        counter_acc = resolve_leaf_account(cur, resolve_account_id(cur, raw_counter, default_id=ar_acc) if raw_counter else ar_acc, curr)
        hand_acc = _resolve_chq_account(cur, "103.01", "Cheques_On_Hand")

        chq_no = get_next_sequence_number(cur, "CHQ", fallback_prefix="CHQ-")
        desc = f"استلام شيك {chq_no} (ورقي {chq_num}) من {drawer}"
        jv_id, jv_no = _post_cheque_jv(cur, issue_dt, desc, hand_acc, counter_acc, amt, base_amt, curr, rate, chq_no, notes, user_id)

        if cust_id and counter_acc == ar_acc:
            cur.execute("UPDATE public.customers SET current_balance = current_balance - %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (base_amt, cust_id))

        cur.execute(
            "INSERT INTO public.cheques "
            "(id, cheque_no, cheque_number, drawer_name, bank_name, customer_id, counter_account_id, "
            "currency, exchange_rate, amount, base_amount, issue_date, due_date, status, receive_jv_id, notes, created_by) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Received', %s, %s, %s);",
            (chq_no, chq_no, chq_num, drawer, bank_name, cust_id, counter_acc, curr, rate, amt, base_amt, issue_dt, due_dt, jv_id, notes, user_id),
        )
        refresh_chart_balances_atomic(cur)
        log_audit_event("cheques", chq_no, "INSERT", new_values={"status": "Received", "amount": str(amt), "jv": jv_no}, user_id=user_id, document_no=chq_no, details=desc, cur=cur)
        return {"success": True, "id": chq_no, "cheque_no": chq_no, "status": "Received", "journal_entry_no": jv_no, "base_amount": float(base_amt)}


def deposit_cheque_atomic(payload):
    """إيداع الشيك للتحصيل بالبنك: مدين (103.02 شيكات برسم التحصيل) / دائن (103.01 شيكات بالخزينة)"""
    data = payload.get("data") or payload
    ref = clean_str(data.get("id") or data.get("cheque_id") or data.get("cheque_no"))
    dep_dt = clean_str(data.get("deposit_date") or data.get("date")) or today_str()
    raw_bank = clean_str(data.get("bank_account_id") or "")
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, dep_dt)
        user_id = resolve_active_user_id(cur, raw_uid)
        cur.execute("SELECT * FROM public.cheques WHERE id = %s OR cheque_no = %s LIMIT 1 FOR UPDATE;", (ref, ref))
        chq = cur.fetchone()
        if not chq:
            raise ValueError(f"الشيك ({ref}) غير موجود")
        if chq["status"] != "Received":
            raise ValueError(f"لا يمكن إيداع الشيك ({chq['cheque_no']}) لأن حالته الحالية ({chq['status']}) وليست Received")

        bank_acc = resolve_leaf_account(cur, resolve_account_id(cur, raw_bank, currency=chq["currency"]) if raw_bank else resolve_bank_account_by_currency(cur, chq["currency"]), chq["currency"])
        hand_acc = _resolve_chq_account(cur, "103.01", "Cheques_On_Hand")
        coll_acc = _resolve_chq_account(cur, "103.02", "Cheques_Under_Collection")
        amt, base_amt, rate = to_dec(chq["amount"]), to_dec(chq["base_amount"]), to_dec(chq["exchange_rate"], DEC_6)
        desc = f"إيداع شيك برسم التحصيل {chq['cheque_no']} (ورقي {chq['cheque_number']})"
        jv_id, jv_no = _post_cheque_jv(cur, dep_dt, desc, coll_acc, hand_acc, amt, base_amt, chq["currency"], rate, chq["id"], desc, user_id)

        cur.execute("UPDATE public.cheques SET status = 'Deposited', bank_account_id = %s, deposit_date = %s, deposit_jv_id = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (bank_acc, dep_dt, jv_id, chq["id"]))
        refresh_chart_balances_atomic(cur)
        log_audit_event("cheques", chq["id"], "DEPOSIT", old_values={"status": "Received"}, new_values={"status": "Deposited", "bank_account_id": bank_acc, "jv": jv_no}, user_id=user_id, document_no=chq["cheque_no"], details=desc, cur=cur)
        return {"success": True, "id": chq["id"], "cheque_no": chq["cheque_no"], "status": "Deposited", "bank_account_id": bank_acc, "journal_entry_no": jv_no}


def clear_cheque_atomic(payload):
    """تحصيل الشيك فعلياً بحساب البنك: مدين (البنك 102.x) / دائن (103.02 شيكات برسم التحصيل)"""
    data = payload.get("data") or payload
    ref = clean_str(data.get("id") or data.get("cheque_id") or data.get("cheque_no"))
    clr_dt = clean_str(data.get("cleared_date") or data.get("date")) or today_str()
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, clr_dt)
        user_id = resolve_active_user_id(cur, raw_uid)
        cur.execute("SELECT * FROM public.cheques WHERE id = %s OR cheque_no = %s LIMIT 1 FOR UPDATE;", (ref, ref))
        chq = cur.fetchone()
        if not chq:
            raise ValueError(f"الشيك ({ref}) غير موجود")
        if chq["status"] != "Deposited":
            raise ValueError(f"لا يمكن تحصيل الشيك ({chq['cheque_no']}) قبل إيداعه بالبنك (الحالة الحالية: {chq['status']})")

        bank_acc = chq.get("bank_account_id") or resolve_bank_account_by_currency(cur, chq["currency"])
        coll_acc = _resolve_chq_account(cur, "103.02", "Cheques_Under_Collection")
        amt, base_amt, rate = to_dec(chq["amount"]), to_dec(chq["base_amount"]), to_dec(chq["exchange_rate"], DEC_6)
        desc = f"تحصيل شيك {chq['cheque_no']} (ورقي {chq['cheque_number']}) بحساب البنك"
        jv_id, jv_no = _post_cheque_jv(cur, clr_dt, desc, bank_acc, coll_acc, amt, base_amt, chq["currency"], rate, chq["id"], desc, user_id)

        cur.execute("UPDATE public.cheques SET status = 'Cleared', cleared_date = %s, final_jv_id = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (clr_dt, jv_id, chq["id"]))
        refresh_chart_balances_atomic(cur)
        log_audit_event("cheques", chq["id"], "CLEAR", old_values={"status": "Deposited"}, new_values={"status": "Cleared", "jv": jv_no}, user_id=user_id, document_no=chq["cheque_no"], details=desc, cur=cur)
        return {"success": True, "id": chq["id"], "cheque_no": chq["cheque_no"], "status": "Cleared", "journal_entry_id": jv_id, "journal_entry_no": jv_no}


def bounce_cheque_atomic(payload):
    """ارتداد شيك مرفوض: مدين (104 ذمم العملاء) / دائن (103.02 أو 103.01) مع إعادة مديونية العميل"""
    data = payload.get("data") or payload
    ref = clean_str(data.get("id") or data.get("cheque_id") or data.get("cheque_no"))
    bnc_dt = clean_str(data.get("bounced_date") or data.get("date")) or today_str()
    reason = clean_str(data.get("reason") or data.get("bounce_reason") or "ارتداد شيك مرفوض من البنك")
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, bnc_dt)
        user_id = resolve_active_user_id(cur, raw_uid)
        cur.execute("SELECT * FROM public.cheques WHERE id = %s OR cheque_no = %s LIMIT 1 FOR UPDATE;", (ref, ref))
        chq = cur.fetchone()
        if not chq:
            raise ValueError(f"الشيك ({ref}) غير موجود")
        if chq["status"] not in ("Received", "Deposited"):
            raise ValueError(f"لا يمكن تسجيل ارتداد للشيك ({chq['cheque_no']}) لأن حالته نهائية ({chq['status']})")

        src_acc = _resolve_chq_account(cur, "103.02", "Cheques_Under_Collection") if chq["status"] == "Deposited" else _resolve_chq_account(cur, "103.01", "Cheques_On_Hand")
        counter_acc = chq["counter_account_id"]
        amt, base_amt, rate = to_dec(chq["amount"]), to_dec(chq["base_amount"]), to_dec(chq["exchange_rate"], DEC_6)
        desc = f"ارتداد شيك مرفوض {chq['cheque_no']} (ورقي {chq['cheque_number']}): {reason}"
        jv_id, jv_no = _post_cheque_jv(cur, bnc_dt, desc, counter_acc, src_acc, amt, base_amt, chq["currency"], rate, chq["id"], reason, user_id)

        ar_acc = resolve_receivables_account(cur)
        if chq.get("customer_id") and counter_acc == ar_acc:
            cur.execute("UPDATE public.customers SET current_balance = current_balance + %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (base_amt, chq["customer_id"]))

        cur.execute("UPDATE public.cheques SET status = 'Bounced', bounced_date = %s, bounce_reason = %s, final_jv_id = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (bnc_dt, reason, jv_id, chq["id"]))
        refresh_chart_balances_atomic(cur)
        log_audit_event("cheques", chq["id"], "BOUNCE", old_values={"status": chq["status"]}, new_values={"status": "Bounced", "reason": reason, "jv": jv_no}, user_id=user_id, document_no=chq["cheque_no"], details=desc, cur=cur)
        return {"success": True, "id": chq["id"], "cheque_no": chq["cheque_no"], "status": "Bounced", "journal_entry_no": jv_no}