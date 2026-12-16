# services/pg/journal_lines_helper.py
# Deadlock-free sorted journal_entry_lines (batch execute_values) & atomic journal writer

from decimal import Decimal
import uuid
from psycopg2.extras import execute_values
from .db_pool import generate_id
from .decimal_math import DEC_6, to_dec, resolve_base_currency


def insert_sorted_journal_lines(cur, entry_id, lines, branch_id=None):
    """
    Batch-inserts journal_entry_lines sorted ascending by account_id in a single round trip
    to prevent row-lock Deadlocks on chart_of_accounts inside trg_journal_line_balance.
    Each item: (account_id, line_description, debit, credit, debit_base, credit_base[, cost_center_id[, branch_id]])
    """
    if not lines:
        return
    default_br = str(branch_id).strip() or None if branch_id else None
    sorted_lines = sorted(lines, key=lambda x: str(x[0] or ''))
    rows = [
        (
            f"{generate_id('JVL')}{uuid.uuid4().hex[:6].upper()}", entry_id, ln[0], ln[1], ln[2], ln[3], ln[4], ln[5],
            (str(ln[6]).strip() or None) if len(ln) > 6 and ln[6] else None,
            (str(ln[7]).strip() or None) if len(ln) > 7 and ln[7] else default_br,
        )
        for ln in sorted_lines
    ]
    sql = """
        INSERT INTO public.journal_entry_lines (
            id, entry_id, account_id, line_description, debit, credit, debit_base, credit_base, cost_center_id, branch_id
        ) VALUES %s;
    """
    execute_values(cur, sql, rows, page_size=200)


def post_journal_entry_atomic(
    cur,
    *,
    entry_id=None,
    entry_no,
    entry_date=None,
    description,
    debit_account_id,
    credit_account_id,
    amount,
    total_amount=None,
    base_amount=None,
    ref_type,
    ref_id,
    currency=None,
    exchange_rate=Decimal("1.000000"),
    status="Posted",
    notes="",
    created_by=None,
    reversed_entry_id=None,
    branch_id=None,
    lines=None,
):
    """Atomically inserts a journal_entries header and sorted journal_entry_lines in the caller cursor."""
    jv_id = entry_id or generate_id("JV")
    curr = currency or resolve_base_currency(cur)
    eff_date = entry_date if entry_date not in (None, "") else None
    br_id = str(branch_id).strip() or None if branch_id else None
    amt = to_dec(amount)
    tot = to_dec(total_amount) if total_amount is not None else amt
    base = to_dec(base_amount) if base_amount is not None else amt
    rate = to_dec(exchange_rate, DEC_6) if exchange_rate is not None else Decimal("1.000000")
    cur.execute(
        """
        INSERT INTO public.journal_entries (
            id, entry_no, entry_date, description, debit_account_id, credit_account_id,
            amount, total_amount, base_amount, ref_type, ref_id, currency, exchange_rate,
            status, notes, created_by, reversed_entry_id, branch_id
        ) VALUES (
            %s, %s, COALESCE(%s::date, CURRENT_DATE), %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        );
        """,
        (
            jv_id, entry_no, eff_date, description, debit_account_id, credit_account_id,
            amt, tot, base, ref_type, ref_id, curr, rate,
            status, notes, created_by, reversed_entry_id, br_id,
        ),
    )
    if lines:
        insert_sorted_journal_lines(cur, jv_id, lines, branch_id=br_id)
    return jv_id
