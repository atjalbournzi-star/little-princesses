# services/pg/pg_fixed_assets.py
# IAS 16 Fixed Assets Acquisition & Monthly Straight-Line Depreciation Engine (Decimal 0.0001)

import calendar
from decimal import Decimal
from .db_pool import get_db_cursor, execute_query, clean_str, generate_id, today_str
from .decimal_math import DEC_0, DEC_6, to_dec, resolve_base_currency
from .account_resolver import resolve_account_id, resolve_cash_account_by_currency, resolve_exchange_rate, resolve_leaf_account
from .journal_lines_helper import insert_sorted_journal_lines
from .pg_sequences import get_next_sequence_number
from .pg_audit import log_audit_event, get_active_user_context, resolve_active_user_id
from .pg_delivery_cogs import refresh_chart_balances_atomic
from services.security import assert_period_open


def resolve_fa_account(cur, category, fallback_code, raw_input=None, currency=None):
    if raw_input:
        acc = resolve_account_id(cur, raw_input, currency=currency)
        if acc:
            return resolve_leaf_account(cur, acc, currency)
    cur.execute("""
        SELECT id FROM public.chart_of_accounts
        WHERE is_postable = TRUE AND is_active = TRUE AND (account_category ILIKE %s OR account_code = %s)
        ORDER BY level DESC, account_code ASC LIMIT 1;
    """, (category, fallback_code))
    row = cur.fetchone()
    if not row:
        raise ValueError(f"الحساب المحاسبي المطلوب للأصول الثابتة غير موجود ({category} / {fallback_code})")
    return row['id']


def get_fixed_assets(params=None):
    params = params or {}
    status = clean_str(params.get('status') or '')
    where_sql, args = ("WHERE fa.status = %s", (status,)) if status else ("", ())
    rows = execute_query(f"""
        SELECT fa.*, (SELECT COUNT(*) FROM public.asset_depreciation_entries d WHERE d.asset_id = fa.id AND d.status = 'Posted') AS posted_months
        FROM public.fixed_assets fa {where_sql} ORDER BY fa.created_at DESC, fa.asset_code ASC;
    """, params=args, fetch_all=True) or []
    for r in rows:
        for k in ('acquisition_date', 'depreciation_start_date', 'disposal_date', 'created_at', 'updated_at'):
            if r.get(k) is not None:
                r[k] = str(r[k])
    return rows


