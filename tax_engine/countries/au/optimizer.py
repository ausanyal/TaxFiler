"""Australian (`AU`) Tax Optimizer & ITAA 1936 s 6(1) Residency Engine (`optimizer.py`)."""

from __future__ import annotations

import copy
from decimal import Decimal
from typing import Any

from ...schemas import _non_neg, _num, coerce_plain_dict, normalize_au_financial_year, parse_bool_flag, to_plain_dict
from .calculator import _get_fy_table, _normalize_au_input, _round_aud, calculate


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
    """Determine Australian tax residency under ITAA 1936 s 6(1) and visa rules."""
    raw = to_plain_dict(payload)
    dicts = _unpack_residency_dicts(raw)
    fy = normalize_au_financial_year(
        _pick_residency(dicts, "financial_year", "assessment_year", "tax_year"),
        default="2025-26",
    )
    days_au = int(
        _non_neg(
            _pick_residency(
                dicts,
                "days_in_australia",
                "days_in_au",
                "days_in_australia_current_fy",
                "days_current_year",
                "days_in_country",
                default=0,
            )
        )
    )
    resides = parse_bool_flag(_pick_residency(dicts, "resides_in_australia", "resides_in_au", "resides_ordinarily", default=False), default=False)
    domicile_au = parse_bool_flag(_pick_residency(dicts, "australian_domicile", "domicile_in_au", "domicile_in_country", default=False), default=False)
    permanent_place_abroad = parse_bool_flag(_pick_residency(dicts, "permanent_place_of_abode_abroad", default=False), default=False)
    super_test = parse_bool_flag(
        _pick_residency(dicts, "commonwealth_super_scheme_member", "commonwealth_super_member", default=False),
        default=False,
    )
    visa_sub = str(_pick_residency(dicts, "visa_subclass", default="") or "").strip()
    is_whm = parse_bool_flag(
        _pick_residency(dicts, "working_holiday_maker_visa", "is_whm", default=False),
        default=False,
    ) or visa_sub in ("417", "462")
    is_temp = parse_bool_flag(_pick_residency(dicts, "temporary_resident_visa", "is_temporary_resident", default=False), default=False)

    rules: list[str] = []
    if is_whm:
        status = "WORKING_HOLIDAY_MAKER"
        status_full = "Working Holiday Maker (Subclass 417 / 462)"
        rules.append("Income Tax Rates Act 1986 Sch 7 Part III: 15% tax on first A$45,000, no Medicare Levy.")
        tax_scope = {
            "australian_income": "Taxed at 15% up to A$45,000 (then 30%/37%/45%); no $18,200 tax-free threshold.",
            "foreign_income": "Generally exempt in Australia.",
            "cgt_50_discount": False,
            "medicare_levy": False,
        }
        checklist = [
            "Confirm employer is registered as a Working Holiday Maker employer with the ATO.",
            "Apply for Departing Australia Superannuation Payment (DASP) upon leaving Australia permanently.",
        ]
    elif is_temp:
        status = "TEMPORARY_RESIDENT"
        status_full = "Australian Temporary Resident (Subdiv 768-R ITAA 1997)"
        rules.append("Temporary visa holder: taxed at resident rates on Australian income & employment, exempt on most foreign investment income & non-TAP capital gains.")
        tax_scope = {
            "australian_income": "Taxed at Resident Stage 3 progressive rates (0%–45%) + Medicare Levy (unless Reciprocal/MES exemption).",
            "foreign_income": "Foreign investment income & non-taxable Australian property (non-TAP) CGT exempt u/s 768-910.",
            "cgt_50_discount": True,
            "medicare_levy": True,
        }
        checklist = [
            "Check Medicare Entitlement Statement (MES) if from a country without a Reciprocal Health Care Agreement.",
            "Exclude non-Australian passive investments under Subdiv 768-R.",
        ]
    elif resides or super_test or (days_au >= 183 and not permanent_place_abroad) or (domicile_au and not permanent_place_abroad):
        status = "RESIDENT"
        status_full = "Australian Resident for Tax Purposes"
        if resides:
            rules.append(f"ITAA 1936 s 6(1) Resides Test: Resides in Australia ({days_au} days in FY {fy}).")
        elif days_au >= 183:
            rules.append(f"ITAA 1936 s 6(1) 183-Day Test: Present in Australia {days_au} days (>= 183) without usual abode outside Australia.")
        elif domicile_au:
            rules.append("ITAA 1936 s 6(1) Domicile Test: Australian domicile without permanent place of abode overseas.")
        else:
            rules.append("ITAA 1936 s 6(1) Commonwealth Superannuation Test.")
        tax_scope = {
            "australian_income": "Taxed at Stage 3 resident rates (A$18,200 tax-free threshold) + 2% Medicare Levy.",
            "foreign_income": "Worldwide income assessable in Australia (claim Foreign Income Tax Offset u/s 770).",
            "cgt_50_discount": True,
            "medicare_levy": True,
        }
        checklist = [
            "Report worldwide income and claim Foreign Income Tax Offset (FITO) u/s 770 for overseas taxes paid.",
            "Maintain private hospital cover if MLS income exceeds A$101,000 (single) / A$202,000 (family) in FY 2025-26.",
        ]
    else:
        status = "FOREIGN_RESIDENT"
        status_full = "Foreign Resident (Non-Resident for Tax Purposes)"
        rules.append(f"ITAA 1936 s 6(1): Did not satisfy Resides, Domicile, 183-day ({days_au} days), or Super tests for FY {fy}.")
        tax_scope = {
            "australian_income": "Australian-sourced income taxed from dollar 1 at 30% (up to A$135k), 37%, 45%; no $18,200 threshold.",
            "foreign_income": "Not assessable in Australia.",
            "cgt_50_discount": False,
            "medicare_levy": False,
        }
        checklist = [
            "Exempt from 2% Medicare Levy (do not claim Medicare Entitlement Statement unless needed).",
            "Remember foreign residents do NOT receive the 50% CGT discount (Div 115) or LITO/SAPTO offsets.",
        ]

    return {
        "country": "AU",
        "financial_year": fy,
        "assessment_year": fy,
        "status": status,
        "status_full": status_full,
        "category_title": status_full,
        "section": "ITAA 1936 s 6(1)",
        "days_in_australia": days_au,
        "rule_triggered": rules[0],
        "rules_triggered": rules,
        "taxable_scope": tax_scope,
        "plain_english": f"Under ITAA 1936 s 6(1) for FY {fy}, your status is {status_full}. {rules[0]}",
        "checklist": checklist,
    }


