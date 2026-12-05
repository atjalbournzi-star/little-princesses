# tests/audit/test_fixed_assets.py
# Phase 7 IAS 16 Audit: Fixed Asset Acquisition, Straight-Line Depreciation Cap & Disposal Gain/Loss (FA1..FA2)

from decimal import Decimal
import psycopg2
from app import app
from services.pg.db_pool import get_db_cursor, today_str
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_fixed_assets import acquire_fixed_asset, run_monthly_depreciation, get_fixed_assets
from services.pg.pg_fixed_assets_disposal import dispose_fixed_asset
from services.pg.pg_financial_reports import get_balance_sheet_pg, get_trial_balance_pg
from services.pg.pg_income_statement import get_income_statement_pg
from services.pg.pg_cash_flow import get_cash_flow_statement_pg
from services.pg.pg_integrity_radar import check_accounting_integrity
from services.security.token_auth import generate_auth_token
from tests.audit.audit_helpers import get_live_fixtures


def _bal(cur, acc_id):
    cur.execute("SELECT current_balance FROM public.chart_of_accounts WHERE id = %s;", (acc_id,))
    return to_dec(cur.fetchone()["current_balance"])


def run_fa1_acquisition_straight_line_depreciation_and_cap():
    fy = int(today_str()[:4])
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        cur.execute("SELECT id, username, role FROM public.users WHERE LOWER(role) = 'data_entry' AND is_active = TRUE LIMIT 1;")
        u_de = dict(cur.fetchone())
        pre_106, pre_108, pre_507 = _bal(cur, "ACC-106"), _bal(cur, "ACC-108"), _bal(cur, "ACC-507")
        cur.execute("SELECT COUNT(*) AS c FROM public.inventory;")
        pre_inv_cnt = int(cur.fetchone()["c"])

    h_de = {"Authorization": f"Bearer {generate_auth_token(u_de)}", "Content-Type": "application/json"}
    assert app.test_client().post("/api/fixed-assets", headers=h_de, json={"name": "ماكينة اختراق", "acquisition_cost": 5000, "useful_life_months": 12}).status_code == 403

    fa = acquire_fixed_asset({
        "name": "ماكينة خياطة صناعية Juki FA1", "category": "ماكينات خياطة",
        "acquisition_date": f"{fy:04d}-01-05", "depreciation_start_date": f"{fy:04d}-01-01",
        "acquisition_cost": Decimal("12000.0000"), "salvage_value": Decimal("2000.0000"), "useful_life_months": 4,
        "cost_center_id": "CC-01", "payment_account_id": fx["cash_acc"], "user_id": fx["user_id"],
    })
    aid = fa["id"]

    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, "ACC-106") == to_dec(pre_106 + Decimal("12000.0000"))
        assert _bal(cur, "ACC-507") == pre_507
        cur.execute("SELECT COUNT(*) AS c FROM public.inventory;")
        assert int(cur.fetchone()["c"]) == pre_inv_cnt

    for m_idx in range(1, 5):
        res = run_monthly_depreciation({"period_key": f"{fy:04d}-{m_idx:02d}", "asset_id": aid, "user_id": fx["user_id"]})
        assert res["posted_count"] == 1
        ent = res["entries"][0]
        assert to_dec(ent["amount"]) == Decimal("2500.0000")
        assert to_dec(ent["accumulated_after"]) == Decimal("2500.0000") * m_idx
        assert to_dec(ent["net_book_value_after"]) == Decimal("12000.0000") - (Decimal("2500.0000") * m_idx)

    try:
        run_monthly_depreciation({"period_key": f"{fy:04d}-01", "asset_id": aid, "user_id": fx["user_id"]})
        raise AssertionError("Duplicate monthly depreciation was not blocked")
    except ValueError:
        pass

    r5 = run_monthly_depreciation({"period_key": f"{fy:04d}-05", "asset_id": aid, "user_id": fx["user_id"]})
    assert r5["posted_count"] == 0 and r5["skipped_count"] == 1

    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, "ACC-507") == to_dec(pre_507 + Decimal("10000.0000"))
        assert _bal(cur, "ACC-108") == to_dec(pre_108 + Decimal("10000.0000"))
        cur.execute("SELECT status, accumulated_depreciation, net_book_value FROM public.fixed_assets WHERE id = %s;", (aid,))
        row = cur.fetchone()
        assert row["status"] == "Fully_Depreciated" and to_dec(row["accumulated_depreciation"]) == Decimal("10000.0000") and to_dec(row["net_book_value"]) == Decimal("2000.0000")

    with get_db_cursor(commit=True) as cur:
        for idx, stmt in enumerate((
            ("UPDATE public.fixed_assets SET accumulated_depreciation = 10001, net_book_value = 1999 WHERE id = %s;", (aid,)),
            ("UPDATE public.fixed_assets SET base_cost = 99999 WHERE id = %s;", (aid,)),
            ("DELETE FROM public.fixed_assets WHERE id = %s;", (aid,)),
            ("DELETE FROM public.asset_depreciation_entries WHERE asset_id = %s;", (aid,)),
        ), 1):
            cur.execute(f"SAVEPOINT sp_fa1_{idx};")
            try:
                cur.execute(stmt[0], stmt[1])
                raise AssertionError(f"FA1 SQL guard #{idx} failed")
            except psycopg2.Error:
                cur.execute(f"ROLLBACK TO SAVEPOINT sp_fa1_{idx};")

    bs, tb, cf = get_balance_sheet_pg(), get_trial_balance_pg(), get_cash_flow_statement_pg()
    assert bs["isBalanced"] and bs["diff"] == 0.0 and tb["is_balanced"] and tb["diff"] == 0.0 and cf["isReconciled"] and cf["diff"] == 0.0
    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return f"asset={aid}(12k,salv=2k), 4mo_depr=10k(Dr507/Cr108), 5th_mo_capped=0, sql_guards=4/4, BS/TB/CF=0.0, radar=HEALTHY"


