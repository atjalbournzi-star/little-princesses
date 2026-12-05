# erp_core/shared/http_handler_utils.py
# Shared BaseHTTPRequestHandler JSON Response Helpers for Domain Routers

import json


def send_handler_json(handler, data, status=200):
    """Writes a UTF-8 JSON response with standard CORS headers."""
    handler.send_response(status)
    handler._send_cors_headers()
    handler.send_header('Content-Type', 'application/json; charset=utf-8')
    handler.end_headers()
    handler.wfile.write(json.dumps(data, ensure_ascii=False, default=str).encode('utf-8'))


def send_handler_status_json(handler, status_code, payload):
    """Status-first signature wrapper for domain handlers using (handler, status, payload)."""
    send_handler_json(handler, payload, status=status_code)
