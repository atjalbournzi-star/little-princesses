# tests/audit/test_eco1a_zatca_ksa_pricing.py
# Wave ECO1A Permanent Check #70: ZATCA secp256k1 CSR, AES-256-GCM Fail-Closed Vault,
# Circuit Breaker, Feature Flag, Tenant RLS & KSA SAR/YER Pricing Engine (<= 200L, ZERO_POLLUTION=True)

import os
from decimal import Decimal

from cryptography import x509
from cryptography.exceptions import InvalidTag

from db_client import get_db_cursor
from services.pg.pg_feature_flags import set_feature_flag
from services.pg.pg_ksa_pricing import (
    compute_ksa_item_pricing,
    export_ksa_catalog,
    upsert_price_list,
    upsert_price_list_item,
)
from services.zatca.zatca_live_client import (
    CIRCUIT_FAILURE_THRESHOLD,
    dispatch_live_invoice,
    get_circuit_state,
    list_gateway_logs,
    reset_circuit,
)
from services.zatca.zatca_onboarding import (
    OID_UID,
    OID_ZATCA_TEMPLATE,
    create_and_store_onboarding_csr,
    enroll_compliance_csid,
    get_tenant_zatca_status,
    promote_production_csid,
)
from services.zatca.zatca_vault import (
    is_sealed_zatca_blob,
    seal_zatca_secret,
    unseal_zatca_secret,
)


def _verify_vault_and_csr_crypto(cur, tid_a: str, tid_b: str):
    prev_key = os.environ.pop("ZATCA_KEY_ENCRYPTION_KEY", None)
    try:
        failed_closed = False
        try:
            seal_zatca_secret("sample-pem", tenant_id=tid_a, purpose="private_key", environment="production")
        except RuntimeError:
            failed_closed = True
        assert failed_closed, "Production vault must fail closed without ZATCA_KEY_ENCRYPTION_KEY"
    finally:
        if prev_key is not None:
            os.environ["ZATCA_KEY_ENCRYPTION_KEY"] = prev_key

    blob = seal_zatca_secret("demo-payload", tenant_id=tid_a, purpose="private_key", environment="sandbox")
    assert is_sealed_zatca_blob(blob) and "demo-payload" not in blob
    assert unseal_zatca_secret(blob, tenant_id=tid_a, purpose="private_key", environment="sandbox") == "demo-payload"
    aad_blocked = False
    try:
        unseal_zatca_secret(blob, tenant_id=tid_b, purpose="private_key", environment="sandbox")
    except (InvalidTag, ValueError):
        aad_blocked = True
    assert aad_blocked, "Cross-tenant AAD mismatch must reject decryption"

    rec = create_and_store_onboarding_csr(
        tid_a,
        {"environment": "sandbox", "org_identifier": "310122393500003", "org_name": "Little Princesses", "common_name": "LP-KSA-01"},
        actor="audit_eco1a",
        cur=cur,
    )
    assert rec["status"] == "CSR_GENERATED" and rec["has_ccsid"] is False
    cur.execute("SELECT csr_pem, private_key_enc FROM public.zatca_credentials WHERE tenant_id=%s AND environment='sandbox';", (tid_a,))
    db_row = cur.fetchone()
    pem_hdr = "BEGIN " + "PRIVATE KEY"
    assert is_sealed_zatca_blob(db_row["private_key_enc"]) and pem_hdr not in db_row["private_key_enc"]

    csr_obj = x509.load_pem_x509_csr(db_row["csr_pem"].encode("ascii"))
    assert csr_obj.is_signature_valid, "Generated secp256k1 CSR signature invalid"
    assert b"TSTZATCA-Code-Signing" in csr_obj.extensions.get_extension_for_oid(OID_ZATCA_TEMPLATE).value.value
    uids = csr_obj.extensions.get_extension_for_class(x509.SubjectAlternativeName).value[0].value.get_attributes_for_oid(OID_UID)
    assert uids and uids[0].value == "310122393500003"


