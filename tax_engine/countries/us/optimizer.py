"""United States (`US`) Tax Optimizer & Substantial Presence Test Engine (`optimizer.py`)."""

from __future__ import annotations

import copy
from decimal import Decimal
from fractions import Fraction
from typing import Any

from ...schemas import _is_mapping_or_model, _non_neg, _num, coerce_plain_dict, parse_bool_flag, pick_bool_flag, to_plain_dict
from .calculator import _get_ty_table, _round_cents, calculate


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
    """IRS Substantial Presence Test (IRC § 7701(b)), Closer Connection (Form 8840), Citizen & Green Card Test."""
    raw = to_plain_dict(payload)
    dicts = _unpack_residency_dicts(raw)
    d_cur = _non_neg(
        _pick_residency(
            dicts,
            "days_current_year",
            "days_in_us_current_year",
            "days_in_us",
            "days_in_country",
            default=0,
        )
    )
    d_p1 = _non_neg(
        _pick_residency(
            dicts,
            "days_prev_year_1",
            "days_prior_year_1",
            "days_in_us_prev_year_1",
            "days_in_us_prior_year_1",
            default=0,
        )
    )
    d_p2 = _non_neg(
        _pick_residency(
            dicts,
            "days_prev_year_2",
            "days_prior_year_2",
            "days_in_us_prev_year_2",
            "days_in_us_prior_year_2",
            default=0,
        )
    )
    is_us_citizen = parse_bool_flag(_pick_residency(dicts, "is_us_citizen", default=False), default=False)
    has_green_card = parse_bool_flag(_pick_residency(dicts, "has_green_card", default=False), default=False)
    closer_conn = parse_bool_flag(_pick_residency(dicts, "closer_connection_exception", default=False), default=False)

    weighted_frac = (
        Fraction(str(d_cur))
        + Fraction(str(d_p1)) / 3
        + Fraction(str(d_p2)) / 6
    )
    weighted = float(weighted_frac)

    spt_met = d_cur >= 31 and weighted_frac >= 183
    closer_conn_applies = (not is_us_citizen) and (not has_green_card) and closer_conn and (d_cur < 183)
    is_ra = is_us_citizen or has_green_card or (spt_met and not closer_conn_applies)

    status = "RESIDENT_ALIEN" if is_ra else "NONRESIDENT_ALIEN"
    status_full = "U.S. Tax Resident (Form 1040)" if is_ra else "Nonresident Alien (Form 1040-NR)"
    if is_us_citizen:
        rule_triggered = "U.S. Citizen (Worldwide Taxation u/s 7701(a)(30)(A) — Form 1040)"
    elif has_green_card:
        rule_triggered = "Lawful Permanent Resident (Green Card Test u/s 7701(b)(1)(A)(i))"
    elif spt_met and closer_conn_applies:
        rule_triggered = (
            f"Closer Connection Exception u/s 7701(b)(3)(B) (Form 8840): Current year {int(d_cur)} days (< 183) "
            f"with closer connection to a foreign country overrides SPT ({weighted:.1f} weighted days)."
        )
    else:
        cur_cmp = ">= 31" if d_cur >= 31 else "< 31"
        w_cmp = ">= 183" if weighted_frac >= 183 else "< 183"
        rule_triggered = (
            f"Current year {int(d_cur)} days ({cur_cmp}) & weighted 3-year total {weighted:.1f} days ({w_cmp})"
        )
    tax_scope = {
        "us_income": "Taxed on U.S.-source wages, business, and investment income.",
        "foreign_income": (
            "Worldwide income taxable in the U.S. (claim Foreign Tax Credit via Form 1116)."
            if is_ra
            else "Non-U.S. foreign-source income generally exempt (U.S. ECI & FDAP taxed only)."
        ),
        "fbar_fincen_114_required": is_ra,
    }
    return {
        "country": "US",
        "status": status,
        "status_full": status_full,
        "category_title": status_full,
        "section": "IRC § 7701(b) Substantial Presence Test",
        "weighted_days": round(weighted, 2),
        "days_current_year": int(d_cur),
        "rule_triggered": rule_triggered,
        "rules_triggered": [rule_triggered],
        "taxable_scope": tax_scope,
        "plain_english": f"Weighted SPT days = {weighted:.1f}. Status: {status_full}.",
        "checklist": [
            "File Form 1040 reporting worldwide income (+ FinCEN Form 114 FBAR if foreign financial accounts aggregate > $10,000; Form 8938 FATCA if applicable)."
            if is_ra
            else "File Form 1040-NR reporting U.S.-Effectively Connected Income (ECI) & FDAP; file Form 8843 if an exempt F-1/J-1 student/scholar."
        ],
    }