def acquire_fixed_asset(payload):
    """تسجيل اقتناء أصل ثابت وترحيل قيد الرسملة (من حـ/ الأصول الثابتة إلى حـ/ النقدية أو البنك أو الموردين)"""
    data = payload.get('data') or payload
    name = clean_str(data.get('name') or data.get('asset_name') or '')
    if not name:
        raise ValueError("اسم الأصل الثابت مطلوب")
    cost = to_dec(data.get('acquisition_cost') if data.get('acquisition_cost') is not None else data.get('cost'))
    salvage = to_dec(data.get('salvage_value') or 0)
    try: life_m = int(data.get('useful_life_months') or 0)
    except Exception: life_m = 0
    if cost <= DEC_0:
        raise ValueError("تكلفة اقتناء الأصل الثابت يجب أن تكون أكبر من الصفر")
    if salvage < DEC_0 or salvage >= cost:
        raise ValueError("القيمة التخريدية يجب أن تكون غير سالبة وأقل من تكلفة الأصل")
    if life_m <= 0:
        raise ValueError("العمر الإنتاجي للأصل بالأشهر يجب أن يكون أكبر من الصفر")

    acq_date = clean_str(data.get('acquisition_date') or data.get('date')) or today_str()
    dep_start = clean_str(data.get('depreciation_start_date')) or acq_date
    category, notes = clean_str(data.get('category') or 'ماكينات ومعدات'), clean_str(data.get('notes') or '')
    cc_id = clean_str(data.get('cost_center_id') or '') or None
    srv_uid = get_active_user_context() or clean_str(data.get('user_id') or data.get('created_by') or '')

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, acq_date)
        base_curr = resolve_base_currency(cur)
        curr = clean_str(data.get('currency') or base_curr) or base_curr
        rate = to_dec(resolve_exchange_rate(cur, curr, float(to_dec(data.get('exchange_rate') or 1))), DEC_6)
        rate = rate if rate > DEC_0 else Decimal('1.000000')
        base_cost = cost if curr == base_curr else to_dec(cost * rate)
        base_salvage = salvage if curr == base_curr else to_dec(salvage * rate)
        active_user = resolve_active_user_id(cur, srv_uid)

        asset_acc = resolve_fa_account(cur, 'Fixed_Assets', '106', data.get('asset_account_id'), base_curr)
        accum_acc = resolve_fa_account(cur, 'Accumulated_Depreciation', '108', data.get('accum_depr_account_id'), base_curr)
        depr_exp_acc = resolve_fa_account(cur, 'Depreciation_Expense', '507', data.get('depr_expense_account_id'), base_curr)
        pay_in = data.get('payment_account_id') or data.get('source_account_id')
        pay_acc = resolve_leaf_account(cur, resolve_account_id(cur, pay_in, currency=curr) or resolve_cash_account_by_currency(cur, curr), curr)

        asset_code = get_next_sequence_number(cur, 'FA', fallback_prefix='FA-')
        jv_no, jv_id = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-'), generate_id("JV")
        desc = f"شراء واقتناء أصل ثابت {asset_code}: {name}"

        cur.execute("""
            INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'FixedAssetPurchase', %s, %s, %s, 'Posted', %s, %s);
        """, (jv_id, jv_no, acq_date, desc, asset_acc, pay_acc, cost, cost, base_cost, asset_code, curr, rate, notes or desc, active_user))
        insert_sorted_journal_lines(cur, jv_id, [
            (asset_acc, f"رسملة أصل ثابت - {name} ({asset_code})", cost, DEC_0, base_cost, DEC_0, cc_id),
            (pay_acc, f"سداد/التزام شراء أصل ثابت - {asset_code}", DEC_0, cost, DEC_0, base_cost, cc_id),
        ])
        cur.execute("""
            INSERT INTO public.fixed_assets (id, asset_code, name, category, acquisition_date, depreciation_start_date,
                acquisition_cost, salvage_value, useful_life_months, depreciation_method, currency, exchange_rate,
                base_cost, base_salvage_value, accumulated_depreciation, net_book_value, asset_account_id,
                accum_depr_account_id, depr_expense_account_id, payment_account_id, cost_center_id,
                acquisition_jv_id, status, notes, created_by)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'STRAIGHT_LINE', %s, %s, %s, %s, 0.0000, %s, %s, %s, %s, %s, %s, %s, 'Active', %s, %s)
            RETURNING *;
        """, (asset_code, asset_code, name, category, acq_date, dep_start, cost, salvage, life_m, curr, rate,
              base_cost, base_salvage, base_cost, asset_acc, accum_acc, depr_exp_acc, pay_acc, cc_id, jv_id, notes, active_user))
        res = dict(cur.fetchone())
        refresh_chart_balances_atomic(cur)
        log_audit_event('fixed_assets', asset_code, 'INSERT', new_values={'asset_code': asset_code, 'name': name, 'base_cost': str(base_cost), 'salvage': str(base_salvage), 'life_months': life_m, 'jv_no': jv_no}, user_id=active_user, document_no=asset_code, details=desc, cur=cur)
        res['entry_no'] = jv_no
        return res