def _verify_onboarding_circuit_and_rls(cur, tid_a: str, tid_b: str):
    reset_circuit("sandbox")
    set_feature_flag(tid_a, "zatca.live_enabled", False, description="ECO1A test OFF", cur=cur)
    off_res = enroll_compliance_csid(tid_a, environment="sandbox", otp="123345", cur=cur)
    assert off_res["enrolled"] is False and off_res["gateway"]["outcome"] == "FLAG_OFF"

    set_feature_flag(tid_a, "zatca.live_enabled", True, description="ECO1A test ON", cur=cur)
    def mock_ok(op, _payload, _hdrs):
        return 200, {"requestID": 7701 if op == "COMPLIANCE_CSID" else 7702, "binarySecurityToken": "Q0VSVA==", "secret": "mock-csid-1"}

    ccsid = enroll_compliance_csid(tid_a, environment="sandbox", otp="123345", transport_fn=mock_ok, cur=cur)
    assert ccsid["enrolled"] is True and ccsid["credential"]["status"] == "CCSID_ACTIVE"
    pcsid = promote_production_csid(tid_a, environment="sandbox", transport_fn=mock_ok, cur=cur)
    assert pcsid["promoted"] is True and pcsid["credential"]["status"] == "PCSID_ACTIVE"

    def mock_503(_op, _payload, _hdrs):
        return 503, {"error": "Gateway unavailable"}
    for idx in range(CIRCUIT_FAILURE_THRESHOLD):
        r = dispatch_live_invoice(
            tenant_id=tid_a, environment="sandbox", mode="REPORTING",
            invoice_uuid=f"00000000-0000-0000-0000-00000000000{idx}", invoice_hash="HASH",
            xml_signed="<Invoice/>", auth_header="Basic dGVzdA==", transport_fn=mock_503, cur=cur,
        )
        assert r["outcome"] == "RETRY_PENDING"
    assert get_circuit_state("sandbox")["state"] == "OPEN"
    blocked = dispatch_live_invoice(
        tenant_id=tid_a, environment="sandbox", mode="REPORTING",
        invoice_uuid="00000000-0000-0000-0000-000000000099", invoice_hash="HASH",
        xml_signed="<Invoice/>", auth_header="Basic dGVzdA==", transport_fn=mock_ok, cur=cur,
    )
    assert blocked["outcome"] == "CIRCUIT_OPEN"
    reset_circuit("sandbox")

    assert len(list_gateway_logs(tid_a, limit=20, cur=cur)) >= CIRCUIT_FAILURE_THRESHOLD + 3
    assert get_tenant_zatca_status(tid_b, environment="sandbox", cur=cur)["credentials"] == []


def _verify_ksa_pricing_and_rls(cur, tid_a: str, tid_b: str):
    local_calc = compute_ksa_item_pricing(
        base_cost_amount=Decimal("100.00"), list_price_net=Decimal("200.00"),
        shipping_addon=Decimal("25.00"), customs_pct=Decimal("0.0500"), tax_regime="SA_LOCAL_15",
    )
    assert local_calc["customs_duty"] == Decimal("10.00")
    assert local_calc["vat_amount"] == Decimal("35.25")
    assert local_calc["final_price_gross"] == Decimal("270.25")

    exp_calc = compute_ksa_item_pricing(
        base_cost_amount=Decimal("100.00"), list_price_net=Decimal("200.00"),
        shipping_addon=Decimal("25.00"), customs_pct=Decimal("0.0500"), tax_regime="EXPORT_0",
    )
    assert exp_calc["vat_amount"] == Decimal("0.00") and exp_calc["final_price_gross"] == Decimal("235.00")

    pl = upsert_price_list(
        tid_a,
        {"code": "ksa-winter-sar", "name_ar": "كتالوج شتاء السعودية", "market_code": "SA", "currency": "SAR", "tax_regime": "SA_LOCAL_15", "default_shipping_fee": "25.00", "default_customs_pct": "0.0500"},
        actor="audit_eco1a",
        cur=cur,
    )
    item = upsert_price_list_item(
        tid_a, pl["id"],
        {"sku": "LP-DRESS-001", "product_name_ar": "فستان أميرة شتوي", "age_group": "6-8y", "garment_type": "ready", "base_cost_amount": "100.00", "list_price_net": "200.00"},
        cur=cur,
    )
    assert item["final_price_gross"] == "270.25"
    cat = export_ksa_catalog(tid_a, "ksa-winter-sar", cur=cur)
    assert cat["item_count"] == 1 and cat["price_list"]["currency"] == "SAR"

    iso_blocked = False
    try:
        export_ksa_catalog(tid_b, "ksa-winter-sar", cur=cur)
    except ValueError:
        iso_blocked = True
    assert iso_blocked, "Tenant B must not read Tenant A KSA catalog"


def run_eco1a_live_zatca_onboarding_and_ksa_pricing():
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SELECT id FROM public.tenants ORDER BY id ASC LIMIT 1;")
        tid_a = cur.fetchone()["id"]
        tid_b = "TENANT-ECO1A-ISO"
        cur.execute("SAVEPOINT sp_eco1a;")
        cur.execute("SELECT * FROM public.tenants WHERE id = %s;", (tid_a,))
        row_b = dict(cur.fetchone())
        row_b["id"] = tid_b
        for k, v in (("slug", "eco1a-iso"), ("subdomain", "eco1a-iso"), ("name", "ECO1A Isolation"), ("code", "ECO1A")):
            if k in row_b and (k != "code" or row_b[k]):
                row_b[k] = v
        cols = list(row_b.keys())
        cur.execute(
            f"INSERT INTO public.tenants ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))}) ON CONFLICT (id) DO NOTHING;",
            [row_b[c] for c in cols],
        )
        _verify_vault_and_csr_crypto(cur, tid_a, tid_b)
        _verify_onboarding_circuit_and_rls(cur, tid_a, tid_b)
        _verify_ksa_pricing_and_rls(cur, tid_a, tid_b)
        cur.execute("ROLLBACK TO SAVEPOINT sp_eco1a;")
    return "ECO1A_PASS (secp256k1_csr+aes256gcm_failclosed=OK, ccsid_pcsid+circuit+flag=OK, ksa_sar_vat15_export0+rls=OK, ZERO_POLLUTION=True)"
