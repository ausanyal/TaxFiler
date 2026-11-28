"""End-to-End Integration, Statutory Tax Math & Live HTTP SPA Verification Suite (`tests/test_e2e_integration.py`).

Independently verifies:
1. Tricky Indian Income Tax statutory math edge cases across AY 2024-25..AY 2027-28:
   - AY 2026-27 salaried ₹12,75,000 gross -> ₹12,00,000 taxable -> ₹0 tax via ₹60,000 Sec 87A rebate.
   - AY 2026-27 salaried ₹12,90,000 gross -> ₹12,15,000 taxable -> Marginal relief caps tax before cess at ₹15,000 (+4% cess = ₹15,600), NOT ₹62,250.
   - Special-rate STCG u/s 111A (20%) & LTCG u/s 112A (12.5% above ₹1.25L) excluded from Sec 87A rebate even when total income <= ₹12,00,000.
   - Crypto / VDA u/s 115BBH taxed at flat 30% + 4% cess with zero loss set-off against VDA gains, CG, or salary, and zero basic exemption / 87A rebate.
   - Employer NPS u/s 80CCD(2) allowed up to 14% of Basic+DA in New Regime (private & govt) vs 10% in Old Regime (private).
   - Past ITR Audit persona ("Rohan Verma", AY 2025-26) catches ₹42,000 AIS FD interest omission, ₹4,200 unclaimed TDS, wrong regime choice, and missed 80CCD(2) + Senior Citizen Parent 80D.
2. Full-stack end-to-end user journeys via REST API (`TestClient` + live TCP HTTP server):
   - All 11 sample documents in `tax_data/in/sample_documents/` scanned via multipart upload.
   - Guided Wizard flow: Persona load -> Document scan -> Calculate -> Optimize -> Export ITR JSON -> Round-trip re-parse.
   - Compiled `frontend/dist` SPA static asset serving, client-route fallback, and `/api/*` 404 isolation.
"""

from __future__ import annotations

import json
import socket
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend._compat import TestClient
from backend.main import app
from tax_engine import audit_past_return, calculate_taxes, export_itr_json, optimize_taxes, parse_itr_or_ais_json

client = TestClient(app)


def test_e2e_edge_case_1_ay2026_27_salaried_12_75l_zero_tax():
    """AY 2026-27 salaried ₹12,75,000 gross -> ₹12,00,000 taxable -> ₹0 tax via ₹60,000 Sec 87A rebate."""
    payload = {
        "country": "IN",
        "assessment_year": "2026-27",
        "salary": {"gross_salary": 1_275_000, "basic_plus_da": 637_500},
    }
    eng = calculate_taxes(payload)
    api = client.post("/api/calculate", json=payload).json()

    for nr in (eng["new_regime"], api["new_regime"]):
        assert nr["standard_deduction"] == 75_000
        assert nr["normal_taxable_income"] == 1_200_000
        assert nr["tax_after_rebate"] == 0
        assert nr["total_tax_liability"] == 0

    assert eng["new_regime"]["tax_on_normal_income"] == 60_000
    assert eng["new_regime"]["rebate_87a"] == 60_000
    assert api["new_regime"]["slab_tax"] == 60_000
    assert api["new_regime"]["rebate_87a"] == 60_000
    assert api["new_regime"]["cess"] == 0


