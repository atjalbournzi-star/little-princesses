# erp_core/api/openapi_compat.py
# Wave 41 (API1): OpenAPI 3.1.0 Validator, Backward-Compatibility Gate & Frontend Route Alignment
# Architectural Standards: Strictly <= 220 lines per file, Zero External Deps

from pathlib import Path
import re

_VALID_METHODS = frozenset({'get', 'post', 'put', 'patch', 'delete', 'head', 'options'})
_OA_PARAM_RE = re.compile(r'\{([^}]+)\}')
_FLASK_PARAM_RE = re.compile(r'<(?:[^:>]+:)?([^>]+)>')
_SAT_ROUTE_RE = re.compile(r"@\w+\.route\(\s*['\"]([^'\"]+)['\"]")
_JS_CALL_RE = re.compile(
    r"(?:fetch|apiFetch|apiGetJson|apiPostJson|apiSendJson|getJson|sendJson)\s*\(\s*"
    r"(?:'(/api/[^'\n]+)'|\"(/api/[^\"\n]+)\"|`(/api/[^`\n]+))"
)
_JS_TRAILING_QS_RE = re.compile(
    r"\$\{\s*(?:q|qs|qStr|query|params|queryString)\b[^}]*\}?\s*$"
)


def normalize_path_pattern(path: str) -> str:
    s = _FLASK_PARAM_RE.sub('{param}', str(path or ''))
    s = _OA_PARAM_RE.sub('{param}', s)
    return re.sub(r'/+', '/', s).rstrip('/') or '/'


def collect_satellite_paths(repo_root: Path) -> list[str]:
    paths = set()
    for pat in ('services/marketing-growth/*.py', 'services/measurement-studio/*.py'):
        for fp in sorted(repo_root.glob(pat)):
            txt = fp.read_text(encoding='utf-8', errors='replace')
            for raw in _SAT_ROUTE_RE.findall(txt):
                if raw.startswith('/api/'):
                    paths.add(_FLASK_PARAM_RE.sub(r'{\1}', raw))
    return sorted(paths)


def validate_openapi_31_document(spec: dict) -> list[str]:
    """Validates core OpenAPI 3.1.0 structure and operation invariants without external packages."""
    errors = []
    if not isinstance(spec, dict):
        return ['OpenAPI document must be a JSON object']
    if spec.get('openapi') != '3.1.0':
        errors.append(f"Expected openapi='3.1.0', got {spec.get('openapi')!r}")
    info = spec.get('info')
    if not isinstance(info, dict) or not info.get('title') or not info.get('version'):
        errors.append('Missing required info.title or info.version')
    comps = spec.get('components') or {}
    if 'BearerAuth' not in (comps.get('securitySchemes') or {}):
        errors.append('Missing components.securitySchemes.BearerAuth')
    if 'StandardSuccessEnvelope' not in (comps.get('schemas') or {}):
        errors.append('Missing components.schemas.StandardSuccessEnvelope')

    paths = spec.get('paths')
    if not isinstance(paths, dict) or not paths:
        errors.append('paths must be a non-empty object')
        return errors

    for p_key, p_item in paths.items():
        if not isinstance(p_key, str) or not p_key.startswith('/'):
            errors.append(f'Invalid path key: {p_key!r}')
            continue
        if not isinstance(p_item, dict) or not p_item:
            errors.append(f'Empty path item: {p_key}')
            continue
        path_vars = set(_OA_PARAM_RE.findall(p_key))
        for m_key, op in p_item.items():
            if m_key not in _VALID_METHODS:
                errors.append(f'Unsupported HTTP method {m_key!r} on {p_key}')
                continue
            if not isinstance(op, dict) or not op.get('operationId') or not isinstance(op.get('responses'), dict) or not op['responses']:
                errors.append(f'Malformed operation {m_key.upper()} {p_key}')
                continue
            decl_params = {p.get('name') for p in (op.get('parameters') or []) if isinstance(p, dict) and p.get('in') == 'path'}
            if path_vars - decl_params:
                errors.append(f'Undeclared path params {sorted(path_vars - decl_params)} on {m_key.upper()} {p_key}')
    return errors


