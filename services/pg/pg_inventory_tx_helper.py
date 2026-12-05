# services/pg/pg_inventory_tx_helper.py
# Unified Inventory Transaction Ledger Writer (Zero-Cycle Leaf Module)

from .db_pool import generate_id


def record_inventory_tx(
    cur,
    *,
    tx_id=None,
    inventory_id,
    warehouse_id,
    transaction_type,
    quantity,
    unit_cost,
    reference_type,
    reference_id,
    notes="",
    created_by=None,
    transaction_date=None,
    fabric_id=None,
):
    """Inserts a standardized inventory_transactions row within the active transaction cursor."""
    row_id = tx_id or generate_id("ITXN")
    eff_date = transaction_date if transaction_date not in (None, "") else None
    cur.execute(
        """
        INSERT INTO public.inventory_transactions (
            id, inventory_id, fabric_id, warehouse_id, transaction_type, quantity, unit_cost,
            reference_type, reference_id, notes, created_by, transaction_date, created_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, COALESCE(%s::date, CURRENT_DATE), CURRENT_TIMESTAMP
        );
        """,
        (
            row_id, inventory_id, fabric_id, warehouse_id, transaction_type, quantity, unit_cost,
            reference_type, reference_id, notes, created_by, eff_date,
        ),
    )
    return row_id
