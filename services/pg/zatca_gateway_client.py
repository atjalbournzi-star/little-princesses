# services/pg/zatca_gateway_client.py
# Wave 40 (ZATCA3): Flexible ZATCA Clearance/Reporting Gateway Adapter (Sandbox/Mock + Production HTTPS)
# Architectural Standards: Strictly <= 220 lines, Zero External HTTP Deps, Zero DB Hold, Retry & Dead-Letter

import base64
from datetime import datetime, timedelta, timezone
import http.client
import json
import os
import ssl
from urllib.parse import urlsplit

DEFAULT_MAX_RETRIES = 5
_ENDPOINT_MAP = {"CLEARANCE": "/invoices/clearance/single", "REPORTING": "/invoices/reporting/single"}
_BASE_URL_MAP = {
    "sandbox": "https://gw-fatoora.zatca.gov.sa/e-invoicing/developer-portal",
    "simulation": "https://gw-fatoora.zatca.gov.sa/e-invoicing/simulation",
    "production": "https://gw-fatoora.zatca.gov.sa/e-invoicing/core",
}


def compute_next_retry_at(retry_count: int) -> str:
    delay_sec = min(3600, 30 * (2 ** max(0, retry_count - 1)))
    return (datetime.now(timezone.utc) + timedelta(seconds=delay_sec)).isoformat()


def _mock_gateway_response(submission_mode: str, invoice_hash: str, invoice_uuid: str, xml_signed: str) -> dict:
    mode = submission_mode.upper()
    ts = datetime.now(timezone.utc).isoformat()
    is_clr = mode == "CLEARANCE"
    return {
        "http_status": 200,
        "zatca_status": "CLEARED" if is_clr else "REPORTED",
        "xml_cleared": xml_signed if is_clr else None,
        "response_json": {
            ("clearanceStatus" if is_clr else "reportingStatus"): ("CLEARED" if is_clr else "REPORTED"),
            "invoiceHash": invoice_hash,
            "uuid": invoice_uuid,
            ("clearedAt" if is_clr else "reportedAt"): ts,
            "validationResults": {"status": "PASS", "infoMessages": [], "warningMessages": [], "errorMessages": []},
        },
        "error": None,
    }


def _classify_failure(err_msg: str, current_retry_count: int, max_retries: int, http_status: int = 503, body=None) -> dict:
    next_count = int(current_retry_count) + 1
    is_transient = http_status in (408, 429, 500, 502, 503, 504)
    if not is_transient:
        status, nxt = "REJECTED", None
    elif next_count >= max_retries:
        status, nxt = "DEAD_LETTER", None
    else:
        status, nxt = "RETRY_PENDING", compute_next_retry_at(next_count)
    return {
        "http_status": http_status,
        "zatca_status": status,
        "xml_cleared": None,
        "retry_count": next_count,
        "next_retry_at": nxt,
        "response_json": body if isinstance(body, dict) else {"error": err_msg},
        "error": err_msg,
    }


def _build_success(mode: str, http_status: int, body: dict, xml_signed: str, retry_count: int) -> dict:
    clr_b64 = (body or {}).get("clearedInvoice")
    xml_clr = base64.b64decode(clr_b64).decode("utf-8") if clr_b64 else (xml_signed if mode == "CLEARANCE" else None)
    return {
        "http_status": http_status,
        "zatca_status": "CLEARED" if mode == "CLEARANCE" else "REPORTED",
        "xml_cleared": xml_clr,
        "retry_count": int(retry_count),
        "next_retry_at": None,
        "response_json": body or {},
        "error": None,
    }


def _post_https_json(url: str, payload: dict, headers: dict, timeout: float = 15.0) -> tuple[int, dict]:
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("ZATCA gateway URL must use https://")
    path = parts.path + (f"?{parts.query}" if parts.query else "")
    conn = http.client.HTTPSConnection(
        parts.hostname, parts.port or 443, timeout=timeout, context=ssl.create_default_context()
    )
    try:
        conn.request("POST", path, body=json.dumps(payload).encode("utf-8"), headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        body = json.loads(raw.decode("utf-8")) if raw else {}
        return resp.status, body
    finally:
        conn.close()


def submit_to_zatca_gateway(
    *, submission_mode: str, invoice_hash: str, invoice_uuid: str, xml_signed: str,
    current_retry_count: int = 0, max_retries: int = DEFAULT_MAX_RETRIES,
    gateway_mode: str = None, transport_fn=None,
) -> dict:
    """Submits signed UBL 2.1 XML to ZATCA Clearance/Reporting strictly outside any DB transaction."""
    mode = str(submission_mode or "REPORTING").strip().upper()
    if mode not in _ENDPOINT_MAP:
        raise ValueError(f"Invalid ZATCA submission_mode: {submission_mode}")

    env_mode = (gateway_mode or os.environ.get("ZATCA_GATEWAY_MODE") or "mock").strip().lower()
    payload = {
        "invoiceHash": invoice_hash,
        "uuid": str(invoice_uuid),
        "invoice": base64.b64encode(xml_signed.encode("utf-8")).decode("ascii"),
    }

    if transport_fn is not None:
        try:
            res = transport_fn(mode, payload)
            st = int(res.get("http_status", 200))
            if st in (200, 202):
                return _build_success(mode, st, res.get("response_json") or {}, xml_signed, current_retry_count)
            return _classify_failure(res.get("error") or f"HTTP {st}", current_retry_count, max_retries, st, res.get("response_json"))
        except Exception as exc:
            return _classify_failure(str(exc), current_retry_count, max_retries, 503)

    if env_mode == "mock":
        res = _mock_gateway_response(mode, invoice_hash, str(invoice_uuid), xml_signed)
        res.update({"retry_count": int(current_retry_count), "next_retry_at": None})
        return res

    base_url = os.environ.get("ZATCA_BASE_URL") or _BASE_URL_MAP.get(env_mode, _BASE_URL_MAP["sandbox"])
    url = base_url.rstrip("/") + _ENDPOINT_MAP[mode]
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Accept-Version": "V2",
        "Clearance-Status": "1" if mode == "CLEARANCE" else "0",
    }
    auth_hdr = os.environ.get("ZATCA_CSID_AUTH_HEADER", "").strip()
    if auth_hdr:
        headers["Authorization"] = auth_hdr

    try:
        status_code, body = _post_https_json(url, payload, headers, timeout=15.0)
        if status_code in (200, 202):
            return _build_success(mode, status_code, body, xml_signed, current_retry_count)
        return _classify_failure(f"ZATCA HTTP {status_code}", current_retry_count, max_retries, status_code, body)
    except Exception as exc:
        return _classify_failure(str(exc), current_retry_count, max_retries, 503)
