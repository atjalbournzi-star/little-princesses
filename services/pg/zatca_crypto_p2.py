# services/pg/zatca_crypto_p2.py
# Wave 40 (ZATCA3): C14N Invoice Hashing, ECDSA X.509 (CSID) XMLDSig/XAdES-BES & Phase 2 QR TLV (Tags 1..9)
# Architectural Standards: Strictly <= 220 lines, Zero Hardcoded Secrets, cryptography 50.x + Stdlib C14N

import base64
import datetime
import hashlib
import os
import xml.etree.ElementTree as ET
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.x509.oid import NameOID
from .zatca_ubl_xml import NS_CAC, NS_CBC, NS_DS, NS_EXT, NS_XADES, fmt_dec2

INITIAL_PIH = base64.b64encode(hashlib.sha256(b"0").hexdigest().encode("utf-8")).decode("ascii")
_CURVE_MAP = {"secp256k1": ec.SECP256K1(), "prime256v1": ec.SECP256R1(), "secp256r1": ec.SECP256R1()}
_CSID_CACHE = {}


def get_or_create_csid(curve_name: str = "secp256k1") -> tuple:
    """Loads CSID (private_key, x509_cert) from base64 env vars or generates an ephemeral sandbox CSID."""
    cname = (curve_name or "secp256k1").strip().lower()
    if cname not in _CURVE_MAP:
        raise ValueError(f"Unsupported ECDSA curve: {curve_name}")
    cert_b64 = os.environ.get("ZATCA_CSID_CERT_DER_B64", "").strip()
    key_b64 = os.environ.get("ZATCA_CSID_KEY_DER_B64", "").strip()
    if cert_b64 and key_b64:
        cert = x509.load_der_x509_certificate(base64.b64decode(cert_b64))
        key = serialization.load_der_private_key(base64.b64decode(key_b64), password=None)
        return key, cert
    if cname in _CSID_CACHE:
        return _CSID_CACHE[cname]
    priv = ec.generate_private_key(_CURVE_MAP[cname])
    now = datetime.datetime.now(datetime.timezone.utc)
    subj = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "SA"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Little Princesses"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "E-Invoicing Sandbox"),
        x509.NameAttribute(NameOID.COMMON_NAME, f"LP-ZATCA-CSID-{cname}"),
    ])
    cert = (
        x509.CertificateBuilder()
        .subject_name(subj)
        .issuer_name(subj)
        .public_key(priv.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=365))
        .sign(priv, hashes.SHA256())
    )
    _CSID_CACHE[cname] = (priv, cert)
    return priv, cert


def _parse_xml_safe(xml_str: str) -> ET.Element:
    upper = (xml_str or '').upper()
    if '<!DOCTYPE' in upper or '<!ENTITY' in upper:
        raise ValueError('DTD and XML entity declarations are forbidden.')
    return ET.fromstring(xml_str)  # nosec B314


def strip_signature_nodes_and_c14n(xml_str: str) -> str:
    """Removes UBLExtensions, cac:Signature and QR AdditionalDocumentReference then applies C14N."""
    root = _parse_xml_safe(xml_str)
    for child in list(root):
        if child.tag in (f"{{{NS_EXT}}}UBLExtensions", f"{{{NS_CAC}}}Signature"):
            root.remove(child)
        elif child.tag == f"{{{NS_CAC}}}AdditionalDocumentReference":
            id_el = child.find(f"{{{NS_CBC}}}ID")
            if id_el is not None and (id_el.text or "").strip() == "QR":
                root.remove(child)
    return ET.canonicalize(ET.tostring(root, encoding="unicode"), strip_text=False)


def compute_invoice_hash(xml_str: str) -> tuple[bytes, str]:
    """Returns (raw_sha256_32bytes, base64_hash_44chars) over C14N XML excluding signature nodes."""
    digest = hashlib.sha256(strip_signature_nodes_and_c14n(xml_str).encode("utf-8")).digest()
    return digest, base64.b64encode(digest).decode("ascii")


def _tlv_raw(tag: int, raw: bytes) -> bytes:
    if len(raw) > 255:
        raise ValueError(f"TLV tag {tag} exceeds 255-byte limit ({len(raw)} bytes)")
    return bytes([tag, len(raw)]) + raw


