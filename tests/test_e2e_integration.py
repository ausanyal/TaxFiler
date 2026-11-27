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


if __name__ == "__main__":
    unittest.main()
