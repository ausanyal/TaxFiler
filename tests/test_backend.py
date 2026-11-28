"""Comprehensive FastAPI Backend Test Suite (`tests/test_backend.py`).

Tests every required TaxFiler backend endpoint:
1. GET /api/health & GET /api/countries
2. GET /api/personas, GET /api/personas/{id} & GET /api/portal-guides
3. POST /api/calculate (IN AY 2026-27 87A zero-tax, marginal relief, special-rate CG/VDA, US preview)
4. POST /api/optimize (Recommendations, What-If delta scenarios, LTCG harvesting)
5. POST /api/documents/parse (Multipart PDF Form 16, AIS JSON, Portal ITR JSON, Broker CSV, Form 26AS text)
6. POST /api/audit (Rohan Verma past ITR audit + AIS FD omission + supporting documents)
7. POST /api/notices/decode (143(1) PDF & text, 139(9), 133(6), 148, 245)
8. POST /api/assistant/ask & GET /api/tax-laws/live-updates
9. POST /api/itr/export-json & POST /api/residency/check (ROR, RNOR, NRI)
10. Unknown /api 404 vs SPA root handling
"""

from __future__ import annotations

import io
import json
import unittest

from backend._compat import TestClient
from backend.main import app

client = TestClient(app)


def _build_minimal_pdf_with_text(lines: list[str]) -> bytes:
    """Build a valid single-page uncompressed PDF containing `lines` readable by `pypdf`."""
    escaped_ops = ["BT", "/F1 11 Tf", "40 760 Td", "14 TL"]
    for idx, line in enumerate(lines):
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx == 0:
            escaped_ops.append(f"({safe}) Tj")
        else:
            escaped_ops.append(f"T* ({safe}) Tj")
    escaped_ops.append("ET")
    stream_bytes = "\n".join(escaped_ops).encode("latin-1", errors="replace")

    objs: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets: list[int] = []
    for obj in objs:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buf.getvalue()


def test_health_and_countries() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    codes = {c["code"] for c in body["supported_countries"]}
    assert {"IN", "US"}.issubset(codes)
    assert "2026-27" in body["supported_assessment_years"]
    assert body["ai_capabilities"]["deterministic_scanner"] is True

    rc = client.get("/api/countries")
    assert rc.status_code == 200
    countries = rc.json()["countries"]
    assert len(countries) >= 2
    india = next(c for c in countries if c["code"] == "IN")
    assert "ITR-1" in india["supported_forms"]
    assert "ITR-2" in india["supported_forms"]
    assert "ITR-4" in india["supported_forms"]


def test_personas_and_portal_guides() -> None:
    rp = client.get("/api/personas")
    assert rp.status_code == 200
    personas = rp.json()["personas"]
    assert len(personas) >= 4
    ids = {p["id"] for p in personas}
    assert {"riya", "aarav", "priya", "rohan"}.issubset(ids)

    for pid in ("riya", "aarav", "priya", "rohan"):
        detail = client.get(f"/api/personas/{pid}")
        assert detail.status_code == 200
        pdata = detail.json()["persona"]
        assert pdata["id"] == pid
        assert isinstance(pdata["tax_input"], dict)

    missing = client.get("/api/personas/nonexistent_user_xyz")
    assert missing.status_code == 404

    rg = client.get("/api/portal-guides")
    assert rg.status_code == 200
    guides_data = rg.json()
    assert "incometax.gov.in" in guides_data["portal_url"]
    assert len(guides_data["guides"]) >= 5
    assert all("steps" in g and len(g["steps"]) >= 1 for g in guides_data["guides"])


def test_calculate_india_87a_rebate_and_marginal_relief() -> None:
    # 1) AY 2026-27 Salaried ₹12,75,000 -> ₹12,00,000 taxable -> ₹0 tax via Sec 87A rebate
    r_zero = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1275000, "basic_plus_da": 650000},
            "taxes_paid": {"tds_salary": 28500},
        },
    )
    assert r_zero.status_code == 200
    d_zero = r_zero.json()
    assert d_zero["new_regime"]["standard_deduction"] == 75000
    assert d_zero["new_regime"]["normal_taxable_income"] == 1200000
    assert d_zero["new_regime"]["total_tax_liability"] == 0
    assert d_zero["new_regime"]["refund_due"] == 28500
    assert d_zero["recommended_regime"] == "new"
    assert d_zero["itr_form"]["recommended"] == "ITR-1"
    assert len(d_zero["line_item_explanations"]) >= 1

    # 2) AY 2026-27 Salaried ₹12,90,000 -> ₹12,15,000 taxable -> Marginal relief caps tax before cess at ₹15,000
    r_mr = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1290000},
        },
    )
    assert r_mr.status_code == 200
    d_mr = r_mr.json()
    assert d_mr["new_regime"]["normal_taxable_income"] == 1215000
    assert d_mr["new_regime"]["marginal_relief"] > 0
    assert d_mr["new_regime"]["tax_after_rebate"] == 15000
    assert d_mr["new_regime"]["total_tax_liability"] == 15600  # ₹15,000 + 4% cess (₹600)

    # 3) Special-rate STCG 111A (20%) & Crypto VDA 115BBH (30%, no loss offset) NOT eligible for 87A rebate
    r_special = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 875000},  # ₹8L normal taxable
            "capital_gains": {
                "stcg_111a_post_jul23": 100000,
                "vda_crypto_gains": 50000,
                "vda_crypto_losses": 40000,
            },
        },
    )
    assert r_special.status_code == 200
    d_sp = r_special.json()
    # Normal ₹8L gets 87A rebate, but ₹1L STCG @ 20% (= ₹20k) + ₹50k VDA @ 30% (= ₹15k) = ₹35k + 4% cess = ₹36,400!
    assert d_sp["new_regime"]["special_rate_tax"] == 35000
    assert d_sp["new_regime"]["total_tax_liability"] == 36400
    assert d_sp["itr_form"]["recommended"] in ("ITR-2", "ITR-3")


