# tests/audit/test_data1_zero_loss.py
# Wave 30 Permanent Gate 5 Check #53: End-to-End Zero-Data-Loss Contract (UI <-> API <-> DB)
# 100% ZERO_POLLUTION (Static Contracts + Error Translator + ROLLBACK-ONLY PostgreSQL Verification)

import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from services.security.error_translator import translate_shield_error, OptimisticLockError, WorkflowGuardError
from services.pg.optimistic_lock import assert_optimistic_lock, preserve_partial_str, safe_delete_factory_order

ROOT = Path(__file__).resolve().parents[2]


def _read(rel_path):
    p = ROOT / rel_path
    assert p.is_file(), f"Missing file: {rel_path}"
    return p.read_text(encoding="utf-8", errors="replace")


def _check_frontend_contracts():
    fe_root = ROOT / "apps" / "web-erp" / "src"
    rx_iso = re.compile(r"toISOString\s*\(\s*\)\s*\.\s*(?:slice|substring|split)")
    iso_hits = []
    for f in sorted(fe_root.rglob("*")):
        if f.is_file() and f.suffix.lower() in (".js", ".jsx", ".ts", ".tsx"):
            txt = f.read_text(encoding="utf-8", errors="replace")
            if rx_iso.search(txt):
                iso_hits.append(f.relative_to(ROOT).as_posix())
    assert not iso_hits, f"Timezone-shifting toISOString date slice found in: {iso_hits}"

    orders_api = _read("apps/web-erp/src/services/api/ordersApi.js")
    assert "salesAPI.createOrder({ id, ...data })" not in orders_api, "updateOrder must never silently fallback to createOrder"
    assert "resp.ok && res && res.success" in orders_api, "ordersApi must check resp.ok before returning success"

    exp_hook = _read("apps/web-erp/src/features/expenses/hooks/useExpenseActions.js")
    assert "await apiFetch('/api/accounts/save'" in exp_hook, "handleQuickAddCategory must await /api/accounts/save"
    assert "finally { setShowQuickAddCat(false)" not in exp_hook, "Must not close quick-add modal in finally block"

    fac_hook = _read("apps/web-erp/src/features/factory/hooks/useFactoryOrderActions.js")
    assert "catch (_e) {}" not in fac_hook, "handleFastTrackQc must not swallow approval errors"
    assert "expected_updated_at" in fac_hook, "Factory stage updates must pass expected_updated_at"

    set_hook = _read("apps/web-erp/src/features/settings/hooks/useSettingsActions.js")
    assert set_hook.index("settingsAPI.saveSettings(payload)") < set_hook.index("BrandService.saveProfile("), "Settings must persist to server before localStorage/BrandService"

    draft_hook = _read("apps/web-erp/src/hooks/useLocalDraft.js")
    assert "DB_FIELD_MAX_LENGTHS" in draft_hook and "useLocalDraft" in draft_hook, "useLocalDraft.js SSOT missing"
    for modal in (
        "apps/web-erp/src/features/orders/components/OrderFormModal.jsx",
        "apps/web-erp/src/features/vouchers/components/JournalVoucherModal.jsx",
        "apps/web-erp/src/features/purchases/components/PurchaseInvoiceModal.jsx",
    ):
        m_txt = _read(modal)
        assert "useLocalDraft" in m_txt and "clearDraft" in m_txt, f"Local Draft Recovery missing in {modal}"

    hist_modal = _read("apps/web-erp/src/features/customers/components/CustomerHistoryModal.jsx")
    assert "updated_at: getLocalTodayIso()" not in hist_modal, "CustomerHistoryModal must not send date string as updated_at"


