# services/marketing-growth/app.py
# Standalone Flask Application for Marketing & Growth Satellite Microservice (Port 5002)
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

from config import get_allowed_origins, get_host, get_port, is_async_worker_enabled
from nlp_worker import start_async_worker
from routes_marketing import marketing_bp
from routes_marketing_ai import marketing_ai_bp
from routes_internal import marketing_internal_bp
from routes_social import social_bp


class MarketingJSONProvider(DefaultJSONProvider):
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
    flask_app.json = MarketingJSONProvider(flask_app)
    flask_app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024

    CORS(
        flask_app,
        resources={r"/*": {"origins": get_allowed_origins()}},
        supports_credentials=True,
        allow_headers=[
            'Content-Type', 'Authorization', 'X-Tenant-ID', 'X-Correlation-ID',
            'X-User-Id', 'X-User-Role', 'Idempotency-Key',
            'X-Hub-Signature-256', 'X-Webhook-Signature',
        ],
    )

    flask_app.register_blueprint(marketing_bp)
    flask_app.register_blueprint(marketing_ai_bp)
    flask_app.register_blueprint(marketing_internal_bp)
    flask_app.register_blueprint(social_bp)

    if is_async_worker_enabled():
        start_async_worker()

    @flask_app.after_request
    def _headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        if getattr(g, 'correlation_id', None):
            response.headers['X-Correlation-ID'] = g.correlation_id
        return response

    @flask_app.route('/', methods=['GET'])
    def root():
        return jsonify({'service': 'marketing-growth', 'status': 'ok', 'health': '/api/v1/marketing/health'}), 200

    return flask_app


app = create_app()

if __name__ == '__main__':
    app.run(host=get_host(), port=get_port(), debug=False)
