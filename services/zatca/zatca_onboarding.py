# services/zatca/zatca_onboarding.py
# Wave ECO1A: ZATCA secp256k1 CSR Generator & Encrypted CCSID/PCSID Lifecycle Manager (<= 220L)

import base64
import re
import uuid

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID, ObjectIdentifier

from services.zatca.zatca_live_client import (
    build_basic_auth,
    execute_zatca_call,
    get_circuit_state,
    run_tenant_op,
)
from services.zatca.zatca_vault import (
    normalize_zatca_env,
    seal_zatca_secret,
    unseal_zatca_secret,
)

OID_ZATCA_TEMPLATE = ObjectIdentifier("1.3.6.1.4.1.311.20.2")
OID_SN = ObjectIdentifier("2.5.4.4")
OID_UID = ObjectIdentifier("0.9.2342.19200300.100.1.1")
OID_TITLE = ObjectIdentifier("2.5.4.12")
OID_REGISTERED_ADDR = ObjectIdentifier("2.5.4.26")
OID_BUSINESS_CAT = ObjectIdentifier("2.5.4.15")

TEMPLATE_NAMES = {
    "mock": "TSTZATCA-Code-Signing",
    "sandbox": "TSTZATCA-Code-Signing",
    "simulation": "PREZATCA-Code-Signing",
    "production": "ZATCA-Code-Signing",
}
_VAT_RE = re.compile(r"^3[0-9]{13}3$")
_FLAGS_RE = re.compile(r"^[01]{4}$")


def _der_utf8_string(value: str) -> bytes:
    raw = value.encode("utf-8")
    if len(raw) >= 128:
        raise ValueError("ASN.1 template name exceeds short-form DER length.")
    return bytes([0x0C, len(raw)]) + raw


def generate_zatca_csr(
    *, org_identifier: str, org_name: str, common_name: str,
    org_unit: str = "Main Branch", egs_serial_number: str | None = None,
    invoice_type_flags: str = "1100", location_address: str = "Riyadh",
    industry_category: str = "Apparel Retail", environment: str = "sandbox",
) -> dict:
    """Generates ECDSA secp256k1 private key and ZATCA-compliant ASN.1/SAN X.509 CSR."""
    env = normalize_zatca_env(environment)
    vat = str(org_identifier or "").strip()
    if not _VAT_RE.match(vat):
        raise ValueError("org_identifier must be a 15-digit Saudi VAT starting and ending with 3.")
    flags = str(invoice_type_flags or "1100").strip()
    if not _FLAGS_RE.match(flags):
        raise ValueError("invoice_type_flags must be 4 binary digits (e.g. '1100').")
    serial = str(egs_serial_number or f"1-LittlePrincesses|2-ERP01|3-{uuid.uuid4()}").strip()

    priv = ec.generate_private_key(ec.SECP256K1())
    subject = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "SA"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, str(org_unit).strip()),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, str(org_name).strip()),
        x509.NameAttribute(NameOID.COMMON_NAME, str(common_name).strip()),
    ])
    san_dir = x509.Name([
        x509.NameAttribute(OID_SN, serial),
        x509.NameAttribute(OID_UID, vat),
        x509.NameAttribute(OID_TITLE, flags),
        x509.NameAttribute(OID_REGISTERED_ADDR, str(location_address).strip()),
        x509.NameAttribute(OID_BUSINESS_CAT, str(industry_category).strip()),
    ])
    tpl_name = TEMPLATE_NAMES[env]
    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(subject)
        .add_extension(x509.UnrecognizedExtension(OID_ZATCA_TEMPLATE, _der_utf8_string(tpl_name)), critical=False)
        .add_extension(x509.SubjectAlternativeName([x509.DirectoryName(san_dir)]), critical=False)
        .sign(priv, hashes.SHA256())
    )
    csr_pem = csr.public_bytes(serialization.Encoding.PEM).decode("ascii")
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode("ascii")
    return {
        "environment": env, "template_name": tpl_name, "org_identifier": vat,
        "egs_serial_number": serial, "invoice_type_flags": flags, "csr_pem": csr_pem,
        "csr_b64": base64.b64encode(csr_pem.encode("ascii")).decode("ascii"), "private_key_pem": priv_pem,
    }


