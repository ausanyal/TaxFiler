"""Proactive Indian Tax Optimizer & Section 6 Residential Status Engine (`optimizer.py`).

Uses 100% deterministic counterfactual calls to `calculator.calculate()` to compute:
- Exact ₹ annual tax saved per deduction/restructuring lever
- Exact Regime Break-Even deduction threshold via binary search
- LTCG ₹1.25L annual tax-gain harvesting & STCL/LTCL tax-loss harvesting math
- Salary CTC restructuring tips (14% Employer NPS 80CCD(2) in New Regime!)
- Section 6 Residential Status (ROR / RNOR / NRI) & US RSU / Schedule FA / Form 67 DTAA guidance
- Interactive What-If scenario simulations
"""

from __future__ import annotations

import copy
from typing import Any

from ...schemas import (
    AY_TO_FY,
    _is_mapping_or_model,
    _non_neg,
    _num,
    coerce_plain_dict,
    normalize_assessment_year,
    normalize_india_tax_input,
    parse_bool_flag,
    parse_optional_bool,
    to_plain_dict,
)
from .calculator import calculate, round_288, round_rupee


def _compute_breakeven_old_deductions(raw_payload: dict[str, Any], baseline: dict[str, Any]) -> dict[str, Any]:
    """Binary-search exact total Old Regime deductions needed for Old Regime tax <= New Regime tax."""
    ent = str(baseline.get("entity_type") or "").lower()
    if ent in ("domestic_company", "company", "partnership_firm", "partnership", "firm_llp", "llp"):
        return {
            "old_already_beats_or_ties_new": baseline["old_regime"]["total_tax_liability"] <= baseline["new_regime"]["total_tax_liability"],
            "additional_deductions_needed_for_old_to_beat_new": 0,
            "breakeven_total_deductions": 0,
            "current_old_deductions": 0,
            "explanation": f"Entity type '{ent}' uses corporate/firm tax schedules rather than individual Old/New Chapter VI-A break-even.",
        }

    new_tax = baseline["new_regime"]["total_tax_liability"]
    old_tax = baseline["old_regime"]["total_tax_liability"]
    current_old_ded = (
        baseline["old_regime"]["chapter_via_deductions"]
        + baseline["old_regime"].get("salary_breakdown", {}).get("hra_exemption", 0)
        + baseline["old_regime"].get("house_property_breakdown", {}).get("self_occupied_interest_allowed", 0)
    )

    if old_tax <= new_tax:
        return {
            "old_already_beats_or_ties_new": True,
            "additional_deductions_needed_for_old_to_beat_new": 0,
            "breakeven_total_deductions": round_rupee(current_old_ded),
            "current_old_deductions": round_rupee(current_old_ded),
            "explanation": (
                f"Old Regime already saves ₹{new_tax - old_tax:,} at your current "
                f"₹{round_rupee(current_old_ded):,} of deductions/exemptions."
            ),
        }

    gross_normal = baseline["old_regime"]["gross_total_income"]
    if new_tax == 0 and old_tax > 0:
        # Need Old Regime normal taxable income <= ₹5,00,000 for Sec 87A rebate
        needed_extra = max(0.0, baseline["old_regime"]["normal_taxable_income"] - 500_000.0)
        breakeven_total = current_old_ded + needed_extra
        return {
            "old_already_beats_or_ties_new": False,
            "additional_deductions_needed_for_old_to_beat_new": round_288(needed_extra),
            "breakeven_total_deductions": round_288(breakeven_total),
            "current_old_deductions": round_rupee(current_old_ded),
            "explanation": (
                f"New Regime tax is ₹0 via Section 87A rebate. Old Regime would need ₹{round_288(needed_extra):,} "
                f"more deductions (total ₹{round_288(breakeven_total):,}) to bring taxable income to ₹5,00,000."
            ),
        }

    lo = 0.0
    hi = max(1_000_000.0, float(gross_normal))
    for _ in range(28):
        mid = (lo + hi) / 2.0
        probe = copy.deepcopy(raw_payload)
        probe_ded = coerce_plain_dict(probe.get("deductions"))
        probe_ded["other_deductions"] = _non_neg(probe_ded.get("other_deductions", 0.0)) + mid
        probe["deductions"] = probe_ded
        res_mid = calculate(probe)
        if res_mid["old_regime"]["total_tax_liability"] <= new_tax:
            hi = mid
        else:
            lo = mid

    needed_extra = round_288(hi)
    breakeven_total = round_288(current_old_ded + needed_extra)
    return {
        "old_already_beats_or_ties_new": False,
        "additional_deductions_needed_for_old_to_beat_new": needed_extra,
        "breakeven_total_deductions": breakeven_total,
        "current_old_deductions": round_rupee(current_old_ded),
        "explanation": (
            f"You currently claim ₹{round_rupee(current_old_ded):,} in Old Regime deductions/exemptions. "
            f"You would need ₹{needed_extra:,} MORE deductions (total ₹{breakeven_total:,}) for Old Regime to beat New Regime."
        ),
    }


