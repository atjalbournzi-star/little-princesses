# routes/eco1a_bp.py
# Wave ECO1A REST API: ZATCA Live Onboarding Vault & KSA Cross-Border Pricing Catalog (ROUTE_SQL=0)

from flask import Blueprint, g, jsonify, request

from routes.http_utils import api_error
from services.pg.pg_audit import get_active_user_context
from services.pg.pg_ksa_pricing import (
    export_ksa_catalog,
    list_price_lists,
    upsert_price_list,
    upsert_price_list_item,
)
from services.security import ROLE_ACCOUNTANT, ROLE_ADMIN, idempotent_op, require_roles
from services.zatca.zatca_live_client import list_gateway_logs
from services.zatca.zatca_onboarding import (
    create_and_store_onboarding_csr,
    enroll_compliance_csid,
    get_tenant_zatca_status,
    promote_production_csid,
)

eco1a_bp = Blueprint("eco1a_bp", __name__)


def _active_tid() -> str:
    return str(getattr(g, "tenant_id", None) or "TENANT-01").strip()


def _actor_name() -> str:
    ctx = get_active_user_context() or {}
    return str(ctx.get("username") or ctx.get("user_id") or "system")


def _run_eco1a(fn, ok_status: int = 200, err_status: int = 400):
    try:
        return jsonify({"success": True, "data": fn()}), ok_status
    except Exception as exc:  # noqa: BLE001
        return api_error(exc, status=err_status)


@eco1a_bp.route("/api/zatca/onboarding/csr", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1a_zatca_csr")
def generate_zatca_csr_route():
    body = request.get_json(silent=True) or {}
    return _run_eco1a(lambda: create_and_store_onboarding_csr(_active_tid(), body, actor=_actor_name()), 201)


@eco1a_bp.route("/api/zatca/onboarding/ccsid", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1a_zatca_ccsid")
def enroll_zatca_ccsid_route():
    body = request.get_json(silent=True) or {}
    return _run_eco1a(
        lambda: enroll_compliance_csid(
            _active_tid(), environment=body.get("environment") or "sandbox", otp=body.get("otp") or "", actor=_actor_name()
        ),
        200,
    )


@eco1a_bp.route("/api/zatca/onboarding/pcsid", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1a_zatca_pcsid")
def promote_zatca_pcsid_route():
    body = request.get_json(silent=True) or {}
    return _run_eco1a(
        lambda: promote_production_csid(_active_tid(), environment=body.get("environment") or "sandbox", actor=_actor_name()),
        200,
    )


@eco1a_bp.route("/api/zatca/onboarding/status", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def get_zatca_onboarding_status_route():
    return _run_eco1a(lambda: get_tenant_zatca_status(_active_tid(), environment=request.args.get("environment")), 200)


@eco1a_bp.route("/api/zatca/gateway/logs", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_zatca_gateway_logs_route():
    return _run_eco1a(lambda: list_gateway_logs(_active_tid(), limit=int(request.args.get("limit") or 50)), 200)


@eco1a_bp.route("/api/pricing/lists", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_price_lists_route():
    return _run_eco1a(lambda: list_price_lists(_active_tid(), market_code=request.args.get("market_code")), 200)


@eco1a_bp.route("/api/pricing/lists", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1a_price_list_upsert")
def upsert_price_list_route():
    return _run_eco1a(lambda: upsert_price_list(_active_tid(), request.get_json(silent=True) or {}, actor=_actor_name()), 201)


@eco1a_bp.route("/api/pricing/lists/<int:price_list_id>/items", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1a_price_item_upsert")
def upsert_price_list_item_route(price_list_id: int):
    return _run_eco1a(lambda: upsert_price_list_item(_active_tid(), price_list_id, request.get_json(silent=True) or {}), 201)


@eco1a_bp.route("/api/pricing/catalog/<code>", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def export_ksa_catalog_route(code: str):
    return _run_eco1a(lambda: export_ksa_catalog(_active_tid(), code), 200, err_status=404)
