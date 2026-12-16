# services/pg/pg_zatca_phase2.py
# Wave 40 (ZATCA3): Phase 2 Orchestrator (Advisory-Locked ICV/PIH Chain, Two-Tx Outbox, Verification & Retry)
# Architectural Standards: Strictly <= 220 lines, Zero DB Hold During HTTP, Zero-Float Decimal Math

from datetime import datetime, timezone
import uuid
from .db_pool import get_db_cursor, clean_str, generate_id
from .zatca_ubl_xml import build_ubl21_invoice_xml
from .zatca_crypto_p2 import INITIAL_PIH, sign_ubl_invoice, verify_signed_invoice_xml
from .zatca_gateway_client import submit_to_zatca_gateway, DEFAULT_MAX_RETRIES
from .zatca_doc_loader import (
    actor_id,
    apply_gateway_result,
    get_zatca_chain_record,
    list_zatca_chain_records,
    load_seller,
    load_source_document,
    serialize_chain_row,
)

__all__ = [
    "issue_zatca_phase2_invoice",
    "verify_zatca_chain_integrity",
    "retry_pending_zatca_invoices",
    "list_zatca_chain_records",
    "get_zatca_chain_record",
]


def issue_zatca_phase2_invoice(payload: dict, actor=None, transport_fn=None) -> dict:
    """Tx1: lock ICV/PIH, build & sign UBL XML, persist PENDING. HTTP outside DB. Tx2: update status."""
    doc_type = str(payload.get("doc_type") or "388").strip()
    doc_ref = clean_str(payload.get("doc_id") or payload.get("doc_ref") or payload.get("order_id") or payload.get("note_id"))
    if not doc_ref:
        raise ValueError("doc_id / order_id / note_id is required.")
    mode = str(payload.get("submission_mode") or "REPORTING").strip().upper()
    curve = str(payload.get("curve") or "secp256k1").strip().lower()
    buyer_ov = payload.get("buyer") if isinstance(payload.get("buyer"), dict) else None
    if mode == "CLEARANCE" and not (buyer_ov and clean_str(buyer_ov.get("vat_number"))):
        raise ValueError("Standard B2B CLEARANCE requires buyer.vat_number.")

    now_utc = datetime.now(timezone.utc)
    ts_iso, inv_uuid, chain_id = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"), str(uuid.uuid4()), generate_id("Z2")

    with get_db_cursor(commit=True) as cur:
        cur.execute("SELECT COALESCE(NULLIF(current_setting('app.current_tenant_id', true), ''), 'TENANT-01') AS tid;")
        tid = cur.fetchone()["tid"]
        cur.execute(
            "SELECT pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtext('lp_zatca_chain'), pg_catalog.hashtext(%s));",
            (tid,),
        )
        seller = load_seller(cur)
        src = load_source_document(cur, doc_type, doc_ref, buyer_override=buyer_ov)
        cur.execute("SELECT icv, invoice_hash FROM public.zatca_invoice_chain ORDER BY icv DESC LIMIT 1;")
        last = cur.fetchone()
        next_icv = int(last["icv"]) + 1 if last else 1
        prev_pih = last["invoice_hash"] if last else INITIAL_PIH

        xml_unsigned, totals = build_ubl21_invoice_xml({
            **src, "invoice_uuid": inv_uuid, "icv": next_icv, "previous_invoice_hash": prev_pih,
            "issue_time": now_utc.strftime("%H:%M:%SZ"), "submission_mode": mode,
            "seller": seller, "tax_currency": payload.get("tax_currency") or "SAR",
        })
        signed = sign_ubl_invoice(xml_unsigned, {
            "seller_name": seller["name"], "vat_number": seller["vat_number"],
            "timestamp_iso": ts_iso, "total_with_vat": totals["total"], "vat_amount": totals["vat"],
        }, curve_name=curve)
        cur.execute(
            "INSERT INTO public.zatca_invoice_chain (id, icv, invoice_uuid, doc_type, doc_id, doc_no, "
            "invoice_hash, previous_invoice_hash, xml_signed, qr_phase2_tlv, submission_mode, zatca_status, created_by) "
            "VALUES (%s, %s, %s::uuid, %s, %s, %s, %s, %s, %s, %s, %s, 'PENDING', %s) RETURNING *;",
            (
                chain_id, next_icv, inv_uuid, doc_type, src["doc_id"], src["doc_no"],
                signed["invoice_hash"], prev_pih, signed["xml_signed"], signed["qr_phase2_tlv"],
                mode, actor_id(actor),
            ),
        )
        persisted = serialize_chain_row(cur.fetchone())

    if bool(payload.get("defer_submission", False)):
        return persisted

    gw = submit_to_zatca_gateway(
        submission_mode=mode, invoice_hash=persisted["invoice_hash"],
        invoice_uuid=persisted["invoice_uuid"], xml_signed=persisted["xml_signed"],
        current_retry_count=0, max_retries=int(payload.get("max_retries") or DEFAULT_MAX_RETRIES),
        gateway_mode=payload.get("gateway_mode"), transport_fn=transport_fn,
    )
    with get_db_cursor(commit=True) as cur:
        return apply_gateway_result(cur, chain_id, gw)


