# services/zatca/zatca_live_client.py
# Wave ECO1A: Environment-Swappable ZATCA HTTPS Client with Circuit Breaker & Compliance Logging (<= 220L)

import base64
import json
import os
import time

from services.pg.db_pool import get_db_cursor
from services.pg.pg_feature_flags import is_feature_enabled
from services.pg.zatca_gateway_client import _post_https_json
from services.zatca.zatca_vault import normalize_zatca_env

ZATCA_BASE_URLS = {
    "sandbox": "https://gw-fatoora.zatca.gov.sa/e-invoicing/developer-portal",
    "simulation": "https://gw-fatoora.zatca.gov.sa/e-invoicing/simulation",
    "production": "https://gw-fatoora.zatca.gov.sa/e-invoicing/core",
}
ZATCA_PATHS = {
    "COMPLIANCE_CSID": "/compliance",
    "PRODUCTION_CSID": "/production/csids",
    "CLEARANCE": "/invoices/clearance/single",
    "REPORTING": "/invoices/reporting/single",
    "COMPLIANCE_CHECK": "/compliance/invoices",
}
DEFAULT_TIMEOUT_SEC = 15.0
CIRCUIT_FAILURE_THRESHOLD = 5
CIRCUIT_COOLDOWN_SEC = 60.0
_CIRCUITS = {}


def run_tenant_op(tenant_id: str, fn, *, commit: bool = False, cur=None):
    if cur is not None:
        return fn(cur)
    with get_db_cursor(commit=commit, tenant_id=tenant_id) as local_cur:
        return fn(local_cur)


def reset_circuit(environment: str | None = None):
    if environment:
        _CIRCUITS.pop(normalize_zatca_env(environment), None)
    else:
        _CIRCUITS.clear()


def get_circuit_state(environment: str = "sandbox") -> dict:
    env = normalize_zatca_env(environment)
    st = _CIRCUITS.get(env) or {"failures": 0, "opened_until": 0.0}
    now = time.monotonic()
    is_open = st["opened_until"] > now
    return {
        "environment": env,
        "state": "OPEN" if is_open else "CLOSED",
        "consecutive_failures": int(st["failures"]),
        "cooldown_remaining_sec": round(max(0.0, st["opened_until"] - now), 2),
    }


def _record_circuit_result(env: str, is_transient_fail: bool):
    st = _CIRCUITS.setdefault(env, {"failures": 0, "opened_until": 0.0})
    if not is_transient_fail:
        st["failures"] = 0
        st["opened_until"] = 0.0
        return
    st["failures"] += 1
    if st["failures"] >= CIRCUIT_FAILURE_THRESHOLD:
        st["opened_until"] = time.monotonic() + CIRCUIT_COOLDOWN_SEC




def build_basic_auth(cert_b64: str, secret: str) -> str:
    tok = base64.b64encode(f"{cert_b64}:{secret}".encode()).decode("ascii")
    return f"Basic {tok}"


def _mock_response(operation: str, payload: dict) -> tuple:
    if operation == "COMPLIANCE_CSID":
        return 200, {
            "requestID": 1000001, "dispositionMessage": "ISSUED",
            "binarySecurityToken": base64.b64encode(b"MOCK-CCSID-CERT").decode("ascii"),
            "secret": "MOCK-CCSID-SECRET", "errors": None,
        }
    if operation == "PRODUCTION_CSID":
        return 200, {
            "requestID": 2000001, "dispositionMessage": "ISSUED",
            "binarySecurityToken": base64.b64encode(b"MOCK-PCSID-CERT").decode("ascii"),
            "secret": "MOCK-PCSID-SECRET", "errors": None,
        }
    is_clr = operation == "CLEARANCE"
    return 200, {
        "clearanceStatus" if is_clr else "reportingStatus": "CLEARED" if is_clr else "REPORTED",
        "clearedInvoice": payload.get("invoice") if is_clr else None,
        "validationResults": {"status": "PASS", "infoMessages": [], "warningMessages": [], "errorMessages": []},
    }


def persist_gateway_log(tenant_id: str, entry: dict, cur=None) -> dict:
    sql_q = (
        "INSERT INTO public.zatca_gateway_logs ("
        "tenant_id, environment, operation, invoice_uuid, invoice_hash, http_status, "
        "outcome, retry_count, warnings_json, errors_json, raw_response_json, cleared_xml, latency_ms"
        ") VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s,%s) "
        "RETURNING id, environment, operation, http_status, outcome, latency_ms, created_at;"
    )
    params = (
        tenant_id, entry["environment"], entry["operation"], entry.get("invoice_uuid"),
        entry.get("invoice_hash"), int(entry["http_status"]), entry["outcome"], int(entry.get("retry_count", 0)),
        json.dumps(entry.get("warnings") or [], ensure_ascii=False),
        json.dumps(entry.get("errors") or [], ensure_ascii=False),
        json.dumps(entry.get("raw_response") or {}, ensure_ascii=False),
        entry.get("cleared_xml"), int(entry.get("latency_ms", 0)),
    )
    return run_tenant_op(tenant_id, lambda c: (c.execute(sql_q, params), dict(c.fetchone()))[1], commit=True, cur=cur)


