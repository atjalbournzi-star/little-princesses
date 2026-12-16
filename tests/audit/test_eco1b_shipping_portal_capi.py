# tests/audit/test_eco1b_shipping_portal_capi.py
# Wave ECO1B Permanent Check #71: Shipping Carrier HMAC/Replay, COD Clearing & Batch TB=0,
# RTO Accounting/Restock, Zero-Leak SHA-256 Portal, CAPI Outbox, RLS & UI Contracts (<= 200L, ZERO_POLLUTION=True)

import json
import pathlib
from decimal import Decimal

from db_client import get_db_cursor
from services.pg.decimal_math import resolve_base_currency
from services.pg.pg_customer_portal import (
    hash_tracking_token,
    issue_tracking_token,
    resolve_public_tracking,
    revoke_tracking_tokens,
)
from services.pg.pg_feature_flags import set_feature_flag
from services.pg.pg_shipping_cod import create_shipment, upsert_shipping_carrier
from services.pg.pg_shipping_cod_accounting import settle_cod_batch
from services.pg.pg_shipping_webhook import process_carrier_webhook
from services.security.pii_crypto import decrypt_pii
from services.shipping.capi_outbox import hash_capi_pii
from services.shipping.carrier_adapters import compute_webhook_signature

_ECO1B_TABLES = (
    "shipping_carriers",
    "cod_settlement_batches",
    "shipments",
    "shipping_webhook_events",
    "order_tracking_tokens",
)


def _assert_ui_contracts():
    root = pathlib.Path(__file__).resolve().parents[2]
    api_js = (root / "apps/web-erp/src/services/api/portalTrackApi.js").read_text(encoding="utf-8")
    jsx = (root / "apps/web-erp/src/features/portal/CustomerTrackingPortal.jsx").read_text(encoding="utf-8")
    main_js = (root / "apps/web-erp/src/main.jsx").read_text(encoding="utf-8")
    assert "apiFetch" in api_js and "/api/public/track/" in api_js and "fetch(" not in api_js
    assert "<table" not in jsx and "fixed inset-0" not in jsx and "dangerouslySetInnerHTML" not in jsx
    assert "fetch(" not in jsx and "CustomerTrackingPortal" in main_js and r"\/track\/" in main_js


def _assert_jv_balanced(cur, jv_id: str):
    cur.execute(
        "SELECT COALESCE(SUM(debit),0) AS dr, COALESCE(SUM(credit),0) AS cr, "
        "COALESCE(SUM(debit_base),0) AS bdr, COALESCE(SUM(credit_base),0) AS bcr "
        "FROM public.journal_entry_lines WHERE entry_id = %s;",
        (jv_id,),
    )
    r = cur.fetchone()
    assert r["dr"] > Decimal(0) and r["dr"] == r["cr"] and r["bdr"] == r["bcr"], f"Unbalanced JV {jv_id}: {r}"


