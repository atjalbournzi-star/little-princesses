# services/security/session_guard.py
# Wave 38 (SEC6): Zero-Cycle Single-Trip JWT Revocation & Token Version Verification (<= 220 LOC)

import threading
import time
from db_client import get_db_cursor

_LOCAL_REVOKED_LOCK = threading.Lock()
_LOCAL_REVOKED_JTIS = {}

_VERIFY_SESSION_SQL = """
    SELECT u.id, u.username, u.role, u.full_name, u.is_active, u.tenant_id,
           COALESCE(u.mfa_enabled, FALSE) AS mfa_enabled,
           COALESCE(u.token_version, 1) AS token_version,
           CASE WHEN %s::text IS NULL THEN FALSE
                ELSE EXISTS (SELECT 1 FROM public.revoked_tokens rt WHERE rt.jti = %s) END AS is_revoked
    FROM public.users u
    WHERE u.is_active = TRUE
      AND ((%s::text IS NOT NULL AND u.id = %s) OR (%s::text IS NOT NULL AND u.username = %s))
    LIMIT 1;
"""


def remember_revoked_jti(jti: str, exp_ts: float = None):
    if not jti:
        return
    now = time.time()
    with _LOCAL_REVOKED_LOCK:
        _LOCAL_REVOKED_JTIS[str(jti).strip()] = float(exp_ts or (now + 3600))
        if len(_LOCAL_REVOKED_JTIS) > 2048:
            expired = [k for k, v in _LOCAL_REVOKED_JTIS.items() if v < now]
            for k in expired:
                _LOCAL_REVOKED_JTIS.pop(k, None)


def clear_local_revocation_cache():
    with _LOCAL_REVOKED_LOCK:
        _LOCAL_REVOKED_JTIS.clear()


def is_locally_revoked(jti: str) -> bool:
    if not jti:
        return False
    key = str(jti).strip()
    with _LOCAL_REVOKED_LOCK:
        exp = _LOCAL_REVOKED_JTIS.get(key)
        if exp is None:
            return False
        if exp < time.time():
            _LOCAL_REVOKED_JTIS.pop(key, None)
            return False
        return True


def fetch_verified_session_user(tenant_id: str, user_id: str, username: str, jti: str = None, token_version=None):
    """Single-trip DB check enforcing user is_active, token_version parity, and jti non-revocation."""
    jti_param = str(jti or "").strip() or None
    if jti_param and is_locally_revoked(jti_param):
        return None
    uid_param = str(user_id or "").strip() or None
    uname_param = str(username or "").strip() or None
    if not uid_param and not uname_param:
        return None

    with get_db_cursor(commit=False, tenant_id=tenant_id) as cur:
        cur.execute(_VERIFY_SESSION_SQL, (jti_param, jti_param, uid_param, uid_param, uname_param, uname_param))
        row = cur.fetchone()
        if not row:
            return None
        u = dict(row)
        if not u.get("is_active") or u.get("is_revoked"):
            if u.get("is_revoked") and jti_param:
                remember_revoked_jti(jti_param, time.time() + 3600)
            return None
        if token_version is not None and int(token_version) != int(u.get("token_version") or 1):
            return None
        u.pop("is_revoked", None)
        return u