def _sanitize_cred(row: dict) -> dict:
    return {
        "id": row["id"], "environment": row["environment"], "org_identifier": row["org_identifier"],
        "org_name": row["org_name"], "common_name": row["common_name"],
        "egs_serial_number": row["egs_serial_number"], "invoice_type_flags": row["invoice_type_flags"],
        "status": row["status"], "has_ccsid": bool(row.get("ccsid_cert_enc")),
        "has_pcsid": bool(row.get("pcsid_cert_enc")), "ccsid_request_id": row.get("ccsid_request_id"),
        "pcsid_request_id": row.get("pcsid_request_id"), "updated_at": str(row.get("updated_at") or ""),
    }


def create_and_store_onboarding_csr(tenant_id: str, payload: dict, *, actor: str | None = None, cur=None) -> dict:
    """Generates CSR + secp256k1 key and seals private key at rest per tenant & environment."""
    env = normalize_zatca_env(payload.get("environment"))
    org_name = payload.get("org_name") or "Little Princesses"
    org_unit = payload.get("org_unit") or "Main Branch"
    cn = payload.get("common_name") or f"LP-{tenant_id}-{env}"
    loc = payload.get("location_address") or "Riyadh"
    ind = payload.get("industry_category") or "Apparel Retail"
    gen = generate_zatca_csr(
        org_identifier=payload.get("org_identifier", ""), org_name=org_name, org_unit=org_unit,
        common_name=cn, egs_serial_number=payload.get("egs_serial_number"),
        invoice_type_flags=payload.get("invoice_type_flags") or "1100",
        location_address=loc, industry_category=ind, environment=env,
    )
    sealed_key = seal_zatca_secret(gen["private_key_pem"], tenant_id=tenant_id, purpose="private_key", environment=env)
    sql_q = (
        "INSERT INTO public.zatca_credentials ("
        "tenant_id, environment, org_identifier, org_name, org_unit, common_name, egs_serial_number, "
        "invoice_type_flags, location_address, industry_category, csr_pem, private_key_enc, status, updated_by"
        ") VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'CSR_GENERATED',%s) "
        "ON CONFLICT (tenant_id, environment) DO UPDATE SET "
        "org_identifier=EXCLUDED.org_identifier, org_name=EXCLUDED.org_name, org_unit=EXCLUDED.org_unit, "
        "common_name=EXCLUDED.common_name, egs_serial_number=EXCLUDED.egs_serial_number, "
        "invoice_type_flags=EXCLUDED.invoice_type_flags, location_address=EXCLUDED.location_address, "
        "industry_category=EXCLUDED.industry_category, csr_pem=EXCLUDED.csr_pem, "
        "private_key_enc=EXCLUDED.private_key_enc, ccsid_cert_enc=NULL, ccsid_secret_enc=NULL, "
        "pcsid_cert_enc=NULL, pcsid_secret_enc=NULL, status='CSR_GENERATED', "
        "updated_by=EXCLUDED.updated_by, updated_at=CURRENT_TIMESTAMP RETURNING *;"
    )
    params = (tenant_id, env, gen["org_identifier"], org_name, org_unit, cn, gen["egs_serial_number"], gen["invoice_type_flags"], loc, ind, gen["csr_pem"], sealed_key, actor)
    row = run_tenant_op(tenant_id, lambda c: (c.execute(sql_q, params), dict(c.fetchone()))[1], commit=True, cur=cur)
    out = _sanitize_cred(row)
    out["csr_b64"] = gen["csr_b64"]
    return out


def _fetch_cred(tenant_id: str, env: str, cur=None) -> dict:
    sql_q = "SELECT * FROM public.zatca_credentials WHERE tenant_id = %s AND environment = %s;"
    row = run_tenant_op(tenant_id, lambda c: (c.execute(sql_q, (tenant_id, env)), c.fetchone())[1], commit=False, cur=cur)
    if not row:
        raise ValueError(f"No ZATCA CSR found for tenant={tenant_id} env={env}. Generate CSR first.")
    return dict(row)


