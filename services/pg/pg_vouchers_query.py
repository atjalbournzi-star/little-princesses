# services/pg/pg_vouchers_query.py
# Universal Financial Vouchers & Transactions Data Source - Ultra Fast Query Engine
from db_client import get_db_cursor, logger
from .db_pool import clean_num, clean_str, today_str


def get_vouchers(params=None, voucher_id=None):
    """استرجاع سريع ومطبّع ومفهرس للسندات المالية والمعاملات والقيود مع دفع LIMIT داخل الـ CTE"""
    vid = clean_str(voucher_id or (params.get('voucher_id') if isinstance(params, dict) else None))
    limit = int(clean_num(params.get('limit'), 100)) if (isinstance(params, dict) and params.get('limit')) else 100

    p_filter = 'WHERE (p.id = %s OR p.payment_no = %s OR p.reference_no = %s)' if vid else ''
    j_filter = 'AND (j.id = %s OR j.entry_no = %s OR j.ref_id = %s)' if vid else ''
    sql_params = (vid, vid, vid, limit, vid, vid, vid, limit, limit) if vid else (limit, limit, limit)

    query = f"""
    WITH p_base AS (
        SELECT p.*
        FROM payments p
        {p_filter}
        ORDER BY p.created_at DESC
        LIMIT %s
    ),
    p_data AS (
        SELECT
            p.id::text,
            p.payment_no::text AS v_no,
            p.payment_no::text AS voucher_no,
            p.payment_no::text AS payment_no,
            CASE
                WHEN p.payment_type IN ('Receipt', 'سند قبض', 'سند_قبض') THEN
                    CASE WHEN COALESCE(tgt.account_code, tgt_c.account_code) LIKE '301%%' OR p.notes LIKE '%%رأس مال%%' THEN 'إيداع رأس مال' ELSE 'سند قبض' END
                ELSE 'سند صرف'
            END AS v_type,
            CASE
                WHEN p.payment_type IN ('Receipt', 'سند قبض', 'سند_قبض') THEN
                    CASE WHEN COALESCE(tgt.account_code, tgt_c.account_code) LIKE '301%%' OR p.notes LIKE '%%رأس مال%%' THEN 'إيداع رأس مال' ELSE 'سند قبض' END
                ELSE 'سند صرف'
            END AS voucher_type,
            (p.payment_type IN ('Receipt', 'سند قبض', 'سند_قبض')) AS "isReceipt",
            (p.payment_type NOT IN ('Receipt', 'سند قبض', 'سند_قبض')) AS "isPayment",
            COALESCE(NULLIF(p.party_name, ''), c.name, s.name, '') AS party,
            COALESCE(NULLIF(p.party_name, ''), c.name, s.name, '') AS party_name,
            p.amount, p.currency, p.exchange_rate, p.base_amount,
            COALESCE(p.payment_method, 'نقد (كاش)') AS pay_method,
            p.date::text AS date, p.date::text AS date_created,
            COALESCE(p.notes, '') AS notes,
            CASE
                WHEN p_leaf.account_name IS NOT NULL THEN CONCAT(p_leaf.account_code, ' - ', p_leaf.account_name)
                WHEN COALESCE(acc.account_name, acc_c.account_name) IS NOT NULL THEN CONCAT(COALESCE(acc.account_code, acc_c.account_code), ' - ', COALESCE(acc.account_name, acc_c.account_name))
                ELSE COALESCE(p.account_id::text, '')
            END AS account,
            COALESCE(p_leaf.id, p.account_id::text) AS account_id,
            CASE
                WHEN COALESCE(tgt.account_name, tgt_c.account_name) IS NOT NULL THEN CONCAT(COALESCE(tgt.account_code, tgt_c.account_code), ' - ', COALESCE(tgt.account_name, tgt_c.account_name))
                ELSE COALESCE(p.target_account_id::text, '')
            END AS target_account,
            p.target_account_id::text AS target_acc,
            COALESCE(p.status, 'Confirmed') AS status,
            p.created_at
        FROM p_base p
        LEFT JOIN customers c ON p.customer_id = c.id
        LEFT JOIN suppliers s ON p.supplier_id = s.id
        LEFT JOIN chart_of_accounts acc ON acc.id = p.account_id
        LEFT JOIN chart_of_accounts acc_c ON acc.id IS NULL AND acc_c.account_code = p.account_id
        LEFT JOIN chart_of_accounts p_leaf ON (COALESCE(acc.is_group, acc_c.is_group) = TRUE AND p_leaf.parent_account_id = COALESCE(acc.id, acc_c.id) AND p_leaf.is_postable = TRUE AND (p_leaf.currency = p.currency OR p_leaf.account_code LIKE '101.1%%'))
        LEFT JOIN chart_of_accounts tgt ON tgt.id = p.target_account_id
        LEFT JOIN chart_of_accounts tgt_c ON tgt.id IS NULL AND tgt_c.account_code = p.target_account_id
    ),
    j_base AS (
        SELECT j.*
        FROM journal_entries j
        WHERE (j.entry_no IS NULL OR (j.entry_no NOT LIKE 'AUTO-VCH%%' AND j.entry_no NOT LIKE 'JV-PUR%%' AND j.entry_no NOT LIKE 'JV-PAY%%' AND j.entry_no NOT LIKE 'JV-ORD%%' AND j.entry_no NOT LIKE 'JV-EXP%%'))
          AND (j.ref_type IS NULL OR j.ref_type NOT IN ('Payment', 'Receipt', 'Purchase', 'Order', 'Expense'))
          {j_filter}
        ORDER BY j.created_at DESC
        LIMIT %s
    ),
    j_lines_agg AS (
        SELECT
            jl.entry_id,
            COUNT(*) FILTER (WHERE jl.debit > 0) AS dr_cnt,
            COUNT(*) FILTER (WHERE jl.credit > 0) AS cr_cnt,
            STRING_AGG(COALESCE(ca.account_code, jl.account_id), ' + ' ORDER BY COALESCE(ca.account_code, jl.account_id)) FILTER (WHERE jl.debit > 0) AS dr_codes,
            STRING_AGG(COALESCE(ca.account_code, jl.account_id), ' + ' ORDER BY COALESCE(ca.account_code, jl.account_id)) FILTER (WHERE jl.credit > 0) AS cr_codes
        FROM journal_entry_lines jl
        JOIN j_base jb ON jb.id = jl.entry_id
        LEFT JOIN chart_of_accounts ca ON ca.id = jl.account_id
        GROUP BY jl.entry_id
    ),
    j_data AS (
        SELECT
            j.id::text,
            j.entry_no::text AS v_no,
            j.entry_no::text AS voucher_no,
            j.entry_no::text AS payment_no,
            CASE WHEN COALESCE(jla.dr_cnt, 0) > 1 OR COALESCE(jla.cr_cnt, 0) > 1 THEN 'قيد مركب' ELSE 'قيد يومية' END AS v_type,
            CASE WHEN COALESCE(jla.dr_cnt, 0) > 1 OR COALESCE(jla.cr_cnt, 0) > 1 THEN 'قيد مركب' ELSE 'قيد يومية' END AS voucher_type,
            FALSE AS "isReceipt",
            FALSE AS "isPayment",
            COALESCE(NULLIF(j.description, ''), 'طرف عام') AS party,
            COALESCE(NULLIF(j.description, ''), 'طرف عام') AS party_name,
            j.amount, j.currency, j.exchange_rate, j.base_amount,
            'قيد محاسبي'::text AS pay_method,
            j.entry_date::text AS date, j.entry_date::text AS date_created,
            COALESCE(j.notes, j.description, '') AS notes,
            CASE
                WHEN COALESCE(jla.dr_cnt, 0) > 1 THEN CONCAT('مذكورين (', jla.dr_codes, ')')
                WHEN j_leaf.account_name IS NOT NULL THEN CONCAT(j_leaf.account_code, ' - ', j_leaf.account_name)
                WHEN COALESCE(deb.account_name, deb_c.account_name) IS NOT NULL THEN CONCAT(COALESCE(deb.account_code, deb_c.account_code), ' - ', COALESCE(deb.account_name, deb_c.account_name))
                ELSE COALESCE(j.debit_account_id::text, '')
            END AS account,
            COALESCE(j_leaf.id, j.debit_account_id::text) AS account_id,
            CASE
                WHEN COALESCE(jla.cr_cnt, 0) > 1 THEN CONCAT('مذكورين (', jla.cr_codes, ')')
                WHEN COALESCE(crd.account_name, crd_c.account_name) IS NOT NULL THEN CONCAT(COALESCE(crd.account_code, crd_c.account_code), ' - ', COALESCE(crd.account_name, crd_c.account_name))
                ELSE COALESCE(j.credit_account_id::text, '')
            END AS target_account,
            j.credit_account_id::text AS target_acc,
            COALESCE(j.status, 'Posted') AS status,
            j.created_at
        FROM j_base j
        LEFT JOIN j_lines_agg jla ON jla.entry_id = j.id
        LEFT JOIN chart_of_accounts deb ON deb.id = j.debit_account_id
        LEFT JOIN chart_of_accounts deb_c ON deb.id IS NULL AND deb_c.account_code = j.debit_account_id
        LEFT JOIN chart_of_accounts j_leaf ON (COALESCE(deb.is_group, deb_c.is_group) = TRUE AND j_leaf.parent_account_id = COALESCE(deb.id, deb_c.id) AND j_leaf.is_postable = TRUE AND (j_leaf.currency = j.currency OR j_leaf.account_code LIKE '101.1%%'))
        LEFT JOIN chart_of_accounts crd ON crd.id = j.credit_account_id
        LEFT JOIN chart_of_accounts crd_c ON crd.id IS NULL AND crd_c.account_code = j.credit_account_id
    )
    SELECT * FROM (
        SELECT * FROM p_data
        UNION ALL
        SELECT * FROM j_data
    ) combined
    ORDER BY created_at DESC
    LIMIT %s;
    """

    try:
        with get_db_cursor(commit=False) as cur:
            cur.execute(query, sql_params)
            rows = [dict(r) for r in cur.fetchall()]
    except Exception as e:
        logger.error(f"Vouchers query error: {e}")
        rows = []

    results = []
    for r in rows:
        amt = clean_num(r.get('amount'))
        rate = clean_num(r.get('exchange_rate'), 1.0)
        curr = clean_str(r.get('currency') or 'YER')
        base = clean_num(r.get('base_amount')) or (amt * rate)
        r['amount'] = amt
        r['exchange_rate'] = rate
        r['currency'] = curr
        r['base_amount'] = base
        r['date'] = str(r.get('date') or today_str())
        r['date_created'] = r['date']
        r['created_at'] = str(r.get('created_at') or '')
        results.append(r)

    return results


