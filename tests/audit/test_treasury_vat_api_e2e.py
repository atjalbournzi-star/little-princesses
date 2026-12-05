# tests/audit/test_treasury_vat_api_e2e.py
# End-to-End Flask HTTP API Audit: Cheques, Bank Reconciliation, VAT Return Report & RBAC Guards

import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ.setdefault("PYTHONUTF8", "1")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app import app
from services.pg.db_pool import get_db_cursor, ensure_base_system_seed
from services.pg.pg_accounts import add_account
from services.pg.pg_journal import add_journal_entry
from services.pg.pg_purchases_write import add_purchase
from services.pg.pg_ready_products import create_ready_product_with_variants
from services.pg.pg_orders_write import add_order
from services.contracts_loader import ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_TAILOR, VAT_STANDARD
from services.security.period_lock import toggle_fiscal_period
from services.security.token_auth import generate_auth_token
from tests.audit.audit_helpers import snapshot_clean_state, restore_clean_state, assert_zero_pollution, get_live_fixtures


def _hdr(token):
    return {"Authorization": f"Bearer {token}", "Idempotency-Key": f"API-E2E-{uuid.uuid4().hex[:10]}"}


def main():
    t0 = time.monotonic()
    ensure_base_system_seed()
    snap = snapshot_clean_state()
    checks = []
    try:
        with get_db_cursor(commit=False) as cur:
            fx = get_live_fixtures(cur)
            cur.execute("SELECT id FROM public.warehouses WHERE is_active = TRUE ORDER BY id ASC LIMIT 1;")
            wh_id = cur.fetchone()["id"]

        toggle_fiscal_period("2026-06", is_locked=False, user_id=fx["user_id"], notes="API E2E Audit")
        cap = add_account({
            "code": f"{fx['equity_parent_code']}.94", "name": "رأس مال اختبار API الشامل",
            "type": "حقوق ملكية", "parent_code": fx["equity_parent_code"],
            "normal_balance": "Credit", "is_group": False, "is_postable": True,
        })
        with get_db_cursor(commit=True) as cur:
            cur.execute("INSERT INTO public.customers (id, name, phone, current_balance) VALUES ('API-C1', 'عميلة شيك API', '774000001', 15000.0000);")
        add_journal_entry({
            "date": "2026-06-01", "ref_type": "Opening", "ref_id": "OPEN-API-E2E",
            "description": "قيد افتتاحي لاختبار API",
            "lines": [
                {"account_id": "ACC-102-1", "debit": 100000, "credit": 0},
                {"account_id": "ACC-104", "debit": 15000, "credit": 0},
                {"account_id": cap["id"], "debit": 0, "credit": 115000},
            ],
        })

        app.testing = True
        client = app.test_client()
        admin_tok = generate_auth_token({"id": fx["user"]["id"], "username": fx["user"]["username"], "role": fx["user"]["role"]})
        created_tailor_id = None
        with get_db_cursor(commit=True) as cur:
            cur.execute("SELECT id, username, role FROM public.users WHERE is_active = TRUE AND LOWER(role) NOT IN (%s, %s) LIMIT 1;", (ROLE_ADMIN, ROLE_ACCOUNTANT))
            t_user = cur.fetchone()
            if not t_user:
                created_tailor_id = "USR-AUDIT-TAILOR-E2E"
                cur.execute(
                    "INSERT INTO public.users (id, username, password_hash, full_name, role, is_active) "
                    "VALUES (%s, 'audit_tailor_e2e', 'x', 'خياط اختبار RBAC', %s, TRUE) ON CONFLICT (id) DO NOTHING;",
                    (created_tailor_id, ROLE_TAILOR),
                )
                t_user = {"id": created_tailor_id, "username": "audit_tailor_e2e", "role": ROLE_TAILOR}
            else:
                t_user = dict(t_user)
        tailor_tok = generate_auth_token(t_user)

        # T1: RBAC Guard (401 unauthenticated, 403 unauthorized role)
        r_401 = client.get("/api/cheques")
        r_403_c = client.get("/api/cheques", headers={"Authorization": f"Bearer {tailor_tok}"})
        r_403_v = client.get("/api/reports/vat-return", headers={"Authorization": f"Bearer {tailor_tok}"})
        checks.append(("API_T1_RBAC_GUARDS", r_401.status_code == 401 and r_403_c.status_code == 403 and r_403_v.status_code == 403, f"no_tok={r_401.status_code}, chq_tailor={r_403_c.status_code}, vat_tailor={r_403_v.status_code}"))

        # T2: Cheques REST Lifecycle (POST receive -> deposit -> clear -> GET list)
        r_rcv = client.post("/api/cheques", json={"cheque_number": "API-CHK-1", "customer_id": "API-C1", "bank_name": "بنك اليمن والكويت", "amount": 15000, "issue_date": "2026-06-05", "due_date": "2026-06-08"}, headers=_hdr(admin_tok))
        chq_id = (r_rcv.get_json() or {}).get("id")
        r_dep = client.post(f"/api/cheques/{chq_id}/deposit", json={"bank_account_id": "ACC-102-1", "deposit_date": "2026-06-06"}, headers=_hdr(admin_tok))
        r_clr = client.post(f"/api/cheques/{chq_id}/clear", json={"cleared_date": "2026-06-09"}, headers=_hdr(admin_tok))
        r_lst = client.get("/api/cheques", headers={"Authorization": f"Bearer {admin_tok}"})
        lst_rows = (r_lst.get_json() or {}).get("data") or []
        ok2 = r_rcv.status_code == 200 and r_dep.status_code == 200 and r_clr.status_code == 200 and len(lst_rows) == 1 and lst_rows[0]["status"] == "Cleared"
        checks.append(("API_T2_CHEQUES_REST", ok2, f"codes=[{r_rcv.status_code},{r_dep.status_code},{r_clr.status_code}], count={len(lst_rows)}, st={lst_rows[0]['status'] if lst_rows else None}"))

        # T3: Bank Reconciliation REST (POST import -> POST reconcile -> GET list)
        r_imp = client.post("/api/bank-reconciliations/import", json={
            "bank_account_id": "ACC-102-1", "statement_date": "2026-06-30",
            "opening_statement_balance": 100000, "closing_statement_balance": 114750,
            "lines": [
                {"line_date": "2026-06-09", "description": "تحصيل شيك API-CHK-1", "credit": 15000, "line_type": "Transaction"},
                {"line_date": "2026-06-30", "description": "عمولة بنكية شهرية", "debit": 250, "line_type": "Bank_Fee"},
            ],
        }, headers=_hdr(admin_tok))
        rec_id = (r_imp.get_json() or {}).get("id")
        r_rec = client.post(f"/api/bank-reconciliations/{rec_id}/reconcile", json={}, headers=_hdr(admin_tok))
        rec_body = r_rec.get_json() or {}
        r_rlst = client.get("/api/bank-reconciliations", headers={"Authorization": f"Bearer {admin_tok}"})
        rlst_rows = (r_rlst.get_json() or {}).get("data") or []
        ok3 = r_imp.status_code == 200 and r_rec.status_code == 200 and rec_body.get("status") == "Reconciled" and rec_body.get("difference") == 0.0 and len(rlst_rows) == 1 and len(rlst_rows[0].get("lines") or []) == 2
        checks.append(("API_T3_BANK_RECON_REST", ok3, f"codes=[{r_imp.status_code},{r_rec.status_code}], st={rec_body.get('status')}, diff={rec_body.get('difference')}, lines={len(rlst_rows[0].get('lines') or []) if rlst_rows else 0}"))

        # T4: VAT Return REST Endpoint (/api/reports/vat-return)
        add_purchase({
            "supplier_name": "مورد ضريبة API", "invoice_date": "2026-06-10", "currency": "YER",
            "payment_method": "آجل", "warehouse_id": wh_id, "user_id": fx["user_id"],
            "items": [{"item_name": "قماش API خاضع", "unit": "متر", "qty": 10, "cost": 100, "tax_category": VAT_STANDARD}],
        })
        rp = create_ready_product_with_variants({
            "name": "فستان API ضريبي", "warehouse_id": wh_id, "entry_date": "2026-06-11", "user_id": fx["user_id"],
            "variants": [{"age_size": "4-6Y", "color_name": "أبيض", "cost_price": 1000, "selling_price": 4000, "stock_qty": 5}],
        })
        add_order({
            "is_pos": True, "order_date": "2026-06-12", "payment_method": "نقد (كاش)", "user_id": fx["user_id"],
            "items": [{"variant_id": rp["variants"][0]["id"], "quantity": 1, "unit_price": 4000, "tax_category": VAT_STANDARD}],
        })
        r_vat = client.get("/api/reports/vat-return?start_date=2026-06-01&end_date=2026-06-30", headers={"Authorization": f"Bearer {admin_tok}"})
        vdata = (r_vat.get_json() or {}).get("data") or {}
        ok4 = r_vat.status_code == 200 and vdata.get("is_reconciled") is True and vdata.get("output_vat") == 600.0 and vdata.get("input_vat") == 150.0 and vdata.get("net_vat_payable") == 450.0
        checks.append(("API_T4_VAT_RETURN_REST", ok4, f"http={r_vat.status_code}, out={vdata.get('output_vat')}, in={vdata.get('input_vat')}, net={vdata.get('net_vat_payable')}, reconciled={vdata.get('is_reconciled')}"))
    finally:
        if locals().get('created_tailor_id'):
            with get_db_cursor(commit=True) as cur:
                cur.execute('DELETE FROM public.users WHERE id = %s;', (created_tailor_id,))
        restore_clean_state(snap)
        with get_db_cursor(commit=False) as cur:
            assert_zero_pollution(cur, "API-E2E Post-Cleanup", len(snap["pre_idem_keys"]), len(snap["pre_coa_ids"]), len(snap["pre_periods"]))

    failed = sum(1 for _, ok, _ in checks if not ok)
    print("==========================================================================")
    print(" API E2E AUDIT REPORT: CHEQUES, BANK RECONCILIATION & VAT RETURN")
    print("==========================================================================")
    for name, ok, det in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:26s} | {det}")
    verdict = "PASS" if failed == 0 and len(checks) > 0 else "FAIL"
    print("")
    print(f"=== FINAL VERDICT: {verdict} | CHECKS={len(checks)-failed}/{len(checks)} | ELAPSED={time.monotonic()-t0:.1f}s | ZERO_POLLUTION=True ===")
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()