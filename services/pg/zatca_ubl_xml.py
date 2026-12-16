# services/pg/zatca_ubl_xml.py
# Wave 40 (ZATCA3): UBL 2.1 XML Generator for KSA ZATCA Phase 2 (388 B2B/B2C, 381 Credit, 383 Debit)
# Architectural Standards: Strictly <= 220 lines, Zero-Float Decimal Math, Standard Library C14N

from decimal import Decimal, ROUND_HALF_UP
import xml.etree.ElementTree as ET
from .decimal_math import DEC_0, to_dec

NS_INV = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
NS_CAC = "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
NS_CBC = "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
NS_EXT = "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2"
NS_DS = "http://www.w3.org/2000/09/xmldsig#"
NS_XADES = "http://uri.etsi.org/01903/v1.3.2#"

for _pfx, _uri in (
    ("", NS_INV), ("cac", NS_CAC), ("cbc", NS_CBC),
    ("ext", NS_EXT), ("ds", NS_DS), ("xades", NS_XADES),
):
    ET.register_namespace(_pfx, _uri)

_CAT_PREFIX = {"S": ("S", Decimal("15.00")), "Z": ("Z", Decimal("0.00")), "E": ("E", Decimal("0.00"))}
_EXEMPT_REASON = {
    "Z": ("VATEX-SA-32", "Export of goods or zero-rated supply"),
    "E": ("VATEX-SA-29", "Exempt supply under ZATCA VAT regulations"),
}
_SUBTYPE_MAP = {"CLEARANCE": "0100000", "REPORTING": "0200000"}
_Q2 = Decimal("0.01")


def fmt_dec2(val) -> str:
    return str(to_dec(val).quantize(_Q2, rounding=ROUND_HALF_UP))


def _sub(parent, ns: str, tag: str, text=None, attrib=None):
    el = ET.SubElement(parent, f"{{{ns}}}{tag}", attrib or {})
    if text is not None:
        el.text = str(text)
    return el


def _normalize_line_tax(raw_cat, raw_rate):
    key = (str(raw_cat or "S").strip().upper() or "S")[:1]
    code, def_pct = _CAT_PREFIX.get(key, ("S", Decimal("15.00")))
    rate = to_dec(raw_rate) if raw_rate not in (None, "") else None
    pct = def_pct if rate is None else ((rate * Decimal("100")) if rate <= Decimal("1") else rate)
    if pct == DEC_0 and code == "S":
        code = "Z"
    return code, pct.quantize(_Q2, rounding=ROUND_HALF_UP)


def _add_party(parent, tag_name: str, party: dict):
    wrap = _sub(parent, NS_CAC, tag_name)
    p = _sub(wrap, NS_CAC, "Party")
    crn = str(party.get("crn") or "").strip()
    if crn:
        pid = _sub(p, NS_CAC, "PartyIdentification")
        _sub(pid, NS_CBC, "ID", crn, {"schemeID": "CRN"})
    addr = _sub(p, NS_CAC, "PostalAddress")
    _sub(addr, NS_CBC, "StreetName", party.get("street") or party.get("address") or "Main Street")
    _sub(addr, NS_CBC, "BuildingNumber", party.get("building_no") or "1000")
    _sub(addr, NS_CBC, "CitySubdivisionName", party.get("district") or "Central")
    _sub(addr, NS_CBC, "CityName", party.get("city") or "Riyadh")
    _sub(addr, NS_CBC, "PostalZone", party.get("postal_code") or "12211")
    ctry = _sub(addr, NS_CAC, "Country")
    _sub(ctry, NS_CBC, "IdentificationCode", party.get("country_code") or "SA")
    vat_no = str(party.get("vat_number") or "").strip()
    if vat_no:
        ts = _sub(p, NS_CAC, "PartyTaxScheme")
        _sub(ts, NS_CBC, "CompanyID", vat_no)
        _sub(_sub(ts, NS_CAC, "TaxScheme"), NS_CBC, "ID", "VAT")
    legal = _sub(p, NS_CAC, "PartyLegalEntity")
    _sub(legal, NS_CBC, "RegistrationName", party.get("name") or "Little Princesses")


