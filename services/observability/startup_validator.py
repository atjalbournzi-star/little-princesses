# services/observability/startup_validator.py
# Strict Production & Staging Startup Configuration Validator (Fail-Closed in Production)
# Architectural Standards: Strictly <= 220 lines per file

import ipaddress
import os
from urllib.parse import parse_qs, urlparse

_TRUTHY = {'1', 'true', 'yes', 'on'}
_SECURE_SSLMODES = {'require', 'verify-ca', 'verify-full'}
_WEAK_TOKENS = (
    'changeme', 'change_me', 'replace_me', 'your_password', 'your_secret',
    'dev-secret', 'dev_secret', 'test-secret', 'test_secret', 'default',
    'example', 'placeholder', 'secret123', 'password123', 'little-princesses-dev',
    'set_in_vault', 'min_32_chars',
)
def _is_local_host(host: str) -> bool:
    if host in ('localhost', 'localhost.localdomain'):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or ip.is_unspecified
    except ValueError:
        return False


def resolve_runtime_env(env: dict = None, environment: str = None) -> str:
    src = os.environ if env is None else env
    raw = environment or src.get('APP_ENV') or src.get('FLASK_ENV') or 'development'
    norm = str(raw).strip().lower()
    if norm in ('prod', 'production'):
        return 'production'
    if norm in ('stage', 'staging', 'preprod'):
        return 'staging'
    if norm in ('test', 'testing', 'ci'):
        return 'test'
    return 'development'


def _is_truthy(val) -> bool:
    return str(val or '').strip().lower() in _TRUTHY


def _is_weak_secret(val: str, min_len: int = 32) -> bool:
    txt = str(val or '').strip()
    if len(txt) < min_len:
        return True
    low = txt.lower()
    if any(tok in low for tok in _WEAK_TOKENS):
        return True
    if len(set(txt)) < 8:
        return True
    return False


def _validate_database_dsn(dsn: str, env_name: str, node_role: str, errors: list, warnings: list):
    if not dsn:
        errors.append('DATABASE_URL is required in staging/production.')
        return
    parsed = urlparse(dsn)
    if parsed.scheme not in ('postgres', 'postgresql'):
        errors.append(f'DATABASE_URL must use postgresql:// scheme (got {parsed.scheme!r}).')
    host = (parsed.hostname or '').strip().lower()
    if env_name == 'production' and node_role != 'local' and _is_local_host(host):
        errors.append('DATABASE_URL must not target localhost in cloud production mode.')
    qs = parse_qs(parsed.query or '')
    sslmode = (qs.get('sslmode', [''])[0] or '').strip().lower()
    if sslmode not in _SECURE_SSLMODES:
        errors.append(f'DATABASE_URL must enforce sslmode=require|verify-ca|verify-full (got {sslmode!r}).')
    pwd = parsed.password or ''
    if not pwd or pwd.lower() in ('postgres', 'password', 'admin', 'root') or any(t in pwd.lower() for t in _WEAK_TOKENS):
        errors.append('DATABASE_URL contains an empty or default/placeholder password.')
    if parsed.port == 6543 and env_name == 'production':
        warnings.append('DATABASE_URL uses transaction pooler port 6543; ensure migrations run on session port 5432.')


def _validate_pool_bounds(src: dict, errors: list):
    try:
        pmin = int(src.get('DB_POOL_MIN', '1'))
        pmax = int(src.get('DB_POOL_MAX', '10'))
    except (TypeError, ValueError):
        errors.append('DB_POOL_MIN and DB_POOL_MAX must be valid integers.')
        return
    if pmin < 1 or pmax < pmin or pmax > 100:
        errors.append(f'Invalid pool bounds: DB_POOL_MIN={pmin}, DB_POOL_MAX={pmax} (expected 1 <= min <= max <= 100).')


def validate_runtime_config(env: dict = None, environment: str = None) -> dict:
    """Validates runtime environment security & reliability invariants without mutating state."""
    src = dict(os.environ) if env is None else dict(env)
    env_name = resolve_runtime_env(src, environment)
    strict = env_name in ('production', 'staging')
    errors, warnings = [], []

    if not strict:
        return {'ok': True, 'environment': env_name, 'strict': False, 'errors': errors, 'warnings': warnings}

    if _is_truthy(src.get('DEBUG')) or _is_truthy(src.get('FLASK_DEBUG')):
        errors.append('DEBUG/FLASK_DEBUG must be disabled (False/0) in staging and production.')

    node_role = str(src.get('NODE_ROLE', 'cloud')).strip().lower()
    db_mode = str(src.get('DB_MODE', 'cloud')).strip().lower()
    if env_name == 'production' and node_role != 'local' and db_mode != 'cloud':
        errors.append(f'DB_MODE must be cloud in cloud production (got {db_mode!r}).')

    _validate_database_dsn(str(src.get('DATABASE_URL') or '').strip(), env_name, node_role, errors, warnings)
    _validate_pool_bounds(src, errors)

    secret_key = str(src.get('SECRET_KEY') or src.get('FLASK_SECRET_KEY') or '').strip()
    if _is_weak_secret(secret_key, min_len=32):
        errors.append('SECRET_KEY must be set to a high-entropy secret (>= 32 chars, non-default).')

    has_rs256 = bool(str(src.get('JWT_PRIVATE_KEY') or src.get('JWT_PRIVATE_KEY_PATH') or '').strip())
    jwt_secret = str(src.get('JWT_SECRET') or src.get('JWT_SECRET_KEY') or '').strip()
    if not has_rs256 and _is_weak_secret(jwt_secret, min_len=32):
        errors.append('Configure RS256 JWT_PRIVATE_KEY(_PATH) or a strong JWT_SECRET (>= 32 chars).')

    bkp_key = str(src.get('BACKUP_ENCRYPTION_KEY') or '').strip()
    if env_name == 'production' and _is_weak_secret(bkp_key, min_len=32):
        errors.append('BACKUP_ENCRYPTION_KEY (>= 32 chars) is mandatory in production.')
    elif env_name == 'staging' and not bkp_key:
        warnings.append('BACKUP_ENCRYPTION_KEY is unset in staging; offsite encrypted backups will fail.')

    has_alert = any(
        str(src.get(k) or '').strip()
        for k in ('ALERT_WEBHOOK_URL', 'ALERT_TELEGRAM_BOT_TOKEN', 'ALERT_SLACK_WEBHOOK_URL', 'ALERT_SMTP_HOST')
    )
    if not has_alert:
        warnings.append('No live alert channel configured (Webhook/Telegram/Slack/SMTP).')

    return {
        'ok': len(errors) == 0,
        'environment': env_name,
        'strict': True,
        'errors': errors,
        'warnings': warnings,
    }


def enforce_startup_config(env: dict = None, environment: str = None) -> dict:
    """Fail-closed startup guard for production (or when ENFORCE_STARTUP_VALIDATION=true)."""
    src = dict(os.environ) if env is None else dict(env)
    res = validate_runtime_config(src, environment=environment)
    force = _is_truthy(src.get('ENFORCE_STARTUP_VALIDATION'))
    if not res['ok'] and (res['environment'] == 'production' or force):
        joined = '; '.join(res['errors'])
        raise RuntimeError(f'STARTUP_CONFIG_VALIDATION_FAILED ({res["environment"]}): {joined}')
    return res
