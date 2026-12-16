# routes/accounting_bp.py
# Accounts, Journal Entries, Vouchers, and Expenses Flask Blueprint (Strict RBAC + SoD)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request, jsonify
import pg_service
from domains.accounting.code_generator import suggest_next_account_code
from domains.accounting.routes_accounts import fetch_accounts_audit_logs
from erp_core.accounting.posting_contract import get_accounts_summary_pg
from services.security import (
    idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER,
    ROLE_DATA_ENTRY, translate_shield_error, ROLES_STAFF, ROLES_FINANCE, ROLES_OPS,
)

accounting_bp = Blueprint('accounting_bp', __name__)


from routes.http_utils import api_error as _err, json_counted_list


@accounting_bp.route('/api/accounts', methods=['GET'])
@accounting_bp.route('/api/accounts/list', methods=['GET'])
@accounting_bp.route('/api/accounts/tree', methods=['GET'])
@require_roles(*ROLES_STAFF)
def list_accounts():
    try: rows = pg_service.get_accounts(request.args.to_dict())
    except Exception: rows = []
    return jsonify({'success': True, 'data': rows, 'count': len(rows)}), 200


@accounting_bp.route('/api/accounts/summary', methods=['GET'])
@require_roles(*ROLES_FINANCE)
def accounts_summary():
    try: return jsonify({'success': True, 'data': get_accounts_summary_pg()}), 200
    except Exception as e: return _err(e, {'data': []})


@accounting_bp.route('/api/accounts/suggest-code', methods=['GET'])
@require_roles(*ROLES_FINANCE)
def suggest_code():
    return jsonify({'success': True, 'code': suggest_next_account_code(request.args.get('parent_id', ''))}), 200


@accounting_bp.route('/api/accounts/audit-log', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def accounts_audit_log():
    return json_counted_list(fetch_accounts_audit_logs)


@accounting_bp.route('/api/accounts/save', methods=['POST'])
@accounting_bp.route('/api/accounts', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('account_save')
def save_account():
    try: return jsonify({'success': True, 'data': pg_service.add_account(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@accounting_bp.route('/api/accounts/delete', methods=['POST'])
@require_roles(ROLE_ADMIN)
@idempotent_op('account_delete')
def delete_account():
    try:
        res = pg_service.delete_account(request.get_json(silent=True) or {})
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e: return _err(e)


@accounting_bp.route('/api/accounts/clean-reset', methods=['POST'])
@require_roles(ROLE_ADMIN)
def clean_reset_accounts():
    try: return jsonify({'success': True, 'data': pg_service.reset_clean_chart_of_accounts()}), 200
    except Exception as e: return _err(e)


@accounting_bp.route('/api/journal', methods=['GET'])
@accounting_bp.route('/api/accounting/journal', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_journal():
    from services.pg.pg_paginated_queries import try_paginated_response
    pg_resp = try_paginated_response('journal_entries', request.args.to_dict())
    if pg_resp is not None: return jsonify(pg_resp[0]), pg_resp[1]
    try: entries = pg_service.get_journal_entries(request.args.to_dict())
    except Exception: entries = []
    return jsonify({'success': True, 'data': entries, 'count': len(entries)}), 200


@accounting_bp.route('/api/journal', methods=['POST'])
@accounting_bp.route('/api/journal/create', methods=['POST'])
@accounting_bp.route('/api/journal/save', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('journal_write')
def add_journal():
    try: return jsonify({'success': True, 'data': pg_service.add_journal_entry(request.get_json(silent=True) or {})}), 200
    except Exception as e: return _err(e)


@accounting_bp.route('/api/journal/delete', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('journal_delete')
def delete_journal():
    try:
        res = pg_service.delete_journal_entry(request.get_json(silent=True) or {})
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e: return _err(e)


@accounting_bp.route('/api/finance/vouchers', methods=['GET'])
@accounting_bp.route('/api/vouchers', methods=['GET'])
@accounting_bp.route('/api/vouchers/list', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_vouchers():
    try: vouchers = pg_service.get_vouchers()
    except Exception: vouchers = []
    return jsonify({'success': True, 'data': vouchers, 'count': len(vouchers)}), 200


@accounting_bp.route('/api/finance/vouchers', methods=['POST'])
@accounting_bp.route('/api/vouchers', methods=['POST'])
@accounting_bp.route('/api/vouchers/create', methods=['POST'])
@accounting_bp.route('/api/vouchers/save', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('voucher_write')
def save_voucher():
    try:
        data = request.get_json(silent=True) or {}
        return jsonify({'success': True, 'data': pg_service.add_voucher(data.get('data') or data)}), 200
    except Exception as e: return _err(e)


@accounting_bp.route('/api/finance/vouchers/delete', methods=['POST'])
@accounting_bp.route('/api/vouchers/delete', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('voucher_delete')
def delete_voucher():
    try:
        res = pg_service.delete_voucher(request.get_json(silent=True) or {})
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e: return _err(e)


@accounting_bp.route('/api/vouchers/reverse', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('voucher_reverse')
def reverse_voucher():
    try:
        res = pg_service.reverse_voucher(request.get_json(silent=True) or {})
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e: return _err(e)


@accounting_bp.route('/api/vouchers/card-data', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def voucher_card_data():
    try:
        vid = request.args.get('id', '')
        card = pg_service.get_voucher_card_data(vid)
        if request.args.get('print') in ('1', 'true', 'yes') and card.get('success'):
            from services.pg.pg_audit import log_document_print
            log_document_print('payments', vid, card.get('voucher_no') or vid, details=f"طباعة سند {card.get('voucher_no') or vid}")
        return jsonify(card), 200
    except Exception as e: return _err(e)


@accounting_bp.route('/api/finance/expenses', methods=['GET'])
@accounting_bp.route('/api/expenses', methods=['GET'])
@accounting_bp.route('/api/expenses/list', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
def list_expenses():
    try: expenses = pg_service.get_expenses()
    except Exception: expenses = []
    return jsonify({'success': True, 'data': expenses, 'count': len(expenses)}), 200


@accounting_bp.route('/api/finance/expenses', methods=['POST'])
@accounting_bp.route('/api/expenses', methods=['POST'])
@accounting_bp.route('/api/expenses/create', methods=['POST'])
@accounting_bp.route('/api/expenses/save', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER, ROLE_DATA_ENTRY)
@idempotent_op('expense_write')
def save_expense():
    try:
        data = request.get_json(silent=True) or {}
        return jsonify({'success': True, 'data': pg_service.add_expense(data.get('data') or data)}), 200
    except Exception as e: return _err(e)


@accounting_bp.route('/api/finance/expenses/delete', methods=['POST'])
@accounting_bp.route('/api/expenses/delete', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('expense_delete')
def delete_expense():
    try:
        res = pg_service.delete_expense(request.get_json(silent=True) or {})
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e: return _err(e)


@accounting_bp.route('/api/finance/expenses/approve', methods=['POST'])
@accounting_bp.route('/api/expenses/approve', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('expense_approve')
def approve_expense():
    try:
        data = request.get_json(silent=True) or {}
        res = pg_service.approve_expense_atomic(data.get('data') or data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e: return _err(e)


@accounting_bp.route('/api/cost-centers', methods=['GET'])
@accounting_bp.route('/api/accounting/cost-centers', methods=['GET'])
@require_roles(*ROLES_OPS)
def list_cost_centers():
    try:
        data = pg_service.get_cost_centers()
        return jsonify({'success': True, 'data': data, 'count': len(data)}), 200
    except Exception as e: return _err(e, {'data': []})
