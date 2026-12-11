# routes/periods_bp.py
# Dynamic Fiscal Periods Management, Year-End Closing & Journal Reversal Blueprint
# Architectural Standards: Strictly < 220 lines per file

from flask import Blueprint, request, jsonify
from services.security import (
    get_fiscal_periods, toggle_fiscal_period, idempotent_op, require_roles,
    ROLE_ADMIN, ROLE_ACCOUNTANT, translate_shield_error, ROLES_FINANCE,
)

periods_bp = Blueprint('periods_bp', __name__)


@periods_bp.route('/api/audit/integrity', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def audit_integrity():
    """Live read-only audit of the 5 Golden Equations in PostgreSQL."""
    try:
        from services.pg.pg_integrity_radar import check_accounting_integrity
        return jsonify(check_accounting_integrity()), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@periods_bp.route('/api/accounting/periods', methods=['GET'])
@require_roles(*ROLES_FINANCE)
def list_periods():
    try:
        data = get_fiscal_periods()
        return jsonify({'success': True, 'data': data, 'periods': data, 'count': len(data)}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@periods_bp.route('/api/accounting/periods', methods=['POST'])
@periods_bp.route('/api/accounting/periods/lock', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def lock_period():
    try:
        body = request.get_json(silent=True) or {}
        data = body.get('data') or body
        period_key = str(data.get('period_key') or data.get('month') or data.get('period') or '').strip()
        is_locked = bool(data.get('is_locked', True))
        notes = str(data.get('notes') or '').strip()
        user_id = getattr(request, 'active_user', {}).get('id') or 'USR-ADMIN'
        res = toggle_fiscal_period(period_key, is_locked, user_id=user_id, notes=notes)
        action_name = "إقفال" if is_locked else "فتح"
        return jsonify({'success': True, 'data': res, 'message': f"تم {action_name} الفترة المحاسبية {period_key} بنجاح "}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@periods_bp.route('/api/accounting/periods/unlock', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def unlock_period():
    try:
        body = request.get_json(silent=True) or {}
        data = body.get('data') or body
        period_key = str(data.get('period_key') or data.get('month') or data.get('period') or '').strip()
        notes = str(data.get('notes') or '').strip()
        user_id = getattr(request, 'active_user', {}).get('id') or 'USR-ADMIN'
        res = toggle_fiscal_period(period_key, is_locked=False, user_id=user_id, notes=notes)
        return jsonify({'success': True, 'data': res, 'message': f"تم فتح الفترة المحاسبية {period_key} بنجاح "}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@periods_bp.route('/api/accounting/periods/close-year', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('year_end_close')
def close_fiscal_year_route():
    try:
        from services.pg.pg_year_end_closing import close_fiscal_year_atomic
        body = request.get_json(silent=True) or {}
        payload = dict(body.get('data') or body)
        uid = (getattr(request, 'active_user', None) or {}).get('id')
        if uid:
            payload['user_id'] = uid
        res = close_fiscal_year_atomic(payload)
        return jsonify({**res, 'net_profit': float(res['net_profit'])}), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        if code >= 500:
            from services.observability import emit_critical_alert
            emit_critical_alert('FISCAL_YEAR_CLOSE_FAILED', f'Year-end close failed ({type(e).__name__})', details={'error_type': type(e).__name__})
        return jsonify({'success': False, 'error': msg, 'message': msg}), code


@periods_bp.route('/api/journal/reverse', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('journal_reverse')
def reverse_journal_route():
    try:
        from services.pg.pg_ifrs_reversal import reverse_journal_entry
        body = request.get_json(silent=True) or {}
        payload = dict(body.get('data') or body)
        uid = (getattr(request, 'active_user', None) or {}).get('id')
        if uid:
            payload['user_id'] = uid
        return jsonify(reverse_journal_entry(payload)), 200
    except Exception as e:
        code, msg = translate_shield_error(e)
        return jsonify({'success': False, 'error': msg, 'message': msg}), code
