# routes/intercompany_bp.py
# Wave 42 (IC1): Multi-Branch, Intercompany Transfers & Financial Consolidation REST API
# Architectural Standards: Strictly <= 220 lines, ROUTE_SQL=0, RBAC Protected

from flask import Blueprint, g, jsonify, request
from routes.http_utils import api_error as _err, run_report_route
from services.pg.pg_intercompany import (
    create_branch,
    list_branches,
    list_intercompany_transfers,
    post_intercompany_transfer,
    reverse_intercompany_transfer,
)
from services.pg.pg_consolidation_reports import (
    get_branch_or_consolidated_balance_sheet,
    get_branch_or_consolidated_income_statement,
    get_branch_or_consolidated_trial_balance,
    get_consolidation_package,
)
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT

intercompany_bp = Blueprint("intercompany_bp", __name__)


def _actor():
    u = getattr(g, "current_user", None) or getattr(g, "user", None) or {}
    return u.get("username") or u.get("id") if isinstance(u, dict) else None


def _run_post(fn, status=201):
    try:
        res = fn(request.get_json(silent=True) or {}, created_by=_actor())
        return jsonify({"success": True, "data": res}), status
    except Exception as e:
        return _err(e)


@intercompany_bp.route("/api/branches", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_branches_route():
    return run_report_route(list_branches, {"data": []})


@intercompany_bp.route("/api/branches", methods=["POST"])
@require_roles(ROLE_ADMIN)
@idempotent_op("branch_create")
def create_branch_route():
    return _run_post(create_branch, 201)


@intercompany_bp.route("/api/intercompany/transfers", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_ic_transfers_route():
    return run_report_route(list_intercompany_transfers, {"data": []})


@intercompany_bp.route("/api/intercompany/transfers", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("intercompany_transfer_post")
def post_ic_transfer_route():
    return _run_post(post_intercompany_transfer, 201)


@intercompany_bp.route("/api/intercompany/transfers/<transfer_id>/reverse", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("intercompany_transfer_reverse")
def reverse_ic_transfer_route(transfer_id):
    try:
        body = request.get_json(silent=True) or {}
        res = reverse_intercompany_transfer(transfer_id, reason=body.get("reason") or "", created_by=_actor())
        return jsonify({"success": True, "data": res}), 200
    except Exception as e:
        return _err(e)


@intercompany_bp.route("/api/consolidation/trial-balance", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def consolidation_tb_route():
    return run_report_route(get_branch_or_consolidated_trial_balance)


@intercompany_bp.route("/api/consolidation/income-statement", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def consolidation_is_route():
    return run_report_route(get_branch_or_consolidated_income_statement)


@intercompany_bp.route("/api/consolidation/balance-sheet", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def consolidation_bs_route():
    return run_report_route(get_branch_or_consolidated_balance_sheet)


@intercompany_bp.route("/api/consolidation/package", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def consolidation_pkg_route():
    return run_report_route(get_consolidation_package)
