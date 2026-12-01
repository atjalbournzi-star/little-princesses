# erp_core/api/openapi_spec.py
# Dynamic OpenAPI 3.1.0 Specification Generator for /api/v1/ Endpoints
# Architectural Standards: Strictly <= 220 lines per file

import re

_PARAM_RE = re.compile(r'<(?:[^:>]+:)?([^>]+)>')


def _flask_rule_to_openapi_path(rule_str: str) -> str:
    return _PARAM_RE.sub(r'{\1}', rule_str)


def _extract_path_params(rule_str: str) -> list:
    params = []
    for name in _PARAM_RE.findall(rule_str):
        params.append({
            'name': name,
            'in': 'path',
            'required': True,
            'schema': {'type': 'string'},
        })
    return params


def _resolve_tag(v1_path: str) -> str:
    parts = [p for p in v1_path.strip('/').split('/') if p]
    if len(parts) >= 3 and parts[0] == 'api' and parts[1] == 'v1':
        return parts[2]
    return 'system'


def build_openapi_31_spec(flask_app) -> dict:
    """Builds an OpenAPI 3.1.0 document covering all registered /api/v1/ endpoints."""
    paths = {}
    for rule in sorted(flask_app.url_map.iter_rules(), key=lambda r: r.rule):
        if not rule.rule.startswith('/api/v1/'):
            continue
        oa_path = _flask_rule_to_openapi_path(rule.rule)
        methods = sorted(m for m in rule.methods if m in ('GET', 'POST', 'PUT', 'PATCH', 'DELETE'))
        if not methods:
            continue
        path_item = paths.setdefault(oa_path, {})
        tag = _resolve_tag(rule.rule)
        path_params = _extract_path_params(rule.rule)
        for method in methods:
            op = {
                'tags': [tag],
                'operationId': f"{method.lower()}_{rule.endpoint.replace('.', '_')}",
                'summary': f"{method} {oa_path}",
                'responses': {
                    '200': {'description': 'Successful JSON response (Decimal values serialized as strings)'},
                    '401': {'description': 'Unauthorized'},
                    '403': {'description': 'Forbidden'},
                    '422': {'description': 'Validation or accounting invariant error'},
                },
            }
            if path_params:
                op['parameters'] = path_params
            if method in ('POST', 'PUT', 'PATCH'):
                op['requestBody'] = {
                    'required': False,
                    'content': {'application/json': {'schema': {'type': 'object'}}},
                }
            if oa_path in ('/api/v1/health', '/api/v1/openapi.json', '/api/v1/identity/login', '/api/v1/auth/login'):
                op['security'] = []
            path_item[method.lower()] = op

    return {
        'openapi': '3.1.0',
        'info': {
            'title': 'Little Princesses ERP Core API',
            'version': '2.0.0',
            'description': (
                'Modular Monolith API (6 isolated domains: identity, accounting, sales_crm, '
                'atelier, supply_chain, hr_payroll). Enforces Zero-Float Wire Contract '
                '(all Decimal monetary fields serialized as exact strings).'
            ),
        },
        'servers': [{'url': '/', 'description': 'Unified API Gateway'}],
        'components': {
            'securitySchemes': {
                'BearerAuth': {
                    'type': 'http',
                    'scheme': 'bearer',
                    'bearerFormat': 'JWT',
                }
            }
        },
        'security': [{'BearerAuth': []}],
        'paths': paths,
    }
