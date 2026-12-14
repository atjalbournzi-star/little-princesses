# services/pg/pg_tenant_provisioning.py
# Atomic Multi-Tenant Provisioning Service (Single Transaction)
# Architectural Standards: Strictly <= 220 lines per file

import re
import secrets
from werkzeug.security import generate_password_hash
from .db_pool import get_db_cursor, clean_str
from .pg_tenant_defaults import seed_tenant_core_data
from .pg_audit import log_audit_event
from services.security.tenant_context import DEFAULT_TENANT_ID, is_valid_tenant_id
from services.contracts_loader import ROLE_ADMIN

_SLUG_RE = re.compile(r'^[a-z0-9][a-z0-9-]{1,62}$')


def _normalize_subdomain(raw_slug: str) -> str:
    slug = re.sub(r'[^a-z0-9-]+', '-', clean_str(raw_slug).lower()).strip('-')
    if not _SLUG_RE.match(slug) or slug in ('default', 'main-tenant', 'main_tenant'):
        raise ValueError("Invalid tenant subdomain (use 2-63 lowercase letters, digits, hyphens)")
    return slug


def _normalize_tenant_id(raw_tid: str) -> str:
    tid = clean_str(raw_tid).upper() if raw_tid else f"TENANT-{secrets.token_hex(4).upper()}"
    if not is_valid_tenant_id(tid) or tid.lower() == 'main_tenant':
        raise ValueError("Invalid tenant_id format")
    return tid


def list_all_tenants() -> list:
    """Platform-level tenant directory (call only under require_platform_super_admin)."""
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute("""
            SELECT id, name, subdomain, plan, currency, status, is_active, created_at
            FROM public.tenants ORDER BY created_at ASC, id ASC;
        """)
        rows = []
        for r in (cur.fetchall() or []):
            d = dict(r)
            if d.get('created_at'):
                d['created_at'] = str(d['created_at'])
            rows.append(d)
        return rows


def get_tenant_profile(tenant_id: str) -> dict:
    """Returns active tenant metadata scoped strictly to tenant_id."""
    tid = clean_str(tenant_id)
    if not is_valid_tenant_id(tid):
        return None
    with get_db_cursor(commit=False, tenant_id=tid) as cur:
        cur.execute("""
            SELECT id, name, subdomain, plan, currency, status, is_active, created_at
            FROM public.tenants WHERE id = %s LIMIT 1;
        """, (tid,))
        row = cur.fetchone()
        if not row:
            return None
        d = dict(row)
        if d.get('created_at'):
            d['created_at'] = str(d['created_at'])
        return d


def set_tenant_status(tenant_id: str, is_active: bool, actor_id: str = None) -> dict:
    """Activates or suspends a tenant atomically (protects primary DEFAULT_TENANT_ID)."""
    tid = clean_str(tenant_id)
    if not is_valid_tenant_id(tid):
        raise ValueError("Invalid tenant_id")
    if tid == DEFAULT_TENANT_ID and not is_active:
        raise ValueError("Cannot suspend primary platform tenant")
    status_val = 'active' if is_active else 'suspended'
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute("""
            UPDATE public.tenants SET is_active = %s, status = %s
            WHERE id = %s RETURNING id, name, subdomain, plan, currency, status, is_active;
        """, (bool(is_active), status_val, tid))
        row = cur.fetchone()
        if not row:
            return None
        cur.execute(
            "UPDATE marketing.tenant_webhook_configs SET is_active = %s, updated_at = CURRENT_TIMESTAMP WHERE tenant_id = %s;",
            (bool(is_active), tid),
        )
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
        log_audit_event(
            'TENANTS', tid, 'STATUS_CHANGE', user_id=actor_id,
            new_values={'is_active': bool(is_active), 'status': status_val},
            details=f"Tenant {tid} -> {status_val}", cur=cur,
        )
        return dict(row)


def provision_tenant_atomic(payload: dict, actor_id: str = None) -> dict:
    """Atomically provisions a new isolated tenant with COA, sequences, warehouses, webhooks, and admin user."""
    data = payload or {}
    name = clean_str(data.get('name') or data.get('company_name'))
    if not name:
        raise ValueError("Tenant name is required")
    subdomain = _normalize_subdomain(data.get('subdomain') or data.get('tenant_slug') or name)
    tid = _normalize_tenant_id(data.get('tenant_id') or data.get('id') or '')
    plan = clean_str(data.get('plan') or 'Enterprise') or 'Enterprise'
    currency = (clean_str(data.get('currency') or 'YER').upper()[:10]) or 'YER'
    admin_user = clean_str(data.get('admin_username') or 'admin').lower()
    admin_pwd = str(data.get('admin_password') or '').strip()
    admin_name = clean_str(data.get('admin_full_name') or 'المدير العام')
    admin_email = clean_str(data.get('admin_email') or f"{admin_user}@{subdomain}.local").lower()
    phone = clean_str(data.get('phone') or '')
    address = clean_str(data.get('address') or '')
    if not admin_user or len(admin_pwd) < 8:
        raise ValueError("admin_username and admin_password (>= 8 chars) are required")

    wh_secret = clean_str(data.get('webhook_secret')) or secrets.token_hex(32)
    wh_verify = clean_str(data.get('verify_token')) or f"lp_verify_{secrets.token_hex(16)}"
    pwd_hash = generate_password_hash(admin_pwd, method='scrypt:32768:8:1', salt_length=16)

    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute("SELECT id, subdomain FROM public.tenants WHERE id = %s OR LOWER(subdomain) = LOWER(%s) LIMIT 1;", (tid, subdomain))
        if cur.fetchone():
            raise ValueError(f"Tenant id or subdomain already exists ({tid} / {subdomain})")

        cur.execute(
            "INSERT INTO public.tenants (id, name, subdomain, plan, currency, status, is_active) VALUES (%s, %s, %s, %s, %s, 'active', TRUE);",
            (tid, name, subdomain, plan, currency),
        )
        cur.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
        seeded = seed_tenant_core_data(cur, tid, name, subdomain, currency, phone, address, admin_email, wh_secret, wh_verify)

        admin_uid = f"USR-{tid}-ADM"
        cur.execute(
            "INSERT INTO public.users (tenant_id, id, username, password_hash, full_name, role, email, phone, is_active) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE);",
            (tid, admin_uid, admin_user, pwd_hash, admin_name, ROLE_ADMIN, admin_email, phone),
        )
        log_audit_event(
            'TENANTS', tid, 'PROVISION', user_id=actor_id,
            new_values={'tenant_id': tid, 'subdomain': subdomain, 'plan': plan, 'admin_user': admin_user},
            details=f"Provisioned tenant {tid} ({subdomain})", cur=cur,
        )

    return {
        'tenant': {'id': tid, 'name': name, 'subdomain': subdomain, 'plan': plan, 'currency': currency, 'status': 'active', 'is_active': True},
        'admin_user': {'id': admin_uid, 'username': admin_user, 'full_name': admin_name, 'role': ROLE_ADMIN, 'tenant_id': tid},
        'webhook_config': {'tenant_slug': subdomain, 'webhook_secret': wh_secret, 'verify_token': wh_verify},
        'seeded': seeded,
    }
