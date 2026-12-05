# services/pg/coa_guards.py
# Accounting Foundation Guards: Postable-Account Enforcement & Duplicate Code Prevention

from .account_resolver import resolve_account_id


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
        if row.get("is_group") or not row.get("is_postable"):
            raise ValueError(
                f"محظور الترحيل على الحساب التجميعي/الرئيسي [{row['account_code']} - {row['account_name']}] لأنه غير قابل للحركة"
            )
        return row["id"]
    resolved = resolve_account_id(cur, raw_acc, default_id, curr)
    if not resolved:
        return None
    cur.execute(
        "SELECT id, account_code, account_name, is_group, is_postable "
        "FROM public.chart_of_accounts WHERE id = %s LIMIT 1;",
        (resolved,),
    )
    chk = cur.fetchone()
    if chk and (chk.get("is_group") or not chk.get("is_postable")):
        raise ValueError(
            f"محظور الترحيل على الحساب التجميعي/الرئيسي [{chk['account_code']} - {chk['account_name']}] لأنه غير قابل للحركة"
        )
    return resolved


def assert_unique_account_code(cur, code, acc_id=None, is_explicit_update=False):
    """Prevents duplicate account_code on creation or colliding rename."""
    cur.execute("SELECT id FROM public.chart_of_accounts WHERE account_code = %s LIMIT 1;", (code,))
    row = cur.fetchone()
    if not row:
        return
    if (not is_explicit_update) or (acc_id and row["id"] != acc_id):
        raise ValueError(f"كود الحساب ({code}) مستخدم مسبقاً ولا يمكن تكراره.")
