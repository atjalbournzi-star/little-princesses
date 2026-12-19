# tests/audit/test_bi1_profitability_capacity_forecast.py
# Wave BI1 Permanent Check #72: Unit Economics=GL P&L (0 diff), Capacity & Delivery Promise,
# Inventory Forecast/Dead Stock, Anomaly Radar, Formula-Safe CSV, RBAC 403 & FORCE RLS (<= 200L, ZERO_POLLUTION=True)

import pathlib
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from db_client import get_db_cursor
from services.pg.coa_guards import assert_postable_account
from services.pg.decimal_math import DEC_0, resolve_base_currency
from services.pg.journal_lines_helper import post_journal_entry_atomic
from services.pg.pg_bi_anomalies import (
    export_executive_csv,
    get_executive_cockpit_summary,
    run_financial_anomaly_scan,
)
from services.pg.pg_bi_capacity import (
    calculate_promised_delivery_date,
    get_atelier_capacity_snapshot,
)
from services.pg.pg_bi_inventory_forecast import get_inventory_forecast_report
from services.pg.pg_bi_profitability import get_unit_economics_report
from services.pg.pg_sequences import get_next_sequence_number
from services.security.rbac import invalidate_user_auth_cache

_BI1_TABLES = ("bi_stage_capacity_profiles", "bi_seasonal_multipliers", "bi_anomaly_alerts")


def _assert_ui_and_decimal_contracts():
    root = pathlib.Path(__file__).resolve().parents[2]
    api_js = (root / "apps/web-erp/src/services/api/biApi.js").read_text(encoding="utf-8")
    assert "apiFetch" in api_js and "/api/v1/bi/executive-summary" in api_js and "fetch(" not in api_js
    for rel in (
        "apps/web-erp/src/features/bi/ExecutiveCockpitView.jsx",
        "apps/web-erp/src/features/bi/BiProfitabilityCapacityPanel.jsx",
        "apps/web-erp/src/features/bi/BiInventoryAnomaliesPanel.jsx",
    ):
        txt = (root / rel).read_text(encoding="utf-8")
        assert len(txt.splitlines()) <= 220 and "<table" not in txt and "fixed inset-0" not in txt
        assert "dangerouslySetInnerHTML" not in txt and "fetch(" not in txt
    for rel in (
        "services/pg/pg_bi_profitability.py",
        "services/pg/pg_bi_capacity.py",
        "services/pg/pg_bi_inventory_forecast.py",
        "services/pg/pg_bi_anomalies.py",
    ):
        assert "float(" not in (root / rel).read_text(encoding="utf-8"), f"Forbidden float() in {rel}"


def _assert_rbac_403():
    from app import create_app

    client = create_app().test_client()
    assert client.get("/api/v1/bi/executive-summary").status_code == 401
    claims = {"uid": "USR-BI1-DE", "u": "bi1_de", "tid": "TENANT-01", "role": "data_entry"}
    user = {"id": "USR-BI1-DE", "username": "bi1_de", "role": "data_entry", "is_active": True, "tenant_id": "TENANT-01"}
    invalidate_user_auth_cache()
    with (
        patch("services.security.rbac.verify_auth_token", return_value=claims),
        patch("services.security.rbac.fetch_verified_session_user", return_value=user),
    ):
        for path in ("/api/v1/bi/executive-summary", "/api/v1/bi/profitability", "/api/v1/bi/inventory-forecast", "/api/v1/bi/export.csv"):
            resp = client.get(path, headers={"Authorization": "Bearer bi1.test.tok"})
            assert resp.status_code == 403, f"Expected 403 for data_entry on {path}, got {resp.status_code}"
    invalidate_user_auth_cache()