def _verify_shipping_cod_rto_capi(cur, tid_a: str, tid_b: str, curr: str, order_id: str) -> tuple[dict, dict]:
    raw_secret = "eco1b-whsec-test-9f2a7c4e"
    car = upsert_shipping_carrier(
        tid_a,
        {"code": "smsa-eco1b", "name_ar": "سمسا اختبار ECO1B", "adapter_type": "smsa", "default_fee": "25.00", "currency": curr, "webhook_secret": raw_secret},
        cur=cur,
    )
    cur.execute("SELECT webhook_secret_enc FROM public.shipping_carriers WHERE id = %s;", (car["id"],))
    enc = cur.fetchone()["webhook_secret_enc"]
    assert enc and raw_secret not in enc and decrypt_pii(enc, aad=f"carrier:{tid_a}:smsa-eco1b") == raw_secret

    shp1 = create_shipment(tid_a, {"order_id": order_id, "carrier_id": car["id"], "cod_amount": "300.00", "shipping_fee": "25.00", "currency": curr, "garment_type": "ready"}, actor="eco1b", cur=cur)
    shp2 = create_shipment(tid_a, {"order_id": order_id, "carrier_id": car["id"], "cod_amount": "200.00", "shipping_fee": "20.00", "rto_fee": "15.00", "currency": curr, "garment_type": "ready"}, actor="eco1b", cur=cur)

    ev1 = {"event_id": "evt-eco1b-del-1", "tracking_no": shp1["tracking_no"], "status": "delivered", "order_no": "LP-ECO1B-01", "customer_phone": "+966551234567"}
    raw1 = json.dumps(ev1).encode()
    sig1 = compute_webhook_signature(raw_secret, raw1)
    assert process_carrier_webhook(tid_a, "smsa-eco1b", raw1, sig1, ev1, cur=cur)["reason"] == "FLAG_OFF"

    set_feature_flag(tid_a, "shipping.webhooks_enabled", True, cur=cur)
    bad_hmac = False
    try:
        process_carrier_webhook(tid_a, "smsa-eco1b", raw1, "0" * 64, ev1, cur=cur)
    except PermissionError:
        bad_hmac = True
    assert bad_hmac, "Invalid HMAC webhook signature must be rejected"

    set_feature_flag(tid_a, "marketing.capi_enabled", False, cur=cur)
    res_del = process_carrier_webhook(tid_a, "smsa-eco1b", raw1, sig1, ev1, cur=cur)
    assert res_del["applied"] is True and res_del["cod_journal_entry_id"] and res_del["capi"]["reason"] == "FLAG_OFF"
    _assert_jv_balanced(cur, res_del["cod_journal_entry_id"])
    assert process_carrier_webhook(tid_a, "smsa-eco1b", raw1, sig1, ev1, cur=cur)["duplicate"] is True

    batch = settle_cod_batch(tid_a, {"carrier_id": car["id"], "shipment_ids": [shp1["id"]], "bank_account_id": "102.01", "bank_reference": "BNK-ECO1B-1"}, actor="eco1b", cur=cur)
    assert batch["total_cod_collected"] == "300.00" and batch["total_shipping_fees"] == "25.00" and batch["net_bank_amount"] == "275.00"
    _assert_jv_balanced(cur, batch["journal_entry_id"])

    set_feature_flag(tid_a, "marketing.capi_enabled", True, cur=cur)
    shp3 = create_shipment(tid_a, {"order_id": order_id, "carrier_id": car["id"], "cod_amount": "150.00", "shipping_fee": "15.00", "currency": curr}, actor="eco1b", cur=cur)
    ev3 = {"event_id": "evt-eco1b-del-3", "tracking_no": shp3["tracking_no"], "status": "delivered", "order_no": "LP-ECO1B-01", "customer_phone": "+966551234567", "campaign_id": "CMP-RAMADAN"}
    raw3 = json.dumps(ev3).encode()
    res3 = process_carrier_webhook(tid_a, "smsa-eco1b", raw3, compute_webhook_signature(raw_secret, raw3), ev3, cur=cur)
    assert res3["capi"]["enqueued"] is True
    cur.execute("SELECT payload_json FROM public.sync_outbox WHERE id = %s;", (res3["capi"]["outbox_id"],))
    raw_ob = cur.fetchone()["payload_json"]
    ob_txt = raw_ob if isinstance(raw_ob, str) else json.dumps(raw_ob)
    assert "+966551234567" not in ob_txt and hash_capi_pii("+966551234567") in ob_txt

    cur.execute("SELECT id FROM public.inventory ORDER BY id ASC LIMIT 1;")
    inv = cur.fetchone()
    cur.execute("SELECT id FROM public.warehouses ORDER BY id ASC LIMIT 1;")
    wh = cur.fetchone()
    ev_rto = {"event_id": "evt-eco1b-rto-2", "tracking_no": shp2["tracking_no"], "status": "rto", "rto_fee": "15.00"}
    if inv and wh:
        ev_rto.update({"inventory_id": inv["id"], "warehouse_id": wh["id"], "restock_qty": "1"})
    raw_rto = json.dumps(ev_rto).encode()
    res_rto = process_carrier_webhook(tid_a, "smsa-eco1b", raw_rto, compute_webhook_signature(raw_secret, raw_rto), ev_rto, cur=cur)
    assert res_rto["applied"] is True and res_rto["rto"]["rto_journal_entry_id"]
    _assert_jv_balanced(cur, res_rto["rto"]["rto_journal_entry_id"])
    if inv and wh:
        assert res_rto["rto"]["restock_tx_id"] is not None

    cur.execute("SELECT COALESCE(SUM(debit_base),0) - COALESCE(SUM(credit_base),0) AS tb_diff FROM public.journal_entry_lines;")
    assert cur.fetchone()["tb_diff"] == Decimal(0), "Trial Balance must remain exactly 0 after COD + Batch + RTO"
    iso_denied = False
    try:
        settle_cod_batch(tid_b, {"carrier_id": car["id"], "shipment_ids": [shp3["id"]]}, cur=cur)
    except ValueError:
        iso_denied = True
    assert iso_denied, "Tenant B must not settle Tenant A COD shipments"
    return car, shp1


