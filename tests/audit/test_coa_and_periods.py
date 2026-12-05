# tests/audit/test_coa_and_periods.py
# F1: Chart of Accounts Hierarchy, Header-Posting Block, Duplicate Code & Type Immutability
# F2: Fiscal Years & 12 Monthly Periods (Closed Period & Out-of-Year Posting Rejection)

import psycopg2
from services.pg.db_pool import get_db_cursor
from services.pg.pg_accounts import add_account
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_purchases_write import add_purchase
from services.security.period_lock import toggle_fiscal_period, get_fiscal_periods
from services.security.error_translator import FiscalPeriodLockedError
from tests.audit.audit_helpers import get_live_fixtures


def run_f1_coa_hierarchy_and_guards():
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    pillars = [
        ("91", "أصول اختبارية", "أصول", "Debit"),
        ("92", "التزامات اختبارية", "خصوم", "Credit"),
        ("93", "حقوق ملكية اختبارية", "حقوق ملكية", "Credit"),
        ("94", "إيرادات اختبارية", "إيرادات", "Credit"),
        ("95", "مصروفات اختبارية", "مصروفات", "Debit"),
    ]
    created_leaves = {}
    for p_code, p_name, p_type, norm in pillars:
        parent = add_account({
            "code": p_code, "name": p_name, "type": p_type,
            "normal_balance": norm, "is_group": True, "is_postable": False,
        })
        assert parent["is_group"] is True and parent["is_postable"] is False
        child = add_account({
            "code": f"{p_code}.01", "name": f"فرعي - {p_name}", "type": p_type,
            "parent_code": p_code, "normal_balance": norm, "is_group": False, "is_postable": True,
        })
        assert child["parent_account_id"] == parent["id"] and child["level"] == parent["level"] + 1
        created_leaves[p_code] = child["id"]

    app_header_blocked = False
    try:
        add_journal_entry({
            "date": "2026-06-15", "description": "Header Post Attempt",
            "lines": [
                {"account_id": "ACC-91", "debit": 100, "credit": 0},
                {"account_id": created_leaves["94"], "debit": 0, "credit": 100},
            ],
        })
    except ValueError:
        app_header_blocked = True

    sql_header_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, ref_type, currency, exchange_rate, status) "
                "VALUES ('F1-HDR-JV', 'F1-HDR-JV', '2026-06-15', 'SQL Header Block', 'ACC-91', %s, 100, 100, 100, 'Manual', %s, 1, 'Posted');",
                (created_leaves["94"], fx["base_curr"]),
            )
            cur.execute(
                "INSERT INTO public.journal_entry_lines (id, entry_id, account_id, debit, credit, debit_base, credit_base) "
                "VALUES ('F1-HL1', 'F1-HDR-JV', 'ACC-91', 100, 0, 100, 0), ('F1-HL2', 'F1-HDR-JV', %s, 0, 100, 0, 100);",
                (created_leaves["94"],),
            )
    except psycopg2.Error:
        sql_header_blocked = True

    dup_code_blocked = False
    try:
        add_account({"code": "91.01", "name": "كود مكرر", "type": "أصول", "parent_code": "91"})
    except ValueError:
        dup_code_blocked = True

    add_journal_entry({
        "date": "2026-06-15", "description": "Valid Leaf Movement",
        "lines": [
            {"account_id": created_leaves["91"], "debit": 250, "credit": 0},
            {"account_id": created_leaves["94"], "debit": 0, "credit": 250},
        ],
    })
    type_change_blocked = False
    try:
        add_account({
            "id": created_leaves["91"], "code": "91.01", "name": "فرعي - أصول اختبارية",
            "type": "مصروفات", "parent_code": "91", "normal_balance": "Debit",
        })
    except psycopg2.Error:
        type_change_blocked = True

    sql_group_conv_blocked = False
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.chart_of_accounts SET is_group = TRUE, is_postable = FALSE WHERE id = %s;", (created_leaves["91"],))
    except psycopg2.Error:
        sql_group_conv_blocked = True

    assert app_header_blocked and sql_header_blocked and dup_code_blocked and type_change_blocked and sql_group_conv_blocked, (
        f"F1 failed: app_hdr={app_header_blocked}, sql_hdr={sql_header_blocked}, dup={dup_code_blocked}, type={type_change_blocked}, grp={sql_group_conv_blocked}"
    )
    return "5_pillars_parent_child=OK, header_blocked(app+sql)=True, dup_code_blocked=True, type_and_group_immutable=True"


def run_f2_fiscal_periods_and_locks():
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    for m in range(1, 13):
        toggle_fiscal_period(f"2027-{m:02d}", is_locked=False, user_id=fx["user_id"], notes="Audit FY2027")
    periods_2027 = [p for p in get_fiscal_periods() if p["period_key"].startswith("2027-")]
    assert len(periods_2027) == 12, f"Expected 12 periods for FY2027, got {len(periods_2027)}"
    toggle_fiscal_period("2027-01", is_locked=True, user_id=fx["user_id"], notes="Closed for audit test")

    def _expect_locked(fn):
        try:
            fn()
            return False
        except FiscalPeriodLockedError:
            return True

    jv_payload = lambda dt: {
        "date": dt, "description": f"Period Test {dt}",
        "lines": [
            {"account_id": fx["cash_acc"], "debit": 100, "credit": 0},
            {"account_id": fx["rev_acc"], "debit": 0, "credit": 100},
        ],
    }
    pur_payload = lambda dt: {
        "supplier_name": "Period Guard Sup", "supplier_phone": "778880099",
        "invoice_date": dt, "currency": fx["base_curr"], "payment_method": "آجل",
        "warehouse_id": fx["warehouse_id"], "user_id": fx["user_id"],
        "items": [{"item_name": "Period Silk", "unit": "متر", "qty": 1, "cost": 100}],
    }

    closed_jv = _expect_locked(lambda: add_journal_entry(jv_payload("2027-01-15")))
    closed_pur = _expect_locked(lambda: add_purchase(pur_payload("2027-01-20")))
    out_year_jv = _expect_locked(lambda: add_journal_entry(jv_payload("2024-05-10")))
    out_year_pur = _expect_locked(lambda: add_purchase(pur_payload("2024-05-10")))
    assert closed_jv and closed_pur and out_year_jv and out_year_pur, (
        f"F2 failed: closed_jv={closed_jv}, closed_pur={closed_pur}, out_jv={out_year_jv}, out_pur={out_year_pur}"
    )
    return "fy2027_12_periods=OK, closed_period_blocked(jv+pur)=True, out_of_year_blocked(jv+pur)=True"