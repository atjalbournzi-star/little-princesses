# tests/audit/test_api1_openapi_contract.py
# Wave 41 Permanent Audit Check #63 (API1): Official OpenAPI 3.1.0 Contract Parity,
# Backward-Compatibility Gate, Frontend Zero-Dead-Routes & Zero-Float Wire Contract (<= 200 LOC, ZERO_POLLUTION=True)

import copy
from decimal import Decimal
import json
from pathlib import Path

from erp_core.api.openapi_compat import (
    audit_frontend_api_alignment,
    collect_satellite_paths,
    detect_breaking_changes,
    validate_openapi_31_document,
)
from erp_core.api.openapi_spec import build_openapi_31_spec
from services.pg.db_pool import get_db_cursor
from services.security.token_auth import generate_auth_token

ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = ROOT / "contracts" / "openapi_v1.json"
FRONTEND_API_DIR = ROOT / "apps" / "web-erp" / "src" / "services" / "api"


def _find_json_floats(obj, path="") -> list:
    hits = []
    if isinstance(obj, float):
        hits.append((path, obj))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            hits.extend(_find_json_floats(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for idx, v in enumerate(obj[:25]):
            hits.extend(_find_json_floats(v, f"{path}[{idx}]"))
    return hits


def _assert_adversarial_breaking_change_gate(baseline: dict):
    # Mutation A: Removed existing path
    m_del_path = copy.deepcopy(baseline)
    first_path = next(iter(m_del_path["paths"]))
    m_del_path["paths"].pop(first_path)
    codes_a = {f["code"] for f in detect_breaking_changes(baseline, m_del_path)}
    assert "ROUTE_REMOVED" in codes_a, f"Failed to detect removed route: {codes_a}"

    # Mutation B: Removed HTTP method on existing path
    m_del_method = copy.deepcopy(baseline)
    m_del_method["paths"]["/api/v1/health"].pop("get")
    codes_b = {f["code"] for f in detect_breaking_changes(baseline, m_del_method)}
    assert "METHOD_REMOVED" in codes_b, f"Failed to detect removed method: {codes_b}"

    # Mutation C: Removed required response field from StandardSuccessEnvelope
    m_del_req = copy.deepcopy(baseline)
    m_del_req["components"]["schemas"]["StandardSuccessEnvelope"]["required"] = []
    codes_c = {f["code"] for f in detect_breaking_changes(baseline, m_del_req)}
    assert "REQUIRED_RESPONSE_FIELD_REMOVED" in codes_c, f"Failed to detect removed required field: {codes_c}"

    # Mutation D: Unprotected new route outside PUBLIC_API_PATHS
    m_unprot = copy.deepcopy(baseline)
    m_unprot["paths"]["/api/v1/rogue-open-ledger"] = {
        "post": {"operationId": "post_rogue", "security": [], "responses": {"200": {"description": "ok"}}}
    }
    codes_d = {f["code"] for f in detect_breaking_changes(baseline, m_unprot)}
    assert "UNPROTECTED_NEW_ROUTE" in codes_d, f"Failed to detect unprotected new route: {codes_d}"


def _verify_live_zero_float_wire_contract(flask_app):
    encoded = flask_app.json.dumps({"subtotal": Decimal("1000.0000"), "tax": Decimal("150.0000"), "total": Decimal("1150.0000")})
    parsed = json.loads(encoded)
    assert parsed == {"subtotal": "1000.0000", "tax": "150.0000", "total": "1150.0000"}, f"ERPJSONProvider drift: {parsed}"
    assert not _find_json_floats(parsed), "Decimal serialized as float!"

    client = flask_app.test_client()
    oa_resp = client.get("/api/v1/openapi.json")
    assert oa_resp.status_code == 200 and oa_resp.get_json().get("openapi") == "3.1.0"

    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("SET TRANSACTION READ ONLY;")
        cur.execute("SELECT id, username, role, tenant_id FROM public.users WHERE is_active = TRUE ORDER BY id ASC LIMIT 5;")
        users = cur.fetchall()
    admin_u = next((u for u in users if str(u["role"]).lower() in ("admin", "super_admin", "المدير العام")), users[0] if users else None)
    assert admin_u is not None, "No active user found for read-only API wire check"

    tok = generate_auth_token(dict(admin_u))
    hdrs = {"Authorization": f"Bearer {tok}", "X-Tenant-ID": str(admin_u["tenant_id"])}
    checked = 0
    for ep in ("/api/v1/health", "/api/v1/accounting/accounts", "/api/accounts/list", "/api/zatca/phase2/chain/verify"):
        resp = client.get(ep, headers=hdrs)
        assert resp.status_code == 200, f"Read-only probe failed for {ep}: HTTP {resp.status_code}"
        body = json.loads(resp.get_data(as_text=True))
        floats = _find_json_floats(body)
        assert not floats, f"Zero-Float wire violation on {ep}: {floats[:5]}"
        checked += 1
    return checked


def run_api1_openapi_schema_contract_and_compatibility():
    """Verifies OpenAPI 3.1 contract snapshot, live parity, compat gate, frontend alignment & Zero-Float wire."""
    assert CONTRACT_PATH.exists(), f"Missing official OpenAPI contract: {CONTRACT_PATH}"
    saved_spec = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    schema_errs = validate_openapi_31_document(saved_spec)
    assert not schema_errs, f"Invalid OpenAPI 3.1 contract: {schema_errs[:5]}"

    from app import app as live_app
    live_spec = build_openapi_31_spec(live_app, include_all_api=True, satellite_paths=collect_satellite_paths(ROOT))
    assert not validate_openapi_31_document(live_spec), "Live OpenAPI 3.1 spec invalid"

    breaking = detect_breaking_changes(saved_spec, live_spec)
    assert not breaking, f"Breaking changes vs contracts/openapi_v1.json: {breaking[:5]}"

    saved_paths = set((saved_spec.get("paths") or {}).keys())
    live_paths = set((live_spec.get("paths") or {}).keys())
    undocumented = sorted(live_paths - saved_paths)
    stale = sorted(saved_paths - live_paths)
    assert not undocumented and not stale, f"OpenAPI drift: undocumented={undocumented[:5]}, stale={stale[:5]}"
    assert saved_spec == live_spec, "contracts/openapi_v1.json out of sync with live app.url_map"

    _assert_adversarial_breaking_change_gate(saved_spec)

    fe = audit_frontend_api_alignment(saved_spec, FRONTEND_API_DIR)
    assert not fe["dead_routes"], f"Dead frontend routes in services/api/: {fe['dead_routes']}"

    checked_eps = _verify_live_zero_float_wire_contract(live_app)
    return (
        f"OpenAPI3.1(paths={len(live_paths)},drift=0)+CompatGate(4/4_mutations_caught)"
        f"+FrontendCalls({fe['scanned_calls']},dead=0)+ZeroFloatWire({checked_eps}_eps)+ZERO_POLLUTION=True"
    )