def _build_tax_buckets(lines: list) -> tuple[list, dict, Decimal, Decimal]:
    norm_lines, buckets, net_sum, tax_sum = [], {}, DEC_0, DEC_0
    for idx, ln in enumerate(lines, start=1):
        qty = to_dec(ln.get("quantity") or 1)
        qty = qty if qty > DEC_0 else Decimal("1")
        net = to_dec(ln.get("line_net") if ln.get("line_net") not in (None, "") else ln.get("total_price"))
        unit_p = to_dec(ln.get("unit_price")) if ln.get("unit_price") not in (None, "") else (net / qty)
        net = (qty * unit_p).quantize(_Q2, rounding=ROUND_HALF_UP) if net <= DEC_0 else net.quantize(_Q2, rounding=ROUND_HALF_UP)
        code, pct = _normalize_line_tax(ln.get("tax_category"), ln.get("tax_rate"))
        raw_tax = ln.get("tax_amount")
        line_tax = to_dec(raw_tax).quantize(_Q2, rounding=ROUND_HALF_UP) if raw_tax not in (None, "") else (
            (net * pct / Decimal("100")).quantize(_Q2, rounding=ROUND_HALF_UP)
        )
        norm_lines.append({
            "idx": idx, "name": str(ln.get("name") or f"Item-{idx}"),
            "qty": qty, "unit_price": unit_p.quantize(_Q2, rounding=ROUND_HALF_UP),
            "net": net, "tax": line_tax, "gross": (net + line_tax).quantize(_Q2, rounding=ROUND_HALF_UP),
            "code": code, "pct": pct,
        })
        bkey = (code, pct)
        cur_net, cur_tax = buckets.get(bkey, (DEC_0, DEC_0))
        buckets[bkey] = (cur_net + net, cur_tax + line_tax)
        net_sum += net
        tax_sum += line_tax
    return norm_lines, buckets, net_sum.quantize(_Q2, rounding=ROUND_HALF_UP), tax_sum.quantize(_Q2, rounding=ROUND_HALF_UP)


