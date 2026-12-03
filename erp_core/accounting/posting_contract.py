# erp_core/accounting/posting_contract.py
# Single Authoritative Accounting Posting Contract (Same-Cursor ACID Enforcement)
# Operational domains MUST call this contract instead of writing SQL to journal_entries directly.
# Architectural Standards: Strictly <= 220 lines per file

from decimal import Decimal, ROUND_HALF_UP

_QUANT = Decimal('0.0001')


def _q(val) -> Decimal:
    return to_decimal(val).quantize(_QUANT, rounding=ROUND_HALF_UP)


def validate_balanced_journal_lines(lines, entry_no=''):
    """Enforces strict double-entry invariant: sum(debit_base) == sum(credit_base) with Decimal precision."""
    if not lines or len(lines) < 2:
        raise ValueError(f"قيد اليومية {entry_no} يجب أن يحتوي على طرفين (مدين ودائن) على الأقل")
    total_dr = sum((_q(ln[4]) for ln in lines), Decimal('0.0000'))
    total_cr = sum((_q(ln[5]) for ln in lines), Decimal('0.0000'))
    if total_dr != total_cr:
        raise ValueError(
            f"قيد يومية غير متوازن ({entry_no}): إجمالي المدين ({total_dr}) != إجمالي الدائن ({total_cr})"
        )
    if total_dr <= Decimal('0.0000'):
        raise ValueError(f"قيمة قيد اليومية {entry_no} يجب أن تكون أكبر من صفر")
    return total_dr, total_cr


def post_journal_entry(
    cur,
    *,
    entry_id=None,
    entry_no,
    entry_date,
    description,
    lines,
    ref_type,
    ref_id,
    currency='YER',
    exchange_rate=Decimal('1.0000'),
    notes='',
    created_by='system',
    status='Posted',
    debit_account_id=None,
    credit_account_id=None,
    amount=None,
    base_amount=None,
):
    """
    Atomically inserts a balanced journal entry header + deadlock-free sorted lines
    within the caller's active transaction cursor (ACID).
    Each line tuple: (account_id, line_description, debit, credit, debit_base, credit_base)
    """
    total_dr_base, _ = validate_balanced_journal_lines(lines, entry_no)
    total_dr_orig = sum((_q(ln[2]) for ln in lines), Decimal('0.0000'))

    hdr_debit = debit_account_id or next((ln[0] for ln in lines if _q(ln[2]) > 0 or _q(ln[4]) > 0), lines[0][0])
    hdr_credit = credit_account_id or next((ln[0] for ln in lines if _q(ln[3]) > 0 or _q(ln[5]) > 0), lines[-1][0])
    hdr_amount = _q(amount) if amount is not None else total_dr_orig
    hdr_base = _q(base_amount) if base_amount is not None else total_dr_base
    hdr_rate = _q(exchange_rate) if exchange_rate else Decimal('1.0000')
    jv_id = entry_id or generate_id('JV')

    cur.execute(
        """
        INSERT INTO public.journal_entries (
            id, entry_no, entry_date, description, debit_account_id, credit_account_id,
            amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate,
            status, notes, created_by
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """,
        (
            jv_id, entry_no, entry_date, description, hdr_debit, hdr_credit,
            hdr_amount, hdr_amount, hdr_base, ref_type, ref_id, currency, hdr_rate,
            status, notes, created_by,
        ),
    )
    insert_sorted_journal_lines(cur, jv_id, lines)
    return jv_id


def recalculate_group_balances(cur):
    """Rolls up leaf account balances to parent group accounts within the active cursor."""
    cur.execute("UPDATE public.chart_of_accounts SET current_balance = 0.0000 WHERE is_group = TRUE;")
    for _ in range(4):
        cur.execute(
            """
            UPDATE public.chart_of_accounts p
            SET current_balance = COALESCE((
                SELECT SUM(c.current_balance)
                FROM public.chart_of_accounts c
                WHERE c.parent_account_id = p.id
            ), 0.0000)
            WHERE p.is_group = TRUE;
            """
        )


def get_accounts_summary_pg():
    """PostgreSQL replacement for legacy SQLite accounts_summary query."""
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            """
            SELECT account_type,
                   COUNT(*) AS count,
                   COALESCE(SUM(current_balance), 0.0000) AS total_balance
            FROM public.chart_of_accounts
            WHERE is_group = TRUE
            GROUP BY account_type
            ORDER BY account_type;
            """
        )
        return [dict(r) for r in (cur.fetchall() or [])]


from services.pg.db_pool import get_db_cursor, generate_id, to_decimal
from services.pg.account_resolver import resolve_account_id, resolve_exchange_rate
from services.pg.journal_lines_helper import insert_sorted_journal_lines
