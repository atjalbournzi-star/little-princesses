-- sql/audit/reconciliation_queries.sql
-- Permanent Read-Only CPA & DBA Periodic Reconciliation Suite (Little_Princesses_ERP)

-- === Q1: Double-Entry Journal Balance (Must be 0.0000) ===
SELECT
    'Q1_DOUBLE_ENTRY' AS check_code,
    COALESCE(SUM(COALESCE(l.debit_base, l.debit, 0)), 0) AS total_debit_yer,
    COALESCE(SUM(COALESCE(l.credit_base, l.credit, 0)), 0) AS total_credit_yer,
    ABS(
        COALESCE(SUM(COALESCE(l.debit_base, l.debit, 0)), 0)
        - COALESCE(SUM(COALESCE(l.credit_base, l.credit, 0)), 0)
    ) AS diff_yer
FROM public.journal_entry_lines l
JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
WHERE j.status IN ('Posted', 'Reversed');

-- === Q2: Balance Sheet Equation (Assets = Liabilities + Equity + Net Profit) ===
WITH sums AS (
    SELECT
        COALESCE(SUM(CASE WHEN TRIM(account_type) = 'أصول' THEN (CASE WHEN LOWER(COALESCE(normal_balance, 'Debit')) IN ('credit', 'دائن') THEN -current_balance ELSE current_balance END) ELSE 0 END), 0) AS assets,
        COALESCE(SUM(CASE WHEN TRIM(account_type) = 'خصوم' THEN (CASE WHEN LOWER(COALESCE(normal_balance, 'Credit')) IN ('debit', 'مدين') THEN -current_balance ELSE current_balance END) ELSE 0 END), 0) AS liabilities,
        COALESCE(SUM(CASE WHEN TRIM(account_type) = 'حقوق ملكية' THEN (CASE WHEN LOWER(COALESCE(normal_balance, 'Credit')) IN ('debit', 'مدين') THEN -current_balance ELSE current_balance END) ELSE 0 END), 0) AS equity,
        COALESCE(SUM(CASE WHEN TRIM(account_type) = 'إيرادات' THEN (CASE WHEN LOWER(COALESCE(normal_balance, 'Credit')) IN ('debit', 'مدين') THEN -current_balance ELSE current_balance END) ELSE 0 END), 0) AS revenue,
        COALESCE(SUM(CASE WHEN TRIM(account_type) IN ('مصروفات', 'تكلفة المبيعات') THEN (CASE WHEN LOWER(COALESCE(normal_balance, 'Debit')) IN ('credit', 'دائن') THEN -current_balance ELSE current_balance END) ELSE 0 END), 0) AS expenses
    FROM public.chart_of_accounts
    WHERE is_group = FALSE
)
SELECT
    'Q2_BALANCE_SHEET' AS check_code,
    assets,
    (liabilities + equity + (revenue - expenses)) AS right_side,
    ABS(assets - (liabilities + equity + (revenue - expenses))) AS diff_yer
FROM sums;

-- === Q3: Customers AR Sub-Ledger vs GL (ACC-104) ===
SELECT
    'Q3_CUSTOMERS_AR' AS check_code,
    (SELECT COALESCE(SUM(current_balance), 0) FROM public.customers) AS subledger_yer,
    (
        SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0)
        FROM public.journal_entry_lines l
        JOIN public.journal_entries j ON l.entry_id = j.id
        WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = 'ACC-104'
    ) AS gl_yer,
    (
        (SELECT COALESCE(SUM(current_balance), 0) FROM public.customers)
        - (
            SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0)
            FROM public.journal_entry_lines l
            JOIN public.journal_entries j ON l.entry_id = j.id
            WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = 'ACC-104'
        )
    ) AS diff_yer;

-- === Q4: Suppliers AP Sub-Ledger vs GL (ACC-201) ===
SELECT
    'Q4_SUPPLIERS_AP' AS check_code,
    (SELECT COALESCE(SUM(current_balance), 0) FROM public.suppliers) AS subledger_val,
    (
        SELECT COALESCE(SUM(l.credit_base - l.debit_base), 0)
        FROM public.journal_entry_lines l
        JOIN public.journal_entries j ON l.entry_id = j.id
        WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = 'ACC-201'
    ) AS gl_yer,
    (
        (SELECT COALESCE(SUM(current_balance), 0) FROM public.suppliers)
        - (
            SELECT COALESCE(SUM(l.credit_base - l.debit_base), 0)
            FROM public.journal_entry_lines l
            JOIN public.journal_entries j ON l.entry_id = j.id
            WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = 'ACC-201'
        )
    ) AS diff_val;