def verify_zatca_chain_integrity(cur=None, verify_xml_crypto: bool = True) -> dict:
    """Verifies gapless ICV sequence, continuous PIH linkage from INITIAL_PIH & ECDSA/QR XML signatures."""
    def _run(c):
        c.execute(
            "SELECT id, icv, invoice_uuid, doc_type, doc_no, invoice_hash, previous_invoice_hash, "
            "xml_signed, qr_phase2_tlv, zatca_status FROM public.zatca_invoice_chain ORDER BY icv ASC;"
        )
        rows = c.fetchall()
        exp_icv, exp_pih = 1, INITIAL_PIH
        for r in rows:
            if int(r["icv"]) != exp_icv:
                return {"valid": False, "reason": "icv_gap", "broken_at_icv": int(r["icv"]), "expected_icv": exp_icv}
            if r["previous_invoice_hash"] != exp_pih:
                return {"valid": False, "reason": "pih_mismatch", "broken_at_icv": int(r["icv"])}
            if verify_xml_crypto:
                chk = verify_signed_invoice_xml(r["xml_signed"], r["invoice_hash"], r["qr_phase2_tlv"])
                if not chk["valid"]:
                    return {"valid": False, "reason": chk["reason"], "broken_at_icv": int(r["icv"])}
            exp_icv, exp_pih = exp_icv + 1, r["invoice_hash"]
        return {"valid": True, "total_count": len(rows), "head_icv": exp_icv - 1, "head_hash": exp_pih}

    if cur is not None:
        return _run(cur)
    with get_db_cursor(commit=False) as c:
        return _run(c)


def retry_pending_zatca_invoices(limit: int = 20, max_retries: int = DEFAULT_MAX_RETRIES, transport_fn=None) -> dict:
    """Fetches due pending rows, releases DB conn, calls gateway, then updates status per row."""
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT id, invoice_uuid, invoice_hash, xml_signed, submission_mode, retry_count "
            "FROM public.zatca_invoice_chain WHERE zatca_status IN ('PENDING', 'RETRY_PENDING') "
            "AND (next_retry_at IS NULL OR next_retry_at <= CURRENT_TIMESTAMP) ORDER BY icv ASC LIMIT %s;",
            (max(1, min(int(limit), 100)),),
        )
        candidates = [dict(r) for r in cur.fetchall()]

    results = []
    for row in candidates:
        gw = submit_to_zatca_gateway(
            submission_mode=row["submission_mode"], invoice_hash=row["invoice_hash"],
            invoice_uuid=str(row["invoice_uuid"]), xml_signed=row["xml_signed"],
            current_retry_count=row["retry_count"], max_retries=max_retries, transport_fn=transport_fn,
        )
        with get_db_cursor(commit=True) as cur:
            updated = apply_gateway_result(cur, row["id"], gw)
        results.append({"id": updated["id"], "zatca_status": updated["zatca_status"], "retry_count": updated["retry_count"]})
    return {"processed": len(results), "results": results}