def _verify_portal_and_rls(cur, tid_a: str, tid_b: str, order_id: str):
    tok = issue_tracking_token(tid_a, order_id, ttl_days=15, actor="eco1b", cur=cur)
    cur.execute("SELECT token_hash FROM public.order_tracking_tokens WHERE id = %s;", (tok["id"],))
    stored = cur.fetchone()["token_hash"]
    assert stored == hash_tracking_token(tok["token"]) and stored != tok["token"]

    pub = resolve_public_tracking(tok["token"], enforce_rate_limit=False, cur=cur)
    pub_dump = json.dumps(pub, ensure_ascii=False)
    assert pub["order_no"] == "LP-ECO1B-01" and pub["customer_greeting"] == "نورة" and pub["remaining_amount"] == "200.00"
    for forbidden in ("966551234567", "السعيد", "CUST-ECO1B-T1", "webhook_secret", "unit_cost"):
        assert forbidden not in pub_dump, f"PII/Internal leak in portal payload: {forbidden}"

    assert revoke_tracking_tokens(tid_a, order_id, cur=cur) >= 1
    revoked_err = False
    try:
        resolve_public_tracking(tok["token"], enforce_rate_limit=False, cur=cur)
    except PermissionError:
        revoked_err = True
    assert revoked_err, "Revoked tracking token must be rejected"

    cur.execute(
        "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity, "
        "(SELECT COUNT(*) FROM pg_policies p WHERE p.schemaname='public' AND p.tablename=c.relname) AS pols "
        "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE n.nspname='public' AND c.relname = ANY(%s);",
        (list(_ECO1B_TABLES),),
    )
    rls_rows = cur.fetchall()
    assert len(rls_rows) == len(_ECO1B_TABLES)
    for r in rls_rows:
        assert r["relrowsecurity"] and r["relforcerowsecurity"] and r["pols"] >= 1, f"RLS missing on {r}"
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'lp_app_tenant';")
    if cur.fetchone():
        cur.execute("SAVEPOINT sp_rls_probe;")
        cur.execute("SET LOCAL ROLE lp_app_tenant;")
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_b,))
        cur.execute("SELECT COUNT(*) AS n FROM public.shipments WHERE order_id = %s;", (order_id,))
        assert cur.fetchone()["n"] == 0, "RLS failed to isolate Tenant A shipments from Tenant B"
        cur.execute("ROLLBACK TO SAVEPOINT sp_rls_probe;")


def run_eco1b_shipping_cod_portal_capi():
    _assert_ui_contracts()
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT id FROM public.tenants ORDER BY id ASC LIMIT 1;")
        tid_a, tid_b = cur.fetchone()["id"], "TENANT-ECO1B-ISO"
        cur.execute("SAVEPOINT sp_eco1b;")
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid_a,))
        curr = resolve_base_currency(cur)
        cur.execute("SELECT * FROM public.tenants WHERE id = %s;", (tid_a,))
        t_row = dict(cur.fetchone())
        t_row["id"] = tid_b
        for k, v in (("slug", "eco1b-iso"), ("subdomain", "eco1b-iso"), ("name", "ECO1B Isolation"), ("code", "ECO1B")):
            if k in t_row and (k != "code" or t_row[k]):
                t_row[k] = v
        t_cols = list(t_row.keys())
        cur.execute(f"INSERT INTO public.tenants ({', '.join(t_cols)}) VALUES ({', '.join(['%s'] * len(t_cols))}) ON CONFLICT (id) DO NOTHING;", [t_row[c] for c in t_cols])
        cur.execute("INSERT INTO public.customers (id, name, phone) VALUES ('CUST-ECO1B-T1', 'نورة السعيد', '966551234567') ON CONFLICT (id) DO NOTHING;")
        cur.execute(
            "INSERT INTO public.orders (id, order_no, customer_id, currency, total_amount, paid_amount, status) "
            "VALUES ('ORD-ECO1B-T1', 'LP-ECO1B-01', 'CUST-ECO1B-T1', %s, 300.00, 100.00, 'confirmed') ON CONFLICT (id) DO NOTHING;",
            (curr,),
        )
        _verify_shipping_cod_rto_capi(cur, tid_a, tid_b, curr, "ORD-ECO1B-T1")
        _verify_portal_and_rls(cur, tid_a, tid_b, "ORD-ECO1B-T1")
        cur.execute("ROLLBACK TO SAVEPOINT sp_eco1b;")
    return "ECO1B_PASS (hmac_replay+cod_batch_tb0+rto_restock+capi_outbox+portal_zeroleak+rls+ui=OK, ZERO_POLLUTION=True)"