def run_monthly_depreciation(payload):
    """تشغيل الإهلاك الشهري بالقسط الثابت (IAS 16) بسقف (التكلفة - القيمة التخريدية) ومنع التكرار"""
    data = payload.get('data') or payload
    period_key = clean_str(data.get('period_key') or data.get('period') or '')
    if not period_key or len(period_key) != 7 or '-' not in period_key:
        raise ValueError("رمز الفترة الشهرية (period_key) مطلوب بصيغة YYYY-MM")
    yr, mo = int(period_key[:4]), int(period_key[5:7])
    dep_date = clean_str(data.get('depreciation_date') or data.get('date')) or f"{yr:04d}-{mo:02d}-{calendar.monthrange(yr, mo)[1]:02d}"
    target_asset = clean_str(data.get('asset_id') or data.get('asset_code') or '')
    srv_uid = get_active_user_context() or clean_str(data.get('user_id') or data.get('created_by') or '')

    with get_db_cursor(commit=True) as cur:
        assert_period_open(cur, dep_date)
        base_curr, active_user = resolve_base_currency(cur), resolve_active_user_id(cur, srv_uid)
        if target_asset:
            cur.execute("SELECT * FROM public.fixed_assets WHERE (id = %s OR asset_code = %s) AND status IN ('Active', 'Fully_Depreciated') FOR UPDATE;", (target_asset, target_asset))
        else:
            cur.execute("SELECT * FROM public.fixed_assets WHERE status = 'Active' AND depreciation_start_date <= %s::date ORDER BY asset_code ASC FOR UPDATE;", (dep_date,))
        assets = [dict(r) for r in (cur.fetchall() or [])]

        posted, skipped = [], []
        for fa in assets:
            cur.execute("SELECT id FROM public.asset_depreciation_entries WHERE asset_id = %s AND period_key = %s AND status = 'Posted' LIMIT 1;", (fa['id'], period_key))
            if cur.fetchone():
                if target_asset:
                    raise ValueError(f"تم احتساب وترحيل إهلاك الأصل ({fa['asset_code']}) للفترة ({period_key}) مسبقاً")
                skipped.append({'asset_code': fa['asset_code'], 'reason': 'already_posted'})
                continue

            base_cost, base_salv, accum = to_dec(fa['base_cost']), to_dec(fa['base_salvage_value']), to_dec(fa['accumulated_depreciation'])
            depreciable = to_dec(base_cost - base_salv)
            remaining = to_dec(depreciable - accum)
            if remaining <= DEC_0:
                if fa['status'] != 'Fully_Depreciated':
                    cur.execute("UPDATE public.fixed_assets SET status = 'Fully_Depreciated', updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (fa['id'],))
                skipped.append({'asset_code': fa['asset_code'], 'reason': 'fully_depreciated'})
                continue

            cur.execute("SELECT COUNT(*) AS cnt FROM public.asset_depreciation_entries WHERE asset_id = %s AND status = 'Posted';", (fa['id'],))
            posted_cnt, life_m = int(cur.fetchone()['cnt']), int(fa['useful_life_months'])
            monthly = to_dec(depreciable / Decimal(life_m))
            dep_amt = remaining if (posted_cnt + 1 >= life_m or monthly >= remaining) else monthly
            new_accum, new_nbv = to_dec(accum + dep_amt), to_dec(base_cost - to_dec(accum + dep_amt))
            new_status = 'Fully_Depreciated' if new_accum >= depreciable else 'Active'

            dep_id, jv_id = generate_id("DEP"), generate_id("JV")
            jv_no = get_next_sequence_number(cur, 'JV', fallback_prefix='JV-')
            desc = f"قيد إهلاك شهري ({period_key}) للأصل {fa['asset_code']} - {fa['name']}"

            cur.execute("""
                INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id,
                    amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate, status, notes, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'AssetDepreciation', %s, %s, 1.000000, 'Posted', %s, %s);
            """, (jv_id, jv_no, dep_date, desc, fa['depr_expense_account_id'], fa['accum_depr_account_id'], dep_amt, dep_amt, dep_amt, dep_id, base_curr, desc, active_user))
            insert_sorted_journal_lines(cur, jv_id, [
                (fa['depr_expense_account_id'], f"مصروف إهلاك {fa['asset_code']} ({period_key})", dep_amt, DEC_0, dep_amt, DEC_0, fa.get('cost_center_id')),
                (fa['accum_depr_account_id'], f"مجمع إهلاك {fa['asset_code']} ({period_key})", DEC_0, dep_amt, DEC_0, dep_amt, fa.get('cost_center_id')),
            ])
            cur.execute("""
                INSERT INTO public.asset_depreciation_entries (id, asset_id, period_key, depreciation_date, amount,
                    accumulated_after, net_book_value_after, journal_entry_id, status, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'Posted', %s);
            """, (dep_id, fa['id'], period_key, dep_date, dep_amt, new_accum, new_nbv, jv_id, active_user))
            cur.execute("UPDATE public.fixed_assets SET accumulated_depreciation = %s, net_book_value = %s, status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;", (new_accum, new_nbv, new_status, fa['id']))
            log_audit_event('fixed_assets', fa['id'], 'DEPRECIATE', old_values={'accumulated_depreciation': str(accum), 'net_book_value': str(to_dec(fa['net_book_value']))}, new_values={'period_key': period_key, 'amount': str(dep_amt), 'accumulated_depreciation': str(new_accum), 'net_book_value': str(new_nbv), 'status': new_status, 'jv_no': jv_no}, user_id=active_user, document_no=jv_no, details=desc, cur=cur)
            posted.append({'asset_id': fa['id'], 'asset_code': fa['asset_code'], 'period_key': period_key, 'amount': dep_amt, 'accumulated_after': new_accum, 'net_book_value_after': new_nbv, 'status': new_status, 'entry_no': jv_no})

        if posted:
            refresh_chart_balances_atomic(cur)
        return {'success': True, 'period_key': period_key, 'posted_count': len(posted), 'skipped_count': len(skipped), 'entries': posted, 'skipped': skipped}