def _seed_bi1_fixtures(cur, tid: str, curr: str, today: date):
    cur.execute("INSERT INTO public.customers (id, name, phone, platform, city) VALUES ('CUST-BI1-1', 'سارة الاختبار', '967771112233', 'whatsapp', 'صنعاء') ON CONFLICT (id) DO NOTHING;")
    cur.execute(
        "INSERT INTO public.products (id, sku, model_name, category, base_price, cost_price, currency, status, packaging_cost, standard_labor_minutes) "
        "VALUES ('PROD-BI1-1', 'SKU-BI1-1', '=CMD|EVIL_MODEL', 'EVENT', 1000.00, 200.00, %s, 'active', 15.00, 180) ON CONFLICT (id) DO NOTHING;",
        (curr,),
    )
    cur.execute(
        "INSERT INTO public.orders (id, order_no, customer_id, product_id, quantity, order_date, currency, exchange_rate, subtotal, discount, tax, total_amount, paid_amount, delivery_fee, status) "
        "VALUES ('ORD-BI1-1', 'LP-BI1-01', 'CUST-BI1-1', 'PROD-BI1-1', 1, %s, %s, 1, 1000.00, 100.00, 0, 900.00, 900.00, 30.00, 'confirmed'), "
        "('ORD-BI1-DISC', 'LP-BI1-DISC', 'CUST-BI1-1', 'PROD-BI1-1', 1, %s, %s, 1, 1000.00, 350.00, 0, 650.00, 650.00, 0, 'confirmed') ON CONFLICT (id) DO NOTHING;",
        (today.isoformat(), curr, today.isoformat(), curr),
    )
    cur.execute(
        "INSERT INTO public.order_items (id, order_id, product_id, product_name, age_size, quantity, unit_price, total_price, cost_price) "
        "VALUES ('OI-BI1-1', 'ORD-BI1-1', 'PROD-BI1-1', '=CMD|EVIL_MODEL', '6-8Y', 1, 1000.00, 1000.00, 200.00) ON CONFLICT (id) DO NOTHING;"
    )
    cur.execute(
        "INSERT INTO public.production_orders (id, production_order_no, order_id, product_id, product_name, stage, status, pieces_count, wip_material_cost, wip_labor_cost, packager_wage) "
        "VALUES ('PO-BI1-1', 'PO-BI1-01', 'ORD-BI1-1', 'PROD-BI1-1', '=CMD|EVIL_MODEL', 'sewing', 'in_progress', 1, 250.00, 120.00, 10.00) ON CONFLICT (id) DO NOTHING;"
    )
    cur.execute(
        "INSERT INTO public.order_stages (id, production_order_id, order_id, stage_name, stage_fee, status) "
        "VALUES ('STG-BI1-1', 'PO-BI1-1', 'ORD-BI1-1', 'بروفة وتعديل', 25.00, 'completed') ON CONFLICT (id) DO NOTHING;"
    )
    cur.execute(
        "INSERT INTO public.inventory (id, item_code, name, category, unit, quantity, reserved_qty, unit_cost, min_limit, reorder_point, lead_time_days, safety_stock, status) VALUES ('INV-BI1-FAST', 'FAB-BI1-F', 'حرير سريع الدوران', 'fabric', 'm', 70, 0, 25.00, 5, 10, 7, 5, 'active'), ('INV-BI1-DEAD', 'FAB-BI1-D', 'قماش راكد قديم', 'fabric', 'm', 50, 0, 40.00, 0, 0, 7, 0, 'active') ON CONFLICT (id) DO NOTHING;"
    )
    cur.execute(
        "INSERT INTO public.production_variance_logs (id, tenant_id, production_order_id, inventory_id, pieces_count, unit_cost, standard_qty, allowable_scrap_qty, actual_qty, scrap_qty, normal_scrap_cost, abnormal_scrap_cost, material_usage_variance, expensed_variance_cost, status) "
        "VALUES ('VAR-BI1-1', %s, 'PO-BI1-1', 'INV-BI1-FAST', 1, 25.00, 3.0, 0.3, 4.5, 1.5, 20.00, 30.00, 10.00, 40.00, 'POSTED') ON CONFLICT (id) DO NOTHING;",
        (tid,),
    )
    cur.execute("SELECT id FROM public.warehouses ORDER BY id ASC LIMIT 1;")
    wh = cur.fetchone()
    wh_id = wh["id"] if wh else None
    cur.execute(
        "INSERT INTO public.inventory_transactions (id, inventory_id, warehouse_id, transaction_type, quantity, unit_cost, reference_type, reference_id, transaction_date) VALUES ('TX-BI1-1', 'INV-BI1-FAST', %s, 'OUT_PRODUCTION', 60, 25.00, 'PRODUCTION', 'PO-BI1-1', %s) ON CONFLICT (id) DO NOTHING;",
        (wh_id, (today - timedelta(days=5)).isoformat()),
    )
    cur.execute(
        "INSERT INTO public.bi_seasonal_multipliers (tenant_id, season_code, season_name_ar, start_date, end_date, demand_multiplier, capacity_buffer_days, is_active) "
        "VALUES (%s, 'RAMADAN_BI1', 'ذروة رمضان اختبار', %s, %s, 1.5000, 2, TRUE) ON CONFLICT (tenant_id, season_code) DO NOTHING;",
        (tid, (today - timedelta(days=2)).isoformat(), (today + timedelta(days=30)).isoformat()),
    )
    for i in range(1, 14):
        cur.execute(
            "INSERT INTO public.production_orders (id, production_order_no, order_id, product_id, product_name, stage, status, pieces_count) "
            "VALUES (%s, %s, 'ORD-BI1-1', 'PROD-BI1-1', 'LOAD', 'sewing', 'in_progress', 4) ON CONFLICT (id) DO NOTHING;",
            (f"PO-BI1-LD-{i}", f"PO-BI1-LD-{i}"),
        )
    a104, a401, a504, a105 = (assert_postable_account(cur, c, curr) for c in ("104", "401", "504", "105.01"))
    for d_acc, c_acc, amt, desc in ((a104, a401, Decimal("900.0000"), "BI1 rev"), (a504, a105, Decimal("250.0000"), "BI1 cogs")):
        post_journal_entry_atomic(
            cur, entry_no=get_next_sequence_number(cur, "JV", fallback_prefix="JV-"), entry_date=today.isoformat(),
            description=desc, debit_account_id=d_acc, credit_account_id=c_acc, amount=amt, total_amount=amt,
            base_amount=amt, ref_type="BI1_TEST", ref_id="ORD-BI1-1", currency=curr, exchange_rate=Decimal("1.000000"),
            created_by=None, lines=[(d_acc, "dr", amt, DEC_0, amt, DEC_0), (c_acc, "cr", DEC_0, amt, DEC_0, amt)],
        )


