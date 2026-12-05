# services/pg/pg_inventory_queries.py
# Read-Only Inventory Ledger & Transactions Queries (Indexed & Bounded)

from .db_pool import execute_query


def get_inventory_transactions_pg(limit=1000, offset=0):
    """Returns bounded inventory transactions ledger joined via indexed FKs."""
    safe_limit = min(max(int(limit or 1000), 1), 5000)
    safe_offset = max(int(offset or 0), 0)
    q = """
        SELECT t.*, COALESCE(i.name, i.item_code, t.inventory_id) AS item_name,
               COALESCE(w.name, t.warehouse_id, 'المستودع الرئيسي') AS warehouse_name,
               COALESCE(u.username, u.full_name, t.created_by, 'النظام') AS user_name
        FROM inventory_transactions t
        LEFT JOIN inventory i ON t.inventory_id = i.id
        LEFT JOIN warehouses w ON t.warehouse_id = w.id
        LEFT JOIN users u ON t.created_by = u.id
        ORDER BY t.created_at DESC
        LIMIT %s OFFSET %s;
    """
    txns = execute_query(q, params=(safe_limit, safe_offset), fetch_all=True) or []
    for tx in txns:
        if tx.get('created_at'):
            tx['created_at'] = str(tx['created_at'])
    return txns
