# routes/mfg_bom_bp.py
# Wave 35 REST API: Standard BOM Management, Scrap/Variance Posting & Yield Report (ROUTE_SQL=0)

from flask import Blueprint, g, jsonify, request
from routes.http_utils import api_error as _err, run_report_route
from services.pg.pg_mfg_bom_queries import (
    upsert_product_bom_item, get_product_bom_items, delete_product_bom_item,
)
from services.pg.pg_mfg_bom_variance import (
    record_scrap_and_post_variance, get_production_variance_report,
)
from services.security import (
    idempotent_op, require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER,
)

mfg_bom_bp = Blueprint("mfg_bom_bp", __name__)


def _actor_name():
    u = getattr(g, "current_user", None) or getattr(g, "user", None) or {}
    return (u.get("username") or u.get("id")) if isinstance(u, dict) else None


def _post_with_id(fn, id_key, id_val):
    payload = request.get_json(silent=True) or {}
    if id_val and id_key not in payload:
        payload[id_key] = id_val
    try:
        return jsonify({"success": True, "data": fn(payload, actor=_actor_name())}), 201
    except Exception as e:
        return _err(e)


@mfg_bom_bp.route("/api/mfg/bom", methods=["GET"])
@mfg_bom_bp.route("/api/products/<product_id>/bom", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
def list_product_bom_route(product_id=None):
    args = request.args.to_dict()
    if product_id:
        args["product_id"] = product_id
    try:
        items = get_product_bom_items(args)
        return jsonify({"success": True, "data": items, "count": len(items)}), 200
    except Exception as e:
        return _err(e, {"data": []})


@mfg_bom_bp.route("/api/mfg/bom", methods=["POST", "PUT"])
@mfg_bom_bp.route("/api/products/<product_id>/bom", methods=["POST", "PUT"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
@idempotent_op("mfg_bom_upsert")
def save_product_bom_route(product_id=None):
    return _post_with_id(upsert_product_bom_item, "product_id", product_id)


@mfg_bom_bp.route("/api/mfg/bom/<bom_id>", methods=["DELETE"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
@idempotent_op("mfg_bom_delete")
def remove_product_bom_route(bom_id):
    try:
        return jsonify({"success": True, "data": delete_product_bom_item(bom_id, actor=_actor_name())}), 200
    except Exception as e:
        return _err(e, status=404)


@mfg_bom_bp.route("/api/mfg/scrap-variance", methods=["POST"])
@mfg_bom_bp.route("/api/mfg/production-orders/<po_id>/scrap-variance", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
@idempotent_op("mfg_scrap_variance")
def post_scrap_variance_route(po_id=None):
    return _post_with_id(record_scrap_and_post_variance, "production_order_id", po_id)


@mfg_bom_bp.route("/api/mfg/variance-report", methods=["GET"])
@mfg_bom_bp.route("/api/reports/mfg-variance", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT, ROLE_WORKSHOP_MANAGER)
def variance_yield_report_route():
    return run_report_route(get_production_variance_report, {"data": {"rows": [], "count": 0}})
