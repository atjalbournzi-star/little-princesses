# routes/budgets_bp.py
# Wave 37 (BUD1) REST API: Budgets, Transfers & Budget-vs-Actual Variance (ROUTE_SQL=0)

from flask import Blueprint, g, jsonify, request
from routes.http_utils import api_error as _err, run_report_route
from services.pg.pg_budget_queries import list_budgets, get_budget_detail, get_budget_vs_actual_report
from services.pg.pg_budget_engine import (
    create_budget, upsert_budget_lines, activate_budget,
    update_budget_control_mode, transfer_budget_allocation,
)
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT

budgets_bp = Blueprint("budgets_bp", __name__)


def _exec_budget_write(fn, budget_id=None, code=200):
    body = dict(request.get_json(silent=True) or {})
    if budget_id:
        body.setdefault("budget_id", budget_id)
    usr = getattr(g, "current_user", None) or getattr(g, "user", None)
    actor = (usr.get("username") or usr.get("id")) if isinstance(usr, dict) else None
    try:
        return jsonify({"success": True, "data": fn(body, actor=actor)}), code
    except Exception as exc:
        return _err(exc)


@budgets_bp.route("/api/budgets", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_budgets_route():
    return run_report_route(list_budgets, {"data": []})


@budgets_bp.route("/api/budgets", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("budget_create")
def create_budget_route():
    return _exec_budget_write(create_budget, code=201)


@budgets_bp.route("/api/budgets/<budget_id>", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def get_budget_detail_route(budget_id):
    try:
        return jsonify({"success": True, "data": get_budget_detail(budget_id)}), 200
    except Exception as exc:
        return _err(exc, status=404)


@budgets_bp.route("/api/budgets/<budget_id>/lines", methods=["POST", "PUT"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("budget_lines_upsert")
def upsert_budget_lines_route(budget_id):
    return _exec_budget_write(upsert_budget_lines, budget_id=budget_id)


@budgets_bp.route("/api/budgets/<budget_id>/activate", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("budget_activate")
def activate_budget_route(budget_id):
    return _exec_budget_write(activate_budget, budget_id=budget_id)


@budgets_bp.route("/api/budgets/<budget_id>/control-mode", methods=["PATCH", "PUT"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("budget_control_mode")
def update_budget_control_mode_route(budget_id):
    return _exec_budget_write(update_budget_control_mode, budget_id=budget_id)


@budgets_bp.route("/api/budgets/<budget_id>/transfers", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("budget_transfer")
def transfer_budget_route(budget_id):
    return _exec_budget_write(transfer_budget_allocation, budget_id=budget_id, code=201)


@budgets_bp.route("/api/budgets/<budget_id>/variance", methods=["GET"])
@budgets_bp.route("/api/reports/budget-vs-actual", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def budget_vs_actual_route(budget_id=None):
    params = request.args.to_dict()
    if budget_id:
        params["budget_id"] = budget_id
    try:
        return jsonify({"success": True, "data": get_budget_vs_actual_report(params)}), 200
    except Exception as exc:
        return _err(exc, {"data": {"rows": []}})
