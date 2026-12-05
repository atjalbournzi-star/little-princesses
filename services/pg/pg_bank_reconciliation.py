# services/pg/pg_bank_reconciliation.py
# Bank Statement Import, Automated GL Line Matching & Unrecorded Bank Fees Adjustment (Decimal 0.0001)

from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_account_id, resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_audit import log_audit_event, resolve_active_user_id
from services.security import assert_period_open, assert_sufficient_cash_balance


def _resolve_bank_fee_account(cur):
    cur.execute(
        "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
        "AND (account_category = 'Bank_Charges' OR account_code = '509' OR account_name ILIKE '%%عمولات%%بنك%%') "
        "ORDER BY CASE WHEN account_category = 'Bank_Charges' THEN 0 ELSE 1 END, account_code ASC LIMIT 1;"
    )
    row = cur.fetchone()
    if not row:
        raise ValueError("لم يتم العثور على حساب عمولات ومصاريف بنكية (509) في شجرة الحسابات؛ طبّق Migration 016.")
    return row["id"]


def _resolve_bank_interest_account(cur):
    cur.execute(
        "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
        "AND (account_code LIKE '4%%' OR account_type IN ('إيرادات', 'Revenue')) "
        "ORDER BY CASE WHEN account_code = '402' THEN 0 ELSE 1 END, account_code ASC LIMIT 1;"
    )
    row = cur.fetchone()
    if not row:
        raise ValueError("لم يتم العثور على حساب إيرادات بنكية في شجرة الحسابات")
    return row["id"]


def import_bank_statement_atomic(payload):
    """استيراد كشف حساب بنكي مع التحقق الرياضي من الرصيد الختامي (Opening + Credits - Debits == Closing)"""
    data = payload.get("data") or payload
    raw_bank = clean_str(data.get("bank_account_id") or "")
    stmt_date = clean_str(data.get("statement_date") or data.get("date")) or today_str()
    open_bal = to_dec(data.get("opening_statement_balance") or 0)
    close_bal = to_dec(data.get("closing_statement_balance") or 0)
    raw_lines = data.get("lines") or []
    notes = clean_str(data.get("notes") or f"كشف حساب بنكي بتاريخ {stmt_date}")
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    if not raw_bank:
        raise ValueError("معرف حساب البنك (bank_account_id) مطلوب")
    if not isinstance(raw_lines, list) or len(raw_lines) == 0:
        raise ValueError("كشف الحساب البنكي يجب أن يحتوي على حركة واحدة على الأقل")

    parsed_lines, net_delta = [], DEC_0
    for ln in raw_lines:
        dr = to_dec(ln.get("debit") or ln.get("debit_amount") or 0)
        cr = to_dec(ln.get("credit") or ln.get("credit_amount") or 0)
        if not ((dr > DEC_0 and cr == DEC_0) or (cr > DEC_0 and dr == DEC_0)):
            raise ValueError("كل سطر في كشف البنك يجب أن يحمل مبلغ سحب (debit) أو إيداع (credit) فقط وأكبر من الصفر")
        ltype = clean_str(ln.get("line_type") or "Transaction")
        if ltype not in ("Transaction", "Bank_Fee", "Bank_Interest"):
            raise ValueError(f"نوع سطر كشف البنك غير صالح: {ltype}")
        net_delta = to_dec(net_delta + cr - dr)
        parsed_lines.append({
            "line_date": clean_str(ln.get("line_date") or ln.get("date")) or stmt_date,
            "description": clean_str(ln.get("description") or "حركة كشف بنكي"),
            "reference": clean_str(ln.get("reference") or "") or None,
            "debit": dr, "credit": cr, "line_type": ltype,
        })

    expected_close = to_dec(open_bal + net_delta)
    if expected_close != close_bal:
        raise ValueError(f"الرصيد الختامي لكشف البنك ({close_bal}) لا يطابق مجموع الحركات ({expected_close})")

    with get_db_cursor(commit=True) as cur:
        user_id = resolve_active_user_id(cur, raw_uid)
        bank_acc = resolve_leaf_account(cur, resolve_account_id(cur, raw_bank))
        cur.execute("SELECT id, account_code, COALESCE(current_balance, 0) AS bal FROM public.chart_of_accounts WHERE id = %s LIMIT 1;", (bank_acc,))
        brow = cur.fetchone()
        if not brow or not str(brow.get("account_code") or "").startswith("102"):
            raise ValueError(f"الحساب ({raw_bank}) ليس حساباً بنكياً صالحاً (102.x)")

        recon_no = get_next_sequence_number(cur, "BREC", fallback_prefix="BREC-")
        book_before = to_dec(brow["bal"])
        cur.execute(
            "INSERT INTO public.bank_reconciliations "
            "(id, recon_no, bank_account_id, statement_date, opening_statement_balance, closing_statement_balance, "
            "book_balance_before, book_balance_after, status, notes, created_by) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Draft', %s, %s);",
            (recon_no, recon_no, bank_acc, stmt_date, open_bal, close_bal, book_before, book_before, notes, user_id),
        )
        for idx, pl in enumerate(parsed_lines, start=1):
            cur.execute(
                "INSERT INTO public.bank_statement_lines "
                "(id, reconciliation_id, line_date, description, reference, debit_amount, credit_amount, line_type, match_status) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Unmatched');",
                (f"{recon_no}-L{idx:03d}", recon_no, pl["line_date"], pl["description"], pl["reference"], pl["debit"], pl["credit"], pl["line_type"]),
            )
        log_audit_event("bank_reconciliations", recon_no, "IMPORT", new_values={"bank_account_id": bank_acc, "lines": len(parsed_lines), "closing": str(close_bal)}, user_id=user_id, document_no=recon_no, details=notes, cur=cur)
        return {"success": True, "id": recon_no, "recon_no": recon_no, "bank_account_id": bank_acc, "lines_count": len(parsed_lines), "status": "Draft"}