def _operation_is_public(op: dict, root_security) -> bool:
    if 'security' in op:
        return len(op.get('security') or []) == 0
    return len(root_security or []) == 0


def detect_breaking_changes(baseline: dict, current: dict, public_allowlist: set[str] | None = None) -> list[dict]:
    """Detects removed paths, removed methods, dropped required schema fields & unprotected new routes."""
    findings = []
    if public_allowlist is None:
        from services.security.http_guard import PUBLIC_API_PATHS
        allow = frozenset(PUBLIC_API_PATHS) | {'/', '/favicon.ico'}
    else:
        allow = frozenset(public_allowlist)

    base_paths = baseline.get('paths') or {}
    curr_paths = current.get('paths') or {}
    root_sec = current.get('security')

    for p_key, b_item in sorted(base_paths.items()):
        if p_key not in curr_paths:
            findings.append({'code': 'ROUTE_REMOVED', 'path': p_key, 'detail': f'Removed path {p_key}'})
            continue
        c_item = curr_paths[p_key]
        for m_key in sorted(k for k in b_item if k in _VALID_METHODS):
            if m_key not in c_item:
                findings.append({'code': 'METHOD_REMOVED', 'path': p_key, 'method': m_key.upper(), 'detail': f'Removed {m_key.upper()} {p_key}'})

    base_schemas = (baseline.get('components') or {}).get('schemas') or {}
    curr_schemas = (current.get('components') or {}).get('schemas') or {}
    for s_name, b_schema in sorted(base_schemas.items()):
        c_schema = curr_schemas.get(s_name)
        if not isinstance(c_schema, dict):
            findings.append({'code': 'SCHEMA_REMOVED', 'schema': s_name, 'detail': f'Removed schema {s_name}'})
            continue
        b_req = set(b_schema.get('required') or [])
        c_req = set(c_schema.get('required') or [])
        for field in sorted(b_req - c_req):
            findings.append({'code': 'REQUIRED_RESPONSE_FIELD_REMOVED', 'schema': s_name, 'field': field, 'detail': f'Removed required field {s_name}.{field}'})

    for p_key, c_item in sorted(curr_paths.items()):
        for m_key, op in sorted((k, v) for k, v in c_item.items() if k in _VALID_METHODS):
            if _operation_is_public(op, root_sec) and p_key not in allow:
                findings.append({
                    'code': 'UNPROTECTED_NEW_ROUTE',
                    'path': p_key,
                    'method': m_key.upper(),
                    'detail': f'Route {m_key.upper()} {p_key} has empty security outside PUBLIC_API_PATHS',
                })
    return findings


def audit_frontend_api_alignment(spec: dict, api_dir: Path, satellite_paths: list[str] | None = None) -> dict:
    """Verifies every /api/... network call in apps/web-erp/src/services/api/ maps to a live contract path."""
    valid_patterns = {normalize_path_pattern(p) for p in (spec.get('paths') or {}).keys()}
    for sp in (satellite_paths or spec.get('x-satellite-paths') or []):
        valid_patterns.add(normalize_path_pattern(sp))

    scanned, dead = 0, []
    for js_file in sorted(api_dir.glob('*.js')):
        txt = js_file.read_text(encoding='utf-8', errors='replace')
        for g1, g2, g3 in _JS_CALL_RE.findall(txt):
            raw_url = g1 or g2 or g3
            scanned += 1
            base = _JS_TRAILING_QS_RE.sub('', raw_url).split('?', 1)[0]
            norm = re.sub(r'\$\{[^}]+\}', '{param}', base)
            norm = re.sub(r'/+', '/', norm).rstrip('/') or '/'
            if norm not in valid_patterns:
                dead.append({'file': js_file.name, 'raw': raw_url, 'normalized': norm})
    return {'scanned_calls': scanned, 'dead_routes': dead}
