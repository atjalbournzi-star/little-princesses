# tests/audit/sim/sim_seed.py
# Fast Batch Master Data & Balanced Opening Seeder (50C, 30S, 100I, 3WH, Ready Products, HR, Fixed Assets)

from decimal import Decimal
from psycopg2.extras import execute_values
from services.pg.db_pool import get_db_cursor
from services.pg.decimal_math import DEC_0, to_dec
from services.pg.pg_accounts import add_account
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_ready_products import create_ready_product_with_variants
from services.pg.pg_employees import add_employee
from services.pg.pg_fixed_assets import acquire_fixed_asset
from services.security.period_lock import toggle_fiscal_period


def seed_full_year_world(fx, fy, rng, n_cust=50, n_sup=30, n_items=100):
    """ينشئ البيانات الأساسية المتوازنة للسنة المالية بدفعات SQL سريعة"""
    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT id, name, account_id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 3;")
        warehouses = [dict(r) for r in cur.fetchall()]
        assert len(warehouses) >= 3, f"Need at least 3 active warehouses, found {len(warehouses)}"
        cur.execute(
            "SELECT id FROM public.users WHERE is_active = TRUE AND LOWER(role) IN ('admin', 'accountant') AND id <> %s ORDER BY id ASC LIMIT 1;",
            (fx["user_id"],),
        )
        r_app = cur.fetchone()
        approver_id = r_app["id"] if r_app else fx["user_id"]

    for m in range(1, 13):
        toggle_fiscal_period(f"{fy:04d}-{m:02d}", is_locked=False, user_id=fx["user_id"], notes=f"Sim FY{fy}")

    cap_leaf = add_account({
        "code": f"{fx['equity_parent_code']}.98",
        "name": f"رأس مال المحاكاة التأسيسي {fy}",
        "type": "حقوق ملكية",
        "parent_code": fx["equity_parent_code"],
        "normal_balance": "Credit",
        "is_group": False,
        "is_postable": True,
    })

    customers, suppliers, items = [], [], []
    cust_rows, sup_rows, inv_rows, ws_rows = [], [], [], []
    open_ar, open_ap = DEC_0, DEC_0
    wh_inv_totals = {w["account_id"]: DEC_0 for w in warehouses}

    for i in range(1, n_cust + 1):
        cid, cname, cphone = f"SIM-C{i:03d}", f"عميلة محاكاة {i:03d}", f"77100{i:04d}"
        bal = Decimal("1000.0000") if i <= 10 else DEC_0
        open_ar = to_dec(open_ar + bal)
        cust_rows.append((cid, cname, cphone, bal))
        customers.append({"id": cid, "name": cname, "phone": cphone})

    for i in range(1, n_sup + 1):
        sid, sname, sphone = f"SIM-S{i:03d}", f"مورد محاكاة {i:03d}", f"77200{i:04d}"
        bal = Decimal("800.0000") if i <= 10 else DEC_0
        open_ap = to_dec(open_ap + bal)
        sup_rows.append((sid, sname, sphone, bal))
        suppliers.append({"id": sid, "name": sname, "phone": sphone})

    for i in range(1, n_items + 1):
        iid, iname = f"SIM-I{i:03d}", f"قماش محاكاة {i:03d}"
        wh = warehouses[(i - 1) % len(warehouses)]
        qty = Decimal(str(rng.randint(15, 40)))
        cost = Decimal(str(rng.choice([250, 400, 550, 750, 1000])))
        wh_inv_totals[wh["account_id"]] = to_dec(wh_inv_totals[wh["account_id"]] + to_dec(qty * cost))
        inv_rows.append((iid, iid, iname, "Fabric", "متر", qty, DEC_0, cost, fx["base_curr"], wh["id"], "Available"))
        ws_rows.append((f"WS-{iid}-{wh['id']}", wh["id"], iid, qty, DEC_0))
        items.append({"id": iid, "name": iname, "unit_cost": cost, "home_wh": wh["id"]})

    with get_db_cursor(commit=True) as cur:
        execute_values(cur, "INSERT INTO public.customers (id, name, phone, current_balance) VALUES %s;", cust_rows)
        execute_values(cur, "INSERT INTO public.suppliers (id, name, phone, current_balance) VALUES %s;", sup_rows)
        execute_values(cur, "INSERT INTO public.inventory (id, item_code, name, type, unit, quantity, reserved_qty, unit_cost, currency, location, status) VALUES %s;", inv_rows)
        execute_values(cur, "INSERT INTO public.warehouse_stock (id, warehouse_id, inventory_id, quantity, reserved_qty) VALUES %s;", ws_rows)

    open_cash, open_bank = Decimal("500000.0000"), Decimal("1000000.0000")
    total_inv_open = sum(wh_inv_totals.values(), DEC_0)
    open_capital = to_dec(open_cash + open_bank + open_ar + total_inv_open - open_ap)

    open_lines = [
        {"account_id": fx["cash_acc"], "debit": open_cash, "credit": 0},
        {"account_id": fx["bank_acc"], "debit": open_bank, "credit": 0},
    ]
    if open_ar > DEC_0:
        open_lines.append({"account_id": fx["ar_acc"], "debit": open_ar, "credit": 0})
    for acc_id, amt in wh_inv_totals.items():
        if amt > DEC_0:
            open_lines.append({"account_id": acc_id, "debit": amt, "credit": 0})
    if open_ap > DEC_0:
        open_lines.append({"account_id": fx["ap_acc"], "debit": 0, "credit": open_ap})
    open_lines.append({"account_id": cap_leaf["id"], "debit": 0, "credit": open_capital})

    add_journal_entry({
        "date": f"{fy:04d}-01-01", "ref_type": "Opening", "ref_id": f"SIM-OPEN-{fy}",
        "description": f"القيد الافتتاحي للمحاكاة السنوية {fy}", "lines": open_lines,
    })

    variants = []
    ready_specs = [
        ("فستان أميرات كلاسيك محاكاة", warehouses[0]["id"], 3500, 8500),
        ("فستان سهرة ملكي محاكاة", warehouses[1]["id"], 4500, 11000),
        ("فستان عيد مخملي محاكاة", warehouses[2]["id"], 5000, 12500),
    ]
    for pname, wh_id, c_p, s_p in ready_specs:
        rp = create_ready_product_with_variants({
            "name": pname, "warehouse_id": wh_id, "entry_date": f"{fy:04d}-01-02", "user_id": fx["user_id"],
            "variants": [
                {"age_size": "2-4Y", "color_name": "وردي", "cost_price": c_p, "selling_price": s_p, "stock_qty": 40},
                {"age_size": "4-6Y", "color_name": "أبيض", "cost_price": c_p + 200, "selling_price": s_p + 500, "stock_qty": 40},
                {"age_size": "6-8Y", "color_name": "ذهبي", "cost_price": c_p + 400, "selling_price": s_p + 1000, "stock_qty": 40},
            ],
        })
        variants.extend(rp["variants"])

    employees = [
        add_employee({"name": "سارة مصممة محاكاة", "role": "مصممة أزياء", "type": "راتب شهري", "salary": 25000, "currency": fx["base_curr"]}),
        add_employee({"name": "أمل خياطة محاكاة", "role": "خياطة أولى", "type": "راتب شهري", "salary": 18000, "currency": fx["base_curr"]}),
    ]

    fixed_assets = [
        acquire_fixed_asset({
            "name": "ماكينة خياطة Juki محاكاة", "category": "ماكينات خياطة",
            "acquisition_date": f"{fy:04d}-01-02", "depreciation_start_date": f"{fy:04d}-01-01",
            "acquisition_cost": Decimal("18000.0000"), "salvage_value": Decimal("3000.0000"),
            "useful_life_months": 15, "payment_account_id": fx["bank_acc"], "user_id": fx["user_id"],
        }),
        acquire_fixed_asset({
            "name": "ماكينة أوفرلوك محاكاة", "category": "ماكينات تطريز",
            "acquisition_date": f"{fy:04d}-01-02", "depreciation_start_date": f"{fy:04d}-01-01",
            "acquisition_cost": Decimal("12000.0000"), "salvage_value": Decimal("0.0000"),
            "useful_life_months": 12, "payment_account_id": fx["bank_acc"], "user_id": fx["user_id"],
        }),
        acquire_fixed_asset({
            "name": "مكواة بخار صناعية محاكاة", "category": "تجهيزات معمل",
            "acquisition_date": f"{fy:04d}-01-02", "depreciation_start_date": f"{fy:04d}-01-01",
            "acquisition_cost": Decimal("9000.0000"), "salvage_value": Decimal("600.0000"),
            "useful_life_months": 12, "payment_account_id": fx["cash_acc"], "user_id": fx["user_id"],
        }),
    ]

    return {
        "fx": fx, "fy": fy, "approver_id": approver_id, "warehouses": warehouses,
        "customers": customers, "suppliers": suppliers, "items": items,
        "variants": variants, "employees": employees, "fixed_assets": fixed_assets,
        "credit_purchases": [], "returnable_purchases": [], "pos_sales": [],
        "posted_expenses": [], "treasury_vouchers": [], "emp_adv_open": {e["id"]: DEC_0 for e in employees},
        "locked_months": [], "stats": {"valid_ok": 0, "faults_injected": 0, "faults_rejected": 0, "by_type": {}},
    }
