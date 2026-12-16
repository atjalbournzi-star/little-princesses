# services/pg/pg_intercompany.py
# Wave 42 (IC1): Multi-Branch Registry, Atomic Symmetric Intercompany Transfers & IFRS Reversal
# Architectural Standards: Strictly <= 220 lines, Zero-Float Decimal, Static SQL (Bandit-Clean)

from decimal import Decimal
import uuid
from .db_pool import get_db_cursor, clean_str, generate_id
from .decimal_math import DEC_0, DEC_6, to_dec, resolve_base_currency
from .journal_lines_helper import post_journal_entry_atomic

_ALLOWED_TYPES = frozenset({"CASH", "INVENTORY", "EXPENSE_RECHARGE"})


def _ser_branch(r: dict) -> dict:
    return {
        "id": r["id"], "code": r["code"], "name": r["name"], "name_en": r.get("name_en"),
        "country_code": r.get("country_code"), "city": r.get("city"),
        "default_currency": r.get("default_currency"),
        "is_main": bool(r.get("is_main")), "is_active": bool(r.get("is_active")),
    }


def _ser_transfer(r: dict) -> dict:
    return {
        "id": r["id"], "transfer_no": r["transfer_no"], "transfer_type": r["transfer_type"],
        "transfer_date": str(r["transfer_date"]), "from_branch_id": r["from_branch_id"],
        "to_branch_id": r["to_branch_id"], "from_account_id": r["from_account_id"],
        "to_account_id": r["to_account_id"], "due_from_account_id": r["due_from_account_id"],
        "due_to_account_id": r["due_to_account_id"], "amount": str(to_dec(r["amount"])),
        "currency": r["currency"], "exchange_rate": str(to_dec(r["exchange_rate"], DEC_6)),
        "base_amount": str(to_dec(r["base_amount"])), "from_jv_id": r.get("from_jv_id"),
        "to_jv_id": r.get("to_jv_id"), "reversal_from_jv_id": r.get("reversal_from_jv_id"),
        "reversal_to_jv_id": r.get("reversal_to_jv_id"), "status": r["status"],
        "eliminated_flag": bool(r.get("eliminated_flag")), "description": r.get("description") or "",
    }


def list_branches(params: dict = None) -> list:
    inc_inactive = str((params or {}).get("include_inactive") or "").strip().lower() in ("1", "true", "yes")
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT id, code, name, name_en, country_code, city, default_currency, is_main, is_active "
            "FROM public.branches WHERE (%s = TRUE OR is_active = TRUE) ORDER BY is_main DESC, code ASC;",
            (inc_inactive,),
        )
        return [_ser_branch(r) for r in cur.fetchall()]


def create_branch(data: dict, created_by: str = None) -> dict:
    d = data or {}
    code, name = clean_str(d.get("code")).upper(), clean_str(d.get("name"))
    if not code or not name:
        raise ValueError("رمز الفرع واسمه مطلوبان (code & name required)")
    curr = (clean_str(d.get("default_currency")) or "YER").upper()
    if len(curr) != 3:
        raise ValueError("رمز العملة يجب أن يتكون من 3 أحرف (ISO 4217)")
    br_id = clean_str(d.get("id")) or f"BR-{code}-{uuid.uuid4().hex[:6].upper()}"
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "INSERT INTO public.branches (id, code, name, name_en, country_code, city, default_currency, is_main, is_active, created_by) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE, TRUE, %s) "
            "RETURNING id, code, name, name_en, country_code, city, default_currency, is_main, is_active;",
            (br_id, code, name, clean_str(d.get("name_en")) or None, (clean_str(d.get("country_code")) or "YE").upper()[:8], clean_str(d.get("city")) or None, curr, created_by),
        )
        return _ser_branch(cur.fetchone())


def _resolve_ic_accounts(cur) -> tuple[str, str]:
    cur.execute(
        "SELECT id, account_code, account_category FROM public.chart_of_accounts "
        "WHERE account_category IN ('Intercompany_Receivable', 'Intercompany_Payable') OR account_code IN ('110', '207') "
        "ORDER BY account_code ASC;"
    )
    rows = cur.fetchall()
    due_from = next((r["id"] for r in rows if r["account_category"] == "Intercompany_Receivable" or r["account_code"] == "110"), None)
    due_to = next((r["id"] for r in rows if r["account_category"] == "Intercompany_Payable" or r["account_code"] == "207"), None)
    if not due_from or not due_to:
        raise ValueError("حسابا جاري الفروع (110 / 207) غير مهيأين في دليل الحسابات")
    return due_from, due_to