-- === Q5: Physical Inventory Valuation vs GL (105% excl. WIP ACC-105-05) ===
WITH inv_sub AS (
    SELECT COALESCE(
        NULLIF((SELECT COALESCE(SUM(ws.quantity * COALESCE(i.unit_cost, 0)), 0)
                FROM public.warehouse_stock ws JOIN public.inventory i ON ws.inventory_id = i.id), 0),
        (SELECT COALESCE(SUM(quantity * COALESCE(unit_cost, 0)), 0) FROM public.inventory)
    ) AS sub_val
),
inv_gl AS (
    SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0) AS gl_val
    FROM public.journal_entry_lines l
    JOIN public.journal_entries j ON l.entry_id = j.id
    JOIN public.chart_of_accounts a ON l.account_id = a.id
    WHERE j.status IN ('Posted', 'Reversed')
      AND a.account_code LIKE '105%'
      AND a.id <> 'ACC-105-05'
      AND a.is_group = FALSE
)
SELECT 'Q5_INVENTORY_VAL' AS check_code, s.sub_val, g.gl_val, (s.sub_val - g.gl_val) AS diff_yer
FROM inv_sub s, inv_gl g;

-- === Q6: IAS 2 WIP Active Production Orders vs GL (ACC-105-05) ===
SELECT
    'Q6_IAS2_WIP' AS check_code,
    (
        SELECT COALESCE(SUM(
            COALESCE(wip_material_cost, 0) + COALESCE(wip_labor_cost, 0)
            + COALESCE(wip_overhead_cost, 0) - COALESCE(wip_cleared_amount, 0)
        ), 0)
        FROM public.production_orders
        WHERE status NOT IN ('Cancelled')
    ) AS subledger_yer,
    (
        SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0)
        FROM public.journal_entry_lines l
        JOIN public.journal_entries j ON l.entry_id = j.id
        WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = 'ACC-105-05'
    ) AS gl_yer;

-- === Q7: Unpaid Piece-Rate Wages vs Accrued Liability (ACC-203) ===
SELECT
    'Q7_PIECE_RATES' AS check_code,
    (
        SELECT COALESCE(SUM(piece_rate_amount * pieces_count), 0)
        FROM public.piece_rate_logs
        WHERE payment_status IN ('unpaid', 'pending', 'approved', 'Accrued')
    ) AS subledger_yer,
    (
        SELECT COALESCE(SUM(l.credit_base - l.debit_base), 0)
        FROM public.journal_entry_lines l
        JOIN public.journal_entries j ON l.entry_id = j.id
        WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = 'ACC-203'
    ) AS gl_yer;

-- === Q8: Unbalanced Individual Journal Entries Detector (Expect 0) ===
SELECT 'Q8_UNBALANCED_ENTRIES' AS check_code, COUNT(*) AS violation_count
FROM (
    SELECT l.entry_id
    FROM public.journal_entry_lines l
    JOIN public.journal_entries j ON l.entry_id = j.id
    WHERE j.status IN ('Posted', 'Reversed')
    GROUP BY l.entry_id
    HAVING ABS(SUM(COALESCE(l.debit_base, 0)) - SUM(COALESCE(l.credit_base, 0))) > 0.0001
) t;

-- === Q9: Critical Financial/Inventory FK Delete Rule Check (Expect 0 CASCADE) ===
SELECT 'Q9_FK_CASCADE_CHECK' AS check_code, COUNT(*) AS violation_count
FROM pg_constraint
WHERE contype = 'f'
  AND conrelid::regclass::text IN ('warehouse_stock', 'inventory_transactions', 'employee_advances')
  AND confdeltype = 'c';

-- === Q10: Floating-Point Column Detector in Public Schema (Expect 0) ===
SELECT 'Q10_FLOAT_COLUMNS' AS check_code, COUNT(*) AS violation_count
FROM information_schema.columns
WHERE table_schema = 'public'
  AND data_type IN ('real', 'double precision');
