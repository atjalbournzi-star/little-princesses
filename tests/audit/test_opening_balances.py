# tests/audit/test_opening_balances.py
# F3: Opening Balances (No Double Counting, Subledger Reconciliation, Imbalance Block, Opening TB)

from decimal import Decimal
from app import app
from services.pg.db_pool import get_db_cursor
from services.pg.pg_accounts import add_account
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_financial_reports import get_trial_balance_pg, get_balance_sheet_pg
from services.pg.pg_integrity_radar import check_accounting_integrity
from services.security.token_auth import generate_auth_token
from tests.audit.audit_helpers import get_live_fixtures, existing_operational_tables


def run_f3_opening_balances_and_trial_balance():
    with get_db_cursor(commit=False) as cur:
        fx = get_live_fixtures(cur)

    with get_db_cursor(commit=True, system_bypass=True) as cur:
        tbls = existing_operational_tables(cur)
        if tbls:
            cur.execute("TRUNCATE TABLE " + ", ".join(f"public.{t}" for t in tbls) + " RESTART IDENTITY CASCADE;")
        cur.execute("UPDATE public.chart_of_accounts SET opening_balance = 0.0000, current_balance = 0.0000;")

    cap_leaf = add_account({
        "code": f"{fx['equity_parent_code']}.99", "name": "رأس مال افتتاحي اختباري",
        "type": "حقوق ملكية", "parent_code": fx["equity_parent_code"],
        "normal_balance": "Credit", "is_group": False, "is_postable": True,
    })

    svc_unbal_blocked = False
    try:
        add_journal_entry({
            "date": "2026-01-01", "ref_type": "Opening", "description": "Unbalanced Opening",
            "lines": [
                {"account_id": fx["cash_acc"], "debit": 50000, "credit": 0},
                {"account_id": cap_leaf["id"], "debit": 0, "credit": 49999.99},
            ],
        })
    except ValueError:
        svc_unbal_blocked = True

    app.testing = True
    token = generate_auth_token({"id": fx["user"]["id"], "username": fx["user"]["username"], "role": fx["user"]["role"]})
    api_resp = app.test_client().post(
        "/api/journal",
        json={
            "date": "2026-01-01", "ref_type": "Opening", "description": "Unbalanced API Opening",
            "lines": [
                {"account_id": fx["cash_acc"], "debit": 50000, "credit": 0},
                {"account_id": cap_leaf["id"], "debit": 0, "credit": 45000},
            ],
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    api_unbal_blocked = (api_resp.status_code >= 400) or ((api_resp.get_json(silent=True) or {}).get("success") is False)
    assert svc_unbal_blocked and api_unbal_blocked, f"Unbalanced opening not blocked: svc={svc_unbal_blocked}, api={api_unbal_blocked}"

    with get_db_cursor(commit=True) as cur:
        cur.execute("INSERT INTO public.customers (id, name, phone, current_balance) VALUES ('OP-C1', 'عميل افتتاحي', '771111111', 25000.0000);")
        cur.execute("INSERT INTO public.suppliers (id, name, phone, current_balance) VALUES ('OP-S1', 'مورد افتتاحي', '772222222', 15000.0000);")
        cur.execute(
            "INSERT INTO public.inventory (id, item_code, name, type, unit, quantity, reserved_qty, unit_cost, currency, location, status) "
            "VALUES ('OP-I1', 'OP-I1', 'قماش حرير افتتاحي', 'Fabric', 'متر', 10.0000, 0.0, 2000.0000, %s, %s, 'Available'), "
            "       ('OP-I2', 'OP-I2', 'قماش دانتيل افتتاحي', 'Fabric', 'متر', 20.0000, 0.0, 500.0000, %s, %s, 'Available');",
            (fx["base_curr"], fx["warehouse_id"], fx["base_curr"], fx["warehouse_id"]),
        )
        cur.execute(
            "INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty) "
            "VALUES (%s, %s, 'OP-I1', 10.0000, 0.0), (%s, %s, 'OP-I2', 20.0000, 0.0);",
            (f"WS-OP-I1-{fx['warehouse_id']}", fx["warehouse_id"], f"WS-OP-I2-{fx['warehouse_id']}", fx["warehouse_id"]),
        )

    add_journal_entry({
        "date": "2026-01-01", "ref_type": "Opening", "ref_id": "OPEN-2026",
        "description": "القيد الافتتاحي الموحد لعام 2026",
        "lines": [
            {"account_id": fx["cash_acc"], "debit": 50000, "credit": 0},
            {"account_id": fx["bank_acc"], "debit": 80000, "credit": 0},
            {"account_id": fx["ar_acc"], "debit": 25000, "credit": 0},
            {"account_id": fx["warehouse_acc"], "debit": 30000, "credit": 0},
            {"account_id": fx["ap_acc"], "debit": 0, "credit": 15000},
            {"account_id": cap_leaf["id"], "debit": 0, "credit": 170000},
        ],
    })

    with get_db_cursor(commit=False) as cur:
        ids = [fx["cash_acc"], fx["bank_acc"], fx["ar_acc"], fx["warehouse_acc"], fx["ap_acc"], cap_leaf["id"], fx["equity_parent_id"]]
        cur.execute("SELECT id, current_balance FROM public.chart_of_accounts WHERE id = ANY(%s);", (ids,))
        bals = {r["id"]: Decimal(str(r["current_balance"])) for r in cur.fetchall()}
        cur.execute("SELECT COALESCE(SUM(current_balance), 0) AS s FROM public.customers;")
        sub_ar = Decimal(str(cur.fetchone()["s"]))
        cur.execute("SELECT COALESCE(SUM(current_balance), 0) AS s FROM public.suppliers;")
        sub_ap = Decimal(str(cur.fetchone()["s"]))
        cur.execute("SELECT COALESCE(SUM(quantity * unit_cost), 0) AS s FROM public.inventory;")
        sub_inv = Decimal(str(cur.fetchone()["s"]))

    assert bals[fx["cash_acc"]] == Decimal("50000.0000"), f"cash mismatch: {bals}"
    assert bals[fx["bank_acc"]] == Decimal("80000.0000"), f"bank mismatch: {bals}"
    assert bals[fx["ar_acc"]] == sub_ar == Decimal("25000.0000"), f"AR mismatch: gl={bals[fx['ar_acc']]} sub={sub_ar}"
    assert bals[fx["ap_acc"]] == sub_ap == Decimal("15000.0000"), f"AP mismatch: gl={bals[fx['ap_acc']]} sub={sub_ap}"
    assert bals[fx["warehouse_acc"]] == sub_inv == Decimal("30000.0000"), f"INV mismatch: gl={bals[fx['warehouse_acc']]} sub={sub_inv}"
    assert bals[cap_leaf["id"]] == Decimal("170000.0000"), f"cap_leaf mismatch: {bals[cap_leaf['id']]}"
    assert bals[fx["equity_parent_id"]] == Decimal("170000.0000"), f"equity_parent rollup mismatch: parent={fx['equity_parent_id']} val={bals[fx['equity_parent_id']]}"

    tb = get_trial_balance_pg({"start_date": "2026-01-01", "end_date": "2026-01-01"})
    bs = get_balance_sheet_pg({"end_date": "2026-01-01"})
    radar = check_accounting_integrity()
    assert tb["is_balanced"] is True and tb["diff"] == 0.0, f"TB unbalanced: {tb}"
    assert tb["grand_total_debit"] == 185000.0 and tb["grand_total_credit"] == 185000.0, f"TB totals wrong: dr={tb['grand_total_debit']} cr={tb['grand_total_credit']}"
    assert bs["isBalanced"] is True and bs["diff"] == 0.0 and bs["totalAssets"] == 185000.0, f"BS mismatch: {bs}"
    assert radar["overall_status"] == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar["equations"]), f"Radar mismatch: {radar}"
    return f"unbal_blocked(svc+api)=True, subledgers_match_no_dup(AR={sub_ar},AP={sub_ap},INV={sub_inv}), opening_TB_diff={tb['diff']}, BS_diff={bs['diff']}, radar=HEALTHY"