def encode_zatca_phase2_qr(
    seller_name: str, vat_number: str, timestamp_iso: str,
    total_with_vat, vat_amount, invoice_hash_b64: str,
    ecdsa_sig_b64: str, public_key_der: bytes, cert_signature_bytes: bytes,
) -> str:
    """Encodes ZATCA Phase 2 TLV QR payload carrying Tags 1 through 9."""
    chunks = [
        _tlv_raw(1, str(seller_name or "").strip().encode("utf-8")),
        _tlv_raw(2, str(vat_number or "").strip().encode("utf-8")),
        _tlv_raw(3, str(timestamp_iso or "").strip().encode("utf-8")),
        _tlv_raw(4, fmt_dec2(total_with_vat).encode("utf-8")),
        _tlv_raw(5, fmt_dec2(vat_amount).encode("utf-8")),
        _tlv_raw(6, invoice_hash_b64.encode("utf-8")),
        _tlv_raw(7, ecdsa_sig_b64.encode("utf-8")),
        _tlv_raw(8, public_key_der),
        _tlv_raw(9, cert_signature_bytes),
    ]
    return base64.b64encode(b"".join(chunks)).decode("ascii")


def decode_zatca_phase2_qr(b64_payload: str) -> dict:
    """Decodes ZATCA Phase 2 TLV QR Base64 string into Tags 1..9 (UTF-8 for 1..7, raw bytes for 8..9)."""
    data = base64.b64decode(b64_payload.encode("ascii"))
    idx, raw_tags = 0, {}
    while idx + 2 <= len(data):
        tag, ln = data[idx], data[idx + 1]
        idx += 2
        if idx + ln > len(data):
            raise ValueError(f"Truncated TLV payload at tag {tag}")
        raw_tags[tag] = data[idx : idx + ln]
        idx += ln
    return {
        "seller_name": raw_tags.get(1, b"").decode("utf-8"),
        "vat_number": raw_tags.get(2, b"").decode("utf-8"),
        "timestamp": raw_tags.get(3, b"").decode("utf-8"),
        "total_with_vat": raw_tags.get(4, b"").decode("utf-8"),
        "vat_amount": raw_tags.get(5, b"").decode("utf-8"),
        "invoice_hash": raw_tags.get(6, b"").decode("utf-8"),
        "ecdsa_signature": raw_tags.get(7, b"").decode("utf-8"),
        "public_key_der": raw_tags.get(8, b""),
        "cert_signature": raw_tags.get(9, b""),
        "present_tags": sorted(raw_tags.keys()),
    }


def _build_ubl_extensions(inv_hash_b64: str, sig_b64: str, cert_b64: str, cert_hash_b64: str, ts_iso: str):
    exts = ET.Element(f"{{{NS_EXT}}}UBLExtensions")
    ext = ET.SubElement(exts, f"{{{NS_EXT}}}UBLExtension")
    ET.SubElement(ext, f"{{{NS_EXT}}}ExtensionURI").text = "urn:oasis:names:specification:ubl:dsig:enveloped:xades"
    sig = ET.SubElement(ET.SubElement(ext, f"{{{NS_EXT}}}ExtensionContent"), f"{{{NS_DS}}}Signature", {"Id": "signature"})
    si = ET.SubElement(sig, f"{{{NS_DS}}}SignedInfo")
    ET.SubElement(si, f"{{{NS_DS}}}CanonicalizationMethod", {"Algorithm": "http://www.w3.org/2006/12/xml-c14n11"})
    ET.SubElement(si, f"{{{NS_DS}}}SignatureMethod", {"Algorithm": "http://www.w3.org/2001/04/xmldsig-more#ecdsa-sha256"})
    ref = ET.SubElement(si, f"{{{NS_DS}}}Reference", {"Id": "invoiceSignedData", "URI": ""})
    ET.SubElement(ref, f"{{{NS_DS}}}DigestMethod", {"Algorithm": "http://www.w3.org/2001/04/xmlenc#sha256"})
    ET.SubElement(ref, f"{{{NS_DS}}}DigestValue").text = inv_hash_b64
    ET.SubElement(sig, f"{{{NS_DS}}}SignatureValue").text = sig_b64
    xd = ET.SubElement(ET.SubElement(sig, f"{{{NS_DS}}}KeyInfo"), f"{{{NS_DS}}}X509Data")
    ET.SubElement(xd, f"{{{NS_DS}}}X509Certificate").text = cert_b64
    qp = ET.SubElement(ET.SubElement(sig, f"{{{NS_DS}}}Object"), f"{{{NS_XADES}}}QualifyingProperties", {"Target": "signature"})
    ssp = ET.SubElement(ET.SubElement(qp, f"{{{NS_XADES}}}SignedProperties", {"Id": "xadesSignedProperties"}), f"{{{NS_XADES}}}SignedSignatureProperties")
    ET.SubElement(ssp, f"{{{NS_XADES}}}SigningTime").text = ts_iso
    cd = ET.SubElement(ET.SubElement(ET.SubElement(ssp, f"{{{NS_XADES}}}SigningCertificate"), f"{{{NS_XADES}}}Cert"), f"{{{NS_XADES}}}CertDigest")
    ET.SubElement(cd, f"{{{NS_DS}}}DigestMethod", {"Algorithm": "http://www.w3.org/2001/04/xmlenc#sha256"})
    ET.SubElement(cd, f"{{{NS_DS}}}DigestValue").text = cert_hash_b64
    return exts


