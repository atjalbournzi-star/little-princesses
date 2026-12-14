# tests/audit/test_uat_regressions.py
# UAT1: Split-Payment POS Return Reversal on RLS journal_entry_lines, SEC1 vs Vendor & UI Contracts
# Architectural Standards: Strictly <= 190 lines

import datetime
from decimal import Decimal
from pathlib import Path
from services.pg.db_pool import get_db_cursor
from services.pg.pg_ready_products import create_ready_product_with_variants
from services.pg.pg_orders_write import add_order
from services.pg.pg_pos_return import return_pos_order_atomic, _resolve_account_dynamic
from services.pg.account_resolver import resolve_inventory_account, resolve_leaf_account
from services.pg.pg_integrity_radar import check_accounting_integrity
from tests.audit.audit_helpers import get_live_fixtures, clean_operational_tables as _clean_ops

REPO_ROOT = Path(__file__).resolve().parents[2]
UI_CONTRACTS = [
    ("apps/web-erp/vite.config.js", ["'/static/uploads'"], []),
    ("apps/web-erp/src/components/ui/AuthImage.jsx", ["'/static/uploads/'", "'/api/v1/media/'"], []),
    ("apps/web-erp/src/features/inventory/components/AddReadyProductModal.jsx", ["AuthImage", "portal", 'zIndexClass="z-[100]"', "toNum"], []),
    ("apps/web-erp/src/features/inventory/components/ReadyProductMatrixTable.jsx", [r"[\u0660-\u0669]", "toNum"], ["placeholder="]),
    ("apps/web-erp/src/features/inventory/components/InventoryTable.jsx", ["<AuthImage"], ["<img"]),
    ("apps/web-erp/src/features/orders/components/POSCatalog.jsx", ["<AuthImage"], []),
    ("apps/web-erp/src/features/orders/components/POSVariantPicker.jsx", ["<AuthImage"], []),
    ("apps/web-erp/src/components/print/ThermalReceiptTemplate.jsx", ["isPosSale ? 'المدفوع:'", "{!isPosSale && ("], []),
    ("apps/web-erp/src/features/orders/components/POSCartPayment.jsx", ["toAsciiDigits", 'dir="ltr"'], []),
    ("apps/web-erp/src/features/orders/components/POSExchangeModal.jsx", ["portal", 'zIndexClass="z-[100]"', r"[\u0660-\u0669]"], []),
]