def test_calculate_usa_preview() -> None:
    r_us = client.post(
        "/api/calculate",
        json={
            "country": "US",
            "tax_year": "2026",
            "taxpayer_profile": {"filing_status": "single"},
            "salary": {"gross_salary": 120000},
            "other_income": {"savings_interest": 2500},
            "taxes_paid": {"tds_salary": 18000},
        },
    )
    assert r_us.status_code == 200
    data = r_us.json()
    assert data["country"] == "US"
    assert data["new_regime"]["total_tax_liability"] > 0


def test_optimize_and_what_if() -> None:
    riya = client.get("/api/personas/riya").json()["persona"]["tax_input"]
    r_riya = client.post("/api/optimize", json=riya)
    assert r_riya.status_code == 200
    assert r_riya.json()["capital_gains_harvesting"]["ltcg_exemption_limit"] == 125000
    assert r_riya.json()["capital_gains_harvesting"]["remaining_tax_free_ltcg_headroom"] >= 50000

    aarav = client.get("/api/personas/aarav").json()["persona"]["tax_input"]
    payload = {
        **aarav,
        "what_if": {
            "employer_nps_80ccd2": 50000,
            "unrealized_stcg_loss": 30000,
        },
    }
    r = client.post("/api/optimize", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert "baseline_best_tax" in body
    assert "recommendations" in body
    assert "what_if_result" in body
    assert body["what_if_result"]["delta_saved"] >= 0


def test_document_scanner_pdf_json_csv_and_text() -> None:
    # 1) Multipart PDF upload (Form 16)
    pdf_bytes = _build_minimal_pdf_with_text([
        "FORM NO. 16 - Certificate under section 203",
        "PAN of the Employee: BCPRS4102K | TAN: BLRN12845E",
        "Assessment Year: 2026-27",
        "1. Gross Salary section 17(1): Rs. 18,50,000",
        "Basic + DA: Rs. 9,25,000",
        "Professional Tax section 16(iii): Rs. 2,400",
        "Section 80C: Rs. 1,50,000",
        "Section 80CCD(2): Rs. 90,000",
        "Total TDS Deposited: Rs. 1,65,000",
    ])
    r_pdf = client.post(
        "/api/documents/parse",
        files={"file": ("form16_sample.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_pdf.status_code == 200
    d_pdf = r_pdf.json()
    assert d_pdf["detected_doc_type"] == "form16"
    assert d_pdf["parser_used"].startswith("deterministic_pdf")
    assert d_pdf["mapped_tax_payload"]["salary"]["gross_salary"] == 1850000
    assert d_pdf["mapped_tax_payload"]["taxes_paid"]["tds_salary"] == 165000

    # 2) Multipart AIS JSON upload
    rohan_docs = client.get("/api/personas/rohan").json()["persona"]["sample_documents"]
    ais_doc = next(d for d in rohan_docs if d["doc_type"] == "ais")
    r_ais = client.post(
        "/api/documents/parse",
        files={
            "file": (
                "ais.json",
                json.dumps(ais_doc["raw_json"]).encode("utf-8"),
                "application/json",
            )
        },
    )
    assert r_ais.status_code == 200
    d_ais = r_ais.json()
    assert d_ais["detected_doc_type"] == "ais"
    assert d_ais["mapped_tax_payload"]["other_income"]["fd_interest"] == 42000

    # 3) Multipart Official Portal ITR JSON upload
    itr_doc = next(d for d in rohan_docs if d["doc_type"] == "itr_json")
    r_itr = client.post(
        "/api/documents/parse",
        files={
            "file": (
                "filed_itr1.json",
                json.dumps(itr_doc["raw_json"]).encode("utf-8"),
                "application/json",
            )
        },
    )
    assert r_itr.status_code == 200
    d_itr = r_itr.json()
    assert d_itr["detected_doc_type"] == "itr_json"
    assert d_itr["mapped_tax_payload"]["filed_itr"]["regime_chosen"] in ("old", "new")
    assert d_itr["mapped_tax_payload"]["filed_itr"]["reported_gross_salary"] > 0

    # 4) Multipart Broker Capital Gains CSV upload
    csv_content = (
        "symbol,asset_type,buy_date,sell_date,buy_value,sell_value,realized_pnl,holding_period\n"
        "RELIANCE,EQUITY_111A,2024-01-10,2024-06-15,100000,130000,30000,SHORT_TERM\n"
        "TCS,EQUITY_111A,2025-05-01,2025-11-10,200000,280000,80000,SHORT_TERM\n"
        "HDFCBANK,EQUITY_112A,2022-03-01,2025-10-15,300000,460000,160000,LONG_TERM\n"
        "SOL-INR,VDA_CRYPTO,2025-04-01,2025-09-01,50000,90000,40000,VDA\n"
    ).encode("utf-8")
    r_csv = client.post(
        "/api/documents/parse",
        files={"file": ("zerodha_pnl.csv", csv_content, "text/csv")},
    )
    assert r_csv.status_code == 200
    cg = r_csv.json()["mapped_tax_payload"]["capital_gains"]
    assert cg["stcg_111a_pre_jul23"] == 30000
    assert cg["stcg_111a_post_jul23"] == 80000
    assert cg["ltcg_112a_post_jul23"] == 160000
    assert cg["vda_crypto_gains"] == 40000

    # 5) JSON raw_text paste (Form 26AS)
    priya_doc = client.get("/api/personas/priya").json()["persona"]["sample_documents"][0]
    r_26as = client.post(
        "/api/documents/parse",
        json={"raw_text": priya_doc["raw_content"], "filename": "form26as.txt"},
    )
    assert r_26as.status_code == 200
    assert r_26as.json()["detected_doc_type"] == "form26as"
    assert r_26as.json()["mapped_tax_payload"]["taxes_paid"]["tds_other"] in (165000, 222400)


def test_past_return_audit_rohan() -> None:
    rohan = client.get("/api/personas/rohan").json()["persona"]
    audit_payload = rohan["audit_input"]
    r = client.post("/api/audit", json=audit_payload)
    assert r.status_code == 200
    body = r.json()
    assert 0 <= body["health_score"] <= 100
    assert body["financial_impact"]["underreported_income_total"] == 42000
    assert body["financial_impact"]["unclaimed_tds"] == 4200
    assert body["financial_impact"]["net_overpaid_or_refundable"] > 0
    assert len(body["discrepancies"]) >= 2
    assert len(body["reconciliation_matrix"]) >= 3
    assert body["remediation"]["recommended_section"] in ("139(5)", "139(8A)", "154")


def test_notice_decoder_json_and_pdf() -> None:
    notice_pdf = _build_minimal_pdf_with_text([
        "INTIMATION UNDER SECTION 143(1) OF THE INCOME-TAX ACT, 1961",
        "Assessment Year: 2025-26 | DIN: CPC/2526/A6/99887766",
        "Net Amount Payable (Demand Raised): Rs. 29,850",
        "194A Interest mismatch detected in AIS.",
    ])
    r_pdf = client.post(
        "/api/notices/decode",
        files={"file": ("intimation_143_1.pdf", notice_pdf, "application/pdf")},
    )
    assert r_pdf.status_code == 200
    d_pdf = r_pdf.json()
    assert d_pdf["detected_section"] == "143(1)"
    assert d_pdf["demand_amount_detected"] == 29850
    assert len(d_pdf["portal_response_steps"]) >= 3

    for sec, sample in [
        ("139(9)", "Notice under section 139(9) Defective Return: TDS claimed u/s 194J without business receipt."),
        ("133(6)", "Notice under section 133(6) calling for information on high-value SFT equity purchase."),
        ("148", "Notice under section 148 for Income Escaping Assessment AY 2023-24."),
        ("245", "Intimation u/s 245 proposing adjustment of Refund Rs. 34,000 against Outstanding Demand Rs. 12,000."),
    ]:
        resp = client.post("/api/notices/decode", json={"notice_text": sample})
        assert resp.status_code == 200
        assert resp.json()["detected_section"] == sec


def test_live_tax_law_copilot_and_updates() -> None:
    ru = client.get("/api/tax-laws/live-updates")
    assert ru.status_code == 200
    upd = ru.json()
    assert len(upd["updates"]) >= 3
    assert "fetched_at" in upd

    ra = client.post(
        "/api/assistant/ask",
        json={
            "question": "Is ₹12.75 lakh salary completely tax free under Section 87A in AY 2026-27, and what about crypto 115BBH?",
            "assessment_year": "2026-27",
            "include_live_web": False,
        },
    )
    assert ra.status_code == 200
    ans = ra.json()
    assert "12,00,000" in ans["answer_markdown"] or "87A" in ans["answer_markdown"]
    assert len(ans["citations"]) >= 1
    assert len(ans["sources"]) >= 1


def test_itr_export_and_residency_check() -> None:
    riya_in = client.get("/api/personas/riya").json()["persona"]["tax_input"]
    r_exp = client.post("/api/itr/export-json", json=riya_in)
    assert r_exp.status_code == 200
    exp = r_exp.json()
    assert exp["itr_form"] == "ITR-1"
    assert exp["filename"].endswith(".json")
    assert isinstance(exp["itr_json"], dict) and len(exp["itr_json"]) > 0

    # NRI case (<60 days in India)
    r_nri = client.post(
        "/api/residency/check",
        json={
            "days_in_india_current_fy": 45,
            "days_in_india_preceding_4_fys": 200,
            "is_indian_citizen_or_pio": True,
            "left_india_for_employment_or_crew": True,
        },
    )
    assert r_nri.status_code == 200
    assert r_nri.json()["status"] == "NRI"
    assert r_nri.json()["taxable_scope"]["schedule_fa_required"] is False

    # ROR case (250 days in India + >730 days in 7 FYs + resident in 2/10 FYs)
    r_ror = client.post(
        "/api/residency/check",
        json={
            "days_in_india_current_fy": 250,
            "days_in_india_preceding_4_fys": 900,
            "days_in_india_preceding_7_fys": 1500,
            "resident_in_2_of_10_preceding_fys": True,
        },
    )
    assert r_ror.status_code == 200
    assert r_ror.json()["status"] == "ROR"
    assert r_ror.json()["taxable_scope"]["schedule_fa_required"] is True


def test_api_404_vs_spa_fallback() -> None:
    r_404 = client.get("/api/does-not-exist")
    assert r_404.status_code == 404

    r_root = client.get("/")
    assert r_root.status_code == 200

    # Deep SPA client route fallback (e.g., /audit-past-taxes)
    r_deep = client.get("/audit-past-taxes")
    assert r_deep.status_code == 200


def test_all_four_personas_exact_end_to_end_math() -> None:
    # 1) Riya Sharma: ₹0 New Regime tax, ₹1,04,540 Old Regime tax, ₹12,500 refund, ITR-1
    riya = client.get("/api/personas/riya").json()["persona"]["tax_input"]
    r_riya = client.post("/api/calculate", json=riya).json()
    assert r_riya["new_regime"]["total_tax_liability"] == 0
    assert r_riya["old_regime"]["total_tax_liability"] == 104540
    assert r_riya["new_regime"]["refund_due"] == 12500
    assert r_riya["itr_form"]["recommended"] == "ITR-1"

    # 2) Priya Nair: 44ADA ₹23.5L -> ₹0 New Regime tax, ₹1,65,000 refund, ITR-4
    priya = client.get("/api/personas/priya").json()["persona"]["tax_input"]
    r_priya = client.post("/api/calculate", json=priya).json()
    assert r_priya["new_regime"]["total_tax_liability"] == 0
    assert r_priya["new_regime"]["refund_due"] == 165000
    assert r_priya["itr_form"]["recommended"] == "ITR-4"

    # 3) Aarav Mehta: US RSUs + STCG/LTCG + 14% 80CCD(2) -> New Regime optimal, ITR-2
    aarav = client.get("/api/personas/aarav").json()["persona"]["tax_input"]
    r_aarav = client.post("/api/calculate", json=aarav).json()
    assert r_aarav["recommended_regime"] == "new"
    assert r_aarav["itr_form"]["recommended"] == "ITR-2"

    # 4) Rohan Verma: AY 2025-26 Audit -> ₹3,44,340 filed vs ₹2,81,300 optimal Old, ₹67,240 recoverable
    rohan_audit = client.get("/api/personas/rohan").json()["persona"]["audit_input"]
    r_rohan = client.post("/api/audit", json=rohan_audit).json()
    assert r_rohan["financial_impact"]["tax_as_filed"] == 344340
    assert r_rohan["financial_impact"]["correct_optimal_tax"] == 281300
    assert r_rohan["financial_impact"]["net_overpaid_or_refundable"] == 67240
    assert r_rohan["financial_impact"]["unclaimed_tds"] == 4200


def test_all_disk_sample_documents_upload_cleanly() -> None:
    from pathlib import Path

    sample_dir = Path(__file__).resolve().parents[1] / "tax_data" / "in" / "sample_documents"
    if not sample_dir.is_dir():
        return
    files = sorted(p for p in sample_dir.iterdir() if p.is_file())
    assert len(files) >= 4
    for path in files:
        mime = (
            "application/json"
            if path.suffix == ".json"
            else ("text/csv" if path.suffix == ".csv" else "text/plain")
        )
        resp = client.post(
            "/api/documents/parse",
            files={"file": (path.name, path.read_bytes(), mime)},
        )
        assert resp.status_code == 200, f"Failed parsing {path.name}"
        parsed = resp.json()
        assert len(parsed["extracted_fields"]) >= 1, f"Zero extracted fields for {path.name}"


class BackendApiTestSuite(unittest.TestCase):
    """Unittest wrapper so `python3 -m unittest` and `pytest` both discover and run every test."""

    def test_01_health_and_countries(self) -> None:
        test_health_and_countries()

    def test_02_personas_and_portal_guides(self) -> None:
        test_personas_and_portal_guides()

    def test_03_calculate_india_87a_rebate_and_marginal_relief(self) -> None:
        test_calculate_india_87a_rebate_and_marginal_relief()

    def test_04_calculate_usa_preview(self) -> None:
        test_calculate_usa_preview()

    def test_05_optimize_and_what_if(self) -> None:
        test_optimize_and_what_if()

    def test_06_document_scanner_pdf_json_csv_and_text(self) -> None:
        test_document_scanner_pdf_json_csv_and_text()

    def test_07_past_return_audit_rohan(self) -> None:
        test_past_return_audit_rohan()

    def test_08_notice_decoder_json_and_pdf(self) -> None:
        test_notice_decoder_json_and_pdf()

    def test_09_live_tax_law_copilot_and_updates(self) -> None:
        test_live_tax_law_copilot_and_updates()

    def test_10_itr_export_and_residency_check(self) -> None:
        test_itr_export_and_residency_check()

    def test_11_api_404_vs_spa_fallback(self) -> None:
        test_api_404_vs_spa_fallback()

    def test_12_all_four_personas_exact_end_to_end_math(self) -> None:
        test_all_four_personas_exact_end_to_end_math()

    def test_13_all_disk_sample_documents_upload_cleanly(self) -> None:
        test_all_disk_sample_documents_upload_cleanly()

    def test_14_simultaneous_hra_homeloan_and_all_loan_shields(self) -> None:
        test_simultaneous_hra_homeloan_and_all_loan_shields()

    def test_15_encrypted_cbdt_ais_v15_decryption_and_schema(self) -> None:
        test_encrypted_cbdt_ais_v15_decryption_and_schema()

    def test_16_official_itr2_json_smart_26as_pdf_password_and_traces_txt(self) -> None:
        test_official_itr2_json_smart_26as_pdf_password_and_traces_txt()


def test_simultaneous_hra_homeloan_and_all_loan_shields() -> None:
    # 1) Simultaneous Rent (HRA u/s 10(13A)) + Self-Occupied Home Loan (Sec 24b) + Pre-Construction + Loans (80E, 80EEB, 80EEA, Renovation)
    r_combo = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 2800000,
                "basic_plus_da": 1400000,
                "hra_received": 560000,
                "rent_paid": 480000,
                "is_metro": True,
                "professional_tax": 2400,
            },
            "house_property": {
                "type": "self_occupied",
                "home_loan_interest": 160000,
                "pre_construction_interest_total": 100000,  # 1/5th = ₹20,000
                "renovation_loan_interest": 45000,          # Capped at ₹30,000 -> total capped at ₹2,00,000
            },
            "deductions": {
                "sec_80c": 150000,
                "sec_80e": 180000,        # Uncapped Education Loan interest
                "sec_80eeb": 190000,      # EV Loan capped at ₹1,50,000
                "sec_80ee_80eea": 175000, # First-time home buyer extra interest capped at ₹1,50,000
            },
        },
    )
    assert r_combo.status_code == 200
    d_combo = r_combo.json()
    exp_ids = {item["id"] for item in d_combo["line_item_explanations"]}
    assert "hra_plus_homeloan" in exp_ids
    assert "sec_80e_loan" in exp_ids
    assert "sec_80eeb_ev_loan" in exp_ids
    assert "sec_80ee_80eea_home_loan" in exp_ids
    assert "pre_construction_and_renovation_24b" in exp_ids

    # Verify Old Regime got HRA exemption (480k - 140k = 340k) AND ₹2,00,000 Sec 24(b) AND 80C (150k) + 80E (180k) + 80EEB (150k) + 80EEA (150k) = 630k Chapter VI-A!
    assert d_combo["old_regime"]["salary_breakdown"]["hra_exemption"] == 340000
    assert d_combo["old_regime"]["house_property_breakdown"]["self_occupied_interest_allowed"] == 200000
    assert d_combo["old_regime"]["chapter_via_deductions"] == 630000
    assert d_combo["recommended_regime"] == "old"

    # 2) Let-Out Property + HRA Rent Paid (Let-out interest shields rental income in BOTH New & Old Regimes!)
    r_letout = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 2000000,
                "basic_plus_da": 1000000,
                "hra_received": 400000,
                "rent_paid": 300000,
                "is_metro": False,
            },
            "house_property": {
                "type": "let_out",
                "gross_rent_received": 360000,
                "municipal_taxes_paid": 10000,
                "home_loan_interest": 215000,
                "pre_construction_interest_total": 150000,  # +30,000 -> 245,000 = exact NAV after 30% std ded (350k * 0.7 = 245k) -> ₹0 net rent in New Regime!
            },
        },
    )
    assert r_letout.status_code == 200
    d_letout = r_letout.json()
    assert d_letout["new_regime"]["income_heads"]["house_property"] == 0

    # 3) Auto Section 80GG when rent_paid > 0, hra_received == 0, and NO self-occupied home loan
    r_80gg = client.post(
        "/api/calculate",
        json={
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 1050000,
                "basic_plus_da": 600000,
                "hra_received": 0,
                "rent_paid": 240000,
            },
            "house_property": {
                "type": "self_occupied",
                "home_loan_interest": 0,
            },
        },
    )
    assert r_80gg.status_code == 200
    d_80gg = r_80gg.json()
    assert d_80gg["old_regime"]["deduction_breakdown"].get("sec_80gg", 0) == 60000

    # 4) Copilot answers loan & simultaneous HRA+HomeLoan question cleanly
    r_ask = client.post(
        "/api/assistant/ask",
        json={
            "question": "Can I claim both HRA rent and home loan together, and is a car loan or EV loan deductible?",
            "assessment_year": "2026-27",
            "include_live_web": False,
        },
    )
    assert r_ask.status_code == 200
    assert "24(b)" in r_ask.json()["answer_markdown"] or "80EEB" in r_ask.json()["answer_markdown"]


