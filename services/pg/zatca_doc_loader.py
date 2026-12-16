# services/pg/zatca_doc_loader.py
# Wave 40 (ZATCA3): Document/Seller Loader, Gateway State Persistence & Chain Query Helpers
# Architectural Standards: Strictly <= 220 lines, Zero-Float Decimal Math, Cycle-Free Module

from datetime import datetime, timezone
import json
from .db_pool import get_db_cursor, clean_str
from .decimal_math import DEC_0, to_dec

_NOTE_CODE = {"CREDIT_NOTE": "381", "DEBIT_NOTE": "383"}


def actor_id(actor):
    if isinstance(actor, dict):
        return clean_str(actor.get("user_id") or actor.get("id") or actor.get("username")) or None
    return clean_str(actor) or None


def serialize_chain_row(r: dict) -> dict:
    d = dict(r)
    for k in ("invoice_uuid", "next_retry_at", "submitted_at", "created_at", "updated_at"):
        if d.get(k) is not None:
            d[k] = str(d[k])
    return d


def load_seller(cur) -> dict:
    cur.execute(
        "SELECT company_name, address, tax_number, commercial_register, base_currency "
        "FROM public.company_profile WHERE id = 1 LIMIT 1;"
    )
    row = cur.fetchone() or {}
    return {
        "name": row.get("company_name") or "Little Princesses",
        "vat_number": row.get("tax_number") or "300000000000003",
        "crn": row.get("commercial_register") or "1010000001",
        "address": row.get("address") or "Riyadh",
        "country_code": "SA",
        "base_currency": row.get("base_currency") or "SAR",
    }


def _merge_buyer(cust_name, cust_city, cust_street, buyer_override: dict = None) -> dict:
    b = dict(buyer_override or {})
    b.setdefault("name", cust_name or "Walk-in Customer")
    b.setdefault("city", cust_city or "Riyadh")
    b.setdefault("street", cust_street or "Main Street")
    return b


def load_source_document(cur, doc_type: str, doc_ref: str, buyer_override: dict = None) -> dict:
    if doc_type == "388":
        cur.execute(
            "SELECT o.id, o.order_no, o.order_date, o.currency, o.subtotal, o.tax, o.total_amount, "
            "c.name AS cust_name, c.city AS cust_city, c.street AS cust_street "
            "FROM public.orders o LEFT JOIN public.customers c ON c.id = o.customer_id "
            "WHERE o.id = %s OR o.order_no = %s LIMIT 1;",
            (doc_ref, doc_ref),
        )
        o = cur.fetchone()
        if not o:
            raise ValueError(f"Order not found for ZATCA Phase 2 issuance: {doc_ref}")
        cur.execute(
            "SELECT product_name, quantity, unit_price, total_price, tax_category, tax_rate, tax_amount "
            "FROM public.order_items WHERE order_id = %s ORDER BY id ASC;",
            (o["id"],),
        )
        items = [
            {
                "name": it["product_name"] or "Custom Garment", "quantity": it["quantity"],
                "unit_price": it["unit_price"], "line_net": it["total_price"],
                "tax_category": it["tax_category"], "tax_rate": it["tax_rate"], "tax_amount": it["tax_amount"],
            }
            for it in cur.fetchall()
        ] or [{
            "name": f"Order {o['order_no']}", "quantity": 1, "unit_price": o["subtotal"],
            "line_net": o["subtotal"], "tax_category": "STANDARD" if to_dec(o["tax"]) > DEC_0 else "ZERO",
            "tax_amount": o["tax"],
        }]
        return {
            "doc_id": o["id"], "doc_no": o["order_no"], "doc_type": "388",
            "issue_date": str(o["order_date"]), "currency": o["currency"] or "SAR",
            "lines": items, "buyer": _merge_buyer(o["cust_name"], o["cust_city"], o["cust_street"], buyer_override),
        }

    cur.execute(
        "SELECT tn.id, tn.note_no, tn.note_type, tn.original_order_no, tn.note_date, tn.currency, "
        "tn.tax_category, tn.tax_rate, tn.subtotal, tn.tax_amount, tn.reason, "
        "c.name AS cust_name, c.city AS cust_city, c.street AS cust_street "
        "FROM public.tax_notes tn LEFT JOIN public.customers c ON c.id = tn.customer_id "
        "WHERE tn.id = %s OR tn.note_no = %s LIMIT 1;",
        (doc_ref, doc_ref),
    )
    tn = cur.fetchone()
    if not tn:
        raise ValueError(f"Tax note not found for ZATCA Phase 2 issuance: {doc_ref}")
    expected_code = _NOTE_CODE.get(tn["note_type"], "381")
    if doc_type != expected_code:
        raise ValueError(f"doc_type mismatch: note is {tn['note_type']} ({expected_code}), got {doc_type}")
    return {
        "doc_id": tn["id"], "doc_no": tn["note_no"], "doc_type": expected_code,
        "issue_date": str(tn["note_date"]), "currency": tn["currency"] or "SAR",
        "billing_reference_id": tn["original_order_no"], "instruction_note": tn["reason"],
        "lines": [{
            "name": f"Tax Note {tn['note_no']}", "quantity": 1, "unit_price": tn["subtotal"],
            "line_net": tn["subtotal"], "tax_category": tn["tax_category"],
            "tax_rate": tn["tax_rate"], "tax_amount": tn["tax_amount"],
        }],
        "buyer": _merge_buyer(tn["cust_name"], tn["cust_city"], tn["cust_street"], buyer_override),
    }


def apply_gateway_result(cur, chain_id: str, gw: dict) -> dict:
    submitted_at = datetime.now(timezone.utc) if gw["zatca_status"] in ("CLEARED", "REPORTED") else None
    cur.execute(
        "UPDATE public.zatca_invoice_chain SET zatca_status = %s, xml_cleared = %s, "
        "zatca_response_json = %s::jsonb, retry_count = %s, next_retry_at = %s, "
        "submitted_at = COALESCE(%s, submitted_at), last_error = %s WHERE id = %s RETURNING *;",
        (
            gw["zatca_status"], gw.get("xml_cleared"), json.dumps(gw.get("response_json") or {}),
            gw.get("retry_count", 0), gw.get("next_retry_at"), submitted_at, gw.get("error"), chain_id,
        ),
    )
    return serialize_chain_row(cur.fetchone())


def list_zatca_chain_records(params: dict = None) -> list:
    p = params or {}
    clauses, vals = ["1=1"], []
    if clean_str(p.get("status")):
        clauses.append("zatca_status = %s")
        vals.append(clean_str(p.get("status")).upper())
    if clean_str(p.get("doc_type")):
        clauses.append("doc_type = %s")
        vals.append(clean_str(p.get("doc_type")))
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT id, icv, invoice_uuid, doc_type, doc_id, doc_no, invoice_hash, previous_invoice_hash, "
            "submission_mode, zatca_status, retry_count, next_retry_at, submitted_at, last_error, created_at "
            f"FROM public.zatca_invoice_chain WHERE {' AND '.join(clauses)} ORDER BY icv DESC LIMIT 200;",
            tuple(vals),
        )
        return [serialize_chain_row(r) for r in cur.fetchall()]


def get_zatca_chain_record(ref: str) -> dict:
    key = clean_str(ref)
    if not key:
        raise ValueError("ZATCA chain record ID or UUID is required.")
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT * FROM public.zatca_invoice_chain WHERE id = %s OR invoice_uuid::text = %s OR doc_id = %s LIMIT 1;",
            (key, key, key),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError(f"ZATCA Phase 2 record not found: {key}")
        return serialize_chain_row(row)
