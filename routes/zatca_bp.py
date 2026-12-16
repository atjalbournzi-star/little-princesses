# routes/zatca_bp.py
# Wave 40 (ZATCA3) REST API: Phase 2 UBL 2.1 XML Signing, PIH/ICV Chain Verification & Retry (ROUTE_SQL=0)

from flask import Blueprint, jsonify, request
from routes.http_utils import api_error as _err
from services.pg.pg_audit import get_active_user_context
from services.pg.pg_zatca_phase2 import (
    get_zatca_chain_record,
    issue_zatca_phase2_invoice,
    list_zatca_chain_records,
    retry_pending_zatca_invoices,
    verify_zatca_chain_integrity,
)
from services.security import idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT

zatca_bp = Blueprint("zatca_bp", __name__)


def _exec_zatca(fn, ok_status=200, err_status=400, include_count=False):
    try:
        res = fn()
        body = {"success": True, "data": res}
        if include_count:
            body["count"] = len(res)
        return jsonify(body), ok_status
    except Exception as exc:
        return _err(exc, status=err_status)


@zatca_bp.route("/api/zatca/phase2/issue", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("zatca_phase2_issue")
def issue_zatca_phase2_route():
    return _exec_zatca(lambda: issue_zatca_phase2_invoice(request.get_json(silent=True) or {}, actor=get_active_user_context()), 201)


@zatca_bp.route("/api/zatca/phase2/chain/verify", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def verify_zatca_chain_route():
    def _run():
        res = verify_zatca_chain_integrity(verify_xml_crypto=True)
        return jsonify({"success": bool(res.get("valid")), "data": res}), (200 if res.get("valid") else 409)
    try:
        return _run()
    except Exception as exc:
        return _err(exc)


@zatca_bp.route("/api/zatca/phase2/retry-pending", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("zatca_phase2_retry")
def retry_pending_zatca_route():
    lim = int((request.get_json(silent=True) or {}).get("limit") or 20)
    return _exec_zatca(lambda: retry_pending_zatca_invoices(limit=lim), 200)


@zatca_bp.route("/api/zatca/phase2/invoices", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_zatca_phase2_route():
    return _exec_zatca(lambda: list_zatca_chain_records(dict(request.args)), 200, include_count=True)


@zatca_bp.route("/api/zatca/phase2/invoices/<ref>", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def get_zatca_phase2_route(ref):
    return _exec_zatca(lambda: get_zatca_chain_record(ref), 200, err_status=404)
