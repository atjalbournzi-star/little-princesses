# tests/audit/test_zatca_phase2.py
# Wave 40 Permanent Audit Check #62 (ZATCA3): UBL 2.1 XML, ECDSA X.509, QR Tags 1..9,
# Advisory-Locked Concurrent ICV/PIH Chain, Clearance/Reporting Retry/Dead-Letter & RLS (<= 200 LOC, ZERO_POLLUTION=True)

from concurrent.futures import ThreadPoolExecutor
import xml.etree.ElementTree as ET
import psycopg2
from services.pg.db_pool import get_db_cursor, today_str
from services.pg.pg_zatca_phase2 import (
    issue_zatca_phase2_invoice,
    retry_pending_zatca_invoices,
    verify_zatca_chain_integrity,
)
from services.pg.zatca_crypto_p2 import INITIAL_PIH, decode_zatca_phase2_qr, sign_ubl_invoice, verify_signed_invoice_xml
from services.pg.zatca_ubl_xml import NS_CAC, NS_CBC, build_ubl21_invoice_xml

_CUST_ID = "CUST-Z3-AUDIT"
_ORD_B2C = "ORD-Z3-B2C"
_ORD_B2B = "ORD-Z3-B2B"
_ORD_DLQ = "ORD-Z3-DLQ"
_ORD_CONC = [f"ORD-Z3-C{i:02d}" for i in range(6)]
_NOTE_CN = "CN-Z3-AUDIT"


def _verify_multirate_ubl_and_prime256v1():
    xml_u, totals = build_ubl21_invoice_xml({
        "doc_type": "383", "doc_no": "DN-Z3-UNIT", "invoice_uuid": "11111111-2222-4333-8444-555555555555",
        "icv": 1, "previous_invoice_hash": INITIAL_PIH, "issue_date": "2026-12-16", "issue_time": "12:00:00Z",
        "submission_mode": "CLEARANCE", "currency": "SAR", "tax_currency": "SAR",
        "billing_reference_id": "INV-ORIG-01", "instruction_note": "Embroidery surcharge adjustment",
        "seller": {"name": "Little Princesses", "vat_number": "310122393500003", "crn": "1010123456"},
        "buyer": {"name": "Al-Noor Boutique", "vat_number": "310999888700003"},
        "lines": [
            {"name": "Silk Dress", "quantity": 1, "unit_price": "200.00", "line_net": "200.00", "tax_category": "S", "tax_rate": "0.15"},
            {"name": "Export Scarf", "quantity": 1, "unit_price": "100.00", "line_net": "100.00", "tax_category": "Z", "tax_rate": "0"},
            {"name": "Exempt Gift", "quantity": 1, "unit_price": "50.00", "line_net": "50.00", "tax_category": "E", "tax_rate": "0"},
        ],
    })
    assert totals == {"net": "350.00", "vat": "30.00", "total": "380.00"}, f"Multi-rate totals mismatch: {totals}"
    root = ET.fromstring(xml_u)
    cats = sorted(el.text for el in root.findall(f".//{{{NS_CAC}}}TaxSubtotal/{{{NS_CAC}}}TaxCategory/{{{NS_CBC}}}ID"))
    assert cats == ["E", "S", "Z"], f"Missing S/E/Z tax subtotals: {cats}"
    assert root.findtext(f".//{{{NS_CAC}}}BillingReference/{{{NS_CAC}}}InvoiceDocumentReference/{{{NS_CBC}}}ID") == "INV-ORIG-01"
    signed = sign_ubl_invoice(xml_u, {
        "seller_name": "Little Princesses", "vat_number": "310122393500003",
        "timestamp_iso": "2026-12-16T12:00:00Z", "total_with_vat": totals["total"], "vat_amount": totals["vat"],
    }, curve_name="prime256v1")
    assert verify_signed_invoice_xml(signed["xml_signed"], signed["invoice_hash"], signed["qr_phase2_tlv"])["valid"]
    tampered = signed["xml_signed"].replace("380.00", "381.00", 1)
    assert not verify_signed_invoice_xml(tampered, signed["invoice_hash"])["valid"], "Tampered XML was not rejected!"


