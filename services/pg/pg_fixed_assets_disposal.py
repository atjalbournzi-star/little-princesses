# services/pg/pg_fixed_assets_disposal.py
# IAS 16 Fixed Asset Disposal / Sale Engine (Closes Cost & Accum Dep, Books Gain/Loss Atomically)

from .db_pool import get_db_cursor, clean_str, generate_id, today_str
from .decimal_math import DEC_0, to_dec, resolve_base_currency
from .account_resolver import resolve_account_id, resolve_cash_account_by_currency, resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, get_active_user_context, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from .pg_fixed_assets import resolve_fa_account
from services.security import assert_period_open


def dispose_fixed_asset(payload):
    """استبعاد أو بيع أصل ثابت: إقفال تكلفة الأصل ومجمع إهلاكه وإثبات ربح أو خسارة الاستبعاد ذرياً"""
    data = payload.get('data') or payload
    target = clean_str(data.get('asset_id') or data.get('id') or data.get('asset_code') or '')
    if not target:
        raise ValueError("معرّف أو كود الأصل الثابت مطلوب لتنفيذ الاستبعاد")
    proceeds = to_dec(data.get('sale_proceeds') if data.get('sale_proceeds') is not None else (data.get('proceeds') or 0))
    if proceeds < DEC_0:
        raise ValueError("قيمة بيع/استبعاد الأصل الثابت لا يمكن أن تكون سالبة")

    disp_date = clean_str(data.get('disposal_date') or data.get('date')) or today_str()
    notes = clean_str(data.get('notes') or data.get('reason') or '')
    recv_in = data.get('receiving_account_id') or data.get('account_id')
    srv_uid = get_active_user_context() or clean_str(data.get('user_id') or data.get('created_by') or '')

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, disp_date)
        base_curr, active_user = resolve_base_currency(cur), resolve_active_user_id(cur, srv_uid)
        cur.execute("SELECT * FROM public.fixed_assets WHERE id = %s OR asset_code = %s LIMIT 1 FOR UPDATE;", (target, target))
        fa = cur.fetchone()
        if not fa:
            raise ValueError(f"الأصل الثابت غير موجود: {target}")
        if str(fa.get('status') or '') == 'Disposed':
            raise ValueError(f"الأصل الثابت ({fa['asset_code']}) تم استبعاده مسبقاً ولا يمكن تكرار الاستبعاد")

        cost, accum = to_dec(fa['base_cost']), to_dec(fa['accumulated_depreciation'])
        nbv, gain_loss = to_dec(cost - accum), to_dec(proceeds - to_dec(cost - accum))
        cc_id = fa.get('cost_center_id')

        lines = []
        if proceeds > DEC_0:
            recv_acc = resolve_leaf_account(cur, resolve_account_id(cur, recv_in, currency=base_curr) or resolve_cash_account_by_currency(cur, base_curr), base_curr)
            lines.append((recv_acc, f"متحصلات بيع أصل ثابت {fa['asset_code']} - {fa['name']}", proceeds, DEC_0, proceeds, DEC_0, cc_id))
        if accum > DEC_0:
            lines.append((fa['accum_depr_account_id'], f"إقفال مجمع إهلاك الأصل {fa['asset_code']}", accum, DEC_0, accum, DEC_0, cc_id))
        if gain_loss < DEC_0:
            loss_acc = resolve_fa_account(cur, 'Asset_Disposal_Loss', '508', data.get('loss_account_id'), base_curr)
            loss_amt = to_dec(abs(gain_loss))
            lines.append((loss_acc, f"خسارة استبعاد/بيع الأصل {fa['asset_code']}", loss_amt, DEC_0, loss_amt, DEC_0, cc_id))

        lines.append((fa['asset_account_id'], f"إقفال تكلفة الأصل الثابت {fa['asset_code']} - {fa['name']}", DEC_0, cost, DEC_0, cost, cc_id))
        if gain_loss > DEC_0:
            gain_acc = resolve_fa_account(cur, 'Asset_Disposal_Gain', '403', data.get('gain_account_id'), base_curr)
            lines.append((gain_acc, f"ربح استبعاد/بيع الأصل {fa['asset_code']}", DEC_0, gain_loss, DEC_0, gain_loss, cc_id))

        tot_dr, tot_cr = sum((ln[4] for ln in lines), DEC_0), sum((ln[5] for ln in lines), DEC_0)
        assert tot_dr == tot_cr and tot_dr > DEC_0, f"Unbalanced disposal entry: {tot_dr} != {tot_cr}"

        jv_id, jv_no = generate_id("JV"), get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
        hdr_dr = next(ln[0] for ln in lines if ln[4] > DEC_0)
        desc = f"استبعاد/بيع أصل ثابت {fa['asset_code']} - {fa['name']}"

        cur.execute("""
            INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'FixedAssetDisposal', %s, %s, 1.000000, 'Posted', %s, %s);
        """, (jv_id, jv_no, disp_date, desc, hdr_dr, fa['asset_account_id'], tot_dr, tot_dr, tot_dr, fa['id'], base_curr, notes or desc, active_user))
        insert_sorted_journal_lines(cur, jv_id, lines)
        cur.execute("""
            UPDATE public.fixed_assets
            SET status = 'Disposed', disposal_date = %s, disposal_proceeds = %s, disposal_gain_loss = %s,
                disposal_jv_id = %s, disposal_notes = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s;
        """, (disp_date, proceeds, gain_loss, jv_id, notes, fa['id']))
        refresh_chart_balances_atomic(cur)
        log_audit_event('fixed_assets', fa['id'], 'DISPOSE', old_values={'status': fa['status'], 'base_cost': str(cost), 'accumulated_depreciation': str(accum), 'net_book_value': str(nbv)}, new_values={'status': 'Disposed', 'sale_proceeds': str(proceeds), 'gain_loss': str(gain_loss), 'jv_no': jv_no}, user_id=active_user, document_no=jv_no, details=desc, cur=cur)
        return {'success': True, 'asset_id': fa['id'], 'asset_code': fa['asset_code'], 'status': 'Disposed', 'cost': cost, 'accumulated_depreciation': accum, 'net_book_value': nbv, 'sale_proceeds': proceeds, 'gain_loss': gain_loss, 'entry_no': jv_no}
