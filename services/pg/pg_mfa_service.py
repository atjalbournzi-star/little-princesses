# services/pg/pg_mfa_service.py
# Wave 38 (SEC6): TOTP Enrollment, Atomic DB Replay Guard, Backup Code Consumption & Disable (<= 220 LOC)

import json
from .db_pool import get_db_cursor
from .pg_audit import log_audit_event
from services.security.mfa_totp import (
    generate_totp_secret, verify_totp_code, build_otpauth_uri,
    generate_backup_codes, verify_and_consume_backup_code,
)
from services.security.pii_crypto import encrypt_pii, decrypt_pii


def _mfa_aad(tenant_id: str, user_id: str) -> str:
    return f"mfa:{tenant_id}:{user_id}"


def enroll_mfa_for_user(user_id: str, tenant_id: str, issuer: str = "Little Princesses ERP") -> dict:
    """Generates encrypted TOTP secret & hashed recovery codes; MFA stays inactive until confirmed."""
    uid = str(user_id or "").strip()
    if not uid:
        raise ValueError("user_id is required")
    secret_b32 = generate_totp_secret()
    plain_codes, hashed_codes = generate_backup_codes(count=8)
    secret_enc = encrypt_pii(secret_b32, aad=_mfa_aad(tenant_id, uid))

    with get_db_cursor(commit=True, tenant_id=tenant_id) as cur:
        cur.execute(
            """
            UPDATE public.users
            SET mfa_secret_enc = %s,
                mfa_backup_codes_hash = %s::jsonb,
                mfa_enabled = FALSE,
                mfa_last_used_step = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s AND is_active = TRUE
            RETURNING id, username;
            """,
            (secret_enc, json.dumps(hashed_codes), uid),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError("User not found or inactive")
        log_audit_event("AUTH", uid, "MFA_ENROLL", user_id=uid, details=f"MFA enrollment initialized for {row['username']}", cur=cur)
        return {
            "user_id": row["id"],
            "username": row["username"],
            "mfa_enabled": False,
            "secret": secret_b32,
            "otpauth_uri": build_otpauth_uri(secret_b32, row["username"], issuer=issuer),
            "backup_codes": plain_codes,
        }


def confirm_mfa_for_user(user_id: str, tenant_id: str, totp_code: str, *, for_time: int = None) -> dict:
    """Verifies the first TOTP code and atomically activates MFA with DB-backed replay step."""
    uid = str(user_id or "").strip()
    with get_db_cursor(commit=True, tenant_id=tenant_id) as cur:
        cur.execute(
            "SELECT id, username, mfa_secret_enc, mfa_last_used_step FROM public.users WHERE id = %s AND is_active = TRUE FOR UPDATE;",
            (uid,),
        )
        row = cur.fetchone()
        if not row or not row.get("mfa_secret_enc"):
            raise ValueError("MFA enrollment not initialized")
        secret_b32 = decrypt_pii(row["mfa_secret_enc"], aad=_mfa_aad(tenant_id, uid))
        matched_step = verify_totp_code(secret_b32, totp_code, last_used_step=row.get("mfa_last_used_step"), for_time=for_time)
        if matched_step is None:
            log_audit_event("AUTH", uid, "MFA_VERIFY_FAIL", user_id=uid, details="Invalid TOTP code during MFA confirmation", cur=cur)
            raise ValueError("Invalid or replayed TOTP verification code")
        cur.execute(
            "UPDATE public.users SET mfa_enabled = TRUE, mfa_last_used_step = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
            (matched_step, uid),
        )
        log_audit_event("AUTH", uid, "MFA_ENABLE", user_id=uid, details=f"MFA enabled for {row['username']}", cur=cur)
        return {"user_id": uid, "mfa_enabled": True, "last_used_step": matched_step}


def verify_mfa_challenge_for_user(
    user_id: str,
    tenant_id: str,
    *,
    totp_code: str = None,
    backup_code: str = None,
    expected_token_version: int = None,
    ip_addr: str = None,
    for_time: int = None,
) -> tuple:
    """Verifies TOTP (with DB replay guard) or consumes a one-time backup code under FOR UPDATE."""
    uid = str(user_id or "").strip()
    with get_db_cursor(commit=True, tenant_id=tenant_id) as cur:
        cur.execute(
            """
            SELECT id, username, role, full_name, is_active, tenant_id,
                   mfa_enabled, mfa_secret_enc, mfa_backup_codes_hash, mfa_last_used_step,
                   COALESCE(token_version, 1) AS token_version
            FROM public.users
            WHERE id = %s AND is_active = TRUE
            FOR UPDATE;
            """,
            (uid,),
        )
        row = cur.fetchone()
        if not row or not row.get("mfa_enabled") or not row.get("mfa_secret_enc"):
            return False, "MFA is not enabled for this account", None
        if expected_token_version is not None and int(expected_token_version) != int(row["token_version"]):
            return False, "MFA challenge invalidated by session rotation", None

        user_out = {k: row[k] for k in ("id", "username", "role", "full_name", "is_active", "tenant_id", "mfa_enabled", "token_version")}
        if totp_code:
            secret_b32 = decrypt_pii(row["mfa_secret_enc"], aad=_mfa_aad(tenant_id, uid))
            step = verify_totp_code(secret_b32, totp_code, last_used_step=row.get("mfa_last_used_step"), for_time=for_time)
            if step is None:
                log_audit_event("AUTH", uid, "MFA_VERIFY_FAIL", user_id=uid, ip_address=ip_addr, details="Invalid or replayed TOTP code", cur=cur)
                return False, "رمز المصادقة الثنائية غير صحيح أو تم استخدامه مسبقاً", None
            cur.execute(
                "UPDATE public.users SET mfa_last_used_step = %s, updated_at = CURRENT_TIMESTAMP "
                "WHERE id = %s AND COALESCE(mfa_last_used_step, -1) < %s RETURNING id;",
                (step, uid, step),
            )
            if not cur.fetchone():
                return False, "تم استخدام رمز المصادقة الثنائية مسبقاً", None
            log_audit_event("AUTH", uid, "MFA_LOGIN_SUCCESS", user_id=uid, ip_address=ip_addr, details=f"MFA TOTP verified for {row['username']}", cur=cur)
            return True, "ok", user_out

        if backup_code:
            stored = row.get("mfa_backup_codes_hash") or []
            matched, remaining = verify_and_consume_backup_code(backup_code, stored)
            if not matched:
                log_audit_event("AUTH", uid, "MFA_VERIFY_FAIL", user_id=uid, ip_address=ip_addr, details="Invalid MFA backup code", cur=cur)
                return False, "رمز الاسترداد غير صحيح أو تم استخدامه مسبقاً", None
            cur.execute(
                "UPDATE public.users SET mfa_backup_codes_hash = %s::jsonb, updated_at = CURRENT_TIMESTAMP WHERE id = %s;",
                (json.dumps(remaining), uid),
            )
            log_audit_event("AUTH", uid, "BACKUP_CODE_USED", user_id=uid, ip_address=ip_addr, new_values={"remaining_codes": len(remaining)}, details=f"Backup code consumed for {row['username']}", cur=cur)
            return True, "ok", user_out

        return False, "يرجى إدخال رمز المصادقة الثنائية أو رمز الاسترداد", None


def disable_mfa_for_user(user_id: str, tenant_id: str, *, totp_code: str = None, backup_code: str = None, admin_override: bool = False, actor_id: str = None, for_time: int = None) -> dict:
    """Disables MFA after verifying code (or admin override) and bumps token_version to rotate sessions."""
    uid = str(user_id or "").strip()
    if not admin_override:
        ok, msg, _ = verify_mfa_challenge_for_user(uid, tenant_id, totp_code=totp_code, backup_code=backup_code, for_time=for_time)
        if not ok:
            raise ValueError(msg)
    with get_db_cursor(commit=True, tenant_id=tenant_id) as cur:
        cur.execute(
            """
            UPDATE public.users
            SET mfa_enabled = FALSE,
                mfa_secret_enc = NULL,
                mfa_backup_codes_hash = NULL,
                mfa_last_used_step = NULL,
                token_version = COALESCE(token_version, 1) + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
            RETURNING id, username, token_version;
            """,
            (uid,),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError("User not found")
        log_audit_event("AUTH", uid, "MFA_DISABLE", user_id=actor_id or uid, new_values={"token_version": int(row["token_version"])}, details=f"MFA disabled for {row['username']}", cur=cur)
        return {"user_id": row["id"], "mfa_enabled": False, "token_version": int(row["token_version"])}
