# services/pg/pg_fx_revaluation.py
# IAS 21 Atomic Unrealized FX Revaluation Posting, Auto-Reversal & Audit Trail
# Architectural Standards: Strictly <= 220 lines, Decimal-only, Deadlock-Free

import json
from decimal import Decimal
from .db_pool import get_db_cursor, clean_str, generate_id
from .decimal_math import DEC_0, to_dec
from .journal_lines_helper import post_journal_entry_atomic
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_fx_revaluation_calc import compute_fx_revaluation_preview
from services.security import assert_period_open


def _serialize_items(items: list[dict]) -> list[dict]:
    out = []
    for it in items:
        out.append({k: (str(v) if isinstance(v, Decimal) else v) for k, v in it.items()})
    return out


def _build_revaluation_lines(preview: dict) -> tuple[list[tuple], list[tuple], Decimal]:
    """Builds balanced compound journal lines (ascending account_id ready) + mirrored auto-reversal lines."""
    per_acct: dict[str, Decimal] = {}
    for it in preview["items"]:
        acc_id = it["account_id"]
        # Signed debit effect on the balance-sheet monetary account:
        # Asset: +diff_base (gain = debit, loss = credit)
        # Liability: -diff_base (rate rise = credit, rate drop = debit)
        signed_dr = it["diff_base"] if it["side"] == "ASSET" else -it["diff_base"]
        per_acct[acc_id] = to_dec(per_acct.get(acc_id, DEC_0) + signed_dr)

    lines: list[tuple] = []
    p_key = preview["period_key"]
    for acc_id in sorted(per_acct.keys()):
        net_dr = per_acct[acc_id]
        if net_dr > DEC_0:
            lines.append((acc_id, f"إعادة تقييم فروق عملة غير محققة ({p_key}) - مدين", net_dr, DEC_0, net_dr, DEC_0))
        elif net_dr < DEC_0:
            amt = abs(net_dr)
            lines.append((acc_id, f"إعادة تقييم فروق عملة غير محققة ({p_key}) - دائن", DEC_0, amt, DEC_0, amt))

    tot_gain = preview["total_gain_base"]
    tot_loss = preview["total_loss_base"]
    if tot_loss > DEC_0:
        lines.append((preview["loss_account_id"], f"خسائر فروق عملة غير محققة IAS 21 ({p_key})", tot_loss, DEC_0, tot_loss, DEC_0))
    if tot_gain > DEC_0:
        lines.append((preview["gain_account_id"], f"أرباح فروق عملة غير محققة IAS 21 ({p_key})", DEC_0, tot_gain, DEC_0, tot_gain))

    dr_sum = sum((ln[4] for ln in lines), DEC_0)
    cr_sum = sum((ln[5] for ln in lines), DEC_0)
    if dr_sum != cr_sum:
        raise ValueError(f"اختلال توازن قيد إعادة التقييم: مدين={dr_sum} دائن={cr_sum}")

    rev_lines = [
        (ln[0], f"قيد عكسي تلقائي IAS 21 ({p_key})", ln[3], ln[2], ln[5], ln[4])
        for ln in lines
    ]
    return lines, rev_lines, to_dec(dr_sum)


def preview_fx_revaluation(payload: dict | None = None) -> dict:
    """Read-only preview of IAS 21 unrealized FX revaluation without mutating database state."""
    with get_db_cursor(commit=False) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")
        preview = compute_fx_revaluation_preview(cur, payload)
        cur.execute(
            "SELECT run_no, revaluation_date, status FROM public.fx_revaluation_runs "
            "WHERE period_key = %s AND status = 'POSTED' LIMIT 1;",
            (preview["period_key"],),
        )
        ex = cur.fetchone()
    preview["items"] = _serialize_items(preview["items"])
    preview["already_posted"] = bool(ex)
    preview["existing_run_no"] = ex["run_no"] if ex else None
    return preview


def list_fx_revaluation_runs(params: dict | None = None) -> list[dict]:
    """Lists posted/reversed IAS 21 FX revaluation runs for the active tenant."""
    params = params or {}
    limit = min(max(int(params.get("limit") or 50), 1), 200)
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT id, run_no, revaluation_date, reversal_date, period_key, base_currency, "
            "closing_rates_json, total_gain_base, total_loss_base, journal_entry_id, "
            "auto_reversal_entry_id, status, created_by, created_at "
            "FROM public.fx_revaluation_runs ORDER BY revaluation_date DESC, created_at DESC LIMIT %s;",
            (limit,),
        )
        rows = [dict(r) for r in (cur.fetchall() or [])]
    for r in rows:
        for k in ("revaluation_date", "reversal_date", "created_at"):
            if r.get(k) is not None:
                r[k] = str(r[k])
    return rows


