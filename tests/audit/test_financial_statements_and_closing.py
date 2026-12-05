# tests/audit/test_financial_statements_and_closing.py
# Phase 5 CPA Audit: Adjusting Entries, Cost Centers, Reversals, 4 Financial Statements & Year-End Closing (R1..R2)

from decimal import Decimal
import psycopg2
from services.pg.db_pool import get_db_cursor, today_str
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_accounts import add_account
from services.pg.pg_cost_centers import get_cost_centers
from services.pg.pg_journal import add_journal_entry, get_journal_entries, reverse_journal_entry, delete_journal_entry
from services.pg.pg_general_ledger import get_general_ledger_pg
from services.pg.pg_reconciliations import get_reconciliations_pg
from services.pg.pg_financial_reports import get_balance_sheet_pg, get_trial_balance_pg
from services.pg.pg_income_statement import get_income_statement_pg
from services.pg.pg_cash_flow import get_cash_flow_statement_pg
from services.pg.pg_year_end_closing import close_fiscal_year_atomic
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import get_live_fixtures


def _pick_account(cur, where_sql):
    cur.execute(f"SELECT id FROM public.chart_of_accounts WHERE is_postable = TRUE AND is_active = TRUE AND ({where_sql}) ORDER BY level DESC, account_code ASC LIMIT 1;")
    row = cur.fetchone()
    assert row, f"Missing account for filter: {where_sql}"
    return row["id"]


def run_r1_adjusting_entries_cost_centers_and_reversal():
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        exp_acc = _pick_account(cur, "account_category = 'Utilities' OR account_name ILIKE '%كهرباء%'")
        accrued_acc = _pick_account(cur, "account_category = 'Accrued_Wages' OR account_type IN ('خصوم', 'Liabilities')")
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (exp_acc,))
        pre_exp = to_dec(cur.fetchone()["current_balance"])

    ccs = get_cost_centers()
    assert len(ccs) >= 2, f"Expected >= 2 active cost centers, got {len(ccs)}"
    cc1, cc2, today = ccs[0]["id"], ccs[1]["id"], today_str()

    adj_jv = add_journal_entry({
        "date": today, "description": "قيد تسوية مصروف كهرباء مستحق - اختبار R1",
        "ref_type": "Adjusting", "ref_id": "ADJ-R1-01", "currency": fx["base_curr"], "user_id": fx["user_id"],
        "lines": [
            {"account_id": exp_acc, "debit": Decimal("1500.2500"), "credit": DEC_0, "cost_center_id": cc1, "description": "مصروف كهرباء مستحق"},
            {"account_id": accrued_acc, "debit": DEC_0, "credit": Decimal("1500.2500"), "cost_center_id": cc2, "description": "التزام مصروفات مستحقة"},
        ],
    })
    jv_id, jv_no = adj_jv["id"], adj_jv["entry_no"]

    gl_cc = get_general_ledger_pg({"account_id": exp_acc, "cost_center_id": cc1, "start_date": today, "end_date": today})
    assert any(r["entry_no"] == jv_no and r["cost_center_id"] == cc1 for r in gl_cc["rows"]), "Cost center missing in GL"
    match_j = next((x for x in get_journal_entries({"start_date": today, "end_date": today}) if x["id"] == jv_id), None)
    assert match_j and any(ln.get("cost_center_id") == cc1 for ln in match_j["lines"])

    for fn_call in (
        lambda: delete_journal_entry({"id": jv_id, "user_id": fx["user_id"]}),
        lambda: add_journal_entry({"id": jv_id, "entry_no": jv_no, "date": today, "amount": 9999, "debit": exp_acc, "credit": accrued_acc}),
    ):
        try:
            fn_call()
            raise AssertionError("Posted journal mutation/delete not blocked at app layer")
        except ValueError:
            pass

    with get_db_cursor(commit=True) as cur:
        for idx, stmt in enumerate((
            ("UPDATE public.journal_entry_lines SET cost_center_id = %s WHERE entry_id = %s;", (cc2, jv_id)),
            ("UPDATE public.journal_entries SET status = 'Draft' WHERE id = %s;", (jv_id,)),
            ("DELETE FROM public.journal_entries WHERE id = %s;", (jv_id,)),
        ), 1):
            cur.execute(f"SAVEPOINT sp_r1_{idx};")
            try:
                cur.execute(stmt[0], stmt[1])
                raise AssertionError(f"SQL immutability guard #{idx} failed")
            except psycopg2.Error:
                cur.execute(f"ROLLBACK TO SAVEPOINT sp_r1_{idx};")

    rev = reverse_journal_entry({"id": jv_id, "reason": "عكس قيد تسوية اختباري R1", "reversal_date": today, "user_id": fx["user_id"]})
    assert rev["success"] and rev["reversal_entry_no"]
    try:
        reverse_journal_entry({"id": jv_id, "reason": "محاولة عكس ثانية", "reversal_date": today, "user_id": fx["user_id"]})
        raise AssertionError("Double journal reversal not blocked")
    except ValueError:
        pass

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT status FROM public.journal_entries WHERE id = %s;", (jv_id,))
        assert cur.fetchone()["status"] == "Reversed"
        cur.execute("SELECT id, reversed_entry_id FROM public.journal_entries WHERE entry_no = %s;", (rev["reversal_entry_no"],))
        rev_row = cur.fetchone()
        assert rev_row["reversed_entry_id"] == jv_id
        cur.execute("SELECT cost_center_id FROM public.journal_entry_lines WHERE entry_id = %s;", (rev_row["id"],))
        assert {r["cost_center_id"] for r in cur.fetchall()} == {cc1, cc2}
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (exp_acc,))
        assert to_dec(cur.fetchone()["current_balance"]) == pre_exp

    recon = get_reconciliations_pg()
    assert recon["is_balanced"] and recon["total_diff"] == 0.0
    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return f"adj={jv_no}, cc=[{cc1},{cc2}], rev={rev['reversal_entry_no']}(linked=True), recon_diff=0.0, radar=HEALTHY"


