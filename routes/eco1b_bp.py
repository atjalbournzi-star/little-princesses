# routes/eco1b_bp.py
# Wave ECO1B REST API: Shipping Carriers, COD/RTO Webhooks, Zero-Leak Tracking Portal & CAPI (ROUTE_SQL=0)

from flask import Blueprint, g, jsonify, request

from routes.http_utils import api_error
from services.pg.pg_audit import get_active_user_context
from services.pg.pg_customer_portal import (
    issue_tracking_token,
    resolve_public_tracking,
    revoke_tracking_tokens,
)
from services.pg.pg_shipping_cod import (
    create_shipment,
    list_cod_settlement_batches,
    list_shipments,
    list_shipping_carriers,
    upsert_shipping_carrier,
)
from services.pg.pg_shipping_cod_accounting import settle_cod_batch
from services.pg.pg_shipping_webhook import process_carrier_webhook
from services.security import ROLE_ACCOUNTANT, ROLE_ADMIN, idempotent_op, require_roles
from services.security.distributed_rate_limit import get_trusted_client_ip

eco1b_bp = Blueprint("eco1b_bp", __name__)


def _ctx_tid_actor() -> tuple[str, str]:
    tid = str(getattr(g, "tenant_id", None) or "TENANT-01").strip()
    ctx = get_active_user_context() or {}
    actor = str(ctx.get("username") or ctx.get("user_id") or "system")
    return tid, actor


def _json_reply(fn, status_ok: int = 200):
    try:
        return jsonify({"success": True, "data": fn()}), status_ok
    except PermissionError as exc:
        return api_error(exc, status=403)
    except LookupError as exc:
        return api_error(exc, status=404)
    except RuntimeError as exc:
        code = 429 if str(exc) == "RATE_LIMITED" else 400
        return api_error(exc, status=code)
    except Exception as exc:  # noqa: BLE001
        return api_error(exc, status=400)


@eco1b_bp.route("/api/shipping/carriers", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1b_carrier_upsert")
def upsert_shipping_carrier_route():
    tid, _ = _ctx_tid_actor()
    return _json_reply(lambda: upsert_shipping_carrier(tid, request.get_json(silent=True) or {}), 201)


@eco1b_bp.route("/api/shipping/shipments", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1b_shipment_create")
def create_shipment_route():
    tid, actor = _ctx_tid_actor()
    return _json_reply(lambda: create_shipment(tid, request.get_json(silent=True) or {}, actor=actor), 201)


@eco1b_bp.route("/api/shipping/cod-batches/settle", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1b_cod_batch_settle")
def settle_cod_batch_route():
    tid, actor = _ctx_tid_actor()
    return _json_reply(lambda: settle_cod_batch(tid, request.get_json(silent=True) or {}, actor=actor), 201)


@eco1b_bp.route("/api/webhooks/shipping/<carrier_code>", methods=["POST"])
def carrier_webhook_route(carrier_code: str):
    raw_body = request.get_data(cache=True) or b""
    sig = request.headers.get("X-Carrier-Signature") or request.headers.get("X-Hub-Signature-256") or ""
    tid = str(request.headers.get("X-Tenant-Id") or getattr(g, "tenant_id", None) or "TENANT-01").strip()
    body = request.get_json(silent=True) or {}
    return _json_reply(lambda: process_carrier_webhook(tid, carrier_code, raw_body, sig, body), 200)


@eco1b_bp.route("/api/portal/tokens", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
@idempotent_op("eco1b_portal_token_issue")
def issue_portal_token_route():
    tid, actor = _ctx_tid_actor()
    body = request.get_json(silent=True) or {}
    return _json_reply(
        lambda: issue_tracking_token(tid, str(body.get("order_id") or ""), ttl_days=int(body.get("ttl_days") or 30), actor=actor),
        201,
    )


@eco1b_bp.route("/api/portal/tokens/<order_id>/revoke", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def revoke_portal_tokens_route(order_id: str):
    tid, _ = _ctx_tid_actor()
    return _json_reply(lambda: {"revoked_count": revoke_tracking_tokens(tid, order_id)}, 200)


@eco1b_bp.route("/api/public/track/<token>", methods=["GET"])
def public_track_order_route(token: str):
    ip = get_trusted_client_ip(request)
    return _json_reply(lambda: resolve_public_tracking(token, client_ip=ip, enforce_rate_limit=True), 200)


@eco1b_bp.route("/api/shipping/carriers", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_shipping_carriers_route():
    tid, _ = _ctx_tid_actor()
    return _json_reply(lambda: list_shipping_carriers(tid), 200)


@eco1b_bp.route("/api/shipping/shipments", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_shipments_route():
    tid, _ = _ctx_tid_actor()
    cid = request.args.get("carrier_id")
    return _json_reply(
        lambda: list_shipments(
            tid,
            status=request.args.get("status"),
            carrier_id=int(cid) if cid and cid.isdigit() else None,
            order_id=request.args.get("order_id"),
            limit=int(request.args.get("limit") or 100),
        ),
        200,
    )


@eco1b_bp.route("/api/shipping/cod-batches", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def list_cod_batches_route():
    tid, _ = _ctx_tid_actor()
    return _json_reply(lambda: list_cod_settlement_batches(tid, limit=int(request.args.get("limit") or 50)), 200)
