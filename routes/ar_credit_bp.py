# routes/ar_credit_bp.py
# Wave 34 REST API: AR/AP Aging Reports, Credit Limits & Multi-Invoice Payment Allocations (ROUTE_SQL=0)

from flask import Blueprint, g, jsonify, request
from routes.http_utils import api_error as _err, run_report_route
from services.pg.pg_aging_reports import get_ar_aging_report_pg, get_ap_aging_report_pg
from services.pg.pg_credit_guard import update_party_credit_settings
from services.pg.pg_payment_allocations import allocate_payment, list_payment_allocations
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT

ar_credit_bp = Blueprint("ar_credit_bp", __name__)


def _current_actor():
    u = getattr(g, "current_user", None) or getattr(g, "user", None) or {}
    return (u.get("username") or u.get("id")) if isinstance(u, dict) else None


def _update_credit_response(party_type, party_id):
    body = request.get_json(silent=True) or {}
    try:
        res = update_party_credit_settings(party_type, party_id, body, actor=_current_actor())
        return jsonify({"success": True, "data": res}), 200
    except Exception as e:
        return _err(e)


@ar_credit_bp.route("/api/reports/aging/ar", methods=["GET"])
@ar_credit_bp.route("/api/aging/ar", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def ar_aging_report_route():
    return run_report_route(get_ar_aging_report_pg, {"data": {"rows": [], "is_reconciled": True}})


@ar_credit_bp.route("/api/reports/aging/ap", methods=["GET"])
@ar_credit_bp.route("/api/aging/ap", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def ap_aging_report_route():
    return run_report_route(get_ap_aging_report_pg, {"data": {"rows": [], "is_reconciled": True}})


@ar_credit_bp.route("/api/customers/<customer_id>/credit-limit", methods=["PUT", "PATCH"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("customer_credit_limit")
def set_customer_credit_limit_route(customer_id):
    return _update_credit_response("customer", customer_id)


@ar_credit_bp.route("/api/suppliers/<supplier_id>/credit-limit", methods=["PUT", "PATCH"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("supplier_credit_limit")
def set_supplier_credit_limit_route(supplier_id):
    return _update_credit_response("supplier", supplier_id)


@ar_credit_bp.route("/api/payments/allocate", methods=["POST"])
@ar_credit_bp.route("/api/payment-allocations", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("payment_allocate")
def allocate_payment_route():
    body = request.get_json(silent=True) or {}
    try:
        res = allocate_payment(body, actor=_current_actor())
        return jsonify({"success": True, "data": res}), 201
    except Exception as e:
        return _err(e)


@ar_credit_bp.route("/api/payment-allocations", methods=["GET"])
@ar_credit_bp.route("/api/payments/<payment_id>/allocations", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_payment_allocations_route(payment_id=None):
    params = {"payment_id": payment_id} if payment_id else request.args.to_dict()
    try:
        rows = list_payment_allocations(params)
        return jsonify({"success": True, "data": rows, "count": len(rows)}), 200
    except Exception as e:
        return _err(e, {"data": []})