def run_r2_financial_statements_cashflow_and_year_end_closing():
    fy = int(today_str()[:4])
    d_start, d_end, d_tx = f"{fy:04d}-01-01", f"{fy:04d}-12-31", today_str()

    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        fixed_acc = _pick_account(cur, "account_category = 'Fixed_Assets' OR account_name ILIKE '%ثابت%'")
        cogs_acc = _pick_account(cur, "account_category = 'COGS' OR account_type = 'تكلفة المبيعات'")
        opex_acc = _pick_account(cur, "account_category = 'Rent' OR account_name ILIKE '%إيجار%'")
        re_acc = _pick_account(cur, "account_category = 'Retained_Earnings' OR account_name ILIKE '%محتجزة%'")
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (re_acc,))
        pre_re_bal = to_dec(cur.fetchone()["current_balance"])

    cap_leaf = add_account({
        "code": f"{fx['equity_parent_code']}.98", "name": "رأس مال اختبار الإقفال R2",
        "type": "حقوق ملكية", "category": "Capital", "parent_code": fx["equity_parent_code"],
        "is_group": False, "is_postable": True, "normal_balance": "Credit", "currency": fx["base_curr"],
    })["id"]

    pre_pnl = get_income_statement_pg({"start_date": d_start, "end_date": d_end})
    pre_cf = get_cash_flow_statement_pg({"start_date": d_start, "end_date": d_end})

    for desc, dr, cr, amt in (
        ("تمويل رأس مال R2", fx["cash_acc"], cap_leaf, 100000),
        ("شراء ماكينة خياطة أصل ثابت R2", fixed_acc, fx["cash_acc"], 20000),
        ("إيراد مبيعات نقدي R2", fx["cash_acc"], fx["rev_acc"], 30000),
        ("تكلفة تشغيل مباشرة R2", cogs_acc, fx["cash_acc"], 12000),
        ("مصروف إيجار نقدي R2", opex_acc, fx["cash_acc"], 5000),
        ("تحويل داخلي من الصندوق إلى البنك R2", fx["bank_acc"], fx["cash_acc"], 10000),
    ):
        add_journal_entry({"date": d_tx, "description": desc, "currency": fx["base_curr"], "user_id": fx["user_id"], "lines": [{"account_id": dr, "debit": amt, "credit": 0}, {"account_id": cr, "debit": 0, "credit": amt}]})

    tb = get_trial_balance_pg({"start_date": d_start, "end_date": d_end})
    pnl = get_income_statement_pg({"start_date": d_start, "end_date": d_end})
    bs = get_balance_sheet_pg({"end_date": d_end})
    cf = get_cash_flow_statement_pg({"start_date": d_start, "end_date": d_end})

    assert tb["is_balanced"] and tb["diff"] == 0.0
    assert to_dec(to_dec(pnl["netProfit"]) - to_dec(pre_pnl["netProfit"])) == Decimal("13000.0000")
    assert bs["isBalanced"] and bs["diff"] == 0.0 and to_dec(bs["periodProfit"]) == to_dec(pnl["netProfit"])
    assert cf["isReconciled"] and cf["diff"] == 0.0
    assert to_dec(to_dec(cf["netFinancingCash"]) - to_dec(pre_cf["netFinancingCash"])) == Decimal("100000.0000")
    assert to_dec(to_dec(cf["netInvestingCash"]) - to_dec(pre_cf["netInvestingCash"])) == Decimal("-20000.0000")
    assert to_dec(to_dec(cf["netOperatingCash"]) - to_dec(pre_cf["netOperatingCash"])) == Decimal("13000.0000")
    assert to_dec(to_dec(cf["netCashFlow"]) - to_dec(pre_cf["netCashFlow"])) == Decimal("93000.0000")

    close_res = close_fiscal_year_atomic({"fiscal_year": fy, "closing_date": d_end, "user_id": fx["user_id"], "lock_periods": True})
    assert close_res["success"] and close_res["locked_periods_count"] == 12
    assert to_dec(close_res["net_profit"]) == to_dec(pnl["netProfit"])

    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT COUNT(*) AS cnt FROM (
                SELECT a.id FROM public.chart_of_accounts a
                JOIN public.journal_entry_lines l ON l.account_id = a.id
                JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                WHERE (a.is_group = FALSE OR a.is_group IS NULL)
                  AND (a.account_code LIKE '4%%' OR a.account_code LIKE '5%%')
                  AND j.status IN ('Posted', 'Reversed')
                  AND j.entry_date::date BETWEEN %s::date AND %s::date
                GROUP BY a.id HAVING COALESCE(SUM(l.debit_base - l.credit_base), 0) <> 0
            ) t;
        """, (d_start, d_end))
        assert int(cur.fetchone()["cnt"]) == 0, "Temporary 4xx/5xx accounts not zeroed for closed FY!"
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (re_acc,))
        assert to_dec(to_dec(cur.fetchone()["current_balance"]) - pre_re_bal) == to_dec(pnl["netProfit"])

    tb_post = get_trial_balance_pg({"start_date": d_start, "end_date": d_end})
    bs_post = get_balance_sheet_pg({"end_date": d_end})
    pnl_post = get_income_statement_pg({"start_date": d_start, "end_date": d_end})
    cf_post = get_cash_flow_statement_pg({"start_date": d_start, "end_date": d_end})
    assert tb_post["is_balanced"] and tb_post["diff"] == 0.0
    assert bs_post["isBalanced"] and bs_post["diff"] == 0.0 and to_dec(bs_post["periodProfit"]) == DEC_0
    assert to_dec(bs_post["totalEquity"]) == to_dec(bs["totalEquity"])
    assert to_dec(pnl_post["netProfit"]) == to_dec(pnl["netProfit"])
    assert cf_post["isReconciled"] and cf_post["diff"] == 0.0 and to_dec(cf_post["closingCash"]) == to_dec(cf["closingCash"])

    for fn_blk in (
        lambda: close_fiscal_year_atomic({"fiscal_year": fy, "closing_date": d_end, "user_id": fx["user_id"]}),
        lambda: add_journal_entry({"date": d_tx, "description": "قيد مرفوض في سنة مغلقة", "currency": fx["base_curr"], "lines": [{"account_id": fx["cash_acc"], "debit": 100, "credit": 0}, {"account_id": cap_leaf, "debit": 0, "credit": 100}]}),
    ):
        try:
            fn_blk()
            raise AssertionError("Closed fiscal year guard did not block operation")
        except Exception:
            pass

    with get_db_cursor(commit=True) as cur:
        cur.execute("SAVEPOINT sp_closed_fy_sql;")
        try:
            cur.execute("INSERT INTO public.journal_entries (id, entry_no, entry_date, description, debit_account_id, credit_account_id, amount, total_amount, base_amount, currency, exchange_rate, status) VALUES ('JV-BLK-FY', 'JV-BLK-FY', %s, 'SQL test', %s, %s, 10, 10, 10, %s, 1, 'Posted');", (d_tx, fx["cash_acc"], cap_leaf, fx["base_curr"]))
            raise AssertionError("DB Period Guard did not block INSERT into closed FY")
        except psycopg2.Error:
            cur.execute("ROLLBACK TO SAVEPOINT sp_closed_fy_sql;")

    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return f"TB/BS/PnL/CF=0.0_diff, close={close_res['closing_entry_no']}, netProfit={close_res['net_profit']}=RE_delta, 4xx/5xx=0, 12_periods_locked(app+sql)=True"
