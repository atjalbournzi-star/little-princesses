# routes/auditor_bp.py
# Wave 36 REST API: Cryptographic Audit Chain Verification & External Auditor Export Package (ROUTE_SQL=0)

from flask import Blueprint, jsonify, request, send_file
from routes.http_utils import api_error as _err
from services.pg.pg_audit_chain import verify_audit_chain_integrity
from services.pg.pg_auditor_export import build_auditor_package, build_auditor_package_zip
from services.security import require_roles, ROLE_ADMIN, ROLE_ACCOUNTANT

auditor_bp = Blueprint("auditor_bp", __name__)


@auditor_bp.route("/api/audit/chain/verify", methods=["GET"])
@auditor_bp.route("/api/auditor/chain/verify", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def verify_audit_chain_route():
    try:
        res = verify_audit_chain_integrity()
        status_code = 200 if res.get("valid") else 409
        return jsonify({"success": bool(res.get("valid")), "data": res}), status_code
    except Exception as e:
        return _err(e)


@auditor_bp.route("/api/audit/export-package", methods=["GET"])
@auditor_bp.route("/api/auditor/export-package", methods=["GET"])
@require_roles(ROLE_ADMIN, ROLE_ACCOUNTANT)
def export_auditor_package_route():
    start_d = request.args.get("start_date")
    end_d = request.args.get("end_date")
    fmt = (request.args.get("format") or "json").strip().lower()
    try:
        if fmt == "zip":
            buf, fname, _manifest = build_auditor_package_zip(start_date=start_d, end_date=end_d)
            return send_file(buf, mimetype="application/zip", as_attachment=True, download_name=fname)
        pkg = build_auditor_package(start_date=start_d, end_date=end_d)
        return jsonify({"success": True, "data": pkg}), 200
    except Exception as e:
        return _err(e)