def optimize(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Generate ranked deterministic US tax-saving recommendations with eligibility conditions."""
    raw = to_plain_dict(payload)
    base = calculate(raw)
    best_reg = base.get("selected_regime_result") or {}
    best_tax = float(best_reg.get("total_tax_liability", 0.0))
    tax_year = str(base.get("assessment_year", "2026"))
    ty_tbl = _get_ty_table(tax_year)
    cred_cfg = ty_tbl.get("credits_and_retirement") or {}
    biz_cfg = ty_tbl.get("business") or {}
    prof = coerce_plain_dict(raw.get("taxpayer_profile"))
    ded_in = coerce_plain_dict(raw.get("deductions"))
    cg_in_raw = coerce_plain_dict(raw.get("capital_gains"))
    bp = coerce_plain_dict(raw.get("business_profession")) or coerce_plain_dict(raw.get("business"))
    raw_sal = raw.get("salary")
    scalar_sal = 0.0 if _is_mapping_or_model(raw_sal) else _non_neg(raw_sal)
    sal_in = coerce_plain_dict(raw_sal)
    age = int(_num(prof.get("age", raw.get("age", 32)), 32))

    # Compute earned income (W-2 + Officer W-2 + net SE income) per IRC §§ 401(c)(2), 219(f)(1)
    ent_norm = str(base.get("entity_type") or "individual").strip().lower()
    w2_wages = _non_neg(raw.get("w2_wages", sal_in.get("gross_salary", raw.get("gross_salary", scalar_sal))))
    officer_w2_salary = _non_neg(bp.get("officer_w2_salary", raw.get("scorp_officer_w2", 0.0)))
    effective_w2 = max(w2_wages, officer_w2_salary) if ent_norm == "s_corp" else w2_wages

    guaranteed_707c = (
        _non_neg(bp.get("guaranteed_payments_707c", raw.get("guaranteed_payments_707c", 0.0)))
        if ent_norm == "partnership"
        else 0.0
    )
    partner_k1 = float(best_reg.get("k1_ordinary_income", 0.0)) if ent_norm == "partnership" else 0.0

    nec_1099_net = 0.0
    if ent_norm in ("individual", "sole_proprietor"):
        sec179_req = _non_neg(bp.get("sec_179_expense", 0.0))
        sec179_cap = float(biz_cfg.get("sec_179_limit", 2500000))
        sec179_phase = float(biz_cfg.get("sec_179_phaseout", 4000000))
        sec179_allowed = min(sec179_req, max(0.0, sec179_cap - max(0.0, sec179_req - sec179_phase)))
        bonus_raw = _non_neg(bp.get("bonus_depreciation", raw.get("scorp_bonus_depreciation_post_jan19", 0.0)))
        is_post_jan19 = pick_bool_flag(
            bp.get("post_jan19_bonus_depreciation"),
            raw.get("post_jan19_bonus_depreciation"),
            default=True,
        ) or raw.get("scorp_bonus_depreciation_post_jan19") is not None
        bonus_rate = (
            float(biz_cfg.get("bonus_depreciation_post_jan19_2025", 1.0))
            if (tax_year == "2026" or is_post_jan19)
            else float(biz_cfg.get("bonus_depreciation_pre_jan20_2025", 0.40))
        )
        bonus_allowed = _round_cents(bonus_raw * bonus_rate)
        meals_ded = _round_cents(_non_neg(bp.get("meals_expense", raw.get("scorp_meals_gross", 0.0))) * float(biz_cfg.get("meals_deductible_pct", 0.50)))
        home_sqft = min(float(biz_cfg.get("simplified_home_office_max_sqft", 300)), _non_neg(bp.get("home_office_sqft", 0.0)))
        home_office_ded = _round_cents(home_sqft * float(biz_cfg.get("simplified_home_office_per_sqft", 5)))
        sch_c_ded_extra = sec179_allowed + bonus_allowed + meals_ded + home_office_ded

        raw_nec = _non_neg(
            raw.get(
                "nec_1099_income",
                bp.get("nec_1099_income", bp.get("sec_44ada_gross_receipts", bp.get("regular_business_profit", 0.0))),
            )
        )
        sch_c_rev = _non_neg(bp.get("gross_revenue", 0.0))
        sch_c_exp = _non_neg(bp.get("operating_expenses", 0.0))
        if raw_nec > 0:
            nec_1099_net = max(0.0, raw_nec - sch_c_exp - sch_c_ded_extra)
        elif sch_c_rev > 0:
            nec_1099_net = max(0.0, sch_c_rev - sch_c_exp - sch_c_ded_extra)

    half_se_ded = float((best_reg.get("deductions_breakdown") or {}).get("half_se_tax_deduction", 0.0))
    se_earned = max(0.0, nec_1099_net + guaranteed_707c + partner_k1 - half_se_ded)
    earned_income = max(0.0, effective_w2 + se_earned)

    recommendations: list[dict[str, Any]] = []

    if ent_norm != "c_corp":
        # 1. 401(k) / Solo 401(k) Deferral Headroom (requires earned income u/s 401(c)(2) & 402(g))
        base_401k = float(cred_cfg.get("k401_limit", 23500 if tax_year == "2025" else 24500))
        catchup = float(cred_cfg.get("k401_super_catchup_60_to_63", 11250)) if (60 <= age <= 63) else (float(cred_cfg.get("k401_catchup_50_plus", 7500 if tax_year == "2025" else 8000)) if age >= 50 else 0.0)
        max_401k = base_401k + catchup
        cur_401k = float((best_reg.get("deductions_breakdown") or {}).get("k401_pretax", 0.0))
        target_401k = min(max_401k, earned_income) if earned_income > 0.0 else 0.0
        k401_gap = max(0.0, target_401k - cur_401k)

        if earned_income > 0.0 and k401_gap >= 500.0 and float(best_reg.get("gross_total_income", 0.0)) > 0:
            probe = copy.deepcopy(raw)
            probe["k401_contribution"] = target_401k
            p_ded = coerce_plain_dict(probe.get("deductions"))
            p_ded["k401_contribution"] = target_401k
            probe["deductions"] = p_ded
            new_tax = float((calculate(probe).get("selected_regime_result") or {}).get("total_tax_liability", best_tax))
            saved = _round_cents(max(0.0, best_tax - new_tax))
            if saved > 0.0:
                target_fmt = f"${int(target_401k):,}" if target_401k == int(target_401k) else f"${target_401k:,.2f}"
                k401_elig_cond = (
                    f"Requires W-2 or net self-employment earned income >= {target_fmt} (earned income caps deferral at {target_fmt} vs ${int(max_401k):,} statutory cap; employee deferrals capped at ${int(base_401k):,} plus catch-up if 50+)."
                    if target_401k < max_401k
                    else f"Must have W-2 or net self-employment earned income >= ${int(max_401k):,}; aggregate employee deferrals capped at ${int(base_401k):,} (plus catch-up if 50+)."
                )
                recommendations.append(
                    {
                        "id": "us_max_401k",
                        "title": f"Max Out Pre-Tax 401(k) up to ${int(target_401k):,}",
                        "section": "IRC § 402(g) & § 401(k)",
                        "regime_applicable": base.get("recommended_regime", "standard"),
                        "additional_investment_needed": _round_cents(k401_gap),
                        "annual_tax_saved": saved,
                        "priority": "high",
                        "source_ref": "tax_data/us/tax_knowledge_base.json#us_credits_and_retirement",
                        "eligibility_conditions": [
                            k401_elig_cond,
                            "Employee payroll deferrals must be elected by December 31 (Solo 401(k) employer profit-sharing up to 20% of net SE income can be funded until filing deadline).",
                        ],
                        "plain_english": f"Contributing remaining ${k401_gap:,.2f} to Traditional 401(k) lowers federal tax by ${saved:,.2f}.",
                        "action_steps": ["Increase payroll 401(k) deferral % before Dec 31 or fund Solo 401(k) employer contribution by April 15."],
                    }
                )

        # 2. HSA Pre-Tax Contribution
        hsa_cov = str(raw.get("hsa_coverage", ded_in.get("hsa_coverage", "self")) or "self").lower()
        max_hsa = float(cred_cfg.get("hsa_family", 8550 if tax_year == "2025" else 8750) if hsa_cov == "family" else cred_cfg.get("hsa_self", 4300 if tax_year == "2025" else 4400)) + (1000.0 if age >= 55 else 0.0)
        cur_hsa = float((best_reg.get("deductions_breakdown") or {}).get("hsa_deduction", 0.0))
        hsa_gap = max(0.0, max_hsa - cur_hsa)
        if hsa_gap >= 500.0 and float(best_reg.get("normal_taxable_income", 0.0)) > 0:
            probe_h = copy.deepcopy(raw)
            probe_h["hsa_contribution"] = max_hsa
            p_ded_h = coerce_plain_dict(probe_h.get("deductions"))
            p_ded_h["hsa_contribution"] = max_hsa
            probe_h["deductions"] = p_ded_h
            h_saved = _round_cents(max(0.0, best_tax - float((calculate(probe_h).get("selected_regime_result") or {}).get("total_tax_liability", best_tax))))
            if h_saved > 0.0:
                recommendations.append(
                    {
                        "id": "us_max_hsa",
                        "title": f"Fund Triple-Tax-Advantaged HSA (${int(max_hsa):,} Cap)",
                        "section": "IRC § 223",
                        "regime_applicable": base.get("recommended_regime", "standard"),
                        "additional_investment_needed": _round_cents(hsa_gap),
                        "annual_tax_saved": h_saved,
                        "priority": "high",
                        "source_ref": "tax_data/us/tax_knowledge_base.json#us_credits_and_retirement",
                        "eligibility_conditions": [
                            "Must be enrolled in an HSA-eligible High-Deductible Health Plan (HDHP) and not enrolled in Medicare.",
                            f"TY {tax_year} annual limit: ${int(max_hsa):,} ({hsa_cov} coverage); contributions allowed until April 15 tax deadline.",
                        ],
                        "plain_english": f"Contributing ${hsa_gap:,.2f} to an HSA saves ${h_saved:,.2f} in federal income tax (and 7.65% FICA if via payroll).",
                        "action_steps": ["Verify HDHP coverage and contribute up to annual cap via payroll or HSA custodian before April 15."],
                    }
                )

        # 3. Traditional IRA Contribution (requires taxable compensation u/s 219(b)(1)(B) & 219(f)(1))
        max_ira = float(cred_cfg.get("ira_limit", 7000 if tax_year == "2025" else 7500)) + (float(cred_cfg.get("ira_catchup_50_plus", 1000 if tax_year == "2025" else 1100)) if age >= 50 else 0.0)
        cur_ira = float((best_reg.get("deductions_breakdown") or {}).get("ira_deduction", 0.0))
        ira_comp_cap = max(0.0, earned_income - max(cur_401k, target_401k)) if earned_income > 0.0 else 0.0
        target_ira = min(max_ira, ira_comp_cap) if earned_income > 0.0 else 0.0
        ira_gap = max(0.0, target_ira - cur_ira)
        if earned_income > 0.0 and ira_gap >= 500.0 and float(best_reg.get("normal_taxable_income", 0.0)) > 0:
            probe_i = copy.deepcopy(raw)
            probe_i["ira_contribution"] = target_ira
            p_ded_i = coerce_plain_dict(probe_i.get("deductions"))
            p_ded_i["ira_contribution"] = target_ira
            probe_i["deductions"] = p_ded_i
            i_saved = _round_cents(max(0.0, best_tax - float((calculate(probe_i).get("selected_regime_result") or {}).get("total_tax_liability", best_tax))))
            if i_saved > 0.0:
                recommendations.append(
                    {
                        "id": "us_traditional_ira",
                        "title": f"Contribute up to ${int(target_ira):,} to Traditional IRA",
                        "section": "IRC § 219",
                        "regime_applicable": base.get("recommended_regime", "standard"),
                        "additional_investment_needed": _round_cents(ira_gap),
                        "annual_tax_saved": i_saved,
                        "priority": "medium",
                        "source_ref": "tax_data/us/tax_knowledge_base.json#us_credits_and_retirement",
                        "eligibility_conditions": [
                            "Requires taxable compensation >= contribution amount; deductibility phases out if covered by a workplace retirement plan above IRS MAGI limits.",
                            "Consider Backdoor Roth IRA if MAGI exceeds Traditional IRA deductibility phaseout.",
                        ],
                        "plain_english": f"A deductible ${ira_gap:,.2f} Traditional IRA contribution reduces federal tax by ${i_saved:,.2f}.",
                        "action_steps": ["Check workplace plan coverage & MAGI phaseout; fund IRA before April 15."],
                    }
                )

        # 4. S-Corp vs Sole Proprietor SE Tax Savings Analysis
        nec_inc = nec_1099_net
        if ent_norm in ("individual", "sole_proprietor") and nec_inc >= 50_000.0 and best_tax > 0.0:
            oasdi_cap = float(((ty_tbl.get("fica_and_se") or {}).get("oasdi_wage_base", 176100 if tax_year == "2025" else 184500)))
            rem_ss_cap = max(0.0, oasdi_cap - effective_w2)
            est_w2 = _round_cents(nec_inc * 0.50)
            est_k1 = _round_cents(max(0.0, nec_inc - est_w2))
            if effective_w2 >= oasdi_cap:
                est_se_saved = 0.0
            else:
                se_before = min(nec_inc * 0.9235, rem_ss_cap) * 0.124 + (nec_inc * 0.9235) * 0.029
                fica_after = min(est_w2, rem_ss_cap) * 0.124 + est_w2 * 0.029
                est_se_saved = _round_cents(min(best_tax, max(0.0, se_before - fica_after)))
            if est_se_saved > 0.0:
                recommendations.append(
                    {
                        "id": "us_scorp_election_comparison",
                        "title": "Evaluate S-Corp Election (Form 2553) to Save 15.3% SE Tax",
                        "section": "IRC § 1362 & § 199A",
                        "regime_applicable": base.get("recommended_regime", "standard"),
                        "additional_investment_needed": 0.0,
                        "annual_tax_saved": est_se_saved,
                        "priority": "medium",
                        "source_ref": "tax_data/us/tax_knowledge_base.json#us_business_entities_179_bonus_safe_harbor",
                        "eligibility_conditions": [
                            "Owner must take a defensible reasonable W-2 salary (e.g., 50% of profit) subject to payroll FICA.",
                            "File Form 2553 by March 15 of the tax year (or qualify for Rev. Proc. 2013-30 late election relief).",
                        ],
                        "plain_english": f"At ${nec_inc:,.0f} net 1099 profit, splitting into ${est_w2:,.0f} Officer W-2 + ${est_k1:,.0f} K-1 distribution avoids ~${est_se_saved:,.2f} in SE/FICA tax.",
                        "action_steps": ["Run full payroll cost vs SE savings check and file Form 2553 if net savings exceed ~$3,000/yr."],
                    }
                )

        # 5. Capital Loss / 0% LTCG Bracket Harvesting
        ltcg_amt = _non_neg(raw.get("long_term_cg", cg_in_raw.get("us_long_term_gains", 0.0)))
        ord_ti = float(best_reg.get("normal_taxable_income", 0.0))
        filing_status = str(base.get("filing_status") or "single")
        zero_max = float(((ty_tbl.get("ltcg_thresholds") or {}).get(filing_status) or {}).get("zero_pct_max", 48350))
        loss_cap = 1500.0 if filing_status == "mfs" else 3000.0
        if best_tax > 0.0 and float(best_reg.get("gross_total_income", 0.0)) > 0.0 and (ltcg_amt > 0.0 or ord_ti > 0.0):
            probe_cg = copy.deepcopy(raw)
            cg_in = coerce_plain_dict(probe_cg.get("capital_gains"))
            cur_stcg = _num(
                probe_cg.get(
                    "short_term_cg",
                    cg_in.get("us_short_term_gains", cg_in.get("stcg_111a", cg_in.get("stcg_111a_post_jul23", 0.0))),
                )
            )
            probe_cg["short_term_cg"] = cur_stcg - loss_cap
            probe_tax = float((calculate(probe_cg).get("selected_regime_result") or {}).get("total_tax_liability", best_tax))
            est_harvest = _round_cents(max(0.0, best_tax - probe_tax))
            if est_harvest > 0.0:
                recommendations.append(
                    {
                        "id": "us_capital_gains_harvesting",
                        "title": "Capital Loss ($3k Ordinary Offset) & 0% LTCG Bracket Harvesting",
                        "section": "IRC §§ 1211(b), 1091 & 1(h)",
                        "regime_applicable": base.get("recommended_regime", "standard"),
                        "additional_investment_needed": 0.0,
                        "annual_tax_saved": est_harvest,
                        "priority": "medium",
                        "source_ref": "tax_data/us/tax_knowledge_base.json#us_ltcg_niit_loss_limit",
                        "eligibility_conditions": [
                            f"Ordinary income offset capped at ${int(loss_cap):,}/year (IRC § 1211(b)) with unlimited carryforward.",
                            "Wait > 30 days before repurchasing the same or substantially identical security (IRC § 1091 wash-sale rule).",
                        ],
                        "plain_english": f"Harvesting up to ${int(loss_cap):,} of net capital losses offsets ordinary income (saving ~${est_harvest:,.2f}); gains below ${int(zero_max):,} taxable income pay 0% LTCG.",
                        "action_steps": ["Review unrealized lots before December 31 and avoid 30-day § 1091 wash sales."],
                    }
                )

    recommendations.sort(key=lambda r: r["annual_tax_saved"], reverse=True)
    d_best = Decimal(str(_round_cents(best_tax)))
    if ent_norm == "c_corp" or not recommendations:
        opt_tax = _round_cents(d_best)
        max_saved = 0.0
    else:
        form1040_ids = {
            "us_max_401k",
            "us_max_hsa",
            "us_traditional_ira",
            "us_capital_gains_harvesting",
        }
        emitted_ids = {r["id"] for r in recommendations}
        if emitted_ids & form1040_ids:
            combo_probe = copy.deepcopy(raw)
            if "us_max_401k" in emitted_ids:
                combo_probe["k401_contribution"] = target_401k
                c_ded = coerce_plain_dict(combo_probe.get("deductions"))
                c_ded["k401_contribution"] = target_401k
                combo_probe["deductions"] = c_ded
            if "us_max_hsa" in emitted_ids:
                combo_probe["hsa_contribution"] = max_hsa
                c_ded = coerce_plain_dict(combo_probe.get("deductions"))
                c_ded["hsa_contribution"] = max_hsa
                combo_probe["deductions"] = c_ded
            if "us_traditional_ira" in emitted_ids:
                combo_probe["ira_contribution"] = target_ira
                c_ded = coerce_plain_dict(combo_probe.get("deductions"))
                c_ded["ira_contribution"] = target_ira
                combo_probe["deductions"] = c_ded
            if "us_capital_gains_harvesting" in emitted_ids:
                c_cg = coerce_plain_dict(combo_probe.get("capital_gains"))
                c_stcg = _num(
                    combo_probe.get(
                        "short_term_cg",
                        c_cg.get("us_short_term_gains", c_cg.get("stcg_111a", c_cg.get("stcg_111a_post_jul23", 0.0))),
                    )
                )
                combo_probe["short_term_cg"] = c_stcg - loss_cap
            combo_tax = float((calculate(combo_probe).get("selected_regime_result") or {}).get("total_tax_liability", best_tax))
            ded_combo_saved = max(Decimal("0"), d_best - Decimal(str(_round_cents(combo_tax))))
        else:
            ded_combo_saved = Decimal("0")
        scorp_saved = Decimal(
            str(next((r["annual_tax_saved"] for r in recommendations if r["id"] == "us_scorp_election_comparison"), 0.0))
        )
        max_saved = _round_cents(min(d_best, ded_combo_saved + scorp_saved))
        opt_tax = _round_cents(d_best - Decimal(str(max_saved)))

    return {
        "country": "US",
        "assessment_year": tax_year,
        "tax_year": int(tax_year),
        "baseline_best_tax": best_tax,
        "optimized_best_tax": opt_tax,
        "max_potential_savings": max_saved,
        "breakeven_deductions_for_old_regime": (base.get("standard_deduction_regime") or {}).get(
            "standard_deduction", best_reg.get("standard_deduction", 0.0)
        ),
        "recommendations": recommendations,
        "capital_gains_harvesting": {
            "ltcg_exemption_limit": 0,
            "ltcg_used": 0,
            "remaining_tax_free_ltcg_headroom": 0,
            "tax_saved_by_harvesting_ltcg": 0,
            "loss_harvesting_offset_tax_saved": 0,
            "explanation": "IRS § 1211(b) allows up to $3,000 ($1,500 MFS) net capital loss offset against ordinary income (watch 30-day § 1091 wash-sale rule).",
            "action_plan": ["Harvest unrealized losses before Dec 31 or realize LTCG inside the 0% bracket."],
        },
        "what_if_result": {
            "scenario_tax_new": best_tax,
            "scenario_tax_old": best_tax,
            "best_scenario_tax": best_tax,
            "delta_saved": 0.0,
        },
    }
