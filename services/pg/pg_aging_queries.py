# services/pg/pg_aging_queries.py
# Single-Trip Optimized SQL Queries for AR (ACC-104) & AP (ACC-201) 5-Bucket Aging (<= 220 lines)

AR_AGING_SQL = """
WITH open_inv AS (
    SELECT
        o.customer_id AS party_id,
        COALESCE(c.name, 'عميل عام') AS party_name,
        c.credit_limit,
        COALESCE(c.payment_terms_days, 0) AS payment_terms_days,
        (%s::date - COALESCE(o.due_date, (o.order_date + COALESCE(c.payment_terms_days, 0))::date)) AS days_overdue,
        GREATEST(0::numeric, ROUND(
            (COALESCE(o.total_amount, 0) - COALESCE(o.paid_amount, 0))
            * CASE WHEN COALESCE(o.exchange_rate, 0) > 0 THEN o.exchange_rate ELSE 1 END, 4
        )) AS open_base
    FROM public.orders o
    LEFT JOIN public.customers c ON c.id = o.customer_id
    WHERE o.order_date <= %s::date
      AND LOWER(COALESCE(o.status, '')) NOT IN ('cancelled', 'returned', 'ملغي', 'ملغى', 'مرتجع')
      AND (
          LOWER(COALESCE(o.status, '')) IN ('delivered', 'completed', 'مسلم', 'تم التسليم')
          OR LOWER(COALESCE(o.production_status, '')) IN ('delivered', 'completed', 'مسلم', 'تم التسليم')
          OR o.order_no LIKE 'POS-%%'
      )
),
unalloc AS (
    SELECT
        p.customer_id AS party_id,
        SUM(GREATEST(0::numeric, COALESCE(p.base_amount, 0) - COALESCE(pa.alloc_base, 0))) AS unalloc_base
    FROM public.payments p
    LEFT JOIN (
        SELECT payment_id, SUM(allocated_base_amount) AS alloc_base
        FROM public.payment_allocations WHERE invoice_type = 'order' GROUP BY payment_id
    ) pa ON pa.payment_id = p.id
    WHERE p.date <= %s::date
      AND p.payment_type IN ('Receipt', 'سند_قبض')
      AND LOWER(COALESCE(p.status, '')) NOT IN ('cancelled', 'reversed')
      AND p.target_account_id = %s
      AND (p.order_id IS NULL OR pa.payment_id IS NOT NULL)
    GROUP BY p.customer_id
),
inv_agg AS (
    SELECT
        party_id, MAX(party_name) AS party_name, MAX(credit_limit) AS credit_limit,
        MAX(payment_terms_days) AS payment_terms_days,
        COALESCE(SUM(CASE WHEN days_overdue <= 0 THEN open_base ELSE 0 END), 0) AS current,
        COALESCE(SUM(CASE WHEN days_overdue BETWEEN 1 AND 30 THEN open_base ELSE 0 END), 0) AS days_1_30,
        COALESCE(SUM(CASE WHEN days_overdue BETWEEN 31 AND 60 THEN open_base ELSE 0 END), 0) AS days_31_60,
        COALESCE(SUM(CASE WHEN days_overdue BETWEEN 61 AND 90 THEN open_base ELSE 0 END), 0) AS days_61_90,
        COALESCE(SUM(CASE WHEN days_overdue > 90 THEN open_base ELSE 0 END), 0) AS days_90_plus
    FROM open_inv WHERE open_base > 0 GROUP BY party_id
)
SELECT
    COALESCE(i.party_id, u.party_id) AS party_id,
    COALESCE(i.party_name, c.name, 'عميل عام') AS party_name,
    COALESCE(i.credit_limit, c.credit_limit) AS credit_limit,
    COALESCE(i.payment_terms_days, c.payment_terms_days, 0) AS payment_terms_days,
    COALESCE(i.current, 0) AS current, COALESCE(i.days_1_30, 0) AS days_1_30,
    COALESCE(i.days_31_60, 0) AS days_31_60, COALESCE(i.days_61_90, 0) AS days_61_90,
    COALESCE(i.days_90_plus, 0) AS days_90_plus, COALESCE(u.unalloc_base, 0) AS unallocated_credits
FROM inv_agg i
FULL OUTER JOIN unalloc u ON u.party_id = i.party_id
LEFT JOIN public.customers c ON c.id = COALESCE(i.party_id, u.party_id)
WHERE (COALESCE(i.current,0)+COALESCE(i.days_1_30,0)+COALESCE(i.days_31_60,0)+COALESCE(i.days_61_90,0)+COALESCE(i.days_90_plus,0)) > 0
   OR COALESCE(u.unalloc_base, 0) > 0
ORDER BY party_id ASC;
"""

