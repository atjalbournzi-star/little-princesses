# services/pg/domain_predicates.py
# Pure SSOT domain state predicates (zero imports, zero side effects)
# Architectural Standards: Strictly <= 220 lines per file


def is_primary_admin_user(row) -> bool:
    return bool(row) and str(row.get('username') or '').strip().lower() == 'admin'


def is_posted_status(row) -> bool:
    return bool(row) and str(row.get('status') or '').strip() == 'Posted'


def is_reversed_status(row) -> bool:
    return bool(row) and str(row.get('status') or '').strip() == 'Reversed'


def is_cancelled_receipt(row) -> bool:
    return bool(row) and str(row.get('receipt_status') or '').strip() == 'Cancelled'


def has_registered_customer(order) -> bool:
    cid = (order or {}).get('customer_id')
    return bool(cid) and cid != 'CUST-GENERAL'


def is_custom_bespoke_mode(record) -> bool:
    return bool(record) and str(record.get('item_mode') or '').strip().upper() == 'CUSTOM_BESPOKE'
