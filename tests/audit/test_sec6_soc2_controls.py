# tests/audit/test_sec6_soc2_controls.py
# Wave 38 Permanent Audit Check #58 (SEC6 / SOC 2): TOTP MFA, Replay Guard, Instant JWT Revocation,
# Kid Key Rotation (JWKS) & AES-256-GCM PII At-Rest Encryption (<= 200 LOC, ZERO_POLLUTION=True)

import jwt
from app import app as erp_app
from domains.auth.db_init import hash_password
from services.observability.redaction import redact_text, redact_value
from services.pg.db_pool import get_db_cursor
from services.pg.pg_audit_chain import verify_audit_chain_integrity
from services.pg.pg_session_security import clear_local_revocation_cache
from services.security.jwt_keys import get_key_id, reset_key_cache, rotate_signing_key
from services.security.mfa_totp import generate_totp_code, verify_totp_code
from services.security.pii_crypto import (
    decrypt_pii, encrypt_pii, is_encrypted_pii, reset_pii_key_cache, rotate_pii_key,
)
from services.security.rate_limiter import clear_all_rate_limits
from services.security.rbac import invalidate_user_auth_cache

_TEST_UID = "USR-SEC6-SOC2-AUDIT"
_TEST_UNAME = "sec6_soc2_probe"
_TEST_PASS = "Sec6!Soc2#Audit99"


def _auth_hdr(tok: str) -> dict:
    return {"Authorization": f"Bearer {tok}"}


