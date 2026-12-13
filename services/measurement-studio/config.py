# services/measurement-studio/config.py
# Environment Configuration for Measurement Studio Satellite Microservice (Zero Hardcode)
# Architectural Standards: Strictly <= 220 lines per file

import os
from dotenv import load_dotenv

_SERVICE_ENV = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
load_dotenv(_SERVICE_ENV)
load_dotenv()


def get_database_url() -> str:
    mode = (os.environ.get('DB_MODE') or 'cloud').strip().lower()
    if mode == 'local':
        url = (os.environ.get('LOCAL_DATABASE_URL') or '').strip()
        if url:
            return url
    return (os.environ.get('STUDIO_DATABASE_URL') or os.environ.get('DATABASE_URL') or '').strip()


def get_port() -> int:
    return int(os.environ.get('STUDIO_PORT') or os.environ.get('PORT') or 5001)


def get_host() -> str:
    return (os.environ.get('STUDIO_HOST') or os.environ.get('FLASK_HOST') or '127.0.0.1').strip()


def get_jwks_url() -> str:
    return (os.environ.get('JWKS_URL') or 'http://127.0.0.1:5000/api/v1/auth/.well-known/jwks.json').strip()


def get_erp_core_url() -> str:
    return (os.environ.get('ERP_CORE_URL') or 'http://127.0.0.1:5000').rstrip('/')


def get_jwt_issuer() -> str:
    return (os.environ.get('JWT_ISSUER') or 'erp-core').strip()


def get_jwt_audience() -> str:
    return (os.environ.get('JWT_AUDIENCE') or 'erp-platform').strip()


def get_allowed_origins() -> list:
    raw = os.environ.get(
        'ALLOWED_ORIGINS',
        'http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:4173,http://localhost:4173,http://127.0.0.1:5000,http://localhost:5000',
    )
    return [o.strip() for o in raw.split(',') if o.strip()]