def _seed_test_docs(today: str):
    all_orders = [_ORD_B2C, _ORD_B2B, _ORD_DLQ] + _ORD_CONC
    with get_db_cursor(commit=True) as cur:
        cur.execute(
            "INSERT INTO public.customers (id, name, phone, city, street, current_balance, status) "
            "VALUES (%s, 'عميل اختبار ZATCA3', '771122334', 'Riyadh', 'Olaya St', 0.0000, 'Active');",
            (_CUST_ID,),
        )
        for oid in all_orders:
            cur.execute(
                "INSERT INTO public.orders (id, order_no, customer_id, order_date, currency, exchange_rate, "
                "subtotal, discount, tax, total_amount, paid_amount, base_amount, status) "
                "VALUES (%s, %s, %s, %s::date, 'SAR', 1.000000, 1000.0000, 0.0000, 150.0000, 1150.0000, 0.0000, 1150.0000, 'Pending');",
                (oid, oid, _CUST_ID, today),
            )
        cur.execute(
            "INSERT INTO public.tax_notes (id, note_no, note_type, original_order_id, original_order_no, customer_id, "
            "note_date, issued_at_iso, currency, exchange_rate, tax_category, tax_rate, subtotal, tax_amount, total_amount, "
            "net_base, tax_base, base_amount, reason, tlv_qr_base64, status) "
            "VALUES (%s, %s, 'CREDIT_NOTE', %s, %s, %s, %s::date, %s, 'SAR', 1.000000, 'STANDARD', 0.1500, "
            "200.0000, 30.0000, 230.0000, 200.0000, 30.0000, 230.0000, 'Partial return ZATCA3 audit', 'QQ==', 'Posted');",
            (_NOTE_CN, _NOTE_CN, _ORD_B2C, _ORD_B2C, _CUST_ID, today, f"{today}T10:00:00Z"),
        )


def _cleanup_test_docs(chain_ids: list):
    all_orders = [_ORD_B2C, _ORD_B2B, _ORD_DLQ] + _ORD_CONC
    with get_db_cursor(commit=True, system_bypass=True) as cur:
        cur.execute("SET LOCAL app.allow_zatca_test_cleanup = 'on';")
        if chain_ids:
            cur.execute("DELETE FROM public.zatca_invoice_chain WHERE id = ANY(%s);", (chain_ids,))
        cur.execute("ALTER TABLE public.tax_notes DISABLE TRIGGER trg_guard_tax_notes_immutability;")
        cur.execute("DELETE FROM public.tax_notes WHERE id = %s;", (_NOTE_CN,))
        cur.execute("ALTER TABLE public.tax_notes ENABLE TRIGGER trg_guard_tax_notes_immutability;")
        cur.execute("DELETE FROM public.orders WHERE id = ANY(%s);", (all_orders,))
        cur.execute("DELETE FROM public.customers WHERE id = %s;", (_CUST_ID,))