def _check_backend_contracts():
    prod_src = _read("services/pg/pg_products.py")
    assert "fulfillment_mode = EXCLUDED.fulfillment_mode" in prod_src, "pg_products.py must persist fulfillment_mode"
    assert "assert_optimistic_lock" in prod_src, "pg_products.py must enforce optimistic lock"

    pur_upd = _read("services/pg/pg_purchases_update.py")
    assert "tax_amount = %s" in pur_upd and "allocate_exact" in pur_upd, "pg_purchases_update.py must preserve VAT & Decimal math"

    cust_fin = _read("services/pg/pg_customer_financials.py")
    assert "UPDATE measurements SET fabrics_data = %s::jsonb, total_amount = %s, price = %s, updated_at = CURRENT_TIMESTAMP" in cust_fin, "measurements UPDATE must refresh updated_at"

    code_opt, msg_opt = translate_shield_error(OptimisticLockError("تعارض تحديث متزامن"))
    assert code_opt == 409 and "تعارض" in msg_opt, f"Expected 409 for OptimisticLockError, got {code_opt}"

    class _FakeTrunc(Exception):
        pgcode = "22001"
    code_tr, msg_tr = translate_shield_error(_FakeTrunc("value too long for type character varying(30)"))
    assert code_tr == 400 and "الحد الأقصى" in msg_tr, f"Expected 400 for 22001 truncation, got {code_tr}"

    t1 = datetime(2026, 12, 16, 10, 0, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(seconds=5)
    assert_optimistic_lock({"updated_at": t1}, {"expected_updated_at": "2026-12-16T10:00:00Z"}, "الطلب")
    try:
        assert_optimistic_lock({"updated_at": t2}, {"expected_updated_at": t1.isoformat()}, "الطلب")
        raise AssertionError("Stale expected_updated_at should have raised OptimisticLockError")
    except OptimisticLockError:
        pass

    preserved = preserve_partial_str({"name": "A"}, ("city",), {"city": "صنعاء"}, "city", lambda x: str(x or "").strip())
    cleared = preserve_partial_str({"city": ""}, ("city",), {"city": "صنعاء"}, "city", lambda x: str(x or "").strip())
    assert preserved == "صنعاء" and cleared == "", f"Partial preservation mismatch: preserved={preserved!r}, cleared={cleared!r}"


def _check_db_rollback_only():
    from db_client import get_db_cursor
    with get_db_cursor(commit=False) as cur:
        cur.execute("""
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND (
                (table_name IN ('orders', 'production_orders', 'customers', 'products', 'measurements') AND column_name = 'updated_at')
                OR (table_name = 'products' AND column_name = 'fulfillment_mode')
                OR (table_name = 'purchases' AND column_name = 'tax_amount')
              );
        """)
        found = {(r['table_name'], r['column_name']) for r in (cur.fetchall() or [])}
        required = {
            ('orders', 'updated_at'), ('production_orders', 'updated_at'),
            ('customers', 'updated_at'), ('products', 'updated_at'),
            ('measurements', 'updated_at'), ('products', 'fulfillment_mode'),
            ('purchases', 'tax_amount'),
        }
        missing = required - found
        assert not missing, f"Missing required DB columns for DATA1: {sorted(missing)}"

        class _FakeCur:
            def execute(self, *_a, **_kw): pass
            def fetchone(self):
                return {"id": "PO-TST", "production_order_no": "PO-TST", "order_id": None, "status": "In Progress", "stage": "القص", "stock_received": False, "wip_mat": 1500, "wip_lab": 0, "wip_ovh": 0}
        try:
            safe_delete_factory_order(_FakeCur(), "PO-TST")
            raise AssertionError("safe_delete_factory_order must block deleting PO with active WIP")
        except WorkflowGuardError:
            pass


def run_data1_e2e_zero_data_loss_contract():
    stages = [
        ("UI", _check_frontend_contracts),
        ("API", _check_backend_contracts),
        ("DB", _check_db_rollback_only),
    ]
    passed = []
    for label, fn in stages:
        fn()
        passed.append(label)
    return f"DATA1_PASS [{'->'.join(passed)}]: Zero-Data-Loss, OptLock(409), Truncation(400), TZ-Safe, Drafts & Safe-Delete Verified"


if __name__ == "__main__":
    print(run_data1_e2e_zero_data_loss_contract())
