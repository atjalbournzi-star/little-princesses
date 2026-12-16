# erp_core/api/openapi_spec.py
# Dynamic OpenAPI 3.1.0 Specification Generator for ERP Core API Endpoints
# Architectural Standards: Strictly <= 220 lines per file, Zero External Deps

import re

_PARAM_RE = re.compile(r'<(?:[^:>]+:)?([^>]+)>')
_HTTP_METHODS = ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')
_EXCLUDED_RULES = {'/api/<path:path>', '/api/gas'}

_STANDARD_SCHEMAS = {
    'StandardSuccessEnvelope': {
        'type': 'object',
        'required': ['success'],
        'properties': {
            'success': {'type': 'boolean'},
            'data': {'description': 'Endpoint payload (monetary Decimal fields serialized as exact strings)'},
            'message': {'type': 'string'},
        },
    },
    'StandardErrorEnvelope': {
        'type': 'object',
        'required': ['success', 'error'],
        'properties': {
            'success': {'type': 'boolean'},
            'error': {'type': 'string'},
            'message': {'type': 'string'},
            'trace_id': {'type': 'string'},
        },
    },
    'MonetaryDecimalString': {
        'type': 'string',
        'pattern': r'^-?\d+(\.\d{1,6})?$',
        'description': 'Zero-Float decimal wire representation serialized by ERPJSONProvider',
    },
}


def flask_rule_to_openapi_path(rule_str: str) -> str:
    return _PARAM_RE.sub(r'{\1}', rule_str)


def _extract_path_params(rule_str: str) -> list:
    return [
        {'name': name, 'in': 'path', 'required': True, 'schema': {'type': 'string'}}
        for name in _PARAM_RE.findall(rule_str)
    ]


def _resolve_tag(rule_str: str, endpoint: str) -> str:
    parts = [p for p in rule_str.strip('/').split('/') if p]
    if len(parts) >= 3 and parts[0] == 'api' and parts[1] == 'v1':
        return parts[2]
    if '.' in endpoint:
        return endpoint.split('.', 1)[0].removesuffix('_bp')
    return parts[1] if len(parts) >= 2 and parts[0] == 'api' else 'system'


def _load_public_paths() -> frozenset:
    from services.security.http_guard import PUBLIC_API_PATHS
    return frozenset(PUBLIC_API_PATHS) | {'/', '/favicon.ico'}


def _build_responses() -> dict:
    return {
        '200': {
            'description': 'Successful JSON response (Decimal values serialized as exact strings)',
            'content': {'application/json': {'schema': {'$ref': '#/components/schemas/StandardSuccessEnvelope'}}},
        },
        '401': {
            'description': 'Unauthorized',
            'content': {'application/json': {'schema': {'$ref': '#/components/schemas/StandardErrorEnvelope'}}},
        },
        '403': {
            'description': 'Forbidden',
            'content': {'application/json': {'schema': {'$ref': '#/components/schemas/StandardErrorEnvelope'}}},
        },
        '422': {
            'description': 'Validation or accounting invariant error',
            'content': {'application/json': {'schema': {'$ref': '#/components/schemas/StandardErrorEnvelope'}}},
        },
    }


def build_openapi_31_spec(flask_app, include_all_api: bool = False, satellite_paths: list = None) -> dict:
    """Builds a deterministic OpenAPI 3.1.0 document from live Flask app.url_map."""
    public_paths = _load_public_paths()
    paths = {}
    rules = sorted(flask_app.url_map.iter_rules(), key=lambda r: (r.rule, r.endpoint))

    for rule in rules:
        if rule.endpoint == 'static' or rule.rule in _EXCLUDED_RULES:
            continue
        if include_all_api:
            if not (rule.rule.startswith('/api/') or rule.rule in ('/health', '/ready')):
                continue
        elif not rule.rule.startswith('/api/v1/'):
            continue

        oa_path = flask_rule_to_openapi_path(rule.rule)
        methods = sorted(m for m in (rule.methods or set()) if m in _HTTP_METHODS)
        if not methods:
            continue
        path_item = paths.setdefault(oa_path, {})
        tag = _resolve_tag(rule.rule, rule.endpoint)
        bp_name = rule.endpoint.split('.', 1)[0] if '.' in rule.endpoint else 'app'
        path_params = _extract_path_params(rule.rule)
        is_public = oa_path in public_paths

        for method in methods:
            m_key = method.lower()
            if m_key in path_item:
                continue
            op = {
                'tags': [tag],
                'operationId': f"{m_key}_{rule.endpoint.replace('.', '_')}",
                'summary': f"{method} {oa_path}",
                'x-blueprint': bp_name,
                'responses': _build_responses(),
            }
            if path_params:
                op['parameters'] = path_params
            if method in ('POST', 'PUT', 'PATCH'):
                op['requestBody'] = {
                    'required': False,
                    'content': {'application/json': {'schema': {'type': 'object'}}},
                }
            if is_public:
                op['security'] = []
            path_item[m_key] = op

    doc = {
        'openapi': '3.1.0',
        'info': {
            'title': 'Little Princesses ERP Core API',
            'version': '2.0.0',
            'description': (
                'Unified OpenAPI 3.1.0 Contract for Little Princesses ERP. '
                'Enforces Zero-Float Wire Contract (Decimal serialized as exact strings) '
                'and Fail-Closed Bearer JWT Authentication.'
            ),
        },
        'servers': [{'url': '/', 'description': 'Unified API Gateway'}],
        'components': {
            'securitySchemes': {
                'BearerAuth': {'type': 'http', 'scheme': 'bearer', 'bearerFormat': 'JWT'},
            },
            'schemas': _STANDARD_SCHEMAS,
        },
        'security': [{'BearerAuth': []}],
        'paths': dict(sorted(paths.items())),
    }
    if satellite_paths:
        doc['x-satellite-paths'] = sorted(set(satellite_paths))
    return doc
