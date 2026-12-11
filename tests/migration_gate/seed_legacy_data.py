# tests/migration_gate/seed_legacy_data.py
# Seeds Realistic Interconnected Legacy ERP Data (Arabic UTF-8, Special Chars, JSONB, NULLs, Multi-Currency)
# Architectural Standards: Strictly <= 220 lines per file

import hashlib
import json
from decimal import Decimal
from psycopg2 import sql


ARABIC_TRICKY_NAME = "الأَمِيرَةُ سَارَة  تَفْصِيلٌ خَاصّ 'O''Brien' \"تفتة\" \\ ; -- "
ARABIC_NOTES = "ملاحظات: فُستان تُلّ ودانتيل؛ رقم الطلب   لا يُحذف!"
TRICKY_JSONB = {
    "fabric": "تفتة تركي + دانتيل فرنسي",
    "special": "quote'double\"slash\\semi;dash--",
    "eastern_digits": "--",
    "optional_note": None,
}

TRACKED_TABLES = [
    "currencies", "chart_of_accounts", "warehouses", "cost_centers",
    "customers", "children", "measurements", "products", "inventory",
    "warehouse_stock", "suppliers", "purchases", "purchase_items",
    "orders", "order_items", "production_orders", "order_stages",
    "journal_entries", "journal_entry_lines", "payments", "expenses",
    "employees", "payroll", "payroll_runs", "payroll_items",
    "employee_advances", "piece_rate_logs", "tailor_commissions",
    "number_sequences", "campaigns",
]


def _table_columns(cur, table: str, schema: str = "public") -> set:
    cur.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = %s AND table_name = %s "
        "AND COALESCE(is_generated, 'NEVER') = 'NEVER' "
        "AND COALESCE(identity_generation, '') <> 'ALWAYS'",
        (schema, table),
    )
    return {r[0] for r in cur.fetchall()}


def _insert_compat(cur, table: str, row: dict, schema: str = "public"):
    cols_avail = _table_columns(cur, table, schema)
    filtered = {k: v for k, v in row.items() if k in cols_avail}
    if not filtered:
        raise RuntimeError(f"No matching columns found for {schema}.{table}")
    keys = list(filtered.keys())
    vals = [json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for v in filtered.values()]
    stmt = sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) ON CONFLICT DO NOTHING").format(
        sql.Identifier(schema),
        sql.Identifier(table),
        sql.SQL(", ").join(sql.Identifier(k) for k in keys),
        sql.SQL(", ").join(sql.Placeholder() for _ in keys),
    )
    cur.execute(stmt, vals)