def _encrypt_synthetic_cbdt_ais_v15(payload: dict, pan: str, dob_ddmmyyyy: str) -> str:
    """Encrypt synthetic CBDT AIS v15.0.0 JSON with exact CBDT AES-256-CBC + PBKDF2 format."""
    import base64
    import hashlib
    import subprocess

    iv = bytes.fromhex("00112233445566778899aabbccddeeff")
    salt = bytes.fromhex("fedcba98765432100123456789abcdef")
    passphrase = f"{pan.lower()}GQ39%*g{dob_ddmmyyyy}"
    key = hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, 1000, 32)
    plaintext = json.dumps(payload).encode("utf-8")

    ciphertext: bytes
    try:
        from cryptography.hazmat.primitives import padding as sym_padding  # type: ignore
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # type: ignore

        padder = sym_padding.PKCS7(128).padder()
        padded = padder.update(plaintext) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        ciphertext = encryptor.update(padded) + encryptor.finalize()
    except ImportError:
        proc = subprocess.run(
            ["openssl", "enc", "-e", "-aes-256-cbc", "-K", key.hex(), "-iv", iv.hex()],
            input=plaintext,
            capture_output=True,
            check=True,
        )
        ciphertext = proc.stdout

    return iv.hex() + salt.hex() + base64.b64encode(ciphertext).decode("ascii")