def reconcile_bank_statement_atomic(payload):
    """مطابقة بنود الكشف البنكي مع أستاذ البنك + إثبات العمولات/الفوائد البنكية غير المسجلة تلقائياً"""
    data = payload.get("data") or payload
    ref = clean_str(data.get("reconciliation_id") or data.get("recon_no") or data.get("id"))
    raw_uid = clean_str(data.get("user_id") or data.get("created_by") or "")

    with get_db_cursor(commit=True) as cur:
        user_id = resolve_active_user_id(cur, raw_uid)
        base_curr = resolve_base_currency(cur)
        cur.execute("SELECT * FROM public.bank_reconciliations WHERE id = %s OR recon_no = %s LIMIT 1 FOR UPDATE;", (ref, ref))
        rec = cur.fetchone()
        if not rec:
            raise ValueError(f"التسوية البنكية ({ref}) غير موجودة")
        if rec["status"] == "Reconciled":
            raise ValueError(f"التسوية البنكية ({rec['recon_no']}) معتمدة ومقفلة مسبقاً")

        bank_acc, stmt_date = rec["bank_account_id"], rec["statement_date"]
        cur.execute("SELECT * FROM public.bank_statement_lines WHERE reconciliation_id = %s ORDER BY line_date ASC, id ASC FOR UPDATE;", (rec["id"],))
        stmt_lines = [dict(r) for r in cur.fetchall()]

        cur.execute(
            """
            SELECT l.id, l.entry_id, l.debit_base, l.credit_base, j.entry_date, j.entry_no, j.ref_type, j.ref_id
            FROM public.journal_entry_lines l
            JOIN public.journal_entries j ON l.entry_id = j.id
            WHERE l.account_id = %s AND j.status IN ('Posted', 'Reversed')
              AND j.entry_date <= %s AND COALESCE(j.ref_type, '') <> 'Opening'
              AND NOT EXISTS (SELECT 1 FROM public.bank_statement_lines b WHERE b.matched_journal_line_id = l.id)
            ORDER BY j.entry_date ASC, l.id ASC;
            """,
            (bank_acc, stmt_date),
        )
        gl_pool = [dict(r) for r in cur.fetchall()]

        matched_cnt, adj_total, used_gl = 0, DEC_0, set()
        for sl in stmt_lines:
            if sl["match_status"] != "Unmatched" or sl["line_type"] != "Transaction":
                continue
            cr_amt, dr_amt = to_dec(sl["credit_amount"]), to_dec(sl["debit_amount"])
            hit = next((
                g for g in gl_pool if g["id"] not in used_gl and (
                    (cr_amt > DEC_0 and to_dec(g["debit_base"]) == cr_amt)
                    or (dr_amt > DEC_0 and to_dec(g["credit_base"]) == dr_amt)
                )
            ), None)
            if hit:
                used_gl.add(hit["id"])
                matched_cnt += 1
                cur.execute("UPDATE public.bank_statement_lines SET match_status = 'Matched', matched_journal_line_id = %s WHERE id = %s;", (hit["id"], sl["id"]))
                sl["match_status"] = "Matched"

        for sl in stmt_lines:
            if sl["match_status"] != "Unmatched" or sl["line_type"] not in ("Bank_Fee", "Bank_Interest"):
                continue
            ldt = str(sl["line_date"])
            assert_period_open(cur, ldt)
            jv_id, jv_no = generate_id("JV"), get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
            if sl["line_type"] == "Bank_Fee":
                amt = to_dec(sl["debit_amount"])
                assert_sufficient_cash_balance(cur, bank_acc, amt)
                fee_acc = _resolve_bank_fee_account(cur)
                desc = f"عمولة بنكية (تسوية {rec['recon_no']}): {sl['description']}"
                dr_acc, cr_acc = fee_acc, bank_acc
                adj_total = to_dec(adj_total - amt)
            else:
                amt = to_dec(sl["credit_amount"])
                int_acc = _resolve_bank_interest_account(cur)
                desc = f"عائد بنكي (تسوية {rec['recon_no']}): {sl['description']}"
                dr_acc, cr_acc = bank_acc, int_acc
                adj_total = to_dec(adj_total + amt)

            cur.execute(
                "INSERT INTO public.journal_entries "
                "(id, entry_no, entry_date, description, debit_account_id, credit_account_id, "
                "amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'Bank_Reconciliation', %s, %s, 1.000000, 'Posted', %s, %s);",
                (jv_id, jv_no, ldt, desc, dr_acc, cr_acc, amt, amt, amt, rec["id"], base_curr, desc, user_id),
            )
            insert_sorted_journal_lines(cur, jv_id, [
                (dr_acc, f"مدين - {desc}", amt, DEC_0, amt, DEC_0),
                (cr_acc, f"دائن - {desc}", DEC_0, amt, DEC_0, amt),
            ])
            cur.execute("SELECT id FROM public.journal_entry_lines WHERE entry_id = %s AND account_id = %s LIMIT 1;", (jv_id, bank_acc))
            bank_jline_id = cur.fetchone()["id"]
            cur.execute("UPDATE public.bank_statement_lines SET match_status = 'Adjusted', matched_journal_line_id = %s, adjustment_jv_id = %s WHERE id = %s;", (bank_jline_id, jv_id, sl["id"]))
            sl["match_status"] = "Adjusted"
            matched_cnt += 1

        refresh_chart_balances_atomic(cur)
        cur.execute("SELECT COALESCE(current_balance, 0) AS bal FROM public.chart_of_accounts WHERE id = %s;", (bank_acc,))
        book_after = to_dec(cur.fetchone()["bal"])

        rem_gl = [g for g in gl_pool if g["id"] not in used_gl]
        deposits_in_transit = sum((to_dec(g["debit_base"]) for g in rem_gl), DEC_0)
        outstanding_wd = sum((to_dec(g["credit_base"]) for g in rem_gl), DEC_0)
        adj_bank_bal = to_dec(to_dec(rec["closing_statement_balance"]) + deposits_in_transit - outstanding_wd)
        diff = to_dec(adj_bank_bal - book_after)
        unmatched_stmt = sum(1 for sl in stmt_lines if sl["match_status"] == "Unmatched")
        final_status = "Reconciled" if (diff == DEC_0 and unmatched_stmt == 0) else "Draft"

        cur.execute(
            "UPDATE public.bank_reconciliations SET book_balance_after = %s, deposits_in_transit = %s, "
            "outstanding_withdrawals = %s, adjustments_total = %s, difference = %s, matched_count = %s, "
            "status = %s, reconciled_at = CASE WHEN %s = 'Reconciled' THEN CURRENT_TIMESTAMP ELSE NULL END, "
            "updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
            (book_after, deposits_in_transit, outstanding_wd, adj_total, diff, matched_cnt, final_status, final_status, rec["id"]),
        )
        log_audit_event("bank_reconciliations", rec["id"], "RECONCILE", new_values={"status": final_status, "diff": str(diff), "matched": matched_cnt, "adjustments": str(adj_total)}, user_id=user_id, document_no=rec["recon_no"], details=f"مطابقة كشف البنك {rec['recon_no']} ({final_status})", cur=cur)
        return {
            "success": True, "id": rec["id"], "recon_no": rec["recon_no"], "status": final_status,
            "matched_count": matched_cnt, "unmatched_statement_lines": unmatched_stmt,
            "book_balance_after": float(book_after), "adjusted_bank_balance": float(adj_bank_bal),
            "deposits_in_transit": float(deposits_in_transit), "outstanding_withdrawals": float(outstanding_wd),
            "adjustments_total": float(adj_total), "difference": float(diff),
        }