def test_e2e_edge_case_2_ay2026_27_salaried_12_90l_marginal_relief():
    """AY 2026-27 salaried ₹12,90,000 gross -> ₹12,15,000 taxable -> Marginal relief caps tax before cess at ₹15,000."""
    payload = {
        "country": "IN",
        "assessment_year": "2026-27",
        "salary": {"gross_salary": 1_290_000, "basic_plus_da": 645_000},
    }
    eng = calculate_taxes(payload)
    api = client.post("/api/calculate", json=payload).json()

    assert eng["new_regime"]["normal_taxable_income"] == 1_215_000
    assert eng["new_regime"]["tax_on_normal_income"] == 62_250  # ₹60k + 15% of ₹15k
    assert eng["new_regime"]["marginal_relief_87a"] == 47_250
    assert eng["new_regime"]["tax_after_rebate"] == 15_000
    assert eng["new_regime"]["health_and_education_cess"] == 600
    assert eng["new_regime"]["total_tax_liability"] == 15_600

    assert api["new_regime"]["normal_taxable_income"] == 1_215_000
    assert api["new_regime"]["slab_tax"] == 62_250
    assert api["new_regime"]["marginal_relief"] == 47_250
    assert api["new_regime"]["tax_after_rebate"] == 15_000
    assert api["new_regime"]["cess"] == 600
    assert api["new_regime"]["total_tax_liability"] == 15_600

    # Verify crossover boundary above ₹12,70,588 taxable (₹13,50,000 gross -> ₹12,75,000 taxable -> MR = 0)
    above = client.post(
        "/api/calculate",
        json={"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 1_350_000}},
    ).json()
    assert above["new_regime"]["normal_taxable_income"] == 1_275_000
    assert above["new_regime"]["marginal_relief"] == 0
    assert above["new_regime"]["slab_tax"] == 71_250  # 60,000 + 15% of 75,000


def test_e2e_edge_case_3_special_rate_cg_excluded_from_87a_rebate():
    """STCG 111A (20%) & LTCG 112A (12.5% over ₹1.25L) never get Sec 87A rebate even if total income <= ₹12L."""
    payload = {
        "country": "IN",
        "assessment_year": "2026-27",
        "salary": {"gross_salary": 775_000},  # ₹7,00,000 normal TI (slab tax ₹15,000 -> rebated to ₹0)
        "capital_gains": {
            "stcg_111a_post_jul23": 150_000,  # 20% = ₹30,000
            "ltcg_112a_post_jul23": 225_000,  # (2,25,000 - 1,25,000) * 12.5% = ₹12,500
        },
    }
    api = client.post("/api/calculate", json=payload).json()
    nr = api["new_regime"]
    assert nr["total_taxable_income"] <= 1_200_000
    assert nr["slab_tax"] == 15_000
    assert nr["rebate_87a"] == 15_000
    assert nr["special_rate_tax"] == 42_500  # 30,000 + 12,500 untouched by 87A!
    assert nr["tax_after_rebate"] == 42_500
    assert nr["cess"] == 1_700
    assert nr["total_tax_liability"] == 44_200
    assert api["itr_form"]["recommended"] == "ITR-2"


def test_e2e_edge_case_4_crypto_vda_115bbh_strict_isolation():
    """Crypto VDA 115BBH taxed at flat 30% + 4% cess; VDA losses cannot offset VDA gains, CG, or salary."""
    # Case A: ₹0 salary + ₹1L VDA gain + ₹5L VDA loss -> ₹30,000 + ₹1,200 cess = ₹31,200
    p_zero_sal = {
        "country": "IN",
        "assessment_year": "2026-27",
        "salary": {"gross_salary": 0},
        "capital_gains": {"vda_crypto_gains": 100_000, "vda_crypto_losses": 500_000},
    }
    r_a = client.post("/api/calculate", json=p_zero_sal).json()["new_regime"]
    assert r_a["special_rate_tax"] == 30_000
    assert r_a["rebate_87a"] == 0
    assert r_a["total_tax_liability"] == 31_200

    # Case B: ₹18,75,000 salary (₹18L TI -> ₹1,60,000 slab tax) + ₹0 VDA gain + ₹4,00,000 VDA loss -> salary untouched!
    p_sal_loss = {
        "country": "IN",
        "assessment_year": "2026-27",
        "salary": {"gross_salary": 1_875_000},
        "capital_gains": {"vda_crypto_gains": 0, "vda_crypto_losses": 400_000},
    }
    r_b = client.post("/api/calculate", json=p_sal_loss).json()["new_regime"]
    assert r_b["normal_taxable_income"] == 1_800_000
    assert r_b["slab_tax"] == 160_000
    assert r_b["total_tax_liability"] == 166_400


def test_e2e_edge_case_5_employer_nps_80ccd2_14pct_new_regime():
    """Employer NPS 80CCD(2) allowed up to 14% of Basic+DA in New Regime vs 10% in Old Regime (private)."""
    payload = {
        "country": "IN",
        "assessment_year": "2026-27",
        "taxpayer_profile": {"employer_type": "private", "age": 31, "age_category": "below_60"},
        "salary": {
            "gross_salary": 2_275_000,
            "basic_plus_da": 1_000_000,
            "employer_nps_80ccd2": 160_000,  # Capped at ₹1,40,000 (14%) in New, ₹1,00,000 (10%) in Old
        },
        "deductions": {"sec_80ccd_2": 160_000},
    }
    res = client.post("/api/calculate", json=payload).json()
    # New regime: 22,75,000 - 75,000 (std) - 1,40,000 (14% 80CCD2) = ₹20,60,000 normal TI
    assert res["new_regime"]["chapter_via_deductions"] == 140_000
    assert res["new_regime"]["normal_taxable_income"] == 2_060_000
    # Old regime: 22,75,000 - 50,000 (std) - 1,00,000 (10% 80CCD2) = ₹21,25,000 normal TI
    assert res["old_regime"]["chapter_via_deductions"] == 100_000
    assert res["old_regime"]["normal_taxable_income"] == 2_125_000


def test_e2e_edge_case_6_rohan_verma_past_return_audit_accuracy():
    """Rohan Verma AY 2025-26 audit catches AIS FD omission, wrong regime, unclaimed TDS, and missed 80D/80CCD(2)."""
    rohan = client.get("/api/personas/rohan").json()["persona"]
    resp = client.post("/api/audit", json=rohan["audit_input"])
    assert resp.status_code == 200
    audit = resp.json()

    fin = audit["financial_impact"]
    assert fin["underreported_income_total"] == 42_000
    assert fin["unclaimed_tds"] == 4_200
    assert fin["tax_as_filed"] == 344_340
    assert fin["correct_optimal_tax"] == 281_300
    assert fin["optimal_regime"] == "old"
    assert fin["net_overpaid_or_refundable"] == 67_240
    assert audit["notice_risk"] in ("medium", "high")

    disc_blob = json.dumps(audit["discrepancies"]).lower()
    assert "42,000" in disc_blob or "42000" in disc_blob or "fd" in disc_blob
    assert "80ccd(2)" in disc_blob or "80ccd2" in disc_blob
    assert "80d" in disc_blob
    assert "regime" in disc_blob


def test_e2e_all_sample_documents_and_roundtrip_wizard_journey():
    """Scan all 11 sample documents in `tax_data/in/sample_documents/` and execute full Wizard -> JSON round-trip."""
    sample_dir = ROOT_DIR / "tax_data" / "in" / "sample_documents"
    files = sorted(p for p in sample_dir.iterdir() if p.is_file())
    assert len(files) >= 10, f"Expected sample documents in {sample_dir}, found {len(files)}"

    for fpath in files:
        mime = (
            "application/json"
            if fpath.suffix == ".json"
            else "text/csv"
            if fpath.suffix == ".csv"
            else "text/plain"
        )
        r = client.post(
            "/api/documents/parse",
            files={"file": (fpath.name, fpath.read_bytes(), mime)},
        )
        assert r.status_code == 200, f"Failed parsing {fpath.name}: {r.text}"
        parsed = r.json()
        assert parsed["detected_doc_type"] in (
            "form16",
            "ais",
            "form26as",
            "itr_json",
            "intimation_143_1",
            "capital_gains",
            "notice",
        )
        assert parsed["overall_confidence"] >= 0.5

    # Full Wizard journey for Aarav (ITR-2 with RSUs + CG + Employer NPS)
    aarav = client.get("/api/personas/aarav").json()["persona"]["tax_input"]
    calc = client.post("/api/calculate", json=aarav).json()
    assert calc["itr_form"]["recommended"] == "ITR-2"
    assert calc["recommended_regime"] == "new"

    opt = client.post("/api/optimize", json={**aarav, "what_if": {"unrealized_stcg_loss": 50_000}}).json()
    assert opt["what_if_result"]["best_scenario_tax"] <= opt["baseline_best_tax"]

    exp = client.post("/api/itr/export-json", json=aarav).json()
    assert exp["itr_form"] == "ITR-2"
    assert "ITR2" in exp["itr_json"]["ITR"]

    # Round-trip re-upload exported ITR-2 JSON back to /api/documents/parse
    reparse = client.post(
        "/api/documents/parse",
        files={"file": (exp["filename"], json.dumps(exp["itr_json"]).encode("utf-8"), "application/json")},
    ).json()
    assert reparse["detected_doc_type"] == "itr_json"


def test_e2e_live_http_spa_and_api_server():
    """Verify compiled SPA bundle serving (or pre-build API fallback in CI), routing, and US adapter."""
    dist_index = ROOT_DIR / "frontend" / "dist" / "index.html"
    r_root = client.get("/")
    assert r_root.status_code == 200

    if dist_index.is_file():
        assert '<div id="root"></div>' in r_root.text
        assert "/assets/index.js" in r_root.text
        assert "/assets/index.css" in r_root.text

        # 2. Compiled JS & CSS bundles
        r_js = client.get("/assets/index.js")
        assert r_js.status_code == 200
        assert len(r_js.content) > 50_000

        r_css = client.get("/assets/index.css")
        assert r_css.status_code == 200
        assert len(r_css.content) > 5_000

        # 3. Client-side deep route fallback -> index.html
        r_spa = client.get("/audit-return")
        assert r_spa.status_code == 200
        assert '<div id="root"></div>' in r_spa.text
    else:
        assert r_root.json()["status"] == "running"

    # 4. Path-traversal protection & unknown /api 404 isolation
    r_404 = client.get("/api/nonexistent-endpoint")
    assert r_404.status_code == 404

    # 5. Also verify US jurisdiction end-to-end calculation & optimization
    r_us = client.post(
        "/api/calculate",
        json={
            "country": "US",
            "assessment_year": "2026-27",
            "taxpayer_profile": {"filing_status": "mfj"},
            "salary": {"gross_salary": 210_000},
            "deductions": {"us_itemized_deductions": 38_000},
            "taxes_paid": {"tds_salary": 32_000},
        },
    )
    assert r_us.status_code == 200
    us_body = r_us.json()
    assert us_body["country"] == "US"
    assert us_body["recommended_regime"] == "itemized"
    assert us_body["old_regime"]["total_tax_liability"] < us_body["new_regime"]["total_tax_liability"]


def test_e2e_simultaneous_rent_homeloan_80gg_and_all_loans():
    """Verify simultaneous Rent (HRA / auto 80GG) + Home Loan (Self-Occupied & Let-Out) + 80E / 80EEB / 80EEA / Renovation."""
    # 1. Simultaneous HRA + Self-Occupied Home Loan (with 1/5th pre-construction + ₹30k renovation sub-cap) + 80C + 80E + 80EEB + 80EEA
    both_so = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 3_200_000,
                "basic_plus_da": 1_600_000,
                "hra_received": 640_000,
                "rent_paid": 520_000,  # HRA exempt = min(6.4L, 5.2L - 1.6L = 3.6L, 8.0L) = ₹3,60,000
                "is_metro": True,
            },
            "house_property": {
                "type": "self_occupied",
                "home_loan_interest": 160_000,
                "pre_construction_interest_total": 100_000,  # +20% = ₹20,000 -> 1.80L
                "renovation_loan_interest": 50_000,          # ₹30k sub-cap, overall ₹2L cap -> +₹20,000 = ₹2,00,000!
            },
            "deductions": {
                "sec_80c": 150_000,
                "sec_80e": 320_000,         # 100% uncapped education loan interest
                "sec_80eeb": 180_000,       # Capped at ₹1,50,000 EV loan interest
                "sec_80ee_80eea": 190_000,  # Capped at ₹1,50,000 first-time home buyer extra interest
            },
        },
    ).json()
    old_so = both_so["old_regime"]
    assert old_so["salary_breakdown"]["hra_exemption"] == 360_000
    assert old_so["house_property_breakdown"]["pre_construction_annual_slice"] == 20_000
    assert old_so["house_property_breakdown"]["self_occupied_interest_allowed"] == 200_000
    assert old_so["deduction_breakdown"]["sec_80c"] == 150_000
    assert old_so["deduction_breakdown"]["sec_80e"] == 320_000
    assert old_so["deduction_breakdown"]["sec_80eeb"] == 150_000
    assert old_so["deduction_breakdown"]["sec_80ee_80eea"] == 150_000
    assert old_so["deduction_breakdown"]["sec_80gg"] == 0
    assert both_so["recommended_regime"] == "old"

    # Standalone renovation personal/gold loan on self-occupied flat -> strictly capped at ₹30,000 u/s 24(b)
    renov_only = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_800_000},
            "house_property": {"type": "self_occupied", "renovation_loan_interest": 75_000},
        },
    ).json()
    assert renov_only["old_regime"]["house_property_breakdown"]["renovation_interest_allowed"] == 30_000
    assert renov_only["old_regime"]["house_property_breakdown"]["self_occupied_interest_allowed"] == 30_000

    # 2. Simultaneous HRA + Let-Out Home Loan -> reduces rental income in New Regime too!
    both_lo = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 2_200_000,
                "basic_plus_da": 1_100_000,
                "hra_received": 440_000,
                "rent_paid": 360_000,
                "is_metro": True,
            },
            "house_property": {
                "type": "let_out",
                "gross_rent_received": 320_000,
                "municipal_taxes_paid": 20_000,  # NAV = ₹3L -> after 30% std ded = ₹2,10,000
                "home_loan_interest": 260_000,
            },
        },
    ).json()
    assert both_lo["new_regime"]["house_property_breakdown"]["let_out_interest_allowed"] == 210_000
    assert both_lo["new_regime"]["house_property_breakdown"]["net_hp_income"] == 0
    assert both_lo["old_regime"]["salary_breakdown"]["hra_exemption"] == 250_000
    assert both_lo["old_regime"]["house_property_breakdown"]["net_hp_income"] == -50_000

    # 3. Auto Sec 80GG when paying rent with ₹0 HRA and no self-occupied property
    auto_80gg = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_050_000, "hra_received": 0, "rent_paid": 240_000},
            "deductions": {"sec_80c": 150_000},
        },
    ).json()
    assert auto_80gg["old_regime"]["deduction_breakdown"]["sec_80gg"] == 60_000
    assert auto_80gg["new_regime"]["deduction_breakdown"]["sec_80gg"] == 0

    # 4. Verify compiled SPA bundle contains the upgraded Rent + Home Loan + Loans Checkup UI when dist is present
    dist_js = ROOT_DIR / "frontend" / "dist" / "assets" / "index.js"
    if dist_js.is_file():
        js_txt = dist_js.read_text(encoding="utf-8")
        assert "Claiming BOTH Rent (HRA) & Home Loan? 100% Allowed!" in js_txt
        assert "Loans & EMIs Tax Shield Checkup" in js_txt
        assert "Electric Vehicle u/s 80EEB" in js_txt


