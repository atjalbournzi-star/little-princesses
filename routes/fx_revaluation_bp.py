# routes/fx_revaluation_bp.py
# IAS 21 Unrealized FX Revaluation REST API Blueprint (Admin/Accountant Only, ROUTE_SQL=0)
# Architectural Standards: Strictly <= 220 lines per file

from flask import Blueprint, request
from services.pg.pg_fx_revaluation import (
    preview_fx_revaluation,
    execute_fx_revaluation_atomic,
    list_fx_revaluation_runs,
)
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT
from routes.http_utils import run_list_route, run_action_route, run_report_route

fx_revaluation_bp = Blueprint("fx_revaluation_bp", __name__)


@fx_revaluation_bp.route("/api/accounting/fx-revaluation/runs", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def get_fx_revaluation_runs_route():
    return run_list_route(list_fx_revaluation_runs)


@fx_revaluation_bp.route("/api/accounting/fx-revaluation/preview", methods=["GET", "POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def preview_fx_revaluation_route():
    if request.method == "POST":
        return run_action_route(preview_fx_revaluation)
    return run_report_route(preview_fx_revaluation, spread_data=True)


@fx_revaluation_bp.route("/api/accounting/fx-revaluation/execute", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("fx_revaluation_execute")
def execute_fx_revaluation_route():
    return run_action_route(execute_fx_revaluation_atomic)