def test_encrypted_cbdt_ais_v15_decryption_and_schema() -> None:
    synthetic_ais_v15 = {
        "jsonVersion": "15.0.0",
        "metadata": {"utilityName": "AIS", "schemaVersion": "15.0.0"},
        "header": {
            "columnLabel": ["Financial Year"],
            "columnData": ["2025-26"],
        },
        "partA": {
            "columnLabel": [
                "Permanent Account Number (PAN)",
                "Aadhaar Number",
                "Name of Assessee",
                "Date of Birth",
            ],
            "columnData": [
                "ABCDE1234F",
                "XXXXXXXX9876",
                "Aarav Sharma",
                "15/08/1995",
            ],
        },
        "partB": {
            "sections": [
                {
                    "sectionKey": "tdsTcs",
                    "data": [
                        {
                            "l2": {
                                "columnLabel": [
                                    "Information Category",
                                    "Information Code",
                                    "Information Description",
                                    "Information Source",
                                    "Count",
                                    "Amount",
                                    "Information Category Code",
                                    "Derived Amount",
                                    "Qualifies For",
                                ],
                                "columnData": [
                                    [
                                        "Salary",
                                        "TDS-192",
                                        "Salary received (Section 192)",
                                        "ACME TECH INDIA PVT LTD",
                                        2,
                                        "28,00,000",
                                        "SAL",
                                        "28,00,000",
                                        "Taxable",
                                    ]
                                ],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount Paid/Credited", "infoCode": "TDS-192"},
                                    {"field": "amountDeducted", "name": "Tax Deducted", "infoCode": "TDS-192"},
                                    {"field": "status", "name": "Status", "infoCode": "TDS-192"},
                                ],
                                "columnData": [
                                    ["28,00,000", "5,10,000", "Active"],
                                    ["28,00,000", "5,10,000", "Duplicate"],  # Must be ignored!
                                ],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": [
                                    "Information Category",
                                    "Information Code",
                                    "Information Description",
                                    "Information Source",
                                    "Count",
                                    "Amount",
                                    "Information Category Code",
                                    "Derived Amount",
                                    "Qualifies For",
                                ],
                                "columnData": [
                                    ["Dividend", "TDS-194", "Dividend received", "INFOSYS LTD", 1, "60,000", "DIV", "60,000", "Taxable"]
                                ],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount Paid"},
                                    {"field": "amountDeducted", "name": "Tax Deducted"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["60,000", "6,000", "Active"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": [
                                    "Information Category",
                                    "Information Code",
                                    "Information Description",
                                    "Information Source",
                                    "Count",
                                    "Amount",
                                    "Information Category Code",
                                    "Derived Amount",
                                    "Qualifies For",
                                ],
                                "columnData": [
                                    ["Interest", "TDS-194A", "Term Deposit Interest", "HDFC BANK", 1, "50,000", "IND", "50,000", "Taxable"]
                                ],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "amtPaid", "name": "Amount Paid"},
                                    {"field": "amountDeducted", "name": "Tax Deducted"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["50,000", "5,000", "Active"]],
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
                                "columnData": [["TDS-Ann.II-SAL", "Annexure II Salary Breakup", "32,50,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "grossSalary", "name": "Gross Salary"},
                                    {"field": "grossSalary171", "name": "Salary u/s 17(1)"},
                                    {"field": "valueOfPerquisites172", "name": "Perquisites u/s 17(2)"},
                                    {"field": "profitsInLieuOfSalary173", "name": "Profits u/s 17(3)"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [
                                    ["32,50,000", "26,00,000", "6,50,000", "0", "Active"],
                                ],
                            },
                        }
                    ],
                },
                {
                    "sectionKey": "sft",
                    "data": [
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-016(SB)", "Savings Bank Interest", "INS", "18,500"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amtPaid", "name": "Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["18,500", "Active"], ["9,999", "Inactive"]],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-016(TD)", "Fixed Deposit Interest", "INS", "50,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amtPaid", "name": "Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["50,000", "Active"]],  # Must deduplicate with TDS-194A ₹50k -> ₹50k total!
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-015", "Dividend Reported by RTA", "DIV", "75,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amtPaid", "name": "Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["75,000", "Active"]],  # Deduplicated max(60k TDS-194, 75k SFT-015) = 75,000!
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-18(Pur)", "Purchase of Mutual Fund Units", "PMF", "12,00,000"]],
                            },
                            "l1": {
                                "columnLabel": [{"field": "amtPaid", "name": "Purchase Amount"}, {"field": "status", "name": "Status"}],
                                "columnData": [["12,00,000", "Active"]],  # Purchase-only (Pur / PMF) — must NOT be treated as CG sale!
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-17-LES(M)", "Sale of Listed Equity Shares", "SOS", "4,40,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "salesConsideration", "name": "Sales Consideration"},
                                    {"field": "costOfAcquisition", "name": "Cost of Acquisition"},
                                    {"field": "fmvValue", "name": "FMV"},
                                    {"field": "assetType", "name": "Asset Type"},
                                    {"field": "securityClass", "name": "Security Class"},
                                    {"field": "transferDate", "name": "Transfer Date"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [
                                    ["4,40,000", "3,50,000", "0", "Short term", "Equity", "18/11/2025", "Active"],
                                ],
                            },
                        },
                        {
                            "l2": {
                                "columnLabel": ["Information Code", "Information Description", "Information Category Code", "Derived Amount"],
                                "columnData": [["SFT-18-EMF(M)", "Sale of Equity Mutual Fund Units", "SOS", "5,80,000"]],
                            },
                            "l1": {
                                "columnLabel": [
                                    {"field": "salesConsideration", "name": "Sales Consideration"},
                                    {"field": "costOfAcquisition", "name": "Cost of Acquisition"},
                                    {"field": "fmvValue", "name": "FMV"},
                                    {"field": "assetType", "name": "Asset Type"},
                                    {"field": "securityClass", "name": "Security Class"},
                                    {"field": "transferDate", "name": "Transfer Date"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [
                                    # FMV ₹3,80,000 > Cost ₹3,20,000 -> gain = 5,80,000 - 3,80,000 = 2,00,000
                                    ["5,80,000", "3,20,000", "3,80,000", "Long term", "Equity MF", "04/02/2026", "Active"],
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
                                    {"field": "totalAmount", "name": "Total Tax Paid"},
                                    {"field": "status", "name": "Status"},
                                ],
                                "columnData": [["Advance Tax (100)", "35,000", "Active"]],
                            }
                        }
                    ],
                },
            ]
        },
    }

    encrypted_blob = _encrypt_synthetic_cbdt_ais_v15(synthetic_ais_v15, "ABCDE1234F", "15081995")

    # (a) Upload WITHOUT password -> requires_password == True, friendly message, zero crash
    r_locked = client.post(
        "/api/documents/parse",
        files={"file": ("AIS_ABCDE1234F_2025-26.json", encrypted_blob.encode("utf-8"), "application/json")},
    )
    assert r_locked.status_code == 200
    d_locked = r_locked.json()
    assert d_locked["detected_doc_type"] == "ais"
    assert d_locked["is_encrypted"] is True
    assert d_locked["requires_password"] is True
    assert d_locked["overall_confidence"] == 0.0
    assert any("AES-256" in w for w in d_locked["warnings"])
    assert not any("Invalid JSON syntax" in w for w in d_locked["warnings"])

    # (b) Upload WITH uppercase password ("ABCDE1234F15081995") -> unlocks & extracts exact v15.0.0 fields!
    r_unlocked = client.post(
        "/api/documents/parse",
        files={"file": ("AIS_ABCDE1234F_2025-26.json", encrypted_blob.encode("utf-8"), "application/json")},
        data={"password": "ABCDE1234F15081995"},
    )
    assert r_unlocked.status_code == 200
    d_un = r_unlocked.json()
    assert d_un["detected_doc_type"] == "ais"
    assert d_un["is_encrypted"] is True
    assert d_un["requires_password"] is False
    assert d_un["assessment_year"] == "2026-27"

    mp = d_un["mapped_tax_payload"]
    assert mp["taxpayer_profile"]["pan"] == "ABCDE1234F"
    assert mp["taxpayer_profile"]["name"] == "Aarav Sharma"
    assert mp["taxpayer_profile"]["age"] == 30
    assert mp["salary"]["gross_salary"] == 3250000  # max(28L TDS-192, 32.5L Ann.II)
    assert mp["salary"]["perquisites"] == 650000    # RSU perquisite u/s 17(2)
    assert mp["other_income"]["dividends"] == 75000  # deduplicated max(60k TDS-194, 75k SFT-015)
    assert mp["other_income"]["savings_interest"] == 18500  # Inactive ₹9,999 ignored
    assert mp["other_income"]["fd_interest"] == 50000       # deduplicated TDS-194A & SFT-016(TD)
    assert mp["capital_gains"]["stcg_111a_post_jul23"] == 90000
    assert mp["capital_gains"]["ltcg_112a_post_jul23"] == 200000
    assert mp["taxes_paid"]["tds_salary"] == 510000   # Duplicate ₹5.1L ignored
    assert mp["taxes_paid"]["tds_other"] == 11000     # 6,000 + 5,000
    assert mp["taxes_paid"]["advance_tax"] == 35000

    # (c) Unlock via pan_hint + 8-digit DDMMYYYY password in JSON body
    r_pan_hint = client.post(
        "/api/documents/parse",
        json={"raw_text": encrypted_blob, "password": "15081995", "pan_hint": "ABCDE1234F"},
    )
    assert r_pan_hint.status_code == 200
    assert r_pan_hint.json()["requires_password"] is False
    assert r_pan_hint.json()["mapped_tax_payload"]["salary"]["gross_salary"] == 3250000

    # (d) Unlocked AIS PDF text with multi-crore Indian comma formatting (`3,38,17,047`)
    r_ais_pdf_txt = client.post(
        "/api/documents/parse",
        json={
            "raw_text": (
                "Annual Information Statement (AIS) - Financial Year: 2025-26\n"
                "PAN: ABCDE1234F\n"
                "Salary received (Section 192): 3,38,17,047\n"
                "Dividend received (Section 194): 1,25,000\n"
                "SFT-016 (SB) Savings Bank Interest: 28,450\n"
            ),
            "filename": "AIS_2025_26.pdf",
        },
    )
    assert r_ais_pdf_txt.status_code == 200
    assert r_ais_pdf_txt.json()["mapped_tax_payload"]["salary"]["gross_salary"] == 33817047
    assert r_ais_pdf_txt.json()["mapped_tax_payload"]["other_income"]["dividends"] == 125000
    assert r_ais_pdf_txt.json()["mapped_tax_payload"]["other_income"]["savings_interest"] == 28450