def seed_legacy_baseline(cur) -> dict:
    """Populates interconnected pre-migration legacy data across all core ERP domains."""
    for code, name, sym, rate, is_base in [
        ("YER", "ريال يمني", "ر.ي", Decimal("1.000000"), True),
        ("SAR", "ريال سعودي", "ر.س", Decimal("140.000000"), False),
        ("USD", "دولار أمريكي", "$", Decimal("530.000000"), False),
    ]:
        _insert_compat(cur, "currencies", {
            "code": code, "name": name, "symbol": sym,
            "exchange_rate": rate, "is_base": is_base, "is_active": True,
        })

    for aid, acode, aname, atype, acat, nat in [
        ("ACC-101", "101.1", "صندوق النقدية الرئيسي (YER)", "Assets", "Cash", "Debit"),
        ("ACC-102", "101.2", "صندوق الريال السعودي (SAR)", "Assets", "Cash", "Debit"),
        ("ACC-104", "104", "ذمم العملاء (حسابات القبض)", "Assets", "Customers", "Debit"),
        ("ACC-105", "105", "مخزون الأقمشة والخامات", "Assets", "Inventory", "Debit"),
        ("ACC-201", "201", "ذمم الموردين", "Liabilities", "Suppliers", "Credit"),
        ("ACC-401", "401", "إيرادات فساتين التفصيل", "Revenue", "Sales", "Credit"),
        ("ACC-501", "501", "مصروفات تشغيلية عامة", "Expenses", "Operating", "Debit"),
    ]:
        _insert_compat(cur, "chart_of_accounts", {
            "id": aid, "account_code": acode, "account_name": aname,
            "account_type": atype, "account_category": acat,
            "normal_balance": nat, "currency": "YER", "is_postable": True,
            "is_active": True, "current_balance": Decimal("0.0000"),
        })

    _insert_compat(cur, "warehouses", {
        "id": "WH-MAIN", "code": "WH-01", "name": "المستودع الرئيسي  صنعاء",
        "location": "السبعين", "account_id": "ACC-105", "is_active": True,
    })
    _insert_compat(cur, "cost_centers", {
        "id": "CC-ATELIER", "code": "CC-01", "name": "مركز تكلفة أتيليه التفصيل", "is_active": True,
    })
    _insert_compat(cur, "customers", {
        "id": "CUST-LEG-01", "name": ARABIC_TRICKY_NAME, "phone": "771234567",
        "email": None, "address": "صنعاء  شارع حدة", "notes": ARABIC_NOTES,
        "balance": Decimal("30000.0000"),
    })
    _insert_compat(cur, "children", {
        "id": "CHD-LEG-01", "customer_id": "CUST-LEG-01",
        "child_name": "الأميرة لَين", "gender": "أنثى", "age": 7,
    })
    _insert_compat(cur, "measurements", {
        "id": "MEAS-LEG-01", "customer_id": "CUST-LEG-01", "child_id": "CHD-LEG-01",
        "unit": "cm", "total_length": Decimal("83.0000"), "chest_circ": Decimal("69.0000"),
        "waist_circ": Decimal("62.0000"), "notes": ARABIC_NOTES,
    })
    _insert_compat(cur, "products", {
        "id": "PROD-LEG-01", "sku": "DRESS-LEG-001", "model_name": "فستان أميرة تفتة تركي",
        "category": "فساتين بنات", "currency": "YER", "price": Decimal("50000.0000"),
        "cost_price": Decimal("22000.0000"), "is_active": True,
    })
    _insert_compat(cur, "inventory", {
        "id": "INV-LEG-01", "item_code": "FAB-TAF-01", "name": "تفتة تركي وردي ملكي",
        "category": "أقمشة", "unit": "meter", "quantity": Decimal("40.0000"),
        "reserved_qty": Decimal("0.0000"), "unit_cost": Decimal("3500.0000"),
    })
    _insert_compat(cur, "warehouse_stock", {
        "id": "WS-LEG-01", "warehouse_id": "WH-MAIN", "inventory_id": "INV-LEG-01",
        "quantity": Decimal("40.0000"), "reserved_qty": Decimal("0.0000"),
        "available_qty": Decimal("40.0000"),
    })
    _insert_compat(cur, "suppliers", {
        "id": "SUP-LEG-01", "name": "شركة أقمشة التاج", "phone": "770001122",
        "email": None, "balance": Decimal("0.0000"),
    })
    _insert_compat(cur, "purchases", {
        "id": "PUR-LEG-01", "invoice_no": "PUR-2026-0001", "supplier_id": "SUP-LEG-01",
        "supplier_name": "شركة أقمشة التاج", "currency": "YER",
        "exchange_rate": Decimal("1.000000"), "total_amount": Decimal("140000.0000"),
        "base_amount": Decimal("140000.0000"), "status": "Posted",
    })
    _insert_compat(cur, "purchase_items", {
        "id": "PURI-LEG-01", "purchase_id": "PUR-LEG-01", "inventory_id": "INV-LEG-01",
        "item_name": "تفتة تركي وردي ملكي", "unit": "meter", "quantity": Decimal("40.0000"),
        "unit_price": Decimal("3500.0000"), "total_price": Decimal("140000.0000"),
    })
    _insert_compat(cur, "orders", {
        "id": "ORD-LEG-01", "order_no": "ORD-2026-0001", "customer_id": "CUST-LEG-01",
        "customer_name": ARABIC_TRICKY_NAME, "currency": "YER",
        "exchange_rate": Decimal("1.000000"), "total_amount": Decimal("50000.0000"),
        "paid_amount": Decimal("20000.0000"), "remaining_amount": Decimal("30000.0000"),
        "status": "Confirmed", "notes": ARABIC_NOTES,
    })
    _insert_compat(cur, "order_items", {
        "id": "ORDI-LEG-01", "order_id": "ORD-LEG-01", "product_id": "PROD-LEG-01",
        "quantity": Decimal("1.0000"), "unit_price": Decimal("50000.0000"),
        "total_price": Decimal("50000.0000"),
    })
    _insert_compat(cur, "production_orders", {
        "id": "PO-LEG-01", "production_order_no": "PRD-2026-0001", "order_id": "ORD-LEG-01",
        "product_id": "PROD-LEG-01", "status": "InProgress",
    })
    _insert_compat(cur, "order_stages", {
        "id": "STG-LEG-01", "production_order_id": "PO-LEG-01", "order_id": "ORD-LEG-01",
        "stage_name": "قص وخياطة", "status": "Pending", "wage": Decimal("4500.0000"),
    })

    for je_id, je_no, curr, rate, amt, base_amt, desc, acc_d, acc_c in [
        ("JE-LEG-01", "JV-2026-0001", "YER", Decimal("1.000000"), Decimal("50000.0000"), Decimal("50000.0000"), ARABIC_NOTES, "ACC-101", "ACC-401"),
        ("JE-LEG-02", "JV-2026-0002", "SAR", Decimal("140.000000"), Decimal("100.0000"), Decimal("14000.0000"), "قبض دفعة ريال سعودي", "ACC-102", "ACC-104"),
    ]:
        _insert_compat(cur, "journal_entries", {
            "id": je_id, "entry_no": je_no, "entry_date": "2026-12-01", "date": "2026-12-01",
            "description": desc, "currency": curr, "exchange_rate": rate,
            "amount": amt, "total_amount": amt, "base_amount": base_amt,
            "status": "Posted", "ref_type": "Manual", "ref_id": je_id,
        })
        _insert_compat(cur, "journal_entry_lines", {
            "id": f"{je_id}-D", "entry_id": je_id, "account_id": acc_d,
            "debit": amt, "credit": Decimal("0.0000"),
            "debit_base": base_amt, "credit_base": Decimal("0.0000"), "description": desc,
        })
        _insert_compat(cur, "journal_entry_lines", {
            "id": f"{je_id}-C", "entry_id": je_id, "account_id": acc_c,
            "debit": Decimal("0.0000"), "credit": amt,
            "debit_base": Decimal("0.0000"), "credit_base": base_amt, "description": desc,
        })

    _insert_compat(cur, "payments", {
        "id": "PAY-LEG-01", "payment_no": "RCV-2026-0001", "payment_type": "Receipt",
        "customer_id": "CUST-LEG-01", "order_id": "ORD-LEG-01", "account_id": "ACC-101",
        "target_account_id": "ACC-104", "currency": "YER", "exchange_rate": Decimal("1.000000"),
        "amount": Decimal("20000.0000"), "base_amount": Decimal("20000.0000"),
        "payment_method": "Cash", "date": "2026-12-01", "status": "Confirmed", "notes": ARABIC_NOTES,
    })
    _insert_compat(cur, "expenses", {
        "id": "EXP-LEG-01", "expense_no": "EXP-2026-0001", "date": "2026-12-02",
        "category": "كهرباء", "account_id": "ACC-501", "source_account_id": "ACC-101",
        "currency": "YER", "exchange_rate": Decimal("1.000000"), "amount": Decimal("8500.0000"),
        "subtotal_amount": Decimal("8500.0000"), "net_amount": Decimal("8500.0000"),
        "base_amount": Decimal("8500.0000"), "payment_method": "Cash", "status": "Posted", "notes": ARABIC_NOTES,
    })
    _insert_compat(cur, "employees", {
        "id": "EMP-LEG-01", "name": "فاطمة الخياطة", "role": "Tailor",
        "currency": "YER", "salary": Decimal("120000.0000"), "is_active": True,
    })
    _insert_compat(cur, "payroll", {
        "id": "PR-LEG-01", "payroll_no": "PR-2026-11", "employee_id": "EMP-LEG-01",
        "employee_name": "فاطمة الخياطة", "month": "2026-11", "currency": "YER",
        "basic_salary": Decimal("120000.0000"), "net_salary": Decimal("120000.0000"), "status": "Paid",
    })
    _insert_compat(cur, "payroll_runs", {
        "id": "PRUN-LEG-01", "run_no": "RUN-2026-11", "month": "2026-11",
        "currency": "YER", "total_gross": Decimal("120000.0000"),
        "total_net": Decimal("120000.0000"), "status": "Draft",
    })
    _insert_compat(cur, "payroll_items", {
        "id": "PRITM-LEG-01", "payroll_run_id": "PRUN-LEG-01", "employee_id": "EMP-LEG-01",
        "base_amount": Decimal("120000.0000"), "net_payable": Decimal("120000.0000"),
    })
    _insert_compat(cur, "employee_advances", {
        "id": "ADV-LEG-01", "employee_id": "EMP-LEG-01", "employee_name": "فاطمة الخياطة",
        "amount": Decimal("15000.0000"), "remaining_amount": Decimal("15000.0000"),
        "currency": "YER", "status": "Active",
    })
    _insert_compat(cur, "piece_rate_logs", {
        "id": "PRL-LEG-01", "worker_id": "EMP-LEG-01", "worker_name": "فاطمة الخياطة",
        "production_order_id": "PO-LEG-01", "stage_id": "sewing",
        "piece_rate_amount": Decimal("4500.0000"), "pieces_count": 1, "payment_status": "Pending",
    })
    _insert_compat(cur, "tailor_commissions", {
        "id": "TC-LEG-01", "production_order_id": "PO-LEG-01", "employee_id": "EMP-LEG-01",
        "employee_name": "فاطمة الخياطة", "stage": "sewing",
        "wage_amount": Decimal("4500.0000"), "status": "Pending",
    })
    _insert_compat(cur, "number_sequences", {
        "id": "SEQ-ORD", "entity": "orders", "sequence_key": "ORD",
        "prefix": "ORD-", "current_number": 42, "padding": 6, "description": "Orders Seq",
    })
    _insert_compat(cur, "campaigns", {
        "id": "CMP-LEG-01", "campaign_id": "CMP-LEG-01", "campaign_name": "حملة كولكشن الشتاء ", "platform": "Instagram",
        "status": "Active", "budget": Decimal("25000.0000"),
        "notes": json.dumps(TRICKY_JSONB, ensure_ascii=False),
    })
    return capture_legacy_snapshot(cur)