def _verify_split_pos_return_rls() -> str:
    _clean_ops()
    today = datetime.date.today().isoformat()
    pkey = today[:7]
    locked_snap = None
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute("SELECT is_locked, locked_by, locked_at, notes FROM public.fiscal_periods WHERE period_key = %s;", (pkey,))
        p_row = cur.fetchone()
        if p_row and p_row["is_locked"]:
            locked_snap = dict(p_row)
            cur.execute("UPDATE public.fiscal_periods SET is_locked = FALSE, locked_by = NULL, locked_at = NULL WHERE period_key = %s;", (pkey,))

    try:
        with get_db_cursor(commit=False) as cur:
            fx = get_live_fixtures(cur)

        prod = create_ready_product_with_variants({
            "name": "فستان اختبار المرتجع المقسم", "warehouse_id": fx["warehouse_id"],
            "entry_date": today, "user_id": fx["user_id"],
            "variants": [{"age_size": "6-8Y", "color_name": "أبيض", "cost_price": 5000, "selling_price": 10000, "stock_qty": 5}],
        })
        with get_db_cursor(commit=False) as cur:
            cur.execute("SELECT account_id FROM public.warehouses WHERE id = %s;", (fx["warehouse_id"],))
            wh_row = cur.fetchone() or {}
            inv_acc = str(resolve_leaf_account(cur, wh_row.get("account_id") or resolve_inventory_account(cur, fx["warehouse_id"]), fx["base_curr"]))
            cogs_acc = str(_resolve_account_dynamic(cur, "cogs"))

        v = prod["variants"][0]
        sale = add_order({
            "is_pos": True, "order_date": today, "user_id": fx["user_id"],
            "split_payment_details": {"cash_amount": 5000, "bank_amount": 5000, "bank_account_id": fx["bank_acc"]},
            "items": [{"variant_id": v["id"], "quantity": 1, "unit_price": 10000}],
        })
        ret = return_pos_order_atomic(sale["id"], {"reason": "اختبار عكس مرتجع مقسم", "return_date": today, "user_id": fx["user_id"]})
        assert ret.get("success") is True and Decimal(str(ret.get("cogs_reversed", 0))) == Decimal("5000.0000")

        with get_db_cursor(commit=False) as cur:
            cur.execute("""
                SELECT l.account_id,
                       COALESCE(SUM(COALESCE(l.debit_base, l.debit, 0)), 0) AS dr,
                       COALESCE(SUM(COALESCE(l.credit_base, l.credit, 0)), 0) AS cr
                FROM public.journal_entry_lines l
                JOIN public.journal_entries j ON (l.entry_id = j.id OR l.entry_id = j.entry_no)
                WHERE j.status IN ('Posted', 'Reversed')
                GROUP BY l.account_id;
            """)
            ledger = {str(r["account_id"]): (Decimal(str(r["dr"])), Decimal(str(r["cr"]))) for r in cur.fetchall()}
            cur.execute("SELECT stock_qty FROM public.product_variants WHERE id = %s;", (v["id"],))
            qty_after = Decimal(str(cur.fetchone()["stock_qty"]))

        tot_dr = sum((p[0] for p in ledger.values()), Decimal("0"))
        tot_cr = sum((p[1] for p in ledger.values()), Decimal("0"))
        assert tot_dr == tot_cr, f"RLS journal_entry_lines imbalanced: dr={tot_dr} cr={tot_cr}"

        cash_dr, cash_cr = ledger.get(str(fx["cash_acc"]), (Decimal("0"), Decimal("0")))
        bank_dr, bank_cr = ledger.get(str(fx["bank_acc"]), (Decimal("0"), Decimal("0")))
        rev_dr, rev_cr = ledger.get(str(fx["rev_acc"]), (Decimal("0"), Decimal("0")))
        cogs_dr, cogs_cr = ledger.get(cogs_acc, (Decimal("0"), Decimal("0")))
        inv_dr, inv_cr = ledger.get(inv_acc, (Decimal("0"), Decimal("0")))

        assert cash_dr == cash_cr == Decimal("5000"), f"Cash reversal mismatch: {cash_dr}/{cash_cr}"
        assert bank_dr == bank_cr == Decimal("5000"), f"Bank reversal mismatch: {bank_dr}/{bank_cr}"
        assert rev_dr == rev_cr == Decimal("10000"), f"Revenue reversal mismatch: {rev_dr}/{rev_cr}"
        assert cogs_dr == cogs_cr == Decimal("5000"), f"COGS reversal mismatch: {cogs_dr}/{cogs_cr}"
        assert (inv_dr - inv_cr) == Decimal("25000") and qty_after == Decimal("5"), f"Inventory mismatch: net={inv_dr - inv_cr} qty={qty_after}"

        radar = check_accounting_integrity()
        assert radar.get("overall_status") == "HEALTHY" and all(eq["diff"] == 0.0 for eq in radar.get("equations", []))
        return "split_return_rls(101.1=5k,102.01=5k,401=10k,504=5k,105.03=25k,qty=5)=OK"
    finally:
        if locked_snap:
            with get_db_cursor(commit=True, system_bypass=True) as cur:
                cur.execute(
                    "UPDATE public.fiscal_periods SET is_locked = %s, locked_by = %s, locked_at = %s, notes = %s WHERE period_key = %s;",
                    (locked_snap["is_locked"], locked_snap["locked_by"], locked_snap["locked_at"], locked_snap["notes"], pkey),
                )

def _verify_sec1_and_vendor() -> str:
    from app import app
    client = app.test_client()
    r_health = client.get("/api/v1/health")
    r_up = client.get("/static/uploads/products/TENANT-01/probe.webp")
    r_med = client.get("/api/v1/media/TENANT-01/probe.webp")
    r_jwks = client.get("/api/v1/auth/.well-known/jwks.json")
    assert r_health.status_code == 200 and (r_health.get_json() or {}).get("status") == "ok"
    assert r_up.status_code == 401, f"Expected 401 on /static/uploads without JWT, got {r_up.status_code}"
    assert r_med.status_code == 401, f"Expected 401 on /api/v1/media without JWT, got {r_med.status_code}"
    assert r_jwks.status_code == 200 and "keys" in (r_jwks.get_json() or {})
    vendor_css = (REPO_ROOT / "apps/web-erp/public/static/vendor/fonts/fonts.css").read_text(encoding="utf-8")
    vite_cfg = (REPO_ROOT / "apps/web-erp/vite.config.js").read_text(encoding="utf-8")
    assert "Cairo" in vendor_css and "'/static':" not in vite_cfg and '"/static":' not in vite_cfg
    return "sec1(uploads=401,media=401,jwks=200,vendor_cairo=OK)=OK"


def _verify_ui_contracts() -> str:
    for rel, must_have, must_not in UI_CONTRACTS:
        src = (REPO_ROOT / rel).read_text(encoding="utf-8")
        for tok in must_have:
            assert tok in src, f"UI contract regression in {rel}: missing {tok!r}"
        for bad in must_not:
            assert bad not in src, f"UI contract regression in {rel}: forbidden {bad!r}"
    return f"ui_contracts({len(UI_CONTRACTS)}/10)=OK"


def run_uat1_split_return_sec1_and_ui_contracts():
    p1 = _verify_split_pos_return_rls()
    p2 = _verify_sec1_and_vendor()
    p3 = _verify_ui_contracts()
    return f"{p1}, {p2}, {p3}"