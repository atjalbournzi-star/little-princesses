# routes/hr_accruals_bp.py
# Wave 39 (HR3 / IAS 19) REST API: Monthly EOSB/Leave Accruals, Settlement & Locked Payslips (ROUTE_SQL=0)

from flask import Blueprint, jsonify, request
from routes.http_utils import api_error as _err, run_report_route
from services.pg.pg_audit import get_active_user_context
from services.pg.pg_hr_accruals_engine import run_monthly_hr_accruals
from services.pg.pg_hr_settlement import settle_employee_benefits
from services.pg.pg_hr_payslip_queries import (
    get_employee_provision_balances, list_hr_accrual_entries, get_locked_payslip,
)
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT

hr_accruals_bp = Blueprint("hr_accruals_bp", __name__)


@hr_accruals_bp.route("/api/hr/accruals/run", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("hr_accruals_run")
def run_monthly_accruals_route():
    try:
        res = run_monthly_hr_accruals(request.get_json(silent=True) or {}, actor=get_active_user_context())
        return jsonify({"success": True, "data": res}), 201
    except Exception as exc:
        return _err(exc)


@hr_accruals_bp.route("/api/hr/accruals/balances", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def hr_provision_balances_route():
    return run_report_route(get_employee_provision_balances, {"data": {"employees": []}})


@hr_accruals_bp.route("/api/hr/accruals/entries", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_hr_accruals_route():
    return run_report_route(list_hr_accrual_entries, {"data": []})


@hr_accruals_bp.route("/api/hr/settlements", methods=["POST"])
@hr_accruals_bp.route("/api/hr/employees/<employee_id>/settle", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("hr_benefit_settlement")
def settle_employee_benefits_route(employee_id=None):
    payload = dict(request.get_json(silent=True) or {})
    if employee_id:
        payload.setdefault("employee_id", employee_id)
    try:
        res = settle_employee_benefits(payload, actor=get_active_user_context())
        return jsonify({"success": True, "data": res}), 201
    except Exception as exc:
        return _err(exc)


@hr_accruals_bp.route("/api/hr/payslips/<item_id>", methods=["GET"])
@hr_accruals_bp.route("/api/hr/payslips/<item_id>/verify", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def locked_payslip_route(item_id):
    verify_only = request.path.endswith("/verify")
    try:
        slip = get_locked_payslip(item_id)
        if verify_only:
            return jsonify({
                "success": True,
                "data": {
                    "item_id": slip["item_id"],
                    "payslip_hash": slip["payslip_hash"],
                    "computed_hash": slip["computed_hash"],
                    "integrity_valid": slip["integrity_valid"],
                },
            }), 200
        return jsonify({"success": True, "data": slip}), 200
    except Exception as exc:
        return _err(exc, status=404)
