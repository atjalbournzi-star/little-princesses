# services/pg/pg_customer_portal.py
# Wave ECO1B: Zero-Leak, Zero-IDOR Customer Order Tracking Portal (SHA-256 Token Hash + Rate Limit) (<= 220L)

import hashlib
import secrets
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from services.security.distributed_rate_limit import check_distributed_rate_limit

from .db_pool import get_db_cursor
from .pg_feature_flags import is_feature_enabled
from .pg_whatsapp_notifications import build_click_to_whatsapp_url

_TOKEN_RE_MIN_LEN = 24
PORTAL_RATE_LIMIT = 30
PORTAL_RATE_WINDOW_SEC = 60


def hash_tracking_token(raw_token: str) -> str:
    tok = str(raw_token or "").strip()
    if len(tok) < _TOKEN_RE_MIN_LEN:
        raise ValueError("Invalid tracking token format.")
    return hashlib.sha256(tok.encode()).hexdigest()


def _safe_first_name(full_name: str | None) -> str:
    parts = str(full_name or "").strip().split()
    return parts[0] if parts else "عميلتنا الكريمة"


def issue_tracking_token(tenant_id: str, order_id: str, *, ttl_days: int = 30, actor: str | None = None, cur=None) -> dict:
    oid = str(order_id or "").strip()
    if not oid:
        raise ValueError("order_id is required.")
    days = max(1, min(180, int(ttl_days or 30)))
    raw_token = secrets.token_urlsafe(32)
    tok_hash = hash_tracking_token(raw_token)
    exp = datetime.now(UTC) + timedelta(days=days)
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=True, tenant_id=tenant_id)) as c:
        c.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        c.execute(
            "INSERT INTO public.order_tracking_tokens (tenant_id, order_id, token_hash, expires_at, created_by) "
            "VALUES (%s,%s,%s,%s,%s) RETURNING id, order_id, expires_at;",
            (tenant_id, oid, tok_hash, exp, actor),
        )
        row = dict(c.fetchone())
    return {
        "id": row["id"],
        "order_id": row["order_id"],
        "token": raw_token,
        "track_path": f"/track/{raw_token}",
        "expires_at": str(row["expires_at"]),
    }


def revoke_tracking_tokens(tenant_id: str, order_id: str, *, cur=None) -> int:
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=True, tenant_id=tenant_id)) as c:
        c.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tenant_id,))
        c.execute(
            "UPDATE public.order_tracking_tokens SET revoked_at=CURRENT_TIMESTAMP "
            "WHERE tenant_id=%s AND order_id=%s AND revoked_at IS NULL;",
            (tenant_id, str(order_id).strip()),
        )
        return int(c.rowcount or 0)