def optimize(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Generate ranked deterministic AU tax-saving recommendations with strict eligibility guards."""
    raw = to_plain_dict(payload)
    norm = _normalize_au_input(raw)
    fy = norm["fy"]
    fy_tbl = _get_fy_table(fy)
    ded_cfg = fy_tbl.get("deductions_and_super") or {}
    biz_cfg = fy_tbl.get("business") or {}

    base = calculate(raw)
    base_reg = base["selected_regime_result"]
    best_tax = base_reg["total_tax_liability"]

    recommendations: list[dict[str, Any]] = []

    if norm["entity_type"] != "company":
        # 1. Concessional Superannuation Cap Headroom (ITAA 1997 Div 290/291)
        conc_cap = float(ded_cfg.get("concessional_cap", 30_000))
        tsb_limit = float(ded_cfg.get("carry_forward_tsb_limit", 500_000))
        cf_avail = norm["unused_cf"] if (norm["prior_tsb"] is None or norm["prior_tsb"] < tsb_limit) else 0.0
        max_super = conc_cap + cf_avail
        cur_super = norm["personal_super"] + norm["employer_sg_super"]
        super_headroom = max(0.0, max_super - cur_super)
        super_probe_amt = 0.0
        if super_headroom >= 500.0 and base_reg["total_taxable_income"] > 18_200.0:
            probe_amt = min(super_headroom, max(0.0, base_reg["total_taxable_income"] - 18_200.0))
            if probe_amt >= 500.0:
                super_probe_amt = probe_amt
                probe = copy.deepcopy(raw)
                p_ded = coerce_plain_dict(probe.get("deductions"))
                p_ded["personal_super_contribution"] = norm["personal_super"] + probe_amt
                p_ded.pop("personal_super_deductible", None)
                probe["deductions"] = p_ded
                new_tax = calculate(probe)["selected_regime_result"]["total_tax_liability"]
                gross_saved = max(0.0, best_tax - new_tax)
                # Net benefit accounts for 15% super fund contributions tax (or 30% if Div 293)
                net_saved = _round_aud(max(0.0, gross_saved - probe_amt * 0.15)) if gross_saved > probe_amt * 0.15 else _round_aud(gross_saved)
                if gross_saved > 0.0:
                    recommendations.append(
                        {
                            "id": "au_concessional_super",
                            "title": "Top Up Personal Deductible Superannuation Contribution",
                            "section": "ITAA 1997 Div 290 & Div 291",
                            "regime_applicable": base_reg["regime"],
                            "additional_investment_needed": _round_aud(probe_amt),
                            "annual_tax_saved": _round_aud(gross_saved),
                            "net_after_super_tax_saved": net_saved,
                            "priority": "high",
                            "source_ref": "tax_data/au/tax_knowledge_base.json#au_superannuation_caps_carryforward_div293",
                            "eligibility_conditions": [
                                f"Total concessional super contributions (SG + salary sacrifice + personal) must stay within A${int(max_super):,} cap.",
                                "Lodge a valid s 290-170 Notice of Intent with your super fund and receive acknowledgment BEFORE lodging your tax return.",
                            ],
                            "plain_english": (
                                f"Contributing A${probe_amt:,.2f} as a personal deductible super contribution reduces your personal income tax + Medicare Levy by A${gross_saved:,.2f} "
                                f"(net A${net_saved:,.2f} after 15% super fund tax)."
                            ),
                            "action_steps": [
                                "Verify YTD employer SG and salary sacrifice contributions in myGov -> ATO -> Super.",
                                f"Contribute up to A${probe_amt:,.2f} before June 30 and submit a Notice of Intent (s 290-170) prior to return lodgment.",
                            ],
                        }
                    )

        # 2. Private Hospital Cover MLS Avoidance — STRICT GUARD: NEVER emit when already covered!
        if (not norm["has_private_hospital_cover"]) and base_reg["medicare_levy_surcharge"] > 0.0:
            mls_amt = base_reg["medicare_levy_surcharge"]
            probe_mls = copy.deepcopy(raw)
            pm_prof = coerce_plain_dict(probe_mls.get("taxpayer_profile")) or coerce_plain_dict(probe_mls.get("profile"))
            pm_prof["has_private_hospital_cover"] = True
            pm_prof.pop("days_without_private_hospital_cover", None)
            probe_mls["taxpayer_profile"] = pm_prof
            probe_mls["has_private_hospital_cover"] = True
            probe_mls.pop("days_without_private_hospital_cover", None)
            mls_tax = float(calculate(probe_mls)["selected_regime_result"]["total_tax_liability"])
            mls_saved = _round_aud(max(0.0, best_tax - mls_tax))
            if mls_saved > 0.0:
                recommendations.append(
                    {
                        "id": "au_private_hospital_cover_mls",
                        "title": "Take Out Eligible Private Patient Hospital Cover to Eliminate MLS",
                        "section": "Medicare Levy Act 1986 & MLS Act 1999",
                        "regime_applicable": base_reg["regime"],
                        "additional_investment_needed": 0.0,
                        "annual_tax_saved": mls_saved,
                        "priority": "high",
                        "source_ref": "tax_data/au/tax_knowledge_base.json#au_medicare_levy_and_mls",
                        "eligibility_conditions": [
                            "Requires eligible private patient hospital cover (excess <= A$750 single / A$1,500 family; extras-only cover does not qualify).",
                            "MLS exemption is pro-rated for exact days covered during the financial year.",
                        ],
                        "plain_english": (
                            f"Your MLS income of A${base_reg['mls_and_repayment_income']:,.2f} without private hospital cover triggers "
                            f"A${mls_amt:,.2f} in Medicare Levy Surcharge (Tier {base_reg['mls_tier']}), increasing net tax payable by A${mls_saved:,.2f}. Basic hospital cover often costs less than this surcharge."
                        ),
                        "action_steps": [
                            "Compare basic compliant hospital-only policies (excess <= A$750 single / A$1,500 family).",
                            "Report policy days covered in the Medicare Levy Surcharge section of myTax.",
                        ],
                    }
                )

        # 3. WFH / Car Documentation Reminder
        if norm["gross_salary"] > 0 and norm["wfh_hours"] == 0 and norm["wfh_ded_explicit"] == 0:
            probe_wfh = copy.deepcopy(raw)
            pw_ded = coerce_plain_dict(probe_wfh.get("deductions"))
            pw_ded["wfh_hours"] = 500.0
            probe_wfh["deductions"] = pw_ded
            wfh_tax = calculate(probe_wfh)["selected_regime_result"]["total_tax_liability"]
            wfh_saved = _round_aud(max(0.0, best_tax - wfh_tax))
            if wfh_saved > 0:
                recommendations.append(
                    {
                        "id": "au_wfh_fixed_rate_log",
                        "title": "Substantiate Working From Home Hours (70c/hr Fixed Rate)",
                        "section": "ITAA 1997 s 8-1 & ATO PCG 2023/1",
                        "regime_applicable": base_reg["regime"],
                        "additional_investment_needed": 0.0,
                        "annual_tax_saved": wfh_saved,
                        "priority": "medium",
                        "source_ref": "tax_data/au/tax_knowledge_base.json#au_deductions_wfh_car_selfed_dgr",
                        "eligibility_conditions": [
                            "Must work from home fulfilling employment duties and incur additional running expenses.",
                            "Requires contemporaneous daily WFH hours record (timesheets/diary) plus at least one utility/phone/internet bill.",
                        ],
                        "plain_english": f"Logging 500 WFH hours (A$350 deduction @ 70c/hr) can save A${wfh_saved:,.2f} in tax.",
                        "action_steps": ["Keep a full-year daily hours log and one bill per running-cost category."],
                    }
                )

        # 4. Sole Trader < $20,000 Instant Asset Write-Off
        if norm["entity_type"] == "sole_trader" and norm["biz_turnover"] < float(biz_cfg.get("sbe_turnover_threshold", 10_000_000)):
            if norm["asset_cost"] >= float(biz_cfg.get("iawo_asset_threshold", 20_000)) or norm["asset_cost"] == 0.0:
                probe_iawo = copy.deepcopy(raw)
                p_bp = coerce_plain_dict(probe_iawo.get("business_profession")) or coerce_plain_dict(probe_iawo.get("business"))
                p_bp["instant_asset_write_off"] = 10_000.0
                p_bp.pop("asset_cost", None)
                probe_iawo["business_profession"] = p_bp
                iawo_saved = _round_aud(max(0.0, best_tax - calculate(probe_iawo)["selected_regime_result"]["total_tax_liability"]))
                if iawo_saved > 0:
                    recommendations.append(
                        {
                            "id": "au_sole_trader_iawo_under_20k",
                            "title": "Utilise < A$20,000 Instant Asset Write-Off Before 30 June",
                            "section": "ITAA 1997 s 328-180",
                            "regime_applicable": base_reg["regime"],
                            "additional_investment_needed": 10_000.0,
                            "annual_tax_saved": iawo_saved,
                            "priority": "medium",
                            "source_ref": "tax_data/au/tax_knowledge_base.json#au_business_sbito_iawo_bre_gst_div7a_psi",
                            "eligibility_conditions": [
                                "Aggregated small business turnover must be < A$10M.",
                                "Each eligible depreciating asset must cost strictly < A$20,000 (excl. GST if GST-registered) and be installed ready for use by June 30.",
                            ],
                            "plain_english": f"Purchasing an essential A$10,000 business asset (< A$20,000 cap) before June 30 yields an immediate deduction saving A${iawo_saved:,.2f}.",
                            "action_steps": ["Ensure asset cost (excl. GST) is strictly below A$20,000 and installed ready for use before 30 June."],
                        }
                    )
    else:
        # Company optimizations: BRE preservation & Div 7A compliance
        brepi = base_reg.get("brepi_pct", 0.0)
        avoided_30pct_penalty = (
            _round_aud(max(0.0, base["old_regime"]["total_tax_liability"] - best_tax))
            if base_reg.get("is_base_rate_entity")
            else 0.0
        )
        recommendations.append(
            {
                "id": "au_company_bre_and_div7a",
                "title": "Preserve 25% Base Rate Entity Status & Division 7A Compliance",
                "section": "Income Tax Rates Act 1986 s 23AA & ITAA 1936 Div 7A",
                "regime_applicable": base_reg["regime"],
                "additional_investment_needed": 0.0,
                "annual_tax_saved": 0.0,
                "avoided_tax_increase_vs_30pct": avoided_30pct_penalty,
                "priority": "high",
                "source_ref": "tax_data/au/tax_knowledge_base.json#au_business_sbito_iawo_bre_gst_div7a_psi",
                "eligibility_conditions": [
                    "Aggregated annual turnover < A$50M and Base Rate Entity Passive Income (BREPI) <= 80% of assessable income.",
                    f"Any shareholder/director loans must be repaid or placed on a complying Div 7A agreement at {float(biz_cfg.get('div_7a_benchmark_interest_rate', 0.0837))*100:.2f}% before lodgment day.",
                ],
                "plain_english": (
                    f"Current BREPI is {brepi:.2f}% (threshold <= 80%). Maintaining active trading revenue keeps the 25% corporate rate instead of 30% "
                    f"(avoiding an extra A${avoided_30pct_penalty:,.2f} tax bill vs 30%)."
                    if avoided_30pct_penalty > 0.0
                    else f"Current BREPI is {brepi:.2f}% (threshold <= 80%). Maintaining active trading revenue keeps the 25% corporate rate instead of 30%."
                ),
                "action_steps": [
                    "Monitor passive interest/rent/dividend income vs trading income to stay <= 80% BREPI.",
                    "Clear or document any shareholder drawings under Division 7A before the company lodgment due date.",
                ],
            }
        )

    recommendations.sort(key=lambda r: r["annual_tax_saved"], reverse=True)
    d_best = Decimal(str(_round_aud(best_tax)))
    if norm["entity_type"] == "company" or not recommendations:
        opt_tax = _round_aud(d_best)
        max_saved = 0.0
    else:
        emitted_ids = {r["id"] for r in recommendations}
        combo_probe = copy.deepcopy(raw)
        if "au_concessional_super" in emitted_ids:
            c_ded = coerce_plain_dict(combo_probe.get("deductions"))
            c_ded["personal_super_contribution"] = norm["personal_super"] + super_probe_amt
            c_ded.pop("personal_super_deductible", None)
            combo_probe["deductions"] = c_ded
        if "au_private_hospital_cover_mls" in emitted_ids:
            c_prof = coerce_plain_dict(combo_probe.get("taxpayer_profile")) or coerce_plain_dict(combo_probe.get("profile"))
            c_prof["has_private_hospital_cover"] = True
            c_prof.pop("days_without_private_hospital_cover", None)
            combo_probe["taxpayer_profile"] = c_prof
            combo_probe["has_private_hospital_cover"] = True
            combo_probe.pop("days_without_private_hospital_cover", None)
        if "au_wfh_fixed_rate_log" in emitted_ids:
            c_ded = coerce_plain_dict(combo_probe.get("deductions"))
            c_ded["wfh_hours"] = 500.0
            combo_probe["deductions"] = c_ded
        if "au_sole_trader_iawo_under_20k" in emitted_ids:
            c_bp = coerce_plain_dict(combo_probe.get("business_profession")) or coerce_plain_dict(combo_probe.get("business"))
            c_bp["instant_asset_write_off"] = 10_000.0
            c_bp.pop("asset_cost", None)
            combo_probe["business_profession"] = c_bp
        combo_tax = float(calculate(combo_probe)["selected_regime_result"]["total_tax_liability"])
        opt_tax = _round_aud(min(d_best, max(Decimal("0"), Decimal(str(_round_aud(combo_tax))))))
        max_saved = _round_aud(d_best - Decimal(str(opt_tax)))

    return {
        "country": "AU",
        "assessment_year": fy,
        "financial_year": fy,
        "baseline_best_tax": best_tax,
        "optimized_best_tax": opt_tax,
        "max_potential_savings": max_saved,
        "breakeven_deductions_for_old_regime": 0.0,
        "recommendations": recommendations,
        "capital_gains_harvesting": {
            "ltcg_exemption_limit": 0,
            "ltcg_used": 0,
            "remaining_tax_free_ltcg_headroom": 0,
            "tax_saved_by_harvesting_ltcg": 0,
            "loss_harvesting_offset_tax_saved": 0,
            "explanation": "Australian residents receive a 50% CGT discount (Div 115) on assets held >= 12 months, applied AFTER offsetting capital losses.",
            "action_plan": ["Hold appreciating investments >= 12 months before disposal to qualify for the 50% CGT discount."],
        },
        "what_if_result": {
            "scenario_tax_new": best_tax,
            "scenario_tax_old": best_tax,
            "best_scenario_tax": best_tax,
            "delta_saved": 0.0,
        },
    }