def sign_ubl_invoice(xml_unsigned: str, meta: dict, curve_name: str = "secp256k1") -> dict:
    """Hashes C14N XML, signs with ECDSA X.509 CSID, embeds XMLDSig/XAdES + QR (Tags 1..9)."""
    priv, cert = get_or_create_csid(curve_name)
    digest_bytes, inv_hash_b64 = compute_invoice_hash(xml_unsigned)
    sig_b64 = base64.b64encode(priv.sign(digest_bytes, ec.ECDSA(utils.Prehashed(hashes.SHA256())))).decode("ascii")

    cert_b64 = base64.b64encode(cert.public_bytes(serialization.Encoding.DER)).decode("ascii")
    cert_hash_b64 = base64.b64encode(hashlib.sha256(cert_b64.encode("ascii")).hexdigest().encode("utf-8")).decode("ascii")
    pub_der = cert.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    qr_tlv = encode_zatca_phase2_qr(
        meta["seller_name"], meta["vat_number"], meta["timestamp_iso"],
        meta["total_with_vat"], meta["vat_amount"],
        inv_hash_b64, sig_b64, pub_der, cert.signature,
    )

    root = _parse_xml_safe(xml_unsigned)
    root.insert(0, _build_ubl_extensions(inv_hash_b64, sig_b64, cert_b64, cert_hash_b64, meta["timestamp_iso"]))
    qr_ref = ET.Element(f"{{{NS_CAC}}}AdditionalDocumentReference")
    ET.SubElement(qr_ref, f"{{{NS_CBC}}}ID").text = "QR"
    ET.SubElement(ET.SubElement(qr_ref, f"{{{NS_CAC}}}Attachment"), f"{{{NS_CBC}}}EmbeddedDocumentBinaryObject", {"mimeCode": "text/plain"}).text = qr_tlv
    cac_sig = ET.Element(f"{{{NS_CAC}}}Signature")
    ET.SubElement(cac_sig, f"{{{NS_CBC}}}ID").text = "urn:oasis:names:specification:ubl:signature:Invoice"
    ET.SubElement(cac_sig, f"{{{NS_CBC}}}SignatureMethod").text = "urn:oasis:names:specification:ubl:dsig:enveloped:xades"

    insert_at = next((i for i, c in enumerate(list(root)) if c.tag == f"{{{NS_CAC}}}AccountingSupplierParty"), len(root))
    root.insert(insert_at, qr_ref)
    root.insert(insert_at + 1, cac_sig)

    return {
        "invoice_hash": inv_hash_b64,
        "ecdsa_signature": sig_b64,
        "qr_phase2_tlv": qr_tlv,
        "xml_signed": ET.canonicalize(ET.tostring(root, encoding="unicode"), strip_text=False),
        "curve": curve_name,
    }


def verify_signed_invoice_xml(xml_signed: str, expected_hash: str = None, expected_qr: str = None) -> dict:
    """Verifies C14N SHA-256 digest, embedded X.509 ECDSA signature and QR Tags 1..9 parity."""
    root = _parse_xml_safe(xml_signed)
    digest_bytes, computed_hash = compute_invoice_hash(xml_signed)
    sig_val = root.findtext(f".//{{{NS_DS}}}SignatureValue") or ""
    cert_b64 = root.findtext(f".//{{{NS_DS}}}X509Certificate") or ""
    emb_hash = root.findtext(f".//{{{NS_DS}}}Reference/{{{NS_DS}}}DigestValue") or ""
    if not (sig_val and cert_b64 and emb_hash):
        return {"valid": False, "reason": "missing_xmldsig_elements"}
    if emb_hash != computed_hash or (expected_hash and computed_hash != expected_hash):
        return {"valid": False, "reason": "invoice_hash_mismatch"}
    cert = x509.load_der_x509_certificate(base64.b64decode(cert_b64))
    try:
        cert.public_key().verify(base64.b64decode(sig_val), digest_bytes, ec.ECDSA(utils.Prehashed(hashes.SHA256())))
    except Exception:
        return {"valid": False, "reason": "ecdsa_signature_invalid"}
    if expected_qr:
        qr = decode_zatca_phase2_qr(expected_qr)
        pub_der = cert.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        if qr["present_tags"] != [1, 2, 3, 4, 5, 6, 7, 8, 9]:
            return {"valid": False, "reason": "qr_tags_incomplete"}
        if qr["invoice_hash"] != computed_hash or qr["ecdsa_signature"] != sig_val:
            return {"valid": False, "reason": "qr_crypto_mismatch"}
        if qr["public_key_der"] != pub_der or qr["cert_signature"] != cert.signature:
            return {"valid": False, "reason": "qr_cert_mismatch"}
    return {"valid": True, "computed_hash": computed_hash}
