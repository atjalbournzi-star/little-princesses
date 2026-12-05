# services/pg/coa_guards.py
# Accounting Foundation Guards: Postable-Account Enforcement, Active Lookup & Duplicate Code Prevention

from .account_resolver import resolve_account_id, is_account_postable_row


def normalize_nullable_ref(val):
    """Normalizes empty/placeholder parent references ('0', 'null', 'None') to empty string."""
    s = str(val or "").strip()
    return "" if s in ("0", "null", "None") else s


def find_active_postable_account(cur, where_clause, order_by="account_code ASC", params=(), error_msg=None):
    """Finds the highest-priority active postable COA account matching where_clause."""
    sql = (
        "SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE "
        f"AND ({where_clause}) ORDER BY {order_by} LIMIT 1;"
    )
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)
    row = cur.fetchone()
    if not row:
        if error_msg:
            raise ValueError(error_msg)
        return None
    return row["id"]


def _assert_row_postable(row):
    if row and not is_account_postable_row(row):
        raise ValueError(
            f"محظور الترحيل على الحساب التجميعي/الرئيسي [{row['account_code']} - {row['account_name']}] لأنه غير قابل للحركة"
        )


def assert_postable_account(cur, raw_acc, curr=None, default_id=None):
    """Resolves account without silently redirecting group/header accounts; raises if non-postable."""
    if not raw_acc:
        return default_id
    key = str(raw_acc).strip()
    cur.execute(
        "SELECT id, account_code, account_name, is_group, is_postable "
        "FROM public.chart_of_accounts WHERE id = %s OR account_code = %s LIMIT 1;",
        (key, key),
    )
    row = cur.fetchone()
    if row:
        _assert_row_postable(row)
        return row["id"]
    resolved = resolve_account_id(cur, raw_acc, default_id, curr)
    if not resolved:
        return None
    cur.execute(
        "SELECT id, account_code, account_name, is_group, is_postable "
        "FROM public.chart_of_accounts WHERE id = %s LIMIT 1;",
        (resolved,),
    )
    _assert_row_postable(cur.fetchone())
    return resolved


def assert_unique_account_code(cur, code, acc_id=None, is_explicit_update=False):
    """Prevents duplicate account_code on creation or colliding rename."""
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE account_code = %s LIMIT 1;", (code,))
    row = cur.fetchone()
    if not row:
        return
    if (not is_explicit_update) or (acc_id and row["id"] != acc_id):
        raise ValueError(f"كود الحساب ({code}) مستخدم مسبقاً ولا يمكن تكراره.")
