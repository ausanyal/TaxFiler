"""Opaque-Box, Requirement-Driven 4-Tier E2E Test Suite (`tests/test_e2e_worked_examples.py`).

Tests TaxFiler Multi-Country Expansion (Australia AU, India IN, United States US)
exclusively through the HTTP REST API (`backend._compat.TestClient(app)`) and
statutory JSON reference artifacts under `tax_data/`.

Zero internal `tax_engine` module imports are permitted in this file.

Tiers (filterable via `python3 -m unittest -k test_tier1` .. `-k test_tier4`):
  - Tier 1 (`Tier1FeatureCoverageTests`): >= 5 isolated happy-path tests per feature area (F1-F7).
  - Tier 2 (`Tier2BoundaryCornerTests`): >= 5 boundary, cliff, and negative-input tests per feature area.
  - Tier 3 (`Tier3CrossFeatureCombinationTests`): Pairwise cross-feature combinations across endpoints.
  - Tier 4 (`Tier4WorkedExamplesTests`): All 8 canonical reference worked examples
    (AU-1, AU-2A, AU-2B, IN-1, IN-2A, IN-2B, US-1, US-2) + `demo_personas.json` consistency.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend._compat import TestClient  # noqa: E402
from backend.main import app  # noqa: E402

client = TestClient(app)
TAX_DATA_DIR = ROOT_DIR / "tax_data"


# ---------------------------------------------------------------------------
# Opaque-box assertion & response-extraction helpers (no crashing KeyErrors)
# ---------------------------------------------------------------------------


def _safe_json(resp: Any, context: str, tc: unittest.TestCase) -> Dict[str, Any]:
    """Decode JSON body safely or fail with an explicit requirement assertion."""
    try:
        data = resp.json()
    except Exception as exc:
        tc.fail(f"{context}: expected JSON body (HTTP {resp.status_code}), got error {exc}: {resp.text[:300]}")
    tc.assertIsInstance(data, dict, f"{context}: expected JSON object response, got {type(data).__name__}")
    return data


def _post_json(
    path: str,
    payload: Dict[str, Any],
    context: str,
    tc: unittest.TestCase,
    expected_status: int = 200,
) -> Dict[str, Any]:
    """POST JSON via TestClient and assert expected status cleanly."""
    resp = client.post(path, json=payload)
    tc.assertEqual(
        resp.status_code,
        expected_status,
        f"{context}: POST {path} returned HTTP {resp.status_code} (expected {expected_status}): {resp.text[:400]}",
    )
    return _safe_json(resp, context, tc)


def _get_json(
    path: str,
    context: str,
    tc: unittest.TestCase,
    expected_status: int = 200,
) -> Dict[str, Any]:
    """GET via TestClient (no params= kwarg) and assert expected status cleanly."""
    resp = client.get(path)
    tc.assertEqual(
        resp.status_code,
        expected_status,
        f"{context}: GET {path} returned HTTP {resp.status_code} (expected {expected_status}): {resp.text[:400]}",
    )
    return _safe_json(resp, context, tc)


def _num(val: Any, default: Optional[float] = None) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return float(val)
    try:
        return float(str(val).replace(",", "").strip())
    except ValueError:
        return default


def _pick_num(d: Dict[str, Any], keys: Iterable[str], context: str, tc: unittest.TestCase) -> float:
    """Read the first present numeric key from `d` or raise a clear AssertionError."""
    for k in keys:
        if k in d and d[k] is not None:
            parsed = _num(d[k])
            if parsed is not None:
                return parsed
    tc.fail(f"{context}: expected one of numeric keys {list(keys)} in response keys {sorted(d.keys())}")
    return 0.0  # unreachable


def _primary_regime(body: Dict[str, Any], context: str, tc: unittest.TestCase) -> Dict[str, Any]:
    """Extract the active/recommended regime/entity computation dict from /api/calculate."""
    if isinstance(body.get("selected_regime_result"), dict) and body["selected_regime_result"]:
        return body["selected_regime_result"]
    rec = str(body.get("recommended_regime") or "").lower()
    if rec in ("new", "standard") and isinstance(body.get("new_regime"), dict):
        return body["new_regime"]
    if rec in ("old", "itemized") and isinstance(body.get("old_regime"), dict):
        return body["old_regime"]
    for candidate in ("standard_deduction_regime", "new_regime", "old_regime", "entity_result", "corporate_regime"):
        if isinstance(body.get(candidate), dict) and body[candidate]:
            return body[candidate]
    tc.fail(f"{context}: /api/calculate missing regime computation dict in keys {sorted(body.keys())}")
    return {}


def _assert_close(
    tc: unittest.TestCase,
    actual: float,
    expected: float,
    tol: float,
    label: str,
) -> None:
    tc.assertLessEqual(
        abs(actual - expected),
        tol,
        f"{label}: expected {expected} (±{tol}), got {actual} (diff={actual - expected:+.2f})",
    )


def _collect_json_files(country_dir: Path) -> List[Path]:
    if not country_dir.is_dir():
        return []
    return sorted(p for p in country_dir.rglob("*.json") if p.is_file())


def _flatten_strings(obj: Any) -> str:
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        return " ".join(_flatten_strings(v) for v in obj.values())
    if isinstance(obj, list):
        return " ".join(_flatten_strings(x) for x in obj)
    return str(obj)


# ---------------------------------------------------------------------------
# Canonical Worked Example Payloads (shared across Tiers 1, 3, 4)
# ---------------------------------------------------------------------------


def _au1_resident_payload() -> Dict[str, Any]:
    return {
        "country": "AU",
        "assessment_year": "2025-26",
        "tax_year": "2025-26",
        "taxpayer_profile": {
            "name": "AU-1 Resident Individual",
            "age": 31,
            "residential_status": "resident",
            "entity_type": "individual",
            "has_private_hospital_cover": False,
            "has_help_debt": True,
            "help_debt_balance": 25000.0,
        },
        "salary": {
            "gross_salary": 115000.0,
        },
        "capital_gains": {
            "au_ltcg_gross": 8000.0,
            "held_over_12_months": True,
        },
        "other_income": {
            "franked_dividends": 3500.0,
            "franking_credits": 1500.0,
        },
        "deductions": {
            "wfh_hours": 400.0,
            "car_km": 1200.0,
            "dgr_donations": 500.0,
            "personal_super_contribution": 5000.0,
        },
        "taxes_paid": {
            "payg_withheld": 28000.0,
        },
    }


def _au2a_sole_trader_payload() -> Dict[str, Any]:
    return {
        "country": "AU",
        "assessment_year": "2025-26",
        "tax_year": "2025-26",
        "taxpayer_profile": {
            "name": "AU-2A Sole Trader",
            "age": 38,
            "residential_status": "resident",
            "entity_type": "sole_trader",
            "has_private_hospital_cover": True,
            "has_help_debt": False,
        },
        "business_profession": {
            "entity_type": "sole_trader",
            "turnover": 240000.0,
            "operating_expenses": 56000.0,
            "instant_asset_write_off": 12000.0,
        },
        "taxes_paid": {
            "payg_instalments": 40000.0,
        },
    }


def _au2b_bre_company_payload() -> Dict[str, Any]:
    return {
        "country": "AU",
        "assessment_year": "2025-26",
        "tax_year": "2025-26",
        "taxpayer_profile": {
            "name": "AU-2B BRE Company Pty Ltd",
            "entity_type": "company",
            "is_base_rate_entity": True,
        },
        "business_profession": {
            "entity_type": "company",
            "is_base_rate_entity": True,
            "trading_income": 1200000.0,
            "passive_income": 24000.0,
            "operating_expenses": 904000.0,
        },
    }


def _in1_salaried_cg_payload() -> Dict[str, Any]:
    return {
        "country": "IN",
        "assessment_year": "2026-27",
        "chosen_regime": "new",
        "taxpayer_profile": {
            "name": "IN-1 Salaried Investor",
            "age": 32,
            "residential_status": "ROR",
            "employer_type": "private",
        },
        "salary": {
            "gross_salary": 1800000.0,
            "basic_plus_da": 900000.0,
            "employer_nps_80ccd2": 126000.0,
        },
        "capital_gains": {
            "stcg_111a_post_jul23": 150000.0,
            "ltcg_112a_post_jul23": 225000.0,
        },
        "deductions": {
            "sec_80ccd_2": 126000.0,
        },
        "taxes_paid": {
            "tds_salary": 150000.0,
        },
    }


def _in2a_presumptive_payload() -> Dict[str, Any]:
    return {
        "country": "IN",
        "assessment_year": "2026-27",
        "chosen_regime": "new",
        "taxpayer_profile": {
            "name": "IN-2A Presumptive MSME",
            "age": 36,
            "residential_status": "ROR",
        },
        "business_profession": {
            "sec_44ad_digital_turnover": 12000000.0,
            "sec_44ad_cash_turnover": 2000000.0,
            "sec_44ada_gross_receipts": 1000000.0,
            "sec_44ada_declared_profit_pct": 50.0,
        },
    }


def _in2b_company_115baa_payload() -> Dict[str, Any]:
    return {
        "country": "IN",
        "assessment_year": "2026-27",
        "chosen_regime": "115baa",
        "taxpayer_profile": {
            "name": "IN-2B Domestic Company",
            "entity_type": "domestic_company",
            "tax_regime_section": "115BAA",
        },
        "business_profession": {
            "entity_type": "domestic_company",
            "sec_115baa_opted": True,
            "regular_business_net_profit": 8000000.0,
            "taxable_profit": 8000000.0,
        },
    }


def _us1_single_individual_payload() -> Dict[str, Any]:
    return {
        "country": "US",
        "assessment_year": "2025",
        "tax_year": "2025",
        "taxpayer_profile": {
            "name": "US-1 Single Consultant",
            "filing_status": "single",
            "entity_type": "individual",
        },
        "salary": {
            "gross_salary": 140000.0,
        },
        "business_profession": {
            "entity_type": "sole_proprietor",
            "nec_1099_income": 30000.0,
            "qbi_eligible": True,
        },
        "capital_gains": {
            "us_long_term_gains": 15000.0,
        },
        "deductions": {
            "k401_contribution": 23500.0,
        },
        "taxes_paid": {
            "federal_withheld": 24000.0,
        },
        "k401_contribution": 23500.0,
        "nec_1099_income": 30000.0,
        "w2_wages": 140000.0,
        "long_term_cg": 15000.0,
        "federal_withheld": 24000.0,
    }


def _us2_scorp_mfj_payload() -> Dict[str, Any]:
    return {
        "country": "US",
        "assessment_year": "2025",
        "tax_year": "2025",
        "taxpayer_profile": {
            "name": "US-2 S-Corp Owner MFJ",
            "filing_status": "mfj",
            "entity_type": "s_corp",
        },
        "salary": {
            "gross_salary": 100000.0,
        },
        "business_profession": {
            "entity_type": "s_corp",
            "form_type": "1120-S",
            "gross_revenue": 450000.0,
            "operating_expenses": 110000.0,
            "bonus_depreciation": 20000.0,
            "post_jan19_bonus_depreciation": True,
            "meals_expense": 4000.0,
            "officer_w2_salary": 100000.0,
            "employer_fica": 7650.0,
            "qbi_eligible": True,
        },
        "w2_wages": 100000.0,
    }


# ===========================================================================
# TIER 1: Isolated Feature Coverage (>= 5 happy-path tests per feature F1-F7)
# ===========================================================================


class Tier1FeatureCoverageTests(unittest.TestCase):
    """Tier 1: Isolated happy-path functional coverage across F1-F7 (AU, IN, US)."""

    # --- F1: Statutory tax_data/ & Meta Endpoints (6 tests) ---

    def test_tier1_f1_tax_data_artifacts_and_official_citations(self) -> None:
        expected_domains = {
            "au": ("ato.gov.au",),
            "in": ("incometax.gov.in", "incometaxindia.gov.in"),
            "us": ("irs.gov",),
        }
        for cc, domains in expected_domains.items():
            cdir = TAX_DATA_DIR / cc
            self.assertTrue(
                cdir.is_dir(),
                f"REQ R1/R3/AC1 (F1): Missing statutory reference folder 'tax_data/{cc}/'.",
            )
            json_files = _collect_json_files(cdir)
            self.assertGreaterEqual(
                len(json_files),
                2,
                f"REQ R1/R3/AC1 (F1): Expected >=2 statutory/persona JSON artifacts under tax_data/{cc}/, found {len(json_files)}.",
            )
            combined_text = []
            for jf in json_files:
                try:
                    parsed = json.loads(jf.read_text(encoding="utf-8"))
                except Exception as exc:
                    self.fail(f"REQ AC1 (F1): Invalid JSON in {jf}: {exc}")
                combined_text.append(_flatten_strings(parsed).lower())
            corpus = " ".join(combined_text)
            self.assertTrue(
                any(dom in corpus for dom in domains),
                f"REQ AC1 (F1): tax_data/{cc}/ artifacts must cite official domain(s) {domains}.",
            )

    def test_tier1_f1_health_advertises_au_in_us(self) -> None:
        body = _get_json("/api/health", "REQ R1/R3 (F1 health)", self)
        self.assertEqual(body.get("status"), "ok", "REQ F1: /api/health status must be 'ok'.")
        countries = body.get("supported_countries") or []
        codes = {c.get("code") for c in countries if isinstance(c, dict)}
        for cc in ("AU", "IN", "US"):
            self.assertIn(
                cc,
                codes,
                f"REQ R1/R3 (F1 health): /api/health supported_countries missing '{cc}', got {sorted(codes)}.",
            )

    def test_tier1_f1_countries_metadata_currencies_forms_years(self) -> None:
        body = _get_json("/api/countries", "REQ R1/R3 (F1 countries)", self)
        countries = {c.get("code"): c for c in (body.get("countries") or []) if isinstance(c, dict)}
        expected = {
            "AU": ("AUD", ["2024-25", "2025-26"]),
            "IN": ("INR", ["2025-26", "2026-27"]),
            "US": ("USD", ["2025", "2026"]),
        }
        for cc, (curr, years_sub) in expected.items():
            self.assertIn(cc, countries, f"REQ R1/R3 (F1): /api/countries missing '{cc}'.")
            entry = countries[cc]
            self.assertEqual(entry.get("currency"), curr, f"REQ F1: {cc} currency must be '{curr}'.")
            self.assertTrue(entry.get("supported_forms"), f"REQ F1: {cc} supported_forms must be non-empty.")
            ay_list = [str(y.get("ay") or y.get("fy") or y) for y in (entry.get("assessment_years") or [])]
            ty_list = [str(y) for y in (entry.get("tax_years") or [])]
            all_yrs = " ".join(ay_list + ty_list)
            for yr in years_sub:
                self.assertIn(yr, all_yrs, f"REQ F1: {cc} missing tax/assessment year '{yr}' in {all_yrs}.")

    def test_tier1_f1_personas_cover_all_three_countries(self) -> None:
        body = _get_json("/api/personas", "REQ R1/R2/R3 (F1 personas)", self)
        personas = body.get("personas") or []
        by_country: Dict[str, List[Dict[str, Any]]] = {}
        for p in personas:
            if isinstance(p, dict):
                by_country.setdefault(str(p.get("country") or "IN").upper(), []).append(p)
        for cc in ("AU", "IN", "US"):
            self.assertGreaterEqual(
                len(by_country.get(cc, [])),
                1,
                f"REQ R1/R2/R3 (F1): /api/personas must include at least 1 persona for '{cc}', got {list(by_country.keys())}.",
            )
            pid = by_country[cc][0].get("id")
            detail = _get_json(f"/api/personas/{pid}", f"REQ F1: GET /api/personas/{pid}", self)
            pdata = detail.get("persona") or {}
            self.assertEqual(str(pdata.get("country") or "").upper(), cc, f"REQ F1: Persona {pid} country mismatch.")
            self.assertIsInstance(pdata.get("tax_input"), dict, f"REQ F1: Persona {pid} missing tax_input dict.")

    def test_tier1_f1_portal_guides_country_aware(self) -> None:
        base = _get_json("/api/portal-guides", "REQ F1 portal-guides default", self)
        self.assertGreaterEqual(len(base.get("guides") or []), 1, "REQ F1: /api/portal-guides must return guides.")
        for cc, doms in (("AU", ("ato.gov.au", "my.gov.au")), ("IN", ("incometax.gov.in",)), ("US", ("irs.gov",))):
            body = _get_json(f"/api/portal-guides?country={cc}", f"REQ R1/R2/R3 (F1 guides {cc})", self)
            guides = body.get("guides") or []
            self.assertGreaterEqual(len(guides), 1, f"REQ F1: /api/portal-guides?country={cc} returned 0 guides.")
            blob = _flatten_strings(body).lower()
            self.assertTrue(
                any(d in blob for d in doms),
                f"REQ R1/R2/R3 (F1): /api/portal-guides?country={cc} must reference {doms}, got: {body.get('portal_url')}",
            )

    def test_tier1_f1_unknown_persona_and_api_404(self) -> None:
        r_p = client.get("/api/personas/nonexistent_persona_id_9999")
        self.assertEqual(r_p.status_code, 404, "REQ F1: unknown persona must return 404.")
        r_api = client.get("/api/unknown-route-check")
        self.assertEqual(r_api.status_code, 404, "REQ F1: unknown /api/* route must return 404.")

    # --- F2: AU Individual & Business Calculation (6 tests) ---

    def test_tier1_f2_au_resident_stage3_lito_medicare(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "tax_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": True},
                "salary": {"gross_salary": 50000.0},
            },
            "REQ R1 (F2 AU Resident Stage 3 + LITO + Medicare)",
            self,
        )
        self.assertEqual(body.get("currency"), "AUD", "REQ R1 (F2): AU currency must be AUD.")
        reg = _primary_regime(body, "REQ R1 (F2 AU Resident)", self)
        # Stage 3 on $50k: 16%*(45000-18200)=$4288 + 30%*(50000-45000)=$1500 = $5788
        # LITO on $50k (Stage 1 taper $700->$325 at $45k): $325 - ($50000-$45000)*0.015 = $250 -> Basic tax $5538 + 2% Medicare $1000 = $6538
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "F2 AU Resident", self), 6538.0, 2.0, "AU $50k resident total tax")

    def test_tier1_f2_au_non_resident_and_whm(self) -> None:
        nr_body = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "non_resident"},
                "salary": {"gross_salary": 80000.0},
            },
            "REQ R1 (F2 AU Non-Resident)",
            self,
        )
        nr_reg = _primary_regime(nr_body, "REQ R1 (F2 AU Non-Resident)", self)
        # Non-resident: 30% from $0 up to $135,000 -> $24,000 (no tax-free threshold, no Medicare Levy)
        _assert_close(self, _pick_num(nr_reg, ["total_tax_liability"], "F2 AU Non-Resident", self), 24000.0, 2.0, "AU $80k non-resident tax")

        whm_body = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "whm"},
                "salary": {"gross_salary": 45000.0},
            },
            "REQ R1 (F2 AU WHM)",
            self,
        )
        whm_reg = _primary_regime(whm_body, "REQ R1 (F2 AU WHM)", self)
        # WHM: 15% flat up to $45,000 = $6,750 (no Medicare Levy)
        _assert_close(self, _pick_num(whm_reg, ["total_tax_liability"], "F2 AU WHM", self), 6750.0, 2.0, "AU $45k WHM tax")

    def test_tier1_f2_au_sole_trader_sbito_cap(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "entity_type": "sole_trader", "has_private_hospital_cover": True},
                "business_profession": {"entity_type": "sole_trader", "turnover": 120000.0, "operating_expenses": 20000.0},
            },
            "REQ R1 (F2 AU Sole Trader SBITO)",
            self,
        )
        reg = _primary_regime(body, "REQ R1 (F2 AU Sole Trader)", self)
        # $100k TI: Stage 3 = 4288 + 30%*55000(16500) = $20,788; SBITO = -$1,000; Medicare = $2,000 -> $21,788
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "F2 AU Sole Trader", self), 21788.0, 2.0, "AU $100k sole trader w/ SBITO")

    def test_tier1_f2_au_base_rate_entity_25_vs_standard_30(self) -> None:
        bre = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"entity_type": "company", "is_base_rate_entity": True},
                "business_profession": {"entity_type": "company", "is_base_rate_entity": True, "trading_income": 380000.0, "passive_income": 20000.0, "operating_expenses": 300000.0},
            },
            "REQ R1 (F2 AU BRE 25%)",
            self,
        )
        std = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"entity_type": "company", "is_base_rate_entity": False},
                "business_profession": {"entity_type": "company", "is_base_rate_entity": False, "trading_income": 10000.0, "passive_income": 90000.0, "operating_expenses": 0.0},
            },
            "REQ R1 (F2 AU Standard Company 30%)",
            self,
        )
        _assert_close(self, _pick_num(_primary_regime(bre, "BRE", self), ["total_tax_liability"], "BRE", self), 25000.0, 2.0, "AU BRE 25% company tax")
        _assert_close(self, _pick_num(_primary_regime(std, "Std Co", self), ["total_tax_liability"], "Std Co", self), 30000.0, 2.0, "AU Standard 30% company tax")

    def test_tier1_f2_au_cgt_50pct_discount(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": True},
                "salary": {"gross_salary": 60000.0},
                "capital_gains": {"au_ltcg_gross": 20000.0, "held_over_12_months": True},
            },
            "REQ R1 (F2 AU CGT 50% discount)",
            self,
        )
        reg = _primary_regime(body, "REQ R1 (F2 AU CGT)", self)
        # Assessable = $60k + 50%*$20k = $70k; Stage 3: $4288 + 30%*$25k ($7500) = $11,788; Medicare 2%=$1,400 -> $13,188
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "F2 AU CGT TI", self), 70000.0, 2.0, "AU CGT 50% discount TI")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "F2 AU CGT Tax", self), 13188.0, 2.0, "AU CGT 50% discount tax")

    def test_tier1_f2_au_franked_dividends_grossup_and_offset(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": True},
                "salary": {"gross_salary": 50000.0},
                "other_income": {"franked_dividends": 3500.0, "franking_credits": 1500.0},
            },
            "REQ R1 (F2 AU Franked Dividends)",
            self,
        )
        reg = _primary_regime(body, "REQ R1 (F2 AU Franked)", self)
        # TI = $50k + $3,500 + $1,500 = $55k
        # Stage 3: $4288 + 30%*10000 = $7288; LITO (Stage 1 taper to $325 at $45k) = $325 - 10000*0.015 = $175 -> Basic $7113 + Medicare $1100 - Franking $1500 = $6713
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "F2 AU Franked TI", self), 55000.0, 2.0, "AU franked gross-up TI")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "F2 AU Franked Tax", self), 6713.0, 2.0, "AU franked net tax")

    # --- F3: IN Calculation & ITR Export (6 tests) ---

    def test_tier1_f3_in_new_regime_salary_std_ded_87a(self) -> None:
        body = _post_json(
            "/api/calculate",
            {"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 1200000.0}},
            "REQ R3 (F3 IN New Regime 87A)",
            self,
        )
        self.assertEqual(body.get("currency"), "INR")
        nr = body["new_regime"]
        self.assertEqual(nr["standard_deduction"], 75000)
        self.assertEqual(nr["normal_taxable_income"], 1125000)
        self.assertEqual(nr["total_tax_liability"], 0)

    def test_tier1_f3_in_old_regime_hra_80c_80d(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "salary": {"gross_salary": 1600000.0, "basic_plus_da": 800000.0, "hra_received": 320000.0, "rent_paid": 360000.0, "is_metro": True},
                "deductions": {"sec_80c": 150000.0, "sec_80d_self": 25000.0},
            },
            "REQ R3 (F3 IN Old Regime)",
            self,
        )
        old_r = body["old_regime"]
        self.assertGreater(old_r["exemptions_total"], 0, "REQ F3: Old Regime HRA exemption must be > 0.")
        self.assertGreaterEqual(old_r["chapter_via_deductions"], 175000, "REQ F3: Old Regime 80C+80D deductions must apply.")

    def test_tier1_f3_in_capital_gains_111a_112a(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "salary": {"gross_salary": 800000.0},
                "capital_gains": {"stcg_111a_post_jul23": 100000.0, "ltcg_112a_post_jul23": 225000.0},
            },
            "REQ R3 (F3 IN Capital Gains)",
            self,
        )
        nr = body["new_regime"]
        # 20% of 100k (20k) + 12.5% of (225k - 125k) (12.5k) = 32,500 + 4% cess = 33,800
        self.assertEqual(nr["special_rate_tax"], 32500)
        self.assertEqual(nr["total_tax_liability"], 33800)
        self.assertEqual(body["itr_form"]["recommended"], "ITR-2")

    def test_tier1_f3_in_presumptive_44ad_44ada_itr4(self) -> None:
        body = _post_json("/api/calculate", _in2a_presumptive_payload(), "REQ R3 (F3 IN Presumptive)", self)
        self.assertEqual(body["itr_form"]["recommended"], "ITR-4")
        _assert_close(self, body["new_regime"]["total_taxable_income"], 1380000.0, 10.0, "IN 44AD+44ADA TI")
        _assert_close(self, body["new_regime"]["total_tax_liability"], 90480.0, 10.0, "IN 44AD+44ADA Tax")

    def test_tier1_f3_in_domestic_company_115baa_and_partnership_40b(self) -> None:
        comp = _post_json("/api/calculate", _in2b_company_115baa_payload(), "REQ R3 (F3 IN 115BAA Company)", self)
        creg = _primary_regime(comp, "REQ R3 (F3 IN 115BAA)", self)
        _assert_close(self, _pick_num(creg, ["total_tax_liability"], "IN 115BAA tax", self), 2013440.0, 10.0, "IN 115BAA tax")

        firm = _post_json(
            "/api/calculate",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "taxpayer_profile": {"entity_type": "partnership_firm"},
                "business_profession": {
                    "entity_type": "partnership_firm",
                    "book_profit": 2000000.0,
                    "partner_remuneration": 1000000.0,
                    "regular_business_net_profit": 2000000.0,
                },
            },
            "REQ R3 (F3 IN Partnership Firm 40(b))",
            self,
        )
        freg = _primary_regime(firm, "REQ R3 (F3 IN Firm)", self)
        # Book profit 20L: 40(b) cap = 90% of 6L (5.4L) + 60% of 14L (8.4L) = 13.8L -> full 10L allowed -> taxable 10L @ 30% + 4% cess = 3,12,000
        _assert_close(self, _pick_num(freg, ["total_tax_liability"], "IN Firm 40(b) tax", self), 312000.0, 10.0, "IN Firm 40(b) tax")

    def test_tier1_f3_in_itr_export_json(self) -> None:
        body = _post_json("/api/itr/export-json", _in1_salaried_cg_payload(), "REQ R3 (F3 ITR export)", self)
        self.assertEqual(body.get("itr_form"), "ITR-2")
        self.assertTrue(str(body.get("filename") or "").endswith(".json"))
        self.assertIsInstance(body.get("itr_json"), dict)
        self.assertGreater(len(body["itr_json"]), 0)
        self.assertGreaterEqual(len(body.get("upload_checklist") or []), 2)

    # --- F4: US Individual & Business Calculation (6 tests) ---

    def test_tier1_f4_us_single_w2_401k_std_vs_itemized(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single"},
                "salary": {"gross_salary": 120000.0},
                "deductions": {"k401_contribution": 20000.0, "us_itemized_deductions": 25000.0},
                "k401_contribution": 20000.0,
            },
            "REQ R3 (F4 US Single Std vs Itemized)",
            self,
        )
        self.assertEqual(body.get("currency"), "USD")
        self.assertEqual(body.get("recommended_regime"), "itemized")
        self.assertGreater(body["new_regime"]["total_tax_liability"], body["old_regime"]["total_tax_liability"])

    def test_tier1_f4_us_mfj_ltcg_stacking(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "mfj"},
                "salary": {"gross_salary": 110000.0},
                "capital_gains": {"us_long_term_gains": 40000.0},
            },
            "REQ R3 (F4 US MFJ LTCG stacking)",
            self,
        )
        reg = _primary_regime(body, "REQ R3 (F4 US MFJ LTCG)", self)
        # MFJ 2025 std ded = $31,500 -> ord TI = $78,500; LTCG $40k stacked $78,500..$118,500: $18,200 @ 0% + $21,800 @ 15% = $3,270
        _assert_close(self, _pick_num(reg, ["special_rate_tax", "tax_on_special_income"], "US MFJ LTCG tax", self), 3270.0, 2.0, "US MFJ LTCG stacking")

    def test_tier1_f4_us_sole_proprietor_1099nec_se_qbi(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single", "entity_type": "sole_proprietor"},
                "business_profession": {"entity_type": "sole_proprietor", "nec_1099_income": 80000.0, "qbi_eligible": True},
                "nec_1099_income": 80000.0,
            },
            "REQ R3 (F4 US Sole Prop SE + QBI)",
            self,
        )
        reg = _primary_regime(body, "REQ R3 (F4 US Sole Prop)", self)
        # SE tax = 80000 * 0.9235 * 0.153 = $11,303.64; 50% SE ded = $5,651.82; AGI = $74,348.18
        # Std ded = $15,750 -> Taxable income before QBI = $58,598.18
        # IRC § 199A(a)(2): QBI ded = min(20% * $74,348.18 = $14,869.64, 20% * $58,598.18 = $11,719.64) = $11,719.64
        _assert_close(self, _pick_num(reg, ["self_employment_tax"], "US Sole Prop SE tax", self), 11303.64, 2.0, "US Sole Prop SE tax")
        qbi = _pick_num(reg, ["qbi_deduction", "qbi_199a_deduction"], "US Sole Prop QBI", self)
        _assert_close(self, qbi, 11719.64, 2.0, "US Sole Prop QBI 199A(a)(2)")
        self.assertLessEqual(
            qbi,
            11719.64 + 2.0,
            "REQ R3 (F4): IRC § 199A(a)(2) QBI deduction must respect 20% taxable-income cap ($11,719.64).",
        )

    def test_tier1_f4_us_scorp_1120s_k1_officer_w2(self) -> None:
        body = _post_json("/api/calculate", _us2_scorp_mfj_payload(), "REQ R3 (F4 US S-Corp 1120-S)", self)
        reg = _primary_regime(body, "REQ R3 (F4 US S-Corp)", self)
        corp_tax = _num(reg.get("corporate_tax", body.get("corporate_tax", 0.0)), 0.0)
        self.assertEqual(corp_tax, 0.0, "REQ R3 (F4): S-Corp pass-through entity must have $0 corporate tax.")
        _assert_close(self, _pick_num(reg, ["adjusted_gross_income", "gross_total_income"], "US S-Corp AGI", self), 310350.0, 2.0, "US S-Corp MFJ AGI")

    def test_tier1_f4_us_ccorp_flat_21pct(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"entity_type": "c_corp"},
                "business_profession": {"entity_type": "c_corp", "form_type": "1120", "gross_revenue": 500000.0, "operating_expenses": 300000.0},
            },
            "REQ R3 (F4 US C-Corp 21%)",
            self,
        )
        reg = _primary_regime(body, "REQ R3 (F4 US C-Corp)", self)
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "US C-Corp 21% tax", self), 42000.0, 2.0, "US C-Corp 21% IRC § 11 tax")

    def test_tier1_f4_us_ty2025_vs_ty2026_standard_deductions(self) -> None:
        r25 = _post_json(
            "/api/calculate",
            {"country": "US", "tax_year": "2025", "assessment_year": "2025", "taxpayer_profile": {"filing_status": "single"}, "salary": {"gross_salary": 80000.0}},
            "REQ R3 (F4 US TY 2025)",
            self,
        )
        r26 = _post_json(
            "/api/calculate",
            {"country": "US", "tax_year": "2026", "assessment_year": "2026", "taxpayer_profile": {"filing_status": "single"}, "salary": {"gross_salary": 80000.0}},
            "REQ R3 (F4 US TY 2026)",
            self,
        )
        self.assertEqual(r25["new_regime"]["standard_deduction"], 15750)
        self.assertEqual(r26["new_regime"]["standard_deduction"], 16100)

    # --- F5: Multi-Country Audit (5 tests) ---

    def test_tier1_f5_in_audit_form16_ais_26as_mismatch(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "IN",
                "assessment_year": "2025-26",
                "filed_itr": {
                    "itr_form": "ITR-1",
                    "regime_chosen": "old",
                    "reported_gross_salary": 1200000.0,
                    "reported_other_income": 0.0,
                    "tax_paid_claimed": 80000.0,
                    "tax_liability_filed": 80000.0,
                },
                "actual_truth_or_ais": {
                    "form16_gross_salary": 1200000.0,
                    "ais_fd_interest": 45000.0,
                    "form26as_total_tds": 84500.0,
                },
            },
            "REQ R3 (F5 IN Audit)",
            self,
        )
        self.assertEqual(body["financial_impact"]["underreported_income_total"], 45000)
        self.assertEqual(body["financial_impact"]["unclaimed_tds"], 4500)
        self.assertGreaterEqual(len(body.get("discrepancies") or []), 2)

    def test_tier1_f5_au_audit_ato_prefill_stp_mismatch(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "filed_itr": {
                    "itr_form": "Individual Tax Return",
                    "reported_gross_salary": 95000.0,
                    "reported_other_income": 0.0,
                    "claimed_deductions": {"work_related_deductions": 6500.0},
                    "tax_paid_claimed": 22000.0,
                },
                "actual_truth_or_ais": {
                    "stp_gross_salary": 95000.0,
                    "ato_prefill_interest": 3200.0,
                    "ato_prefill_payg_withheld": 23500.0,
                    "substantiated_deductions": 1200.0,
                },
            },
            "REQ R1/AC2 (F5 AU Audit)",
            self,
        )
        self.assertEqual(str(body.get("country") or "").upper(), "AU", "REQ R1 (F5): AU audit must echo country='AU'.")
        fi = body.get("financial_impact") or {}
        underreported = _num(fi.get("underreported_income_total"), 0.0) or 0.0
        self.assertGreaterEqual(
            underreported,
            3200.0,
            f"REQ R1/AC2 (F5 AU Audit): financial_impact.underreported_income_total must capture omitted $3,200 ATO prefill interest, got {fi}.",
        )
        tax_delta = max(
            abs(_num(fi.get("additional_tax_due"), 0.0) or 0.0),
            abs(_num(fi.get("underpaid_tax_due"), 0.0) or 0.0),
            abs(_num(fi.get("net_overpaid_or_refundable"), 0.0) or 0.0),
        )
        self.assertGreater(
            tax_delta,
            0.0,
            f"REQ R1/AC2 (F5 AU Audit): financial_impact must report non-zero tax impact, got {fi}.",
        )
        discs = body.get("discrepancies") or []
        self.assertGreaterEqual(len(discs), 1, "REQ R1 (F5): AU audit must flag pre-fill/deduction mismatch.")
        has_tax_impact = False
        for d in discs:
            filed_amt = _num(d.get("filed_amount"))
            actual_amt = _num(d.get("ais_or_26as_amount", d.get("actual_amount", d.get("ato_prefill_amount"))))
            diff_amt = _num(d.get("difference"), 0.0) or 0.0
            self.assertIsNotNone(filed_amt, f"REQ AC2 (F5 AU Audit): discrepancy missing filed_amount: {d}")
            self.assertIsNotNone(actual_amt, f"REQ AC2 (F5 AU Audit): discrepancy missing actual/prefill amount: {d}")
            self.assertNotEqual(filed_amt, actual_amt, f"REQ AC2 (F5 AU Audit): discrepancy must reflect filed != actual: {d}")
            self.assertGreater(abs(diff_amt), 0.0, f"REQ AC2 (F5 AU Audit): discrepancy must have non-zero difference: {d}")
            self.assertTrue(bool(d.get("explanation")), f"REQ AC3 (F5 AU Audit): discrepancy missing explanation: {d}")
            impact = max(
                abs(_num(d.get(k), 0.0) or 0.0)
                for k in ("tax_impact_aud", "tax_impact_inr", "tax_impact_usd", "tax_impact")
            )
            if impact > 0.0:
                has_tax_impact = True
        self.assertTrue(has_tax_impact, f"REQ AC2 (F5 AU Audit): at least one discrepancy must report non-zero tax impact: {discs}")
        rem = body.get("remediation") or {}
        self.assertTrue(bool(rem.get("recommended_section")), "REQ AC3 (F5 AU Audit): remediation must cite statutory section.")
        self.assertGreaterEqual(len(rem.get("steps") or []), 1, "REQ AC3 (F5 AU Audit): remediation must include concrete steps.")

    def test_tier1_f5_us_audit_irs_transcript_w2_1099_mismatch(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "US",
                "assessment_year": "2025",
                "filed_itr": {
                    "itr_form": "Form 1040",
                    "regime_chosen": "standard",
                    "reported_gross_salary": 110000.0,
                    "reported_business_income": 0.0,
                    "reported_other_income": 0.0,
                    "tax_paid_claimed": 19000.0,
                },
                "actual_truth_or_ais": {
                    "w2_wages": 110000.0,
                    "nec_1099_income": 18000.0,
                    "interest_1099_int": 2400.0,
                    "irs_transcript_withheld": 19000.0,
                },
            },
            "REQ R3/AC2 (F5 US Audit)",
            self,
        )
        self.assertEqual(str(body.get("country") or "").upper(), "US", "REQ R3 (F5): US audit must echo country='US'.")
        fi = body.get("financial_impact") or {}
        underreported = _num(fi.get("underreported_income_total"), 0.0) or 0.0
        self.assertGreaterEqual(
            underreported,
            18000.0,
            f"REQ R3/AC2 (F5 US Audit): financial_impact.underreported_income_total must capture >= $18,000 omitted 1099-NEC, got {fi}.",
        )
        tax_due = max(
            abs(_num(fi.get("additional_tax_due"), 0.0) or 0.0),
            abs(_num(fi.get("underpaid_tax_due"), 0.0) or 0.0),
        )
        self.assertGreater(
            tax_due,
            0.0,
            f"REQ R3/AC2 (F5 US Audit): financial_impact must report additional_tax_due > 0 for omitted 1099-NEC/INT, got {fi}.",
        )
        discs = body.get("discrepancies") or []
        self.assertGreaterEqual(len(discs), 1, "REQ R3 (F5): US audit must flag 1099-NEC / transcript mismatch.")
        has_tax_impact = False
        for d in discs:
            filed_amt = _num(d.get("filed_amount"))
            actual_amt = _num(d.get("ais_or_26as_amount", d.get("actual_amount", d.get("irs_transcript_amount"))))
            diff_amt = _num(d.get("difference"), 0.0) or 0.0
            self.assertIsNotNone(filed_amt, f"REQ AC2 (F5 US Audit): discrepancy missing filed_amount: {d}")
            self.assertIsNotNone(actual_amt, f"REQ AC2 (F5 US Audit): discrepancy missing actual/transcript amount: {d}")
            self.assertNotEqual(filed_amt, actual_amt, f"REQ AC2 (F5 US Audit): discrepancy must reflect filed != actual: {d}")
            self.assertGreater(abs(diff_amt), 0.0, f"REQ AC2 (F5 US Audit): discrepancy must have non-zero difference: {d}")
            self.assertTrue(bool(d.get("explanation")), f"REQ AC3 (F5 US Audit): discrepancy missing explanation: {d}")
            impact = max(
                abs(_num(d.get(k), 0.0) or 0.0)
                for k in ("tax_impact_usd", "tax_impact_inr", "tax_impact_aud", "tax_impact")
            )
            if impact > 0.0:
                has_tax_impact = True
        self.assertTrue(has_tax_impact, f"REQ AC2 (F5 US Audit): at least one discrepancy must report non-zero tax impact: {discs}")
        rem = body.get("remediation") or {}
        self.assertTrue(bool(rem.get("recommended_section")), "REQ AC3 (F5 US Audit): remediation must cite statutory section.")
        self.assertGreaterEqual(len(rem.get("steps") or []), 1, "REQ AC3 (F5 US Audit): remediation must include concrete steps.")

    def test_tier1_f5_audit_clean_healthy_return(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "IN",
                "assessment_year": "2025-26",
                "filed_itr": {
                    "itr_form": "ITR-1",
                    "regime_chosen": "new",
                    "reported_gross_salary": 1000000.0,
                    "reported_other_income": 5000.0,
                    "tax_paid_claimed": 44200.0,
                    "tax_liability_filed": 44200.0,
                },
                "actual_truth_or_ais": {
                    "form16_gross_salary": 1000000.0,
                    "ais_savings_interest": 5000.0,
                    "form26as_total_tds": 44200.0,
                },
            },
            "REQ AC2 (F5 Clean Audit)",
            self,
        )
        self.assertEqual(body.get("status"), "healthy")
        self.assertGreaterEqual(body.get("health_score", 0), 85)

    def test_tier1_f5_audit_structured_citations_and_remediation(self) -> None:
        rohan = _get_json("/api/personas/rohan", "REQ AC2 (F5 Rohan persona)", self)["persona"]
        body = _post_json("/api/audit", rohan["audit_input"], "REQ AC2 (F5 Rohan audit)", self)
        self.assertGreaterEqual(len(body.get("discrepancies") or []), 1)
        first = body["discrepancies"][0]
        self.assertIn("filed_amount", first)
        self.assertTrue(first.get("explanation"), "REQ AC3 (F5): Audit discrepancy must provide plain-English explanation.")
        rem = body.get("remediation") or {}
        self.assertTrue(rem.get("recommended_section"), "REQ AC3 (F5): Remediation must cite statutory section.")
        self.assertGreaterEqual(len(rem.get("steps") or []), 1, "REQ AC3 (F5): Remediation must include concrete steps.")

    # --- F6: Multi-Country Tax Optimization (5 tests) ---

    def test_tier1_f6_in_optimize_regime_breakeven_and_deductions(self) -> None:
        body = _post_json(
            "/api/optimize",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "salary": {"gross_salary": 1800000.0, "basic_plus_da": 900000.0, "hra_received": 300000.0, "rent_paid": 360000.0, "is_metro": True},
                "deductions": {"sec_80c": 50000.0},
            },
            "REQ R3 (F6 IN Optimize)",
            self,
        )
        self.assertIn("breakeven_deductions_for_old_regime", body)
        self.assertGreaterEqual(len(body.get("recommendations") or []), 1)
        self.assertIn("capital_gains_harvesting", body)

    def test_tier1_f6_au_optimize_concessional_super_and_mls(self) -> None:
        body = _post_json("/api/optimize", _au1_resident_payload(), "REQ R1 (F6 AU Optimize)", self)
        self.assertEqual(str(body.get("country") or "").upper(), "AU", "REQ R1 (F6): AU optimize must return country='AU'.")
        recs = body.get("recommendations") or []
        self.assertGreaterEqual(len(recs), 1, "REQ R1 (F6): AU optimize must return recommendations (super cap / MLS).")
        blob = _flatten_strings(recs).lower()
        self.assertTrue(
            "super" in blob or "medicare" in blob or "hospital" in blob,
            f"REQ R1 (F6): AU recommendations should mention super cap or private hospital cover MLS avoidance, got: {blob[:200]}",
        )

    def test_tier1_f6_us_optimize_401k_hsa_solo401k_qbi(self) -> None:
        body = _post_json(
            "/api/optimize",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single"},
                "salary": {"gross_salary": 150000.0},
                "business_profession": {"entity_type": "sole_proprietor", "nec_1099_income": 40000.0, "qbi_eligible": True},
                "nec_1099_income": 40000.0,
            },
            "REQ R3 (F6 US Optimize)",
            self,
        )
        self.assertEqual(str(body.get("country") or "").upper(), "US")
        recs = body.get("recommendations") or []
        self.assertGreaterEqual(len(recs), 1)
        self.assertGreater(body.get("max_potential_savings", 0), 0)

    def test_tier1_f6_optimize_quantified_savings_and_eligibility(self) -> None:
        in_headroom = {
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 1800000.0,
                "basic_plus_da": 900000.0,
                "hra_received": 300000.0,
                "rent_paid": 360000.0,
                "is_metro": True,
            },
            "deductions": {"sec_80c": 0.0},
        }
        us_headroom = {
            "country": "US",
            "tax_year": "2025",
            "assessment_year": "2025",
            "taxpayer_profile": {"filing_status": "single"},
            "salary": {"gross_salary": 120000.0},
            "k401_contribution": 0.0,
        }
        for label, payload in (("AU", _au1_resident_payload()), ("IN", in_headroom), ("US", us_headroom)):
            body = _post_json("/api/optimize", payload, f"REQ AC3 (F6 {label} quantified)", self)
            recs = body.get("recommendations") or []
            self.assertGreaterEqual(
                len(recs),
                1,
                f"REQ AC3 (F6 {label}): Headroom payload must produce >= 1 recommendation.",
            )
            savings = []
            for rec in recs:
                self.assertIn("annual_tax_saved", rec)
                saved = _num(rec["annual_tax_saved"], -1.0)
                self.assertIsNotNone(saved)
                self.assertGreaterEqual(saved, 0.0)
                savings.append(saved)
                self.assertTrue(
                    bool(rec.get("eligibility_conditions")),
                    f"REQ AC3 (F6 {label}): Recommendation {rec.get('id')} must include non-empty eligibility_conditions.",
                )
            self.assertGreater(
                max(savings),
                0.0,
                f"REQ AC3 (F6 {label}): At least one recommendation must yield annual_tax_saved > 0.",
            )

    def test_tier1_f6_optimize_what_if_delta(self) -> None:
        payload = {
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 2000000.0, "basic_plus_da": 1000000.0},
            "what_if": {"employer_nps_80ccd2": 100000.0},
        }
        body = _post_json("/api/optimize", payload, "REQ F6 What-If delta", self)
        wi = body.get("what_if_result") or {}
        self.assertGreater(wi.get("delta_saved", 0), 0, "REQ F6: Adding 80CCD(2) in What-If must produce positive delta_saved.")
        self.assertLess(wi["best_scenario_tax"], body["baseline_best_tax"])

    # --- F7: Residency, Notices, Assistant, Documents, Live Updates (6 tests) ---

    def test_tier1_f7_residency_check_in_au_us_no_section6_leak(self) -> None:
        r_in = _post_json(
            "/api/residency/check",
            {"country": "IN", "days_in_india_current_fy": 210, "days_in_india_preceding_7_fys": 900, "resident_in_2_of_10_preceding_fys": True},
            "REQ R3 (F7 IN Residency)",
            self,
        )
        self.assertEqual(r_in.get("status"), "ROR")
        self.assertIn("Section 6", str(r_in.get("section") or ""))

        r_us = _post_json(
            "/api/residency/check",
            {"country": "US", "days_current_year": 140, "days_prev_year_1": 150, "days_prev_year_2": 120},
            "REQ R3 (F7 US Residency SPT)",
            self,
        )
        self.assertEqual(r_us.get("status"), "RESIDENT_ALIEN")
        self.assertNotIn(
            "Section 6",
            str(r_us.get("section") or ""),
            "REQ R3 (F7): US residency check MUST NOT overwrite section with India 'Section 6'.",
        )

        r_au = _post_json(
            "/api/residency/check",
            {"country": "AU", "days_in_australia": 200, "days_current_year": 200, "resides_in_australia": True},
            "REQ R1 (F7 AU Residency)",
            self,
        )
        self.assertNotIn(
            "Section 6",
            str(r_au.get("section") or ""),
            "REQ R1 (F7): AU residency check MUST NOT return India 'Section 6'.",
        )
        self.assertIn("RESIDENT", str(r_au.get("status") or "").upper())

    def test_tier1_f7_notices_decode_in_au_us(self) -> None:
        n_in = _post_json(
            "/api/notices/decode",
            {"country": "IN", "notice_text": "Intimation u/s 143(1) Income Tax Act 1961 Demand Rs. 14,500"},
            "REQ R3 (F7 IN Notice)",
            self,
        )
        self.assertEqual(n_in.get("detected_section"), "143(1)")

        n_au = _post_json(
            "/api/notices/decode",
            {"country": "AU", "notice_text": "Australian Taxation Office Notice of Assessment FY 2025-26 Balance payable $2,450.00 TFN 123-456-789"},
            "REQ R1 (F7 AU Notice)",
            self,
        )
        self.assertEqual(str(n_au.get("country") or "").upper(), "AU", "REQ R1 (F7): AU notice decoder must return country='AU'.")
        self.assertGreaterEqual(len(n_au.get("portal_response_steps") or []), 1)

        n_us = _post_json(
            "/api/notices/decode",
            {"country": "US", "notice_text": "Department of the Treasury Internal Revenue Service Notice CP2000 Proposed changes to your 2024 Form 1040 Amount due $3,120"},
            "REQ R3 (F7 US Notice)",
            self,
        )
        self.assertEqual(str(n_us.get("country") or "").upper(), "US", "REQ R3 (F7): US notice decoder must return country='US'.")
        self.assertIn("CP2000", str(n_us.get("detected_section") or n_us.get("notice_title") or "").upper())

    def test_tier1_f7_assistant_ask_offline_au_in_us(self) -> None:
        cases = [
            ("IN", "2026-27", "What is the Section 87A rebate limit in New Regime AY 2026-27?", ("87a", "12")),
            ("AU", "2025-26", "What is the Australian Stage 3 tax rate and Medicare levy rate?", ("medicare", "stage 3", "18,200", "ato")),
            ("US", "2025", "How does QBI Section 199A 20% deduction work for US Form 1040?", ("199a", "qbi", "irs", "20%")),
        ]
        for cc, ay, q, kws in cases:
            ans = _post_json(
                "/api/assistant/ask",
                {"country": cc, "assessment_year": ay, "question": q, "include_live_web": False},
                f"REQ R1/R3 (F7 Assistant {cc})",
                self,
            )
            self.assertEqual(str(ans.get("country") or "").upper(), cc, f"REQ F7: Assistant response country must match '{cc}'.")
            self.assertGreaterEqual(len(ans.get("citations") or []), 1)
            text = (str(ans.get("answer_markdown") or "") + " " + _flatten_strings(ans.get("citations"))).lower()
            self.assertTrue(any(kw in text for kw in kws), f"REQ F7 ({cc}): Expected one of {kws} in answer/citations.")

    def test_tier1_f7_documents_parse_in_au_us(self) -> None:
        in_doc = _post_json(
            "/api/documents/parse",
            {"raw_text": "FORM NO. 16\nAssessment Year: 2026-27\n1. Gross Salary section 17(1): Rs. 15,00,000\nTotal TDS Deposited: Rs. 1,10,000", "filename": "form16.txt"},
            "REQ F7 IN Doc Parse",
            self,
        )
        self.assertEqual(in_doc.get("detected_doc_type"), "form16")

        au_doc = _post_json(
            "/api/documents/parse",
            {"country": "AU", "raw_text": "ATO Income Statement (Single Touch Payroll) FY 2025-26\nGross payments: $115,000.00\nPAYG tax withheld: $28,000.00", "filename": "stp_income_statement.txt"},
            "REQ R1 (F7 AU Doc Parse)",
            self,
        )
        self.assertGreaterEqual(len(au_doc.get("extracted_fields") or []), 1, "REQ R1 (F7): AU STP document parse must extract fields.")

        us_doc = _post_json(
            "/api/documents/parse",
            {"country": "US", "raw_text": "Form W-2 Wage and Tax Statement 2025\nBox 1 Wages, tips, other compensation: $140,000.00\nBox 2 Federal income tax withheld: $24,000.00", "filename": "w2_2025.txt"},
            "REQ R3 (F7 US Doc Parse)",
            self,
        )
        self.assertGreaterEqual(len(us_doc.get("extracted_fields") or []), 1, "REQ R3 (F7): US W-2 document parse must extract fields.")

    def test_tier1_f7_live_tax_law_updates(self) -> None:
        body = _get_json("/api/tax-laws/live-updates", "REQ F7 live-updates", self)
        self.assertIn("fetched_at", body)
        self.assertGreaterEqual(len(body.get("updates") or []), 3)

    def test_tier1_f7_assistant_user_context_respected(self) -> None:
        ans = _post_json(
            "/api/assistant/ask",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "question": "Should I get private hospital cover to avoid Medicare Levy Surcharge?",
                "include_live_web": False,
                "user_context": {"taxable_income": 120000, "has_private_hospital_cover": False},
            },
            "REQ R1 (F7 Assistant user_context AU)",
            self,
        )
        self.assertEqual(str(ans.get("country") or "").upper(), "AU")
        self.assertTrue(ans.get("answer_markdown"))


# ===========================================================================
# TIER 2: Boundary, Cliff & Negative-Input Tests (>= 5 per feature F1-F7)
# ===========================================================================


class Tier2BoundaryCornerTests(unittest.TestCase):
    """Tier 2: Statutory cliffs, thresholds, and negative/invalid input boundaries."""

    # --- F1 Metadata & Data Boundaries (5 tests) ---

    def test_tier2_f1_countries_single_default_year_per_country(self) -> None:
        body = _get_json("/api/countries", "REQ F1 BVA: default year uniqueness", self)
        for c in body.get("countries") or []:
            ays = [y for y in (c.get("assessment_years") or []) if isinstance(y, dict)]
            if ays:
                defaults = [y for y in ays if y.get("is_default")]
                self.assertEqual(len(defaults), 1, f"REQ F1 BVA: Country {c.get('code')} must have exactly 1 default year.")

    def test_tier2_f1_persona_slug_and_prefix_lookup(self) -> None:
        personas = _get_json("/api/personas", "REQ F1 BVA: personas list", self).get("personas") or []
        self.assertGreaterEqual(len(personas), 4)
        first = personas[0]
        if first.get("slug"):
            res = _get_json(f"/api/personas/{first['slug']}", "REQ F1 BVA: persona slug lookup", self)
            self.assertEqual(res["persona"]["id"], first["id"])

    def test_tier2_f1_portal_guides_unknown_country_fallback_clean(self) -> None:
        resp = client.get("/api/portal-guides?country=ZZ")
        self.assertIn(resp.status_code, (200, 400, 404), "REQ F1 BVA: unknown country on portal-guides must not crash 500.")

    def test_tier2_f1_tax_data_json_files_non_empty_valid_schema(self) -> None:
        for cc in ("au", "in", "us"):
            cdir = TAX_DATA_DIR / cc
            self.assertTrue(cdir.is_dir(), f"REQ AC1 BVA: tax_data/{cc}/ missing.")
            for jf in _collect_json_files(cdir):
                data = json.loads(jf.read_text(encoding="utf-8"))
                self.assertTrue(isinstance(data, (dict, list)) and len(data) > 0, f"REQ AC1 BVA: Empty JSON {jf}")

    def test_tier2_f1_unknown_api_post_returns_404_not_500(self) -> None:
        resp = client.post("/api/nonexistent-tax-endpoint", json={})
        self.assertEqual(resp.status_code, 404, "REQ F1 BVA: Unknown /api POST endpoint must return 404.")

    # --- F2 AU Boundaries (6 tests) ---

    def test_tier2_f2_au_help_fy2024_25_cliff_vs_fy2025_26_marginal(self) -> None:
        base_profile = {
            "residential_status": "resident",
            "has_private_hospital_cover": True,
            "has_help_debt": True,
            "help_debt_balance": 30000.0,
        }
        fy24 = _post_json(
            "/api/calculate",
            {"country": "AU", "assessment_year": "2024-25", "tax_year": "2024-25", "taxpayer_profile": base_profile, "salary": {"gross_salary": 75000.0}},
            "REQ R1 BVA (AU HELP FY24-25 cliff)",
            self,
        )
        fy25 = _post_json(
            "/api/calculate",
            {"country": "AU", "assessment_year": "2025-26", "tax_year": "2025-26", "taxpayer_profile": base_profile, "salary": {"gross_salary": 75000.0}},
            "REQ R1 BVA (AU HELP FY25-26 marginal)",
            self,
        )
        h24 = _pick_num(_primary_regime(fy24, "HELP 24-25", self), ["help_repayment", "hecs_help_repayment"], "HELP 24-25", self)
        h25 = _pick_num(_primary_regime(fy25, "HELP 25-26", self), ["help_repayment", "hecs_help_repayment"], "HELP 25-26", self)
        # FY 2025-26 marginal: ($75,000 - $67,000) * 15% = $1,200; FY 2024-25 whole-income rate is higher (> $2,200)
        _assert_close(self, h25, 1200.0, 2.0, "AU FY 2025-26 marginal HELP on $75k")
        self.assertGreater(h24, h25, "REQ R1 BVA: FY 2024-25 whole-income HELP cliff must exceed FY 2025-26 marginal HELP at $75k.")

    def test_tier2_f2_au_iawo_19999_eligible_vs_20000_ineligible(self) -> None:
        elig = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "entity_type": "sole_trader", "has_private_hospital_cover": True},
                "business_profession": {"entity_type": "sole_trader", "turnover": 150000.0, "operating_expenses": 30000.0, "instant_asset_write_off": 19999.0},
            },
            "REQ R1 BVA (AU IAWO $19,999)",
            self,
        )
        over = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "entity_type": "sole_trader", "has_private_hospital_cover": True},
                "business_profession": {"entity_type": "sole_trader", "turnover": 150000.0, "operating_expenses": 30000.0, "instant_asset_write_off": 20000.0},
            },
            "REQ R1 BVA (AU IAWO $20,000)",
            self,
        )
        ti_elig = _pick_num(_primary_regime(elig, "IAWO 19999", self), ["total_taxable_income"], "IAWO 19999 TI", self)
        ti_over = _pick_num(_primary_regime(over, "IAWO 20000", self), ["total_taxable_income"], "IAWO 20000 TI", self)
        _assert_close(self, ti_elig, 100001.0, 2.0, "AU IAWO $19,999 full immediate write-off TI")
        self.assertGreater(ti_over, ti_elig + 5000.0, "REQ R1 BVA: Asset >= $20,000 (exact $20,000 threshold) cannot be 100% instantly written off.")

    def test_tier2_f2_au_brepi_80pct_cliff(self) -> None:
        at_80 = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"entity_type": "company"},
                "business_profession": {"entity_type": "company", "trading_income": 200000.0, "passive_income": 800000.0, "operating_expenses": 900000.0},
            },
            "REQ R1 BVA (AU BREPI = 80%)",
            self,
        )
        over_80 = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"entity_type": "company"},
                "business_profession": {"entity_type": "company", "trading_income": 199000.0, "passive_income": 801000.0, "operating_expenses": 900000.0},
            },
            "REQ R1 BVA (AU BREPI = 80.1%)",
            self,
        )
        _assert_close(self, _pick_num(_primary_regime(at_80, "BREPI 80%", self), ["total_tax_liability"], "BREPI 80%", self), 25000.0, 2.0, "AU BREPI 80% -> 25%")
        _assert_close(self, _pick_num(_primary_regime(over_80, "BREPI 80.1%", self), ["total_tax_liability"], "BREPI 80.1%", self), 30000.0, 2.0, "AU BREPI 80.1% -> 30%")

    def test_tier2_f2_au_lito_non_refundable_floor_zero(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident"},
                "salary": {"gross_salary": 20000.0},
            },
            "REQ R1 BVA (AU LITO floor $0)",
            self,
        )
        reg = _primary_regime(body, "AU LITO floor", self)
        tax = _pick_num(reg, ["total_tax_liability"], "AU LITO floor", self)
        self.assertGreaterEqual(tax, 0.0, "REQ R1 BVA: LITO is non-refundable; tax cannot be negative.")
        _assert_close(self, tax, 0.0, 1.0, "AU $20k income after LITO & Medicare low-income threshold")

    def test_tier2_f2_au_division_293_250k_threshold(self) -> None:
        below = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": True},
                "salary": {"gross_salary": 220000.0},
                "deductions": {"concessional_super": 25000.0},
            },
            "REQ R1 BVA (AU Div 293 below $250k)",
            self,
        )
        above = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": True},
                "salary": {"gross_salary": 240000.0},
                "deductions": {"concessional_super": 25000.0},
            },
            "REQ R1 BVA (AU Div 293 above $250k)",
            self,
        )
        div_below = _num(_primary_regime(below, "Div293 below", self).get("division_293_tax", 0.0), 0.0)
        div_above = _pick_num(_primary_regime(above, "Div293 above", self), ["division_293_tax"], "Div293 above", self)
        self.assertEqual(div_below, 0.0)
        # Income + super = $265,000 -> excess $15,000 * 15% = $2,250
        _assert_close(self, div_above, 2250.0, 2.0, "AU Div 293 tax at $265k")

    def test_tier2_f2_au_mls_private_hospital_cover_tiers(self) -> None:
        no_cover = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": False},
                "salary": {"gross_salary": 120000.0},
            },
            "REQ R1 BVA (AU MLS no cover)",
            self,
        )
        with_cover = _post_json(
            "/api/calculate",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "taxpayer_profile": {"residential_status": "resident", "has_private_hospital_cover": True},
                "salary": {"gross_salary": 120000.0},
            },
            "REQ R1 BVA (AU MLS with cover)",
            self,
        )
        t_no = _pick_num(_primary_regime(no_cover, "MLS no", self), ["total_tax_liability"], "MLS no", self)
        t_yes = _pick_num(_primary_regime(with_cover, "MLS yes", self), ["total_tax_liability"], "MLS yes", self)
        self.assertGreater(t_no, t_yes + 1000.0, "REQ R1 BVA: Lack of private hospital cover at $120k must trigger MLS.")

    # --- F3 IN Boundaries (5 tests) ---

    def test_tier2_f3_in_87a_rebate_and_marginal_relief_cliff(self) -> None:
        zero_tax = _post_json(
            "/api/calculate",
            {"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 1275000.0}},
            "REQ R3 BVA (IN 12.75L zero tax)",
            self,
        )
        mr_tax = _post_json(
            "/api/calculate",
            {"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 1290000.0}},
            "REQ R3 BVA (IN 12.90L marginal relief)",
            self,
        )
        self.assertEqual(zero_tax["new_regime"]["total_tax_liability"], 0)
        self.assertEqual(mr_tax["new_regime"]["total_tax_liability"], 15600)

    def test_tier2_f3_in_44ab_tax_audit_1cr_vs_10cr_digital(self) -> None:
        digital_5cr = _post_json(
            "/api/calculate",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "business_profession": {"turnover": 50000000.0, "digital_receipts_pct": 98.0, "regular_business_net_profit": 4000000.0},
            },
            "REQ R3 BVA (IN 44AB 5Cr 98% digital)",
            self,
        )
        cash_2cr = _post_json(
            "/api/calculate",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "business_profession": {"turnover": 20000000.0, "digital_receipts_pct": 50.0, "regular_business_net_profit": 2500000.0},
            },
            "REQ R3 BVA (IN 44AB 2Cr 50% cash)",
            self,
        )
        d5_flag = digital_5cr.get("tax_audit_required_44ab", _primary_regime(digital_5cr, "44AB 5Cr", self).get("tax_audit_required_44ab"))
        c2_flag = cash_2cr.get("tax_audit_required_44ab", _primary_regime(cash_2cr, "44AB 2Cr", self).get("tax_audit_required_44ab"))
        self.assertIs(d5_flag, False, "REQ R3 BVA: Rs 5 Cr with >=95% digital receipts must NOT trigger Sec 44AB tax audit.")
        self.assertIs(c2_flag, True, "REQ R3 BVA: Rs 2 Cr with <95% digital receipts MUST trigger Sec 44AB tax audit (> Rs 1 Cr limit).")

    def test_tier2_f3_in_43bh_msme_payment_disallowance(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "business_profession": {"regular_business_net_profit": 1500000.0, "msme_overdue_43bh": 500000.0},
            },
            "REQ R3 BVA (IN 43B(h) MSME addback)",
            self,
        )
        reg = _primary_regime(body, "IN 43B(h)", self)
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "IN 43B(h) TI", self), 2000000.0, 10.0, "IN 43B(h) MSME disallowance adds back ₹5L")

    def test_tier2_f3_in_40b_partner_remuneration_cap_and_loss(self) -> None:
        loss_firm = _post_json(
            "/api/calculate",
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "taxpayer_profile": {"entity_type": "partnership_firm"},
                "business_profession": {"entity_type": "partnership_firm", "book_profit": -100000.0, "partner_remuneration": 500000.0, "regular_business_net_profit": -100000.0},
            },
            "REQ R3 BVA (IN 40(b) loss cap)",
            self,
        )
        freg = _primary_regime(loss_firm, "IN 40(b) loss", self)
        allowed = _pick_num(freg, ["partner_remuneration_allowed", "sec_40b_allowed"], "IN 40(b) loss cap", self)
        _assert_close(self, allowed, 300000.0, 10.0, "IN 40(b) remuneration ceiling on loss/low book profit (₹3L)")

    def test_tier2_f3_in_112a_125000_ltcg_exemption_cliff(self) -> None:
        at_cap = _post_json(
            "/api/calculate",
            {"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 500000.0}, "capital_gains": {"ltcg_112a_post_jul23": 125000.0}},
            "REQ R3 BVA (IN 112A = 1.25L)",
            self,
        )
        over_cap = _post_json(
            "/api/calculate",
            {"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 500000.0}, "capital_gains": {"ltcg_112a_post_jul23": 125100.0}},
            "REQ R3 BVA (IN 112A = 1.251L)",
            self,
        )
        self.assertEqual(at_cap["new_regime"]["special_rate_tax"], 0)
        self.assertGreater(over_cap["new_regime"]["special_rate_tax"], 0)

    # --- F4 US Boundaries (5 tests) ---

    def test_tier2_f4_us_oasdi_wage_base_ty2025_vs_ty2026(self) -> None:
        p25 = _post_json(
            "/api/calculate",
            {"country": "US", "tax_year": "2025", "assessment_year": "2025", "business_profession": {"nec_1099_income": 250000.0}, "nec_1099_income": 250000.0},
            "REQ R3 BVA (US OASDI 2025)",
            self,
        )
        p26 = _post_json(
            "/api/calculate",
            {"country": "US", "tax_year": "2026", "assessment_year": "2026", "business_profession": {"nec_1099_income": 250000.0}, "nec_1099_income": 250000.0},
            "REQ R3 BVA (US OASDI 2026)",
            self,
        )
        se25 = _pick_num(_primary_regime(p25, "OASDI 25", self), ["self_employment_tax"], "OASDI 25", self)
        se26 = _pick_num(_primary_regime(p26, "OASDI 26", self), ["self_employment_tax"], "OASDI 26", self)
        # TY25: 176100*0.124 + 250000*0.9235*0.029 = 21836.4 + 6695.38 = $28,532
        # TY26: 184500*0.124 + 250000*0.9235*0.029 = 22878.0 + 6695.38 = $29,573
        _assert_close(self, se25, 28532.0, 2.0, "US TY 2025 SE tax w/ $176,100 OASDI cap")
        _assert_close(self, se26, 29573.0, 2.0, "US TY 2026 SE tax w/ $184,500 OASDI cap")

    def test_tier2_f4_us_mfs_spouse_itemizes_zero_std_ded(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "mfs", "spouse_itemizes": True},
                "salary": {"gross_salary": 90000.0},
                "deductions": {"us_itemized_deductions": 12000.0},
            },
            "REQ R3 BVA (US MFS spouse itemizes)",
            self,
        )
        std_reg = body.get("standard_deduction_regime") or body["new_regime"]
        self.assertEqual(std_reg["standard_deduction"], 0, "REQ R3 BVA: MFS when spouse itemizes forces standard deduction to $0.")
        self.assertEqual(body.get("recommended_regime"), "itemized")

    def test_tier2_f4_us_salt_cap_floor_10k_vs_40k(self) -> None:
        under_cap = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single"},
                "salary": {"gross_salary": 180000.0},
                "deductions": {"salt_paid": 35000.0, "mortgage_interest": 10000.0},
            },
            "REQ R3 BVA (US SALT $40k cap under $500k)",
            self,
        )
        high_agi = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single"},
                "salary": {"gross_salary": 700000.0},
                "deductions": {"salt_paid": 35000.0, "mortgage_interest": 10000.0},
            },
            "REQ R3 BVA (US SALT $10k floor >= $600k)",
            self,
        )
        itm_low = _pick_num(under_cap["old_regime"], ["chapter_via_deductions", "itemized_deductions_allowed"], "SALT low AGI", self)
        itm_high = _pick_num(high_agi["old_regime"], ["chapter_via_deductions", "itemized_deductions_allowed"], "SALT high AGI", self)
        _assert_close(self, itm_low, 45000.0, 2.0, "US SALT $35k allowed (<$40k cap) + $10k mortgage")
        _assert_close(self, itm_high, 20000.0, 2.0, "US SALT floored at $10k at $700k AGI + $10k mortgage")

    def test_tier2_f4_us_scorp_zero_officer_w2_audit_flag(self) -> None:
        body = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single", "entity_type": "s_corp"},
                "business_profession": {"entity_type": "s_corp", "gross_revenue": 250000.0, "operating_expenses": 50000.0, "officer_w2_salary": 0.0},
            },
            "REQ R3 BVA (US S-Corp $0 W-2 audit flag)",
            self,
        )
        blob = _flatten_strings(body).lower()
        self.assertTrue(
            "reasonable compensation" in blob or "officer" in blob or "w-2" in blob,
            "REQ R3 BVA: S-Corp with $200k profit and $0 Officer W-2 must warn on IRS reasonable compensation.",
        )

    def test_tier2_f4_us_eitc_investment_income_cap_boundary(self) -> None:
        # TY 2025 Single 0-child EITC (Rev. Proc. 2024-40): AGI limit = $19,104; investment income limit = $11,950.
        # elig: $7,000 wages + $11,800 interest = $18,800 AGI (< $19,104) & $11,800 inv (<= $11,950) -> EITC > $0 ($23.23)
        elig = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single", "age": 30},
                "salary": {"gross_salary": 7000.0},
                "other_income": {"savings_interest": 11800.0},
            },
            "REQ R3 BVA (US EITC below investment cap)",
            self,
        )
        # disq: $7,000 wages + $12,100 interest = $19,100 AGI (< $19,104) & $12,100 inv (> $11,950) -> EITC == $0
        disq = _post_json(
            "/api/calculate",
            {
                "country": "US",
                "tax_year": "2025",
                "assessment_year": "2025",
                "taxpayer_profile": {"filing_status": "single", "age": 30},
                "salary": {"gross_salary": 7000.0},
                "other_income": {"savings_interest": 12100.0},
            },
            "REQ R3 BVA (US EITC above $11,950 cap)",
            self,
        )
        e_yes = _pick_num(_primary_regime(elig, "EITC yes", self), ["eitc_credit", "earned_income_credit"], "EITC yes", self)
        e_no = _pick_num(_primary_regime(disq, "EITC no", self), ["eitc_credit", "earned_income_credit"], "EITC no", self)
        self.assertGreater(e_yes, 0.0, "REQ R3 BVA: EITC must be > $0 when AGI < $19,104 and investment income <= $11,950.")
        self.assertEqual(e_no, 0.0, "REQ R3 BVA: EITC must drop to $0 when investment income exceeds $11,950 cap.")

    # --- F5 Audit Boundaries (5 tests) ---

    def test_tier2_f5_audit_exact_match_max_health_score(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "IN",
                "assessment_year": "2025-26",
                "filed_itr": {"itr_form": "ITR-1", "regime_chosen": "new", "reported_gross_salary": 1000000.0, "tax_paid_claimed": 44200.0, "tax_liability_filed": 44200.0},
                "actual_truth_or_ais": {"form16_gross_salary": 1000000.0, "form26as_total_tds": 44200.0},
            },
            "REQ F5 BVA (Exact match)",
            self,
        )
        self.assertGreaterEqual(body["health_score"], 90)
        self.assertEqual(body["status"], "healthy")

    def test_tier2_f5_audit_large_omission_action_required(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "IN",
                "assessment_year": "2025-26",
                "filed_itr": {"itr_form": "ITR-1", "regime_chosen": "old", "reported_gross_salary": 1500000.0, "reported_other_income": 0.0, "tax_paid_claimed": 100000.0},
                "actual_truth_or_ais": {"form16_gross_salary": 1500000.0, "ais_fd_interest": 350000.0, "ais_stcg_111a": 400000.0, "ais_sft_high_value_txns": 1500000.0, "form26as_total_tds": 135000.0},
            },
            "REQ F5 BVA (Large omission)",
            self,
        )
        self.assertEqual(body["status"], "action_required")
        self.assertLess(body["health_score"], 65)

    def test_tier2_f5_audit_unsupported_country_xx_returns_4xx(self) -> None:
        resp = client.post("/api/audit", json={"country": "XX", "assessment_year": "2025-26"})
        self.assertIn(resp.status_code, (400, 422), f"REQ F5 BVA: unsupported country 'XX' on /api/audit must return 400/422, got {resp.status_code}.")

    def test_tier2_f5_audit_au_zero_discrepancy_healthy(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "AU",
                "assessment_year": "2025-26",
                "filed_itr": {"reported_gross_salary": 85000.0, "tax_paid_claimed": 18000.0},
                "actual_truth_or_ais": {"stp_gross_salary": 85000.0, "ato_prefill_payg_withheld": 18000.0},
            },
            "REQ R1 BVA (AU clean audit)",
            self,
        )
        self.assertEqual(str(body.get("country") or "").upper(), "AU")
        self.assertEqual(body.get("status"), "healthy")

    def test_tier2_f5_audit_us_unreported_1099_triggers_se_warning(self) -> None:
        body = _post_json(
            "/api/audit",
            {
                "country": "US",
                "assessment_year": "2025",
                "filed_itr": {"itr_form": "Form 1040", "reported_gross_salary": 90000.0, "reported_business_income": 0.0, "tax_paid_claimed": 15000.0},
                "actual_truth_or_ais": {"w2_wages": 90000.0, "nec_1099_income": 25000.0, "irs_transcript_withheld": 15000.0},
            },
            "REQ R3 BVA (US 1099 audit)",
            self,
        )
        self.assertEqual(str(body.get("country") or "").upper(), "US")
        self.assertGreaterEqual(len(body.get("discrepancies") or []), 1)

    # --- F6 Optimize Boundaries (5 tests) ---

    def test_tier2_f6_optimize_zero_income_no_crash_zero_savings(self) -> None:
        for cc, yr in (("IN", "2026-27"), ("US", "2025"), ("AU", "2025-26")):
            body = _post_json("/api/optimize", {"country": cc, "assessment_year": yr}, f"REQ F6 BVA zero income {cc}", self)
            self.assertEqual(body.get("baseline_best_tax"), 0)
            self.assertGreaterEqual(body.get("max_potential_savings", 0), 0)

    def test_tier2_f6_optimize_us_maxed_401k_zero_401k_headroom(self) -> None:
        body = _post_json(
            "/api/optimize",
            {"country": "US", "tax_year": "2025", "assessment_year": "2025", "salary": {"gross_salary": 150000.0}, "k401_contribution": 23500.0, "deductions": {"k401_contribution": 23500.0}},
            "REQ F6 BVA (US maxed 401k)",
            self,
        )
        for rec in body.get("recommendations") or []:
            if "401k" in str(rec.get("id") or "").lower():
                self.assertEqual(rec.get("additional_investment_needed", 0), 0)

    def test_tier2_f6_optimize_what_if_zero_delta_gives_zero_saved(self) -> None:
        body = _post_json(
            "/api/optimize",
            {"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 1500000.0}, "what_if": {"extra_80c": 0.0}},
            "REQ F6 BVA (Zero What-If)",
            self,
        )
        self.assertEqual(body["what_if_result"]["delta_saved"], 0)

    def test_tier2_f6_optimize_au_already_covered_no_mls_recommendation(self) -> None:
        payload = _au1_resident_payload()
        payload["taxpayer_profile"]["has_private_hospital_cover"] = True
        body = _post_json("/api/optimize", payload, "REQ R1 BVA (AU already has hospital cover)", self)
        self.assertEqual(str(body.get("country") or "").upper(), "AU")
        for rec in body.get("recommendations") or []:
            rec_text = (
                f"{rec.get('id', '')} {rec.get('title', '')} {rec.get('section', '')} {rec.get('plain_english', '')}"
            ).lower()
            self.assertNotIn(
                "medicare levy surcharge",
                rec_text,
                f"REQ R1 BVA: Already covered for hospital cover; must not recommend MLS ({rec.get('id')}).",
            )
            self.assertNotIn(
                "private hospital cover",
                rec_text,
                f"REQ R1 BVA: Already covered for hospital cover; must not recommend private hospital cover ({rec.get('id')}).",
            )
            self.assertNotRegex(
                rec_text,
                r"\bmls\b",
                f"REQ R1 BVA: Already covered for hospital cover; must not return MLS recommendation ({rec.get('id')}).",
            )

    def test_tier2_f6_optimize_unsupported_country_xx_returns_4xx(self) -> None:
        resp = client.post("/api/optimize", json={"country": "XX", "assessment_year": "2026-27"})
        self.assertIn(resp.status_code, (400, 422), f"REQ F6 BVA: unsupported country 'XX' on /api/optimize must return 400/422, got {resp.status_code}.")

    # --- F7 Residency, Notices, Copilot & Negative Input Boundaries (6 tests) ---

    def test_tier2_f7_residency_in_182_vs_181_day_cliff(self) -> None:
        r182 = _post_json(
            "/api/residency/check",
            {"country": "IN", "days_in_india_current_fy": 182, "days_in_india_preceding_4_fys": 100, "days_in_india_preceding_7_fys": 800, "resident_in_2_of_10_preceding_fys": True},
            "REQ F7 BVA (IN 182 days)",
            self,
        )
        r181 = _post_json(
            "/api/residency/check",
            {"country": "IN", "days_in_india_current_fy": 181, "days_in_india_preceding_4_fys": 100, "days_in_india_preceding_7_fys": 100, "resident_in_2_of_10_preceding_fys": False},
            "REQ F7 BVA (IN 181 days)",
            self,
        )
        self.assertEqual(r182["status"], "ROR")
        self.assertEqual(r181["status"], "NRI")

    def test_tier2_f7_residency_us_spt_exact_183_weighted_boundary(self) -> None:
        # 120 + 150/3 + 78/6 = 120 + 50 + 13 = 183.0 -> RESIDENT_ALIEN
        r_hit = _post_json(
            "/api/residency/check",
            {"country": "US", "days_current_year": 120, "days_prev_year_1": 150, "days_prev_year_2": 78},
            "REQ F7 BVA (US SPT 183.0)",
            self,
        )
        # 119 + 150/3 + 78/6 = 182.0 -> NONRESIDENT_ALIEN
        r_miss = _post_json(
            "/api/residency/check",
            {"country": "US", "days_current_year": 119, "days_prev_year_1": 150, "days_prev_year_2": 78},
            "REQ F7 BVA (US SPT 182.0)",
            self,
        )
        self.assertEqual(r_hit["status"], "RESIDENT_ALIEN")
        self.assertEqual(r_miss["status"], "NONRESIDENT_ALIEN")

    def test_tier2_f7_negative_income_and_invalid_age_return_4xx(self) -> None:
        r_neg = client.post("/api/calculate", json={"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": -50000.0}})
        self.assertIn(r_neg.status_code, (400, 422), f"REQ F2-F4 BVA: negative salary must return 400/422, got {r_neg.status_code}.")

        for bad_age in (-1, 150):
            r_age = client.post("/api/calculate", json={"country": "IN", "assessment_year": "2026-27", "taxpayer_profile": {"age": bad_age}, "salary": {"gross_salary": 1000000.0}})
            self.assertIn(r_age.status_code, (400, 422), f"REQ F2-F4 BVA: age={bad_age} must return 400/422, got {r_age.status_code}.")

    def test_tier2_f7_unsupported_country_xx_on_calculate_and_residency(self) -> None:
        r_calc = client.post("/api/calculate", json={"country": "XX", "salary": {"gross_salary": 100000.0}})
        self.assertIn(r_calc.status_code, (400, 422), f"REQ BVA: country='XX' on /api/calculate must return 400/422, got {r_calc.status_code}.")

        r_res = client.post("/api/residency/check", json={"country": "XX", "days_in_india_current_fy": 182})
        self.assertIn(r_res.status_code, (400, 422), f"REQ BVA: country='XX' on /api/residency/check must return 400/422, got {r_res.status_code}.")

    def test_tier2_f7_empty_assistant_question_returns_4xx(self) -> None:
        for q in ("", "a"):
            resp = client.post("/api/assistant/ask", json={"country": "IN", "question": q, "include_live_web": False})
            self.assertIn(resp.status_code, (400, 422), f"REQ F7 BVA: question={q!r} must return 400/422, got {resp.status_code}.")

    def test_tier2_f7_empty_notice_decode_returns_400(self) -> None:
        resp = client.post("/api/notices/decode", json={"notice_text": ""})
        self.assertEqual(resp.status_code, 400, "REQ F7 BVA: empty notice_text without section_hint must return 400.")


# ===========================================================================
# TIER 3: Pairwise Cross-Feature Combinations
# ===========================================================================


class Tier3CrossFeatureCombinationTests(unittest.TestCase):
    """Tier 3: Pairwise cross-feature and cross-endpoint combinations."""

    def test_tier3_au_individual_cgt_losses_franked_mls_help(self) -> None:
        payload = _au1_resident_payload()
        payload["capital_gains"] = {
            "au_ltcg_gross": 18000.0,
            "capital_losses": 10000.0,
            "held_over_12_months": True,
        }
        calc = _post_json("/api/calculate", payload, "REQ R1 (T3 AU CGT losses + franked + MLS + HELP)", self)
        reg = _primary_regime(calc, "T3 AU", self)
        # Net CG after $10k loss = $8k -> 50% discount = $4k -> matches AU-1 TI $117,164
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "T3 AU TI", self), 117164.0, 2.0, "T3 AU CGT loss offset before 50% discount")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "T3 AU Tax", self), 36582.13, 2.0, "T3 AU total tax")

        opt = _post_json("/api/optimize", payload, "REQ R1 (T3 AU Optimize)", self)
        self.assertEqual(str(opt.get("country") or "").upper(), "AU")
        self.assertGreaterEqual(len(opt.get("recommendations") or []), 1)

    def test_tier3_au_sole_trader_plus_salary_super_sbito_payg(self) -> None:
        payload = {
            "country": "AU",
            "assessment_year": "2025-26",
            "taxpayer_profile": {
                "residential_status": "resident",
                "entity_type": "sole_trader",
                "has_private_hospital_cover": True,
            },
            "salary": {"gross_salary": 60000.0},
            "business_profession": {
                "entity_type": "sole_trader",
                "turnover": 120000.0,
                "operating_expenses": 40000.0,
            },
            "deductions": {"personal_super_contribution": 10000.0},
            "taxes_paid": {"payg_withheld": 12000.0, "payg_instalments": 18000.0},
        }
        calc = _post_json("/api/calculate", payload, "REQ R1 (T3 AU Sole Trader + Salary + Super)", self)
        reg = _primary_regime(calc, "T3 AU Sole Trader + Salary", self)
        # Assessable = $60k + $80k = $140k - $10k super = $130k TI
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "T3 AU ST+Sal TI", self), 130000.0, 2.0, "T3 AU combined TI")
        sbito = _pick_num(reg, ["sbito_offset", "small_business_tax_offset"], "T3 AU SBITO", self)
        self.assertGreater(sbito, 0.0)
        self.assertLessEqual(sbito, 1000.0)

    def test_tier3_in_44ad_44ada_ltcg_surcharge_sec288b(self) -> None:
        payload = {
            "country": "IN",
            "assessment_year": "2026-27",
            "chosen_regime": "new",
            "business_profession": {
                "sec_44ad_digital_turnover": 18000000.0,  # 6% = 10,80,000
                "sec_44ada_gross_receipts": 5000000.0,    # 50% = 25,00,000
                "sec_44ada_declared_profit_pct": 50.0,
            },
            "capital_gains": {"ltcg_112a_post_jul23": 2125000.0},  # Net LTCG > 1.25L = 20,00,000 -> total TI = 55,80,000 (>50L surcharge)
        }
        calc = _post_json("/api/calculate", payload, "REQ R3 (T3 IN 44AD+44ADA+LTCG+Surcharge)", self)
        nr = calc["new_regime"]
        self.assertGreater(nr["surcharge"], 0, "REQ R3 (T3): TI > ₹50L must trigger surcharge.")
        self.assertEqual(nr["total_tax_liability"] % 10, 0, "REQ R3 (T3): Sec 288B rounding must end in 0.")
        exp = _post_json("/api/itr/export-json", payload, "REQ R3 (T3 IN ITR-3/ITR-4 export)", self)
        self.assertTrue(exp["filename"].endswith(".json"))

    def test_tier3_in_salary_hp_loss_breakeven_80ccd2_adv_tax(self) -> None:
        payload = {
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 2200000.0,
                "basic_plus_da": 1100000.0,
                "hra_received": 400000.0,
                "rent_paid": 420000.0,
                "is_metro": True,
                "employer_nps_80ccd2": 154000.0,
            },
            "house_property": {"type": "self_occupied", "home_loan_interest": 200000.0},
            "deductions": {"sec_80c": 150000.0, "sec_80d_self": 25000.0, "sec_80ccd_2": 154000.0},
            "other_income": {"fd_interest": 60000.0},
        }
        calc = _post_json("/api/calculate", payload, "REQ R3 (T3 IN Salary+HP+80CCD2)", self)
        schedules = calc.get("schedules") or {}
        self.assertTrue(
            "advance_tax" in schedules or "advance_tax_schedule" in schedules or "advance_tax_schedule" in calc,
            f"REQ R3 (T3): /api/calculate missing advance tax schedule in {sorted(schedules.keys())}.",
        )
        opt = _post_json("/api/optimize", payload, "REQ R3 (T3 IN Optimize)", self)
        self.assertGreater(opt["breakeven_deductions_for_old_regime"], 0)
        self.assertGreater(opt["baseline_best_tax"], 0)

    def test_tier3_us_w2_1099nec_qbi_ltcg_oasdi_coordination(self) -> None:
        payload = _us1_single_individual_payload()
        calc = _post_json("/api/calculate", payload, "REQ R3 (T3 US W2+1099+QBI+LTCG)", self)
        reg = _primary_regime(calc, "T3 US", self)
        _assert_close(self, _pick_num(reg, ["self_employment_tax"], "T3 US SE", self), 4238.87, 2.0, "T3 US SE tax w/ W-2 OASDI coordination")
        _assert_close(self, _pick_num(reg, ["special_rate_tax", "tax_on_special_income"], "T3 US LTCG", self), 2250.0, 2.0, "T3 US LTCG stacking")
        opt = _post_json("/api/optimize", payload, "REQ R3 (T3 US Optimize)", self)
        self.assertEqual(str(opt.get("country") or "").upper(), "US")

    def test_tier3_us_scorp_mfj_k1_officer_w2_niit_addl_medicare(self) -> None:
        payload = {
            "country": "US",
            "tax_year": "2025",
            "assessment_year": "2025",
            "taxpayer_profile": {"filing_status": "mfj", "entity_type": "s_corp"},
            "salary": {"gross_salary": 260000.0},
            "business_profession": {
                "entity_type": "s_corp",
                "gross_revenue": 500000.0,
                "operating_expenses": 100000.0,
                "officer_w2_salary": 260000.0,
                "employer_fica": 13684.20,
            },
            "capital_gains": {"us_long_term_gains": 50000.0},
            "w2_wages": 260000.0,
            "long_term_cg": 50000.0,
        }
        calc = _post_json("/api/calculate", payload, "REQ R3 (T3 US S-Corp MFJ NIIT + Addl Medicare)", self)
        reg = _primary_regime(calc, "T3 US S-Corp High", self)
        self.assertGreater(_pick_num(reg, ["niit_tax"], "T3 US NIIT", self), 0.0)
        addl_med = _pick_num(reg, ["additional_medicare_tax"], "T3 US Addl Medicare", self)
        self.assertGreater(addl_med, 0.0, "REQ R3 (T3): MFJ W-2 > $250k must trigger 0.9% Additional Medicare Tax.")

    def test_tier3_cross_country_residency_to_calculate_flow(self) -> None:
        for cc, res_in, calc_in in (
            ("IN", {"country": "IN", "days_in_india_current_fy": 200}, {"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 1000000.0}}),
            ("US", {"country": "US", "days_current_year": 200}, {"country": "US", "tax_year": "2025", "salary": {"gross_salary": 100000.0}}),
            ("AU", {"country": "AU", "days_in_australia": 200, "resides_in_australia": True}, {"country": "AU", "assessment_year": "2025-26", "salary": {"gross_salary": 100000.0}}),
        ):
            r_res = _post_json("/api/residency/check", res_in, f"REQ (T3 Residency {cc})", self)
            self.assertTrue(r_res.get("status"))
            r_calc = _post_json("/api/calculate", calc_in, f"REQ (T3 Calc {cc})", self)
            self.assertEqual(str(r_calc.get("country") or "").upper(), cc)


# ===========================================================================
# TIER 4: All 8 Canonical Reference Worked Examples + Demo Personas
# ===========================================================================


class Tier4WorkedExamplesTests(unittest.TestCase):
    """Tier 4: Official ATO, Income Tax India, and IRS canonical worked examples."""

    def test_tier4_au1_fy2025_26_resident_individual(self) -> None:
        body = _post_json("/api/calculate", _au1_resident_payload(), "REQ R1/R4 (AU-1)", self)
        self.assertEqual(body.get("currency"), "AUD")
        reg = _primary_regime(body, "REQ R1/R4 (AU-1)", self)
        _assert_close(self, _pick_num(reg, ["gross_total_income", "assessable_income"], "AU-1 Assessable", self), 124000.0, 2.0, "AU-1 Assessable Income")
        _assert_close(self, _pick_num(reg, ["total_deductions", "chapter_via_deductions", "deductions_total"], "AU-1 Deductions", self), 6836.0, 2.0, "AU-1 Deductions")
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "AU-1 TI", self), 117164.0, 2.0, "AU-1 Taxable Income")
        _assert_close(self, _pick_num(reg, ["slab_tax", "basic_tax"], "AU-1 Basic Tax", self), 25937.20, 2.0, "AU-1 Basic Tax")
        _assert_close(self, _pick_num(reg, ["medicare_levy"], "AU-1 Medicare Levy", self), 2343.28, 2.0, "AU-1 Medicare Levy")
        _assert_close(self, _pick_num(reg, ["medicare_levy_surcharge", "mls"], "AU-1 MLS Tier 2", self), 1527.05, 2.0, "AU-1 MLS Tier 2")
        _assert_close(self, _pick_num(reg, ["help_repayment", "hecs_help_repayment"], "AU-1 HELP Marginal", self), 8274.60, 2.0, "AU-1 HELP Marginal")
        _assert_close(self, _pick_num(reg, ["franking_credit_offset", "franking_offset"], "AU-1 Franking Offset", self), 1500.0, 2.0, "AU-1 Franking Offset")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "AU-1 Total Tax", self), 36582.13, 2.0, "AU-1 Total Tax")
        _assert_close(self, _pick_num(reg, ["net_tax_payable"], "AU-1 Net Payable", self), 8582.13, 2.0, "AU-1 Net Payable")

    def test_tier4_au2a_fy2025_26_sole_trader(self) -> None:
        body = _post_json("/api/calculate", _au2a_sole_trader_payload(), "REQ R1/R4 (AU-2A)", self)
        self.assertEqual(body.get("currency"), "AUD")
        reg = _primary_regime(body, "REQ R1/R4 (AU-2A)", self)
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "AU-2A TI", self), 172000.0, 2.0, "AU-2A Taxable Income")
        _assert_close(self, _pick_num(reg, ["slab_tax", "basic_tax"], "AU-2A Basic Tax", self), 44978.0, 2.0, "AU-2A Basic Tax")
        _assert_close(self, _pick_num(reg, ["sbito_offset", "small_business_tax_offset"], "AU-2A SBITO", self), 1000.0, 2.0, "AU-2A SBITO")
        _assert_close(self, _pick_num(reg, ["medicare_levy"], "AU-2A Medicare Levy", self), 3440.0, 2.0, "AU-2A Medicare Levy")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "AU-2A Total Tax", self), 47418.0, 2.0, "AU-2A Total Tax")
        _assert_close(self, _pick_num(reg, ["net_tax_payable"], "AU-2A Net Payable", self), 7418.0, 2.0, "AU-2A Net Payable")

    def test_tier4_au2b_fy2025_26_bre_company(self) -> None:
        body = _post_json("/api/calculate", _au2b_bre_company_payload(), "REQ R1/R4 (AU-2B)", self)
        self.assertEqual(body.get("currency"), "AUD")
        reg = _primary_regime(body, "REQ R1/R4 (AU-2B)", self)
        _assert_close(self, _pick_num(reg, ["total_taxable_income"], "AU-2B TI", self), 320000.0, 2.0, "AU-2B Taxable Income")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "AU-2B BRE Tax", self), 80000.0, 2.0, "AU-2B 25% BRE Tax")

    def test_tier4_in1_ay2026_27_salaried_with_cg(self) -> None:
        body = _post_json("/api/calculate", _in1_salaried_cg_payload(), "REQ R3/R4 (IN-1)", self)
        self.assertEqual(body.get("currency"), "INR")
        nr = body["new_regime"]
        _assert_close(self, nr["normal_taxable_income"], 1599000.0, 10.0, "IN-1 Normal TI")
        _assert_close(self, nr["slab_tax"], 119850.0, 10.0, "IN-1 Slab Tax")
        _assert_close(self, nr["special_rate_tax"], 42500.0, 10.0, "IN-1 Special Tax")
        _assert_close(self, nr["cess"], 6494.0, 10.0, "IN-1 4% Cess")
        _assert_close(self, nr["total_tax_liability"], 168840.0, 10.0, "IN-1 Total Tax (Sec 288B)")
        _assert_close(self, nr["net_tax_payable"], 18840.0, 10.0, "IN-1 Net Payable")
        self.assertEqual(body["itr_form"]["recommended"], "ITR-2")

    def test_tier4_in2a_ay2026_27_presumptive_44ad_44ada(self) -> None:
        body = _post_json("/api/calculate", _in2a_presumptive_payload(), "REQ R3/R4 (IN-2A)", self)
        self.assertEqual(body.get("currency"), "INR")
        nr = body["new_regime"]
        _assert_close(self, nr["total_taxable_income"], 1380000.0, 10.0, "IN-2A Taxable Income")
        _assert_close(self, nr["slab_tax"], 87000.0, 10.0, "IN-2A Slab Tax")
        _assert_close(self, nr["cess"], 3480.0, 10.0, "IN-2A 4% Cess")
        _assert_close(self, nr["total_tax_liability"], 90480.0, 10.0, "IN-2A Total Tax")
        self.assertEqual(body["itr_form"]["recommended"], "ITR-4")

    def test_tier4_in2b_ay2026_27_domestic_company_115baa(self) -> None:
        body = _post_json("/api/calculate", _in2b_company_115baa_payload(), "REQ R3/R4 (IN-2B)", self)
        self.assertEqual(body.get("currency"), "INR")
        reg = _primary_regime(body, "REQ R3/R4 (IN-2B)", self)
        _assert_close(self, _pick_num(reg, ["slab_tax", "base_tax", "corporate_tax"], "IN-2B 22% Base Tax", self), 1760000.0, 10.0, "IN-2B Base Tax")
        _assert_close(self, _pick_num(reg, ["surcharge"], "IN-2B 10% Surcharge", self), 176000.0, 10.0, "IN-2B Surcharge")
        _assert_close(self, _pick_num(reg, ["cess"], "IN-2B 4% Cess", self), 77440.0, 10.0, "IN-2B Cess")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "IN-2B Total Tax", self), 2013440.0, 10.0, "IN-2B Total Tax")

    def test_tier4_us1_ty2025_single_w2_1099_qbi_ltcg(self) -> None:
        body = _post_json("/api/calculate", _us1_single_individual_payload(), "REQ R3/R4 (US-1)", self)
        self.assertEqual(body.get("currency"), "USD")
        reg = _primary_regime(body, "REQ R3/R4 (US-1)", self)
        _assert_close(self, _pick_num(reg, ["self_employment_tax"], "US-1 SE Tax", self), 4238.87, 2.0, "US-1 SE Tax")
        _assert_close(self, _pick_num(reg, ["adjusted_gross_income"], "US-1 AGI", self), 159380.57, 2.0, "US-1 AGI")
        _assert_close(self, _pick_num(reg, ["standard_deduction"], "US-1 Std Ded", self), 15750.0, 2.0, "US-1 Std Ded")
        _assert_close(self, _pick_num(reg, ["qbi_deduction", "qbi_199a_deduction"], "US-1 QBI", self), 5576.11, 2.0, "US-1 QBI 20%")
        _assert_close(self, _pick_num(reg, ["normal_taxable_income"], "US-1 Ord TI", self), 123054.46, 2.0, "US-1 Ordinary TI")
        _assert_close(self, _pick_num(reg, ["slab_tax", "tax_on_normal_income"], "US-1 Ord Tax", self), 22380.07, 2.0, "US-1 Ordinary Tax")
        _assert_close(self, _pick_num(reg, ["special_rate_tax", "tax_on_special_income"], "US-1 LTCG Tax", self), 2250.0, 2.0, "US-1 LTCG Tax")
        _assert_close(self, _pick_num(reg, ["total_tax_liability"], "US-1 Total Tax", self), 28868.94, 2.0, "US-1 Total Tax")
        _assert_close(self, _pick_num(reg, ["net_tax_payable"], "US-1 Net Due", self), 4868.94, 2.0, "US-1 Net Due")

    def test_tier4_us2_ty2025_scorp_1120s_mfj(self) -> None:
        body = _post_json("/api/calculate", _us2_scorp_mfj_payload(), "REQ R3/R4 (US-2)", self)
        self.assertEqual(body.get("currency"), "USD")
        reg = _primary_regime(body, "REQ R3/R4 (US-2)", self)
        _assert_close(self, _pick_num(reg, ["k1_ordinary_income", "k1_income", "pass_through_income"], "US-2 K-1 Income", self), 210350.0, 2.0, "US-2 K-1 Income")
        _assert_close(self, _pick_num(reg, ["adjusted_gross_income"], "US-2 MFJ AGI", self), 310350.0, 2.0, "US-2 MFJ AGI")
        _assert_close(self, _pick_num(reg, ["standard_deduction"], "US-2 MFJ Std Ded", self), 31500.0, 2.0, "US-2 MFJ Std Ded")
        _assert_close(self, _pick_num(reg, ["qbi_deduction", "qbi_199a_deduction"], "US-2 QBI", self), 42070.0, 2.0, "US-2 QBI 20%")
        _assert_close(self, _pick_num(reg, ["total_taxable_income", "normal_taxable_income"], "US-2 Final TI", self), 236780.0, 2.0, "US-2 Final TI")
        _assert_close(self, _pick_num(reg, ["income_tax", "slab_tax", "tax_on_normal_income"], "US-2 Income Tax", self), 42521.20, 2.0, "US-2 Income Tax")
        combined = _num(reg.get("total_combined_tax", reg.get("total_tax_with_fica")))
        if combined is None:
            fica = _num(reg.get("total_fica_tax", reg.get("fica_tax")), 0.0) or 0.0
            combined = _pick_num(reg, ["total_tax_liability"], "US-2 Total Tax", self) + (fica if fica > 0 else 0.0)
        _assert_close(self, combined, 57821.20, 2.0, "US-2 Combined Income Tax + FICA")

    def test_tier4_demo_personas_json_consistency_all_countries(self) -> None:
        api_personas = {
            p["id"]: p
            for p in (_get_json("/api/personas", "REQ AC1 (T4 personas API)", self).get("personas") or [])
            if isinstance(p, dict) and p.get("id")
        }
        for cc in ("au", "in", "us"):
            pfile = TAX_DATA_DIR / cc / "demo_personas.json"
            self.assertTrue(pfile.is_file(), f"REQ AC1 (T4): Missing {pfile}")
            raw = json.loads(pfile.read_text(encoding="utf-8"))
            plist = raw.get("personas") or []
            self.assertGreaterEqual(len(plist), 1, f"REQ AC1 (T4): {pfile} must define >=1 persona.")
            for p in plist:
                pid = p.get("id")
                self.assertIn(pid, api_personas, f"REQ AC1 (T4): Persona '{pid}' from {pfile} missing in GET /api/personas.")
                detail = _get_json(f"/api/personas/{pid}", f"REQ T4: GET /api/personas/{pid}", self)["persona"]
                calc = _post_json("/api/calculate", detail["tax_input"], f"REQ T4: calculate persona {pid}", self)
                self.assertEqual(str(calc.get("country") or "").upper(), cc.upper())
                if isinstance(detail.get("audit_input"), dict):
                    aud = _post_json("/api/audit", detail["audit_input"], f"REQ T4: audit persona {pid}", self)
                    self.assertIn("health_score", aud)

    def test_tier4_all_8_examples_optimize_and_explanations_smoke(self) -> None:
        examples: List[Tuple[str, Dict[str, Any]]] = [
            ("AU-1", _au1_resident_payload()),
            ("AU-2A", _au2a_sole_trader_payload()),
            ("AU-2B", _au2b_bre_company_payload()),
            ("IN-1", _in1_salaried_cg_payload()),
            ("IN-2A", _in2a_presumptive_payload()),
            ("IN-2B", _in2b_company_115baa_payload()),
            ("US-1", _us1_single_individual_payload()),
            ("US-2", _us2_scorp_mfj_payload()),
        ]
        headroom_labels = {"AU-1", "AU-2A", "IN-1", "US-2"}
        for label, payload in examples:
            calc = _post_json("/api/calculate", payload, f"REQ AC2/AC3 (T4 {label} calc)", self)
            exps = calc.get("line_item_explanations") or calc.get("explanations") or []
            non_empty_exps = [
                e for e in exps
                if (isinstance(e, str) and bool(e.strip()))
                or (isinstance(e, dict) and bool(e.get("eli5") or e.get("explanation") or e.get("text") or e.get("label")))
            ]
            self.assertGreaterEqual(
                len(non_empty_exps),
                3,
                f"REQ AC3 (T4 {label}): /api/calculate must return >= 3 non-empty line-item explanations, got {len(non_empty_exps)}.",
            )
            opt = _post_json("/api/optimize", payload, f"REQ AC2/AC3 (T4 {label} optimize)", self)
            self.assertIn("recommendations", opt, f"REQ AC3 (T4 {label}): /api/optimize missing recommendations.")
            if label in headroom_labels:
                self.assertGreaterEqual(
                    len(opt.get("recommendations") or []),
                    1,
                    f"REQ AC3 (T4 {label}): Headroom scenario must produce >= 1 optimization recommendation.",
                )


if __name__ == "__main__":
    unittest.main()
