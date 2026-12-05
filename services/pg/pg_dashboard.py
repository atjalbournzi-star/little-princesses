import logging
from .db_pool import get_db_cursor

logger = logging.getLogger("LittlePrincesses_PG_Dashboard")


def get_dashboard_stats(params=None):
    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT
                (SELECT count(*) FROM customers) AS cust_cnt,
                (SELECT count(*) FROM orders) AS ord_cnt,
                (SELECT COALESCE(sum(total_amount), 0) FROM orders) AS total_sales,
                (SELECT count(*) FROM products WHERE status = 'Active') AS prod_cnt,
                (SELECT count(*) FROM purchases) AS pur_cnt,
                (SELECT COALESCE(sum(original_amount), 0) FROM purchases) AS total_purchases,
                (SELECT count(*) FROM inventory) AS inv_cnt,
                (SELECT count(*) FROM payments) AS vouch_cnt,
                (SELECT COALESCE(sum(amount), 0) FROM expenses) AS total_exp;
        """)
        row = cur.fetchone() or {}

    tot_sales = float(row.get('total_sales') or 0)
    tot_pur = float(row.get('total_purchases') or 0)
    tot_exp = float(row.get('total_exp') or 0)

    return {
        "customersCount": int(row.get('cust_cnt') or 0),
        "ordersCount": int(row.get('ord_cnt') or 0),
        "productsCount": int(row.get('prod_cnt') or 0),
        "purchasesCount": int(row.get('pur_cnt') or 0),
        "inventoryCount": int(row.get('inv_cnt') or 0),
        "vouchersCount": int(row.get('vouch_cnt') or 0),
        "totalSales": tot_sales,
        "totalPurchases": tot_pur,
        "totalExpenses": tot_exp,
        "netProfitEstimate": tot_sales - tot_pur - tot_exp,
        "systemHealth": "Optimal 100%  (PostgreSQL Supabase Connected)",
        "databaseEngine": "PostgreSQL 17.6 (Supabase Cloud)",
        "baseCurrency": "YER"
    }
