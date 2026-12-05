# routes/http_utils.py
# Shared HTTP Error Translation Helper for Flask Blueprints (SSOT)

from flask import jsonify
from services.security import translate_shield_error


def api_error(exc):
    """Translates any domain/security exception into a unified JSON error response."""
    code, msg = translate_shield_error(exc)
    return jsonify({"success": False, "error": msg, "message": msg}), code