def test_official_itr2_json_smart_26as_pdf_password_and_traces_txt() -> None:
    import sys
    import types
    from backend.services.document_scanner import _build_pdf_password_candidates

    # 1) Official CBDT ITR-2 JSON (`659590000123456.json`) with PartA_GEN1, PartB-TI, ScheduleS, ScheduleCGFor23, ScheduleVIA & PartB_TTI
    official_itr2 = {
        "ITR": {
            "ITR2": {
                "Form_ITR2": {
                    "FormName": "ITR-2",
                    "AssessmentYear": "2025",
                },
                "PartA_GEN1": {
                    "PersonalInfo": {
                        "AssesseeName": {"FirstName": "AARAV", "SurNameOrOrgName": "SHARMA"},
                        "PAN": "ABCDE1234F",
                    },
                    "FilingStatus": {
                        "ReturnFileSec": 11,
                        "OptOutNewTaxRegime": "Y",
                    },
                },
                "ScheduleS": {
                    "TotalGrossSalary": 2950000,
                    "TotIncUnderHeadSalaries": 2900000,
                },
                "ScheduleCGFor23": {
                    "TotScheduleCGFor23": 325000,
                },
                "ScheduleVIA": {
                    "DeductUndChapVIA": {
                        "Section80C": 150000,
                        "Section80D": 50000,
                        "Section80CCD1B": 50000,
                        "Section80CCDEmployer": 140000,
                        "Section80TTA": 10000,
                    }
                },
                "PartB-TI": {
                    "Salaries": 2900000,
                    "IncFromOS": {"TotOthSrcNoRaceHorse": 64000},
                    "CapGain": {"TotalCapGains": 325000},
                    "TotalIncome": 2889000,
                },
                "PartB_TTI": {
                    "ComputationOfTaxLiability": {
                        "TaxPayableOnTI": {"TaxPayableOnTotInc": 612000},
                        "GrossTaxLiability": 636480,
                        "AggregateTaxInterestLiability": 636480,
                    },
                    "TaxPaid": {
                        "TaxesPaid": {
                            "TDS": 615000,
                            "TCS": 0,
                            "AdvanceTax": 35000,
                            "SelfAssessmentTax": 0,
                            "TotalTaxesPaid": 650000,
                        }
                    },
                    "Refund": {
                        "RefundDue": 13520,
                    },
                },
            }
        }
    }

    r_itr2 = client.post(
        "/api/documents/parse",
        files={
            "file": (
                "659590000123456.json",
                json.dumps(official_itr2).encode("utf-8"),
                "application/json",
            )
        },
    )
    assert r_itr2.status_code == 200
    d_itr2 = r_itr2.json()
    assert d_itr2["detected_doc_type"] == "itr_json"
    assert d_itr2["assessment_year"] == "2025-26"
    filed = d_itr2["mapped_tax_payload"]["filed_itr"]
    assert filed["itr_form"] == "ITR-2"
    assert filed["regime_chosen"] == "old"
    assert filed["reported_gross_salary"] == 2950000
    assert filed["reported_other_income"] == 64000
    assert filed["reported_capital_gains"] == 325000
    assert filed["claimed_deductions"]["sec_80c"] == 150000
    assert filed["claimed_deductions"]["sec_80d"] == 50000
    assert filed["claimed_deductions"]["sec_80ccd_1b"] == 50000
    assert filed["claimed_deductions"]["sec_80ccd_2"] == 140000
    assert filed["claimed_deductions"]["sec_80tta"] == 10000
    assert filed["tax_liability_filed"] == 636480
    assert filed["tax_paid_claimed"] == 650000
    assert filed["tds_claimed"] == 615000
    assert filed["refund_claimed"] == 13520

    # 2) Smart Multi-Format PDF Password Auto-Derivation (`abcde1234f15081995` -> unlocks 8-digit `15081995` 26AS PDF!)
    cands = _build_pdf_password_candidates("abcde1234f15081995")
    assert "15081995" in cands
    assert "ABCDE1234F" in cands
    assert "abcde1234f" in cands
    assert "ABCDE1234F15081995" in cands

    cands_from_hint = _build_pdf_password_candidates("15081995", pan_hint="ABCDE1234F")
    assert "abcde1234f15081995" in cands_from_hint
    assert "ABCDE1234F15081995" in cands_from_hint

    # Verify end-to-end encrypted 26AS PDF unlock when user enters `abcde1234f15081995`
    class _FakePage:
        def extract_text(self) -> str:
            return (
                "FORM 26AS - ANNUAL TAX STATEMENT UNDER SECTION 203AA\n"
                "Assessment Year: 2025-26 | PAN: ABCDE1234F\n"
                "1. ACME TECH INDIA | 192 | Rs. 29,50,000 | Rs. 6,15,000\n"
            )

    class _FakeEncrypted26ASPdfReader:
        def __init__(self, _stream: object) -> None:
            self.is_encrypted = True
            self._unlocked = False
            self.pages = [_FakePage()]

        def decrypt(self, pw: str) -> int:
            # TRACES Form 26AS PDF ONLY unlocks with 8-digit DDMMYYYY ("15081995")!
            if pw == "15081995":
                self._unlocked = True
                return 1
            return 0

        def get_form_text_fields(self) -> dict:
            return {}

    fake_pypdf = types.ModuleType("pypdf")
    fake_pypdf.PdfReader = _FakeEncrypted26ASPdfReader  # type: ignore[attr-defined]
    prev_pypdf = sys.modules.get("pypdf")
    sys.modules["pypdf"] = fake_pypdf
    try:
        r_26as_locked = client.post(
            "/api/documents/parse",
            files={"file": ("ABCDE1234F-2025.pdf", b"%PDF-1.4\n%locked", "application/pdf")},
            data={"doc_type_hint": "form26as"},
        )
        assert r_26as_locked.status_code == 200
        assert r_26as_locked.json()["requires_password"] is True

        r_26as_unlocked = client.post(
            "/api/documents/parse",
            files={"file": ("ABCDE1234F-2025.pdf", b"%PDF-1.4\n%locked", "application/pdf")},
            data={"password": "abcde1234f15081995"},
        )
        assert r_26as_unlocked.status_code == 200
        d_26as_pdf = r_26as_unlocked.json()
        assert d_26as_pdf["requires_password"] is False
        assert d_26as_pdf["detected_doc_type"] == "form26as"
        assert d_26as_pdf["mapped_tax_payload"]["taxes_paid"]["tds_salary"] == 615000
    finally:
        if prev_pypdf is None:
            sys.modules.pop("pypdf", None)
        else:
            sys.modules["pypdf"] = prev_pypdf

    # 3) TRACES `.txt` (`^`-delimited large > 1,500 entry export)
    traces_txt = (
        "28-Nov-2026^Annual Tax Statement under Section 203AA^Assessment Year: 2025-26^\n"
        "PAN^ABCDE1234F^Name^AARAV SHARMA^\n"
        "^PART A - Details of Tax Deducted at Source^\n"
        "1^ACME TECH INDIA PVT LTD^BLRA12345E^2950000.00^615000.00^615000.00^\n"
        "^1^192^31-Mar-2025^F^07-Apr-2025^2950000.00^615000.00^615000.00^\n"
        "2^HDFC BANK LTD^MUMH00112C^52000.00^5200.00^5200.00^\n"
        "^1^194A^31-Mar-2025^F^10-Apr-2025^52000.00^5200.00^5200.00^\n"
        "3^INFOSYS LTD^BLRI99887D^60000.00^6000.00^6000.00^\n"
        "^1^194^15-Nov-2024^F^05-Dec-2024^60000.00^6000.00^6000.00^\n"
        "^PART C - Details of Tax Paid (Other than TDS or TCS)^\n"
        "1^0510029^15-Dec-2024^04521^100^Advance Tax^35000.00^\n"
    ).encode("utf-8")

    r_traces_txt = client.post(
        "/api/documents/parse",
        files={"file": ("ABCDE1234F_26AS_2025_26.txt", traces_txt, "text/plain")},
    )
    assert r_traces_txt.status_code == 200
    d_tr = r_traces_txt.json()
    assert d_tr["detected_doc_type"] == "form26as"
    assert d_tr["assessment_year"] == "2025-26"
    assert d_tr["mapped_tax_payload"]["salary"]["gross_salary"] == 2950000
    assert d_tr["mapped_tax_payload"]["other_income"]["fd_interest"] == 52000
    assert d_tr["mapped_tax_payload"]["other_income"]["dividends"] == 60000
    assert d_tr["mapped_tax_payload"]["taxes_paid"]["tds_salary"] == 615000
    assert d_tr["mapped_tax_payload"]["taxes_paid"]["tds_other"] == 11200
    assert d_tr["mapped_tax_payload"]["taxes_paid"]["advance_tax"] == 35000


if __name__ == "__main__":
    unittest.main(verbosity=2)

