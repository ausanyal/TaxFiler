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
    assert {c["code"] for c in countries} == {"IN", "US"}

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


if __name__ == "__main__":
    test_fns = [obj for name, obj in sorted(globals().items()) if name.startswith("test_") and callable(obj)]
    for fn in test_fns:
        fn()
    print(f"PASSED {len(test_fns)}/{len(test_fns)} tax_engine test suites (100% green).")