def _short_circuit_entry(env: str, op: str, status: int, outcome: str, msg: str, inv_uuid, inv_hash) -> dict:
    return {
        "environment": env, "operation": op, "http_status": status, "outcome": outcome,
        "warnings": [], "errors": [{"message": msg}], "raw_response": {},
        "cleared_xml": None, "latency_ms": 0, "invoice_uuid": inv_uuid, "invoice_hash": inv_hash,
    }


def execute_zatca_call(
    *, tenant_id: str, environment: str, operation: str, payload: dict,
    headers: dict | None = None, transport_fn=None, bypass_flag: bool = False,
    invoice_uuid: str | None = None, invoice_hash: str | None = None, cur=None,
) -> dict:
    """Executes ZATCA HTTP call outside any DB hold with Feature Flag, Circuit Breaker & raw audit log."""
    env = normalize_zatca_env(environment)
    op = str(operation).strip().upper()
    if op not in ZATCA_PATHS:
        raise ValueError(f"Unsupported ZATCA operation: {op}")

    if env != "mock" and not bypass_flag and not is_feature_enabled(tenant_id, "zatca.live_enabled", default=False, cur=cur):
        res = _short_circuit_entry(env, op, 0, "FLAG_OFF", "zatca.live_enabled flag is OFF", invoice_uuid, invoice_hash)
        persist_gateway_log(tenant_id, res, cur=cur)
        return res

    if get_circuit_state(env)["state"] == "OPEN":
        res = _short_circuit_entry(env, op, 503, "CIRCUIT_OPEN", "ZATCA circuit breaker OPEN", invoice_uuid, invoice_hash)
        persist_gateway_log(tenant_id, res, cur=cur)
        return res

    req_headers = {"Accept": "application/json", "Content-Type": "application/json", "Accept-Version": "V2"}
    if headers:
        req_headers.update(headers)
    t0 = time.monotonic()
    try:
        if transport_fn is not None:
            status_code, body = transport_fn(op, payload, req_headers)
        elif env == "mock":
            status_code, body = _mock_response(op, payload)
        else:
            base = os.environ.get("ZATCA_BASE_URL") or ZATCA_BASE_URLS[env]
            status_code, body = _post_https_json(base.rstrip("/") + ZATCA_PATHS[op], payload, req_headers)
    except Exception as exc:  # noqa: BLE001
        status_code, body = 503, {"error": str(exc)}

    vr = (body or {}).get("validationResults") or {}
    warns = vr.get("warningMessages") if isinstance(vr.get("warningMessages"), list) else []
    errs = vr.get("errorMessages") if isinstance(vr.get("errorMessages"), list) else []
    is_transient = status_code in (0, 408, 429, 500, 502, 503, 504)
    _record_circuit_result(env, is_transient)
    outcome = "RETRY_PENDING" if is_transient else ("REJECTED" if status_code not in (200, 202) else ("WARNING" if warns else "SUCCESS"))
    clr_b64 = (body or {}).get("clearedInvoice")
    entry = {
        "environment": env, "operation": op, "http_status": int(status_code), "outcome": outcome,
        "warnings": warns, "errors": errs, "raw_response": body or {},
        "cleared_xml": base64.b64decode(clr_b64).decode("utf-8") if clr_b64 else None,
        "latency_ms": int((time.monotonic() - t0) * 1000), "invoice_uuid": invoice_uuid, "invoice_hash": invoice_hash,
    }
    persist_gateway_log(tenant_id, entry, cur=cur)
    return entry


def dispatch_live_invoice(
    *, tenant_id: str, environment: str, mode: str, invoice_uuid: str,
    invoice_hash: str, xml_signed: str, auth_header: str, transport_fn=None, cur=None,
) -> dict:
    op = "CLEARANCE" if str(mode).strip().upper() == "CLEARANCE" else "REPORTING"
    payload = {
        "invoiceHash": invoice_hash, "uuid": str(invoice_uuid),
        "invoice": base64.b64encode(xml_signed.encode("utf-8")).decode("ascii"),
    }
    hdrs = {"Authorization": auth_header, "Clearance-Status": "1" if op == "CLEARANCE" else "0"}
    return execute_zatca_call(
        tenant_id=tenant_id, environment=environment, operation=op, payload=payload,
        headers=hdrs, transport_fn=transport_fn, invoice_uuid=invoice_uuid, invoice_hash=invoice_hash, cur=cur,
    )


def list_gateway_logs(tenant_id: str, limit: int = 50, cur=None) -> list:
    lim = max(1, min(200, int(limit or 50)))
    sql_q = (
        "SELECT id, environment, operation, invoice_uuid, invoice_hash, http_status, "
        "outcome, retry_count, warnings_json, errors_json, latency_ms, created_at "
        "FROM public.zatca_gateway_logs WHERE tenant_id = %s ORDER BY id DESC LIMIT %s;"
    )
    return run_tenant_op(tenant_id, lambda c: (c.execute(sql_q, (tenant_id, lim)), [dict(r) for r in c.fetchall()])[1], commit=False, cur=cur)
