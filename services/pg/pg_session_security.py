# services/pg/pg_session_security.py
# Wave 38 (SEC6): Instant JWT Revocation Mutations, Logout-All & Expired Token Purge (<= 220 LOC)

import datetime
import time
from .db_pool import get_db_cursor
from .pg_audit import log_audit_event
from services.security.session_guard import (
    remember_revoked_jti, clear_local_revocation_cache, fetch_verified_session_user,
)


def revoke_single_token(jti: str, user_id: str, tenant_id: str, expires_at_ts: float = None, reason: str = "LOGOUT", actor_id: str = None) -> dict:
    """Immediately revokes a single JWT by inserting its jti into public.revoked_tokens."""
    clean_jti = str(jti or "").strip()
    if not clean_jti:
        raise ValueError("Missing JWT jti claim for revocation")
    exp_ts = float(expires_at_ts or (time.time() + 86400))
    exp_dt = datetime.datetime.fromtimestamp(exp_ts, tz=datetime.timezone.utc)
    with get_db_cursor(commit=True, tenant_id=tenant_id) as cur:
        cur.execute(
            "INSERT INTO public.revoked_tokens (jti, tenant_id, user_id, expires_at, reason) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT (jti) DO NOTHING;",
            (clean_jti, tenant_id, user_id, exp_dt, str(reason or "LOGOUT")[:64]),
        )
        log_audit_event("AUTH", user_id or clean_jti, "LOGOUT", user_id=actor_id or user_id, details=f"Instant JWT revocation ({reason})", cur=cur)
    remember_revoked_jti(clean_jti, exp_ts)
    return {"revoked": True, "jti": clean_jti, "reason": reason}


def revoke_all_user_sessions(user_id: str, tenant_id: str, reason: str = "LOGOUT_ALL", actor_id: str = None) -> dict:
    """Increments public.users.token_version to instantly invalidate all active JWTs for the user."""
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("user_id is required")
    with get_db_cursor(commit=True, tenant_id=tenant_id) as cur:
        cur.execute(
            "UPDATE public.users SET token_version = COALESCE(token_version, 1) + 1, updated_at = CURRENT_TIMESTAMP "
            "WHERE id = %s RETURNING id, username, token_version;",
            (uid,),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError(f"User not found: {uid}")
        log_audit_event(
            "AUTH", uid, "LOGOUT_ALL", user_id=actor_id or uid,
            new_values={"token_version": int(row["token_version"]), "reason": reason},
            details=f"Global session revocation for {row['username']}", cur=cur,
        )
    return {"revoked_all": True, "user_id": row["id"], "username": row["username"], "token_version": int(row["token_version"])}


def purge_expired_revoked_tokens(tenant_id: str = None) -> int:
    """Removes already-expired entries from public.revoked_tokens to keep the ledger compact."""
    with get_db_cursor(commit=True, tenant_id=tenant_id, system_bypass=(tenant_id is None)) as cur:
        cur.execute("DELETE FROM public.revoked_tokens WHERE expires_at < CURRENT_TIMESTAMP;")
        return int(cur.rowcount or 0)


__all__ = [
    "fetch_verified_session_user",
    "clear_local_revocation_cache",
    "revoke_single_token",
    "revoke_all_user_sessions",
    "purge_expired_revoked_tokens",
]
