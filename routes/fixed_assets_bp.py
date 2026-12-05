# routes/fixed_assets_bp.py
# IAS 16 Fixed Assets Register, Monthly Depreciation & Disposal Blueprint (Strict RBAC)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify
from services.pg.pg_fixed_assets import get_fixed_assets, acquire_fixed_asset, run_monthly_depreciation
from services.pg.pg_fixed_assets_disposal import dispose_fixed_asset
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT, translate_shield_error

fixed_assets_bp = Blueprint('fixed_assets_bp', __name__)


def _err(e):
    code, msg = translate_shield_error(e)
    return jsonify({'success': False, 'error': msg, 'message': msg}), code


@fixed_assets_bp.route('/api/fixed-assets', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_fixed_assets():
    try:
        rows = get_fixed_assets(request.args.to_dict())
        return jsonify({'success': True, 'data': rows, 'count': len(rows)}), 200
    except Exception as e: return _err(e)


@fixed_assets_bp.route('/api/fixed-assets', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('fixed_asset_acquire')
def create_fixed_asset():
    try: return jsonify({'success': True, 'data': acquire_fixed_asset(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@fixed_assets_bp.route('/api/fixed-assets/depreciate', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('fixed_asset_depreciate')
def depreciate_fixed_assets():
    try: return jsonify(run_monthly_depreciation(request.get_json(silent=True) or {})), 200
    except Exception as e: return _err(e)


@fixed_assets_bp.route('/api/fixed-assets/<path:asset_id>/dispose', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('fixed_asset_dispose')
def dispose_fixed_asset_route(asset_id):
    try:
        body = request.get_json(silent=True) or {}
        payload = dict(body.get('data') or body)
        payload['asset_id'] = asset_id
        return jsonify(dispose_fixed_asset(payload)), 200
    except Exception as e: return _err(e)
