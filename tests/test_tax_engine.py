"""Exhaustive deterministic test suite for `tax_engine` (`tests/test_tax_engine.py`).

Verifies rupee-exact Indian Income Tax calculations across AY 2024-25, AY 2025-26,
AY 2026-27 (Finance Act 2025), and AY 2027-28 (Tax Year 2026-27), Capital Gains & VDA,
Surcharge & Marginal Relief, Past Return Auditing, Proactive Optimization, Section 6
Residential Status, ITR/AIS JSON parsing & export, Demo Personas, and US Federal Tax preview.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from tax_engine import (
    SUPPORTED_ASSESSMENT_YEARS,
    audit_past_return,
    calculate_taxes,
    check_residential_status,
    export_itr_json,
    export_return_json,
    get_supported_countries,
    optimize_taxes,
    parse_itr_or_ais_json,
)


# ---------------------------------------------------------------------------
# 1. Multi-AY Indian Slab, Rebate 87A & Marginal Relief Verification
# ---------------------------------------------------------------------------


def test_ay_2026_27_salaried_12_75l_zero_tax_via_87a():
    """AY 2026-27: ₹12,75,000 gross salary -> ₹75k std ded -> ₹12,00,000 normal TI -> ₹60k 87A rebate -> ₹0 tax."""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_275_000},
        }
    )
    nr = res["new_regime"]
    assert nr["standard_deduction"] == 75_000
    assert nr["normal_taxable_income"] == 1_200_000
    assert nr["tax_on_normal_income"] == 60_000
    assert nr["rebate_87a"] == 60_000
    assert nr["marginal_relief_87a"] == 0
    assert nr["tax_after_rebate"] == 0
    assert nr["health_and_education_cess"] == 0
    assert nr["total_tax_liability"] == 0
    assert res["recommended_regime"] == "new"


def test_ay_2026_27_salaried_12_90l_exact_marginal_relief():
    """AY 2026-27: ₹12,90,000 gross -> ₹12,15,000 TI -> slab tax ₹62,250 capped at ₹15,000 before cess!"""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_290_000},
        }
    )
    nr = res["new_regime"]
    assert nr["normal_taxable_income"] == 1_215_000
    assert nr["tax_on_normal_income"] == 62_250
    assert nr["rebate_87a"] == 0
    assert nr["marginal_relief_87a"] == 47_250
    assert nr["tax_after_rebate"] == 15_000
    assert nr["health_and_education_cess"] == 600
    assert nr["total_tax_liability"] == 15_600


def test_ay_2024_25_vs_ay_2025_26_vs_ay_2026_27_vs_ay_2027_28_evolution():
    """Verify exact slab & standard deduction changes across all 4 supported Assessment Years."""
    assert SUPPORTED_ASSESSMENT_YEARS == ["2024-25", "2025-26", "2026-27", "2027-28"]

    # On ₹10,00,000 gross salary:
    # AY 2024-25: ₹50k std ded -> ₹9.50L TI -> 0-3L:0, 3-6L:15k, 6-9L:30k, 9-9.5L:7.5k = ₹52,500 * 1.04 = ₹54,600
    r24 = calculate_taxes({"assessment_year": "2024-25", "salary": {"gross_salary": 1_000_000}})
    assert r24["new_regime"]["standard_deduction"] == 50_000
    assert r24["new_regime"]["total_tax_liability"] == 54_600

    # AY 2025-26: ₹75k std ded -> ₹9.25L TI -> 0-3L:0, 3-7L:20k, 7-9.25L:22.5k = ₹42,500 * 1.04 = ₹44,200
    r25 = calculate_taxes({"assessment_year": "2025-26", "salary": {"gross_salary": 1_000_000}})
    assert r25["new_regime"]["standard_deduction"] == 75_000
    assert r25["new_regime"]["total_tax_liability"] == 44_200

    # AY 2026-27 & AY 2027-28: ₹75k std ded -> ₹9.25L TI <= ₹12L -> ₹0 via Sec 87A rebate!
    r26 = calculate_taxes({"assessment_year": "2026-27", "salary": {"gross_salary": 1_000_000}})
    r27 = calculate_taxes({"assessment_year": "2027-28", "salary": {"gross_salary": 1_000_000}})
    assert r26["new_regime"]["total_tax_liability"] == 0
    assert r27["new_regime"]["total_tax_liability"] == 0


def test_ay_2025_26_7l_rebate_and_marginal_relief():
    """AY 2025-26 New Regime: ₹7,75,000 gross -> ₹7,00,000 TI -> ₹0 tax; ₹7,90,000 gross -> ₹7,15,000 TI -> ₹15,000 before cess."""
    r_zero = calculate_taxes({"assessment_year": "2025-26", "salary": {"gross_salary": 775_000}})
    assert r_zero["new_regime"]["total_tax_liability"] == 0

    r_mr = calculate_taxes({"assessment_year": "2025-26", "salary": {"gross_salary": 790_000}})
    # Slab tax on ₹7,15,000 = ₹20,000 + 10% of ₹15,000 = ₹21,500; excess over ₹7L = ₹15,000 -> MR = ₹6,500
    assert r_mr["new_regime"]["marginal_relief_87a"] == 6_500
    assert r_mr["new_regime"]["tax_after_rebate"] == 15_000
    assert r_mr["new_regime"]["total_tax_liability"] == 15_600


# ---------------------------------------------------------------------------
# 2. Special-Rate Capital Gains, Real Estate Grandfathering & Crypto VDA
# ---------------------------------------------------------------------------


def test_special_rate_stcg_and_ltcg_excluded_from_87a_rebate():
    """Special-rate 111A (20%) & 112A (12.5% over ₹1.25L) NEVER get Sec 87A rebate even if total income <= ₹12L!"""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 675_000},  # ₹6,00,000 normal TI (<= ₹12L)
            "capital_gains": {
                "stcg_111a": 100_000,  # 20% = ₹20,000
                "ltcg_112a": 225_000,  # (2,25,000 - 1,25,000) * 12.5% = ₹12,500
            },
        }
    )
    nr = res["new_regime"]
    # Normal income ₹6L has ₹10,000 slab tax, rebated by 87A; special CG tax ₹32,500 MUST remain!
    assert nr["tax_on_normal_income"] == 10_000
    assert nr["rebate_87a"] == 10_000
    assert nr["tax_on_special_income"] == 32_500
    assert nr["tax_after_rebate"] == 32_500
    assert nr["total_tax_liability"] == 33_800  # 32,500 * 1.04 = 33,800


def test_ay_2025_26_july_23_2024_cg_rate_split():
    """AY 2025-26 splits pre-23-Jul-2024 (15% STCG / 10% LTCG) vs post-23-Jul-2024 (20% STCG / 12.5% LTCG)."""
    res = calculate_taxes(
        {
            "assessment_year": "2025-26",
            "salary": {"gross_salary": 1_075_000},  # ₹10L normal TI
            "capital_gains": {
                "stcg_111a_pre_23_jul_2024": 100_000,   # 15% = ₹15,000
                "stcg_111a_post_23_jul_2024": 100_000,  # 20% = ₹20,000
                "ltcg_112a_pre_23_jul_2024": 100_000,
                "ltcg_112a_post_23_jul_2024": 100_000,  # ₹1.25L exempt offsets 100k post + 25k pre -> 75k @ 10% = ₹7,500
            },
        }
    )
    cg_b = res["new_regime"]["capital_gains_breakdown"]
    assert cg_b["stcg_111a_tax"] == 35_000
    assert cg_b["ltcg_112a_exemption"] == 125_000
    assert cg_b["ltcg_112a_tax"] == 7_500


def test_real_estate_ltcg_cii_indexation_grandfathering():
    """Sec 112 grandfathering automatically picks lower of 12.5% unindexed vs 20% CII-indexed for resident pre-Jul-2024 property."""
    # Case A: High inflation / modest nominal gain -> 20% with CII indexation wins!
    # Purchased FY 2015-16 (CII=254) for ₹50,00,000; Sold FY 2025-26 (CII=376) for ₹78,00,000
    # Unindexed gain = ₹28,00,000 -> 12.5% = ₹3,50,000
    # Indexed cost = 50,00,000 * 376 / 254 = ₹74,01,574.80 -> Indexed gain = ₹3,98,425.20 -> 20% = ₹79,685!
    res_idx_wins = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_075_000},
            "capital_gains": {
                "real_estate_ltcg": {
                    "sale_price": 7_800_000,
                    "purchase_cost": 5_000_000,
                    "purchase_fy": "2015-16",
                    "acquired_before_23_jul_2024": True,
                    "sold_on_or_after_23_jul_2024": True,
                }
            },
        }
    )
    re_a = res_idx_wins["new_regime"]["capital_gains_breakdown"]["real_estate_ltcg"]
    assert re_a["chosen_method"] == "20%_with_indexation_grandfathering"
    assert re_a["selected_tax"] < re_a["tax_at_12_5_pct_unindexed"]
    assert re_a["selected_tax"] == 79_685

    # Case B: Massive multibagger property appreciation -> 12.5% without indexation wins!
    res_unidx_wins = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_075_000},
            "capital_gains": {
                "real_estate_ltcg": {
                    "sale_price": 25_000_000,
                    "purchase_cost": 5_000_000,
                    "purchase_fy": "2021-22",
                    "acquired_before_23_jul_2024": True,
                    "sold_on_or_after_23_jul_2024": True,
                }
            },
        }
    )
    re_b = res_unidx_wins["new_regime"]["capital_gains_breakdown"]["real_estate_ltcg"]
    assert re_b["chosen_method"] == "12.5%_without_indexation"
    assert re_b["selected_tax"] == 2_500_000  # 12.5% of ₹2Cr


def test_crypto_vda_115bbh_flat_30_no_loss_offset_no_basic_exemption():
    """Sec 115BBH: Crypto taxed at flat 30% + 4% cess even with ₹0 salary, and VDA losses cannot offset anything!"""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 0},
            "capital_gains": {
                "vda_crypto_gains": 200_000,
                "vda_crypto_losses": 150_000,
            },
        }
    )
    nr = res["new_regime"]
    assert nr["capital_gains_breakdown"]["vda_115bbh_gains"] == 200_000
    assert nr["capital_gains_breakdown"]["vda_115bbh_disallowed_losses"] == 150_000
    assert nr["capital_gains_breakdown"]["vda_115bbh_tax"] == 60_000
    assert nr["rebate_87a"] == 0
    assert nr["total_tax_liability"] == 62_400  # 60,000 * 1.04


def test_capital_loss_setoff_hierarchy_ltcl_cannot_offset_stcg():
    """Sec 70: LTCL can offset LTCG only (never STCG), whereas STCL can offset both STCG and LTCG."""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_575_000},
            "capital_gains": {
                "stcg_111a": 200_000,
                "ltcl_setoff_or_bf": 100_000,  # Cannot touch STCG 111A!
            },
        }
    )
    cg_b = res["new_regime"]["capital_gains_breakdown"]
    assert cg_b["stcg_111a_taxable"] == 200_000
    assert cg_b["unabsorbed_ltcl_cf"] == 100_000


# ---------------------------------------------------------------------------
# 3. Deductions, Age Brackets, House Property, 44ADA/44AD & Surcharge Relief
# ---------------------------------------------------------------------------


def test_employer_nps_80ccd2_14pct_new_vs_10pct_old_private():
    """Employer NPS u/s 80CCD(2) allows 14% of Basic+DA in New Regime (AY 25-26+) vs 10% in Old Regime (private)."""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "taxpayer_profile": {"employer_type": "private"},
            "salary": {"gross_salary": 2_000_000, "basic_salary": 1_000_000},
            "deductions": {"sec_80ccd_2": 180_000},  # Exceeds both caps
        }
    )
    assert res["new_regime"]["deductions_breakdown"]["sec_80ccd_2"] == 140_000  # 14% of ₹10L
    assert res["old_regime"]["deductions_breakdown"]["sec_80ccd_2"] == 100_000  # 10% of ₹10L


def test_senior_and_super_senior_citizen_old_regime_and_80ttb():
    """Senior (60-79) gets ₹3L basic + ₹50k 80TTB; Super Senior (80+) gets ₹5L basic exemption in Old Regime."""
    senior = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "taxpayer_profile": {"age": 68, "residential_status": "ROR"},
            "other_sources": {"fd_interest": 540_000},
        }
    )
    # Old Regime: 5,40,000 - 50,000 (80TTB) = ₹4,90,000 (<= ₹5L -> ₹0 via 87A!)
    assert senior["old_regime"]["deductions_breakdown"]["sec_80ttb"] == 50_000
    assert senior["old_regime"]["normal_taxable_income"] == 490_000
    assert senior["old_regime"]["total_tax_liability"] == 0

    super_senior = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "taxpayer_profile": {"age": 82, "residential_status": "ROR"},
            "other_sources": {"fd_interest": 650_000},
        }
    )
    # 6,50,000 - 50,000 (80TTB) = 6,00,000; Super Senior ₹0–₹5L is 0%, ₹5L–₹6L @ 20% = ₹20,000 * 1.04 = ₹20,800
    assert super_senior["old_regime"]["tax_on_normal_income"] == 20_000
    assert super_senior["old_regime"]["total_tax_liability"] == 20_800


def test_house_property_self_occupied_and_let_out_loss_caps():
    """Old Regime caps total inter-head HP loss at ₹2,00,000 u/s 71(3A); New Regime allows let-out interest only up to NAV."""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 2_000_000},
            "house_property": {
                "annual_rent_received": 300_000,
                "municipal_taxes_paid": 20_000,  # NAV = ₹2,80,000 -> after 30% std ded = ₹1,96,000
                "let_out_interest": 500_000,     # Raw let-out loss = -₹3,04,000
            },
        }
    )
    # New Regime: let-out interest capped at ₹1,96,000 so net_hp_income = ₹0
    assert res["new_regime"]["house_property_breakdown"]["net_hp_income"] == 0
    assert res["new_regime"]["house_property_breakdown"]["unabsorbed_hp_loss_carried_forward"] == 304_000
    # Old Regime: inter-head loss capped at -₹2,00,000, carrying forward ₹1,04,000
    assert res["old_regime"]["house_property_breakdown"]["net_hp_income"] == -200_000
    assert res["old_regime"]["house_property_breakdown"]["unabsorbed_hp_loss_carried_forward"] == 104_000


def test_surcharge_marginal_relief_at_51_lakhs_and_25pct_new_regime_cap():
    """Verify exact Surcharge Marginal Relief just above ₹50L and 25% max surcharge cap in New Regime above ₹5Cr."""
    # ₹51,75,000 gross salary -> ₹51,00,000 TI in AY 2026-27 New Regime:
    # At ₹50L: tax = 3,00,000 + 0.30 * 26,00,000 = ₹10,80,000 (surcharge 0).
    # At ₹51L: slab tax = ₹11,10,000; raw 10% surcharge = ₹1,11,000 (sum = ₹12,21,000).
    # Max allowed tax + surcharge = ₹10,80,000 + ₹1,00,000 = ₹11,80,000 -> Surcharge MR = ₹41,000, final surcharge = ₹70,000!
    r51 = calculate_taxes({"assessment_year": "2026-27", "salary": {"gross_salary": 5_175_000}})
    nr51 = r51["new_regime"]
    assert nr51["normal_taxable_income"] == 5_100_000
    assert nr51["tax_after_rebate"] == 1_110_000
    assert nr51["surcharge_marginal_relief"] == 41_000
    assert nr51["surcharge"] == 70_000
    assert nr51["total_tax_liability"] == 1_227_200  # (11,10,000 + 70,000) * 1.04

    # At ₹6,00,75,000 gross -> ₹6Cr TI: New Regime caps surcharge at 25%, Old Regime charges 37%
    r6cr = calculate_taxes({"assessment_year": "2026-27", "salary": {"gross_salary": 60_075_000}})
    assert r6cr["new_regime"]["surcharge_rate_applied_pct"] == 25.0
    assert r6cr["old_regime"]["surcharge_rate_applied_pct"] == 37.0


def test_sec_234a_234b_234c_and_234f_belated_filing():
    """Belated return filed in October after July 31 due date triggers 234A (3m), 234B (7m), 234C, and ₹5,000 234F fee."""
    res = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_875_000},  # ₹18L TI -> slab tax ₹1,60,000 * 1.04 = ₹1,66,400
            "taxes_paid": {
                "tds_salary": 66_400,  # ₹1,00,000 unpaid assessed tax
                "filing_date": "2026-10-15",
            },
        }
    )
    if_b = res["new_regime"]["interest_and_fees"]
    assert if_b["sec_234a"] == 3_000   # 1% * 3 months (Aug, Sep, Oct) on ₹1,00,000
    assert if_b["sec_234b"] == 7_000   # 1% * 7 months (Apr..Oct) on ₹1,00,000
    assert if_b["sec_234c"] > 0
    assert if_b["sec_234f"] == 5_000


# ---------------------------------------------------------------------------
# 4. Demo Personas End-to-End Exact Rupee Verification (`demo_personas.json`)
# ---------------------------------------------------------------------------


def test_all_four_demo_personas_exact_highlights():
    """Verify Riya, Aarav, Priya, and Rohan Verma match `tax_data/in/demo_personas.json` to the single rupee!"""
    personas_path = ROOT_DIR / "tax_data" / "in" / "demo_personas.json"
    data = json.loads(personas_path.read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in data["personas"]}

    # 1. Riya Sharma (ITR-1, ₹0 New Regime tax, ₹1,04,540 Old Regime tax, ₹12,500 refund)
    riya_res = calculate_taxes(by_id["riya"]["tax_input"])
    assert riya_res["recommended_regime"] == "new"
    assert riya_res["new_regime"]["total_tax_liability"] == 0
    assert riya_res["old_regime"]["total_tax_liability"] == 104_540
    assert riya_res["new_regime"]["refund_due"] == 12_500
    assert riya_res["itr_form_recommendation"]["form"] == "ITR-1"

    # 2. Aarav Mehta (ITR-2, US RSUs + STCG/LTCG + 14% Employer NPS + ₹5k Form 67 FTC + ₹6,240 STCL harvest)
    aarav_res = calculate_taxes(by_id["aarav"]["tax_input"])
    assert aarav_res["recommended_regime"] == "new"
    assert aarav_res["itr_form_recommendation"]["form"] == "ITR-2"
    assert aarav_res["new_regime"]["deductions_breakdown"]["sec_80ccd_2"] == 210_000
    assert aarav_res["old_regime"]["deductions_breakdown"]["sec_80ccd_2"] == 150_000
    assert aarav_res["new_regime"]["foreign_tax_credit"] == 5_000

    aarav_opt = optimize_taxes(by_id["aarav"]["tax_input"])
    assert aarav_opt["capital_gains_harvesting"]["tax_saved_via_loss_harvesting"] == 6_240
    assert aarav_opt["foreign_rsu_dtaa_guidance"]["schedule_fa_required"] is True

    # 3. Priya Nair (ITR-4, ₹23.5L 44ADA -> ₹11.75L + ₹24k int = ₹11.99L -> ₹0 tax, ₹1,65,000 refund)
    priya_res = calculate_taxes(by_id["priya"]["tax_input"])
    assert priya_res["recommended_regime"] == "new"
    assert priya_res["new_regime"]["business_breakdown"]["sec_44ada_deemed_profit"] == 1_175_000
    assert priya_res["new_regime"]["normal_taxable_income"] == 1_199_000
    assert priya_res["new_regime"]["total_tax_liability"] == 0
    assert priya_res["new_regime"]["refund_due"] == 165_000
    assert priya_res["itr_form_recommendation"]["form"] == "ITR-4"

    # 4. Rohan Verma (Past Return Audit AY 2025-26: ₹3,44,340 filed vs ₹2,81,300 Old optimal -> ₹67,240 recoverable!)
    rohan_audit = audit_past_return(by_id["rohan"]["audit_input"])
    fin = rohan_audit["financial_impact"]
    assert fin["tax_as_filed"] == 344_340
    assert fin["correct_optimal_tax"] == 281_300
    assert fin["optimal_regime"] == "old"
    assert fin["unclaimed_tds"] == 4_200
    assert fin["underreported_income_total"] == 42_000
    assert fin["overpaid_refund_recoverable"] == 67_240
    assert rohan_audit["recomputed_optimal_summary"]["new_regime"]["total_tax_liability"] == 323_130
    disc_ids = {d["id"] for d in rohan_audit["discrepancies"]}
    assert "omitted_ais_fd_interest" in disc_ids
    assert "missed_80ccd2_employer_nps" in disc_ids
    assert "missed_80d_parents" in disc_ids
    assert "suboptimal_regime_choice" in disc_ids


# ---------------------------------------------------------------------------
# 5. Past Return Auditor: 139(5) Revised vs 139(8A) ITR-U (25% / 50%)
# ---------------------------------------------------------------------------


def test_auditor_recommends_139_5_within_window_and_139_8a_itr_u_when_underpaid():
    """Verify 139(5) Revised Return within Dec 31 window and 139(8A) ITR-U (25% vs 50%) when tax was underpaid."""
    # Within AY 2026-27 window (audit_date Nov 2026 <= Dec 31, 2026) -> 139(5)
    rev = audit_past_return(
        {
            "assessment_year": "2026-27",
            "audit_date": "2026-11-27",
            "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1_800_000, "tds_claimed": 200_000},
            "actual_truth_or_ais": {
                "form16_gross_salary": 1_800_000,
                "basic_plus_da": 900_000,
                "employer_nps_80ccd2_eligible": 126_000,
                "form26as_total_tds": 200_000,
            },
        }
    )
    assert rev["remediation"]["recommended_section"] == "139(5)"
    assert rev["financial_impact"]["overpaid_refund_recoverable"] > 0

    # Underpaid return for AY 2025-26 audited in Nov 2026 (8 months after Mar 31, 2026 -> 25% ITR-U!)
    itru_25 = audit_past_return(
        {
            "assessment_year": "2025-26",
            "audit_date": "2026-11-27",
            "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1_600_000, "tds_claimed": 150_000},
            "actual_truth_or_ais": {
                "form16_gross_salary": 1_600_000,
                "ais_fd_interest": 250_000,
                "form26as_total_tds": 150_000,
            },
        }
    )
    assert itru_25["remediation"]["recommended_section"] == "139(8A)"
    assert itru_25["remediation"]["additional_tax_pct"] == 25
    assert itru_25["remediation"]["itr_u_139_8a_calculation"]["additional_tax_u_s_140b"] > 0

    # Underpaid return for AY 2024-25 audited in Nov 2026 (20 months after Mar 31, 2025 -> 50% ITR-U!)
    itru_50 = audit_past_return(
        {
            "assessment_year": "2024-25",
            "audit_date": "2026-11-27",
            "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1_600_000, "tds_claimed": 150_000},
            "actual_truth_or_ais": {
                "form16_gross_salary": 1_600_000,
                "ais_fd_interest": 250_000,
                "form26as_total_tds": 150_000,
            },
        }
    )
    assert itru_50["remediation"]["recommended_section"] == "139(8A)"
    assert itru_50["remediation"]["additional_tax_pct"] == 50


# ---------------------------------------------------------------------------
# 6. Optimizer, Break-Even Threshold & Section 6 Residential Status
# ---------------------------------------------------------------------------


def test_optimizer_breakeven_harvesting_and_what_if():
    """Verify binary-searched Old Regime break-even threshold, ₹1.25L LTCG gain harvesting, and What-If delta."""
    opt = optimize_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 2_500_000, "basic_salary": 1_250_000},
            "deductions": {"sec_80c": 50_000},
            "portfolio": {"unrealized_ltcg_equity": 150_000, "realized_ltcg_ytd": 25_000},
            "what_if": {"employer_nps_80ccd2": 175_000},
        }
    )
    assert opt["breakeven_deductions_for_old_regime"] > 400_000
    assert opt["capital_gains_harvesting"]["remaining_tax_free_ltcg_headroom"] == 100_000
    assert opt["capital_gains_harvesting"]["annual_tax_saved_via_gain_harvesting"] == 13_000  # 1,00,000 * 12.5% * 1.04
    # Crosses ₹24L boundary: ₹25k @ 30% (₹7.5k) + ₹1.50L @ 25% (₹37.5k) = ₹45,000 * 1.04 = ₹46,800!
    assert opt["what_if_result"]["delta_saved"] == 46_800
    assert any(r["id"] == "employer_nps_80ccd2" for r in opt["recommendations"])


def test_presumptive_44ad_debt_mf_50aa_nri_no_87a_itr3_and_pydantic_compat():
    """Verify 44AD (6% digital / 8% cash), 50AA Debt MF slab rate, NRI 87A exclusion, ITR-3 F&O, and model_dump input."""
    # 1. 44AD: ₹50L digital (6% = ₹3L) + ₹10L cash (8% = ₹80k) = ₹3,80,000 deemed profit -> ITR-4
    r_44ad = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "business_profession": {"sec_44ad_digital_turnover": 5_000_000, "sec_44ad_cash_turnover": 1_000_000},
        }
    )
    assert r_44ad["new_regime"]["business_breakdown"]["sec_44ad_deemed_profit"] == 380_000
    assert r_44ad["itr_form_recommendation"]["form"] == "ITR-4"

    # 2. F&O / Intraday triggers ITR-3
    r_itr3 = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": "₹15,00,000"},
            "business_profession": {"regular_business_profit": 120_000, "has_intraday_or_fno": True},
        }
    )
    assert r_itr3["itr_form_recommendation"]["form"] == "ITR-3"

    # 3. NRI with ₹6,00,000 income does NOT get Sec 87A rebate!
    r_nri = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "taxpayer_profile": {"residential_status": "NRI", "age": 65},
            "other_sources": {"fd_interest": 600_000},
        }
    )
    assert r_nri["new_regime"]["rebate_87a"] == 0
    assert r_nri["new_regime"]["total_tax_liability"] == 10_400  # (6L - 4L) * 5% * 1.04
    assert r_nri["itr_form_recommendation"]["form"] == "ITR-2"

    # 4. Debt MF u/s 50AA taxed at normal slab rates + Pydantic v2 `.model_dump()` compatibility
    class DummyPydanticModel:
        def model_dump(self):
            return {
                "assessment_year": "2026-27",
                "salary": {"gross_salary": 1_675_000},  # ₹16L salary TI
                "capital_gains": {"debt_mf_50aa": 200_000},  # Taxed in ₹16L-₹20L 20% slab!
            }

    r_50aa = calculate_taxes(DummyPydanticModel())
    assert r_50aa["new_regime"]["normal_taxable_income"] == 1_800_000
    assert r_50aa["new_regime"]["tax_on_normal_income"] == 160_000  # 1,20,000 + 2,00,000 * 20%
    assert r_50aa["itr_form_recommendation"]["form"] == "ITR-2"


def test_section_6_residential_status_ror_rnor_nri_and_deemed_resident():
    """Verify ROR, returning-NRI RNOR, 120-day / 6(1A) Deemed RNOR, and overseas-employment NRI."""
    ror = check_residential_status(
        {"days_in_india_current_fy": 210, "days_in_india_preceding_7_fys": 1400, "resident_in_2_of_10_preceding_fys": True}
    )
    assert ror["status"] == "ROR"
    assert ror["schedule_fa_required"] is True

    rnor = check_residential_status(
        {"days_in_india_current_fy": 200, "days_in_india_preceding_7_fys": 400, "resident_in_2_of_10_preceding_fys": False}
    )
    assert rnor["status"] == "RNOR"
    assert rnor["schedule_fa_required"] is False

    # Citizen leaving India for overseas employment staying 150 days (< 182) -> NRI even if prev 4 FYs >= 365!
    nri = check_residential_status(
        {
            "days_in_india_current_fy": 150,
            "days_in_india_preceding_4_fys": 900,
            "is_indian_citizen": True,
            "left_india_for_employment_or_crew": True,
        }
    )
    assert nri["status"] == "NRI"

    # Sec 6(1A) Deemed Resident -> RNOR
    deemed = check_residential_status(
        {
            "days_in_india_current_fy": 45,
            "is_indian_citizen": True,
            "india_sourced_income_exceeds_15l": True,
            "tax_liable_in_any_other_country": False,
        }
    )
    assert deemed["status"] == "RNOR"


# ---------------------------------------------------------------------------
# 7. Portal ITR JSON Export & Official ITR / AIS JSON Parsing
# ---------------------------------------------------------------------------


def test_export_itr_json_and_parse_sample_itr_and_ais_files():
    """Verify round-trip ITR1/ITR2/ITR4 JSON export + parsing of sample portal ITR & AIS JSON files."""
    exported = export_itr_json(
        {
            "assessment_year": "2026-27",
            "taxpayer_profile": {"name": "Riya Sharma", "pan": "BKRPS4821K"},
            "salary": {"gross_salary": 1_180_000},
            "other_sources": {"savings_interest": 14_500},
            "taxes_paid": {"tds_salary": 12_500},
        }
    )
    assert exported["form_type"] == "ITR-1"
    assert "ITR1" in exported["itr_json"]["ITR"]
    assert all(chk["passed"] for chk in exported["validation_checks"])

    round_trip = parse_itr_or_ais_json(exported["itr_json"])
    assert round_trip["document_type"] == "itr_json"
    assert round_trip["pan"] == "BKRPS4821K"
    assert round_trip["extracted_summary"]["reported_gross_salary"] == 1_180_000

    # Parse real sample files from `tax_data/in/sample_documents/`
    rohan_itr_raw = (ROOT_DIR / "tax_data" / "in" / "sample_documents" / "rohan_past_itr_ay2025_26.json").read_text(encoding="utf-8")
    parsed_rohan_itr = parse_itr_or_ais_json(rohan_itr_raw)
    assert parsed_rohan_itr["document_type"] == "itr_json"
    assert parsed_rohan_itr["assessment_year"] == "2025-26"
    assert parsed_rohan_itr["filed_itr"]["tax_liability_filed"] == 344_340

    aarav_ais_raw = (ROOT_DIR / "tax_data" / "in" / "sample_documents" / "aarav_ais_fy2025_26.json").read_text(encoding="utf-8")
    parsed_aarav_ais = parse_itr_or_ais_json(aarav_ais_raw)
    assert parsed_aarav_ais["document_type"] == "ais_json"
    assert parsed_aarav_ais["extracted_summary"]["gross_salary"] == 3_400_000
    assert parsed_aarav_ais["extracted_summary"]["stcg_111a"] == 80_000
    assert parsed_aarav_ais["extracted_summary"]["ltcg_112a"] == 225_000
    assert parsed_aarav_ais["extracted_summary"]["has_foreign_assets"] is True


# ---------------------------------------------------------------------------
# 8. Multi-Country USA Federal Tax Calculator Adapter (`country="US"`)
# ---------------------------------------------------------------------------


def test_usa_federal_calculator_optimizer_and_spt_residency():
    """Verify multi-country USA adapter (Single & MFJ brackets, Standard vs Itemized, LTCG, 401k, SPT)."""
    countries = get_supported_countries()
    assert {c["code"] for c in countries} == {"AU", "IN", "US"}

    us_single = calculate_taxes(
        {
            "tax_year": 2026,
            "filing_status": "single",
            "w2_wages": 120_000,
            "long_term_cg": 20_000,
            "k401_contribution": 10_000,
            "itemized_deductions": 12_000,  # Less than $16,100 standard deduction
            "federal_withheld": 18_000,
        },
        country="US",
    )
    assert us_single["country"] == "US"
    assert us_single["currency"] == "USD"
    assert us_single["recommended_regime"] == "standard"
    assert us_single["standard_deduction_regime"]["standard_deduction"] == 16_100
    assert us_single["standard_deduction_regime"]["normal_taxable_income"] == 93_900  # 120k - 10k - 16.1k
    assert us_single["standard_deduction_regime"]["tax_on_special_income"] == 3_000   # $20k @ 15%

    us_mfj_itemized = calculate_taxes(
        {
            "tax_year": 2026,
            "filing_status": "mfj",
            "w2_wages": 250_000,
            "itemized_deductions": 42_000,  # Exceeds $32,200 MFJ standard deduction
        },
        country="US",
    )
    assert us_mfj_itemized["recommended_regime"] == "itemized"

    us_opt = optimize_taxes({"tax_year": 2026, "w2_wages": 150_000, "k401_contribution": 10_000}, country="US")
    assert us_opt["max_potential_savings"] > 0

    spt = check_residential_status(
        {"days_current_year": 140, "days_prev_year_1": 120, "days_prev_year_2": 60},
        country="US",
    )
    # 140 + 40 + 10 = 190 >= 183 -> RESIDENT_ALIEN
    assert spt["status"] == "RESIDENT_ALIEN"


# ---------------------------------------------------------------------------
# 9. Simultaneous Rent (HRA / Auto 80GG) + Home Loan + Education / EV / Renovation Loans
# ---------------------------------------------------------------------------


def test_simultaneous_hra_and_home_loan_self_occupied_and_let_out_stacking():
    """Verify Sec 10(13A) HRA stacks 100% legally alongside Sec 24(b) Home Loan (Self-Occupied & Let-Out) + Sec 80C."""
    # Case A: Paying rent in work city (HRA) + Self-Occupied Home Loan in hometown + 80C principal
    res_so = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 2_400_000,
                "basic_plus_da": 1_200_000,
                "hra_received": 480_000,
                "rent_paid": 420_000,  # HRA exempt = min(4.8L, 4.2L - 1.2L = 3.0L, 50% of 12L = 6.0L) = ₹3,00,000
                "is_metro": True,
            },
            "house_property": {
                "type": "self_occupied",
                "home_loan_interest": 180_000,
                "pre_construction_interest_total": 150_000,  # 20% = ₹30,000 -> 1.8L + 30k = 2.1L -> capped at ₹2,00,000!
            },
            "deductions": {
                "sec_80c": 150_000,  # Home loan principal + EPF
            },
        }
    )
    old_so = res_so["old_regime"]
    assert old_so["salary_breakdown"]["hra_exemption"] == 300_000
    assert old_so["house_property_breakdown"]["pre_construction_annual_slice"] == 30_000
    assert old_so["house_property_breakdown"]["self_occupied_interest_allowed"] == 200_000
    assert old_so["house_property_breakdown"]["net_hp_income"] == -200_000
    assert old_so["deductions_breakdown"]["sec_80c"] == 150_000
    assert old_so["deductions_breakdown"]["sec_80gg"] == 0  # HRA received -> 80GG must not double-apply!
    assert any(e["id"] == "hra_plus_homeloan_stack" for e in res_so["explanations"])

    # Case B: Paying rent in work city (HRA) + Let-Out flat EMI (reduces rent in New Regime too!)
    res_lo = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {
                "gross_salary": 2_400_000,
                "basic_plus_da": 1_200_000,
                "hra_received": 480_000,
                "rent_paid": 420_000,
                "is_metro": True,
            },
            "house_property": {
                "type": "let_out",
                "gross_rent_received": 360_000,
                "municipal_taxes_paid": 10_000,  # NAV = ₹3,50,000 -> after 30% = ₹2,45,000
                "home_loan_interest": 300_000,
                "pre_construction_interest_total": 100_000,  # +20% = ₹20,000 -> total let-out int = ₹3,20,000
            },
        }
    )
    # New Regime: let-out interest allowed up to ₹2,45,000 -> net HP income = ₹0!
    assert res_lo["new_regime"]["house_property_breakdown"]["let_out_interest_allowed"] == 245_000
    assert res_lo["new_regime"]["house_property_breakdown"]["net_hp_income"] == 0
    # Old Regime: HRA ₹3L + net HP loss ₹2,45,000 - ₹3,20,000 = -₹75,000 both apply simultaneously!
    assert res_lo["old_regime"]["salary_breakdown"]["hra_exemption"] == 300_000
    assert res_lo["old_regime"]["house_property_breakdown"]["net_hp_income"] == -75_000


def test_auto_sec_80gg_when_rent_paid_without_hra_and_no_self_occupied_home():
    """Verify automatic Sec 80GG = min(60000, rent - 10% ATI, 25% ATI) and guards when HRA or self-occupied home exists."""
    # Freelancer or salaried without HRA paying ₹2,40,000 rent, ₹0 home loan:
    # Gross salary ₹10,50,000 -> Old Regime std ded ₹50k -> ₹10,00,000 GTI - ₹1,50,000 80C = ₹8,50,000 ATI
    # 80GG = min(60,000, 2,40,000 - 85,000 = 1,55,000, 0.25 * 8,50,000 = 2,12,500) = ₹60,000!
    r_80gg = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_050_000, "hra_received": 0, "rent_paid": 240_000},
            "deductions": {"sec_80c": 150_000},
        }
    )
    assert r_80gg["old_regime"]["deductions_breakdown"]["sec_80gg"] == 60_000
    assert r_80gg["new_regime"]["deductions_breakdown"]["sec_80gg"] == 0
    assert r_80gg["old_regime"]["normal_taxable_income"] == 790_000  # 8,50,000 - 60,000

    # Lower rent test: ₹1,10,000 rent on ₹8,50,000 ATI -> 1,10,000 - 85,000 = ₹25,000 (< ₹60,000)
    r_80gg_partial = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_050_000, "hra_received": 0, "rent_paid": 110_000},
            "deductions": {"sec_80c": 150_000},
        }
    )
    assert r_80gg_partial["old_regime"]["deductions_breakdown"]["sec_80gg"] == 25_000

    # Disqualified if taxpayer claims a self-occupied home property u/s 23(2)(a) / 24(b)
    r_no_80gg = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_050_000, "hra_received": 0, "rent_paid": 240_000},
            "house_property": {"type": "self_occupied", "home_loan_interest": 120_000},
        }
    )
    assert r_no_80gg["old_regime"]["deductions_breakdown"]["sec_80gg"] == 0


def test_loans_checkup_80e_uncapped_80eeb_ev_80eea_and_renovation_30k_subcap():
    """Verify Sec 80E uncapped education loan, Sec 80EEB EV (₹1.5L cap), Sec 80EE/80EEA (₹1.5L cap), & ₹30k renovation sub-cap."""
    # 1. Standalone renovation/repair personal loan of ₹65,000 on self-occupied home -> capped at ₹30,000 u/s 24(b)
    r_renov_only = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_850_000},
            "house_property": {"type": "self_occupied", "renovation_loan_interest": 65_000},
        }
    )
    assert r_renov_only["old_regime"]["house_property_breakdown"]["renovation_interest_allowed"] == 30_000
    assert r_renov_only["old_regime"]["house_property_breakdown"]["self_occupied_interest_allowed"] == 30_000
    assert r_renov_only["new_regime"]["house_property_breakdown"]["self_occupied_interest_allowed"] == 0

    # 2. Combined ₹1,85,000 home purchase interest + ₹50,000 renovation loan + Education 80E + EV 80EEB + 80EEA
    r_all_loans = calculate_taxes(
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 3_050_000},
            "house_property": {
                "type": "self_occupied",
                "home_loan_interest": 185_000,
                "renovation_loan_interest": 50_000,  # ₹30k sub-cap, then overall ₹2L 24(b) cap leaves ₹15k room!
            },
            "deductions": {
                "sec_80e": 280_000,       # 100% uncapped education loan interest!
                "sec_80eeb": 190_000,     # Capped at ₹1,50,000 EV loan interest
                "sec_80ee_80eea": 175_000,  # Capped at ₹1,50,000 affordable housing extra interest
            },
        }
    )
    old_hp = r_all_loans["old_regime"]["house_property_breakdown"]
    old_ded = r_all_loans["old_regime"]["deductions_breakdown"]
    assert old_hp["self_occupied_interest_allowed"] == 200_000
    assert old_hp["renovation_interest_allowed"] == 15_000
    assert old_ded["sec_80e"] == 280_000
    assert old_ded["sec_80eeb"] == 150_000
    assert old_ded["sec_80ee_80eea"] == 150_000
    # None of 80E / 80EEB / 80EEA apply in New Regime
    new_ded = r_all_loans["new_regime"]["deductions_breakdown"]
    assert new_ded["sec_80e"] == 0
    assert new_ded["sec_80eeb"] == 0
    assert new_ded["sec_80ee_80eea"] == 0


# ---------------------------------------------------------------------------
# 10. Australia (AU) Engine: Individual, Sole Trader, Company, Audit, Optimizer
# ---------------------------------------------------------------------------


def test_au_worked_examples_maya_liam_acme_and_boundaries():
    """Verify AU-1 (Maya), AU-2A (Liam), AU-2B (Acme), HELP FY24-25 vs 25-26, IAWO, BREPI, Div 293."""
    au_personas = json.loads((ROOT_DIR / "tax_data" / "au" / "demo_personas.json").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in au_personas["personas"]}

    # AU-1: Maya Chen
    maya = calculate_taxes(by_id["au_individual_maya"]["tax_input"], country="AU")
    m_reg = maya["selected_regime_result"]
    assert maya["currency"] == "AUD"
    assert m_reg["assessable_income"] == 124_000.0
    assert m_reg["total_deductions"] == 6_836.0
    assert m_reg["total_taxable_income"] == 117_164.0
    assert m_reg["basic_tax"] == 25_937.20
    assert m_reg["medicare_levy"] == 2_343.28
    assert m_reg["medicare_levy_surcharge"] == 1_527.05
    assert m_reg["help_repayment"] == 8_274.60
    assert m_reg["franking_credit_offset"] == 1_500.00
    assert m_reg["total_tax_liability"] == 36_582.13
    assert m_reg["net_tax_payable"] == 8_582.13
    assert len(maya["line_item_explanations"]) >= 3

    # AU-2A: Liam O'Connor (Sole Trader SBITO + IAWO)
    liam = calculate_taxes(by_id["au_sole_trader_liam"]["tax_input"], country="AU")
    l_reg = liam["selected_regime_result"]
    assert l_reg["total_taxable_income"] == 172_000.0
    assert l_reg["basic_tax"] == 44_978.00
    assert l_reg["sbito_offset"] == 1_000.00
    assert l_reg["medicare_levy"] == 3_440.00
    assert l_reg["medicare_levy_surcharge"] == 0.0
    assert l_reg["total_tax_liability"] == 47_418.00
    assert l_reg["net_tax_payable"] == 7_418.00

    # AU-2B: Acme Aus Pty Ltd (25% BRE)
    acme = calculate_taxes(by_id["au_company_acme"]["tax_input"], country="AU")
    a_reg = acme["selected_regime_result"]
    assert a_reg["total_taxable_income"] == 320_000.0
    assert a_reg["brepi_pct"] == 1.96
    assert a_reg["total_tax_liability"] == 80_000.00
    assert a_reg["net_tax_payable"] == 15_000.00

    # Non-Resident & WHM brackets
    nr = calculate_taxes({"country": "AU", "financial_year": "2025-26", "taxpayer_profile": {"residential_status": "non_resident"}, "salary": {"gross_salary": 80_000}})
    assert nr["selected_regime_result"]["total_tax_liability"] == 24_000.0
    whm = calculate_taxes({"country": "AU", "financial_year": "2025-26", "taxpayer_profile": {"residential_status": "whm"}, "salary": {"gross_salary": 45_000}})
    assert whm["selected_regime_result"]["total_tax_liability"] == 6_750.0

    # HELP FY 2024-25 whole-of-income vs FY 2025-26 marginal at $75k
    h24 = calculate_taxes({"country": "AU", "financial_year": "2024-25", "taxpayer_profile": {"has_help_debt": True, "has_private_hospital_cover": True}, "salary": {"gross_salary": 75_000}})
    h25 = calculate_taxes({"country": "AU", "financial_year": "2025-26", "taxpayer_profile": {"has_help_debt": True, "has_private_hospital_cover": True}, "salary": {"gross_salary": 75_000}})
    assert h25["selected_regime_result"]["help_repayment"] == 1_200.0
    assert h24["selected_regime_result"]["help_repayment"] > h25["selected_regime_result"]["help_repayment"]

    # IAWO $19,999 vs $20,000 boundary
    iawo_ok = calculate_taxes({"country": "AU", "business_profession": {"entity_type": "sole_trader", "turnover": 150_000, "operating_expenses": 30_000, "instant_asset_write_off": 19_999}})
    iawo_over = calculate_taxes({"country": "AU", "business_profession": {"entity_type": "sole_trader", "turnover": 150_000, "operating_expenses": 30_000, "instant_asset_write_off": 20_000}})
    assert iawo_ok["selected_regime_result"]["total_taxable_income"] == 100_001.0
    assert iawo_over["selected_regime_result"]["total_taxable_income"] == 117_000.0

    # BREPI 80% vs 80.1%
    bre_80 = calculate_taxes({"country": "AU", "business_profession": {"entity_type": "company", "trading_income": 200_000, "passive_income": 800_000, "operating_expenses": 900_000}})
    bre_801 = calculate_taxes({"country": "AU", "business_profession": {"entity_type": "company", "trading_income": 199_000, "passive_income": 801_000, "operating_expenses": 900_000}})
    assert bre_80["selected_regime_result"]["total_tax_liability"] == 25_000.0
    assert bre_801["selected_regime_result"]["total_tax_liability"] == 30_000.0

    # Div 293 at $265k
    div293 = calculate_taxes({"country": "AU", "salary": {"gross_salary": 240_000}, "deductions": {"concessional_super": 25_000}})
    assert div293["selected_regime_result"]["division_293_tax"] == 2_250.0


def test_au_auditor_optimizer_mls_guard_and_residency():
    """Verify AU audit reconciliation, optimizer eligibility_conditions + strict MLS guard, and ITAA 1936 s 6(1) residency."""
    au_personas = json.loads((ROOT_DIR / "tax_data" / "au" / "demo_personas.json").read_text(encoding="utf-8"))
    maya_p = next(p for p in au_personas["personas"] if p["id"] == "au_individual_maya")

    aud_maya = audit_past_return(maya_p["audit_input"], country="AU")
    assert aud_maya["country"] == "AU"
    assert len(aud_maya["discrepancies"]) >= 2
    assert "170" in aud_maya["remediation"]["recommended_section"]

    aud_stp = audit_past_return(
        {
            "country": "AU",
            "assessment_year": "2025-26",
            "filed_itr": {"reported_gross_salary": 95_000, "claimed_deductions": {"work_related_deductions": 6_500}, "tax_paid_claimed": 22_000},
            "actual_truth_or_ais": {"stp_gross_salary": 95_000, "ato_prefill_interest": 3_200, "ato_prefill_payg_withheld": 23_500, "substantiated_deductions": 1_200},
        },
        country="AU",
    )
    assert aud_stp["financial_impact"]["underreported_income_total"] >= 3_200.0
    assert all("explanation" in d and "tax_impact_inr" in d for d in aud_stp["discrepancies"])

    # Optimizer with private cover MUST NEVER recommend MLS / private hospital cover
    covered_in = json.loads(json.dumps(maya_p["tax_input"]))
    covered_in["taxpayer_profile"]["has_private_hospital_cover"] = True
    opt_cov = optimize_taxes(covered_in, country="AU")
    assert len(opt_cov["recommendations"]) >= 1
    for rec in opt_cov["recommendations"]:
        assert rec.get("eligibility_conditions")
        blob = f"{rec['id']} {rec['title']} {rec['plain_english']}".lower()
        assert "medicare levy surcharge" not in blob
        assert "private hospital cover" not in blob

    res_au = check_residential_status({"country": "AU", "days_in_australia": 200, "resides_in_australia": True}, country="AU")
    assert res_au["country"] == "AU"
    assert res_au["status"] == "RESIDENT"
    assert "ITAA 1936 s 6(1)" in res_au["section"]


# ---------------------------------------------------------------------------
# 11. United States (US) Parity: Worked Examples, Boundaries, Audit & Optimizer
# ---------------------------------------------------------------------------


def test_us_worked_examples_alex_summit_dana_and_boundaries():
    """Verify US-1 (Alex), US-2 (Summit S-Corp), US-audit (Dana CP2000), OASDI 2026, MFS, SALT, EITC, C-Corp."""
    us_personas = json.loads((ROOT_DIR / "tax_data" / "us" / "demo_personas.json").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in us_personas["personas"]}

    # US-1: Alex Rivera
    alex = calculate_taxes(by_id["us_individual_alex"]["tax_input"], country="US")
    a_reg = alex["selected_regime_result"]
    assert a_reg["self_employment_tax"] == 4_238.87
    assert a_reg["adjusted_gross_income"] == 159_380.57
    assert a_reg["standard_deduction"] == 15_750.00
    assert a_reg["qbi_deduction"] == 5_576.11
    assert a_reg["normal_taxable_income"] == 123_054.46
    assert a_reg["slab_tax"] == 22_380.07
    assert a_reg["special_rate_tax"] == 2_250.00
    assert a_reg["total_tax_liability"] == 28_868.94
    assert a_reg["net_tax_payable"] == 4_868.94
    assert len(alex["line_item_explanations"]) >= 3

    # US-2: Summit Digital Advisory LLC (S-Corp)
    summit = calculate_taxes(by_id["us_scorp_summit"]["tax_input"], country="US")
    s_reg = summit["selected_regime_result"]
    assert s_reg["corporate_tax"] == 0.0
    assert s_reg["k1_ordinary_income"] == 210_350.00
    assert s_reg["adjusted_gross_income"] == 310_350.00
    assert s_reg["standard_deduction"] == 31_500.00
    assert s_reg["qbi_deduction"] == 42_070.00
    assert s_reg["total_taxable_income"] == 236_780.00
    assert s_reg["income_tax"] == 42_521.20
    assert s_reg["total_combined_tax"] == 57_821.20

    # TY 2026 OASDI $184,500 cap: 250k * 0.9235 = 230,875 -> 184,500 * 0.124 + 230,875 * 0.029 = 22,878.00 + 6,695.38 = 29,573.38
    se26 = calculate_taxes({"country": "US", "tax_year": "2026", "nec_1099_income": 250_000.0}, country="US")
    assert abs(se26["selected_regime_result"]["self_employment_tax"] - 29_573.38) <= 0.02

    # MFS spouse_itemizes=True -> $0 standard deduction
    mfs = calculate_taxes({"country": "US", "tax_year": "2025", "taxpayer_profile": {"filing_status": "mfs", "spouse_itemizes": True}, "salary": {"gross_salary": 90_000}, "deductions": {"us_itemized_deductions": 12_000}}, country="US")
    assert mfs["standard_deduction_regime"]["standard_deduction"] == 0.0
    assert mfs["recommended_regime"] == "itemized"

    # SALT $40k vs $10k floor
    salt_lo = calculate_taxes({"country": "US", "tax_year": "2025", "salary": {"gross_salary": 180_000}, "deductions": {"salt_paid": 35_000, "mortgage_interest": 10_000}}, country="US")
    salt_hi = calculate_taxes({"country": "US", "tax_year": "2025", "salary": {"gross_salary": 700_000}, "deductions": {"salt_paid": 35_000, "mortgage_interest": 10_000}}, country="US")
    assert salt_lo["old_regime"]["chapter_via_deductions"] == 45_000.0
    assert salt_hi["old_regime"]["chapter_via_deductions"] == 20_000.0

    # EITC investment income cliff ($11,950)
    eitc_ok = calculate_taxes({"country": "US", "tax_year": "2025", "taxpayer_profile": {"age": 30}, "salary": {"gross_salary": 7_000}, "other_income": {"savings_interest": 11_800}}, country="US")
    eitc_no = calculate_taxes({"country": "US", "tax_year": "2025", "taxpayer_profile": {"age": 30}, "salary": {"gross_salary": 7_000}, "other_income": {"savings_interest": 12_100}}, country="US")
    assert abs(eitc_ok["selected_regime_result"]["eitc_credit"] - 23.23) <= 0.05
    assert eitc_no["selected_regime_result"]["eitc_credit"] == 0.0

    # S-Corp $0 W-2 warning
    scorp_zero = calculate_taxes({"country": "US", "tax_year": "2025", "taxpayer_profile": {"entity_type": "s_corp"}, "business_profession": {"entity_type": "s_corp", "gross_revenue": 250_000, "operating_expenses": 50_000, "officer_w2_salary": 0}}, country="US")
    assert len(scorp_zero["audit_warnings"]) >= 1

    # US Audit (Dana Patel CP2000 rebuttal)
    dana_aud = audit_past_return(by_id["us_audit_cp2000_dana"]["audit_input"], country="US")
    assert dana_aud["country"] == "US"
    assert dana_aud["cp2000_rebuttal"]["rebuttal_extra_tax_usd"] == 3_516.58
    assert dana_aud["cp2000_rebuttal"]["rebuttal_total_tax_usd"] == 15_865.58
    assert "CP2000" in dana_aud["remediation"]["recommended_section"]

    # US Optimizer eligibility_conditions & 401k maxed
    opt_maxed = optimize_taxes({"country": "US", "tax_year": "2025", "salary": {"gross_salary": 150_000}, "k401_contribution": 23_500}, country="US")
    assert all(bool(r.get("eligibility_conditions")) for r in opt_maxed["recommendations"])
    assert not any(r["id"] == "us_max_401k" and r["additional_investment_needed"] > 0 for r in opt_maxed["recommendations"])


# ---------------------------------------------------------------------------
# 12. India (IN) Business Parity & Input Validation Boundaries
# ---------------------------------------------------------------------------


def test_in_business_parity_and_validation_boundaries():
    """Verify IN-2A (Vikram), IN-2B (Nexa 115BAA), Firm 40(b), 44AB/43B(h), optimizer eligibility, and ValueError validation."""
    in_personas = json.loads((ROOT_DIR / "tax_data" / "in" / "demo_personas.json").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in in_personas["personas"]}

    # IN-2A: Vikram Desai
    vikram = calculate_taxes(by_id["in_presumptive_44ad_vikram"]["tax_input"], country="IN")
    assert vikram["new_regime"]["total_taxable_income"] == 1_380_000
    assert vikram["new_regime"]["slab_tax"] == 87_000
    assert vikram["new_regime"]["cess"] == 3_480
    assert vikram["new_regime"]["total_tax_liability"] == 90_480
    assert vikram["itr_form"]["recommended"] == "ITR-4"
    assert len(vikram["line_item_explanations"]) >= 3

    aud_vik = audit_past_return(by_id["in_presumptive_44ad_vikram"]["audit_input"], country="IN")
    assert aud_vik["status"] == "healthy"

    # IN-2B: Nexa Cloud Tech Pvt Ltd (115BAA)
    nexa = calculate_taxes(by_id["in_company_115baa_nexa"]["tax_input"], country="IN")
    n_reg = nexa["selected_regime_result"]
    assert n_reg["base_tax"] == 1_760_000
    assert n_reg["surcharge"] == 176_000
    assert n_reg["cess"] == 77_440
    assert n_reg["total_tax_liability"] == 2_013_440
    assert nexa["itr_form"]["recommended"] == "ITR-6"

    # Partnership Firm Sec 40(b) + Loss ceiling ₹3L
    firm = calculate_taxes({"country": "IN", "assessment_year": "2026-27", "taxpayer_profile": {"entity_type": "partnership_firm"}, "business_profession": {"entity_type": "partnership_firm", "book_profit": 2_000_000, "partner_remuneration": 1_000_000, "regular_business_net_profit": 2_000_000}})
    assert firm["selected_regime_result"]["total_tax_liability"] == 312_000
    assert firm["itr_form"]["recommended"] == "ITR-5"

    firm_loss = calculate_taxes({"country": "IN", "assessment_year": "2026-27", "taxpayer_profile": {"entity_type": "partnership_firm"}, "business_profession": {"entity_type": "partnership_firm", "book_profit": -100_000, "partner_remuneration": 500_000, "regular_business_net_profit": -100_000}})
    assert firm_loss["selected_regime_result"]["partner_remuneration_allowed"] == 300_000

    # Sec 44AB (₹5 Cr 98% digital vs ₹2 Cr 50% digital) & Sec 43B(h) addback
    d5 = calculate_taxes({"country": "IN", "business_profession": {"turnover": 50_000_000, "digital_receipts_pct": 98.0, "regular_business_net_profit": 4_000_000}})
    c2 = calculate_taxes({"country": "IN", "business_profession": {"turnover": 20_000_000, "digital_receipts_pct": 50.0, "regular_business_net_profit": 2_500_000}})
    assert d5["tax_audit_required_44ab"] is False
    assert c2["tax_audit_required_44ab"] is True

    msme = calculate_taxes({"country": "IN", "business_profession": {"regular_business_net_profit": 1_500_000, "msme_overdue_43bh": 500_000}})
    assert msme["new_regime"]["total_taxable_income"] == 2_000_000

    # All IN optimizer recommendations must have eligibility_conditions
    opt_in = optimize_taxes({"country": "IN", "assessment_year": "2026-27", "salary": {"gross_salary": 1_800_000, "basic_salary": 900_000}}, country="IN")
    assert len(opt_in["recommendations"]) >= 1
    assert all(bool(r.get("eligibility_conditions")) for r in opt_in["recommendations"])

    # Validation checks: reject negative gross_salary / turnover & invalid age, keep negative losses working
    for bad_payload in (
        {"country": "IN", "salary": {"gross_salary": -50_000}},
        {"country": "AU", "business_profession": {"turnover": -1_000}},
        {"country": "IN", "taxpayer_profile": {"age": -1}, "salary": {"gross_salary": 500_000}},
        {"country": "IN", "taxpayer_profile": {"age": 150}, "salary": {"gross_salary": 500_000}},
    ):
        raised = False
        try:
            calculate_taxes(bad_payload)
        except ValueError:
            raised = True
        assert raised, f"Expected ValueError for invalid payload {bad_payload}"

    # Negative capital gains (losses) & negative business profit MUST still work
    neg_loss = calculate_taxes({"country": "IN", "salary": {"gross_salary": 1_000_000}, "capital_gains": {"stcg_111a": -50_000}, "business_profession": {"regular_business_profit": -20_000}})
    assert neg_loss["new_regime"]["capital_gains_breakdown"]["unabsorbed_stcl_cf"] == 50_000


# ---------------------------------------------------------------------------
# 13. Iteration 2 Remediation Regression Tests (AU, US, IN)
# ---------------------------------------------------------------------------


def test_au_remediation_help_fractional_flat_keys_and_sapto_medicare():
    """Verify AU HELP fractional boundaries, flat root business/STCG keys, SAPTO guards/Rebate Income, and illness_separated ML."""
    # 1. HELP fractional-cent boundaries (no gap at x.50!)
    h24_gap = calculate_taxes({"country": "AU", "financial_year": "2024-25", "has_help_debt": True, "has_private_hospital_cover": True, "gross_salary": 54_434.5})
    assert h24_gap["selected_regime_result"]["help_repayment"] == 544.35

    h25_67k = calculate_taxes({"country": "AU", "financial_year": "2025-26", "has_help_debt": True, "has_private_hospital_cover": True, "gross_salary": 67_000.5})
    assert h25_67k["selected_regime_result"]["help_repayment"] == 0.08  # (67000.5 - 67000) * 0.15 = 0.075 -> 0.08

    h25_125k = calculate_taxes({"country": "AU", "financial_year": "2025-26", "has_help_debt": True, "has_private_hospital_cover": True, "gross_salary": 125_000.5})
    assert h25_125k["selected_regime_result"]["help_repayment"] == 8_700.09  # 8700 + 0.5 * 0.17 = 8700.085 -> 8700.09

    h25_179k = calculate_taxes({"country": "AU", "financial_year": "2025-26", "has_help_debt": True, "has_private_hospital_cover": True, "gross_salary": 179_285.5})
    assert h25_179k["selected_regime_result"]["help_repayment"] == 17_928.55  # 179285.5 * 0.10

    # 2. AU flat root business & STCG payloads
    flat_st = calculate_taxes({
        "country": "AU",
        "financial_year": "2025-26",
        "entity_type": "sole_trader",
        "abn_turnover": 160_000,
        "operating_expenses": 30_000,
        "instant_asset_write_off": 10_000,
        "au_stcg_gross": 5_000,
        "bank_interest": 2_000,
        "unfranked_dividends": 1_000,
        "other_income": 500,
        "self_education": 1_500,
        "other_deductions": 500,
        "psi_passed": True,
        "is_rideshare": True,
        "employee_ote": 50_000,
        "sg_paid": 5_000,
    })
    st_reg = flat_st["selected_regime_result"]
    assert st_reg["net_small_business_income"] == 120_000.0
    assert st_reg["assessable_income"] == 128_500.0
    assert st_reg["total_deductions"] == 2_000.0
    assert st_reg["sbito_offset"] == 1_000.0
    assert st_reg["gst_registration_required"] is True
    assert st_reg["sg_shortfall"] == 1_000.0

    flat_co = calculate_taxes({
        "country": "AU",
        "financial_year": "2025-26",
        "entity_type": "company",
        "trading_revenue": 500_000,
        "passive_interest_income": 50_000,
        "deductible_expenses": 150_000,
        "aggregated_turnover": 550_000,
        "is_nfp": False,
    })
    co_reg = flat_co["selected_regime_result"]
    assert co_reg["total_taxable_income"] == 400_000.0
    assert co_reg["total_tax_liability"] == 100_000.0  # 25% BRE

    # 3. SAPTO explicit False with age=68, cutoff_threshold, ti=0, Rebate Income shade-out, illness_separated ML/MLS
    sapto_off = calculate_taxes({"country": "AU", "age": 68, "sapto_eligible": False, "gross_salary": 35_000})
    assert sapto_off["selected_regime_result"]["sapto_offset"] == 0.0

    sapto_zero_ti = calculate_taxes({"country": "AU", "age": 68, "gross_salary": 0})
    assert sapto_zero_ti["selected_regime_result"]["sapto_offset"] == 0.0

    sapto_cutoff = calculate_taxes({"country": "AU", "age": 68, "gross_salary": 53_000})
    assert sapto_cutoff["selected_regime_result"]["sapto_offset"] == 0.0

    # Rebate Income = TI (40,000) + personal_super_contribution (15,000) = 55,000 >= 52,759 cutoff -> SAPTO = 0!
    sapto_rebate_inc = calculate_taxes({
        "country": "AU",
        "age": 68,
        "gross_salary": 55_000,
        "deductions": {"personal_super_contribution": 15_000},
    })
    assert sapto_rebate_inc["selected_regime_result"]["total_taxable_income"] == 40_000.0
    assert sapto_rebate_inc["selected_regime_result"]["sapto_offset"] == 0.0

    # illness_separated uses family Medicare Levy threshold (lower 47,238 non-SAPTO) and family MLS threshold (202,000)
    illness_ml = calculate_taxes({
        "country": "AU",
        "financial_year": "2025-26",
        "age": 40,
        "family_status": "illness_separated",
        "gross_salary": 110_000,
        "has_private_hospital_cover": False,
    })
    assert illness_ml["selected_regime_result"]["medicare_levy_surcharge"] == 0.0  # 110k <= 202k family MLS threshold
    illness_ml_low = calculate_taxes({
        "country": "AU",
        "financial_year": "2025-26",
        "age": 40,
        "family_status": "illness_separated",
        "gross_salary": 45_000,
    })
    assert illness_ml_low["selected_regime_result"]["medicare_levy"] == 0.0  # 45k <= 47,238 family ML threshold


def test_us_remediation_ccorp_qualdiv_cp2000_harvest_and_credits():
    """Verify US c_corp optimize/export, standalone qualified_dividends, Dana CP2000 savings, zero-income optimizer, and credits."""
    # 1. C-Corp schema parity: optimize_taxes + export_return_json
    ccorp_in = {
        "country": "US",
        "tax_year": "2026",
        "entity_type": "c_corp",
        "business_profession": {"entity_type": "c_corp", "gross_revenue": 500_000, "operating_expenses": 200_000},
    }
    ccorp_opt = optimize_taxes(ccorp_in, country="US")
    assert ccorp_opt["baseline_best_tax"] == 63_000.0
    assert ccorp_opt["max_potential_savings"] == 0.0
    ccorp_exp = export_return_json(ccorp_in, country="US")
    assert ccorp_exp["form_type"] == "Form 1120"
    assert ccorp_exp["summary"]["total_tax_liability"] == 63_000.0

    # 2. Standalone qualified_dividends (never subtracted without inclusion)
    qdiv = calculate_taxes({
        "country": "US",
        "tax_year": "2026",
        "salary": {"gross_salary": 80_000},
        "other_income": {"qualified_dividends": 10_000},
    })
    q_reg = qdiv["selected_regime_result"]
    assert q_reg["gross_total_income"] == 90_000.0
    assert q_reg["adjusted_gross_income"] == 90_000.0
    assert q_reg["normal_taxable_income"] == 63_900.0  # 80k - 16.1k std ded
    assert q_reg["special_rate_taxable_income"] == 10_000.0
    assert q_reg["special_rate_tax"] == 1_500.0

    # 3. Dana Patel CP2000 exact $1,370.48 savings
    us_personas = json.loads((ROOT_DIR / "tax_data" / "us" / "demo_personas.json").read_text(encoding="utf-8"))
    dana_p = next(p for p in us_personas["personas"] if p["id"] == "us_audit_cp2000_dana")
    dana_aud = audit_past_return(dana_p["audit_input"], country="US")
    assert dana_aud["cp2000_rebuttal"]["tax_savings_vs_initial_cp2000_usd"] == 1_370.48

    # 4. Zero-income US optimize_taxes -> $0 savings, no bogus harvesting
    us_zero_opt = optimize_taxes({"country": "US", "tax_year": "2026"}, country="US")
    assert us_zero_opt["max_potential_savings"] == 0.0
    assert us_zero_opt["recommendations"] == []

    # 5. AOTC MAGI phaseout & MFS disqualification
    aotc_full = calculate_taxes({"country": "US", "tax_year": "2025", "w2_wages": 70_000, "aotc_education_expenses": 4_000})
    assert aotc_full["selected_regime_result"]["aotc_credit"] == 2_500.0
    aotc_mid = calculate_taxes({"country": "US", "tax_year": "2025", "w2_wages": 85_000, "aotc_education_expenses": 4_000})
    assert aotc_mid["selected_regime_result"]["aotc_credit"] == 1_250.0
    aotc_over = calculate_taxes({"country": "US", "tax_year": "2025", "w2_wages": 95_000, "aotc_education_expenses": 4_000})
    assert aotc_over["selected_regime_result"]["aotc_credit"] == 0.0
    aotc_mfs = calculate_taxes({"country": "US", "tax_year": "2025", "filing_status": "mfs", "w2_wages": 50_000, "aotc_education_expenses": 4_000})
    assert aotc_mfs["selected_regime_result"]["aotc_credit"] == 0.0

    # 6. Saver's Credit § 25B(c) guards + root fallback
    sc_ok = calculate_taxes({"country": "US", "tax_year": "2025", "age": 25, "w2_wages": 22_000, "savers_credit_contribution": 1_000})
    assert sc_ok["selected_regime_result"]["savers_credit"] == 500.0
    for blocked in (
        {"country": "US", "tax_year": "2025", "age": 17, "w2_wages": 22_000, "savers_credit_contribution": 1_000},
        {"country": "US", "tax_year": "2025", "age": 20, "is_full_time_student": True, "w2_wages": 22_000, "savers_credit_contribution": 1_000},
        {"country": "US", "tax_year": "2025", "age": 20, "is_dependent": True, "w2_wages": 22_000, "savers_credit_contribution": 1_000},
    ):
        assert calculate_taxes(blocked)["selected_regime_result"]["savers_credit"] == 0.0

    # 7. Non-refundable credits must NOT offset NIIT/Add'l Medicare; ACTC earned income uses partnership K-1 net of half SE
    niit_guard = calculate_taxes({
        "country": "US",
        "tax_year": "2025",
        "w2_wages": 200_000,
        "other_income": {"savings_interest": 20_000},
        "qualifying_children_under_17": 1,
    })
    assert niit_guard["selected_regime_result"]["niit_tax"] == 760.0
    assert niit_guard["selected_regime_result"]["income_tax"] >= 760.0

    actc_part = calculate_taxes({
        "country": "US",
        "tax_year": "2025",
        "entity_type": "partnership",
        "business_profession": {"entity_type": "partnership", "regular_business_profit": 25_000},
        "qualifying_children_under_17": 2,
    })
    # Regular tax is 0 (25k - 1766.20 half SE - 15750 std - QBI), so CTC nonref=0 and ACTC uses earned income > $2,500
    assert actc_part["selected_regime_result"]["ctc_credit"] > 0.0


def test_in_remediation_firm_40b_44ab_optimizer_auditor_and_itr_json():
    """Verify IN Firm 40(b) interest sign fix, 44AB cash_payments_pct, business optimizer/auditor, and ITR-5/6 round-trip."""
    # 1. Firm Sec 40(b) 15%/18% disallowed interest consistency across Branch A & Branch B
    firm_a = calculate_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "book_profit": 2_000_000,
            "regular_business_net_profit": 2_000_000,
            "partner_remuneration": 1_000_000,
            "partner_interest": 300_000,
            "partner_interest_rate_pct": 15.0,  # 240k allowed, 60k disallowed -> +60k!
        },
    })
    firm_b = calculate_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "book_profit": 2_000_000,
            "regular_business_net_profit": 1_000_000,  # post-remuneration
            "partner_remuneration": 1_000_000,
            "partner_interest": 300_000,
            "partner_interest_rate_pct": 15.0,
        },
    })
    assert firm_a["selected_regime_result"]["total_taxable_income"] == 1_060_000
    assert firm_b["selected_regime_result"]["total_taxable_income"] == 1_060_000
    assert firm_a["selected_regime_result"]["total_tax_liability"] == firm_b["selected_regime_result"]["total_tax_liability"]

    # 2. Sec 44AB cash_payments_pct=10% with digital_receipts_pct=98% & omitted percentages
    high_cash_pay = calculate_taxes({"country": "IN", "business_profession": {"turnover": 50_000_000, "digital_receipts_pct": 98.0, "cash_payments_pct": 10.0, "regular_business_net_profit": 4_000_000}})
    assert high_cash_pay["tax_audit_required_44ab"] is True

    omitted_pcts = calculate_taxes({"country": "IN", "business_profession": {"turnover": 50_000_000, "regular_business_net_profit": 4_000_000}})
    assert omitted_pcts["tax_audit_required_44ab"] is True

    # 3. IN optimize_taxes on domestic_company, partnership_firm, llp (no crash, no individual tips, no double-counting)
    co_norm_opt = optimize_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "domestic_company",
        "corporate_regime": "normal",
        "business_profession": {"entity_type": "domestic_company", "corporate_regime": "normal", "regular_business_profit": 8_000_000, "turnover": 45_000_000},
    })
    assert co_norm_opt["salary_restructuring_tips"] == []
    assert co_norm_opt["what_if_scenarios"] == []
    assert co_norm_opt["max_potential_savings"] == (co_norm_opt["baseline"]["selected_regime_tax"] - co_norm_opt["baseline"]["lowest_tax"])
    assert not any(r["id"] in ("switch_to_optimal_regime", "max_out_80c", "ltcg_and_loss_harvesting") for r in co_norm_opt["recommendations"])

    for ent in ("partnership_firm", "llp"):
        f_opt = optimize_taxes({
            "country": "IN",
            "assessment_year": "2026-27",
            "entity_type": ent,
            "business_profession": {"entity_type": ent, "book_profit": 2_000_000, "regular_business_profit": 2_000_000, "partner_remuneration": 600_000},
        })
        assert f_opt["salary_restructuring_tips"] == []
        assert f_opt["max_potential_savings"] == sum(r["annual_tax_saved"] for r in f_opt["recommendations"])
        assert not any(r["id"] in ("switch_to_optimal_regime", "max_out_80c", "ltcg_and_loss_harvesting") for r in f_opt["recommendations"])

    # 4. IN audit_past_return on domestic_company (ITR-6) & partnership_firm (ITR-5)
    co_aud = audit_past_return({
        "country": "IN",
        "assessment_year": "2025-26",
        "filed_itr": {
            "itr_form": "ITR-6",
            "corporate_regime": "normal",
            "regular_business_profit": 8_000_000,
            "turnover": 45_000_000,
        },
        "actual_truth_or_ais": {
            "turnover": 45_000_000,
            "digital_receipts_pct": 98.0,
            "cash_payments_pct": 10.0,
            "form_3cd_filed": False,
        },
    })
    co_disc = {d["id"]: d for d in co_aud["discrepancies"]}
    assert "missing_44ab_tax_audit" in co_disc
    assert "suboptimal_regime_choice" in co_disc
    assert "115BAA" in co_disc["suboptimal_regime_choice"]["section"]
    assert "missed_80c" not in co_disc

    firm_aud = audit_past_return({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership",
        "filed_itr": {
            "itr_form": "ITR-5",
            "book_profit": 2_000_000,
            "regular_business_profit": 2_000_000,
            "partner_remuneration": 1_000_000,
        },
        "actual_truth_or_ais": {
            "partner_remuneration": 1_000_000,
            "tds_194t_deducted": 0.0,
        },
    })
    assert firm_aud["remediation"]["form_type"] == "ITR-5"
    assert any(d["id"] == "missing_194t_partner_tds" for d in firm_aud["discrepancies"])
    assert not any(d["id"] == "suboptimal_regime_choice" for d in firm_aud["discrepancies"])

    # 5. ITR-5 & ITR-6 export + parse round-trip + malformed nested node resilience
    exp_itr6 = export_itr_json({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "domestic_company",
        "corporate_regime": "115baa",
        "taxpayer_profile": {"name": "Nexa Cloud Tech Pvt Ltd", "pan": "AAACN9421K", "entity_type": "domestic_company"},
        "business_profession": {"entity_type": "domestic_company", "corporate_regime": "115baa", "regular_business_profit": 8_000_000, "turnover": 45_000_000, "form_10ic_filed": True},
    })
    assert exp_itr6["form_type"] == "ITR-6"
    assert exp_itr6["itr_json"]["ITR"]["ITR6"]["PersonalInfo"]["Status"] == "C"
    assert exp_itr6["itr_json"]["ITR"]["ITR6"]["Verification"]["Capacity"] == "D"
    rt_itr6 = parse_itr_or_ais_json(exp_itr6["itr_json"])
    assert rt_itr6["form_type"] == "ITR-6"
    assert rt_itr6["normalized_tax_payload"]["entity_type"] == "domestic_company"
    assert rt_itr6["normalized_tax_payload"]["business_profession"]["corporate_regime"] == "115baa"

    exp_itr5 = export_itr_json({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "taxpayer_profile": {"name": "Alpha Partners LLP", "pan": "AABFA1234K", "entity_type": "partnership_firm"},
        "business_profession": {"entity_type": "partnership_firm", "book_profit": 2_000_000, "regular_business_profit": 2_000_000, "partner_remuneration": 800_000},
    })
    assert exp_itr5["form_type"] == "ITR-5"
    assert exp_itr5["itr_json"]["ITR"]["ITR5"]["PersonalInfo"]["Status"] == "F"
    assert exp_itr5["itr_json"]["ITR"]["ITR5"]["Verification"]["Capacity"] == "P"
    rt_itr5 = parse_itr_or_ais_json(exp_itr5["itr_json"])
    assert rt_itr5["form_type"] == "ITR-5"
    assert rt_itr5["normalized_tax_payload"]["business_profession"]["partner_remuneration"] == 800_000

    # CBDT 4-digit AY, PartA_GEN1, OrgFirmInfo, OptOutNewTaxRegime, nested PartB-TI/TTI, and malformed nodes
    cbdt_weird = parse_itr_or_ais_json({
        "ITR": {
            "ITR5": {
                "PartA_GEN1": {
                    "AssessmentYear": "2025",
                    "OrgFirmInfo": {"OrgName": "Apex Firm", "PAN": "AABFA9999Z", "Status": "F"},
                    "FilingStatus": {"OptOutNewTaxRegime": "Y"},
                },
                "PartB-TI": {"ProfitsAndGainsFromBusinessOrProfession": {"NetProfit": 1_200_000}},
                "PartB-TTI": {"ComputationOfTaxLiability": {"TaxPayableOnTI": {"TotalTax": 374_400}}},
                "OthSrcNatureDesc": "not-a-list",
            }
        }
    })
    assert cbdt_weird["assessment_year"] == "2025-26"
    assert cbdt_weird["pan"] == "AABFA9999Z"
    assert cbdt_weird["filed_itr"]["tax_liability_filed"] == 374_400

    malformed_ais = parse_itr_or_ais_json({
        "formType": "AIS",
        "assesseeDetails": ["bad"],
        "partB": {"tdsTcsInformation": "not-a-list", "sftInformation": [123, "bad"]},
        "tisSummary": "bad",
    })
    assert malformed_ais["document_type"] == "ais_json"


# ---------------------------------------------------------------------------
# 14. Iteration 3 Remediation Regression Tests (ITR Round-Trips, Auditor, Residency)
# ---------------------------------------------------------------------------


def test_itr4_itr5_itr2_schedule_fa_cg_vda_hp_bp_round_trips():
    """Verify lossless ITR-4 44AD, ITR-5 40(b) interest, ITR-2 ScheduleFA/CG/VDA/HP, and ITR-3 ScheduleBP round-trips."""
    in_personas = json.loads((ROOT_DIR / "tax_data" / "in" / "demo_personas.json").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in in_personas["personas"]}

    # 1. ITR-4 Sec 44AD + 44ADA round-trip (Vikram Desai)
    vik_in = by_id["in_presumptive_44ad_vikram"]["tax_input"]
    vik_exp = export_itr_json(vik_in)
    assert vik_exp["form_type"] == "ITR-4"
    vik_rt = parse_itr_or_ais_json(vik_exp["itr_json"])
    assert vik_rt["filed_itr"]["reported_business_income"] == 1_380_000
    assert vik_rt["normalized_tax_payload"]["business_profession"]["sec_44ad_digital_turnover"] == 12_000_000
    assert vik_rt["normalized_tax_payload"]["business_profession"]["sec_44ad_cash_turnover"] == 2_000_000
    assert vik_rt["normalized_tax_payload"]["business_profession"]["sec_44ada_gross_receipts"] == 1_000_000
    vik_calc = calculate_taxes(vik_rt["normalized_tax_payload"])
    assert vik_calc["new_regime"]["total_taxable_income"] == 1_380_000
    assert vik_calc["new_regime"]["total_tax_liability"] == 90_480
    assert vik_calc["itr_form"]["recommended"] == "ITR-4"

    # 2. ITR-5 Sec 40(b) >12% partner interest round-trip (Branch A, Branch B, book_profit=None, & external net_business_income)
    firm_a_in = {
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "book_profit": 2_000_000,
            "regular_business_net_profit": 2_000_000,
            "partner_remuneration": 1_000_000,
            "partner_interest": 300_000,
            "partner_interest_rate_pct": 15.0,
        },
    }
    firm_b_in = {
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "book_profit": 2_000_000,
            "regular_business_net_profit": 1_000_000,
            "partner_remuneration": 1_000_000,
            "partner_interest": 300_000,
            "partner_interest_rate_pct": 15.0,
        },
    }
    for f_in in (firm_a_in, firm_b_in):
        f_rt = parse_itr_or_ais_json(export_itr_json(f_in)["itr_json"])
        f_calc = calculate_taxes(f_rt["normalized_tax_payload"])
        assert f_calc["selected_regime_result"]["total_taxable_income"] == 1_060_000

    firm_none_in = {
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "regular_business_profit": 1_000_000,
            "partner_remuneration": 800_000,
            "partner_interest": 300_000,
            "partner_interest_rate_pct": 15.0,
        },
    }
    fn_orig = calculate_taxes(firm_none_in)
    fn_rt = parse_itr_or_ais_json(export_itr_json(firm_none_in)["itr_json"])
    assert "book_profit" not in fn_rt["normalized_tax_payload"]["business_profession"]
    fn_calc = calculate_taxes(fn_rt["normalized_tax_payload"])
    assert fn_calc["selected_regime_result"]["total_taxable_income"] == fn_orig["selected_regime_result"]["total_taxable_income"]

    ext_itr5 = parse_itr_or_ais_json({
        "ITR": {
            "ITR5": {
                "Form_ITR5": {"FormName": "ITR-5", "AssessmentYear": "202627"},
                "OrgFirmInfo": {"OrgName": "Ext LLP", "PAN": "AABFE1234K", "Status": "F"},
                "ScheduleBP": {
                    "entity_type": "partnership_firm",
                    "book_profit": 2_000_000,
                    "net_business_income": 1_060_000,
                    "partner_remuneration": 1_000_000,
                    "partner_interest": 300_000,
                    "partner_interest_rate_pct": 15.0,
                },
            }
        }
    })
    assert calculate_taxes(ext_itr5["normalized_tax_payload"])["selected_regime_result"]["total_taxable_income"] == 1_060_000

    # 3. ITR-2 ScheduleFA round-trip + zero ROR foreign_income double-count
    aarav_in = by_id["aarav"]["tax_input"]
    aa_orig = calculate_taxes(aarav_in)
    aa_rt = parse_itr_or_ais_json(export_itr_json(aarav_in)["itr_json"])
    assert aa_rt["normalized_tax_payload"]["flags"]["has_foreign_assets"] is True
    assert aa_rt["normalized_tax_payload"]["flags"]["foreign_income"] == 20_000
    assert aa_rt["normalized_tax_payload"]["taxes_paid"]["foreign_tax_credit_67"] == 5_000
    aa_calc = calculate_taxes(aa_rt["normalized_tax_payload"])
    assert aa_calc["new_regime"]["total_taxable_income"] == aa_orig["new_regime"]["total_taxable_income"]
    assert aa_calc["new_regime"]["total_tax_liability"] == aa_orig["new_regime"]["total_tax_liability"]
    assert aa_calc["new_regime"]["refund_due"] == aa_orig["new_regime"]["refund_due"]
    assert aa_calc["new_regime"]["foreign_tax_credit"] == 5_000
    assert aa_calc["itr_form"]["recommended"] == "ITR-2"

    # External ITR-2 JSON with ScheduleFA and no ScheduleOS must not double-count ROR foreign income
    ext_fa_rt = parse_itr_or_ais_json({
        "ITR": {
            "ITR2": {
                "Form_ITR2": {"FormName": "ITR-2", "AssessmentYear": "202627"},
                "PersonalInfo": {"AssesseeName": {"FirstName": "Neha"}, "PAN": "ABCDE1234F", "ResidentialStatus": "ROR"},
                "ScheduleFA": {"ForeignAssetsDeclared": True, "ForeignIncomeINR": 20_000, "Form67FTCClaimedINR": 5_000},
                "PartB-TI": {"Salaries": 1_000_000, "IncFromOS": 50_000},
                "PartB-TTI": {"ReliefUs90_90A": 5_000},
            }
        }
    })
    assert ext_fa_rt["normalized_tax_payload"]["other_sources"]["other_income"] == 30_000
    assert ext_fa_rt["normalized_tax_payload"]["flags"]["foreign_income"] == 20_000

    # 4. ITR-2 / ITR-3 ScheduleCG (Real Estate 112, 50AA, 112 other), ScheduleVDA, ScheduleHP, ScheduleBP
    for payload in (
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_075_000},
            "capital_gains": {
                "real_estate_ltcg": {
                    "sale_price": 7_800_000,
                    "purchase_cost": 5_000_000,
                    "purchase_fy": "2015-16",
                    "acquired_before_23_jul_2024": True,
                    "sold_on_or_after_23_jul_2024": True,
                },
                "vda_crypto_gains": 200_000,
                "vda_crypto_losses": 150_000,
                "debt_mf_50aa": 100_000,
                "ltcg_112_other": 80_000,
            },
        },
        {
            "assessment_year": "2026-27",
            "taxpayer_profile": {"preferred_regime": "old"},
            "salary": {"gross_salary": 2_000_000},
            "house_property": {
                "property_type": "let_out",
                "annual_rent_received": 300_000,
                "municipal_taxes_paid": 20_000,
                "let_out_interest": 500_000,
                "property_count": 2,
            },
        },
        {
            "assessment_year": "2026-27",
            "taxpayer_profile": {"preferred_regime": "old"},
            "salary": {"gross_salary": 2_000_000},
            "house_property": {
                "property_type": "self_occupied",
                "self_occupied_interest": 180_000,
                "property_count": 2,
            },
        },
        {
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 1_500_000},
            "business_profession": {
                "regular_business_profit": -40_000,
                "has_intraday_or_fno": True,
                "is_partner_in_firm": True,
                "msme_overdue_43bh": 100_000,
            },
        },
    ):
        orig = calculate_taxes(payload)
        rt = parse_itr_or_ais_json(export_itr_json(payload)["itr_json"])
        calc_rt = calculate_taxes(rt["normalized_tax_payload"])
        reg = orig["selected_regime_result"]["regime"]
        assert calc_rt[f"{reg}_regime"]["total_taxable_income"] == orig[f"{reg}_regime"]["total_taxable_income"]
        assert calc_rt[f"{reg}_regime"]["total_tax_liability"] == orig[f"{reg}_regime"]["total_tax_liability"]
        assert calc_rt["itr_form"]["recommended"] == orig["itr_form"]["recommended"]


def test_json_shadowing_root_nondict_auditor_raw_itr_and_194t():
    """Verify truthy non-dict shadowing, root non-dict ValueError, auditor raw_itr_json wiring, and Sec 194T interest."""
    # 1. Truthy non-dict shadowing in ITR and AIS
    shadow = parse_itr_or_ais_json({
        "ITR": {
            "ITR2": {
                "Form_ITR2": "not-a-dict",
                "PersonalInfo": ["bad"],
                "FilingStatus": "invalid",
                "PartA_GEN1": {
                    "Form_ITR2": {"FormName": "ITR-2", "AssessmentYear": "2025"},
                    "PersonalInfo": {"AssesseeName": {"FirstName": "Maya", "SurNameOrOrgName": "Rao"}, "PAN": "ABCDE1234F"},
                    "FilingStatus": {"NewTaxRegime": "Y"},
                },
                "PartB-TI": "bad-string",
                "PartB_TI": {"Salaries": 1_500_000, "IncFromOS": 25_000},
                "PartB-TTI": [999],
                "PartB_TTI": {"ComputationOfTaxLiability": {"GrossTaxLiabilityRounded": 150_000}},
            }
        }
    })
    assert shadow["assessment_year"] == "2025-26"
    assert shadow["pan"] == "ABCDE1234F"
    assert shadow["filed_itr"]["regime_chosen"] == "new"
    assert shadow["filed_itr"]["reported_gross_salary"] == 1_500_000
    assert shadow["filed_itr"]["tax_liability_filed"] == 150_000

    shadow_ais = parse_itr_or_ais_json({
        "formType": "AIS",
        "assesseeDetails": "not-a-dict",
        "taxpayerInfo": {"pan": "BKRPS4821K", "name": "Riya"},
        "partB": "not-a-dict",
        "aisData": {"tdsTcsInformation": "bad", "sftInformation": "bad"},
        "tdsEntries": [{"infoCode": "192", "amountPaidOrCredited": 1_200_000, "taxDeposited": 50_000}],
    })
    assert shadow_ais["pan"] == "BKRPS4821K"
    assert shadow_ais["extracted_summary"]["gross_salary"] == 1_200_000

    # 2. Root non-dict JSON raises ValueError (not TypeError), while None / "null" return unknown
    for bad_root in ("[1, 2, 3]", "42", [1, 2, 3], 42):
        raised_val = False
        try:
            parse_itr_or_ais_json(bad_root)
        except ValueError:
            raised_val = True
        assert raised_val, f"Expected ValueError for root {bad_root!r}"
    assert parse_itr_or_ais_json(None)["document_type"] == "unknown"
    assert parse_itr_or_ais_json("null")["document_type"] == "unknown"

    # 3. auditor.py raw_itr_json wiring (Rohan ITR-1 New Regime & Vikram ITR-4)
    in_personas = json.loads((ROOT_DIR / "tax_data" / "in" / "demo_personas.json").read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in in_personas["personas"]}

    rohan_raw = (ROOT_DIR / "tax_data" / "in" / "sample_documents" / "rohan_past_itr_ay2025_26.json").read_text(encoding="utf-8")
    rohan_aud = audit_past_return({
        "raw_itr_json": rohan_raw,
        "actual_truth_or_ais": by_id["rohan"]["audit_input"]["actual_truth_or_ais"],
    })
    assert rohan_aud["financial_impact"]["regime_as_filed"] == "new"
    assert rohan_aud["financial_impact"]["tax_as_filed"] == 344_340
    assert rohan_aud["financial_impact"]["correct_optimal_tax"] == 281_300
    assert rohan_aud["financial_impact"]["overpaid_refund_recoverable"] == 67_240
    assert rohan_aud["remediation"]["form_type"] == "ITR-1"

    vik_itr = export_itr_json(by_id["in_presumptive_44ad_vikram"]["tax_input"])["itr_json"]
    vik_aud = audit_past_return({
        "raw_itr_json": vik_itr,
        "actual_truth_or_ais": by_id["in_presumptive_44ad_vikram"]["audit_input"]["actual_truth_or_ais"],
    })
    assert vik_aud["status"] == "healthy"
    assert vik_aud["remediation"]["form_type"] == "ITR-4"
    assert vik_aud["financial_impact"]["tax_as_filed"] == 90_480
    assert not any(d["id"] == "omitted_ais_business_receipts" for d in vik_aud["discrepancies"])

    # 4. Sec 194T with partner_remuneration=0 and partner_interest=25,000
    firm_194t = audit_past_return({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "filed_itr": {
            "itr_form": "ITR-5",
            "book_profit": 1_000_000,
            "regular_business_profit": 1_000_000,
            "partner_remuneration": 0,
            "partner_interest": 25_000,
        },
        "actual_truth_or_ais": {"partner_remuneration": 0, "partner_interest": 25_000, "tds_194t_deducted": 0.0},
    })
    d194t = next(d for d in firm_194t["discrepancies"] if d["id"] == "missing_194t_partner_tds")
    assert d194t["tax_impact"] == 2_500


def test_residency_boundaries_across_au_us_and_in():
    """Verify exact statutory residency boundaries, aliases, and nested dicts across AU, US, and IN."""
    # AU boundaries (ITAA 1936 s 6(1))
    assert check_residential_status({"days_in_au": 182}, country="AU")["status"] == "FOREIGN_RESIDENT"
    assert check_residential_status({"days_in_au": 183}, country="AU")["status"] == "RESIDENT"
    assert check_residential_status({"days_in_au": 190, "permanent_place_of_abode_abroad": True}, country="AU")["status"] == "FOREIGN_RESIDENT"
    assert check_residential_status({"days_in_au": 10, "domicile_in_au": True}, country="AU")["status"] == "RESIDENT"
    assert check_residential_status({"days_in_au": 0, "commonwealth_super_member": True}, country="AU")["status"] == "RESIDENT"
    assert check_residential_status({"is_temporary_resident": True}, country="AU")["status"] == "TEMPORARY_RESIDENT"
    assert check_residential_status({"is_whm": True}, country="AU")["status"] == "WORKING_HOLIDAY_MAKER"
    assert check_residential_status({"visa_subclass": 417}, country="AU")["status"] == "WORKING_HOLIDAY_MAKER"
    au_nested = check_residential_status({"country": "AU", "residency": {"days_in_australia": 50}}, country="AU")
    assert au_nested["status"] == "FOREIGN_RESIDENT"
    assert au_nested["days_in_australia"] == 50

    # US boundaries (IRC § 7701(b) SPT, exact Fraction 183, Closer Connection Form 8840, Citizen)
    us_30 = check_residential_status({"days_current_year": 30, "days_prev_year_1": 365, "days_prev_year_2": 365}, country="US")
    assert us_30["status"] == "NONRESIDENT_ALIEN"
    assert "< 31" in us_30["rule_triggered"]
    assert check_residential_status({"days_current_year": 31, "days_prev_year_1": 365, "days_prev_year_2": 365}, country="US")["status"] == "RESIDENT_ALIEN"
    assert check_residential_status({"days_current_year": 118, "days_prev_year_1": 193, "days_prev_year_2": 4}, country="US")["status"] == "RESIDENT_ALIEN"
    assert check_residential_status({"days_current_year": 182.99}, country="US")["status"] == "NONRESIDENT_ALIEN"
    assert check_residential_status({"days_current_year": 140, "days_prev_year_1": 120, "days_prev_year_2": 60, "closer_connection_exception": True}, country="US")["status"] == "NONRESIDENT_ALIEN"
    assert check_residential_status({"is_us_citizen": True, "days_current_year": 0}, country="US")["status"] == "RESIDENT_ALIEN"
    assert check_residential_status({"residency": {"days_in_us": 140, "days_prev_year_1": 150, "days_prev_year_2": 120}}, country="US")["status"] == "RESIDENT_ALIEN"

    # IN adapter aliases & nested residency
    in_rnor = check_residential_status({
        "residency": {
            "days_in_india_current_fy": 150,
            "days_in_india_prev_4_fys": 400,
            "visiting_india": True,
            "indian_income": 2_000_000,
        }
    }, country="IN")
    assert in_rnor["status"] == "RNOR"
    in_nri = check_residential_status({
        "taxpayer_profile": {
            "days_in_india_current_fy": 150,
            "days_in_india_prev_4_fys": 400,
            "indian_citizen_or_pio": True,
            "left_india_for_employment": True,
        }
    }, country="IN")
    assert in_nri["status"] == "NRI"


# ---------------------------------------------------------------------------
# 15. Iteration 4 Remediation Regression Tests (IN ITR/Auditor & AU/US Auditors)
# ---------------------------------------------------------------------------


def test_in_iter4_itr_json_and_auditor_round_trips():
    """Verify IN ITR-5/ITR-3 raw_itr_json audit, ITR-2 ScheduleCG loss setoff, ITR-1/4 family_pension & 80D parents, external ITR-5 net_business_income, and ITR-4 declared profit > floor."""
    # 1. Bug 1: ITR-5 raw_itr_json audit (firm_a pre-remuneration & firm_b post-remuneration) -> zero false math_computation_mismatch
    firm_a_in = {
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "book_profit": 2_000_000,
            "regular_business_net_profit": 2_000_000,
            "partner_remuneration": 1_000_000,
            "partner_interest": 300_000,
            "partner_interest_rate_pct": 15.0,
        },
    }
    firm_b_in = {
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "book_profit": 2_000_000,
            "regular_business_net_profit": 1_000_000,
            "partner_remuneration": 1_000_000,
            "partner_interest": 300_000,
            "partner_interest_rate_pct": 15.0,
        },
    }
    for f_in in (firm_a_in, firm_b_in):
        aud_firm = audit_past_return({"raw_itr_json": export_itr_json(f_in)["itr_json"]})
        assert aud_firm["discrepancies"] == []
        assert aud_firm["financial_impact"]["tax_as_filed"] == 330_720
        assert aud_firm["financial_impact"]["correct_optimal_tax"] == 330_720
        assert aud_firm["status"] == "healthy"

    # 2. Bug 2: ITR-2 ScheduleCG round-trip with ltcl_setoff_or_bf & stcl_setoff_or_bf
    cg_in = {
        "country": "IN",
        "assessment_year": "2025-26",
        "salary": {"gross_salary": 1_000_000},
        "capital_gains": {
            "ltcg_112a": 400_000,
            "ltcl_setoff_or_bf": 100_000,
            "stcg_111a_pre_23_jul_2024": 100_000,
            "stcg_111a_post_23_jul_2024": 100_000,
            "stcl_setoff_or_bf": 50_000,
        },
    }
    cg_orig = calculate_taxes(cg_in)
    cg_rt = parse_itr_or_ais_json(export_itr_json(cg_in)["itr_json"])
    assert cg_rt["filed_itr"]["reported_capital_gains"] == 600_000
    cg_calc = calculate_taxes(cg_rt["normalized_tax_payload"])
    assert cg_calc["new_regime"]["capital_gains_breakdown"]["ltcg_112a_taxable"] == cg_orig["new_regime"]["capital_gains_breakdown"]["ltcg_112a_taxable"]
    assert cg_calc["new_regime"]["capital_gains_breakdown"]["stcg_111a_taxable"] == cg_orig["new_regime"]["capital_gains_breakdown"]["stcg_111a_taxable"]
    assert cg_calc["new_regime"]["total_taxable_income"] == cg_orig["new_regime"]["total_taxable_income"]
    assert cg_calc["new_regime"]["total_tax_liability"] == cg_orig["new_regime"]["total_tax_liability"]

    # 3. Bug 3: ITR-1 & ITR-4 family_pension round-trip (New & Old Regimes) without double-count
    for regime in ("new", "old"):
        for base in (
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "taxpayer_profile": {"preferred_regime": regime},
                "salary": {"gross_salary": 800_000},
                "other_sources": {"savings_interest": 10_000, "family_pension": 90_000, "other_income": 5_000},
            },
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "taxpayer_profile": {"preferred_regime": regime},
                "business_profession": {"sec_44ada_gross_receipts": 1_000_000},
                "other_sources": {"savings_interest": 10_000, "family_pension": 90_000, "other_income": 5_000},
            },
        ):
            orig = calculate_taxes(base)
            rt = parse_itr_or_ais_json(export_itr_json(base)["itr_json"])
            assert rt["normalized_tax_payload"]["other_sources"]["family_pension"] == 90_000
            assert rt["normalized_tax_payload"]["other_sources"]["other_income"] == 5_000
            rt_calc = calculate_taxes(rt["normalized_tax_payload"])
            assert rt_calc[f"{regime}_regime"]["total_taxable_income"] == orig[f"{regime}_regime"]["total_taxable_income"]
            assert rt_calc[f"{regime}_regime"]["total_tax_liability"] == orig[f"{regime}_regime"]["total_tax_liability"]

    # 4. Bug 4: ITR-1 & ITR-4 Old Regime 80D parents + senior + age round-trip & audit
    for d80_in in (
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "taxpayer_profile": {"preferred_regime": "old", "age": 35},
            "salary": {"gross_salary": 1_200_000},
            "deductions": {"sec_80d_self": 25_000, "sec_80d_parents": 50_000, "parents_senior": True},
        },
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "taxpayer_profile": {"preferred_regime": "old", "age": 65},
            "business_profession": {"sec_44ada_gross_receipts": 2_000_000},
            "deductions": {"sec_80d_self": 45_000, "sec_80d_parents": 50_000, "parents_senior": True},
        },
    ):
        orig = calculate_taxes(d80_in)
        exp = export_itr_json(d80_in)["itr_json"]
        rt = parse_itr_or_ais_json(exp)
        assert rt["normalized_tax_payload"]["deductions"]["sec_80d_self"] == d80_in["deductions"]["sec_80d_self"]
        assert rt["normalized_tax_payload"]["deductions"]["sec_80d_parents"] == 50_000
        assert rt["normalized_tax_payload"]["deductions"]["parents_senior"] is True
        assert rt["normalized_tax_payload"]["taxpayer_profile"]["age"] == d80_in["taxpayer_profile"]["age"]
        rt_calc = calculate_taxes(rt["normalized_tax_payload"])
        assert rt_calc["old_regime"]["chapter_via_deductions"] == orig["old_regime"]["chapter_via_deductions"]
        aud_80d = audit_past_return({"raw_itr_json": exp})
        assert not any(d["id"] in ("math_computation_mismatch", "missed_80d_parents") for d in aud_80d["discrepancies"])

    # 5. Bug 5: External ITR-5 net_business_income only (with & without book_profit)
    ext_with_bp = {
        "ITR": {
            "ITR5": {
                "Form_ITR5": {"FormName": "ITR-5", "AssessmentYear": "202627"},
                "OrgFirmInfo": {"OrgName": "Ext LLP", "PAN": "AABFE1234K", "Status": "F"},
                "ScheduleBP": {
                    "entity_type": "partnership_firm",
                    "book_profit": 2_000_000,
                    "net_business_income": 680_000,
                    "partner_remuneration": 1_600_000,
                    "partner_interest": 300_000,
                    "partner_interest_rate_pct": 15.0,
                },
            }
        }
    }
    assert calculate_taxes(parse_itr_or_ais_json(ext_with_bp)["normalized_tax_payload"])["selected_regime_result"]["total_taxable_income"] == 680_000

    for net_inc, exp_tax in ((360_000, 112_320), (1_060_000, 330_720)):
        ext_no_bp = {
            "ITR": {
                "ITR5": {
                    "Form_ITR5": {"FormName": "ITR-5", "AssessmentYear": "202627"},
                    "OrgFirmInfo": {"OrgName": "Ext LLP", "PAN": "AABFE1234K", "Status": "F"},
                    "ScheduleBP": {
                        "entity_type": "partnership_firm",
                        "net_business_income": net_inc,
                        "partner_remuneration": 1_000_000,
                        "partner_interest": 300_000,
                        "partner_interest_rate_pct": 15.0,
                    },
                    "PartB-TTI": {"GrossTaxLiability": exp_tax},
                }
            }
        }
        rt_no_bp = parse_itr_or_ais_json(ext_no_bp)
        assert calculate_taxes(rt_no_bp["normalized_tax_payload"])["selected_regime_result"]["total_taxable_income"] == net_inc
        aud_no_bp = audit_past_return({"raw_itr_json": ext_no_bp})
        assert aud_no_bp["discrepancies"] == []

    # 6. auditor.py:545-558 ITR-4 declared profit > presumptive floor stays ITR-4
    itr4_above = {
        "country": "IN",
        "assessment_year": "2026-27",
        "business_profession": {"sec_44ad_digital_turnover": 10_000_000, "sec_44ad_declared_profit": 1_000_000},
    }
    itr4_aud = audit_past_return({"raw_itr_json": export_itr_json(itr4_above)["itr_json"]})
    assert itr4_aud["remediation"]["form_type"] == "ITR-4"
    assert itr4_aud["status"] == "healthy"


def test_au_iter4_auditor_branches_and_entity_propagation():
    """Verify AU auditor franked dividend cash, CGT omission, ais_capital_gains=0.0 guard, MLS mismatch, car cap deduplication, rideshare/NFP GST, and sole_trader/company propagation."""
    # Non-regression check on Maya Chen ($4,550.78)
    au_personas = json.loads((ROOT_DIR / "tax_data" / "au" / "demo_personas.json").read_text(encoding="utf-8"))
    maya_p = next(p for p in au_personas["personas"] if p["id"] == "au_individual_maya")
    maya_aud = audit_past_return(maya_p["audit_input"], country="AU")
    assert maya_aud["financial_impact"]["overpaid_refund_recoverable"] == 4_550.78

    # 1. Omitted franked dividend cash + bank interest
    au_fr = audit_past_return({
        "country": "AU",
        "financial_year": "2025-26",
        "lodged_return": {"reported_salary": 100_000, "has_private_hospital_cover": True},
        "ato_prefill_and_records": {
            "stp_salary": 100_000,
            "franked_dividend_cash": 7_000,
            "franking_credits": 3_000,
            "ato_prefill_interest": 2_000,
        },
    })
    assert any(d["id"] == "au_omitted_franked_dividends" for d in au_fr["discrepancies"])
    assert au_fr["financial_impact"]["underreported_income_total"] == 9_000.0
    int_div_row = next(r for r in au_fr["reconciliation_matrix"] if "Interest & Dividends" in r["head"])
    assert int_div_row["status"] == "omitted_in_itr"

    # 2. Omitted CGT & ais_capital_gains=0.0 non-false-positive
    au_cgt_omitted = audit_past_return({
        "country": "AU",
        "lodged_return": {"reported_salary": 100_000, "reported_capital_gains_net": 0, "has_private_hospital_cover": True},
        "ato_prefill_and_records": {"gross_ltcg_held_12m": 20_000},
    })
    assert any(d["id"] == "au_omitted_capital_gains" for d in au_cgt_omitted["discrepancies"])
    assert au_cgt_omitted["financial_impact"]["underreported_income_total"] == 10_000.0
    assert au_cgt_omitted["financial_impact"]["additional_tax_due"] > 0.0
    assert any("Capital Gains" in r["head"] and r["status"] == "omitted_in_itr" for r in au_cgt_omitted["reconciliation_matrix"])

    au_cgt_zero_default = audit_past_return({
        "country": "AU",
        "lodged_return": {"reported_salary": 100_000, "reported_capital_gains_net": 8_000, "has_private_hospital_cover": True},
        "ato_prefill_and_records": {"ais_capital_gains": 0.0},
    })
    assert not any(d["id"] == "au_missed_cgt_50pct_discount" for d in au_cgt_zero_default["discrepancies"])

    # 3. Missing MLS / private hospital cover mismatch
    au_mls = audit_past_return({
        "country": "AU",
        "financial_year": "2025-26",
        "lodged_return": {"reported_salary": 130_000, "has_private_hospital_cover": True},
        "ato_prefill_and_records": {"has_private_hospital_cover": False},
    })
    mls_disc = next(d for d in au_mls["discrepancies"] if d["id"] == "au_missing_mls_no_cover")
    assert mls_disc["tax_impact"] == 1_625.0
    assert au_mls["financial_impact"]["additional_tax_due"] == 1_625.0
    assert au_mls["notice_risk"] == "high"

    # 4. Car > 5,000 km cap & no double penalty (with and without eligible_car_km)
    for rec in ({}, {"eligible_car_km": 7_000}):
        au_car = audit_past_return({
            "country": "AU",
            "lodged_return": {
                "reported_salary": 100_000,
                "car_km_claimed": 7_000,
                "claimed_deductions": 6_160,
                "has_private_hospital_cover": True,
            },
            "ato_prefill_and_records": rec,
        })
        assert [d["id"] for d in au_car["discrepancies"]] == ["au_car_5000km_cap_breach"]
        assert au_car["financial_impact"]["additional_tax_due"] == 563.20

    # 5. Rideshare $0 GST, NFP $150k GST, and Sole Trader / Company propagation
    au_ride = audit_past_return({
        "country": "AU",
        "entity_type": "sole_trader",
        "lodged_return": {"abn_turnover": 30_000, "gst_registered": False, "is_rideshare": True},
        "ato_prefill_and_records": {"abn_turnover": 30_000, "gst_registered": False, "is_rideshare": True},
    })
    assert au_ride["filed_summary"]["entity_type"] == "sole_trader"
    assert any(d["id"] == "au_unregistered_gst_threshold" for d in au_ride["discrepancies"])
    assert au_ride["financial_impact"]["additional_tax_due"] > 0.0

    au_nfp_ok = audit_past_return({
        "country": "AU",
        "entity_type": "sole_trader",
        "lodged_return": {"abn_turnover": 120_000, "gst_registered": False, "is_nfp": True},
        "ato_prefill_and_records": {"abn_turnover": 120_000, "gst_registered": False, "is_nfp": True},
    })
    assert not any(d["id"] == "au_unregistered_gst_threshold" for d in au_nfp_ok["discrepancies"])

    au_co = audit_past_return({
        "country": "AU",
        "entity_type": "company",
        "lodged_return": {"trading_revenue": 500_000, "deductible_expenses": 300_000},
        "ato_prefill_and_records": {"div7a_loan_balance": 100_000, "div7a_interest_paid": 0},
    })
    assert au_co["filed_summary"]["entity_type"] == "company"
    assert au_co["filed_summary"]["total_tax_liability"] == 50_000.0
    assert any(d["id"] == "au_div7a_uncomplying_loan" for d in au_co["discrepancies"])
    assert au_co["financial_impact"]["additional_tax_due"] == 30_000.0


def test_us_iter4_auditor_branches_entities_and_remediation():
    """Verify US auditor 1099-B omission, SALT cap overclaim, S-Corp $0/low W-2, Partnership 1065 § 707(c), C-Corp 1120, and non-refund remediation."""
    # Non-regression check on Dana Patel ($1,370.48)
    us_personas = json.loads((ROOT_DIR / "tax_data" / "us" / "demo_personas.json").read_text(encoding="utf-8"))
    dana_p = next(p for p in us_personas["personas"] if p["id"] == "us_audit_cp2000_dana")
    dana_aud = audit_past_return(dana_p["audit_input"], country="US")
    assert dana_aud["cp2000_rebuttal"]["tax_savings_vs_initial_cp2000_usd"] == 1_370.48

    # 1. Omitted 1099-B capital gains (no bogus Schedule C steps)
    us_1099b = audit_past_return({
        "country": "US",
        "tax_year": "2025",
        "filed_return": {"reported_w2_wages": 80_000, "reported_capital_gains": 0},
        "irs_transcript_and_records": {"cg_1099_b": 20_000},
    })
    assert any(d["id"] == "us_omitted_1099_b" for d in us_1099b["discrepancies"])
    assert us_1099b["financial_impact"]["underreported_income_total"] == 20_000.0
    assert us_1099b["financial_impact"]["additional_tax_due"] == 3_000.0
    assert us_1099b["remediation"]["can_claim_refund"] is False
    assert "Schedule C" not in " ".join(us_1099b["remediation"]["steps"])
    assert any("1099-B" in r["head"] and r["status"] == "omitted_in_itr" for r in us_1099b["reconciliation_matrix"])

    # 2. SALT cap overclaim -> additional_tax_due > 0 and can_claim_refund is False
    us_salt = audit_past_return({
        "country": "US",
        "tax_year": "2026",
        "filing_status": "mfs",
        "filed_return": {
            "reported_w2_wages": 120_000,
            "claimed_deductions": {"salt_paid": 25_000, "us_itemized_deductions": 35_000},
        },
        "irs_transcript_and_records": {"w2_wages": 120_000},
    })
    assert any(d["id"] == "us_salt_cap_exceeded" for d in us_salt["discrepancies"])
    assert us_salt["financial_impact"]["additional_tax_due"] == 1_056.0
    assert us_salt["remediation"]["can_claim_refund"] is False

    # 3. S-Corp $0 & low Officer W-2 -> entity_type == s_corp, notice_risk == high, can_claim_refund is False
    for w2_amt, exp_id in ((0, "us_dif_scorp_zero_w2"), (5_000, "us_dif_scorp_low_w2")):
        us_sc = audit_past_return({
            "country": "US",
            "tax_year": "2025",
            "entity_type": "S-Corp",
            "filed_return": {"k1_ordinary_income": 200_000, "officer_w2_salary": w2_amt},
            "irs_transcript_and_records": {},
        })
        assert us_sc["filed_summary"]["entity_type"] == "s_corp"
        assert any(d["id"] == exp_id for d in us_sc["discrepancies"])
        assert us_sc["notice_risk"] == "high"
        assert us_sc["financial_impact"]["additional_tax_due"] > 0.0
        assert us_sc["remediation"]["can_claim_refund"] is False

    # 4. Partnership 1065 § 707(c) & C-Corp 1120
    us_part = audit_past_return({
        "country": "US",
        "tax_year": "2025",
        "entity_type": "1065",
        "filed_return": {"k1_ordinary_income": 150_000, "guaranteed_payments_707c": 0},
        "irs_transcript_and_records": {"k1_ordinary_income": 150_000, "guaranteed_payments_707c": 40_000},
    })
    assert us_part["filed_summary"]["entity_type"] == "partnership"
    assert any(d["id"] == "us_partnership_omitted_707c" for d in us_part["discrepancies"])
    assert us_part["financial_impact"]["additional_tax_due"] > 0.0
    assert us_part["remediation"]["can_claim_refund"] is False

    us_cc = audit_past_return({
        "country": "US",
        "tax_year": "2026",
        "entity_type": "c_corp",
        "filed_return": {"gross_revenue": 500_000, "operating_expenses": 300_000, "meals_expense": 10_000, "meals_deducted_100pct": True},
        "irs_transcript_and_records": {"gross_revenue": 550_000},
    })
    assert us_cc["filed_summary"]["entity_type"] == "c_corp"
    assert any(d["id"] == "us_ccorp_omitted_revenue" for d in us_cc["discrepancies"])
    assert any(d["id"] == "us_ccorp_meals_274n_overclaim" for d in us_cc["discrepancies"])
    assert us_cc["notice_risk"] == "high"
    assert us_cc["remediation"]["can_claim_refund"] is False

    # 5. DIF hobby loss & 100% vehicle -> non-refund; pure unclaimed withholding -> can_claim_refund is True
    us_dif = audit_past_return({
        "country": "US",
        "tax_year": "2025",
        "filed_return": {"reported_w2_wages": 70_000, "consecutive_loss_years": 3, "vehicle_business_use_pct": 100},
        "irs_transcript_and_records": {"w2_wages": 70_000},
    })
    assert any(d["id"] == "us_dif_hobby_loss_183" for d in us_dif["discrepancies"])
    assert any(d["id"] == "us_dif_100pct_vehicle" for d in us_dif["discrepancies"])
    assert us_dif["notice_risk"] == "high"
    assert us_dif["remediation"]["can_claim_refund"] is False

    us_ref = audit_past_return({
        "country": "US",
        "tax_year": "2025",
        "filed_return": {"reported_w2_wages": 70_000, "tax_paid_withheld": 8_000},
        "irs_transcript_and_records": {"w2_wages": 70_000, "federal_withheld": 10_000},
    })
    assert us_ref["financial_impact"]["overpaid_refund_recoverable"] == 2_000.0
    assert us_ref["remediation"]["can_claim_refund"] is True


# ---------------------------------------------------------------------------
# 16. Iteration 5 Remediation Regression Tests (raw_itr_json Audit, ITR-5 Loss, AU MLS Overpay, US SALT AGI)
# ---------------------------------------------------------------------------


def test_iter5_remediation_raw_itr_roundtrip_itr5_loss_au_mls_and_us_salt():
    """Verify full raw_itr_json audit propagation & FTC, negative ITR-5 inferred book_profit, AU overpaid MLS, and US SALT actual-AGI phaseout."""
    # 1a. ITR-2 with capital loss setoff + pre/post Jul-23 split -> zero false math_computation_mismatch
    cg_in = {
        "country": "IN",
        "assessment_year": "2025-26",
        "salary": {"gross_salary": 1_000_000},
        "capital_gains": {
            "ltcg_112a": 400_000,
            "ltcl_setoff_or_bf": 100_000,
            "stcg_111a_pre_23_jul_2024": 100_000,
            "stcg_111a_post_23_jul_2024": 100_000,
            "stcl_setoff_or_bf": 50_000,
        },
    }
    aud_cg = audit_past_return({"raw_itr_json": export_itr_json(cg_in)["itr_json"]})
    assert aud_cg["discrepancies"] == []
    assert aud_cg["financial_impact"]["tax_as_filed"] == 92_950
    assert aud_cg["financial_impact"]["correct_optimal_tax"] == 92_950

    # 1b. ITR-2 Aarav Mehta (Form 67 FTC 5,000 + ScheduleFA) -> zero discrepancies & FTC propagated
    in_personas = json.loads((ROOT_DIR / "tax_data" / "in" / "demo_personas.json").read_text(encoding="utf-8"))
    aarav_in = next(p["tax_input"] for p in in_personas["personas"] if p["id"] == "aarav")
    aud_aarav = audit_past_return({"raw_itr_json": export_itr_json(aarav_in)["itr_json"]})
    assert aud_aarav["discrepancies"] == []
    assert aud_aarav["financial_impact"]["tax_as_filed"] == 591_240
    assert aud_aarav["financial_impact"]["correct_optimal_tax"] == 591_240
    assert aud_aarav["recomputed_optimal_summary"]["new_regime"]["foreign_tax_credit"] == 5_000

    # 1c. ITR-1 Old Regime with HRA + 80C + 80CCD(1B) + 24(b) -> zero false math_computation_mismatch
    itr1_hra_26 = {
        "country": "IN",
        "assessment_year": "2026-27",
        "taxpayer_profile": {"preferred_regime": "old"},
        "salary": {"gross_salary": 2_000_000, "hra_received": 400_000, "rent_paid": 360_000, "is_metro": True},
        "house_property": {"self_occupied_interest": 200_000},
        "deductions": {"sec_80c": 150_000, "sec_80ccd_1b": 50_000},
    }
    aud_hra_26 = audit_past_return({"raw_itr_json": export_itr_json(itr1_hra_26)["itr_json"]})
    assert not any(d["id"] == "math_computation_mismatch" for d in aud_hra_26["discrepancies"])
    assert aud_hra_26["financial_impact"]["tax_as_filed"] == aud_hra_26["financial_impact"]["statutory_tax_on_filed_figures"]

    itr1_hra_25 = {**itr1_hra_26, "assessment_year": "2025-26"}
    aud_hra_25 = audit_past_return({"raw_itr_json": export_itr_json(itr1_hra_25)["itr_json"]})
    assert aud_hra_25["discrepancies"] == []

    # 1d. ITR-1 Old Regime with let-out HP + Sec 80E -> zero false math_computation_mismatch & clean Old-wins audit
    itr1_lo = {
        "country": "IN",
        "assessment_year": "2025-26",
        "taxpayer_profile": {"preferred_regime": "old"},
        "salary": {"gross_salary": 2_000_000},
        "house_property": {"property_type": "let_out", "annual_rent_received": 300_000, "let_out_interest": 100_000},
        "deductions": {"sec_80e": 400_000, "sec_80c": 150_000},
    }
    aud_lo = audit_past_return({"raw_itr_json": export_itr_json(itr1_lo)["itr_json"]})
    assert aud_lo["discrepancies"] == []
    assert aud_lo["financial_impact"]["tax_as_filed"] == aud_lo["financial_impact"]["statutory_tax_on_filed_figures"]

    # 2. External ITR-5 loss firm (negative inferred_bp preserved -> Branch A -> TI = 0, tax = 0)
    ext_itr5_loss = {
        "ITR": {
            "ITR5": {
                "Form_ITR5": {"FormName": "ITR-5", "AssessmentYear": "202627"},
                "OrgFirmInfo": {"OrgName": "Loss Firm LLP", "PAN": "AABFL1234K", "Status": "F"},
                "ScheduleBP": {
                    "entity_type": "partnership_firm",
                    "net_business_income": 0,
                    "partner_remuneration": 200_000,
                    "partner_interest": 500_000,
                    "partner_interest_rate_pct": 24.0,
                },
            }
        }
    }
    rt_loss = parse_itr_or_ais_json(ext_itr5_loss)
    assert rt_loss["normalized_tax_payload"]["business_profession"]["book_profit"] == -50_000.0
    calc_loss = calculate_taxes(rt_loss["normalized_tax_payload"])["selected_regime_result"]
    assert calc_loss["total_taxable_income"] == 0
    assert calc_loss["total_tax_liability"] == 0

    # 3. AU overpaid MLS when private hospital cover was omitted on lodged return
    au_mls_over = audit_past_return({
        "country": "AU",
        "financial_year": "2025-26",
        "lodged_return": {"reported_salary": 130_000, "has_private_hospital_cover": False},
        "ato_prefill_and_records": {"has_private_hospital_cover": True},
    })
    assert au_mls_over["financial_impact"]["overpaid_refund_recoverable"] == 1_625.0
    assert [d["id"] for d in au_mls_over["discrepancies"]] == ["au_overpaid_mls_with_cover"]
    assert au_mls_over["discrepancies"][0]["tax_impact"] == -1_625.0
    assert au_mls_over["remediation"]["can_claim_refund"] is True

    # 4. US SALT OBBBA MAGI phaseout computed against actual pre-itemized AGI
    us_salt_agi = audit_past_return({
        "country": "US",
        "tax_year": "2025",
        "filing_status": "single",
        "filed_return": {
            "reported_w2_wages": 450_000,
            "claimed_deductions": {"salt_paid": 40_000, "us_itemized_deductions": 40_000},
        },
        "irs_transcript_and_records": {"w2_wages": 550_000},
    })
    salt_disc = next(d for d in us_salt_agi["discrepancies"] if d["id"] == "us_salt_cap_exceeded")
    assert salt_disc["actual_amount"] == 25_000.0


# ---------------------------------------------------------------------------
# 17. Iteration 6 Remediation Regression Tests (IN & US Optimizer Fixes)
# ---------------------------------------------------------------------------


def test_iter6_optimizer_edge_cases_and_earned_income_gating():
    """Verify IN loss firm 40(b), IN domestic_company 115bab/115baa/normal, US nested model_dump, and US earned-income gating."""
    # 1. IN loss-making partnership firm / LLP must NEVER emit phantom ₹93,600 Sec 40(b) savings
    loss_firm_opt = optimize_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "partnership_firm",
        "business_profession": {
            "entity_type": "partnership_firm",
            "book_profit": -500_000,
            "partner_remuneration": 0,
        },
    })
    assert loss_firm_opt["baseline_best_tax"] == 0
    assert loss_firm_opt["max_potential_savings"] == 0
    assert not any(
        r["id"] == "in_firm_40b_remuneration_split" and r["annual_tax_saved"] > 0
        for r in loss_firm_opt["recommendations"]
    )

    # Low-profit firm (₹1L book profit, ₹0 rem) -> actual tax is ₹31,200, so savings capped at ₹31,200 (not ₹93,600)
    low_firm_opt = optimize_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "llp",
        "business_profession": {
            "entity_type": "llp",
            "book_profit": 100_000,
            "regular_business_profit": 100_000,
            "partner_remuneration": 0,
        },
    })
    assert low_firm_opt["baseline_best_tax"] == 31_200
    assert low_firm_opt["max_potential_savings"] == 31_200
    assert low_firm_opt["recommendations"][0]["id"] == "in_firm_40b_remuneration_split"
    assert low_firm_opt["recommendations"][0]["annual_tax_saved"] == 31_200

    # 2. IN domestic_company: 115bab / 115baa already opted vs normal
    co_115bab = optimize_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "domestic_company",
        "corporate_regime": "115bab",
        "business_profession": {
            "entity_type": "domestic_company",
            "corporate_regime": "115bab",
            "regular_business_profit": 8_000_000,
            "turnover": 45_000_000,
        },
    })
    assert co_115bab["max_potential_savings"] == 0
    for r in co_115bab["recommendations"]:
        assert r["annual_tax_saved"] == 0
        assert "115baa" not in f"{r['id']} {r['title']} {r['plain_english']}".lower()

    co_115baa = optimize_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "domestic_company",
        "corporate_regime": "115baa",
        "business_profession": {
            "entity_type": "domestic_company",
            "corporate_regime": "115baa",
            "regular_business_profit": 8_000_000,
            "turnover": 45_000_000,
        },
    })
    assert co_115baa["max_potential_savings"] == 0
    assert all(r["annual_tax_saved"] == 0 for r in co_115baa["recommendations"])

    co_normal = optimize_taxes({
        "country": "IN",
        "assessment_year": "2026-27",
        "entity_type": "domestic_company",
        "corporate_regime": "normal",
        "business_profession": {
            "entity_type": "domestic_company",
            "corporate_regime": "normal",
            "regular_business_profit": 8_000_000,
            "turnover": 45_000_000,
        },
    })
    assert co_normal["max_potential_savings"] == 66_560
    assert any(r["id"] == "in_company_115baa_vs_normal" and r["annual_tax_saved"] == 66_560 for r in co_normal["recommendations"])

    # 3. US optimizer with Pydantic/dataclass-like sub-objects (model_dump()) -> zero AttributeError
    class SubModel:
        def __init__(self, data):
            self._data = data

        def model_dump(self):
            return dict(self._data)

    us_model_opt = optimize_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "w2_wages": 120_000,
            "deductions": SubModel({"hsa_coverage": "family", "k401_contribution": 5_000}),
            "capital_gains": SubModel({"us_long_term_gains": 25_000}),
        },
        country="US",
    )
    assert us_model_opt["max_potential_savings"] > 0
    assert any(r["id"] == "us_max_401k" for r in us_model_opt["recommendations"])
    assert any(r["id"] == "us_max_hsa" for r in us_model_opt["recommendations"])

    # 4. US earned-income gating: $0 earned income (passive-only & $0 W-2 S-Corp) -> NO 401(k) or Traditional IRA
    passive_opt = optimize_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "interest_dividends": 80_000,
            "long_term_cg": 50_000,
        },
        country="US",
    )
    passive_ids = {r["id"] for r in passive_opt["recommendations"]}
    assert "us_max_401k" not in passive_ids
    assert "us_traditional_ira" not in passive_ids

    scorp_zero_w2_opt = optimize_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "entity_type": "s_corp",
            "business_profession": {
                "entity_type": "s_corp",
                "gross_revenue": 250_000,
                "operating_expenses": 50_000,
                "officer_w2_salary": 0,
            },
        },
        country="US",
    )
    scorp_ids = {r["id"] for r in scorp_zero_w2_opt["recommendations"]}
    assert "us_max_401k" not in scorp_ids
    assert "us_traditional_ira" not in scorp_ids

    # Partial earned income ($10,000 W-2 + $80,000 passive): 401(k) capped at $10k earned income, IRA $0 after $10k 401k
    low_earned_opt = optimize_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "w2_wages": 10_000,
            "interest_dividends": 80_000,
        },
        country="US",
    )
    rec_401k = next(r for r in low_earned_opt["recommendations"] if r["id"] == "us_max_401k")
    assert rec_401k["additional_investment_needed"] == 10_000.0


def test_r7_regression_nested_submodels_partial_earned_and_in_firm_branch_b() -> None:
    """R7 regression: nested sub-objects across US/AU/IN, US partial earned-income cap, IN firm Branch B 0.0 sentinel."""
    from dataclasses import dataclass

    class SubModel:
        def __init__(self, data):
            self._data = data

        def model_dump(self):
            return dict(self._data)

    @dataclass
    class SalaryDC:
        gross_salary: float
        basic_salary: float = 0.0

    @dataclass
    class OtherSourcesDC:
        savings_interest: float = 0.0
        bank_interest: float = 0.0
        dividends: float = 0.0

    class CustomAttrObj:
        def __init__(self, **kwargs):
            for k, v in kwargs.items():
                setattr(self, k, v)

    # 1a. US calculate_taxes + optimize_taxes with nested SubModel / dataclass / custom __dict__ salary & other_sources
    for sal_obj, os_obj in (
        (SubModel({"gross_salary": 120_000}), SubModel({"dividends": 5_000})),
        (SalaryDC(gross_salary=120_000), OtherSourcesDC(dividends=5_000)),
        (CustomAttrObj(gross_salary=120_000), CustomAttrObj(dividends=5_000)),
    ):
        us_calc = calculate_taxes(
            {
                "country": "US",
                "tax_year": "2026",
                "salary": sal_obj,
                "other_sources": os_obj,
                "deductions": SubModel({"hsa_coverage": "family", "k401_contribution": 5_000}),
                "capital_gains": SubModel({"us_long_term_gains": 25_000}),
                "business_profession": SubModel({"entity_type": "individual"}),
                "taxpayer_profile": SubModel({"age": 35, "filing_status": "single"}),
            },
            country="US",
        )
        assert us_calc["selected_regime_result"]["gross_total_income"] == 150_000.0
        assert us_calc["selected_regime_result"]["total_tax_liability"] > 0.0

        us_opt = optimize_taxes(
            {
                "country": "US",
                "tax_year": "2026",
                "salary": sal_obj,
                "other_sources": os_obj,
                "deductions": SubModel({"hsa_coverage": "family", "k401_contribution": 5_000}),
                "capital_gains": SubModel({"us_long_term_gains": 25_000}),
                "business_profession": SubModel({"entity_type": "individual"}),
                "taxpayer_profile": SubModel({"age": 35, "filing_status": "single"}),
            },
            country="US",
        )
        assert us_opt["baseline_best_tax"] > 0.0
        assert us_opt["max_potential_savings"] > 0.0
        assert any(r["id"] == "us_max_401k" for r in us_opt["recommendations"])
        assert any(r["id"] == "us_max_hsa" for r in us_opt["recommendations"])

    # 1b. AU calculate_taxes with nested SubModel / dataclass salary & other_sources
    au_dict_calc = calculate_taxes(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "salary": {"gross_salary": 120_000},
            "other_sources": {"bank_interest": 5_000},
            "taxpayer_profile": {"age": 35, "residential_status": "resident"},
        },
        country="AU",
    )
    au_obj_calc = calculate_taxes(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "salary": SubModel({"gross_salary": 120_000}),
            "other_sources": OtherSourcesDC(bank_interest=5_000),
            "taxpayer_profile": SubModel({"age": 35, "residential_status": "resident"}),
        },
        country="AU",
    )
    assert au_obj_calc["selected_regime_result"]["gross_total_income"] == 125_000.0
    assert (
        au_obj_calc["selected_regime_result"]["total_tax_liability"]
        == au_dict_calc["selected_regime_result"]["total_tax_liability"]
    )

    # 1c. IN calculate_taxes & optimize_taxes with nested SubModel/dataclass AND scalar salary preservation
    in_dict_calc = calculate_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": {"gross_salary": 2_000_000, "basic_salary": 1_000_000},
            "other_sources": {"savings_interest": 25_000},
        },
        country="IN",
    )
    in_obj_calc = calculate_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "salary": SubModel({"gross_salary": 2_000_000, "basic_salary": 1_000_000}),
            "other_sources": OtherSourcesDC(savings_interest=25_000),
        },
        country="IN",
    )
    assert in_obj_calc["selected_regime_result"]["total_taxable_income"] == in_dict_calc["selected_regime_result"]["total_taxable_income"]
    assert in_obj_calc["selected_regime_result"]["total_tax_liability"] == in_dict_calc["selected_regime_result"]["total_tax_liability"] > 0

    # Scalar numeric salary in IN continues to work across calculate_taxes and optimize_taxes
    in_scalar_calc = calculate_taxes({"country": "IN", "assessment_year": "2026-27", "salary": 1_500_000}, country="IN")
    assert in_scalar_calc["selected_regime_result"]["gross_total_income"] > 0
    in_scalar_opt = optimize_taxes({"country": "IN", "assessment_year": "2026-27", "salary": 1_500_000}, country="IN")
    assert in_scalar_opt["baseline_best_tax"] == in_scalar_calc["selected_regime_result"]["total_tax_liability"]

    # 2. US partial earned_income: no double-counting across us_max_401k and us_traditional_ira + accurate eligibility text
    for payload, expected_401k, expected_fmt in (
        ({"country": "US", "tax_year": "2026", "w2_wages": 10_000, "interest_dividends": 80_000}, 10_000.0, "$10,000"),
        ({"country": "US", "tax_year": "2026", "w2_wages": 5_000, "interest_dividends": 80_000}, 5_000.0, "$5,000"),
        ({"country": "US", "tax_year": "2026", "nec_1099_income": 6_000, "interest_dividends": 80_000}, 5_576.11, "$5,576.11"),
    ):
        opt = optimize_taxes(payload, country="US")
        recs_by_id = {r["id"]: r for r in opt["recommendations"]}
        assert "us_max_401k" in recs_by_id
        assert recs_by_id["us_max_401k"]["additional_investment_needed"] == expected_401k
        assert "us_traditional_ira" not in recs_by_id, f"Unexpected double-counted IRA for {payload}"
        elig_text = " ".join(recs_by_id["us_max_401k"]["eligibility_conditions"])
        assert f"earned income >= {expected_fmt}" in elig_text
        assert "earned income >= $24,500" not in elig_text

    # When earned income leaves headroom after 401(k) (e.g. $28k W-2), IRA only uses remaining $3.5k
    partial_rem_opt = optimize_taxes(
        {"country": "US", "tax_year": "2026", "w2_wages": 28_000, "interest_dividends": 80_000},
        country="US",
    )
    partial_recs = {r["id"]: r for r in partial_rem_opt["recommendations"]}
    assert partial_recs["us_max_401k"]["additional_investment_needed"] == 24_500.0
    assert partial_recs["us_traditional_ira"]["additional_investment_needed"] == 3_500.0

    # 3. IN partnership firm Branch B where regular_business_profit - rem_gap == 0.0 (must NOT flip to Branch A)
    firm_zero_boundary = optimize_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "entity_type": "partnership_firm",
            "business_profession": {
                "entity_type": "partnership_firm",
                "book_profit": 500_000,
                "regular_business_profit": 400_000,
                "partner_remuneration": 50_000,
            },
        },
        country="IN",
    )
    assert firm_zero_boundary["baseline_best_tax"] == 124_800
    assert firm_zero_boundary["max_potential_savings"] == 124_800
    assert firm_zero_boundary["recommendations"][0]["id"] == "in_firm_40b_remuneration_split"
    assert firm_zero_boundary["recommendations"][0]["annual_tax_saved"] == 124_800

    # Also verify Branch B when regular_business_profit - rem_gap < 0.0
    firm_neg_boundary = optimize_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "entity_type": "partnership_firm",
            "business_profession": {
                "entity_type": "partnership_firm",
                "book_profit": 500_000,
                "regular_business_profit": 300_000,
                "partner_remuneration": 50_000,
            },
        },
        country="IN",
    )
    assert firm_neg_boundary["baseline_best_tax"] == 93_600
    assert firm_neg_boundary["max_potential_savings"] == 93_600


def test_r8_regression_branch_b_combo_probe_and_scalar_parity() -> None:
    """R8 regression: IN Branch B explicit flag, US/AU joint combo_probe + S-Corp/MLS/BRE, scalar coercion parity."""
    # 1. IN Partnership Firm / LLP Branch B counterfactuals (including adj_reg == book_profit, 0.0, < 0.0)
    for bp_val, reg_val, rem_val, exp_base, exp_saved in (
        (500_000, 950_000, 0, 296_400, 140_400),
        (200_000, 500_000, 0, 156_000, 93_600),
        (1_000_000, 1_780_000, 0, 555_360, 243_360),
        (500_000, 950_000.5, 0, 296_400, 140_400),
        (500_000, 400_000, 50_000, 124_800, 124_800),
        (500_000, 300_000, 50_000, 93_600, 93_600),
        (0.0, 300_000, 0, 93_600, 93_600),
    ):
        opt = optimize_taxes(
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "entity_type": "partnership_firm",
                "business_profession": {
                    "entity_type": "partnership_firm",
                    "book_profit": bp_val,
                    "regular_business_profit": reg_val,
                    "partner_remuneration": rem_val,
                },
            },
            country="IN",
        )
        assert opt["baseline_best_tax"] == exp_base
        assert opt["max_potential_savings"] == exp_saved

    # Explicit Branch A & Branch B tri-state flag overrides heuristic cleanly
    explicit_branch_b = calculate_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "entity_type": "partnership_firm",
            "business_profession": {
                "entity_type": "partnership_firm",
                "book_profit": 500_000,
                "regular_business_profit": 500_000,
                "regular_business_profit_is_post_remuneration": True,
                "partner_remuneration": 450_000,
            },
        },
        country="IN",
    )
    assert explicit_branch_b["selected_regime_result"]["total_tax_liability"] == 156_000

    explicit_branch_a = calculate_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "entity_type": "partnership_firm",
            "business_profession": {
                "entity_type": "partnership_firm",
                "book_profit": 2_000_000,
                "partner_remuneration": 1_000_000,
            },
        },
        country="IN",
    )
    assert explicit_branch_a["selected_regime_result"]["total_tax_liability"] == 312_000

    # 2. US & AU invariant: 0 <= max_potential_savings <= baseline_best_tax AND diff == max_potential_savings
    us_low = optimize_taxes({"country": "US", "tax_year": "2026", "w2_wages": 25_000, "interest_dividends": 0}, country="US")
    assert us_low["baseline_best_tax"] == 890.0
    assert us_low["max_potential_savings"] == 890.0
    assert us_low["optimized_best_tax"] == 0.0

    us_high_w2_scorp = optimize_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "w2_wages": 200_000,
            "entity_type": "sole_proprietor",
            "nec_1099_income": 60_000,
        },
        country="US",
    )
    assert "us_scorp_election_comparison" not in {r["id"] for r in us_high_w2_scorp["recommendations"]}

    au_low = optimize_taxes({"country": "AU", "financial_year": "2025-26", "salary": {"gross_salary": 25_000}}, country="AU")
    assert au_low["baseline_best_tax"] == 388.0
    assert au_low["max_potential_savings"] == 388.0
    assert au_low["optimized_best_tax"] == 0.0

    au_bre = optimize_taxes(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "taxpayer_profile": {"entity_type": "company", "is_base_rate_entity": True},
            "business_profession": {
                "entity_type": "company",
                "is_base_rate_entity": True,
                "trading_income": 1_200_000,
                "passive_income": 24_000,
                "operating_expenses": 904_000,
            },
        },
        country="AU",
    )
    assert au_bre["baseline_best_tax"] == 80_000.0
    assert au_bre["optimized_best_tax"] == 80_000.0
    assert au_bre["max_potential_savings"] == 0.0
    bre_rec = next(r for r in au_bre["recommendations"] if r["id"] == "au_company_bre_and_div7a")
    assert bre_rec["annual_tax_saved"] == 0.0
    assert bre_rec["avoided_tax_increase_vs_30pct"] == 16_000.0

    for cc, probe in (
        ("US", {"country": "US", "tax_year": "2026", "w2_wages": 15_000, "interest_dividends": 10_000}),
        ("US", {"country": "US", "tax_year": "2026", "w2_wages": 60_000}),
        ("US", {"country": "US", "tax_year": "2026", "entity_type": "sole_proprietor", "nec_1099_income": 60_000, "qualifying_children_under_17": 2}),
        ("US", {"country": "US", "tax_year": "2026", "w2_wages": 200_000, "entity_type": "sole_proprietor", "nec_1099_income": 60_000}),
        ("AU", {"country": "AU", "financial_year": "2025-26", "salary": {"gross_salary": 30_000}}),
        ("AU", {"country": "AU", "financial_year": "2025-26", "salary": {"gross_salary": 40_000}}),
        ("AU", {"country": "AU", "financial_year": "2025-26", "salary": {"gross_salary": 101_200}, "has_private_hospital_cover": False}),
        ("AU", {"country": "AU", "financial_year": "2025-26", "salary": {"gross_salary": 105_000}, "other_income": {"franked_dividends": 5_000, "franking_credits": 2_142.86}, "has_private_hospital_cover": False}),
        ("AU", {"country": "AU", "financial_year": "2025-26", "taxpayer_profile": {"entity_type": "company", "is_base_rate_entity": False}, "business_profession": {"entity_type": "company", "is_base_rate_entity": False, "trading_income": 10_000, "passive_income": 90_000}}),
    ):
        res = optimize_taxes(probe, country=cc)
        assert 0.0 <= res["max_potential_savings"] <= res["baseline_best_tax"], (cc, probe, res)
        assert abs((res["baseline_best_tax"] - res["optimized_best_tax"]) - res["max_potential_savings"]) < 1e-9, (cc, probe, res)

    # 3. Malformed scalar subfields & scalar salary/other_income parity across IN / US / AU
    for cc, ay_key, ay_val in (("IN", "assessment_year", "2026-27"), ("US", "tax_year", "2026"), ("AU", "financial_year", "2025-26")):
        malformed_payload = {
            "country": cc,
            ay_key: ay_val,
            "salary": 120_000,
            "other_income": 5_000,
            "deductions": 50_000,
            "taxpayer_profile": "bad",
            "capital_gains": "bad",
            "house_property": 123,
            "business_profession": "bad",
            "taxes_paid": 99,
            "flags": "bad",
        }
        c_res = calculate_taxes(malformed_payload, country=cc)
        o_res = optimize_taxes(malformed_payload, country=cc)
        a_res = audit_past_return({"country": cc, ay_key: ay_val, "filed_return": malformed_payload, "actual_data": malformed_payload}, country=cc)
        assert c_res["selected_regime_result"]["gross_total_income"] > 0.0
        assert o_res["baseline_best_tax"] == c_res["selected_regime_result"]["total_tax_liability"]
        assert "health_score" in a_res

        # Compare scalar salary/other_income against canonical dict form
        dict_payload = {
            "country": cc,
            ay_key: ay_val,
            "salary": {"gross_salary": 120_000},
            "other_income": {"other_taxable_income": 5_000},
        }
        scalar_only = {"country": cc, ay_key: ay_val, "salary": 120_000, "other_income": 5_000}
        assert calculate_taxes(scalar_only, country=cc)["selected_regime_result"]["total_tax_liability"] == calculate_taxes(dict_payload, country=cc)["selected_regime_result"]["total_tax_liability"]


def test_r9_regression_tristate_bool_coercion() -> None:
    """R9 regression: tri-state bool helper across schemas, ITR-5 parse_portal_json, IN auditor, and AU SAPTO."""
    from tax_engine.schemas import parse_optional_bool

    for val in ("false", "0", "no", "FALSE", " No ", False, 0):
        assert parse_optional_bool(val) is False
    for val in ("true", "1", "yes", "TRUE", " Yes ", True, 1):
        assert parse_optional_bool(val) is True
    for val in (None, "", "maybe"):
        assert parse_optional_bool(val) is None

    # 1. ITR-5 parse_portal_json -> calculate_taxes across string/bool/None values
    for flag_val, exp_flag, exp_tax in (
        ("false", False, 15_600),
        ("0", False, 15_600),
        ("no", False, 15_600),
        (False, False, 15_600),
        ("true", True, 156_000),
        ("1", True, 156_000),
        ("yes", True, 156_000),
        (True, True, 156_000),
        (None, None, 15_600),
    ):
        sched_bp: dict = {
            "entity_type": "partnership_firm",
            "book_profit": 500_000,
            "regular_business_profit": 500_000,
            "partner_remuneration": 450_000,
        }
        if flag_val is not None:
            sched_bp["regular_business_profit_is_post_remuneration"] = flag_val
        parsed = parse_itr_or_ais_json(
            {
                "ITR": {
                    "ITR5": {
                        "Form_ITR5": {"FormName": "ITR-5", "AssessmentYear": "2026"},
                        "PartA_GEN1": {"PersonalInfo": {"Status": "F"}},
                        "ScheduleBP": sched_bp,
                    }
                }
            }
        )
        norm_bp = parsed["normalized_tax_payload"]["business_profession"]
        if exp_flag is None:
            assert "regular_business_profit_is_post_remuneration" not in norm_bp
        else:
            assert norm_bp["regular_business_profit_is_post_remuneration"] is exp_flag
        calc = calculate_taxes(parsed["normalized_tax_payload"], country="IN")
        assert calc["selected_regime_result"]["total_tax_liability"] == exp_tax

        # 2. IN audit_past_return across string/bool/None values
        filed_itr: dict = {
            "itr_form": "ITR-5",
            "entity_type": "partnership_firm",
            "book_profit": 500_000,
            "regular_business_profit": 500_000,
            "partner_remuneration": 450_000,
        }
        actual_truth: dict = {
            "book_profit": 500_000,
            "regular_business_profit": 500_000,
            "partner_remuneration": 450_000,
        }
        if flag_val is not None:
            filed_itr["regular_business_profit_is_post_remuneration"] = flag_val
            actual_truth["regular_business_profit_is_post_remuneration"] = flag_val
        aud = audit_past_return(
            {
                "country": "IN",
                "assessment_year": "2026-27",
                "filed_itr": filed_itr,
                "actual_truth_or_ais": actual_truth,
            },
            country="IN",
        )
        assert aud["financial_impact"]["statutory_tax_on_filed_figures"] == exp_tax
        assert aud["financial_impact"]["correct_optimal_tax"] == exp_tax

    # 3. AU tri-state sapto_eligible="false" on age < 67 must NOT coerce to True
    au_non_sapto = calculate_taxes(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "taxpayer_profile": {"age": 30, "sapto_eligible": "false"},
            "salary": {"gross_salary": 35_000},
        },
        country="AU",
    )
    au_baseline = calculate_taxes(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "taxpayer_profile": {"age": 30},
            "salary": {"gross_salary": 35_000},
        },
        country="AU",
    )
    assert au_non_sapto["selected_regime_result"]["total_tax_liability"] == au_baseline["selected_regime_result"]["total_tax_liability"]


def test_r10_regression_string_bool_parity_all_countries() -> None:
    """R10 regression: string booleans ('false'/'0'/'no' and 'true'/'1'/'yes') must match native bools across AU, US, and IN."""
    from tax_engine.schemas import parse_bool_flag

    for val in ("false", "0", "no", "FALSE", " No ", False, 0):
        assert parse_bool_flag(val, default=True) is False
    for val in ("true", "1", "yes", "TRUE", " Yes ", True, 1):
        assert parse_bool_flag(val, default=False) is True
    for val in (None, "", "maybe"):
        assert parse_bool_flag(val, default=True) is True
        assert parse_bool_flag(val, default=False) is False

    # --- AU: 9 Challenger R9 cases + tri-state BRE/PSI + residency ---
    for f_val in ("false", "0", "no", False):
        # 1. has_private_hospital_cover (MLS charged when false)
        assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "gross_salary": 120_000, "has_private_hospital_cover": f_val}, country="AU")["selected_regime_result"]["total_tax_liability"] == 30688.0
        # 2. has_help_debt
        assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "gross_salary": 100_000, "has_private_hospital_cover": True, "has_help_debt": f_val}, country="AU")["selected_regime_result"]["total_tax_liability"] == 22788.0
        # 3. held_over_12_months (no 50% CGT discount when false)
        assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "gross_salary": 100_000, "has_private_hospital_cover": False, "capital_gains": {"au_ltcg_gross": 40_000, "held_over_12_months": f_val}}, country="AU")["selected_regime_result"]["total_tax_liability"] == 37688.0
        # 4. is_base_rate_entity (30% standard rate when false)
        assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "entity_type": "company", "company_income": {"trading_revenue": 200_000, "deductible_expenses": 50_000}, "is_base_rate_entity": f_val}, country="AU")["selected_regime_result"]["total_tax_liability"] == 45000.0
        # 5. psi_results_test_passed (no SBITO when false)
        assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "entity_type": "sole_trader", "business_profession": {"entity_type": "sole_trader", "turnover": 100_000, "operating_expenses": 0, "psi_results_test_passed": f_val}}, country="AU")["selected_regime_result"]["total_tax_liability"] == 22788.0
        # 6. au/auditor.py psi_results_test_passed
        aud_psi = audit_past_return({"country": "AU", "financial_year": "2025-26", "entity_type": "sole_trader", "filed_itr": {"reported_business_income": 100_000, "psi_results_test_passed": f_val}, "actual_truth_or_ais": {"turnover": 100_000, "psi_results_test_passed": f_val}}, country="AU")
        assert any(d["id"] == "au_psi_attribution_risk" for d in aud_psi["discrepancies"])
        # 7. au/auditor.py has_private_hospital_cover
        aud_cov = audit_past_return({"country": "AU", "financial_year": "2025-26", "filed_itr": {"reported_salary": 120_000, "has_private_hospital_cover": f_val}, "actual_truth_or_ais": {"stp_salary": 120_000, "has_private_hospital_cover": f_val}}, country="AU")
        assert aud_cov["financial_impact"]["tax_as_filed"] == 30688.0
        # 8. au/auditor.py has_help_debt
        aud_help = audit_past_return({"country": "AU", "financial_year": "2025-26", "filed_itr": {"reported_salary": 100_000, "has_private_hospital_cover": True, "has_help_debt": f_val}, "actual_truth_or_ais": {"stp_salary": 100_000, "has_private_hospital_cover": True, "has_help_debt": f_val}}, country="AU")
        assert aud_help["financial_impact"]["tax_as_filed"] == 22788.0
        # 9. au/optimizer.py check_residential_status resides_in_australia
        assert check_residential_status({"country": "AU", "days_in_country": 40, "resides_in_australia": f_val}, country="AU")["status"] == "FOREIGN_RESIDENT"

    # AU tri-state checks for is_base_rate_entity and psi_results_test_passed
    assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "entity_type": "company", "business_profession": {"entity_type": "company", "trading_income": 10_000, "passive_income": 90_000, "operating_expenses": 0}, "is_base_rate_entity": "true"}, country="AU")["selected_regime_result"]["total_tax_liability"] == 25000.0
    assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "entity_type": "company", "business_profession": {"entity_type": "company", "trading_income": 10_000, "passive_income": 90_000, "operating_expenses": 0}}, country="AU")["selected_regime_result"]["total_tax_liability"] == 30000.0
    assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "entity_type": "sole_trader", "business_profession": {"entity_type": "sole_trader", "turnover": 100_000, "operating_expenses": 0, "psi_results_test_passed": "true"}}, country="AU")["selected_regime_result"]["total_tax_liability"] == 21788.0
    assert calculate_taxes({"country": "AU", "financial_year": "2025-26", "entity_type": "sole_trader", "business_profession": {"entity_type": "sole_trader", "turnover": 100_000, "operating_expenses": 0}}, country="AU")["selected_regime_result"]["total_tax_liability"] == 21788.0

    # --- US: 6 Challenger R9 cases + residency ---
    for f_val in ("false", "0", "no", False):
        # 10. qbi_eligible
        assert calculate_taxes({"country": "US", "tax_year": 2026, "nec_1099_income": 100_000, "qbi_eligible": f_val}, country="US")["selected_regime_result"]["total_tax_liability"] == 25745.3
        # 11. apply_half_se_deduction
        assert calculate_taxes({"country": "US", "tax_year": 2026, "nec_1099_income": 100_000, "apply_half_se_deduction": f_val}, country="US")["selected_regime_result"]["total_tax_liability"] == 23607.95
        # 12. post_jan19_bonus_depreciation (TY 2025 C-Corp 40% vs 100%)
        assert calculate_taxes({"country": "US", "tax_year": 2025, "entity_type": "c_corp", "business_profession": {"entity_type": "c_corp", "gross_revenue": 500_000, "bonus_depreciation": 100_000, "post_jan19_bonus_depreciation": f_val}}, country="US")["selected_regime_result"]["total_tax_liability"] == 96600.0
        # 13. is_blind
        assert calculate_taxes({"country": "US", "tax_year": 2026, "w2_wages": 50_000, "age": 35, "is_blind": f_val}, country="US")["selected_regime_result"]["total_tax_liability"] == 3820.0
        # 14. spouse_itemizes (MFS)
        assert calculate_taxes({"country": "US", "tax_year": 2026, "filing_status": "mfs", "w2_wages": 50_000, "spouse_itemizes": f_val}, country="US")["selected_regime_result"]["total_tax_liability"] == 3820.0
        # 15. us/optimizer.py is_us_citizen
        assert check_residential_status({"country": "US", "days_current_year": 0, "is_us_citizen": f_val}, country="US")["status"] == "NONRESIDENT_ALIEN"

    for t_val in ("true", "1", "yes", True):
        assert calculate_taxes({"country": "US", "tax_year": 2025, "entity_type": "c_corp", "business_profession": {"entity_type": "c_corp", "gross_revenue": 500_000, "bonus_depreciation": 100_000, "post_jan19_bonus_depreciation": t_val}}, country="US")["selected_regime_result"]["total_tax_liability"] == 84000.0
        assert check_residential_status({"country": "US", "days_current_year": 0, "is_us_citizen": t_val}, country="US")["status"] == "RESIDENT_ALIEN"

    # --- IN: 5 Challenger R9 cases + residency ---
    for f_val in ("false", "0", "no", False):
        # 16. is_metro (40% vs 50% HRA)
        assert calculate_taxes({"country": "IN", "taxpayer_profile": {"preferred_regime": "old"}, "salary": {"gross_salary": 1_500_000, "basic_salary": 800_000, "hra_received": 450_000, "rent_paid": 500_000, "is_metro": f_val}}, country="IN")["old_regime"]["total_tax_liability"] == 157560
        # 17. parents_senior (80D 25k vs 50k)
        assert calculate_taxes({"country": "IN", "taxpayer_profile": {"preferred_regime": "old"}, "salary": {"gross_salary": 1_200_000}, "deductions": {"sec_80d_parents": 50_000, "parents_senior": f_val}}, country="IN")["old_regime"]["total_tax_liability"] == 156000
        # 18. in/auditor.py is_metro
        aud_in_metro = audit_past_return({"country": "IN", "assessment_year": "2026-27", "filed_itr": {"regime_filed": "old", "salary": {"gross_salary": 1_500_000, "basic_salary": 800_000, "hra_received": 450_000, "rent_paid": 500_000, "is_metro": f_val}}, "actual_truth_or_ais": {"is_metro": f_val}}, country="IN")
        assert aud_in_metro["financial_impact"]["statutory_tax_on_filed_figures"] == 157560
        # 19. in/auditor.py sec_115baa_opted
        aud_115baa = audit_past_return({"country": "IN", "assessment_year": "2026-27", "entity_type": "domestic_company", "filed_itr": {"itr_form": "ITR-6", "entity_type": "domestic_company", "regular_business_profit": 1_000_000, "sec_115baa_opted": f_val}, "actual_truth_or_ais": {"regular_business_profit": 1_000_000, "sec_115baa_opted": f_val}}, country="IN")
        assert aud_115baa["financial_impact"]["statutory_tax_on_filed_figures"] == 260000
        # 20. in/itr_json.py LongTermCapGain112RealEstate.sold_on_or_after_23_jul_2024
        re_sf = parse_itr_or_ais_json({"ITR": {"ITR2": {"Form_ITR2": {"FormName": "ITR-2", "AssessmentYear": "2026"}, "ScheduleCG": {"LongTermCapGain112RealEstate": {"sale_price": 10_000_000, "purchase_cost": 4_000_000, "purchase_fy": "2010-11", "sold_on_or_after_23_jul_2024": f_val}}}}})["normalized_tax_payload"]
        assert calculate_taxes(re_sf, country="IN")["selected_regime_result"]["total_tax_liability"] == 154750
        # IN residency flags
        assert check_residential_status({"country": "IN", "days_in_india_current_fy": 200, "days_in_india_prev_7_fys": 800, "resident_in_2_of_10_preceding_fys": f_val}, country="IN")["status"] == "RNOR"
        assert check_residential_status({"country": "IN", "days_in_india_current_fy": 100, "days_in_india_prev_4_fys": 400, "is_indian_citizen": True, "left_india_for_employment": f_val}, country="IN")["status"] == "ROR"

    for t_val in ("true", "1", "yes", True):
        assert check_residential_status({"country": "IN", "days_in_india_current_fy": 200, "days_in_india_prev_7_fys": 800, "resident_in_2_of_10_preceding_fys": t_val}, country="IN")["status"] == "ROR"
        assert check_residential_status({"country": "IN", "days_in_india_current_fy": 100, "days_in_india_prev_4_fys": 400, "is_indian_citizen": True, "left_india_for_employment": t_val}, country="IN")["status"] == "NRI"
    assert check_residential_status({"country": "IN", "days_in_india_current_fy": 200, "days_in_india_prev_7_fys": 800, "resident_years_in_prev_10_fys": 1}, country="IN")["status"] == "RNOR"
    assert check_residential_status({"country": "IN", "days_in_india_current_fy": 200, "days_in_india_prev_7_fys": 800, "resident_years_in_prev_10_fys": 2}, country="IN")["status"] == "ROR"


def test_tier5_adversarial_remediation_regressions():
    """Tier-5 adversarial regression tests for Defects 1, 2, 3, 4, and 8."""
    # Defect 1: US 0%-bracket counterfactual deltas must NOT fall back to flat 22% via `or (...)`
    zero_cg = audit_past_return(
        {
            "country": "US",
            "tax_year": "2025",
            "filed_return": {"filing_status": "single", "reported_w2_wages": 10_000.0},
            "irs_transcript_and_records": {"w2_wages": 10_000.0, "cg_1099_b": 5_000.0},
        },
        country="US",
    )
    cg_disc = next(d for d in zero_cg["discrepancies"] if d["id"] == "us_omitted_1099_b")
    assert cg_disc["tax_impact_usd"] == 0.0
    assert zero_cg["financial_impact"]["underpaid_tax_due"] == 0.0

    zero_salt_hsa_ira = audit_past_return(
        {
            "country": "US",
            "tax_year": "2025",
            "filed_return": {
                "filing_status": "single",
                "reported_w2_wages": 10_000.0,
                "salt_paid": 45_000.0,
                "hsa_contribution": 2_000.0,
                "ira_contribution": 2_000.0,
            },
            "irs_transcript_and_records": {
                "w2_wages": 10_000.0,
                "form_5498_sa_hsa": 0.0,
                "form_5498_ira": 0.0,
            },
        },
        country="US",
    )
    for disc_id in (
        "us_salt_cap_exceeded",
        "us_unsubstantiated_hsa_deduction",
        "us_unsubstantiated_ira_deduction",
    ):
        d = next(x for x in zero_salt_hsa_ira["discrepancies"] if x["id"] == disc_id)
        assert d["tax_impact_usd"] == 0.0
    assert zero_salt_hsa_ira["financial_impact"]["underpaid_tax_due"] == 0.0

    # Defect 2: Symmetric US HSA & IRA underclaim discrepancies
    under_hsa_ira = audit_past_return(
        {
            "country": "US",
            "tax_year": "2025",
            "filed_return": {
                "filing_status": "single",
                "reported_w2_wages": 85_000.0,
                "hsa_contribution": 1_000.0,
                "ira_contribution": 1_000.0,
            },
            "irs_transcript_and_records": {
                "w2_wages": 85_000.0,
                "form_5498_sa_hsa": 4_300.0,
                "form_5498_ira": 7_000.0,
            },
        },
        country="US",
    )
    hsa_u = next(d for d in under_hsa_ira["discrepancies"] if d["id"] == "us_underclaimed_hsa_deduction")
    ira_u = next(d for d in under_hsa_ira["discrepancies"] if d["id"] == "us_underclaimed_ira_deduction")
    assert hsa_u["tax_impact_usd"] < 0.0 and "IRC § 223" in hsa_u["section"]
    assert ira_u["tax_impact_usd"] < 0.0 and "IRC § 219" in ira_u["section"]
    assert under_hsa_ira["financial_impact"]["overpaid_refund_recoverable"] > 0.0

    # Defect 3: AU auditor sole_trader, company, and partnership_trust omissions
    au_sole = audit_past_return(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "entity_type": "sole_trader",
            "lodged_return": {"entity_type": "sole_trader", "abn_turnover": 80_000.0},
            "ato_prefill_and_records": {"entity_type": "sole_trader", "abn_turnover": 120_000.0},
        },
        country="AU",
    )
    sole_d = next(d for d in au_sole["discrepancies"] if d["id"] == "au_omitted_abn_turnover")
    assert sole_d["tax_impact_aud"] > 0.0 and "ITAA 1997 s 6-5" in sole_d["section"]
    assert au_sole["financial_impact"]["underreported_income_total"] == 40_000.0

    au_co = audit_past_return(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "entity_type": "company",
            "lodged_return": {"entity_type": "company", "company_income": {"trading_revenue": 200_000.0}},
            "ato_prefill_and_records": {"entity_type": "company", "company_income": {"trading_revenue": 300_000.0}},
        },
        country="AU",
    )
    co_d = next(d for d in au_co["discrepancies"] if d["id"] == "au_company_omitted_revenue")
    assert co_d["tax_impact_aud"] == 25_000.0
    assert au_co["financial_impact"]["underreported_income_total"] == 100_000.0

    au_pt = audit_past_return(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "entity_type": "partnership_trust",
            "lodged_return": {"entity_type": "partnership_trust", "abn_turnover": 100_000.0, "undistributed_trust_income": 0.0},
            "ato_prefill_and_records": {"entity_type": "partnership_trust", "abn_turnover": 100_000.0, "undistributed_trust_income": 20_000.0},
        },
        country="AU",
    )
    pt_d = next(d for d in au_pt["discrepancies"] if d["id"] == "au_trust_omitted_undistributed_income")
    assert pt_d["tax_impact_aud"] == 9_400.0
    assert au_pt["financial_impact"]["underreported_income_total"] == 20_000.0

    # Defect 4: IN Sec 44AD > 2 Cr with > 5% cash receipts must route to ITR-3 (not ITR-4)
    in_44ad_fail = calculate_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "business_profession": {"sec_44ad_digital_turnover": 18_000_000.0, "sec_44ad_cash_turnover": 7_000_000.0},
        },
        country="IN",
    )
    assert in_44ad_fail["itr_form_recommendation"]["recommended"] == "ITR-3"
    in_44ad_pass = calculate_taxes(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "business_profession": {"sec_44ad_digital_turnover": 24_000_000.0, "sec_44ad_cash_turnover": 1_000_000.0},
        },
        country="IN",
    )
    assert in_44ad_pass["itr_form_recommendation"]["recommended"] == "ITR-4"

    # Defect 8: US age 55+ HSA catch-up (+$1,000) in optimizer
    opt_56 = optimize_taxes(
        {
            "country": "US",
            "tax_year": "2025",
            "taxpayer_profile": {"age": 56},
            "salary": {"gross_salary": 120_000.0},
            "deductions": {"hsa_contribution": 4_300.0, "hsa_coverage": "self"},
        },
        country="US",
    )
    hsa_rec = next(r for r in opt_56["recommendations"] if r["id"] == "us_max_hsa")
    assert hsa_rec["additional_investment_needed"] == 1_000.0
    assert hsa_rec["annual_tax_saved"] > 0.0
    opt_56_maxed = optimize_taxes(
        {
            "country": "US",
            "tax_year": "2025",
            "taxpayer_profile": {"age": 56},
            "salary": {"gross_salary": 120_000.0},
            "deductions": {"hsa_contribution": 5_300.0, "hsa_coverage": "self"},
        },
        country="US",
    )
    assert not any(r["id"] == "us_max_hsa" for r in opt_56_maxed["recommendations"])


def test_tier5_iter2_zero_bracket_and_loss_audits() -> None:
    """Gap 1 regression: 0%-bracket and net-loss audits must NOT fabricate phantom underpaid_tax_due."""
    # 1. US 0%-bracket W-2 + 1099-INT omission (total $10k <= $15,750 std deduction)
    us_zero_w2_int = audit_past_return(
        {
            "country": "US",
            "tax_year": "2025",
            "filed_return": {
                "filing_status": "single",
                "reported_w2_wages": 4_000.0,
                "reported_interest_dividends": 500.0,
            },
            "irs_transcript_and_records": {
                "w2_wages": 8_000.0,
                "interest_1099_int": 2_000.0,
            },
        },
        country="US",
    )
    assert us_zero_w2_int["financial_impact"]["correct_optimal_tax"] == 0.0
    assert us_zero_w2_int["financial_impact"]["underpaid_tax_due"] == 0.0
    for disc_id in ("us_unreported_w2", "us_omitted_1099_int_div"):
        d = next(x for x in us_zero_w2_int["discrepancies"] if x["id"] == disc_id)
        assert d["tax_impact_usd"] == 0.0

    # 2. US C-Corp net loss revenue omission ($50k rev - $100k exp = -$50k loss -> $0 tax)
    us_ccorp_loss = audit_past_return(
        {
            "country": "US",
            "tax_year": "2025",
            "entity_type": "c_corp",
            "filed_return": {
                "entity_type": "c_corp",
                "gross_revenue": 20_000.0,
                "operating_expenses": 100_000.0,
            },
            "irs_transcript_and_records": {
                "gross_revenue": 50_000.0,
                "operating_expenses": 100_000.0,
            },
        },
        country="US",
    )
    assert us_ccorp_loss["financial_impact"]["correct_optimal_tax"] == 0.0
    assert us_ccorp_loss["financial_impact"]["underpaid_tax_due"] == 0.0
    cc_disc = next(d for d in us_ccorp_loss["discrepancies"] if d["id"] == "us_ccorp_omitted_revenue")
    assert cc_disc["tax_impact_usd"] == 0.0

    # 3. AU <= A$18,200 tax-free threshold STP omission
    au_below_thresh = audit_past_return(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "lodged_return": {"reported_salary": 5_000.0},
            "ato_prefill_and_records": {"stp_salary": 12_000.0},
        },
        country="AU",
    )
    assert au_below_thresh["financial_impact"]["correct_optimal_tax"] == 0.0
    assert au_below_thresh["financial_impact"]["underpaid_tax_due"] == 0.0
    au_disc = next(d for d in au_below_thresh["discrepancies"] if d["id"] == "au_unreported_stp_salary")
    assert au_disc["tax_impact_aud"] == 0.0


def test_tier5_iter3_profile_forwarding_ccorp_meals_and_in_stcg() -> None:
    """Gaps A, B, D regressions: profile forwarding in US/AU audits, C-Corp net-loss meals, IN ais_stcg_111a."""
    # Gap A1: US TY 2026 age=56 HSA catch-up audit matches calculate_taxes
    us_56_audit = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "taxpayer_profile": {"age": 56},
            "filed_return": {"reported_w2_wages": 85_000.0, "hsa_contribution": 1_000.0, "tax_paid_withheld": 11_000.0},
            "irs_transcript_and_records": {"w2_wages": 95_000.0, "hsa_contribution": 5_400.0, "federal_withheld": 13_000.0},
        },
        country="US",
    )
    us_56_calc = calculate_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "taxpayer_profile": {"age": 56},
            "w2_wages": 95_000.0,
            "hsa_contribution": 5_400.0,
            "federal_withheld": 13_000.0,
        },
        country="US",
    )["selected_regime_result"]["total_tax_liability"]
    assert us_56_audit["financial_impact"]["correct_optimal_tax"] == us_56_calc == 10_882.0
    assert us_56_audit["financial_impact"]["net_overpaid_or_refundable"] == 768.0

    # Gap A2: US TY 2026 age=67 OBBBA senior bonus audit matches calculate_taxes
    us_67_audit = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "taxpayer_profile": {"age": 67, "filing_status": "single"},
            "filed_return": {"reported_w2_wages": 70_000.0},
            "irs_transcript_and_records": {"w2_wages": 70_000.0},
        },
        country="US",
    )
    us_67_calc = calculate_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "taxpayer_profile": {"age": 67, "filing_status": "single"},
            "w2_wages": 70_000.0,
        },
        country="US",
    )["selected_regime_result"]["total_tax_liability"]
    assert us_67_audit["financial_impact"]["correct_optimal_tax"] == us_67_calc == 5_254.0

    # Gap A3: US TY 2026 qualifying_children_under_17=2 CTC audit matches calculate_taxes
    us_ctc_audit = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "taxpayer_profile": {"age": 35, "filing_status": "single", "qualifying_children_under_17": 2},
            "filed_return": {"reported_w2_wages": 70_000.0},
            "irs_transcript_and_records": {"w2_wages": 70_000.0},
        },
        country="US",
    )
    us_ctc_calc = calculate_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "taxpayer_profile": {"age": 35, "filing_status": "single", "qualifying_children_under_17": 2},
            "w2_wages": 70_000.0,
        },
        country="US",
    )["selected_regime_result"]["total_tax_liability"]
    assert us_ctc_audit["financial_impact"]["correct_optimal_tax"] == us_ctc_calc == 2_170.0

    # Gap A4: AU FY 2025-26 age=68, sapto_eligible=True audit matches calculate_taxes
    au_sapto_audit = audit_past_return(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "taxpayer_profile": {"age": 68, "sapto_eligible": True},
            "lodged_return": {"reported_salary": 35_000.0},
            "ato_prefill_and_records": {"stp_salary": 35_000.0},
        },
        country="AU",
    )
    au_sapto_calc = calculate_taxes(
        {
            "country": "AU",
            "financial_year": "2025-26",
            "taxpayer_profile": {"age": 68, "sapto_eligible": True},
            "salary": {"gross_salary": 35_000.0},
        },
        country="AU",
    )["selected_regime_result"]["total_tax_liability"]
    assert au_sapto_audit["financial_impact"]["correct_optimal_tax"] == au_sapto_calc == 0.0

    # Gap B: US C-Corp net-loss meals_deducted_100pct=True -> underpaid_tax_due == 0.0
    us_cc_loss = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "entity_type": "c_corp",
            "filed_return": {
                "entity_type": "c_corp",
                "gross_revenue": 40_000.0,
                "operating_expenses": 180_000.0,
                "meals_expense": 10_000.0,
                "meals_deducted_100pct": True,
            },
            "irs_transcript_and_records": {"gross_revenue": 40_000.0, "operating_expenses": 180_000.0},
        },
        country="US",
    )
    assert us_cc_loss["financial_impact"]["correct_optimal_tax"] == 0.0
    assert us_cc_loss["financial_impact"]["underpaid_tax_due"] == 0.0
    meals_disc = next(d for d in us_cc_loss["discrepancies"] if d["id"] == "us_ccorp_meals_274n_overclaim")
    assert meals_disc["tax_impact_usd"] == 0.0

    # Profitable C-Corp still detects exact 21% tax impact on 50% meals disallowance
    us_cc_profit = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "entity_type": "c_corp",
            "filed_return": {
                "entity_type": "c_corp",
                "gross_revenue": 200_000.0,
                "operating_expenses": 100_000.0,
                "meals_expense": 10_000.0,
                "meals_deducted_100pct": True,
            },
            "irs_transcript_and_records": {"gross_revenue": 200_000.0, "operating_expenses": 100_000.0},
        },
        country="US",
    )
    assert us_cc_profit["financial_impact"]["underpaid_tax_due"] == 1_050.0

    # Gap D: IN audit reads ais_stcg_111a alongside ais_ltcg_112a even if ais_capital_gains=0.0
    in_stcg = audit_past_return(
        {
            "country": "IN",
            "assessment_year": "2027-28",
            "filed_itr": {
                "regime_chosen": "new",
                "reported_gross_salary": 1_400_000.0,
                "reported_capital_gains": 0.0,
                "tax_paid_claimed": 80_000.0,
            },
            "actual_truth_or_ais": {
                "form16_gross_salary": 1_400_000.0,
                "ais_capital_gains": 0.0,
                "ais_stcg_111a": 200_000.0,
                "ais_ltcg_112a": 300_000.0,
                "form26as_total_tds": 80_000.0,
            },
        },
        country="IN",
    )
    assert in_stcg["financial_impact"]["correct_optimal_tax"] == 146_250
    assert in_stcg["financial_impact"]["additional_tax_due"] == 64_350
    assert any(d["id"] == "omitted_ais_capital_gains" for d in in_stcg["discrepancies"])


def test_tier5_iter4_ccorp_meals_with_filed_tax_and_business_audits() -> None:
    """Gap 2 regression: C-Corp 100% meals disallowance must not double-count or trigger false 1120 shortfall."""
    cc_filed = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "entity_type": "c_corp",
            "filed_return": {
                "entity_type": "c_corp",
                "gross_revenue": 200_000.0,
                "operating_expenses": 100_000.0,
                "meals_expense": 10_000.0,
                "meals_deducted_100pct": True,
                "tax_liability_filed": 18_900.0,
            },
            "irs_transcript_and_records": {
                "gross_revenue": 200_000.0,
                "operating_expenses": 100_000.0,
            },
        },
        country="US",
    )
    assert cc_filed["financial_impact"]["underpaid_tax_due"] == 1_050.0
    assert cc_filed["financial_impact"]["additional_tax_due"] == 1_050.0
    disc_ids = {d["id"] for d in cc_filed["discrepancies"]}
    assert "us_ccorp_meals_274n_overclaim" in disc_ids
    assert "us_ccorp_1120_tax_shortfall" not in disc_ids

    # Genuine math shortfall on Form 1120 still fires when tax_liability_filed < modeled filed tax
    cc_shortfall = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "entity_type": "c_corp",
            "filed_return": {
                "entity_type": "c_corp",
                "gross_revenue": 200_000.0,
                "operating_expenses": 100_000.0,
                "meals_expense": 10_000.0,
                "meals_deducted_100pct": True,
                "tax_liability_filed": 10_000.0,
            },
            "irs_transcript_and_records": {
                "gross_revenue": 200_000.0,
                "operating_expenses": 100_000.0,
            },
        },
        country="US",
    )
    shortfall_ids = {d["id"] for d in cc_shortfall["discrepancies"]}
    assert "us_ccorp_meals_274n_overclaim" in shortfall_ids
    assert "us_ccorp_1120_tax_shortfall" in shortfall_ids
    assert cc_shortfall["financial_impact"]["underpaid_tax_due"] == 9_950.0

    # Net-loss C-Corp with meals_deducted_100pct=True remains 0.0 underpaid tax
    cc_loss = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "entity_type": "c_corp",
            "filed_return": {
                "entity_type": "c_corp",
                "gross_revenue": 40_000.0,
                "operating_expenses": 180_000.0,
                "meals_expense": 10_000.0,
                "meals_deducted_100pct": True,
                "tax_liability_filed": 0.0,
            },
            "irs_transcript_and_records": {
                "gross_revenue": 40_000.0,
                "operating_expenses": 180_000.0,
            },
        },
        country="US",
    )
    assert cc_loss["financial_impact"]["underpaid_tax_due"] == 0.0


def test_tier5_iter6_parity_regressions() -> None:
    """Tier-5 Iter6 regressions: US sole_prop regular_business_profit & tds_salary, IN AIS CG dict/empty, US verified_itemized_deductions."""
    # Gap 1: US sole_proprietor regular_business_profit when nec_1099_income defaults to 0.0
    us_sp = calculate_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "entity_type": "sole_proprietor",
            "taxpayer_profile": {"entity_type": "sole_proprietor"},
            "business_profession": {
                "entity_type": "sole_proprietor",
                "nec_1099_income": 0.0,
                "regular_business_profit": 80_000.0,
            },
        },
        country="US",
    )
    assert us_sp["new_regime"]["total_tax_liability"] == 16_647.46
    assert us_sp["old_regime"]["total_tax_liability"] == 19_100.92

    # Gap 2: US federal_withheld=0.0 falls back to tds_salary
    us_wh = calculate_taxes(
        {
            "country": "US",
            "tax_year": "2026",
            "salary": {"gross_salary": 100_000.0},
            "taxes_paid": {"federal_withheld": 0.0, "tds_salary": 15_000.0},
        },
        country="US",
    )
    assert us_wh["selected_regime_result"]["taxes_paid_total"] == 15_000.0
    assert us_wh["selected_regime_result"]["net_tax_payable"] == 0.0

    # Gap 4: IN AIS CG dict with *_post_jul23 keys & empty {} fallback
    in_post = audit_past_return(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1_200_000.0},
            "actual_truth_or_ais": {
                "form16_gross_salary": 1_200_000.0,
                "ais_capital_gains": {"stcg_111a_post_jul23": 200_000.0, "ltcg_112a_post_jul23": 300_000.0},
            },
        },
        country="IN",
    )
    assert in_post["financial_impact"]["correct_optimal_tax"] == 64_350
    assert any(d["id"] == "omitted_ais_capital_gains" for d in in_post["discrepancies"])

    in_empty = audit_past_return(
        {
            "country": "IN",
            "assessment_year": "2026-27",
            "filed_itr": {"regime_chosen": "new", "reported_gross_salary": 1_200_000.0},
            "actual_truth_or_ais": {
                "form16_gross_salary": 1_200_000.0,
                "ais_capital_gains": {},
                "ais_stcg_111a": 200_000.0,
                "ais_ltcg_112a": 300_000.0,
            },
        },
        country="IN",
    )
    assert in_empty["financial_impact"]["correct_optimal_tax"] == 64_350
    assert any(d["id"] == "omitted_ais_capital_gains" for d in in_empty["discrepancies"])

    # Gap 5: US SALT with verified_itemized_deductions (no double SALT excess subtraction)
    us_ver = audit_past_return(
        {
            "country": "US",
            "tax_year": "2026",
            "filing_status": "single",
            "filed_return": {
                "reported_w2_wages": 250_000.0,
                "salt_paid": 60_000.0,
                "itemized_deductions": 65_000.0,
            },
            "irs_transcript_and_records": {
                "w2_wages": 250_000.0,
                "verified_itemized_deductions": 30_000.0,
            },
        },
        country="US",
    )
    assert us_ver["financial_impact"]["tax_as_filed"] == 37_448.0
    assert us_ver["financial_impact"]["correct_optimal_tax"] == 47_306.0
    assert us_ver["financial_impact"]["underpaid_tax_due"] == 9_858.0
    assert any(d["id"] == "us_salt_cap_exceeded" for d in us_ver["discrepancies"])


if __name__ == "__main__":
    test_fns = [obj for name, obj in sorted(globals().items()) if name.startswith("test_") and callable(obj)]
    for fn in test_fns:
        fn()
    print(f"PASSED {len(test_fns)}/{len(test_fns)} tax_engine test suites (100% green).")