def get_voucher_card_data(voucher_id):
    """استعلام مباشر وفوري لبيانات بطاقة السند المطلوبة فقط للطباعة والمعاينة"""
    import hashlib
    from decimal import Decimal
    from domains.accounting.tafqeet import tafqeet_arabic
    v_clean = clean_str(voucher_id)
    if not v_clean:
        return {'success': False, 'error': 'Voucher ID is required'}
    vouchers = get_vouchers(voucher_id=v_clean)
    if not vouchers:
        return {'success': False, 'error': 'Voucher not found'}
    v = vouchers[0]
    v_no, v_type = v.get('v_no') or '', v.get('v_type') or ''
    is_r, curr = v.get('isReceipt', True), clean_str(v.get('currency') or 'YER').upper()
    curr_label = {'YER': 'ريال يمني', 'SAR': 'ريال سعودي', 'USD': 'دولار أمريكي'}.get(curr, curr)
    amt_num = clean_num(v.get('amount'))
    amt_dec = Decimal(str(amt_num))
    fmt_amt = f"{amt_num:,.2f}".replace('.00', '')
    date_str = v.get('date') or ''
    verify_hash = hashlib.sha256(f"{v_no}|{amt_dec}|{curr}|{date_str}".encode('utf-8')).hexdigest()[:12].upper()
    return {
        'success': True, 'voucher_no': v_no, 'voucher_type': v_type,
        'is_receipt': is_r, 'party_name': v.get('party') or '',
        'party_title': 'المقبوض منه' if is_r else 'المدفوع لأمره',
        'badge_label': f"سند مالي معتمد  {v_type}" if v_type else 'سند مالي معتمد',
        'amount': float(amt_dec), 'formatted_amount': fmt_amt, 'written_amount': tafqeet_arabic(amt_dec, curr),
        'currency': curr, 'currency_label': curr_label, 'pay_method': v.get('pay_method') or '',
        'date': date_str, 'notes': v.get('notes') or '',
        'account': v.get('account') or '', 'target_account': v.get('target_account') or '',
        'verify_hash': f"LP-{verify_hash}",
        'qr_payload': f"LP-ERP:VERIFY|{v_no}|{v_type}|{amt_dec}|{curr}|{date_str}|{verify_hash}"
    }
