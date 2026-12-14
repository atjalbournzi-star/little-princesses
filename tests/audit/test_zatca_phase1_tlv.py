"""
tests/audit/test_zatca_phase1_tlv.py
Wave 20A Audit Test (ZATCA1): ZATCA Phase 1 TLV Base64 Encoding/Decoding,
Company Tax Profile Schema, VAT Rate Constraint & Settings Contract (Zero DB Pollution).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / "erp_core" / ".env")
load_dotenv(ROOT / ".env")

from services.pg.db_pool import get_db_cursor
from services.pg.pg_system import get_system_settings
from services.pg.zatca_tlv import decode_zatca_tlv, encode_zatca_tlv

GOLDEN_SELLER = "مؤسسة ليتل برنسس للأزياء"
GOLDEN_VAT_NO = "310122393500003"
GOLDEN_TS = "2026-12-14T16:30:00Z"
GOLDEN_TOTAL = "1150"
GOLDEN_VAT = "150"
GOLDEN_B64 = (
    "AS3Zhdik2LPYs9ipINmE2YrYqtmEINio2LHZhtiz2LMg2YTZhNij2LLZitin2KEC"
    "DzMxMDEyMjM5MzUwMDAwMwMUMjAyNi0xMi0xNFQxNjozMDowMFoEBzExNTAuMDAFBjE1MC4wMA=="
)


def test_zatca_tlv_golden_vector_and_rounding():
    b64 = encode_zatca_tlv(GOLDEN_SELLER, GOLDEN_VAT_NO, GOLDEN_TS, GOLDEN_TOTAL, GOLDEN_VAT)
    assert b64 == GOLDEN_B64, f"Golden TLV mismatch: {b64}"

    dec = decode_zatca_tlv(b64)
    assert dec["seller_name"] == GOLDEN_SELLER
    assert dec["vat_number"] == GOLDEN_VAT_NO
    assert dec["timestamp"] == GOLDEN_TS
    assert dec["total_with_vat"] == "1150.00"
    assert dec["vat_amount"] == "150.00"

    b64_round = encode_zatca_tlv("LP", "300000000000003", GOLDEN_TS, "100.456", "15.065")
    dec_round = decode_zatca_tlv(b64_round)
    assert dec_round["total_with_vat"] == "100.46"
    assert dec_round["vat_amount"] == "15.07"


def test_company_tax_profile_schema_and_constraint():
    required_cols = {"tax_number", "commercial_register", "vat_enabled", "default_vat_rate"}
    with get_db_cursor(commit=False, system_bypass=True) as cur:
        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'company_profile';
            """
        )
        present = {r["column_name"] for r in cur.fetchall()}
        missing = required_cols - present
        assert not missing, f"Missing Wave 20A columns in company_profile: {missing}"

        cur.execute(
            """
            SELECT conname
            FROM pg_constraint
            WHERE conrelid = 'public.company_profile'::regclass
              AND conname = 'chk_company_profile_vat_rate_valid';
            """
        )
        assert cur.fetchone() is not None, "Missing chk_company_profile_vat_rate_valid constraint"


def test_system_settings_exposes_tax_profile_fields():
    res = get_system_settings()
    comp = (res or {}).get("company") or {}
    for key in ("tax_number", "commercial_register", "vat_enabled", "default_vat_rate"):
        assert key in comp, f"Missing key '{key}' in get_system_settings()['company']"
    assert isinstance(comp["vat_enabled"], bool)
    assert 0.0 <= float(comp["default_vat_rate"]) <= 1.0


def run_zatca1_tlv_qr_and_tax_profile():
    test_zatca_tlv_golden_vector_and_rounding()
    test_company_tax_profile_schema_and_constraint()
    test_system_settings_exposes_tax_profile_fields()
    return "TLV golden vector + Arabic UTF-8 roundtrip + company_profile tax schema & settings contract verified"


if __name__ == "__main__":
    print("[PASS] ZATCA1:", run_zatca1_tlv_qr_and_tax_profile())