def _compute_capital_gains_harvesting(
    inp_ay: str,
    baseline: dict[str, Any],
    portfolio: dict[str, Any],
) -> dict[str, Any]:
    """Compute annual ₹1.25L LTCG tax-gain harvesting & STCL/LTCL tax-loss harvesting savings."""
    cg_b = baseline["selected_regime_result"]["capital_gains_breakdown"]
    ltcg_limit = 100_000 if inp_ay == "2024-25" else 125_000
    ltcg_rate = 0.10 if inp_ay == "2024-25" else 0.125
    stcg_rate = 0.15 if inp_ay == "2024-25" else 0.20

    realized_ltcg = _non_neg(portfolio.get("realized_ltcg_ytd", cg_b["ltcg_112a_gross"]))
    realized_stcg = _non_neg(portfolio.get("realized_stcg_ytd", cg_b["stcg_111a_taxable"]))

    used_headroom = min(float(ltcg_limit), realized_ltcg)
    remaining_headroom = max(0.0, float(ltcg_limit) - used_headroom)

    has_unrealized_ltcg_input = "unrealized_ltcg_equity" in portfolio
    unrealized_ltcg = _non_neg(portfolio.get("unrealized_ltcg_equity", remaining_headroom))
    harvestable_gain = min(remaining_headroom, unrealized_ltcg) if has_unrealized_ltcg_input else remaining_headroom
    tax_saved_gain_harvest = round_rupee(harvestable_gain * ltcg_rate * 1.04)

    unrealized_stcl = _non_neg(portfolio.get("unrealized_stcl", portfolio.get("unrealized_stcg_loss", 0.0)))
    unrealized_ltcl = _non_neg(portfolio.get("unrealized_ltcl", 0.0))

    # Tax-loss harvesting: STCL offsets 20% STCG first, then 12.5% taxable LTCG; LTCL offsets 12.5% taxable LTCG only
    taxable_ltcg_above_exempt = max(0.0, realized_ltcg - float(ltcg_limit))
    ltcl_used_on_ltcg = min(unrealized_ltcl, taxable_ltcg_above_exempt)
    rem_taxable_ltcg = taxable_ltcg_above_exempt - ltcl_used_on_ltcg

    stcl_used_on_stcg = min(unrealized_stcl, realized_stcg)
    rem_stcl = unrealized_stcl - stcl_used_on_stcg
    stcl_used_on_ltcg = min(rem_stcl, rem_taxable_ltcg)

    loss_harvest_tax_saved = round_rupee(
        (stcl_used_on_stcg * stcg_rate + (ltcl_used_on_ltcg + stcl_used_on_ltcg) * ltcg_rate) * 1.04
    )

    action_plan: list[str] = []
    if remaining_headroom > 0:
        action_plan.append(
            f"Tax-Gain Harvesting (Sec 112A): You have ₹{round_rupee(remaining_headroom):,} of unused tax-free LTCG quota before 31 March! "
            f"Sell long-term equity/MF units (>12 months holding) with ₹{round_rupee(harvestable_gain):,} profit and buy them back next trading day to step up cost basis and save ₹{tax_saved_gain_harvest:,} in future LTCG tax."
        )
    else:
        action_plan.append(
            f"Your full ₹{ltcg_limit:,} annual Section 112A tax-free LTCG exemption is already utilized this year!"
        )
    if loss_harvest_tax_saved > 0:
        action_plan.append(
            f"Tax-Loss Harvesting (Sec 70): Realizing ₹{round_rupee(stcl_used_on_stcg + ltcl_used_on_ltcg + stcl_used_on_ltcg):,} of unrealized portfolio losses before 31 March directly cuts this year's Capital Gains tax bill by ₹{loss_harvest_tax_saved:,}!"
        )

    return {
        "ltcg_exemption_limit": ltcg_limit,
        "realized_ltcg_used": round_rupee(used_headroom),
        "ltcg_used": round_rupee(used_headroom),
        "remaining_tax_free_ltcg_headroom": round_rupee(remaining_headroom),
        "harvestable_tax_free_gain": round_rupee(harvestable_gain),
        "annual_tax_saved_via_gain_harvesting": tax_saved_gain_harvest,
        "tax_saved_by_harvesting_ltcg": tax_saved_gain_harvest,
        "tax_loss_harvesting_offset": round_rupee(stcl_used_on_stcg + stcl_used_on_ltcg + ltcl_used_on_ltcg),
        "tax_saved_via_loss_harvesting": loss_harvest_tax_saved,
        "loss_harvesting_offset_tax_saved": loss_harvest_tax_saved,
        "explanation": " ".join(action_plan),
        "action_plan": action_plan,
    }


def _pick_residency(dicts: tuple[dict[str, Any], ...], *keys: str, default: Any = None) -> Any:
    for key in keys:
        for d in dicts:
            if key in d and d[key] is not None:
                return d[key]
    return default


def _unpack_residency_dicts(raw: dict[str, Any]) -> tuple[dict[str, Any], ...]:
    parts: list[dict[str, Any]] = [raw]
    for container_key in ("residency", "taxpayer_profile"):
        sub = raw.get(container_key)
        if sub is not None and not isinstance(sub, (str, bytes, int, float, bool, list, tuple, set)):
            try:
                parts.append(to_plain_dict(sub))
            except TypeError:
                pass
    return tuple(parts)