def build_ubl21_invoice_xml(doc: dict) -> tuple[str, dict]:
    """Builds a ZATCA Phase 2 UBL 2.1 XML document and returns (canonical_xml_str, totals_dict)."""
    doc_type = str(doc.get("doc_type") or "388").strip()
    if doc_type not in ("388", "381", "383"):
        raise ValueError(f"Unsupported ZATCA UBL document type: {doc_type}")
    mode = str(doc.get("submission_mode") or "REPORTING").strip().upper()
    subtype = _SUBTYPE_MAP.get(mode)
    if not subtype:
        raise ValueError(f"Unsupported submission_mode: {mode}")

    currency = str(doc.get("currency") or "SAR").strip().upper()
    tax_currency = str(doc.get("tax_currency") or "SAR").strip().upper()
    norm_lines, buckets, net_sum, tax_sum = _build_tax_buckets(doc.get("lines") or [])
    if not norm_lines:
        raise ValueError("UBL 2.1 invoice requires at least one line item.")
    payable = (net_sum + tax_sum).quantize(_Q2, rounding=ROUND_HALF_UP)

    root = ET.Element(f"{{{NS_INV}}}Invoice")
    _sub(root, NS_CBC, "ProfileID", "reporting:1.0")
    _sub(root, NS_CBC, "ID", doc["doc_no"])
    _sub(root, NS_CBC, "UUID", doc["invoice_uuid"])
    _sub(root, NS_CBC, "IssueDate", doc["issue_date"])
    _sub(root, NS_CBC, "IssueTime", doc["issue_time"])
    _sub(root, NS_CBC, "InvoiceTypeCode", doc_type, {"name": subtype})
    _sub(root, NS_CBC, "DocumentCurrencyCode", currency)
    _sub(root, NS_CBC, "TaxCurrencyCode", tax_currency)

    if doc_type in ("381", "383"):
        iref = _sub(_sub(root, NS_CAC, "BillingReference"), NS_CAC, "InvoiceDocumentReference")
        _sub(iref, NS_CBC, "ID", doc.get("billing_reference_id") or doc["doc_no"])

    icv_ref = _sub(root, NS_CAC, "AdditionalDocumentReference")
    _sub(icv_ref, NS_CBC, "ID", "ICV")
    _sub(icv_ref, NS_CBC, "UUID", str(doc["icv"]))

    pih_ref = _sub(root, NS_CAC, "AdditionalDocumentReference")
    _sub(pih_ref, NS_CBC, "ID", "PIH")
    pih_att = _sub(pih_ref, NS_CAC, "Attachment")
    _sub(pih_att, NS_CBC, "EmbeddedDocumentBinaryObject", doc["previous_invoice_hash"], {"mimeCode": "text/plain"})

    _add_party(root, "AccountingSupplierParty", doc.get("seller") or {})
    _add_party(root, "AccountingCustomerParty", doc.get("buyer") or {})

    pm = _sub(root, NS_CAC, "PaymentMeans")
    _sub(pm, NS_CBC, "PaymentMeansCode", str(doc.get("payment_means_code") or "10"))
    if doc_type in ("381", "383"):
        _sub(pm, NS_CBC, "InstructionNote", doc.get("instruction_note") or "Tax adjustment note")

    _sub(_sub(root, NS_CAC, "TaxTotal"), NS_CBC, "TaxAmount", fmt_dec2(tax_sum), {"currencyID": tax_currency})

    tt = _sub(root, NS_CAC, "TaxTotal")
    _sub(tt, NS_CBC, "TaxAmount", fmt_dec2(tax_sum), {"currencyID": currency})
    for (code, pct), (b_net, b_tax) in sorted(buckets.items()):
        st = _sub(tt, NS_CAC, "TaxSubtotal")
        _sub(st, NS_CBC, "TaxableAmount", fmt_dec2(b_net), {"currencyID": currency})
        _sub(st, NS_CBC, "TaxAmount", fmt_dec2(b_tax), {"currencyID": currency})
        tc = _sub(st, NS_CAC, "TaxCategory")
        _sub(tc, NS_CBC, "ID", code)
        _sub(tc, NS_CBC, "Percent", fmt_dec2(pct))
        if code in _EXEMPT_REASON:
            _sub(tc, NS_CBC, "TaxExemptionReasonCode", _EXEMPT_REASON[code][0])
            _sub(tc, NS_CBC, "TaxExemptionReason", _EXEMPT_REASON[code][1])
        _sub(_sub(tc, NS_CAC, "TaxScheme"), NS_CBC, "ID", "VAT")

    lmt = _sub(root, NS_CAC, "LegalMonetaryTotal")
    for tag, val in (
        ("LineExtensionAmount", net_sum), ("TaxExclusiveAmount", net_sum),
        ("TaxInclusiveAmount", payable), ("PayableAmount", payable),
    ):
        _sub(lmt, NS_CBC, tag, fmt_dec2(val), {"currencyID": currency})

    for ln in norm_lines:
        il = _sub(root, NS_CAC, "InvoiceLine")
        _sub(il, NS_CBC, "ID", str(ln["idx"]))
        _sub(il, NS_CBC, "InvoicedQuantity", fmt_dec2(ln["qty"]), {"unitCode": "PCE"})
        _sub(il, NS_CBC, "LineExtensionAmount", fmt_dec2(ln["net"]), {"currencyID": currency})
        lt = _sub(il, NS_CAC, "TaxTotal")
        _sub(lt, NS_CBC, "TaxAmount", fmt_dec2(ln["tax"]), {"currencyID": currency})
        _sub(lt, NS_CBC, "RoundingAmount", fmt_dec2(ln["gross"]), {"currencyID": currency})
        item = _sub(il, NS_CAC, "Item")
        _sub(item, NS_CBC, "Name", ln["name"])
        ctc = _sub(item, NS_CAC, "ClassifiedTaxCategory")
        _sub(ctc, NS_CBC, "ID", ln["code"])
        _sub(ctc, NS_CBC, "Percent", fmt_dec2(ln["pct"]))
        _sub(_sub(ctc, NS_CAC, "TaxScheme"), NS_CBC, "ID", "VAT")
        _sub(_sub(il, NS_CAC, "Price"), NS_CBC, "PriceAmount", fmt_dec2(ln["unit_price"]), {"currencyID": currency})

    c14n_xml = ET.canonicalize(ET.tostring(root, encoding="unicode"), strip_text=False)
    return c14n_xml, {"net": fmt_dec2(net_sum), "vat": fmt_dec2(tax_sum), "total": fmt_dec2(payable)}
