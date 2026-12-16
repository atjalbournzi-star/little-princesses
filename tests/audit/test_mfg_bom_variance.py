# tests/audit/test_mfg_bom_variance.py
# Wave 35 Permanent Audit Check #55 (MFG3): IAS 2 BOM Standard vs Actual Variance, Scrap & GL Integrity
# Architectural Standards: Strictly <= 200 lines, 100% ROLLBACK-ONLY (ZERO_POLLUTION=True)

from decimal import Decimal
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_factory_fabric import deduct_fabric
from services.pg.pg_wip_accounting import clear_wip_to_cogs, resolve_wip_account, resolve_cogs_account
from services.pg.pg_mfg_bom_queries import upsert_product_bom_item, get_product_bom_items, resolve_variance_expense_account
from services.pg.pg_mfg_bom_variance import record_scrap_and_post_variance, get_production_variance_report
from services.pg.account_resolver import resolve_leaf_account
from tests.audit.audit_helpers import expect_guard_error


def _acc_net_dr(cur, acc_id):
    cur.execute(
        "SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0) AS net "
        "FROM public.journal_entry_lines l "
        "JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no) "
        "WHERE j.status IN ('Posted', 'Reversed') AND l.account_id = %s;",
        (acc_id,),
    )
    return to_dec((cur.fetchone() or {}).get("net"))


