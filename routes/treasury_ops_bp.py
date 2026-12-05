# routes/treasury_ops_bp.py
# Cheques Lifecycle & Bank Reconciliation REST API Blueprint (Strict RBAC & Idempotency)

from flask import Blueprint, request, jsonify
from services.pg.pg_cheques import (
    receive_cheque_atomic, deposit_cheque_atomic, clear_cheque_atomic, bounce_cheque_atomic,
)
from services.pg.pg_bank_reconciliation import (
    import_bank_statement_atomic, reconcile_bank_statement_atomic,
)
from services.pg.pg_treasury_queries import get_cheques_pg, get_bank_reconciliations_pg
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT, translate_shield_error

treasury_ops_bp = Blueprint("treasury_ops_bp", __name__)


def _err(exc):
    code, msg = translate_shield_error(exc)
    return jsonify({"success": False, "error": msg, "message": msg}), code


def _payload_with_user(extra=None):
    body = request.get_json(silent=True) or {}
    payload = dict(body.get("data") or body)
    active_user = getattr(request, "active_user", None) or {}
    if active_user.get("id") and not payload.get("user_id"):
        payload["user_id"] = active_user["id"]
    if extra:
        payload.update(extra)
    return payload


@treasury_ops_bp.route("/api/cheques", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_cheques():
    try:
        rows = get_cheques_pg(request.args.to_dict())
        return jsonify({"success": True, "data": rows, "count": len(rows)}), 200
    except Exception as e:
        return _err(e)


@treasury_ops_bp.route("/api/cheques", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_receive")
def receive_cheque_route():
    try:
        res = receive_cheque_atomic(_payload_with_user())
        return jsonify({"success": True, "data": res, **res}), 200
    except Exception as e:
        return _err(e)


@treasury_ops_bp.route("/api/cheques/<path:cheque_id>/deposit", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_deposit")
def deposit_cheque_route(cheque_id):
    try:
        res = deposit_cheque_atomic(_payload_with_user({"cheque_id": cheque_id}))
        return jsonify({"success": True, "data": res, **res}), 200
    except Exception as e:
        return _err(e)


@treasury_ops_bp.route("/api/cheques/<path:cheque_id>/clear", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_clear")
def clear_cheque_route(cheque_id):
    try:
        res = clear_cheque_atomic(_payload_with_user({"cheque_id": cheque_id}))
        return jsonify({"success": True, "data": res, **res}), 200
    except Exception as e:
        return _err(e)


@treasury_ops_bp.route("/api/cheques/<path:cheque_id>/bounce", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("cheque_bounce")
def bounce_cheque_route(cheque_id):
    try:
        res = bounce_cheque_atomic(_payload_with_user({"cheque_id": cheque_id}))
        return jsonify({"success": True, "data": res, **res}), 200
    except Exception as e:
        return _err(e)


@treasury_ops_bp.route("/api/bank-reconciliations", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_bank_reconciliations():
    try:
        rows = get_bank_reconciliations_pg(request.args.to_dict())
        return jsonify({"success": True, "data": rows, "count": len(rows)}), 200
    except Exception as e:
        return _err(e)


@treasury_ops_bp.route("/api/bank-reconciliations/import", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("bank_recon_import")
def import_bank_statement_route():
    try:
        res = import_bank_statement_atomic(_payload_with_user())
        return jsonify({"success": True, "data": res, **res}), 200
    except Exception as e:
        return _err(e)


@treasury_ops_bp.route("/api/bank-reconciliations/<path:recon_id>/reconcile", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("bank_recon_run")
def reconcile_bank_statement_route(recon_id):
    try:
        res = reconcile_bank_statement_atomic(_payload_with_user({"reconciliation_id": recon_id}))
        return jsonify({"success": True, "data": res, **res}), 200
    except Exception as e:
        return _err(e)