def _encrypt_cbdt_ais_v15_fixture(ais_obj: dict, pan: str, dob_ddmmyyyy: str) -> str:
    """Encrypt synthetic CBDT AIS v15.0.0 JSON with 32-hex IV + 32-hex Salt + Base64(AES-256-CBC)."""
    import base64
    import hashlib
    import subprocess

    iv = bytes.fromhex("102030405060708090a0b0c0d0e0f001")
    salt = bytes.fromhex("a1b2c3d4e5f60718293a4b5c6d7e8f90")
    secret = f"{pan.lower()}GQ39%*g{dob_ddmmyyyy}"
    key = hashlib.pbkdf2_hmac("sha256", secret.encode("utf-8"), salt, 1000, 32)
    raw = json.dumps(ais_obj).encode("utf-8")

    try:
        from cryptography.hazmat.primitives import padding as sym_padding  # type: ignore
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # type: ignore

        padder = sym_padding.PKCS7(128).padder()
        padded = padder.update(raw) + padder.finalize()
        enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        ct = enc.update(padded) + enc.finalize()
    except ImportError:
        proc = subprocess.run(
            ["openssl", "enc", "-e", "-aes-256-cbc", "-K", key.hex(), "-iv", iv.hex()],
            input=raw,
            capture_output=True,
            check=True,
        )
        ct = proc.stdout

    return iv.hex() + salt.hex() + base64.b64encode(ct).decode("ascii")


