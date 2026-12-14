"""
services/pg/tax_note_vat_agg.py
Cycle-free helper to include posted Credit/Debit Tax Notes in the VAT Return reconciliation.
"""

from .decimal_math import DEC_0, to_dec


def apply_tax_notes_to_vat_boxes(cur, start_date, end_date, sales_boxes, exempt_key="EXEMPT"):
    """Applies posted tax_notes adjustments directly into sales_boxes and returns (credit_vat, debit_vat)."""
    cur.execute(
        """
        SELECT note_type, tax_category,
               COALESCE(SUM(net_base), 0) AS net_base_sum,
               COALESCE(SUM(tax_base), 0) AS tax_base_sum
        FROM public.tax_notes
        WHERE note_date BETWEEN %s AND %s AND status = 'Posted'
        GROUP BY note_type, tax_category;
        """,
        (start_date, end_date),
    )
    cn_vat, dn_vat = DEC_0, DEC_0
    for r in cur.fetchall():
        cat = r["tax_category"] if r["tax_category"] in sales_boxes else exempt_key
        nb, tb = to_dec(r["net_base_sum"]), to_dec(r["tax_base_sum"])
        if r["note_type"] == "CREDIT_NOTE":
            sales_boxes[cat]["taxable_base"] = to_dec(sales_boxes[cat]["taxable_base"] - nb)
            sales_boxes[cat]["vat_amount"] = to_dec(sales_boxes[cat]["vat_amount"] - tb)
            cn_vat = to_dec(cn_vat + tb)
        else:
            sales_boxes[cat]["taxable_base"] = to_dec(sales_boxes[cat]["taxable_base"] + nb)
            sales_boxes[cat]["vat_amount"] = to_dec(sales_boxes[cat]["vat_amount"] + tb)
            dn_vat = to_dec(dn_vat + tb)
    return cn_vat, dn_vat
