# services/measurement-studio/app.py
# Standalone Flask Application for Measurement Studio Satellite Microservice (Port 5001)
# Architectural Standards: Strictly <= 220 lines per file

import os
import sys
import uuid
from datetime import date, datetime
from decimal import Decimal
from flask import Flask, g, jsonify
from flask.json.provider import DefaultJSONProvider
from flask_cors import CORS

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from config import get_allowed_origins, get_host, get_port
from routes import studio_bp


class StudioJSONProvider(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, Decimal):
            return str(o)
        if isinstance(o, (date, datetime)):
            return str(o)
        if isinstance(o, uuid.UUID):
            return str(o)
        return super().default(o)


def create_app() -> Flask:
    flask_app = Flask(__name__)
    flask_app.json = StudioJSONProvider(flask_app)
    flask_app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10 MB for A4 photos

    CORS(
        flask_app,
        resources={r"/*": {"origins": get_allowed_origins()}},
        supports_credentials=True,
        allow_headers=[
            'Content-Type', 'Authorization', 'X-Tenant-ID',
            'X-Correlation-ID', 'X-User-Id', 'X-User-Role', 'Idempotency-Key',
        ],
    )

    flask_app.register_blueprint(studio_bp)

    @flask_app.after_request
    def _headers(response):
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Content-Security-Policy'] = "default-src 'none'; frame-ancestors 'none'"
        response.headers.pop('X-Powered-By', None)
        if getattr(g, 'correlation_id', None):
            response.headers['X-Correlation-ID'] = g.correlation_id
        return response

    @flask_app.errorhandler(413)
    def _too_large(_e):
        return jsonify({'success': False, 'error': 'حجم الملف يتجاوز الحد المسموح (10MB)'}), 413

    @flask_app.errorhandler(500)
    def _internal(_e):
        return jsonify({'success': False, 'error': 'حدث خطأ داخلي في خدمة استوديو المقاسات'}), 500

    @flask_app.route('/', methods=['GET'])
    def root():
        return jsonify({'service': 'measurement-studio', 'status': 'ok', 'health': '/api/v1/studio/health'}), 200

    return flask_app


app = create_app()

if __name__ == '__main__':
    app.run(host=get_host(), port=get_port(), debug=False)
