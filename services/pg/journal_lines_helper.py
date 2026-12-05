# services/pg/journal_lines_helper.py
# Deadlock-free sorted journal_entry_lines insertion helper (with optional cost_center_id)

from .db_pool import generate_id


def insert_sorted_journal_lines(cur, entry_id, lines):
    """
    Inserts journal_entry_lines sorted ascending by account_id to prevent
    row-lock Deadlocks on chart_of_accounts inside trg_journal_line_balance.
    Each item: (account_id, line_description, debit, credit, debit_base, credit_base[, cost_center_id])
    """
    if not lines:
        return
    sorted_lines = sorted(lines, key=lambda x: str(x[0] or ''))
    sql = """
        INSERT INTO public.journal_entry_lines (
            id, entry_id, account_id, line_description, debit, credit, debit_base, credit_base, cost_center_id
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
    """
    for ln in sorted_lines:
        acc_id, ldesc, dr, cr, dr_b, cr_b = ln[0], ln[1], ln[2], ln[3], ln[4], ln[5]
        cc_id = (str(ln[6]).strip() or None) if len(ln) > 6 and ln[6] else None
        cur.execute(sql, (generate_id("JVL"), entry_id, acc_id, ldesc, dr, cr, dr_b, cr_b, cc_id))