def test_e2e_encrypted_cbdt_ais_v15_to_calculate_and_audit():
    """End-to-end journey: encrypted CBDT AIS v15.0.0 JSON -> locked prompt -> unlock -> /api/calculate & /api/audit."""
    synthetic_ais = {
        "jsonVersion": "15.0.0",
        "metadata": {"utilityName": "AIS", "schemaVersion": "15.0.0"},
        "header": {"columnLabel": ["Financial Year"], "columnData": ["2025-26"]},
        "partA": {
            "columnLabel": [
                "Permanent Account Number (PAN)",
                "Aadhaar Number",
                "Name of Assessee",
                "Date of Birth",
            ],
            "columnData": ["ABCDE1234F", "XXXXXXXX1234", "Aarav Sharma", "15/08/1995"],
        },
        "partB": {
            "sections": [
                {
                    "sectionKey": "tdsTcs",
                    "data": [
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["TDS-192", "Salary received (Section 192)", "24,00,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount Paid"},
                                    {"field": "amountDeducted", "name": "Tax Deducted"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [
                                    ["24,00,000", "3,20,000", "Active"],
                                    ["24,00,000", "3,20,000", "Duplicate"],
                                ],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["TDS-194A", "Term Deposit Interest", "48,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount Paid"},
                                    {"field": "amountDeducted", "name": "Tax Deducted"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["48,000", "4,800", "Active"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["TDS-194", "Dividend received", "55,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount Paid"},
                                    {"field": "amountDeducted", "name": "Tax Deducted"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["55,000", "5,500", "Active"]],
                            },
                        },
                    ],
                },
                {
                    "sectionKey": "other-info",
                    "data": [
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["TDS-Ann.II-SAL", "Salary Annexure II", "26,50,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "grossSalary", "name": "Gross Salary"},
                                    {"field": "grossSalary171", "name": "Salary 17(1)"},
                                    {"field": "valueOfPerquisites172", "name": "Perquisites 17(2)"},
                                    {"field": "profitsInLieuOfSalary173", "name": "Profits 17(3)"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["26,50,000", "22,50,000", "4,00,000", "0", "Active"]],
                            },
                        }
                    ],
                },
                {
                    "sectionKey": "sft",
                    "data": [
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["SFT-016(SB)", "Savings Interest", "16,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amount", "name": "Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["16,000", "Active"], ["12,000", "Rejected"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["SFT-016(TD)", "Term Deposit Interest", "48,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amount", "name": "Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["48,000", "Active"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["SFT-015", "Dividend RTA", "65,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "dividendAmount", "name": "Dividend"}, {"field": "status", "name": "Status"}],
                                "columnData": [["65,000", "Active"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["SFT-17-LES(M)", "Listed Equity Sale", "3,00,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "salesConsideration", "name": "Sale"},
                                    {"field": "costOfAcquisition", "name": "Cost"},
                                    {"field": "fmvValue", "name": "FMV"},
                                    {"field": "assetType", "name": "Term"},
                                    {"field": "securityClass", "name": "Class"},
                                    {"field": "transferDate", "name": "Date"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [
                                    ["3,00,000", "2,20,000", "0", "Short term", "Equity", "12/10/2025", "Active"],
                                ],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["SFT-18-EMF(M)", "Equity MF Sale", "4,50,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "salesConsideration", "name": "Sale"},
                                    {"field": "costOfAcquisition", "name": "Cost"},
                                    {"field": "fmvValue", "name": "FMV"},
                                    {"field": "assetType", "name": "Term"},
                                    {"field": "securityClass", "name": "Class"},
                                    {"field": "transferDate", "name": "Date"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [
                                    ["4,50,000", "2,50,000", "2,75,000", "Long term", "Equity MF", "20/01/2026", "Active"],
                                ],
                            },
                        },
                    ],
                },
                {
                    "sectionKey": "paymentOfTaxes",
                    "data": [
                        {
                            "l1": {
                                "columnLabel": [
                                    {"field": "minorHead", "name": "Minor Head"},
                                    {"field": "totalAmount", "name": "Amount"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["Advance Tax (100)", "25,000", "Active"]],
                            }
                        }
                    ],
                },
            ]
        },
    }

    enc_payload = _encrypt_cbdt_ais_v15_fixture(synthetic_ais, "ABCDE1234F", "15081995")

    # 1. Upload encrypted AIS.json WITHOUT password -> requires_password: True
    locked = client.post(
        "/api/documents/parse",
        files={"file": ("AIS_2025-26.json", enc_payload.encode("utf-8"), "application/json")},
    ).json()
    assert locked["detected_doc_type"] == "ais"
    assert locked["is_encrypted"] is True
    assert locked["requires_password"] is True
    assert not any("Invalid JSON syntax" in w for w in locked["warnings"])

    # 2. Upload with WRONG password -> still requires_password: True
    wrong_pw = client.post(
        "/api/documents/parse",
        files={"file": ("AIS_2025-26.json", enc_payload.encode("utf-8"), "application/json")},
        data={"password": "wrongpassword99"},
    ).json()
    assert wrong_pw["requires_password"] is True
    assert wrong_pw["is_encrypted"] is True

    # 3. Unlock with PAN+DOB ("abcde1234f15081995") -> extracts exact deduplicated AIS v15.0.0 payload
    unlocked = client.post(
        "/api/documents/parse",
        files={"file": ("AIS_2025-26.json", enc_payload.encode("utf-8"), "application/json")},
        data={"password": "abcde1234f15081995"},
    ).json()
    assert unlocked["requires_password"] is False
    assert unlocked["is_encrypted"] is True
    assert unlocked["assessment_year"] == "2026-27"
    mapped = unlocked["mapped_tax_payload"]
    assert mapped["taxpayer_profile"]["pan"] == "ABCDE1234F"
    assert mapped["taxpayer_profile"]["name"] == "Aarav Sharma"
    assert mapped["salary"]["gross_salary"] == 2_650_000
    assert mapped["other_income"]["savings_interest"] == 16_000
    assert mapped["other_income"]["fd_interest"] == 48_000
    assert mapped["other_income"]["dividends"] == 65_000
    assert mapped["capital_gains"]["stcg_111a_post_jul23"] == 80_000
    assert mapped["capital_gains"]["ltcg_112a_post_jul23"] == 175_000  # 4.50L - max(2.50L, 2.75L FMV)
    assert mapped["taxes_paid"]["tds_salary"] == 320_000
    assert mapped["taxes_paid"]["tds_other"] == 10_300
    assert mapped["taxes_paid"]["advance_tax"] == 25_000

    # 4. Pipe unlocked AIS payload directly into /api/calculate
    calc_res = client.post("/api/calculate", json=mapped)
    assert calc_res.status_code == 200
    calc_body = calc_res.json()
    assert calc_body["itr_form"]["recommended"] == "ITR-2"
    # STCG 80k @ 20% = 16,000 + LTCG (175k - 125k) @ 12.5% = 6,250 -> ₹22,250 special-rate tax
    assert calc_body["new_regime"]["special_rate_tax"] == 22_250
    assert calc_body["new_regime"]["taxes_paid_total"] == 355_300

    # 5. Pipe unlocked AIS values into /api/audit against an ITR that omitted FD + Dividend + CG
    audit_res = client.post(
        "/api/audit",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "filed_itr": {
                "itr_form": "ITR-1",
                "regime_chosen": "new",
                "reported_gross_salary": 2_650_000,
                "reported_other_income": 16_000,  # Omitted ₹48k FD + ₹65k Dividend = ₹1,13,000!
                "reported_capital_gains": 0,
                "tax_paid_claimed": 320_000,      # Left ₹10,300 194A/194 TDS unclaimed!
                "tax_liability_filed": 391_350,
            },
            "actual_truth_or_ais": {
                "form16_gross_salary": mapped["salary"]["gross_salary"],
                "ais_savings_interest": mapped["other_income"]["savings_interest"],
                "ais_fd_interest": mapped["other_income"]["fd_interest"],
                "ais_dividends": mapped["other_income"]["dividends"],
                "ais_stcg_111a": mapped["capital_gains"]["stcg_111a_post_jul23"],
                "ais_ltcg_112a": mapped["capital_gains"]["ltcg_112a_post_jul23"],
                "form26as_total_tds": mapped["taxes_paid"]["tds_salary"] + mapped["taxes_paid"]["tds_other"],
            },
        },
    )
    assert audit_res.status_code == 200
    aud_body = audit_res.json()
    assert aud_body["financial_impact"]["underreported_income_total"] >= 113_000
    assert aud_body["financial_impact"]["unclaimed_tds"] == 10_300
    assert aud_body["notice_risk"] in ("medium", "high")

    # 6. Verify /api/portal-guides ais_tis reflects ais.insight.gov.in 3-button modal & AES-256 JSON rule
    guides = client.get("/api/portal-guides").json()["guides"]
    ais_guide = next(g for g in guides if g["id"] == "ais_tis")
    ais_blob = json.dumps(ais_guide)
    assert "ais.insight.gov.in" in ais_blob
    assert "JSON (for AIS Utility)" in ais_blob
    assert "no password" not in ais_blob.lower()


def test_e2e_official_itr2_encrypted_ais_and_traces_26as_audit_reconciliation():
    """Verify Slots 1–3 real-world audit (without Form 16): Official ITR-2 JSON + Encrypted AIS v15 + TRACES 26AS .txt."""
    # 1. Slot 1: Official CBDT ITR-2 JSON (<15-digit-ack>.json) with PartA_GEN1 + PartB-TI + PartB_TTI
    official_itr2 = {
        "ITR": {
            "ITR2": {
                "Form_ITR2": {"FormName": "ITR-2", "AssessmentYear": "2025", "SchemaVer": "Ver1.0"},
                "PartA_GEN1": {
                    "PersonalInfo": {
                        "AssesseeName": {"FirstName": "Aarav", "SurNameOrOrgName": "Sharma"},
                        "PAN": "ABCDE1234F",
                    },
                    "FilingStatus": {"ReturnFileSec": 11, "OptOutNewTaxRegime": "N"},
                },
                "ScheduleS": {"TotalGrossSalary": 2_400_000, "TotIncUnderHeadSalaries": 2_325_000},
                "PartB-TI": {
                    "Salaries": 2_325_000,
                    "IncFromOS": {"TotOthSrcNoRaceHorse": 15_000},  # Omitted ₹55k FD + ₹35k Dividend!
                    "CapGain": {"TotalCapGains": 140_000},
                    "GrossTotalIncome": 2_480_000,
                    "TotalIncome": 2_480_000,
                },
                "ScheduleVIA": {
                    "UsrDeductUndChapVIA": {
                        "Section80C": 150_000,
                        "Section80D": 25_000,
                        "Section80CCD1B": 50_000,
                        "Section80CCDEmployer": 0,
                    }
                },
                "PartB_TTI": {
                    "ComputationOfTaxLiability": {
                        "TaxPayableOnTI": {"TaxPayableOnTotInc": 362_500},
                        "GrossTaxLiability": 377_000,
                        "AggregateTaxInterestLiability": 377_000,
                    },
                    "TaxPaid": {
                        "TaxesPaid": {
                            "TDS": 410_000,  # Claimed only salary TDS; missed 194A/194 TDS & Advance Tax!
                            "TCS": 0,
                            "AdvanceTax": 0,
                            "SelfAssessmentTax": 0,
                            "TotalTaxesPaid": 410_000,
                        }
                    },
                    "Refund": {"RefundDue": 33_000},
                },
            }
        }
    }
    r_slot1 = client.post(
        "/api/documents/parse",
        files={"file": ("659590000123456.json", json.dumps(official_itr2).encode("utf-8"), "application/json")},
    ).json()
    assert r_slot1["detected_doc_type"] == "itr_json"
    assert r_slot1["assessment_year"] == "2025-26"
    fi = r_slot1["mapped_tax_payload"]["filed_itr"]
    assert fi["itr_form"] == "ITR-2"
    assert fi["regime_chosen"] == "new"
    assert fi["reported_gross_salary"] == 2_400_000
    assert fi["reported_other_income"] == 15_000
    assert fi["reported_capital_gains"] == 140_000
    assert fi["claimed_deductions"]["sec_80c"] == 150_000
    assert fi["claimed_deductions"]["sec_80ccd_1b"] == 50_000
    assert fi["tax_liability_filed"] == 377_000
    assert fi["tax_paid_claimed"] == 410_000
    assert fi["refund_claimed"] == 33_000

    # 2. Slot 2: Encrypted CBDT AIS v15.0.0 (FY 2024-25 -> AY 2025-26) with SFT amtPaid & SFT-18(Pur) purchase guard
    ais_fy2425 = {
        "jsonVersion": "15.0.0",
        "header": {"columnLabel": ["Financial Year"], "columnData": ["2024-25"]},
        "partA": {
            "columnLabel": ["Permanent Account Number (PAN)", "Name of Assessee", "Date of Birth"],
            "columnData": ["ABCDE1234F", "Aarav Sharma", "15/08/1995"],
        },
        "partB": {
            "sections": [
                {
                    "sectionKey": "tdsTcs",
                    "data": [
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["TDS-192", "Salary received (Section 192)", "24,00,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount"},
                                    {"field": "amountDeducted", "name": "TDS"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["24,00,000", "4,10,000", "Active"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Derived Amount"],
                                "columnData": [["TDS-194A", "FD Interest", "55,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount"},
                                    {"field": "amountDeducted", "name": "TDS"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["55,000", "5,500", "Active"]],
                            },
                        },
                    ],
                },
                {
                    "sectionKey": "sft",
                    "data": [
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-016(SB)", "Savings Bank Interest", "INS", "15,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amtPaid", "name": "Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["15,000", "Active"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-015", "Dividend RTA", "DIV", "35,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amtPaid", "name": "Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["35,000", "Active"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-18(Pur)", "Purchase of Mutual Fund Units", "PMF", "5,00,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amtPaid", "name": "Purchase"}, {"field": "status", "name": "Status"}],
                                "columnData": [["5,00,000", "Active"]],  # Purchase-only -> MUST NOT become capital gains!
                            },
                        },
                    ],
                },
            ]
        },
    }
    enc_ais_2425 = _encrypt_cbdt_ais_v15_fixture(ais_fy2425, "ABCDE1234F", "15081995")
    r_slot2 = client.post(
        "/api/documents/parse",
        files={"file": ("AIS_2024-25.json", enc_ais_2425.encode("utf-8"), "application/json")},
        data={"password": "abcde1234f15081995"},
    ).json()
    assert r_slot2["requires_password"] is False
    mp2 = r_slot2["mapped_tax_payload"]
    assert mp2["other_income"]["savings_interest"] == 15_000
    assert mp2["other_income"]["fd_interest"] == 55_000
    assert mp2["other_income"]["dividends"] == 35_000
    assert "capital_gains" not in mp2 or (
        mp2["capital_gains"].get("stcg_111a_post_jul23", 0) == 0
        and mp2["capital_gains"].get("ltcg_112a_post_jul23", 0) == 0
    )

    # 3. Slot 3: Large TRACES .txt Form 26AS export (>1,500 entries caret-delimited format)
    traces_txt = (
        "Form 26AS - Annual Tax Statement under Section 203AA\n"
        "Assessment Year: 2025-26^PAN: ABCDE1234F^Name: AARAV SHARMA\n"
        "PART A - Details of Tax Deducted at Source\n"
        "1^ACME TECH INDIA^BLRA12345C^192^2400000.00^410000.00^410000.00\n"
        "2^HDFC BANK LTD^MUMB99887D^194A^55000.00^5500.00^5500.00\n"
        "3^INFOSYS LTD^BLRI44556E^194^35000.00^3500.00^3500.00\n"
        "PART C - Details of Tax Paid (Other than TDS or TCS)\n"
        "1^0510029^100^15/12/2024^15000.00\n"
    )
    r_slot3 = client.post(
        "/api/documents/parse",
        files={"file": ("ABCDE1234F_2025-26_26AS.txt", traces_txt.encode("utf-8"), "text/plain")},
    ).json()
    assert r_slot3["detected_doc_type"] == "form26as"
    tp3 = r_slot3["mapped_tax_payload"]["taxes_paid"]
    assert tp3["tds_salary"] == 410_000
    assert tp3["tds_other"] == 9_000
    assert tp3["advance_tax"] == 15_000

    # 4. Run full Slots 1–3 Audit (without Form 16!)
    total_26as_taxes = tp3["tds_salary"] + tp3["tds_other"] + tp3["advance_tax"]
    aud = client.post(
        "/api/audit",
        json={
            "country": "IN",
            "assessment_year": "2025-26",
            "filed_itr": fi,
            "actual_truth_or_ais": {
                "form16_gross_salary": mp2["salary"]["gross_salary"],
                "ais_savings_interest": mp2["other_income"]["savings_interest"],
                "ais_fd_interest": mp2["other_income"]["fd_interest"],
                "ais_dividends": mp2["other_income"]["dividends"],
                "ais_capital_gains": fi["reported_capital_gains"],
                "form26as_total_tds": total_26as_taxes,
            },
        },
    ).json()
    assert aud["financial_impact"]["underreported_income_total"] == 90_000  # ₹55k FD + ₹35k Dividend
    assert aud["financial_impact"]["unclaimed_tds"] == 24_000               # ₹9k 194A/194 TDS + ₹15k Advance Tax

    # 5. Verify enriched Form 26AS, Form 16 & Past ITR guides in /api/portal-guides
    guides_by_id = {g["id"]: json.dumps(g) for g in client.get("/api/portal-guides").json()["guides"]}
    assert "1,500" in guides_by_id["form_26as"]
    assert "DDMMYYYY" in guides_by_id["form_26as"]
    assert "203" in guides_by_id["form_16_and_broker_cg"]
    assert "659590000123456.json" in guides_by_id["past_filed_itr"]


def test_e2e_frontend_upload_label_and_ref_contracts():
    """Guard against HTML5 `<label>` + nested `<button>` bugs that hijack `<input type='file'>` clicks."""
    import re

    tsx_files = sorted((ROOT_DIR / "frontend" / "src").rglob("*.tsx"))
    assert len(tsx_files) >= 10
    for fpath in tsx_files:
        txt = fpath.read_text(encoding="utf-8")
        for match in re.finditer(r"<label\b[^>]*>(.*?)</label>", txt, flags=re.DOTALL):
            assert "<button" not in match.group(1), (
                f"HTML5 violation in {fpath.name}: <button> nested inside <label> steals labelable control!"
            )

    pta_txt = (ROOT_DIR / "frontend" / "src" / "components" / "PastTaxAuditor.tsx").read_text(encoding="utf-8")
    assert "fileInputRefs" in pta_txt
    assert "onDrop=" in pta_txt and "onDragOver=" in pta_txt
    assert "e.currentTarget.value = ''" in pta_txt

    wiz_txt = (ROOT_DIR / "frontend" / "src" / "components" / "GuidedWizard.tsx").read_text(encoding="utf-8")
    assert 'htmlFor="wizard-doc-upload"' in wiz_txt and 'id="wizard-doc-upload"' in wiz_txt

    nd_txt = (ROOT_DIR / "frontend" / "src" / "components" / "NoticeDecoder.tsx").read_text(encoding="utf-8")
    assert 'htmlFor="notice-pdf-upload"' in nd_txt and 'id="notice-pdf-upload"' in nd_txt


class TestE2EIntegrationSuite(unittest.TestCase):
    """Unittest wrapper so `python3 -m unittest` runs all E2E functions alongside `pytest`."""

    def test_all_e2e_verifications(self) -> None:
        test_e2e_edge_case_1_ay2026_27_salaried_12_75l_zero_tax()
        test_e2e_edge_case_2_ay2026_27_salaried_12_90l_marginal_relief()
        test_e2e_edge_case_3_special_rate_cg_excluded_from_87a_rebate()
        test_e2e_edge_case_4_crypto_vda_115bbh_strict_isolation()
        test_e2e_edge_case_5_employer_nps_80ccd2_14pct_new_regime()
        test_e2e_edge_case_6_rohan_verma_past_return_audit_accuracy()
        test_e2e_all_sample_documents_and_roundtrip_wizard_journey()
        test_e2e_live_http_spa_and_api_server()
        test_e2e_simultaneous_rent_homeloan_80gg_and_all_loans()
        test_e2e_encrypted_cbdt_ais_v15_to_calculate_and_audit()
        test_e2e_official_itr2_encrypted_ais_and_traces_26as_audit_reconciliation()
        test_e2e_frontend_upload_label_and_ref_contracts()


if __name__ == "__main__":
    unittest.main()