def enroll_compliance_csid(
    tenant_id: str, *, environment: str = "sandbox", otp: str,
    transport_fn=None, bypass_flag: bool = False, actor: str | None = None, cur=None,
) -> dict:
    """Submits stored CSR + Fatoora OTP to ZATCA outside DB hold and seals CCSID at rest."""
    env = normalize_zatca_env(environment)
    otp_clean = str(otp or "").strip()
    if len(otp_clean) < 6:
        raise ValueError("Valid 6-digit Fatoora OTP is required.")
    cred = _fetch_cred(tenant_id, env, cur=cur)
    csr_b64 = base64.b64encode(cred["csr_pem"].encode("ascii")).decode("ascii")
    res = execute_zatca_call(
        tenant_id=tenant_id, environment=env, operation="COMPLIANCE_CSID",
        payload={"csr": csr_b64}, headers={"OTP": otp_clean},
        transport_fn=transport_fn, bypass_flag=bypass_flag, cur=cur,
    )
    if res["outcome"] not in ("SUCCESS", "WARNING"):
        return {"enrolled": False, "gateway": res}
    body = res["raw_response"]
    params = (
        seal_zatca_secret(str(body["binarySecurityToken"]), tenant_id=tenant_id, purpose="ccsid_cert", environment=env),
        seal_zatca_secret(str(body["secret"]), tenant_id=tenant_id, purpose="ccsid_secret", environment=env),
        str(body.get("requestID") or ""), actor, tenant_id, env,
    )
    sql_u = (
        "UPDATE public.zatca_credentials SET ccsid_cert_enc=%s, ccsid_secret_enc=%s, "
        "ccsid_request_id=%s, status='CCSID_ACTIVE', updated_by=%s, updated_at=CURRENT_TIMESTAMP "
        "WHERE tenant_id=%s AND environment=%s RETURNING *;"
    )
    row = run_tenant_op(tenant_id, lambda c: (c.execute(sql_u, params), dict(c.fetchone()))[1], commit=True, cur=cur)
    return {"enrolled": True, "credential": _sanitize_cred(row), "gateway_outcome": res["outcome"]}


def promote_production_csid(
    tenant_id: str, *, environment: str = "sandbox",
    transport_fn=None, bypass_flag: bool = False, actor: str | None = None, cur=None,
) -> dict:
    """Exchanges active Compliance CSID for Production CSID outside DB hold and seals PCSID."""
    env = normalize_zatca_env(environment)
    cred = _fetch_cred(tenant_id, env, cur=cur)
    if not (cred.get("ccsid_cert_enc") and cred.get("ccsid_secret_enc") and cred.get("ccsid_request_id")):
        raise ValueError("Active CCSID is required before requesting Production CSID.")
    cert = unseal_zatca_secret(cred["ccsid_cert_enc"], tenant_id=tenant_id, purpose="ccsid_cert", environment=env)
    sec = unseal_zatca_secret(cred["ccsid_secret_enc"], tenant_id=tenant_id, purpose="ccsid_secret", environment=env)
    res = execute_zatca_call(
        tenant_id=tenant_id, environment=env, operation="PRODUCTION_CSID",
        payload={"compliance_request_id": cred["ccsid_request_id"]},
        headers={"Authorization": build_basic_auth(cert, sec)},
        transport_fn=transport_fn, bypass_flag=bypass_flag, cur=cur,
    )
    if res["outcome"] not in ("SUCCESS", "WARNING"):
        return {"promoted": False, "gateway": res}
    body = res["raw_response"]
    params = (
        seal_zatca_secret(str(body["binarySecurityToken"]), tenant_id=tenant_id, purpose="pcsid_cert", environment=env),
        seal_zatca_secret(str(body["secret"]), tenant_id=tenant_id, purpose="pcsid_secret", environment=env),
        str(body.get("requestID") or ""), actor, tenant_id, env,
    )
    sql_u = (
        "UPDATE public.zatca_credentials SET pcsid_cert_enc=%s, pcsid_secret_enc=%s, "
        "pcsid_request_id=%s, status='PCSID_ACTIVE', updated_by=%s, updated_at=CURRENT_TIMESTAMP "
        "WHERE tenant_id=%s AND environment=%s RETURNING *;"
    )
    row = run_tenant_op(tenant_id, lambda c: (c.execute(sql_u, params), dict(c.fetchone()))[1], commit=True, cur=cur)
    return {"promoted": True, "credential": _sanitize_cred(row), "gateway_outcome": res["outcome"]}


def get_tenant_zatca_status(tenant_id: str, environment: str | None = None, cur=None) -> dict:
    sql_q = "SELECT * FROM public.zatca_credentials WHERE tenant_id = %s"
    params = [tenant_id]
    if environment:
        sql_q += " AND environment = %s"
        params.append(normalize_zatca_env(environment))
    sql_q += " ORDER BY environment ASC;"
    rows = run_tenant_op(tenant_id, lambda c: (c.execute(sql_q, tuple(params)), [dict(r) for r in c.fetchall()])[1], commit=False, cur=cur)
    envs = [environment] if environment else ["sandbox", "simulation", "production"]
    return {"credentials": [_sanitize_cred(r) for r in rows], "circuits": {e: get_circuit_state(e) for e in envs}}
