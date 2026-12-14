# routes/accounting_reports_bp.py
# Financial Reports Blueprint (Balance Sheet, Trial Balance, Income Statement, Cash Flow, GL, Reconciliations)
# Compliance: Double-entry GAAP/IFRS, Single Source of Truth, < 220 lines

from flask import Blueprint, g, jsonify, request
from services.pg.pg_financial_reports import get_balance_sheet_pg, get_trial_balance_pg
from services.pg.pg_income_statement import get_income_statement_pg
from services.pg.pg_general_ledger import get_general_ledger_pg
from services.pg.pg_reconciliations import get_reconciliations_pg
from services.pg.pg_cash_flow import get_cash_flow_statement_pg
from services.pg.pg_vat import get_vat_return_report_pg
from services.pg.pg_tax_notes import create_tax_note, get_tax_note_detail, get_tax_notes
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT
from routes.http_utils import api_error as _err, run_report_route

accounting_reports_bp = Blueprint('accounting_reports_bp', __name__)


@accounting_reports_bp.route('/api/reports/balance-sheet', methods=['GET'])
@accounting_reports_bp.route('/api/reports/financial-statements', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def balance_sheet_report():
    return run_report_route(get_balance_sheet_pg, {'data': {'isBalanced': True, 'diff': 0.0}})


@accounting_reports_bp.route('/api/reports/trial-balance', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def trial_balance_report():
    return run_report_route(get_trial_balance_pg, {'data': {'rows': [], 'is_balanced': True}})


@accounting_reports_bp.route('/api/reports/income-statement', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def income_statement_report():
    return run_report_route(get_income_statement_pg)


@accounting_reports_bp.route('/api/reports/cash-flow', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def cash_flow_report():
    return run_report_route(get_cash_flow_statement_pg)


@accounting_reports_bp.route('/api/reports/general-ledger', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def general_ledger_report():
    return run_report_route(get_general_ledger_pg, {'data': {'rows': [], 'total_rows': 0}})


@accounting_reports_bp.route('/api/reports/reconciliations', methods=['GET'])
@accounting_reports_bp.route('/api/reports/reconciliation', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def reconciliations_report():
    return run_report_route(get_reconciliations_pg, {'data': [], 'rows': []}, spread_data=True)


@accounting_reports_bp.route('/api/reports/vat-return', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def vat_return_report():
    return run_report_route(get_vat_return_report_pg)


@accounting_reports_bp.route('/api/tax-notes', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_tax_notes_route():
    try:
        rows = get_tax_notes(request.args.to_dict())
        return jsonify({'success': True, 'data': rows, 'count': len(rows)}), 200
    except Exception as e:
        return _err(e, {'data': []})


@accounting_reports_bp.route('/api/tax-notes/<note_id>', methods=['GET'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def get_tax_note_route(note_id):
    try:
        return jsonify({'success': True, 'data': get_tax_note_detail(note_id)}), 200
    except Exception as e:
        return _err(e, status=404)


@accounting_reports_bp.route('/api/tax-notes', methods=['POST'])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op('tax_note_create')
def create_tax_note_route():
    try:
        u = getattr(g, 'current_user', None) or getattr(g, 'user', None) or {}
        actor = u.get('username') or u.get('id') if isinstance(u, dict) else None
        res = create_tax_note(request.get_json(silent=True) or {}, created_by=actor)
        return jsonify({'success': True, 'data': res}), 201
    except Exception as e:
        return _err(e)