def run_zatca3_phase2_ubl_xml_ecdsa_and_clearance():
    """Verifies UBL 2.1 XML, ECDSA X.509, QR 1..9, Concurrent ICV/PIH, Clearance/Reporting/DLQ & RLS (ZERO_POLLUTION)."""
    _verify_multirate_ubl_and_prime256v1()
    today = today_str()
    pre_chain = verify_zatca_chain_integrity(verify_xml_crypto=False)
    assert pre_chain["valid"], f"Pre-flight ZATCA chain invalid: {pre_chain}"
    pre_cnt, pre_icv = pre_chain["total_count"], pre_chain["head_icv"]
    created_ids = []

    try:
        _seed_test_docs(today)

        # 1. B2C Simplified (388 REPORTING), B2B Standard (388 CLEARANCE) & Credit Note (381 REPORTING)
        b2c = issue_zatca_phase2_invoice({"doc_type": "388", "doc_id": _ORD_B2C, "submission_mode": "REPORTING"})
        created_ids.append(b2c["id"])
        assert b2c["zatca_status"] == "REPORTED" and int(b2c["icv"]) == pre_icv + 1
        qr_b2c = decode_zatca_phase2_qr(b2c["qr_phase2_tlv"])
        assert qr_b2c["present_tags"] == [1, 2, 3, 4, 5, 6, 7, 8, 9] and qr_b2c["total_with_vat"] == "1150.00"
        assert verify_signed_invoice_xml(b2c["xml_signed"], b2c["invoice_hash"], b2c["qr_phase2_tlv"])["valid"]

        b2b = issue_zatca_phase2_invoice({
            "doc_type": "388", "doc_id": _ORD_B2B, "submission_mode": "CLEARANCE",
            "buyer": {"name": "Riyadh Retail LLC", "vat_number": "310555666700003"},
        })
        created_ids.append(b2b["id"])
        assert b2b["zatca_status"] == "CLEARED" and b2b["xml_cleared"] and b2b["previous_invoice_hash"] == b2c["invoice_hash"]

        cn = issue_zatca_phase2_invoice({"doc_type": "381", "doc_id": _NOTE_CN, "submission_mode": "REPORTING"})
        created_ids.append(cn["id"])
        assert cn["zatca_status"] == "REPORTED" and cn["previous_invoice_hash"] == b2b["invoice_hash"]
        assert ET.fromstring(cn["xml_signed"]).findtext(f".//{{{NS_CBC}}}InvoiceTypeCode") == "381"

        # 2. Concurrent ICV/PIH Chain Stress Test (6 parallel orders -> zero gaps, zero forks)
        with ThreadPoolExecutor(max_workers=4) as pool:
            conc_rows = list(pool.map(
                lambda oid: issue_zatca_phase2_invoice({"doc_type": "388", "doc_id": oid, "submission_mode": "REPORTING"}),
                _ORD_CONC,
            ))
        created_ids.extend(r["id"] for r in conc_rows)
        conc_icvs = sorted(int(r["icv"]) for r in conc_rows)
        assert conc_icvs == list(range(pre_icv + 4, pre_icv + 10)), f"Concurrent ICV gap/fork: {conc_icvs}"

        # 3. Retry -> Dead-Letter Gateway Fault Simulation (HTTP 503 outside DB lock)
        fail_503 = lambda _m, _p: {"http_status": 503, "error": "Simulated ZATCA 503 outage"}
        dlq = issue_zatca_phase2_invoice(
            {"doc_type": "388", "doc_id": _ORD_DLQ, "submission_mode": "REPORTING", "max_retries": 2},
            transport_fn=fail_503,
        )
        created_ids.append(dlq["id"])
        assert dlq["zatca_status"] == "RETRY_PENDING" and int(dlq["retry_count"]) == 1
        with get_db_cursor(commit=True) as cur:
            cur.execute("UPDATE public.zatca_invoice_chain SET next_retry_at = NULL WHERE id = %s;", (dlq["id"],))
        retried = retry_pending_zatca_invoices(limit=10, max_retries=2, transport_fn=fail_503)
        assert any(r["id"] == dlq["id"] and r["zatca_status"] == "DEAD_LETTER" for r in retried["results"])

        # 4. Full Chain Integrity + SQL Immutability Guards + RLS Tenant Isolation
        full_chk = verify_zatca_chain_integrity(verify_xml_crypto=True)
        assert full_chk["valid"] and full_chk["total_count"] == pre_cnt + 10, f"Chain invalid: {full_chk}"

        del_blk = upd_blk = False
        try:
            with get_db_cursor(commit=True) as cur:
                cur.execute("DELETE FROM public.zatca_invoice_chain WHERE id = %s;", (b2c["id"],))
        except psycopg2.Error:
            del_blk = True
        try:
            with get_db_cursor(commit=True) as cur:
                cur.execute("UPDATE public.zatca_invoice_chain SET invoice_hash = 'TAMPERED' WHERE id = %s;", (b2c["id"],))
        except psycopg2.Error:
            upd_blk = True
        assert del_blk and upd_blk, f"Immutability guard failed: del={del_blk}, upd={upd_blk}"

        with get_db_cursor(commit=False, system_bypass=True) as cur:
            cur.execute("SET LOCAL ROLE lp_app_tenant;")
            cur.execute("SET LOCAL app.current_tenant_id = 'TENANT-ISOLATION-CHECK';")
            cur.execute("SELECT COUNT(*) AS cnt FROM public.zatca_invoice_chain;")
            assert int(cur.fetchone()["cnt"]) == 0, "RLS isolation breach on zatca_invoice_chain!"
    finally:
        _cleanup_test_docs(created_ids)

    post_chain = verify_zatca_chain_integrity(verify_xml_crypto=False)
    assert post_chain["valid"] and post_chain["total_count"] == pre_cnt, f"ZERO_POLLUTION drift: {post_chain}"
    return "UBL2.1(388_B2C/B2B+381+383+S/E/Z)+ECDSA(secp256k1/p256)+QR(1..9)+ConcurrentICV(6/6)+Retry/DLQ+RLS+ZERO_POLLUTION=True"