def _verify_rls(cur, tid_b: str):
    cur.execute(
        "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
        "(SELECT COUNT(*) FROM pg_policies p WHERE p.schemaname='public' AND p.tablename=c.relname) AS pols "
        "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relname = ANY(%s);",
        (list(_BI1_TABLES),),
    )
    rows = cur.fetchall()
    assert len(rows) == len(_BI1_TABLES) and all(r["relrowsecurity"] and r["relforcerowsecurity"] and r["pols"] >= 1 for r in rows)
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant';")
    if cur.fetchone():
        cur.execute("SAVEPOINT sp_bi1_rls; SET LOCAL ROLE lp_app_tenant;")
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_b,))
        cur.execute("SELECT COUNT(*) AS n FROM public.bi_anomaly_alerts;")
        assert cur.fetchone()["n"] == 0, "RLS failed to isolate bi_anomaly_alerts"
        cur.execute("ROLLBACK TO SAVEPOINT sp_bi1_rls;")


def run_bi1_profitability_capacity_forecast_anomaly():
    _assert_ui_and_decimal_contracts()
    _assert_rbac_403()
    today = date.today()
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT id FROM public.tenants ORDER BY id ASC LIMIT 1;")
        tid_a, tid_b = cur.fetchone()["id"], "TENANT-BI1-ISO"
        cur.execute("SAVEPOINT sp_bi1;")
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_a,))
        curr = resolve_base_currency(cur)
        _seed_bi1_fixtures(cur, tid_a, curr, today)

        prof = get_unit_economics_report(tid_a, {"start_date": today.isoformat(), "end_date": today.isoformat(), "group_by": "model"}, cur=cur)
        assert prof["gl_reconciliation"]["is_reconciled"] is True and prof["gl_reconciliation"]["unexplained_diff"] == "0.0000"
        seg = next(r for r in prof["rows"] if r["segment"] == "=CMD|EVIL_MODEL"); assert Decimal(seg["net_revenue"]) == Decimal("1550.0000")

        cap = get_atelier_capacity_snapshot(tid_a, horizon_days=14, ref_date=today, cur=cur)
        assert cap["bottleneck_stage"] == "sewing" and Decimal(cap["utilization_pct"]) > Decimal(85)
        promise = calculate_promised_delivery_date(tid_a, {"quantity": 3, "order_date": today.isoformat(), "requested_date": (today + timedelta(days=1)).isoformat()}, cur=cur)
        assert promise["is_requested_feasible"] is False and date.fromisoformat(promise["promised_date"]).weekday() != 4

        inv = get_inventory_forecast_report(tid_a, {"as_of_date": today.isoformat()}, cur=cur)
        by_id = {it["inventory_id"]: it for it in inv["items"]}
        assert by_id["INV-BI1-FAST"]["needs_reorder"] is True and Decimal(by_id["INV-BI1-FAST"]["suggested_order_qty"]) > DEC_0
        assert by_id["INV-BI1-DEAD"]["is_dead_stock"] is True and Decimal(inv["summary"]["frozen_capital"]) >= Decimal("2000.0000")

        scan = run_financial_anomaly_scan(tid_a, persist=True, lookback_days=30, cur=cur)
        types = {a["anomaly_type"] for a in scan["alerts"]}
        assert {"EXCEPTIONAL_DISCOUNT", "ABNORMAL_SCRAP_SPIKE"}.issubset(types), f"Missing anomalies: {types}"

        cockpit = get_executive_cockpit_summary(tid_a, {"start_date": today.isoformat(), "end_date": today.isoformat()}, cur=cur)
        assert cockpit["profitability"]["is_reconciled"] is True and cockpit["alerts"]["open_anomalies_count"] >= 2
        csv_txt = export_executive_csv(tid_a, section="profitability", params={"start_date": today.isoformat(), "end_date": today.isoformat()}, cur=cur)
        assert "'=CMD|EVIL_MODEL" in csv_txt and "\n=CMD|EVIL_MODEL" not in csv_txt

        _verify_rls(cur, tid_b)
        cur.execute("ROLLBACK TO SAVEPOINT sp_bi1;")
    return "BI1_PASS (unit_econ_gl_diff0+capacity_promise+abc_xyz_deadstock+anomaly_radar+csv_safe+rbac403+rls=OK, ZERO_POLLUTION=True)"