def capture_legacy_snapshot(cur) -> dict:
    """Captures deterministic row counts, NUMERIC(18,4) trial balance, and SHA-256 text/JSONB digests."""
    counts = {}
    for tbl in TRACKED_TABLES:
        sch = "public" if _table_exists(cur, "public", tbl) else "marketing"
        cur.execute(sql.SQL("SELECT COUNT(*) FROM {}.{}").format(sql.Identifier(sch), sql.Identifier(tbl)))
        counts[tbl] = int(cur.fetchone()[0])

    cur.execute(
        "SELECT COALESCE(SUM(debit_base), 0), COALESCE(SUM(credit_base), 0) "
        "FROM public.journal_entry_lines WHERE entry_id IN ('JE-LEG-01', 'JE-LEG-02')"
    )
    deb, crd = cur.fetchone()
    cur.execute("SELECT name, notes FROM public.customers WHERE id = 'CUST-LEG-01'")
    cname, cnotes = cur.fetchone()
    cur.execute("SELECT current_number FROM public.number_sequences WHERE sequence_key = 'ORD'")
    seq_ord = int(cur.fetchone()[0])

    fp_raw = f"{cname}|{cnotes}".encode("utf-8")
    return {
        "counts": counts,
        "debit_base": Decimal(str(deb)).quantize(Decimal("0.0001")),
        "credit_base": Decimal(str(crd)).quantize(Decimal("0.0001")),
        "arabic_sha256": hashlib.sha256(fp_raw).hexdigest(),
        "seq_ord": seq_ord,
    }


def _table_exists(cur, schema: str, table: str) -> bool:
    cur.execute(
        "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema = %s AND table_name = %s)",
        (schema, table),
    )
    return bool(cur.fetchone()[0])