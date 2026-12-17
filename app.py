# app.py
# Little Princesses ERP - Master Flask Application Bootstrapper
# Domain-Driven Micro-Modules & Flask Blueprints Architecture

import os
import sys
import io
import uuid
from decimal import Decimal
from datetime import date, datetime
import mimetypes
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException
from services.security.http_guard import enforce_api_authentication
from services.observability import init_request_observability, emit_critical_alert

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'erp_core', '.env'))
load_dotenv()

# Configure MIME types for modern React JSX in browser
mimetypes.add_type('application/javascript', '.jsx')
mimetypes.add_type('application/javascript', '.js')

# Configure UTF-8 encoding for Arabic console output
if sys.stdout and hasattr(sys.stdout, 'buffer'):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 1. Custom JSON Provider — Zero-Float Wire Contract (Decimal -> exact string)
class ERPJSONProvider(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, Decimal):
            return str(o)
        if isinstance(o, (date, datetime)):
            return str(o)
        if isinstance(o, uuid.UUID):
            return str(o)
        return super().default(o)


# 2. Application Factory & Bootstrap
def create_app():
    from services.observability.startup_validator import enforce_startup_config
    enforce_startup_config()
    root_dir = os.path.abspath(os.path.dirname(__file__))
    flask_app = Flask(__name__, static_folder=None)
    flask_app.json = ERPJSONProvider(flask_app)
    flask_app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5 MB

    raw_origins = os.environ.get(
        'ALLOWED_ORIGINS',
        'http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173,http://127.0.0.1:5000,http://localhost:5000'
    )
    allowed_origins = [o.strip() for o in raw_origins.split(',') if o.strip()]
    CORS(
        flask_app,
        resources={r"/*": {"origins": allowed_origins}},
        supports_credentials=True,
        allow_headers=[
            "Content-Type", "Authorization", "X-Tenant-ID",
            "X-Request-ID", "X-Correlation-ID", "X-User-Id", "X-User-Role", "Idempotency-Key",
        ],
        expose_headers=["X-Request-ID", "X-Correlation-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset", "Retry-After"],
    )

    # Register Domain Blueprints & Unified /api/v1/{domain}/... Router
    from routes import register_blueprints
    from erp_core.api.v1_router import register_v1_api
    register_blueprints(flask_app)
    register_v1_api(flask_app)

    # 2b. Structured Logging, Request Tracing & Zero-Trust Auth Guard
    init_request_observability(flask_app)
    from services.observability import register_readiness_probe
    from services.sync import sync_readiness_probe
    register_readiness_probe('sync_outbox', sync_readiness_probe)
    flask_app.before_request(enforce_api_authentication)
    from services.security.distributed_rate_limit import init_distributed_rate_limiter
    init_distributed_rate_limiter(flask_app)

    # 3. HTTP Compression (Gzip), Security & Cache-Control Headers
    from services.security.http_compression import init_http_compression
    init_http_compression(flask_app)

    @flask_app.after_request
    def set_custom_headers(response):
        from flask import g
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
        response.headers['Content-Security-Policy'] = "default-src 'none'; frame-ancestors 'none'"
        if getattr(g, 'correlation_id', None):
            response.headers['X-Correlation-ID'] = g.correlation_id
        response.headers.pop('X-Powered-By', None)
        return response

    # 4. Pure API Server Root & Fallback Routes (Frontend decoupled to apps/web-erp)
    @flask_app.route('/favicon.ico')
    def favicon():
        return '', 204

    @flask_app.route('/', methods=['GET'])
    def api_root():
        return jsonify({
            'success': True,
            'service': 'Little Princesses ERP API',
            'mode': 'pure-api',
            'version': '2.0.0',
            'health': '/api/v1/health',
            'ready': '/api/v1/ready',
            'openapi': '/api/v1/openapi.json',
        }), 200

    @flask_app.route('/api/<path:path>', methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'])
    def api_fallback(path):
        return jsonify({'success': False, 'error': f'API endpoint not found: /api/{path}', 'message': f'نقطة النهاية غير موجودة: /api/{path}'}), 404

    # 5. Global Error Handlers & Shield Translator
    from services.security import register_shield_error_handlers, translate_shield_error
    register_shield_error_handlers(flask_app)

    @flask_app.errorhandler(HTTPException)
    def handle_http_exception(e):
        code = getattr(e, 'code', 500) or 500
        desc = getattr(e, 'description', str(e))
        return jsonify({'success': False, 'error': desc, 'message': desc, 'status': code}), code

    @flask_app.errorhandler(413)
    def handle_payload_too_large(e):
        msg = 'حجم الملف أو الطلب يتجاوز الحد الأقصى المسموح به'
        return jsonify({'success': False, 'error': msg, 'message': msg}), 413

    @flask_app.errorhandler(404)
    def handle_not_found(e):
        return jsonify({'success': False, 'error': f'Endpoint not found: {request.path}', 'message': f'نقطة النهاية غير موجودة: {request.path}'}), 404

    @flask_app.errorhandler(500)
    def handle_server_error(e):
        from flask import g
        orig_err = getattr(e, 'original_exception', e)
        trace_id = getattr(g, 'request_id', None) or getattr(g, 'correlation_id', None)
        flask_app.logger.exception("Internal server error: %s", orig_err)
        code, ar_msg = translate_shield_error(orig_err)
        if code != 500:
            return jsonify({'success': False, 'error': ar_msg, 'message': ar_msg, 'trace_id': trace_id}), code
        emit_critical_alert(
            'UNHANDLED_HTTP_500', f"{request.method} {request.path} failed ({type(orig_err).__name__})",
            fingerprint=f"500:{request.path}:{type(orig_err).__name__}",
            details={'method': request.method, 'path': request.path, 'error_type': type(orig_err).__name__},
        )
        return jsonify({'success': False, 'error': 'حدث خطأ داخلي في الخادم', 'message': 'حدث خطأ داخلي في الخادم', 'trace_id': trace_id}), 500

    @flask_app.errorhandler(Exception)
    def handle_unhandled_exception(e):
        from flask import g
        trace_id = getattr(g, 'request_id', None) or getattr(g, 'correlation_id', None)
        flask_app.logger.exception("Unhandled exception: %s", e)
        code, ar_msg = translate_shield_error(e)
        if code >= 500:
            emit_critical_alert(
                'UNHANDLED_EXCEPTION', f"{request.method} {request.path} failed ({type(e).__name__})",
                fingerprint=f"exc:{request.path}:{type(e).__name__}",
                details={'method': request.method, 'path': request.path, 'error_type': type(e).__name__},
            )
        return jsonify({'success': False, 'error': ar_msg, 'message': ar_msg, 'trace_id': trace_id}), code

    return flask_app


app = create_app()


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('FLASK_HOST', '127.0.0.1')
    print(f"👑 Little Princesses ERP Flask Server running at http://{host}:{port} (No Runtime DDL — use scripts/run_migrations.py)")
    app.run(host=host, port=port, debug=False)
