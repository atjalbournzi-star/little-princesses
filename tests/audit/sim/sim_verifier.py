# tests/audit/sim/sim_verifier.py
# End-of-Year Assertions: TB, BS, P&L, Cash Flow (IAS 7), Radar (5 Eq), SQL Recon (Q1..Q10) & Year-End Closing

from decimal import Decimal
from pathlib import Path
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_financial_reports import get_trial_balance_pg, get_balance_sheet_pg
from services.pg.pg_income_statement import get_income_statement_pg
from services.pg.pg_cash_flow import get_cash_flow_statement_pg
from services.pg.pg_integrity_radar import check_accounting_integrity
from services.pg.pg_year_end_closing import close_fiscal_year_atomic


def _run_sql_reconciliations():
    sql_text = (Path.cwd() / "sql" / "audit" / "reconciliation_queries.sql").read_text(encoding="utf-8")
    stmts = [s.strip() for s in sql_text.split(";") if s.strip() and not all(ln.strip().startswith("--") or not ln.strip() for ln in s.splitlines())]
    results = []
    with get_db_cursor(commit=False) as cur:
        for st in stmts:
            cur.execute(st + ";")
            row = dict(cur.fetchone() or {})
            code = row.get("check_code", "UNKNOWN")
            if "violation_count" in row:
                diff = Decimal(str(row["violation_count"]))
            elif "diff_yer" in row:
                diff = abs(Decimal(str(row["diff_yer"])))
            elif "diff_val" in row:
                diff = abs(Decimal(str(row["diff_val"])))
            else:
                diff = abs(Decimal(str(row.get("subledger_yer", 0))) - Decimal(str(row.get("gl_yer", 0))))
            results.append((code, diff, row))
    return results


def verify_full_year_and_close(state):
    fy, fx = state["fy"], state["fx"]
    checks = []

    tb = get_trial_balance_pg({"start_date": f"{fy:04d}-01-01", "end_date": f"{fy:04d}-12-31"})
    bs = get_balance_sheet_pg({"end_date": f"{fy:04d}-12-31"})
    pnl = get_income_statement_pg({"start_date": f"{fy:04d}-01-01", "end_date": f"{fy:04d}-12-31"})
    cf = get_cash_flow_statement_pg({"start_date": f"{fy:04d}-01-01", "end_date": f"{fy:04d}-12-31"})
    radar = check_accounting_integrity()
    recons = _run_sql_reconciliations()

    checks.append(("TRIAL_BALANCE", tb["is_balanced"] and tb["diff"] == 0.0, f"Dr={tb['grand_total_debit']:.2f}, Cr={tb['grand_total_credit']:.2f}, diff={tb['diff']}"))
    checks.append(("BALANCE_SHEET", bs["isBalanced"] and bs["diff"] == 0.0, f"Assets={bs['totalAssets']:.2f}, L+E={bs['totalLiabilitiesAndEquity']:.2f}, diff={bs['diff']}"))
    pnl_diff = abs(to_dec(bs["periodProfit"]) - to_dec(pnl["netProfit"]))
    checks.append(("PNL_VS_BS_PROFIT", pnl_diff == DEC_0, f"PnL={pnl['netProfit']:.2f}, BS_Profit={bs['periodProfit']:.2f}, diff={pnl_diff}"))
    checks.append(("CASH_FLOW_IAS7", cf["isReconciled"] and cf["diff"] == 0.0, f"Open={cf['openingCash']:.2f}, NetCF={cf['netCashFlow']:.2f}, Close={cf['closingCash']:.2f}, BS_Cash={cf['balanceSheetCash']:.2f}, diff={cf['diff']}"))

    radar_ok = radar["overall_status"] == "HEALTHY" and all(Decimal(str(eq["diff"])) <= Decimal(str(eq.get("tolerance", 0.01))) for eq in radar["equations"])
    radar_diffs = ", ".join(f"{eq['id']}={eq['diff']}" for eq in radar["equations"])
    checks.append(("INTEGRITY_RADAR_5EQ", radar_ok, f"status={radar['overall_status']} | {radar_diffs}"))

    for code, diff, _row in recons:
        tol = Decimal("0.05") if code == "Q5_INVENTORY_VAL" else DEC_0
        checks.append((f"SQL_{code}", diff <= tol, f"diff={diff}"))

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = 'ACC-302';")
        re_before = to_dec(cur.fetchone()["current_balance"])

    close_res = close_fiscal_year_atomic({"fiscal_year": fy, "closing_date": f"{fy:04d}-12-31", "lock_periods": True, "user_id": fx["user_id"]})
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = 'ACC-302';")
        re_after = to_dec(cur.fetchone()["current_balance"])
        cur.execute("SELECT COALESCE(SUM(ABS(current_balance)), 0) AS s FROM public.chart_of_accounts WHERE is_group = FALSE AND (account_code LIKE '4%%' OR account_code LIKE '5%%');")
        temp_rem = to_dec(cur.fetchone()["s"])

    re_delta = to_dec(re_after - re_before)
    checks.append(("YEAR_END_CLOSING", temp_rem == DEC_0 and re_delta == to_dec(pnl["netProfit"]) and close_res["locked_periods_count"] == 12, f"jv={close_res['closing_entry_no']}, 4xx_5xx_rem={temp_rem}, RE_delta={re_delta}, locked={close_res['locked_periods_count']}"))

    post_bs = get_balance_sheet_pg({"end_date": f"{fy:04d}-12-31"})
    post_tb = get_trial_balance_pg({"start_date": f"{fy:04d}-01-01", "end_date": f"{fy:04d}-12-31"})
    checks.append(("POST_CLOSE_TB_BS", post_bs["isBalanced"] and post_bs["diff"] == 0.0 and post_tb["is_balanced"] and post_tb["diff"] == 0.0, f"post_BS_diff={post_bs['diff']}, post_TB_diff={post_tb['diff']}"))

    st = state["stats"]
    faults_ok = st["faults_injected"] > 0 and st["faults_injected"] == st["faults_rejected"]
    checks.append(("FAULT_INJECTION_GUARD", faults_ok, f"rejected={st['faults_rejected']}/{st['faults_injected']}"))

    return checks