def run_fa2_disposal_gain_loss_and_statement_reconciliation():
    fy = int(today_str()[:4])
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)
        pre_106, pre_108 = _bal(cur, "ACC-106"), _bal(cur, "ACC-108")
        pre_403, pre_508, pre_cash = _bal(cur, "ACC-403"), _bal(cur, "ACC-508"), _bal(cur, fx["cash_acc"])

    fa_gain = acquire_fixed_asset({
        "name": "ماكينة أوفرلوك FA2-Gain", "acquisition_date": f"{fy:04d}-01-10", "depreciation_start_date": f"{fy:04d}-01-01",
        "acquisition_cost": Decimal("6000.0000"), "salvage_value": DEC_0, "useful_life_months": 6,
        "cost_center_id": "CC-01", "payment_account_id": fx["cash_acc"], "user_id": fx["user_id"],
    })
    for mo in ("01", "02"):
        run_monthly_depreciation({"period_key": f"{fy:04d}-{mo}", "asset_id": fa_gain["id"], "user_id": fx["user_id"]})
    disp_g = dispose_fixed_asset({"asset_id": fa_gain["id"], "disposal_date": f"{fy:04d}-03-10", "sale_proceeds": Decimal("4800.0000"), "receiving_account_id": fx["cash_acc"], "notes": "بيع ماكينة بربح FA2", "user_id": fx["user_id"]})
    assert to_dec(disp_g["net_book_value"]) == Decimal("4000.0000") and to_dec(disp_g["gain_loss"]) == Decimal("800.0000")

    fa_loss = acquire_fixed_asset({
        "name": "مكواة بخار صناعية FA2-Loss", "acquisition_date": f"{fy:04d}-01-12", "depreciation_start_date": f"{fy:04d}-01-01",
        "acquisition_cost": Decimal("5000.0000"), "salvage_value": Decimal("500.0000"), "useful_life_months": 9,
        "cost_center_id": "CC-01", "payment_account_id": fx["cash_acc"], "user_id": fx["user_id"],
    })
    for mo in ("01", "02"):
        run_monthly_depreciation({"period_key": f"{fy:04d}-{mo}", "asset_id": fa_loss["id"], "user_id": fx["user_id"]})
    disp_l = dispose_fixed_asset({"asset_id": fa_loss["id"], "disposal_date": f"{fy:04d}-03-15", "sale_proceeds": Decimal("3200.0000"), "receiving_account_id": fx["cash_acc"], "notes": "بيع مكواة بخسارة FA2", "user_id": fx["user_id"]})
    assert to_dec(disp_l["net_book_value"]) == Decimal("4000.0000") and to_dec(disp_l["gain_loss"]) == Decimal("-800.0000")

    try:
        dispose_fixed_asset({"asset_id": fa_gain["id"], "disposal_date": f"{fy:04d}-03-20", "sale_proceeds": 100})
        raise AssertionError("Duplicate asset disposal was not blocked")
    except ValueError:
        pass
    with get_db_cursor(commit=True) as cur:
        cur.execute("SAVEPOINT sp_fa2_disposed;")
        try:
            cur.execute("UPDATE public.fixed_assets SET notes = 'tamper' WHERE id = %s;", (fa_gain["id"],))
            raise AssertionError("SQL guard failed on Disposed asset")
        except psycopg2.Error:
            cur.execute("ROLLBACK TO SAVEPOINT sp_fa2_disposed;")

    with get_db_cursor(commit=False) as cur:
        assert _bal(cur, "ACC-106") == pre_106 and _bal(cur, "ACC-108") == pre_108
        assert _bal(cur, "ACC-403") == to_dec(pre_403 + Decimal("800.0000"))
        assert _bal(cur, "ACC-508") == to_dec(pre_508 + Decimal("800.0000"))
        assert _bal(cur, fx["cash_acc"]) == to_dec(pre_cash - Decimal("3000.0000"))

    assert len(get_fixed_assets({"status": "Disposed"})) >= 2
    bs, tb, pnl, cf = get_balance_sheet_pg(), get_trial_balance_pg(), get_income_statement_pg(), get_cash_flow_statement_pg()
    assert bs["isBalanced"] and bs["diff"] == 0.0 and tb["is_balanced"] and tb["diff"] == 0.0 and cf["isReconciled"] and cf["diff"] == 0.0
    assert to_dec(bs["periodProfit"]) == to_dec(pnl["netProfit"])
    radar = check_accounting_integrity()
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"])
    return "gain_disposal=+800(ACC403), loss_disposal=-800(ACC508), ACC106/108_cleared=True, BS/TB/PnL/CF=0.0, radar=HEALTHY"