def _validate_branch_and_account(cur, branch_id: str, account_id: str, label: str) -> tuple[dict, dict]:
    cur.execute("SELECT id, code, name, is_active FROM public.branches WHERE id = %s;", (branch_id,))
    br = cur.fetchone()
    if not br or not br["is_active"]:
        raise ValueError(f"الفرع ({label}) غير موجود أو غير نشط: {branch_id}")
    cur.execute("SELECT id, account_code, is_postable, is_group, is_active FROM public.chart_of_accounts WHERE id = %s;", (account_id,))
    acc = cur.fetchone()
    if not acc or not acc["is_active"] or acc["is_group"] or not acc["is_postable"]:
        raise ValueError(f"الحساب ({label}) غير صالح للترحيل: {account_id}")
    return br, acc


def post_intercompany_transfer(data: dict, created_by: str = None) -> dict:
    """Atomically posts two symmetric balanced journal entries across two distinct branches."""
    d = data or {}
    from_br_id, to_br_id = clean_str(d.get("from_branch_id")), clean_str(d.get("to_branch_id"))
    from_acc_id, to_acc_id = clean_str(d.get("from_account_id")), clean_str(d.get("to_account_id"))
    if not from_br_id or not to_br_id or from_br_id == to_br_id:
        raise ValueError("يجب تحديد فرعين مختلفين للتحويل البيني (from_branch_id <> to_branch_id)")
    if not from_acc_id or not to_acc_id:
        raise ValueError("حساب المصدر وحساب المستلم مطلوبان")

    t_type = (clean_str(d.get("transfer_type")) or "CASH").upper()
    if t_type not in _ALLOWED_TYPES:
        raise ValueError(f"نوع التحويل البيني غير مدعوم: {t_type}")
    amount = to_dec(d.get("amount"))
    rate = to_dec(d.get("exchange_rate") if d.get("exchange_rate") not in (None, "") else Decimal("1.000000"), DEC_6)
    if amount <= DEC_0 or rate <= DEC_0:
        raise ValueError("مبلغ التحويل وسعر الصرف يجب أن يكونا أكبر من الصفر")
    base_amount = to_dec(amount * rate)
    t_date, desc = clean_str(d.get("transfer_date")) or None, clean_str(d.get("description")) or f"تحويل بيني ({t_type}) بين الفروع"

    with get_db_cursor(commit=True) as cur:
        f_br, _ = _validate_branch_and_account(cur, from_br_id, from_acc_id, "المرسل")
        t_br, _ = _validate_branch_and_account(cur, to_br_id, to_acc_id, "المستلم")
        due_from_id, due_to_id = _resolve_ic_accounts(cur)
        curr = (clean_str(d.get("currency")) or resolve_base_currency(cur)).upper()[:3]
        ict_id = clean_str(d.get("id")) or generate_id("ICT")
        ict_no = clean_str(d.get("transfer_no")) or f"ICT-{uuid.uuid4().hex[:10].upper()}"
        sfx = uuid.uuid4().hex[:8].upper()
        notes = clean_str(d.get("notes"))

        from_jv_id = post_journal_entry_atomic(
            cur, entry_no=f"JV-ICF-{sfx}", entry_date=t_date, description=f"{desc} [إرسال: {f_br['code']} -> {t_br['code']}]",
            debit_account_id=due_from_id, credit_account_id=from_acc_id, amount=amount, total_amount=amount,
            base_amount=base_amount, ref_type="IntercompanyTransfer", ref_id=ict_id, currency=curr,
            exchange_rate=rate, notes=notes, created_by=created_by, branch_id=from_br_id,
            lines=[(due_from_id, f"جاري فروع مدين ({t_br['code']})", amount, DEC_0, base_amount, DEC_0),
                   (from_acc_id, f"تحويل صادر إلى فرع {t_br['code']}", DEC_0, amount, DEC_0, base_amount)],
        )
        to_jv_id = post_journal_entry_atomic(
            cur, entry_no=f"JV-ICT-{sfx}", entry_date=t_date, description=f"{desc} [استلام: {t_br['code']} <- {f_br['code']}]",
            debit_account_id=to_acc_id, credit_account_id=due_to_id, amount=amount, total_amount=amount,
            base_amount=base_amount, ref_type="IntercompanyTransfer", ref_id=ict_id, currency=curr,
            exchange_rate=rate, notes=notes, created_by=created_by, branch_id=to_br_id,
            lines=[(to_acc_id, f"تحويل وارد من فرع {f_br['code']}", amount, DEC_0, base_amount, DEC_0),
                   (due_to_id, f"جاري فروع دائن ({f_br['code']})", DEC_0, amount, DEC_0, base_amount)],
        )
        cur.execute(
            "INSERT INTO public.intercompany_transfers ("
            "  id, transfer_no, transfer_type, transfer_date, from_branch_id, to_branch_id, "
            "  from_account_id, to_account_id, due_from_account_id, due_to_account_id, "
            "  amount, currency, exchange_rate, base_amount, from_jv_id, to_jv_id, "
            "  status, eliminated_flag, description, notes, created_by"
            ") VALUES (%s, %s, %s, COALESCE(%s::date, CURRENT_DATE), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'Posted', TRUE, %s, %s, %s) "
            "RETURNING *;",
            (ict_id, ict_no, t_type, t_date, from_br_id, to_br_id, from_acc_id, to_acc_id, due_from_id, due_to_id,
             amount, curr, rate, base_amount, from_jv_id, to_jv_id, desc, notes, created_by),
        )
        return _ser_transfer(cur.fetchone())