AP_AGING_SQL = """
WITH alloc_ap AS (
    SELECT pa.invoice_id, SUM(pa.allocated_base_amount) AS paid_base
    FROM public.payment_allocations pa
    JOIN public.payments p ON p.id = pa.payment_id
    WHERE pa.invoice_type = 'purchase' AND p.date <= %s::date
      AND LOWER(COALESCE(p.status, '')) NOT IN ('cancelled', 'reversed')
    GROUP BY pa.invoice_id
),
leg_ap AS (
    SELECT p.invoice_id, SUM(p.base_amount) AS paid_base
    FROM public.payments p
    WHERE p.invoice_id IS NOT NULL AND p.date <= %s::date
      AND p.payment_type IN ('Payment', 'سند_صرف')
      AND LOWER(COALESCE(p.status, '')) NOT IN ('cancelled', 'reversed')
      AND NOT EXISTS (SELECT 1 FROM public.payment_allocations pa WHERE pa.payment_id = p.id)
    GROUP BY p.invoice_id
),
ret_ap AS (
    SELECT reference_id AS purchase_id, COALESCE(SUM(ABS(total_cost)), 0) AS ret_base
    FROM public.inventory_transactions
    WHERE transaction_type = 'PURCHASE_RETURN' AND transaction_date <= %s::date
    GROUP BY reference_id
),
open_inv AS (
    SELECT
        pur.supplier_id AS party_id,
        COALESCE(s.name, pur.supplier_name, 'مورد عام') AS party_name,
        s.credit_limit,
        COALESCE(s.payment_terms_days, 0) AS payment_terms_days,
        (%s::date - COALESCE(pur.due_date, (pur.invoice_date + COALESCE(s.payment_terms_days, 0))::date)) AS days_overdue,
        GREATEST(0::numeric, ROUND(
            COALESCE(pur.grand_total_yer, 0) - COALESCE(rt.ret_base, 0)
            - COALESCE(al.paid_base, 0) - COALESCE(lg.paid_base, 0), 4
        )) AS open_base
    FROM public.purchases pur
    LEFT JOIN public.suppliers s ON s.id = pur.supplier_id
    LEFT JOIN alloc_ap al ON al.invoice_id = pur.id
    LEFT JOIN leg_ap lg ON lg.invoice_id = pur.id
    LEFT JOIN ret_ap rt ON rt.purchase_id = pur.id
    WHERE pur.invoice_date <= %s::date
      AND LOWER(COALESCE(pur.receipt_status, '')) NOT IN ('cancelled', 'ملغي', 'ملغى')
),
unalloc AS (
    SELECT
        p.supplier_id AS party_id,
        SUM(GREATEST(0::numeric, COALESCE(p.base_amount, 0) - COALESCE(pa.alloc_base, 0))) AS unalloc_base
    FROM public.payments p
    LEFT JOIN (
        SELECT payment_id, SUM(allocated_base_amount) AS alloc_base
        FROM public.payment_allocations WHERE invoice_type = 'purchase' GROUP BY payment_id
    ) pa ON pa.payment_id = p.id
    WHERE p.date <= %s::date
      AND p.payment_type IN ('Payment', 'سند_صرف')
      AND LOWER(COALESCE(p.status, '')) NOT IN ('cancelled', 'reversed')
      AND p.target_account_id = %s
      AND (p.invoice_id IS NULL OR pa.payment_id IS NOT NULL)
    GROUP BY p.supplier_id
),
inv_agg AS (
    SELECT
        party_id, MAX(party_name) AS party_name, MAX(credit_limit) AS credit_limit,
        MAX(payment_terms_days) AS payment_terms_days,
        COALESCE(SUM(CASE WHEN days_overdue <= 0 THEN open_base ELSE 0 END), 0) AS current,
        COALESCE(SUM(CASE WHEN days_overdue BETWEEN 1 AND 30 THEN open_base ELSE 0 END), 0) AS days_1_30,
        COALESCE(SUM(CASE WHEN days_overdue BETWEEN 31 AND 60 THEN open_base ELSE 0 END), 0) AS days_31_60,
        COALESCE(SUM(CASE WHEN days_overdue BETWEEN 61 AND 90 THEN open_base ELSE 0 END), 0) AS days_61_90,
        COALESCE(SUM(CASE WHEN days_overdue > 90 THEN open_base ELSE 0 END), 0) AS days_90_plus
    FROM open_inv WHERE open_base > 0 GROUP BY party_id
)
SELECT
    COALESCE(i.party_id, u.party_id) AS party_id,
    COALESCE(i.party_name, s.name, 'مورد عام') AS party_name,
    COALESCE(i.credit_limit, s.credit_limit) AS credit_limit,
    COALESCE(i.payment_terms_days, s.payment_terms_days, 0) AS payment_terms_days,
    COALESCE(i.current, 0) AS current, COALESCE(i.days_1_30, 0) AS days_1_30,
    COALESCE(i.days_31_60, 0) AS days_31_60, COALESCE(i.days_61_90, 0) AS days_61_90,
    COALESCE(i.days_90_plus, 0) AS days_90_plus, COALESCE(u.unalloc_base, 0) AS unallocated_credits
FROM inv_agg i
FULL OUTER JOIN unalloc u ON u.party_id = i.party_id
LEFT JOIN public.suppliers s ON s.id = COALESCE(i.party_id, u.party_id)
WHERE (COALESCE(i.current,0)+COALESCE(i.days_1_30,0)+COALESCE(i.days_31_60,0)+COALESCE(i.days_61_90,0)+COALESCE(i.days_90_plus,0)) > 0
   OR COALESCE(u.unalloc_base, 0) > 0
ORDER BY party_id ASC;
"""


def query_ar_aging_rows(cur, as_of_date, ar_acc):
    cur.execute(AR_AGING_SQL, (as_of_date, as_of_date, as_of_date, ar_acc))
    return cur.fetchall() or []


def query_ap_aging_rows(cur, as_of_date, ap_acc):
    cur.execute(AP_AGING_SQL, (as_of_date, as_of_date, as_of_date, as_of_date, as_of_date, as_of_date, ap_acc))
    return cur.fetchall() or []
