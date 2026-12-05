# services/pg/chart_balance_cascade.py
# Pure leaf module for hierarchical chart_of_accounts balance cascade & atomic sync
# Architectural Standards: Strictly <= 220 lines per file (zero sibling imports)


def cascade_account_balances(cur):
    """تحديث الأرصدة التجميعية للحسابات الأبوية تصاعدياً من المستوى الأدنى للأعلى"""
    cur.execute("UPDATE chart_of_accounts SET current_balance = 0.0 WHERE is_group = TRUE;")
    cur.execute("SELECT DISTINCT level FROM chart_of_accounts WHERE is_group = TRUE AND level IS NOT NULL ORDER BY level DESC;")
    levels = [r['level'] for r in cur.fetchall() if r.get('level') is not None]
    for lvl in levels:
        cur.execute("""
            UPDATE chart_of_accounts p
            SET current_balance = COALESCE((
                SELECT SUM(c.current_balance)
                FROM chart_of_accounts c
                WHERE (c.parent_account_code = p.account_code OR c.parent_account_id = p.id) AND c.id != p.id
            ), 0.0)
            WHERE p.level = %s AND p.is_group = TRUE;
        """, (lvl,))


def refresh_chart_balances_atomic(cur):
    """مزامنة واحتساب أرصدة الحسابات التفصيلية والتجميعية من قيود اليومية المعتمدة حصراً"""
    cur.execute("""
        WITH line_totals AS (
            SELECT
                l.account_id,
                COALESCE(SUM(l.debit_base), 0.0000) AS total_debit,
                COALESCE(SUM(l.credit_base), 0.0000) AS total_credit
            FROM journal_entry_lines l
            JOIN journal_entries j ON l.entry_id = j.id
            WHERE j.status IN ('Posted', 'Reversed')
            GROUP BY l.account_id
        ),
        leaf_calc AS (
            SELECT c.id,
                   ROUND(COALESCE(c.opening_balance, 0.0) +
                   CASE WHEN c.normal_balance = 'Credit'
                        THEN (COALESCE(m.total_credit, 0.0) - COALESCE(m.total_debit, 0.0))
                        ELSE (COALESCE(m.total_debit, 0.0) - COALESCE(m.total_credit, 0.0))
                   END, 4) AS calc_balance
            FROM chart_of_accounts c
            LEFT JOIN line_totals m ON m.account_id = c.id
            WHERE c.is_group = FALSE OR c.is_group IS NULL
        )
        UPDATE chart_of_accounts
        SET current_balance = leaf_calc.calc_balance
        FROM leaf_calc
        WHERE chart_of_accounts.id = leaf_calc.id;
    """)
    cascade_account_balances(cur)
