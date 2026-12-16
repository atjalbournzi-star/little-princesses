# erp_core/api/v1_router.py
# Unified /api/v1/{domain}/... Route Mounts, Media Delivery & Legacy Deprecation Headers
# Architectural Standards: Strictly <= 220 lines per file

import os
from flask import Blueprint, g, jsonify, request, send_from_directory, current_app
from erp_core.shared.object_storage import get_media_root_dir, resolve_safe_local_path
from .openapi_spec import build_openapi_31_spec

BLUEPRINT_DOMAIN_MAP = {
    'auth_bp': 'identity',
    'customers_bp': 'sales',
    'orders_bp': 'sales',
    'atelier_bp': 'atelier',
    'material_custody_bp': 'atelier',
    'size_matrices_bp': 'atelier',
    'tailoring_bp': 'atelier',
    'products_bp': 'supply-chain',
    'inventory_bp': 'supply-chain',
    'warehouses_bp': 'supply-chain',
    'ready_products_bp': 'supply-chain',
    'bto_bp': 'supply-chain',
    'accounting_bp': 'accounting',
    'accounting_reports_bp': 'accounting',
    'periods_bp': 'accounting',
    'fx_revaluation_bp': 'accounting',
    'intercompany_bp': 'accounting',
    'hr_bp': 'hr',
    'system_bp': 'system',
}

v1_meta_bp = Blueprint('v1_meta_bp', __name__)


@v1_meta_bp.route('/api/v1/health', methods=['GET'])
def v1_health():
    return jsonify({
        'status': 'ok',
        'service': 'Little Princesses ERP Core',
        'version': '2.0.0',
        'api_version': 'v1',
        'wire_contract': 'zero-float-decimal-string',
        'domains': ['identity', 'accounting', 'sales_crm', 'atelier', 'supply_chain', 'hr_payroll'],
    }), 200


@v1_meta_bp.route('/ready', methods=['GET'])
@v1_meta_bp.route('/api/ready', methods=['GET'])
@v1_meta_bp.route('/api/v1/ready', methods=['GET'])
def v1_ready():
    from services.observability import evaluate_readiness
    body, status = evaluate_readiness(emit_alert_on_fail=True)
    return jsonify(body), status


@v1_meta_bp.route('/api/v1/openapi.json', methods=['GET'])
def v1_openapi_json():
    return jsonify(build_openapi_31_spec(current_app)), 200


@v1_meta_bp.route('/api/v1/media/<path:storage_key>', methods=['GET'])
def serve_local_media(storage_key):
    tid = str(getattr(g, 'tenant_id', None) or '').strip()
    if not tid:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401
    try:
        full_path = resolve_safe_local_path(storage_key, expected_tenant_id=tid)
    except PermissionError:
        return jsonify({'success': False, 'error': 'Cross-tenant media access denied'}), 403
    except ValueError:
        return jsonify({'success': False, 'error': 'Invalid media storage key'}), 400
    if not os.path.isfile(full_path):
        return jsonify({'success': False, 'error': 'Media file not found'}), 404
    return send_from_directory(os.path.dirname(full_path), os.path.basename(full_path))


def _build_v1_rule_path(rule_str: str, domain: str) -> str:
    suffix = rule_str[len('/api/'):]
    if suffix.startswith(f'{domain}/') or suffix == domain:
        return f'/api/v1/{suffix}'
    if domain == 'identity' and suffix.startswith('auth/'):
        return f'/api/v1/identity/{suffix[len("auth/"):]}'
    return f'/api/v1/{domain}/{suffix}'


def register_v1_api(flask_app):
    """Registers /api/v1/ meta endpoints and mirrors all domain routes under /api/v1/{domain}/..."""
    flask_app.register_blueprint(v1_meta_bp)

    existing_rules = list(flask_app.url_map.iter_rules())
    registered_pairs = {(r.rule, tuple(sorted(r.methods or []))) for r in existing_rules}

    for rule in existing_rules:
        if not rule.rule.startswith('/api/') or rule.rule.startswith('/api/v1/'):
            continue
        if rule.rule in ('/api/gas', '/api/<path:path>'):
            continue
        bp_name = rule.endpoint.split('.', 1)[0] if '.' in rule.endpoint else ''
        domain = BLUEPRINT_DOMAIN_MAP.get(bp_name)
        if not domain:
            continue
        v1_path = _build_v1_rule_path(rule.rule, domain)
        methods = sorted(m for m in (rule.methods or set()) if m not in ('HEAD', 'OPTIONS'))
        if not methods:
            continue
        pair = (v1_path, tuple(methods))
        if pair in registered_pairs:
            continue
        view_fn = flask_app.view_functions.get(rule.endpoint)
        if not view_fn:
            continue
        v1_ep = f"v1_{rule.endpoint.replace('.', '_')}_{len(registered_pairs)}"
        flask_app.add_url_rule(v1_path, endpoint=v1_ep, view_func=view_fn, methods=methods)
        registered_pairs.add(pair)

    @flask_app.after_request
    def _tag_legacy_api_aliases(response):
        p = request.path or ''
        if p.startswith('/api/') and not p.startswith('/api/v1/'):
            response.headers['Deprecation'] = 'true'
            response.headers['X-API-Successor'] = '/api/v1/'
        return response