def evaluate_residential_status(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Deterministic Section 6 Indian Residential Status (`ROR`, `RNOR`, `NRI`) calculator."""
    raw = to_plain_dict(payload)
    dicts = _unpack_residency_dicts(raw)
    ay = normalize_assessment_year(_pick_residency(dicts, "assessment_year", "ay"), default="2026-27")
    fy = AY_TO_FY[ay]

    days_cur = int(
        _non_neg(
            _pick_residency(dicts, "days_in_india_current_fy", "days_current_fy", "days_in_india", default=200)
        )
    )
    days_prev4 = int(
        _non_neg(_pick_residency(dicts, "days_in_india_preceding_4_fys", "days_in_india_prev_4_fys", default=730))
    )
    days_prev7 = int(
        _non_neg(_pick_residency(dicts, "days_in_india_preceding_7_fys", "days_in_india_prev_7_fys", default=1200))
    )

    res_2_flag_raw = _pick_residency(dicts, "resident_in_2_of_10_preceding_fys", default=None)
    res_2_parsed = parse_optional_bool(res_2_flag_raw)
    if res_2_parsed is not None:
        res_2_of_10 = res_2_parsed
        res_years_10 = 2 if res_2_parsed else 0
    else:
        res_years_raw = _pick_residency(dicts, "resident_years_in_prev_10_fys", default=None)
        if res_years_raw is None:
            res_2_of_10 = True
            res_years_10 = 2
        elif isinstance(res_years_raw, bool):
            res_2_of_10 = res_years_raw
            res_years_10 = 2 if res_years_raw else 0
        else:
            res_years_10 = int(_non_neg(res_years_raw))
            res_2_of_10 = res_years_10 >= 2

    is_citizen_or_pio = parse_bool_flag(
        _pick_residency(dicts, "is_indian_citizen_or_pio", "indian_citizen_or_pio", default=True),
        default=True,
    )
    is_indian_citizen = parse_bool_flag(
        _pick_residency(dicts, "is_indian_citizen", default=is_citizen_or_pio),
        default=is_citizen_or_pio,
    )
    left_for_emp_or_crew = parse_bool_flag(
        _pick_residency(dicts, "left_india_for_employment_or_crew", "left_india_for_employment", default=False),
        default=False,
    )
    visiting_from_abroad = parse_bool_flag(
        _pick_residency(dicts, "visiting_india_from_abroad", "visiting_india", default=False),
        default=False,
    )

    indian_income = _non_neg(_pick_residency(dicts, "indian_income", "india_sourced_income", default=0.0))
    exceeds_flag = _pick_residency(
        dicts, "india_sourced_income_exceeds_15l", "indian_income_exceeds_15l", default=None
    )
    exceeds_15l = parse_bool_flag(exceeds_flag, default=False) or (indian_income > 1_500_000.0)
    tax_liable_elsewhere = parse_bool_flag(
        _pick_residency(dicts, "tax_liable_in_any_other_country", "liable_to_tax_abroad", default=True),
        default=True,
    )

    rules_triggered: list[str] = []
    is_resident = False
    deemed_rnor = False

    if days_cur >= 182:
        is_resident = True
        rules_triggered.append(
            f"Section 6(1)(a): Stayed in India for {days_cur} days (>= 182 days) during FY {fy}."
        )
    else:
        if is_indian_citizen and left_for_emp_or_crew:
            rules_triggered.append(
                "Explanation 1(a) to Sec 6(1): Indian citizen leaving India for overseas employment/ship crew — 60-day rule replaced by 182-day rule."
            )
        elif is_citizen_or_pio and visiting_from_abroad:
            if exceeds_15l and days_cur >= 120 and days_prev4 >= 365:
                is_resident = True
                deemed_rnor = True
                rules_triggered.append(
                    f"Explanation 1(b) to Sec 6(1) & Sec 6(6)(c): Citizen/PIO visiting India with Indian income > ₹15L and stay of {days_cur} days (>= 120, < 182) + {days_prev4} days in 4 preceding FYs (>= 365) -> Deemed RNOR."
                )
            else:
                rules_triggered.append(
                    "Explanation 1(b) to Sec 6(1): Citizen/PIO visiting India from abroad — standard 60-day rule does not apply."
                )
        elif days_cur >= 60 and days_prev4 >= 365:
            is_resident = True
            rules_triggered.append(
                f"Section 6(1)(c): Stayed {days_cur} days (>= 60) in FY {fy} and {days_prev4} days (>= 365) across 4 preceding FYs."
            )

        # Deemed Resident u/s 6(1A)
        if not is_resident and is_indian_citizen and exceeds_15l and not tax_liable_elsewhere:
            is_resident = True
            deemed_rnor = True
            rules_triggered.append(
                "Section 6(1A) & 6(6)(d): Indian citizen with Indian-sourced income > ₹15L not liable to tax in any other country -> Deemed Resident (RNOR)."
            )

    if not is_resident:
        status = "NRI"
        status_full = "Non-Resident Indian (NRI)"
        rules_triggered.append(f"Did not meet Section 6(1) or 6(1A) residency thresholds for FY {fy}.")
        tax_scope = {
            "indian_income": "Taxable in India (income received or accruing/arising in India).",
            "foreign_income": "NOT taxable in India (e.g., overseas salary, US RSU dividends/gains held abroad).",
            "schedule_fa_required": False,
            "form_67_dtaa_applicable": False,
            "sec_87a_rebate_eligible": False,
        }
        checklist = [
            "File ITR-2 (or ITR-3 if business income); NRIs cannot use ITR-1 or ITR-4.",
            "Section 87A tax rebate (₹60k / ₹25k) and Senior Citizen higher basic exemption do NOT apply to NRIs.",
            "Convert resident bank accounts to NRO/NRE under FEMA and claim DTAA lower TDS on NRO interest if applicable.",
        ]
    elif deemed_rnor or not (res_2_of_10 and days_prev7 >= 730):
        status = "RNOR"
        status_full = "Resident but Not Ordinarily Resident (RNOR)"
        if not deemed_rnor:
            rules_triggered.append(
                f"Section 6(6)(a): Resident, but did NOT satisfy both ROR conditions (2/10 FYs resident={res_2_of_10}, preceding 7 FYs days={days_prev7} vs 730) -> RNOR."
            )
        tax_scope = {
            "indian_income": "Taxable in India (eligible for Sec 87A rebate like ROR!).",
            "foreign_income": "EXEMPT in India unless derived from a business controlled in or profession set up in India!",
            "schedule_fa_required": False,
            "form_67_dtaa_applicable": False,
            "sec_87a_rebate_eligible": True,
        }
        checklist = [
            "RNOR Golden Tax Shield: Foreign dividends, overseas bank interest, and capital gains on foreign US stocks/RSUs sold abroad are NOT taxable in India during RNOR years!",
            "Schedule FA (Foreign Assets disclosure) is NOT required for RNOR (only ROR), though ITR-2/ITR-3 is required instead of ITR-1.",
            "You ARE eligible for Resident slab benefits and Section 87A rebate on Indian income.",
        ]
    else:
        status = "ROR"
        status_full = "Resident and Ordinarily Resident (ROR)"
        rules_triggered.append(
            f"Section 6(6)(a): Resident in >= 2 of 10 preceding FYs and stayed {days_prev7} days (>= 730) in 7 preceding FYs -> ROR."
        )
        tax_scope = {
            "indian_income": "Fully taxable in India.",
            "foreign_income": "Worldwide / Global income is taxable in India u/s 5(1)(c) (claim DTAA Foreign Tax Credit via Form 67!).",
            "schedule_fa_required": True,
            "form_67_dtaa_applicable": True,
            "sec_87a_rebate_eligible": True,
        }
        checklist = [
            "Mandatory Schedule FA (ITR-2/ITR-3): Disclose ALL foreign bank accounts, US RSUs/ESPP, and foreign custodial accounts held at ANY point during the Calendar Year (Jan 1 – Dec 31) to avoid ₹10 Lakh Black Money Act penalty!",
            "File Form 67 online BEFORE filing ITR to claim Foreign Tax Credit (FTC) under India-US DTAA Article 25 for 25% US dividend tax withheld.",
            "Use SBI Telegraphic Transfer Buying Rate (TTBR) as of the last day of the month preceding the income/dividend month per Rule 115.",
        ]

    return {
        "country": "IN",
        "assessment_year": ay,
        "financial_year": fy,
        "status": status,
        "status_full": status_full,
        "category_title": status_full,
        "section": "Section 6",
        "days_in_india_current_fy": days_cur,
        "days_in_india_prev_4_fys": days_prev4,
        "days_in_india_prev_7_fys": days_prev7,
        "resident_years_in_prev_10_fys": res_years_10,
        "rule_triggered": rules_triggered[0] if rules_triggered else "Section 6",
        "rules_triggered": rules_triggered,
        "taxable_scope": tax_scope,
        "tax_scope_summary": f"{tax_scope['indian_income']} {tax_scope['foreign_income']}",
        "schedule_fa_required": tax_scope["schedule_fa_required"],
        "dtaa_form_67_eligible": tax_scope["form_67_dtaa_applicable"],
        "plain_english": f"Under Section 6 for FY {fy} (AY {ay}), your status is {status_full}. {tax_scope['foreign_income']}",
        "checklist": checklist,
    }


def optimize(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Generate ranked deterministic tax optimization recommendations, break-even, and What-If scenarios."""
    raw = to_plain_dict(payload)
    inp = normalize_india_tax_input(raw)
    baseline = calculate(raw)

    best_base_tax = min(
        baseline["new_regime"]["total_tax_liability"],
        baseline["old_regime"]["total_tax_liability"],
    )
    selected_base_tax = baseline["selected_regime_result"]["total_tax_liability"]

    bp = inp.business_profession
    ent_norm = (bp.entity_type or inp.taxpayer_profile.entity_type or str(baseline.get("entity_type") or "individual")).strip().lower()
    is_corp_or_firm = ent_norm in ("domestic_company", "company", "partnership_firm", "partnership", "firm_llp", "llp")

    recommendations: list[dict[str, Any]] = []

    def _eval_counterfactual(mutated_raw: dict[str, Any], target_regime: str | None = None) -> int:
        res = calculate(mutated_raw)
        if target_regime in ("new", "old"):
            return res[f"{target_regime}_regime"]["total_tax_liability"]
        return min(res["new_regime"]["total_tax_liability"], res["old_regime"]["total_tax_liability"])

    sal_base = inp.salary.basic_salary + inp.salary.dearness_allowance
    if sal_base <= 0 and inp.salary.gross_salary > 0:
        sal_base = inp.salary.gross_salary * 0.50
    max_nps2_new = sal_base * (0.14 if inp.assessment_year != "2024-25" else 0.10)
    cur_nps2 = inp.deductions.sec_80ccd_2
    cur_80c = min(150_000.0, inp.deductions.sec_80c)
    cur_nps1b = min(50_000.0, inp.deductions.sec_80ccd_1b)
    self_cap_80d = 50_000.0 if inp.taxpayer_profile.age >= 60 else 25_000.0
    par_cap_80d = 50_000.0 if inp.deductions.parents_senior else 25_000.0

    # 1. Regime Switch Check (if user forced suboptimal preferred_regime — Individuals/HUFs u/s 115BAC)
    if not is_corp_or_firm and selected_base_tax > best_base_tax:
        save_switch = selected_base_tax - best_base_tax
        recommendations.append(
            {
                "id": "switch_to_optimal_regime",
                "title": f"Switch to {baseline['recommended_regime'].upper()} Tax Regime",
                "section": "Section 115BAC",
                "applicable_regime": baseline["recommended_regime"],
                "regime_applicable": baseline["recommended_regime"],
                "current_amount": 0,
                "max_limit": 0,
                "headroom": 0,
                "recommended_additional_investment": 0,
                "additional_investment_needed": 0,
                "annual_tax_saved": save_switch,
                "priority": "high",
                "difficulty": "easy",
                "plain_english": f"Switching from {inp.taxpayer_profile.preferred_regime.upper()} to {baseline['recommended_regime'].upper()} Regime saves ₹{save_switch:,} immediately with zero extra investment.",
                "eligibility_conditions": [
                    "Salaried taxpayers can switch regimes every year before the Sec 139(1) due date; business/profession filers (ITR-3/ITR-4) may switch back once via Form 10-IEA."
                ],
                "action_steps": [
                    f"Select '{baseline['recommended_regime'].upper()} Regime' in your employer payroll portal and when filing {baseline['itr_form_recommendation']['form']}."
                ],
                "source_ref": "tax_data/in/tax_knowledge_base.json#sec_115bac",
            }
        )

    # 2. Employer NPS u/s 80CCD(2) — Works in BOTH New Regime (14%) & Old Regime! (Individuals only)
    if not is_corp_or_firm and max_nps2_new - cur_nps2 >= 1_000 and inp.salary.gross_salary > 0:
        probe_nps2 = copy.deepcopy(raw)
        raw_p_sal = probe_nps2.get("salary")
        p_sal = (
            to_plain_dict(raw_p_sal)
            if _is_mapping_or_model(raw_p_sal)
            else {"gross_salary": _non_neg(raw_p_sal)}
        )
        if p_sal.get("basic_salary") is None and p_sal.get("basic_plus_da") is None:
            p_sal["basic_salary"] = sal_base
        probe_nps2["salary"] = p_sal
        p_ded = coerce_plain_dict(probe_nps2.get("deductions"))
        p_ded["sec_80ccd_2"] = max_nps2_new
        probe_nps2["deductions"] = p_ded
        cf_tax = _eval_counterfactual(probe_nps2)
        saved = max(0, best_base_tax - cf_tax)
        if saved > 0:
            headroom_nps2 = round_rupee(max_nps2_new - cur_nps2)
            recommendations.append(
                {
                    "id": "employer_nps_80ccd2",
                    "title": "Restructure CTC for 14% Employer NPS u/s 80CCD(2)",
                    "section": "Section 80CCD(2)",
                    "applicable_regime": "both",
                    "regime_applicable": "both",
                    "current_amount": round_rupee(cur_nps2),
                    "max_limit": round_rupee(max_nps2_new),
                    "headroom": headroom_nps2,
                    "recommended_additional_investment": headroom_nps2,
                    "additional_investment_needed": headroom_nps2,
                    "annual_tax_saved": saved,
                    "priority": "high",
                    "difficulty": "medium",
                    "plain_english": (
                        f"Unlike 80C/80D, Employer NPS u/s 80CCD(2) up to 14% of Basic+DA (₹{round_rupee(max_nps2_new):,}) "
                        f"is deductible EVEN IN THE NEW REGIME — saving you ₹{saved:,}/year!"
                    ),
                    "eligibility_conditions": [
                        "Must be contributed directly by your employer via payroll CTC into your NPS Tier-I PRAN (not personal eNPS).",
                        "New Regime allows up to 14% of Basic + DA (10% private in Old Regime), within ₹7.50L combined EPF+NPS+Superannuation cap u/s 17(2)(vii).",
                    ],
                    "action_steps": [
                        "Ask HR/Payroll to enable Corporate NPS Tier-I under your flexible CTC basket (up to 14% of Basic+DA).",
                        "Ensure it reflects under Section 80CCD(2) in Form 16 Part B.",
                    ],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_80ccd_2",
                }
            )

    # 3. Individual Old-Regime Levers + Combined Old-Regime Unlock Check (Individuals only)
    if not is_corp_or_firm and 150_000.0 - cur_80c >= 1_000:
        probe_80c = copy.deepcopy(raw)
        d = coerce_plain_dict(probe_80c.get("deductions"))
        d["sec_80c"] = 150_000.0
        probe_80c["deductions"] = d
        saved_80c_old = max(0, baseline["old_regime"]["total_tax_liability"] - _eval_counterfactual(probe_80c, "old"))
        saved_80c_best = max(0, best_base_tax - _eval_counterfactual(probe_80c))
        eff_saved = saved_80c_best if saved_80c_best > 0 else saved_80c_old
        if eff_saved > 0:
            hr_80c = round_rupee(150_000.0 - cur_80c)
            recommendations.append(
                {
                    "id": "max_out_80c",
                    "title": "Max Out ₹1.50L Section 80C Limit (ELSS / PPF / EPF)",
                    "section": "Section 80C",
                    "applicable_regime": "old",
                    "regime_applicable": "old",
                    "current_amount": round_rupee(cur_80c),
                    "max_limit": 150_000,
                    "headroom": hr_80c,
                    "recommended_additional_investment": hr_80c,
                    "additional_investment_needed": hr_80c,
                    "annual_tax_saved": saved_80c_best,
                    "tax_saved_within_old_regime": saved_80c_old,
                    "priority": "high" if saved_80c_best > 0 else "low",
                    "difficulty": "easy",
                    "plain_english": (
                        f"Investing remaining ₹{hr_80c:,} in ELSS/PPF saves ₹{saved_80c_best:,} overall "
                        if saved_80c_best > 0
                        else f"Reduces Old Regime tax by ₹{saved_80c_old:,}, though New Regime remains cheaper unless combined with HRA/Home Loan."
                    ),
                    "eligibility_conditions": [
                        "Available ONLY under the Old Tax Regime (not deductible in Sec 115BAC New Regime).",
                        "Combined cap u/s 80CCE (80C + 80CCC + 80CCD(1)) is ₹1,50,000 per FY across EPF, PPF, ELSS, term life, tuition fees, and home loan principal.",
                    ],
                    "action_steps": [
                        "Check existing EPF, term life insurance, children tuition fees, and home loan principal first.",
                        f"Invest only the remaining ₹{hr_80c:,} gap in low-cost Nifty 50 ELSS Tax Saver MF (shortest 3-year lock-in) or PPF before 31 March.",
                    ],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_80c_80ccd1b",
                }
            )

    if not is_corp_or_firm and 50_000.0 - cur_nps1b >= 1_000:
        probe_1b = copy.deepcopy(raw)
        d = coerce_plain_dict(probe_1b.get("deductions"))
        d["sec_80ccd_1b"] = 50_000.0
        probe_1b["deductions"] = d
        saved_1b_best = max(0, best_base_tax - _eval_counterfactual(probe_1b))
        saved_1b_old = max(0, baseline["old_regime"]["total_tax_liability"] - _eval_counterfactual(probe_1b, "old"))
        if saved_1b_best > 0 or saved_1b_old > 0:
            hr_1b = round_rupee(50_000.0 - cur_nps1b)
            recommendations.append(
                {
                    "id": "self_nps_80ccd1b",
                    "title": "Additional ₹50,000 Self NPS Deduction u/s 80CCD(1B)",
                    "section": "Section 80CCD(1B)",
                    "applicable_regime": "old",
                    "regime_applicable": "old",
                    "current_amount": round_rupee(cur_nps1b),
                    "max_limit": 50_000,
                    "headroom": hr_1b,
                    "recommended_additional_investment": hr_1b,
                    "additional_investment_needed": hr_1b,
                    "annual_tax_saved": saved_1b_best,
                    "tax_saved_within_old_regime": saved_1b_old,
                    "priority": "medium" if saved_1b_best > 0 else "low",
                    "difficulty": "easy",
                    "plain_english": (
                        f"Voluntary ₹{hr_1b:,} NPS Tier-I contribution saves ₹{saved_1b_best:,} over & above ₹1.5L 80C!"
                        if saved_1b_best > 0
                        else f"Cuts Old Regime tax by ₹{saved_1b_old:,} (only beneficial if switching to Old Regime)."
                    ),
                    "eligibility_conditions": [
                        "Available ONLY under the Old Tax Regime over and above the ₹1.50L Sec 80C ceiling.",
                        "Contribution must be made to an active NPS Tier-I account (or NPS Vatsalya) on or before March 31.",
                    ],
                    "action_steps": [
                        "Contribute online via eNPS (enps.nsdl.com) into Tier-I Account before 31 March and download the Transaction Statement."
                    ],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_80c_80ccd1b",
                }
            )

    cur_80d_total = min(self_cap_80d, inp.deductions.sec_80d_self) + min(par_cap_80d, inp.deductions.sec_80d_parents)
    max_80d_total = self_cap_80d + par_cap_80d
    if not is_corp_or_firm and max_80d_total - cur_80d_total >= 1_000:
        probe_80d = copy.deepcopy(raw)
        d = coerce_plain_dict(probe_80d.get("deductions"))
        d["sec_80d_self"] = self_cap_80d
        d["sec_80d_parents"] = par_cap_80d
        probe_80d["deductions"] = d
        saved_80d_best = max(0, best_base_tax - _eval_counterfactual(probe_80d))
        saved_80d_old = max(0, baseline["old_regime"]["total_tax_liability"] - _eval_counterfactual(probe_80d, "old"))
        if saved_80d_best > 0 or saved_80d_old > 0:
            hr_80d = round_rupee(max_80d_total - cur_80d_total)
            recommendations.append(
                {
                    "id": "health_insurance_80d",
                    "title": "Claim Self & Parents Health Insurance + ₹5k Checkup u/s 80D",
                    "section": "Section 80D",
                    "applicable_regime": "old",
                    "regime_applicable": "old",
                    "current_amount": round_rupee(cur_80d_total),
                    "max_limit": round_rupee(max_80d_total),
                    "headroom": hr_80d,
                    "recommended_additional_investment": hr_80d,
                    "additional_investment_needed": hr_80d,
                    "annual_tax_saved": saved_80d_best,
                    "tax_saved_within_old_regime": saved_80d_old,
                    "priority": "medium" if saved_80d_best > 0 else "low",
                    "difficulty": "easy",
                    "plain_english": (
                        f"Claiming full ₹{round_rupee(max_80d_total):,} u/s 80D (self + parents) saves ₹{saved_80d_best:,}!"
                        if saved_80d_best > 0
                        else f"Reduces Old Regime tax by ₹{saved_80d_old:,} (note: pay premiums digitally, never in cash, except up to ₹5,000 preventive checkup)."
                    ),
                    "eligibility_conditions": [
                        "Available ONLY under the Old Tax Regime.",
                        "Premiums must be paid digitally (UPI/card/netbanking — cash payments disqualified except up to ₹5,000 preventive health checkup).",
                    ],
                    "action_steps": [
                        "Pay health insurance premiums for yourself/family AND parents via UPI/card/netbanking (cash payment disqualifies 80D!).",
                        "For uninsured senior citizen parents (60+), routine medical bills paid digitally qualify up to ₹50,000 u/s 80D!",
                    ],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_80d",
                }
            )

    # 4. Capital Gains Harvesting Analysis & Recommendation (Individuals/HUFs only)
    portfolio_raw = coerce_plain_dict(raw.get("portfolio"))
    what_if_raw = coerce_plain_dict(raw.get("what_if")) or coerce_plain_dict(raw.get("what_if_overrides"))
    if "unrealized_ltcg_equity" in what_if_raw and "unrealized_ltcg_equity" not in portfolio_raw:
        portfolio_raw["unrealized_ltcg_equity"] = what_if_raw["unrealized_ltcg_equity"]
    if "unrealized_stcg_loss" in what_if_raw and "unrealized_stcg_loss" not in portfolio_raw:
        portfolio_raw["unrealized_stcg_loss"] = what_if_raw["unrealized_stcg_loss"]

    if is_corp_or_firm:
        ltcg_limit = 100_000 if inp.assessment_year == "2024-25" else 125_000
        cg_harvest = {
            "ltcg_exemption_limit": ltcg_limit,
            "realized_ltcg_used": 0,
            "ltcg_used": 0,
            "remaining_tax_free_ltcg_headroom": 0,
            "harvestable_tax_free_gain": 0,
            "annual_tax_saved_via_gain_harvesting": 0,
            "tax_saved_by_harvesting_ltcg": 0,
            "tax_loss_harvesting_offset": 0,
            "tax_saved_via_loss_harvesting": 0,
            "loss_harvesting_offset_tax_saved": 0,
            "explanation": "Section 112A individual LTCG ₹1.25L harvesting is not applicable to domestic companies or partnership firms/LLPs.",
            "action_plan": [],
        }
    else:
        cg_harvest = _compute_capital_gains_harvesting(inp.assessment_year, baseline, portfolio_raw)
        total_cg_harvest_save = (
            cg_harvest["annual_tax_saved_via_gain_harvesting"]
            + cg_harvest["tax_saved_via_loss_harvesting"]
        )
        if total_cg_harvest_save > 0:
            recommendations.append(
                {
                    "id": "ltcg_and_loss_harvesting",
                    "title": f"Annual ₹{cg_harvest['ltcg_exemption_limit']:,} LTCG Tax-Gain & Tax-Loss Harvesting",
                    "section": "Section 112A / Section 70",
                    "applicable_regime": "both",
                    "regime_applicable": "both",
                    "current_amount": cg_harvest["realized_ltcg_used"],
                    "max_limit": cg_harvest["ltcg_exemption_limit"],
                    "headroom": cg_harvest["remaining_tax_free_ltcg_headroom"],
                    "recommended_additional_investment": 0,
                    "additional_investment_needed": 0,
                    "annual_tax_saved": total_cg_harvest_save,
                    "priority": "high",
                    "difficulty": "easy",
                    "plain_english": cg_harvest["explanation"],
                    "eligibility_conditions": [
                        f"Applies to STT-paid listed Indian equity shares and equity-oriented mutual funds held > 12 months (₹{cg_harvest['ltcg_exemption_limit']:,} annual exemption u/s 112A).",
                        "Capital losses must be booked before March 31 and ITR filed on or before Sec 139(1) due date to carry forward unabsorbed losses.",
                    ],
                    "action_steps": cg_harvest["action_plan"],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_111a_112a",
                }
            )

    # 5. Business & Corporate Optimization Levers
    bp = inp.business_profession
    ent_norm = (bp.entity_type or inp.taxpayer_profile.entity_type or "individual").strip().lower()
    if ent_norm in ("domestic_company", "company"):
        corp_new = baseline["new_regime"]["total_tax_liability"]
        corp_norm = baseline["old_regime"]["total_tax_liability"]
        corp_save = max(0, corp_norm - corp_new)
        corp_reg_curr = str(
            bp.corporate_regime or ("115baa" if bp.sec_115baa_opted else "auto")
        ).strip().lower()
        if corp_reg_curr == "normal" and selected_base_tax > best_base_tax and corp_save > 0:
            recommendations.append(
                {
                    "id": "in_company_115baa_vs_normal",
                    "title": "Optimize Corporate Regime: Section 115BAA (25.168%, MAT Exempt) vs Normal + MAT",
                    "section": "Section 115BAA & Section 115JB",
                    "applicable_regime": "new",
                    "regime_applicable": "new",
                    "additional_investment_needed": 0,
                    "annual_tax_saved": corp_save,
                    "priority": "high",
                    "difficulty": "easy",
                    "eligibility_conditions": [
                        "Domestic company must forego specified deductions (10AA, 32(1)(iia) additional depreciation) and file Form 10-IC electronically before Sec 139(1) due date.",
                        "Irrevocable option once exercised; grants 100% exemption from 15% MAT u/s 115JB.",
                    ],
                    "plain_english": f"Section 115BAA yields ₹{corp_new:,} vs ₹{corp_norm:,} under Normal + MAT (saving ₹{corp_save:,}).",
                    "action_steps": ["Verify Form 10-IC acknowledgement on e-Filing portal before filing ITR-6."],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_115baa",
                }
            )
    elif ent_norm in ("partnership_firm", "partnership", "firm_llp", "llp"):
        cap_40b = baseline["selected_regime_result"].get("sec_40b_cap", 0)
        cur_rem = bp.partner_remuneration
        rem_gap = max(0.0, cap_40b - cur_rem)
        if best_base_tax > 0 and rem_gap >= 10_000:
            probe_firm = copy.deepcopy(raw)
            bp_probe = coerce_plain_dict(probe_firm.get("business_profession")) or coerce_plain_dict(probe_firm.get("business"))
            bp_probe["partner_remuneration"] = cap_40b
            is_baseline_branch_b = (
                bp.regular_business_profit_is_post_remuneration is True
                or bp.book_profit is None
                or (
                    bp.regular_business_profit_is_post_remuneration is not False
                    and bp.regular_business_profit != 0.0
                    and abs(bp.regular_business_profit - bp.book_profit) >= 1.0
                )
            )
            if is_baseline_branch_b:
                if bp.book_profit is None:
                    bp_probe["book_profit"] = bp.regular_business_profit
                bp_probe["regular_business_profit"] = bp.regular_business_profit - rem_gap
                bp_probe["regular_business_profit_is_post_remuneration"] = True
                bp_probe.pop("regular_business_net_profit", None)
                bp_probe.pop("taxable_profit", None)
            else:
                bp_probe["regular_business_profit_is_post_remuneration"] = False
            probe_firm["business_profession"] = bp_probe
            if "partner_remuneration" in probe_firm:
                probe_firm["partner_remuneration"] = cap_40b
            if "regular_business_profit_is_post_remuneration" in probe_firm:
                probe_firm["regular_business_profit_is_post_remuneration"] = is_baseline_branch_b
            cf_tax = calculate(probe_firm)["selected_regime_result"]["total_tax_liability"]
            firm_save = max(0, best_base_tax - cf_tax)
            if firm_save > 0:
                recommendations.append(
                    {
                        "id": "in_firm_40b_remuneration_split",
                        "title": "Utilise Remaining Section 40(b) Partner Remuneration Headroom",
                        "section": "Section 40(b) & Section 194T",
                        "applicable_regime": "both",
                        "regime_applicable": "both",
                        "additional_investment_needed": 0,
                        "annual_tax_saved": firm_save,
                        "priority": "high",
                        "difficulty": "medium",
                        "eligibility_conditions": [
                            "Remuneration must be authorised by the partnership deed and paid only to working partners.",
                            "Deduct 10% TDS u/s 194T if aggregate partner remuneration/interest exceeds ₹20,000/yr.",
                        ],
                        "plain_english": f"Increasing working partner salary by ₹{round_rupee(rem_gap):,} up to the ₹{cap_40b:,} Sec 40(b) limit reduces firm tax by ₹{firm_save:,}.",
                        "action_steps": ["Ensure partnership deed authorises remuneration within updated ₹6L/90% + 60% Sec 40(b) limits and deduct 10% TDS u/s 194T."],
                        "source_ref": "tax_data/in/tax_knowledge_base.json#sec_partnership_llp_40b_194t",
                    }
                )
    else:
        if bp.msme_overdue_43bh > 0:
            save_43bh = round_rupee(bp.msme_overdue_43bh * 0.312)
            recommendations.append(
                {
                    "id": "in_msme_43bh_payment_timing",
                    "title": "Clear Udyam Micro & Small Supplier Dues Within 15/45 Days (Sec 43B(h))",
                    "section": "Section 43B(h)",
                    "applicable_regime": "both",
                    "regime_applicable": "both",
                    "additional_investment_needed": round_rupee(bp.msme_overdue_43bh),
                    "annual_tax_saved": save_43bh,
                    "priority": "high",
                    "difficulty": "easy",
                    "eligibility_conditions": [
                        "Applies to Udyam-registered Micro and Small manufacturing/service suppliers (excludes Medium enterprises and pure traders).",
                        "Payment must clear within 15 days (no written agreement) or max 45 days (written agreement) before March 31.",
                    ],
                    "plain_english": f"Paying ₹{round_rupee(bp.msme_overdue_43bh):,} overdue MSME invoices within 45 days prevents add-back and saves ~₹{save_43bh:,} tax.",
                    "action_steps": ["Collect Udyam certificates from vendors and prioritise Micro/Small payables before March 31."],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_43b_h_40a_ia_40a_3",
                }
            )
        if bp.turnover > 10_000_000 and bp.digital_receipts_pct < 95.0:
            recommendations.append(
                {
                    "id": "in_44ab_digital_95pct_upgrade",
                    "title": "Shift Receipts/Payments to >= 95% Digital to Unlock ₹10 Cr Sec 44AB Audit Exemption",
                    "section": "Section 44AB Proviso",
                    "applicable_regime": "both",
                    "regime_applicable": "both",
                    "additional_investment_needed": 0,
                    "annual_tax_saved": 25_000,
                    "priority": "medium",
                    "difficulty": "easy",
                    "eligibility_conditions": [
                        "Both aggregate cash receipts AND aggregate cash payments during the FY must be <= 5% of total receipts/payments.",
                        "Increases non-audit business turnover ceiling from ₹1 Cr to ₹10 Cr (and enhances 44AD/44ADA limits to ₹3 Cr / ₹75L).",
                    ],
                    "plain_english": "Keeping cash receipts & payments <= 5% eliminates mandatory Form 3CD CA Tax Audit up to ₹10 Crore turnover.",
                    "action_steps": ["Route >= 95% of collections and vendor payouts via NEFT/RTGS/UPI/banking channels."],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#sec_44ab_44ae_tax_audit",
                }
            )
        if bp.sec_44ada_gross_receipts > 2_000_000 or bp.turnover > 2_000_000:
            recommendations.append(
                {
                    "id": "in_gst_lut_or_composition",
                    "title": "Verify CBIC GST Registration, Export LUT (0% IGST) or Composition Scheme",
                    "section": "CGST Act 2017 ss 10, 22 & Rule 96A",
                    "applicable_regime": "both",
                    "regime_applicable": "both",
                    "additional_investment_needed": 0,
                    "annual_tax_saved": 0,
                    "priority": "medium",
                    "difficulty": "easy",
                    "eligibility_conditions": [
                        "Mandatory GST registration above ₹20L services (₹40L goods; ₹10L special-category states).",
                        "Export of software/consulting services qualifies for 0% IGST under an annual Letter of Undertaking (LUT) on gst.gov.in.",
                    ],
                    "plain_english": "If exporting services > ₹20L, filing an annual GST LUT avoids paying 18% IGST upfront and blocking working capital.",
                    "action_steps": ["File Form GST RFD-11 (LUT) on gst.gov.in before April 1 each financial year for zero-rated exports."],
                    "source_ref": "tax_data/in/tax_knowledge_base.json#cbic_gst_thresholds",
                }
            )

    # Sort recommendations by `annual_tax_saved` descending (then `tax_saved_within_old_regime`)
    recommendations.sort(
        key=lambda r: (r["annual_tax_saved"], r.get("tax_saved_within_old_regime", 0)),
        reverse=True,
    )

    if ent_norm in ("domestic_company", "company"):
        optimized_income_tax = best_base_tax
        potential_savings = max(0, selected_base_tax - best_base_tax)
        wi_res = baseline
        wi_best = best_base_tax
    elif ent_norm in ("partnership_firm", "partnership", "firm_llp", "llp"):
        optimized_income_tax = best_base_tax
        potential_savings = sum(
            r["annual_tax_saved"] for r in recommendations if r.get("id") != "switch_to_optimal_regime"
        )
        wi_res = baseline
        wi_best = best_base_tax
    else:
        # Compute combined realistic optimized scenario (applying all positive levers simultaneously)
        combo_probe = copy.deepcopy(raw)
        raw_c_sal = combo_probe.get("salary")
        c_sal = (
            to_plain_dict(raw_c_sal)
            if _is_mapping_or_model(raw_c_sal)
            else {"gross_salary": _non_neg(raw_c_sal)}
        )
        if inp.salary.gross_salary > 0 and c_sal.get("basic_salary") is None and c_sal.get("basic_plus_da") is None:
            c_sal["basic_salary"] = sal_base
        combo_probe["salary"] = c_sal
        c_ded = coerce_plain_dict(combo_probe.get("deductions"))
        if inp.salary.gross_salary > 0:
            c_ded["sec_80ccd_2"] = max(cur_nps2, max_nps2_new)
        c_ded["sec_80c"] = max(cur_80c, 150_000.0)
        c_ded["sec_80ccd_1b"] = max(cur_nps1b, 50_000.0)
        c_ded["sec_80d_self"] = max(inp.deductions.sec_80d_self, self_cap_80d)
        c_ded["sec_80d_parents"] = max(inp.deductions.sec_80d_parents, par_cap_80d)
        combo_probe["deductions"] = c_ded
        combo_res = calculate(combo_probe)
        optimized_income_tax = min(
            combo_res["new_regime"]["total_tax_liability"],
            combo_res["old_regime"]["total_tax_liability"],
        )
        potential_savings = max(0, selected_base_tax - optimized_income_tax) + cg_harvest["tax_saved_via_loss_harvesting"]

        # Interactive What-If Scenario Evaluation
        wi_probe = copy.deepcopy(raw)
        wi_ded = coerce_plain_dict(wi_probe.get("deductions"))
        wi_cg = coerce_plain_dict(wi_probe.get("capital_gains"))
        wi_sal_raw = wi_probe.get("salary")
        wi_sal = (
            to_plain_dict(wi_sal_raw)
            if _is_mapping_or_model(wi_sal_raw)
            else {"gross_salary": _non_neg(wi_sal_raw)}
        )
        if inp.salary.gross_salary > 0 and wi_sal.get("basic_salary") is None and wi_sal.get("basic_plus_da") is None:
            wi_sal["basic_salary"] = sal_base
        wi_probe["salary"] = wi_sal

        if _non_neg(what_if_raw.get("extra_80c", 0.0)) > 0:
            wi_ded["sec_80c"] = inp.deductions.sec_80c + _non_neg(what_if_raw["extra_80c"])
        if _non_neg(what_if_raw.get("extra_80d", 0.0)) > 0:
            wi_ded["sec_80d_self"] = inp.deductions.sec_80d_self + _non_neg(what_if_raw["extra_80d"])
        if _non_neg(what_if_raw.get("extra_nps_80ccd1b", 0.0)) > 0:
            wi_ded["sec_80ccd_1b"] = inp.deductions.sec_80ccd_1b + _non_neg(what_if_raw["extra_nps_80ccd1b"])
        if _non_neg(what_if_raw.get("employer_nps_80ccd2", 0.0)) > 0:
            wi_ded["sec_80ccd_2"] = _non_neg(what_if_raw["employer_nps_80ccd2"])
        if _non_neg(what_if_raw.get("unrealized_stcg_loss", 0.0)) > 0:
            wi_cg["stcl_setoff_or_bf"] = inp.capital_gains.stcl_setoff_or_bf + _non_neg(what_if_raw["unrealized_stcg_loss"])

        wi_probe["deductions"] = wi_ded
        wi_probe["capital_gains"] = wi_cg
        wi_res = calculate(wi_probe)
        wi_best = min(wi_res["new_regime"]["total_tax_liability"], wi_res["old_regime"]["total_tax_liability"])

    breakeven = _compute_breakeven_old_deductions(raw, baseline)
    what_if_result = {
        "scenario_tax_new": wi_res["new_regime"]["total_tax_liability"],
        "scenario_tax_old": wi_res["old_regime"]["total_tax_liability"],
        "best_scenario_tax": wi_best,
        "recommended_regime": wi_res["recommended_regime"],
        "delta_saved": max(0, best_base_tax - wi_best),
    }

    if is_corp_or_firm:
        what_if_scenarios = []
        salary_tips = []
    else:
        # Precomputed What-If preset cards for UI sliders
        what_if_scenarios = [
            {
                "id": "with_14pct_employer_nps",
                "label": "Add 14% Employer NPS u/s 80CCD(2)",
                "new_regime_tax": calculate({**raw, "salary": {**(to_plain_dict(raw.get("salary")) if _is_mapping_or_model(raw.get("salary")) else {"gross_salary": _non_neg(raw.get("salary"))}), "basic_salary": sal_base}, "deductions": {**coerce_plain_dict(raw.get("deductions")), "sec_80ccd_2": max_nps2_new}})["new_regime"]["total_tax_liability"] if inp.salary.gross_salary > 0 else baseline["new_regime"]["total_tax_liability"],
                "old_regime_tax": baseline["old_regime"]["total_tax_liability"],
            },
            {
                "id": "full_old_regime_stack",
                "label": "Full 80C (₹1.5L) + 80CCD(1B) (₹50k) + 80D + Employer NPS",
                "new_regime_tax": optimized_income_tax,
                "old_regime_tax": combo_res["old_regime"]["total_tax_liability"],
            },
        ]

        # Salary Restructuring & Foreign RSU / DTAA Guidance
        salary_tips = [
            {
                "title": "14% Employer NPS Contribution u/s 80CCD(2)",
                "works_in_new_regime": True,
                "potential_deduction": round_rupee(max_nps2_new),
                "tip": "Top salary hack under Finance (No. 2) Act 2024 & Finance Act 2025: 14% of Basic+DA contributed by employer to NPS Tier-I is tax-deductible even in the New Regime!",
            },
            {
                "title": "EPF Employer Contribution (Up to ₹7.5L Combined Cap)",
                "works_in_new_regime": True,
                "potential_deduction": round_rupee(sal_base * 0.12),
                "tip": "Employer EPF up to 12% of Basic stays tax-exempt in BOTH regimes (aggregate employer EPF + NPS + Superannuation exempt up to ₹7,50,000/yr u/s 17(2)(vii)).",
            },
            {
                "title": "HRA & Flexi Reimbursements (Old Regime Only)",
                "works_in_new_regime": False,
                "potential_deduction": baseline["old_regime"].get("salary_breakdown", {}).get("hra_exemption", 0),
                "tip": "Only choose Old Regime salary flexi components (HRA, LTA, Meal Coupons, Books/Telecom) if total deductions cross your exact Old Regime break-even threshold.",
            },
        ]

    rsu_raw = coerce_plain_dict(raw.get("rsu_foreign"))
    us_withheld = _non_neg(rsu_raw.get("us_tax_withheld_inr", inp.taxes_paid.foreign_tax_credit_67))
    foreign_guidance = {
        "residential_status": inp.taxpayer_profile.residential_status,
        "schedule_fa_required": inp.taxpayer_profile.residential_status == "ROR" and (
            inp.flags.has_foreign_assets or inp.flags.foreign_income > 0 or _non_neg(rsu_raw.get("vested_rsu_inr", 0.0)) > 0
        ),
        "form_67_ftc_eligible": inp.taxpayer_profile.residential_status == "ROR" and us_withheld > 0,
        "estimated_ftc_credit": min(best_base_tax, round_rupee(us_withheld)),
        "calendar_year_reporting_note": (
            "Schedule FA tracks foreign assets held between Jan 1 and Dec 31 (Calendar Year), NOT Apr 1 to Mar 31! "
            "Report peak balance, closing balance, and gross dividends credited for every vested US RSU / brokerage account."
        ),
        "double_withholding_warning": (
            "At RSU vest, shares are already taxed as Salary Perquisite u/s 17(2) in Form 16 via sell-to-cover. "
            "When selling vested RSUs later, use the FMV on vest date (converted via SBI TTBR) as Cost of Acquisition so you are NOT taxed twice!"
        ),
        "steps": [
            "Ensure valid Form W-8BEN is active with your US broker (Fidelity / E*TRADE / Morgan Stanley / Schwab) so US capital gains tax is 0% and dividend withholding is capped at 25% under India-US DTAA.",
            "Upload Form 67 + US Form 1042-S on eportal.incometax.gov.in BEFORE submitting ITR-2/ITR-3 to claim Foreign Tax Credit u/s 90.",
            "Hold US RSUs > 24 months for unlisted foreign shares (12.5% LTCG u/s 112 post-July 23, 2024; previously 20%).",
        ],
    }

    return {
        "country": "IN",
        "assessment_year": inp.assessment_year,
        "baseline": {
            "recommended_regime": baseline["recommended_regime"],
            "lowest_tax": best_base_tax,
            "selected_regime_tax": selected_base_tax,
            "new_regime_tax": baseline["new_regime"]["total_tax_liability"],
            "old_regime_tax": baseline["old_regime"]["total_tax_liability"],
        },
        "baseline_best_tax": best_base_tax,
        "optimized_lowest_tax": optimized_income_tax,
        "optimized_best_tax": optimized_income_tax,
        "potential_total_additional_savings": potential_savings,
        "max_potential_savings": potential_savings,
        "regime_breakeven_analysis": breakeven,
        "breakeven_deductions_for_old_regime": breakeven["breakeven_total_deductions"],
        "recommendations": recommendations,
        "capital_gains_harvesting": cg_harvest,
        "salary_restructuring_tips": salary_tips,
        "foreign_rsu_dtaa_guidance": foreign_guidance,
        "what_if_result": what_if_result,
        "what_if_scenarios": what_if_scenarios,
    }