def run_sec6_mfa_jwt_revocation_and_pii_encryption():
    """Verifies TOTP+Replay+BackupCodes, logout/logout-all instant 401, RS256 kid rotation & AES-GCM PII."""
    clear_all_rate_limits()
    clear_local_revocation_cache()
    client = erp_app.test_client()

    with get_db_cursor(commit=False) as cur:
        pre_chain = verify_audit_chain_integrity(cur=cur)
        assert pre_chain["valid"], f"Pre-flight audit chain invalid: {pre_chain}"
        pre_total = int(pre_chain["total_count"])
        tid = pre_chain["tenant_id"]
        cur.execute("SELECT COALESCE(MAX(id), 0) AS max_id FROM public.audit_logs;")
        pre_max_audit_id = int(cur.fetchone()["max_id"])
        cur.execute("SELECT last_value, is_called FROM public.audit_logs_id_seq;")
        pre_seq_state = dict(cur.fetchone())

    try:
        # 0. Seed isolated test user inside tenant
        with get_db_cursor(commit=True, tenant_id=tid) as cur:
            cur.execute(
                "INSERT INTO public.users (id, username, password_hash, full_name, role, email, is_active, tenant_id) "
                "VALUES (%s, %s, %s, 'SEC6 Audit User', 'accountant', 'sec6_audit@lp.local', TRUE, %s);",
                (_TEST_UID, _TEST_UNAME, hash_password(_TEST_PASS), tid),
            )

        # 1. Login -> Enroll MFA -> Verify encrypted-at-rest secret & log redaction
        r_login = client.post("/api/auth/login", json={"username": _TEST_UNAME, "password": _TEST_PASS, "tenant_id": tid})
        assert r_login.status_code == 200, f"Initial login failed: {r_login.get_data(as_text=True)}"
        tok1 = r_login.get_json()["token"]

        r_enr = client.post("/api/auth/mfa/enroll", headers=_auth_hdr(tok1))
        assert r_enr.status_code == 200, f"MFA enroll failed: {r_enr.get_data(as_text=True)}"
        enr = r_enr.get_json()["data"]
        secret_b32, backup_codes, otpauth_uri = enr["secret"], enr["backup_codes"], enr["otpauth_uri"]
        assert len(backup_codes) == 8 and secret_b32 in otpauth_uri

        with get_db_cursor(commit=False, tenant_id=tid) as cur:
            cur.execute("SELECT mfa_secret_enc FROM public.users WHERE id = %s;", (_TEST_UID,))
            stored_enc = cur.fetchone()["mfa_secret_enc"]
        assert is_encrypted_pii(stored_enc) and secret_b32 not in stored_enc, "MFA secret stored in plaintext!"
        red = redact_value({"mfa_secret": secret_b32, "backup_code": backup_codes[0], "uri": otpauth_uri, "enc": stored_enc})
        assert secret_b32 not in str(red) and backup_codes[0] not in str(red) and stored_enc not in str(red)
        assert secret_b32 not in redact_text(otpauth_uri)

        # 2. Confirm MFA: wrong code -> 401; valid TOTP -> 200
        assert client.post("/api/auth/mfa/confirm", headers=_auth_hdr(tok1), json={"code": "000000"}).status_code == 401
        totp_now, step_now = generate_totp_code(secret_b32)
        assert client.post("/api/auth/mfa/confirm", headers=_auth_hdr(tok1), json={"code": totp_now}).status_code == 200

        # 3. 2-Step MFA Login: password returns scoped mfa_token (blocked on /api/auth/me), replay blocked, backup code consumed once
        r_l2 = client.post("/api/auth/login", json={"username": _TEST_UNAME, "password": _TEST_PASS, "tenant_id": tid})
        assert r_l2.status_code == 200 and r_l2.get_json().get("mfa_required") is True
        mfa_tok = r_l2.get_json()["mfa_token"]
        assert client.get("/api/auth/me", headers=_auth_hdr(mfa_tok)).status_code == 401, "MFA challenge accepted as full session!"
        assert client.post("/api/auth/mfa/verify", json={"mfa_token": mfa_tok, "code": totp_now}).status_code == 401, "TOTP replay not blocked!"
        assert verify_totp_code(secret_b32, totp_now, last_used_step=step_now) is None
        next_code, next_step = generate_totp_code(secret_b32, for_time=(step_now + 1) * 30)
        assert verify_totp_code(secret_b32, next_code, last_used_step=step_now, for_time=(step_now + 1) * 30) == next_step

        r_mv = client.post("/api/auth/mfa/verify", json={"mfa_token": mfa_tok, "backup_code": backup_codes[0]})
        assert r_mv.status_code == 200 and r_mv.get_json().get("token"), f"Backup code login failed: {r_mv.get_data(as_text=True)}"
        tok2 = r_mv.get_json()["token"]
        assert client.post("/api/auth/mfa/verify", json={"mfa_token": mfa_tok, "backup_code": backup_codes[0]}).status_code == 401, "Backup code reused!"

        # 4. Instant single-session revocation (/api/auth/logout -> 401 immediately)
        assert client.get("/api/auth/me", headers=_auth_hdr(tok2)).status_code == 200
        assert client.post("/api/auth/logout", headers=_auth_hdr(tok2)).status_code == 200
        assert client.get("/api/auth/me", headers=_auth_hdr(tok2)).status_code == 401, "Revoked JWT still accepted!"

        # 5. Instant global revocation (/api/auth/logout-all bumps token_version -> all sessions 401)
        r_mv3 = client.post("/api/auth/mfa/verify", json={"mfa_token": mfa_tok, "backup_code": backup_codes[1]})
        assert r_mv3.status_code == 200
        tok3 = r_mv3.get_json()["token"]
        assert client.get("/api/auth/me", headers=_auth_hdr(tok1)).status_code == 200
        assert client.get("/api/auth/me", headers=_auth_hdr(tok3)).status_code == 200
        assert client.post("/api/auth/logout-all", headers=_auth_hdr(tok3)).status_code == 200
        assert client.get("/api/auth/me", headers=_auth_hdr(tok1)).status_code == 401, "logout-all failed on session 1!"
        assert client.get("/api/auth/me", headers=_auth_hdr(tok3)).status_code == 401, "logout-all failed on session 3!"

        # 6. Zero-downtime RS256 Key Rotation (kid + JWKS) + AES-256-GCM PII Key Rotation
        r_l4 = client.post("/api/auth/login", json={"username": _TEST_UNAME, "password": _TEST_PASS, "tenant_id": tid})
        r_mv4 = client.post("/api/auth/mfa/verify", json={"mfa_token": r_l4.get_json()["mfa_token"], "backup_code": backup_codes[2]})
        tok_old = r_mv4.get_json()["token"]
        old_kid = jwt.get_unverified_header(tok_old)["kid"]
        rot = rotate_signing_key()
        assert rot["active_kid"] != old_kid and rot["jwks_count"] >= 2
        jwks_kids = {k["kid"] for k in client.get("/api/v1/auth/.well-known/jwks.json").get_json()["keys"]}
        assert {old_kid, rot["active_kid"]}.issubset(jwks_kids)
        assert client.get("/api/auth/me", headers=_auth_hdr(tok_old)).status_code == 200, "Pre-rotation kid rejected!"
        r_mv5 = client.post("/api/auth/mfa/verify", json={"mfa_token": r_l4.get_json()["mfa_token"], "backup_code": backup_codes[3]})
        tok_new = r_mv5.get_json()["token"]
        assert jwt.get_unverified_header(tok_new)["kid"] == rot["active_kid"] == get_key_id()
        assert client.get("/api/auth/me", headers=_auth_hdr(tok_new)).status_code == 200

        ct1 = encrypt_pii("IBAN-YE89-0011223344", aad=tid)
        rotate_pii_key("k_rot_w38")
        ct2 = encrypt_pii("NAT-ID-99887766", aad=tid)
        assert decrypt_pii(ct1, aad=tid) == "IBAN-YE89-0011223344" and decrypt_pii(ct2, aad=tid) == "NAT-ID-99887766"
        assert ":k_rot_w38:" in ct2 and ct1 != ct2
    finally:
        reset_key_cache()
        reset_pii_key_cache()
        clear_local_revocation_cache()
        clear_all_rate_limits()
        invalidate_user_auth_cache(_TEST_UID, _TEST_UNAME, tenant_id=tid)
        with get_db_cursor(commit=True, system_bypass=True) as cl:
            cl.execute("SET LOCAL app.allow_audit_test_cleanup = 'on';")
            cl.execute("DELETE FROM public.audit_logs WHERE id > %s;", (pre_max_audit_id,))
            cl.execute("DELETE FROM public.revoked_tokens WHERE user_id = %s;", (_TEST_UID,))
            cl.execute("DELETE FROM public.users WHERE id = %s;", (_TEST_UID,))
            cl.execute("SELECT setval('public.audit_logs_id_seq', %s, %s);", (pre_seq_state["last_value"], pre_seq_state["is_called"]))
        final_chain = verify_audit_chain_integrity()
        assert final_chain["valid"] and final_chain["total_count"] == pre_total, f"Zero-pollution audit chain drift: {final_chain}"

    return "TOTP+ReplayGuard+BackupCodes+Logout401+LogoutAll401+RS256KidRotation(JWKS)+AES256GCM_PII+Redaction+ZERO_POLLUTION=True"