def resolve_public_tracking(raw_token: str, *, client_ip: str = "127.0.0.1", enforce_rate_limit: bool = True, cur=None) -> dict:
    """Resolves a customer order strictly by SHA-256 token hash with zero PII/cost/IDOR leakage."""
    if enforce_rate_limit:
        rl = check_distributed_rate_limit(f"portal:track:{client_ip}", PORTAL_RATE_LIMIT, PORTAL_RATE_WINDOW_SEC)
        if not rl.get("allowed"):
            raise RuntimeError("RATE_LIMITED")

    tok_hash = hash_tracking_token(raw_token)
    with (nullcontext(cur) if cur is not None else get_db_cursor(commit=True, system_bypass=True)) as c:
        c.execute(
            "SELECT id, tenant_id, order_id, expires_at, revoked_at FROM public.order_tracking_tokens "
            "WHERE token_hash = %s LIMIT 1;",
            (tok_hash,),
        )
        tok_row = c.fetchone()
        if not tok_row or tok_row["revoked_at"] is not None:
            raise PermissionError("Tracking link is invalid or revoked.")
        exp_at = tok_row["expires_at"]
        if exp_at and exp_at < datetime.now(UTC):
            raise PermissionError("Tracking link has expired.")

        tid, oid = tok_row["tenant_id"], tok_row["order_id"]
        c.execute("SELECT set_config('app.current_tenant_id', %s, true);", (tid,))
        if not is_feature_enabled(tid, "portal.tracking_enabled", default=True, cur=c):
            raise PermissionError("Customer tracking portal is disabled.")

        c.execute(
            "SELECT o.id, o.order_no, o.status, o.production_status, o.delivery_date, o.due_date, "
            "o.currency, o.total_amount, o.paid_amount, c.name AS customer_name "
            "FROM public.orders o LEFT JOIN public.customers c ON c.id = o.customer_id "
            "WHERE o.id = %s LIMIT 1;",
            (oid,),
        )
        ord_row = c.fetchone()
        if not ord_row:
            raise LookupError("Tracked order not found.")

        c.execute(
            "SELECT stage_name, status FROM public.order_stages WHERE order_id = %s ORDER BY created_at ASC, id ASC;",
            (oid,),
        )
        stages = [{"stage_name": r["stage_name"], "status": r["status"]} for r in c.fetchall()]

        c.execute(
            "SELECT s.tracking_no, s.status, s.waybill_url, s.garment_type, sc.name_ar AS carrier_name "
            "FROM public.shipments s JOIN public.shipping_carriers sc ON sc.id = s.carrier_id "
            "WHERE s.tenant_id = %s AND s.order_id = %s ORDER BY s.id DESC LIMIT 1;",
            (tid, oid),
        )
        shp = c.fetchone()

        c.execute(
            "SELECT invoice_uuid, qr_phase2_tlv, zatca_status FROM public.zatca_invoice_chain "
            "WHERE tenant_id = %s AND doc_id = %s ORDER BY icv DESC LIMIT 1;",
            (tid, oid),
        )
        z_row = c.fetchone()

        c.execute("SELECT phone, company_name FROM public.company_profile LIMIT 1;")
        comp = c.fetchone() or {}

        c.execute(
            "UPDATE public.order_tracking_tokens SET access_count = access_count + 1, "
            "last_accessed_at = CURRENT_TIMESTAMP WHERE id = %s;",
            (tok_row["id"],),
        )

    tot = Decimal(str(ord_row["total_amount"] or "0")).quantize(Decimal("0.01"))
    paid = Decimal(str(ord_row["paid_amount"] or "0")).quantize(Decimal("0.01"))
    rem = max(Decimal("0.00"), tot - paid).quantize(Decimal("0.01"))
    garment_type = (shp["garment_type"] if shp else ("atelier" if stages else "ready"))
    wa_url = build_click_to_whatsapp_url(
        str(comp.get("phone") or "966500000000"),
        f"مرحباً، أستفسر عن الطلب رقم {ord_row['order_no']}",
    )
    return {
        "order_no": ord_row["order_no"],
        "customer_greeting": _safe_first_name(ord_row.get("customer_name")),
        "brand_name": comp.get("company_name") or "Little Princesses",
        "garment_type": garment_type,
        "show_fitting_stage": garment_type == "atelier",
        "order_status": ord_row["status"],
        "production_status": ord_row.get("production_status"),
        "delivery_date": str(ord_row.get("delivery_date") or ord_row.get("due_date") or ""),
        "currency": ord_row.get("currency") or "SAR",
        "total_amount": str(tot),
        "paid_amount": str(paid),
        "remaining_amount": str(rem),
        "stages": stages,
        "shipment": (
            {
                "tracking_no": shp["tracking_no"],
                "status": shp["status"],
                "waybill_url": shp["waybill_url"],
                "carrier_name": shp["carrier_name"],
            }
            if shp
            else None
        ),
        "invoice": (
            {
                "invoice_uuid": str(z_row["invoice_uuid"]),
                "qr_phase2_tlv": z_row["qr_phase2_tlv"],
                "zatca_status": z_row["zatca_status"],
            }
            if z_row
            else None
        ),
        "whatsapp_url": wa_url,
    }