def execute_fx_revaluation_atomic(payload: dict | None = None) -> dict:
    """Atomically locks monetary accounts, posts IAS 21 revaluation JE + next-period auto-reversal."""
    data = (payload or {}).get("data") or (payload or {})
    auto_reverse = str(data.get("auto_reverse", True)).strip().lower() not in ("false", "0", "no")
    raw_uid = clean_str(data.get("created_by") or data.get("user_id") or "")

    with get_db_cursor(commit=True) as cur:
        # Lock active currencies in deterministic order to prevent concurrent rate races
        cur.execute("SELECT code FROM public.currencies WHERE is_active = TRUE ORDER BY code ASC FOR UPDATE;")
        preview = compute_fx_revaluation_preview(cur, data)
        p_key = preview["period_key"]
        reval_date = preview["revaluation_date"]
        rev_date = preview["reversal_date"] if auto_reverse else None

        assert_period_open(cur, reval_date)
        if auto_reverse:
            assert_period_open(cur, rev_date)

        cur.execute(
            "SELECT id, run_no FROM public.fx_revaluation_runs "
            "WHERE period_key = %s AND status = 'POSTED' LIMIT 1 FOR UPDATE;",
            (p_key,),
        )
        if cur.fetchone():
            raise ValueError(f"تم تنفيذ إعادة تقييم فروق العملة للفترة ({p_key}) مسبقاً ولا يمكن تكرارها")

        if not preview["items"] or (preview["total_gain_base"] == DEC_0 and preview["total_loss_base"] == DEC_0):
            return {
                "status": "NO_CHANGE", "period_key": p_key, "revaluation_date": reval_date,
                "total_gain_base": DEC_0, "total_loss_base": DEC_0, "items_count": 0,
                "message": "لا توجد فروق عملة غير محققة للترحيل في هذه الفترة",
            }

        lines, rev_lines, total_dr = _build_revaluation_lines(preview)
        target_accs = sorted({ln[0] for ln in lines})
        cur.execute("SELECT id FROM public.chart_of_accounts WHERE id = ANY(%s) ORDER BY id ASC FOR UPDATE;", (target_accs,))

        resolved_user = resolve_active_user_id(cur, raw_uid)
        run_no = get_next_sequence_number(cur, "FXR", fallback_prefix="FXR-")
        run_id = generate_id("FXR")
        jv_no = get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
        first_dr = next(ln[0] for ln in lines if ln[4] > DEC_0)
        first_cr = next(ln[0] for ln in lines if ln[5] > DEC_0)
        base_curr = preview["base_currency"]

        jv_id = post_journal_entry_atomic(
            cur, entry_no=jv_no, entry_date=reval_date,
            description=f"إعادة تقييم فروق عملة غير محققة IAS 21 ({p_key}) - {run_no}",
            debit_account_id=first_dr, credit_account_id=first_cr,
            amount=total_dr, total_amount=total_dr, base_amount=total_dr,
            ref_type="FX_REVALUATION", ref_id=run_id, currency=base_curr,
            exchange_rate=Decimal("1.000000"), notes=f"Run {run_no}",
            created_by=resolved_user, lines=lines,
        )

        rev_jv_id, rev_jv_no = None, None
        if auto_reverse:
            rev_jv_no = get_next_sequence_number(cur, "JV", fallback_prefix="JV-")
            rev_jv_id = post_journal_entry_atomic(
                cur, entry_no=rev_jv_no, entry_date=rev_date,
                description=f"قيد عكسي تلقائي لإعادة تقييم فروق العملة IAS 21 ({p_key}) - {run_no}",
                debit_account_id=first_cr, credit_account_id=first_dr,
                amount=total_dr, total_amount=total_dr, base_amount=total_dr,
                ref_type="FX_REVALUATION_REVERSAL", ref_id=run_id, currency=base_curr,
                exchange_rate=Decimal("1.000000"), notes=f"Auto-reversal of {jv_no}",
                created_by=resolved_user, reversed_entry_id=jv_id, lines=rev_lines,
            )

        ser_items = _serialize_items(preview["items"])
        cur.execute("""
            INSERT INTO public.fx_revaluation_runs (
                id, run_no, revaluation_date, reversal_date, period_key, base_currency,
                closing_rates_json, items_json, total_gain_base, total_loss_base,
                journal_entry_id, auto_reversal_entry_id, status, created_by
            ) VALUES (%s, %s, %s::date, %s::date, %s, %s, %s::jsonb, %s::jsonb, %s, %s, %s, %s, 'POSTED', %s);
        """, (
            run_id, run_no, reval_date, rev_date, p_key, base_curr,
            json.dumps(preview["closing_rates"]), json.dumps(ser_items, ensure_ascii=False),
            preview["total_gain_base"], preview["total_loss_base"],
            jv_id, rev_jv_id, resolved_user,
        ))

        refresh_chart_balances_atomic(cur)
        log_audit_event(
            entity_type="fx_revaluation_runs", entity_id=run_id, action="INSERT",
            new_values={"run_no": run_no, "period_key": p_key, "gain": str(preview["total_gain_base"]), "loss": str(preview["total_loss_base"])},
            user_id=resolved_user, document_no=run_no,
            details=f"ترحيل إعادة تقييم عملات IAS 21 للفترة {p_key} ({run_no})", cur=cur,
        )

    return {
        "id": run_id, "run_no": run_no, "status": "POSTED",
        "revaluation_date": reval_date, "reversal_date": rev_date, "period_key": p_key,
        "base_currency": base_curr, "closing_rates": preview["closing_rates"],
        "total_gain_base": preview["total_gain_base"], "total_loss_base": preview["total_loss_base"],
        "journal_entry_id": jv_id, "entry_no": jv_no,
        "auto_reversal_entry_id": rev_jv_id, "auto_reversal_entry_no": rev_jv_no,
        "items_count": len(ser_items), "items": ser_items,
    }