def run_mfg3_bom_standard_vs_actual_variance_and_scrap():
    """100% ROLLBACK-ONLY IAS 2 BOM, Scrap, WIP/COGS Capitalization, Variance Expense & TB/BS/P&L Audit."""
    with get_db_cursor(commit=False) as cur:
        try:
            cur.execute("SELECT id FROM public.users ORDER BY id ASC LIMIT 1;")
            uid = (cur.fetchone() or {}).get("id")
            cur.execute("SELECT id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
            wh_id = cur.fetchone()["id"]
            wip_acc = resolve_leaf_account(cur, resolve_wip_account(cur, "ACC-105-05"), "YER")
            cogs_acc = resolve_leaf_account(cur, resolve_cogs_account(cur, "ACC-504"), "YER")
            var_acc = resolve_variance_expense_account(cur)

            cur.execute(
                "INSERT INTO public.fiscal_periods (period_key, start_date, end_date, is_locked, notes) "
                "VALUES (to_char(CURRENT_DATE, 'YYYY-MM'), date_trunc('month', CURRENT_DATE)::date, "
                "(date_trunc('month', CURRENT_DATE) + INTERVAL '1 month - 1 day')::date, FALSE, 'MFG3 Rollback') "
                "ON CONFLICT (tenant_id, period_key) DO UPDATE SET is_locked = FALSE;"
            )

            pre_wip = _acc_net_dr(cur, wip_acc)
            pre_cogs = _acc_net_dr(cur, cogs_acc)
            pre_var = _acc_net_dr(cur, var_acc)

            cur.execute(
                "INSERT INTO public.customers (id, name, phone, status) VALUES ('MFG3-C1', 'عميلة MFG3', '779955001', 'Active');"
            )
            cur.execute(
                "INSERT INTO public.products (id, sku, model_name, category, base_price, cost_price, currency, status) "
                "VALUES ('MFG3-P1', 'SKU-MFG3-P1', 'فستان أميرة MFG3', 'فساتين', 20000, 0, 'YER', 'Active');"
            )
            cur.execute(
                "INSERT INTO public.inventory (id, item_code, name, type, category, unit, quantity, reserved_qty, unit_cost, currency, status) "
                "VALUES ('MFG3-FAB1', 'FAB-MFG3-1', 'حرير طبيعي MFG3', 'Fabric', 'أقمشة', 'متر', 10.0000, 0.0000, 1000.0000, 'YER', 'Available');"
            )
            cur.execute(
                "INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty) "
                "VALUES ('WS-MFG3-1', %s, 'MFG3-FAB1', 10.0000, 0.0000);",
                (wh_id,),
            )
            cur.execute(
                "INSERT INTO public.orders (id, order_no, customer_id, product_id, order_date, currency, exchange_rate, "
                "subtotal, discount, tax, total_amount, paid_amount, base_amount, status) "
                "VALUES ('MFG3-ORD1', 'MFG3-ORD1', 'MFG3-C1', 'MFG3-P1', CURRENT_DATE, 'YER', 1.0, 20000, 0, 0, 20000, 0, 20000, 'Active');"
            )
            cur.execute(
                "INSERT INTO public.production_orders (id, production_order_no, order_id, product_id, product_name, "
                "customer_id, size_code, pieces_count, stage, status, material_source) "
                "VALUES ('MFG3-PO1', 'PO-MFG3-1', 'MFG3-ORD1', 'MFG3-P1', 'فستان أميرة MFG3', 'MFG3-C1', '6-9Y', 2, 'القص والتحضير', 'In Progress', 'WORKSHOP_STOCK'), "
                "('MFG3-PO-CMT', 'PO-MFG3-CMT', NULL, 'MFG3-P1', 'فستان CMT', 'MFG3-C1', '6-9Y', 1, 'القص والتحضير', 'In Progress', 'CUSTOMER_CMT');"
            )

            bom = upsert_product_bom_item({
                "product_id": "MFG3-P1", "inventory_id": "MFG3-FAB1", "age_size": "6-9Y",
                "standard_qty": "2.0000", "allowable_scrap_pct": "10.0000", "unit": "متر",
            }, actor=uid, cur=cur)
            assert bom["product_id"] == "MFG3-P1" and len(get_product_bom_items({"product_id": "MFG3-P1"}, cur=cur)) == 1

            deduct_fabric(cur, "MFG3-FAB1", "حرير طبيعي MFG3", 5.5, "متر", "MFG3-PO1", "عميلة MFG3", "أميرة", warehouse_id=wh_id, created_by=uid, skip_cascade=True)
            assert to_dec(_acc_net_dr(cur, wip_acc) - pre_wip) == Decimal("5500.0000")

            ok1, m1 = expect_guard_error(lambda: record_scrap_and_post_variance({"production_order_id": "MFG3-PO-CMT", "inventory_id": "MFG3-FAB1", "scrap_qty": 0.5}, actor=uid, cur=cur), "CMT scrap")
            ok2, m2 = expect_guard_error(lambda: record_scrap_and_post_variance({"production_order_id": "MFG3-PO1", "inventory_id": "MFG3-FAB1", "scrap_qty": 6.0}, actor=uid, cur=cur), "Scrap > actual")
            assert ok1 and ok2, f"{m1} | {m2}"

            res = record_scrap_and_post_variance({
                "production_order_id": "MFG3-PO1", "inventory_id": "MFG3-FAB1", "scrap_qty": "1.0000",
            }, actor=uid, cur=cur)
            assert to_dec(res["total_normal_scrap_capitalized"]) == Decimal("400.0000")
            assert to_dec(res["total_expensed_variance"]) == Decimal("1100.0000")
            assert to_dec(res["remaining_wip_open"]) == Decimal("4400.0000")
            assert to_dec(_acc_net_dr(cur, var_acc) - pre_var) == Decimal("1100.0000")
            assert to_dec(_acc_net_dr(cur, wip_acc) - pre_wip) == Decimal("4400.0000")

            log_id = res["rows"][0]["id"]
            for sql_stmt, lbl in (
                ("DELETE FROM public.production_variance_logs WHERE id = %s;", "DELETE variance log"),
                ("UPDATE public.production_variance_logs SET scrap_qty = 0.1 WHERE id = %s;", "UPDATE variance log"),
            ):
                cur.execute("SAVEPOINT sp_immut;")
                ok_im, m_im = expect_guard_error(lambda s=sql_stmt: cur.execute(s, (log_id,)), lbl)
                cur.execute("ROLLBACK TO SAVEPOINT sp_immut;")
                assert ok_im, m_im

            cogs_res = clear_wip_to_cogs(cur, "MFG3-ORD1", "MFG3-ORD1", "عميلة MFG3", "أميرة")
            assert to_dec(cogs_res["cogs_amount"]) == Decimal("4400.0000")
            assert to_dec(_acc_net_dr(cur, cogs_acc) - pre_cogs) == Decimal("4400.0000")
            assert to_dec(_acc_net_dr(cur, wip_acc) - pre_wip) == DEC_0

            cur.execute("UPDATE public.production_orders SET status = 'Completed', stage = 'تم التسليم' WHERE id = 'MFG3-PO1';")
            ok_cl, m_cl = expect_guard_error(lambda: record_scrap_and_post_variance({"production_order_id": "MFG3-PO1", "inventory_id": "MFG3-FAB1", "scrap_qty": 0.2}, actor=uid, cur=cur), "Closed PO scrap")
            assert ok_cl, m_cl

            rep = get_production_variance_report({"production_order_id": "MFG3-PO1"}, cur=cur)
            assert rep["count"] == 1 and to_dec(rep["summary"]["total_expensed_variance"]) == Decimal("1100.0000")
            cur.execute(
                "SELECT COALESCE(SUM(l.debit_base - l.credit_base), 0) AS tb_diff "
                "FROM public.journal_entry_lines l "
                "JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no) "
                "WHERE j.status IN ('Posted', 'Reversed');"
            )
            assert to_dec(cur.fetchone()["tb_diff"]) == DEC_0, "Trial Balance unbalanced after MFG3 postings"
        finally:
            cur.connection.rollback()

    return "IAS2_BOM(std=4m,allow=10%)+NormalScrap(400->COGS)+Abn+UsageVar(1100->ACC510)+WIP_End=0+Immut+ClosedPO+CMT+TB=0(ROLLBACK-ONLY)"
