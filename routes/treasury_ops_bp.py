# routes/treasury_ops_bp.py
# Cheques Lifecycle & Bank Reconciliation REST API Blueprint (Strict RBAC & Idempotency)

from flask import Blueprint
from services.pg.pg_cheques import (
    receive_cheque_atomic, deposit_cheque_atomic, clear_cheque_atomic, bounce_cheque_atomic,
)
from services.pg.pg_bank_reconciliation import (
    import_bank_statement_atomic, reconcile_bank_statement_atomic,
)
from services.pg.pg_treasury_queries import get_cheques_pg, get_bank_reconciliations_pg
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT
from routes.http_utils import run_list_route, run_action_route

treasury_ops_bp = Blueprint("treasury_ops_bp", __name__)


@treasury_ops_bp.route("/api/cheques", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_cheques():
    return run_list_route(get_cheques_pg)


@treasury_ops_bp.route("/api/cheques", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_receive")
def receive_cheque_route():
    return run_action_route(receive_cheque_atomic)


@treasury_ops_bp.route("/api/cheques/<path:cheque_id>/deposit", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_deposit")
def deposit_cheque_route(cheque_id):
    return run_action_route(deposit_cheque_atomic, {"cheque_id": cheque_id})


@treasury_ops_bp.route("/api/cheques/<path:cheque_id>/clear", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_clear")
def clear_cheque_route(cheque_id):
    return run_action_route(clear_cheque_atomic, {"cheque_id": cheque_id})


@treasury_ops_bp.route("/api/cheques/<path:cheque_id>/bounce", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_bounce")
def bounce_cheque_route(cheque_id):
    return run_action_route(bounce_cheque_atomic, {"cheque_id": cheque_id})


@treasury_ops_bp.route("/api/bank-reconciliations", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_bank_reconciliations():
    return run_list_route(get_bank_reconciliations_pg)


@treasury_ops_bp.route("/api/bank-reconciliations/import", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("bank_recon_import")
def import_bank_statement_route():
    return run_action_route(import_bank_statement_atomic)


@treasury_ops_bp.route("/api/bank-reconciliations/<path:recon_id>/reconcile", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("bank_recon_run")
def reconcile_bank_statement_route(recon_id):
    return run_action_route(reconcile_bank_statement_atomic, {"reconciliation_id": recon_id})
