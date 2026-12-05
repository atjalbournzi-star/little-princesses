# routes/http_utils.py
# Shared HTTP Response, Payload & Error Helpers for Flask Blueprints (SSOT)

from flask import jsonify, request
from services.security import translate_shield_error


def api_error(exc, extra=None):
    """Translates any domain/security exception into a unified JSON error response."""
    code, msg = translate_shield_error(exc)
    body = {"success": False, "error": msg, "message": msg}
    if extra:
        body.update(extra)
    return jsonify(body), code


def payload_with_user(extra=None):
    """Extracts JSON payload (unwrapping optional 'data') and injects active_user.id."""
    body = request.get_json(silent=True) or {}
    payload = dict(body.get("data") or body)
    active_user = getattr(request, "active_user", None) or {}
    if active_user.get("id") and not payload.get("user_id"):
        payload["user_id"] = active_user["id"]
    if extra:
        payload.update(extra)
    return payload


def run_list_route(fetcher):
    """Executes a GET list query and returns {success, data, count}."""
    try:
        rows = fetcher(request.args.to_dict())
        return jsonify({"success": True, "data": rows, "count": len(rows)}), 200
    except Exception as exc:
        return api_error(exc)


def run_action_route(handler, extra=None):
    """Executes a POST action with user-enriched payload and spreads result keys."""
    try:
        res = handler(payload_with_user(extra))
        return jsonify({"success": True, "data": res, **res}), 200
    except Exception as exc:
        return api_error(exc)


def run_report_route(fetcher, error_extra=None, spread_data=False):
    """Executes a GET financial report query with exact fallback error payloads."""
    try:
        data = fetcher(request.args.to_dict())
        body = {"success": True, "data": data, **(data if spread_data else {})}
        return jsonify(body), 200
    except Exception as exc:
        code, msg = translate_shield_error(exc)
        body = {"success": False, "error": msg, **(error_extra or {"data": {}})}
        return jsonify(body), code

def json_counted_list(fetcher):
    try:
        rows = fetcher()
        return jsonify({'success': True, 'data': rows, 'count': len(rows)}), 200
    except Exception as e:
        return api_error(e, {'data': []})

def run_status_post(handler):
    """Executes a POST handler returning {success: bool} with 200/400 status."""
    try:
        res = handler(request.get_json(silent=True) or {})
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as exc:
        return api_error(exc)
