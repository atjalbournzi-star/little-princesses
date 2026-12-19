# routes/bi_bp.py
# Wave BI1 REST API: Executive Cockpit, Unit Economics, Capacity, Inventory Forecast & Anomalies (ROUTE_SQL=0)

from flask import Blueprint, Response, g, jsonify, request

from routes.http_utils import api_error
from services.pg.pg_bi_anomalies import (
    export_executive_csv,
    get_executive_cockpit_summary,
    list_anomaly_alerts,
    run_financial_anomaly_scan,
)
from services.pg.pg_bi_capacity import (
    calculate_promised_delivery_date,
    get_atelier_capacity_snapshot,
)
from services.pg.pg_bi_inventory_forecast import get_inventory_forecast_report
from services.pg.pg_bi_profitability import get_unit_economics_report
from services.security import ROLE_ACCOUNTANT, ROLE_ADMIN, require_roles

bi_bp = Blueprint("bi_bp", __name__)


def _bi_ok(loader):
    try:
        tid = str(getattr(g, "tenant_id", None) or "TENANT-01").strip()
        return jsonify({"success": True, "data": loader(tid)}), 200
    except PermissionError as exc:
        return api_error(exc, status=403)
    except Exception as exc:  # noqa: BLE001
        return api_error(exc, status=400)


@bi_bp.route("/api/v1/bi/executive-summary", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_executive_summary_route():
    return _bi_ok(lambda tid: get_executive_cockpit_summary(tid, dict(request.args)))


@bi_bp.route("/api/v1/bi/profitability", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_profitability_route():
    return _bi_ok(lambda tid: get_unit_economics_report(tid, dict(request.args)))


@bi_bp.route("/api/v1/bi/capacity", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_capacity_route():
    days = int(request.args.get("horizon_days") or 14)
    return _bi_ok(lambda tid: get_atelier_capacity_snapshot(tid, horizon_days=days))


@bi_bp.route("/api/v1/bi/capacity/promise-date", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_promise_date_route():
    body = request.get_json(silent=True) or {}
    return _bi_ok(lambda tid: calculate_promised_delivery_date(tid, body))


@bi_bp.route("/api/v1/bi/inventory-forecast", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_inventory_forecast_route():
    return _bi_ok(lambda tid: get_inventory_forecast_report(tid, dict(request.args)))


@bi_bp.route("/api/v1/bi/anomalies", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_anomalies_list_route():
    st = str(request.args.get("status") or "OPEN").strip().upper()
    return _bi_ok(lambda tid: {"alerts": list_anomaly_alerts(tid, status=st)})


@bi_bp.route("/api/v1/bi/anomalies/scan", methods=["POST"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_anomalies_scan_route():
    body = request.get_json(silent=True) or {}
    days = int(body.get("lookback_days") or 30)
    return _bi_ok(lambda tid: run_financial_anomaly_scan(tid, persist=True, lookback_days=days))


@bi_bp.route("/api/v1/bi/export.csv", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def bi_export_csv_route():
    tid = str(getattr(g, "tenant_id", None) or "TENANT-01").strip()
    section = str(request.args.get("section") or "profitability").strip().lower()
    csv_text = export_executive_csv(tid, section=section, params=dict(request.args))
    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="bi_{section}.csv"'},
    )