def reverse_intercompany_transfer(transfer_id: str, reason: str = "", created_by: str = None) -> dict:
    """Atomically posts IFRS symmetric reversal entries for both branches and marks transfer Reversed."""
    tid = clean_str(transfer_id)
    if not tid:
        raise ValueError("معرّف التحويل البيني مطلوب")
    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT * FROM public.intercompany_transfers WHERE id = %s FOR UPDATE;", (tid,))
        row = cur.fetchone()
        if not row:
            raise ValueError(f"التحويل البيني غير موجود: {tid}")
        if row["status"] != "Posted":
            raise ValueError(f"لا يمكن عكس تحويل بحالة: {row['status']}")

        amt, base, rate = to_dec(row["amount"]), to_dec(row["base_amount"]), to_dec(row["exchange_rate"], DEC_6)
        sfx = uuid.uuid4().hex[:8].upper()
        desc = f"عكس تحويل بيني {row['transfer_no']}  {clean_str(reason) or 'تصحيح محاسبي'}"
        rev_from = post_journal_entry_atomic(
            cur, entry_no=f"JV-ICRF-{sfx}", entry_date=str(row["transfer_date"]), description=desc,
            debit_account_id=row["from_account_id"], credit_account_id=row["due_from_account_id"],
            amount=amt, total_amount=amt, base_amount=base, ref_type="IntercompanyReversal", ref_id=tid,
            currency=row["currency"], exchange_rate=rate, created_by=created_by,
            reversed_entry_id=row["from_jv_id"], branch_id=row["from_branch_id"],
            lines=[(row["from_account_id"], desc, amt, DEC_0, base, DEC_0), (row["due_from_account_id"], desc, DEC_0, amt, DEC_0, base)],
        )
        rev_to = post_journal_entry_atomic(
            cur, entry_no=f"JV-ICRT-{sfx}", entry_date=str(row["transfer_date"]), description=desc,
            debit_account_id=row["due_to_account_id"], credit_account_id=row["to_account_id"],
            amount=amt, total_amount=amt, base_amount=base, ref_type="IntercompanyReversal", ref_id=tid,
            currency=row["currency"], exchange_rate=rate, created_by=created_by,
            reversed_entry_id=row["to_jv_id"], branch_id=row["to_branch_id"],
            lines=[(row["due_to_account_id"], desc, amt, DEC_0, base, DEC_0), (row["to_account_id"], desc, DEC_0, amt, DEC_0, base)],
        )
        cur.execute(
            "UPDATE public.intercompany_transfers SET status = 'Reversed', reversal_from_jv_id = %s, reversal_to_jv_id = %s WHERE id = %s RETURNING *;",
            (rev_from, rev_to, tid),
        )
        return _ser_transfer(cur.fetchone())


def list_intercompany_transfers(params: dict = None) -> list:
    p = params or {}
    br, st = clean_str(p.get("branch_id")) or None, clean_str(p.get("status")) or None
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT * FROM public.intercompany_transfers "
            "WHERE (%s IS NULL OR from_branch_id = %s OR to_branch_id = %s) AND (%s IS NULL OR status = %s) "
            "ORDER BY transfer_date DESC, created_at DESC LIMIT 200;",
            (br, br, br, st, st),
        )
        return [_ser_transfer(r) for r in cur.fetchall()]
