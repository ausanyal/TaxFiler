"""Australian (`AU`) Past Return & BAS Auditor (`tax_engine/countries/au/auditor.py`).

Reconciles lodged ATO Individual/Business/Company returns against ATO Pre-Fill,
STP Income Statements, NOA, BAS, SuperStream SG, and Division 7A records.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from ...schemas import (
    _is_mapping_or_model,
    _non_neg,
    _num,
    coerce_plain_dict,
    normalize_au_financial_year,
    parse_bool_flag,
    pick_bool_flag,
    pick_optional_bool,
    to_plain_dict,
)
from .calculator import _get_fy_table, _round_aud, calculate


def _round_signed_aud(val: float | Decimal) -> float:
    d = val if isinstance(val, Decimal) else Decimal(str(val))
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def audit(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Audit a lodged AU tax return against ATO pre-fill, STP, and supporting records."""
    raw = to_plain_dict(payload)
    fy = normalize_au_financial_year(
        raw.get("financial_year") or raw.get("assessment_year") or raw.get("tax_year"),
        default="2025-26",
    )
    fy_tbl = _get_fy_table(fy)
    ded_cfg = fy_tbl.get("deductions_and_super") or {}
    biz_cfg = fy_tbl.get("business") or {}

    filed = coerce_plain_dict(
        raw.get("lodged_return") or raw.get("filed_itr") or raw.get("filed_return")
    )
    actual = coerce_plain_dict(
        raw.get("ato_prefill_and_records")
        or raw.get("actual_truth_or_ais")
        or raw.get("actual_data")
    )
    raw_prof = coerce_plain_dict(raw.get("taxpayer_profile")) or coerce_plain_dict(raw.get("profile"))
    filed_prof = coerce_plain_dict(filed.get("taxpayer_profile"))
    actual_prof = coerce_plain_dict(actual.get("taxpayer_profile"))
    raw_bp = coerce_plain_dict(raw.get("business_profession")) or coerce_plain_dict(raw.get("business"))
    filed_bp = coerce_plain_dict(filed.get("business_profession")) or coerce_plain_dict(filed.get("business"))
    actual_bp = coerce_plain_dict(actual.get("business_profession")) or coerce_plain_dict(actual.get("business"))
    raw_ci = coerce_plain_dict(raw.get("company_income"))
    filed_ci = coerce_plain_dict(filed.get("company_income"))
    actual_ci = coerce_plain_dict(actual.get("company_income"))

    ent_raw = (
        filed.get("entity_type")
        or filed_bp.get("entity_type")
        or actual.get("entity_type")
        or actual_bp.get("entity_type")
        or raw_prof.get("entity_type")
        or raw_bp.get("entity_type")
        or raw.get("entity_type")
        or ("company" if (filed_ci or actual_ci or raw_ci) else "individual")
    )
    ent_norm_str = str(ent_raw).strip().lower().replace("-", "_").replace(" ", "_")
    if ent_norm_str in ("company", "pty_ltd", "domestic_company", "corporate"):
        entity_type = "company"
    elif ent_norm_str in ("sole_trader", "sole_proprietor", "abn", "abn_business"):
        entity_type = "sole_trader"
    elif ent_norm_str in ("partnership_trust", "partnership", "trust", "discretionary_trust", "unit_trust"):
        entity_type = "partnership_trust"
    else:
        entity_type = "individual"

    residency_status = str(
        raw_prof.get("residential_status")
        or raw_prof.get("residency_status")
        or filed.get("residential_status")
        or raw.get("residential_status")
        or "resident"
    )
    family_status = str(
        raw_prof.get("family_status") or filed.get("family_status") or raw.get("family_status") or "single"
    )
    dependent_children = int(
        _non_neg(raw_prof.get("dependent_children", filed.get("dependent_children", raw.get("dependent_children", 0))))
    )
    age_raw = next(
        (
            v
            for v in (
                raw_prof.get("age"),
                raw.get("age"),
                filed_prof.get("age"),
                filed.get("age"),
                actual_prof.get("age"),
                actual.get("age"),
            )
            if v is not None
        ),
        30,
    )
    age = int(_num(age_raw, 30))
    sapto_eligible = pick_optional_bool(
        raw_prof.get("sapto_eligible"),
        raw.get("sapto_eligible"),
        filed_prof.get("sapto_eligible"),
        filed.get("sapto_eligible"),
        actual_prof.get("sapto_eligible"),
        actual.get("sapto_eligible"),
    )

    # Extract filed amounts
    f_salary = _non_neg(
        filed.get("reported_salary", filed.get("reported_gross_salary", filed.get("gross_salary", 0.0)))
    )
    f_interest = _non_neg(
        filed.get("reported_interest", filed.get("savings_interest", filed.get("reported_other_income", 0.0)))
    )
    f_franked_cash = _non_neg(filed.get("reported_franked_dividend_cash", filed.get("franked_dividends", 0.0)))
    f_franking_credits = _non_neg(filed.get("reported_franking_credits", filed.get("franking_credits", 0.0)))
    f_dividends = _non_neg(filed.get("dividends", 0.0))
    f_cg_net = _non_neg(
        filed.get("reported_capital_gains_net", filed.get("reported_capital_gains", 0.0))
    )
    if (
        filed.get("reported_salary") is None
        and filed.get("reported_gross_salary") is None
        and filed.get("gross_salary") is None
        and filed.get("taxable_income_lodged") is not None
        and entity_type == "individual"
        and (f_interest + f_franked_cash + f_franking_credits + f_dividends + f_cg_net) == 0.0
    ):
        f_salary = _non_neg(filed.get("taxable_income_lodged"))

    car_km_cap = float(ded_cfg.get("car_km_cap", 5000))
    car_rate = float(ded_cfg.get("car_cents_per_km", 0.88))

    f_ded_raw = filed.get("claimed_deductions", filed.get("deductions_claimed", 0.0))
    f_ded_dict = coerce_plain_dict(f_ded_raw)
    if _is_mapping_or_model(f_ded_raw):
        f_wfh_car_work = (
            _non_neg(f_ded_dict.get("work_related_deductions", 0.0))
            + _non_neg(f_ded_dict.get("wfh_deduction", 0.0))
            + _non_neg(f_ded_dict.get("car_deduction", 0.0))
            + _non_neg(f_ded_dict.get("self_education", f_ded_dict.get("self_education_expenses", 0.0)))
        )
        f_super = _non_neg(f_ded_dict.get("personal_super_contribution", f_ded_dict.get("personal_super_deductible", 0.0)))
        f_dgr = _non_neg(f_ded_dict.get("dgr_donations", 0.0))
        f_other_ded = _non_neg(f_ded_dict.get("other_deductions", 0.0))
        f_ded_total = f_wfh_car_work + f_super + f_dgr + f_other_ded
    else:
        f_ded_total = _non_neg(f_ded_raw)
        f_wfh_car_work = f_ded_total
        f_super = 0.0
        f_dgr = 0.0
        f_other_ded = 0.0

    f_car_km = _non_neg(
        filed.get(
            "car_km_claimed",
            filed.get(
                "car_km",
                f_ded_dict.get("car_km_claimed", f_ded_dict.get("car_km", 0.0))
                if _is_mapping_or_model(f_ded_raw)
                else 0.0,
            ),
        )
        or raw.get("car_km_claimed", 0.0)
    )
    car_excess_amt = _round_aud(max(0.0, f_car_km - car_km_cap) * car_rate) if f_car_km > car_km_cap else 0.0

    f_payg = _non_neg(
        filed.get("payg_withheld_claimed", filed.get("tax_paid_claimed", filed.get("tds_claimed", 0.0)))
    )
    f_payg_inst = _non_neg(filed.get("payg_instalments", raw.get("payg_instalments", 0.0)))
    f_has_cover = pick_bool_flag(filed.get("has_private_hospital_cover"), raw.get("has_private_hospital_cover"), default=False)
    f_has_help = pick_bool_flag(filed.get("has_help_debt"), actual.get("has_help_debt"), raw.get("has_help_debt"), default=False)

    # Business & Company amounts (Sole Trader / Company)
    f_turnover = _non_neg(
        filed.get(
            "abn_turnover",
            filed.get(
                "turnover",
                filed_bp.get(
                    "abn_turnover",
                    filed_bp.get(
                        "turnover",
                        raw_bp.get(
                            "abn_turnover",
                            raw_bp.get(
                                "turnover",
                                raw.get("abn_turnover", raw.get("turnover", filed.get("reported_business_income", 0.0))),
                            ),
                        ),
                    ),
                ),
            ),
        )
    )
    f_biz_exp = _non_neg(
        filed.get(
            "operating_expenses",
            filed_bp.get("operating_expenses", raw_bp.get("operating_expenses", raw.get("operating_expenses", 0.0))),
        )
    )
    f_iawo = _non_neg(
        filed.get(
            "instant_asset_write_off",
            filed.get(
                "asset_cost",
                filed_bp.get(
                    "instant_asset_write_off",
                    filed_bp.get("asset_cost", raw_bp.get("instant_asset_write_off", raw_bp.get("asset_cost", 0.0))),
                ),
            ),
        )
    )
    f_co_rev = _non_neg(
        filed_ci.get(
            "trading_revenue",
            filed_bp.get(
                "trading_revenue",
                filed_bp.get(
                    "trading_income",
                    filed.get(
                        "trading_revenue",
                        filed.get(
                            "trading_income",
                            raw_ci.get(
                                "trading_revenue",
                                raw_bp.get(
                                    "trading_revenue",
                                    raw_bp.get("trading_income", raw.get("trading_revenue", raw.get("trading_income", f_turnover))),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        )
    )
    f_co_pass = _non_neg(
        filed_ci.get(
            "passive_interest_income",
            filed_bp.get(
                "passive_income",
                filed.get(
                    "passive_interest_income",
                    filed.get(
                        "passive_income",
                        raw_ci.get(
                            "passive_interest_income",
                            raw_bp.get("passive_income", raw.get("passive_interest_income", raw.get("passive_income", 0.0))),
                        ),
                    ),
                ),
            ),
        )
    )
    f_reg_biz_profit = _non_neg(
        filed.get(
            "regular_business_profit",
            filed.get(
                "regular_business_net_profit",
                filed_bp.get(
                    "regular_business_profit",
                    filed_bp.get("regular_business_net_profit", raw_bp.get("regular_business_profit", raw.get("regular_business_profit", 0.0))),
                ),
            ),
        )
    )
    f_undist_trust = _non_neg(
        filed.get(
            "undistributed_trust_income",
            filed_bp.get("undistributed_trust_income", raw_bp.get("undistributed_trust_income", raw.get("undistributed_trust_income", 0.0))),
        )
    )
    f_co_exp = _non_neg(
        filed_ci.get(
            "deductible_expenses",
            filed_bp.get(
                "operating_expenses",
                filed.get(
                    "deductible_expenses",
                    filed.get(
                        "operating_expenses",
                        raw_ci.get(
                            "deductible_expenses",
                            raw_bp.get("operating_expenses", raw.get("deductible_expenses", raw.get("operating_expenses", f_biz_exp))),
                        ),
                    ),
                ),
            ),
        )
    )

    # Extract actual / ATO pre-fill amounts
    a_salary = max(
        f_salary,
        _non_neg(
            actual.get(
                "stp_salary",
                actual.get("stp_gross_salary", actual.get("form16_gross_salary", f_salary)),
            )
        ),
    )
    a_interest = max(
        f_interest,
        _non_neg(
            actual.get(
                "ato_prefill_interest",
                actual.get("bank_interest", actual.get("ais_fd_interest", actual.get("ais_savings_interest", f_interest))),
            )
        ),
    )
    a_franked_cash = max(
        f_franked_cash,
        _non_neg(actual.get("franked_dividend_cash", actual.get("franked_dividends", f_franked_cash))),
    )
    a_franking_credits = max(
        f_franking_credits,
        _non_neg(actual.get("franking_credits", f_franking_credits)),
    )
    a_dividends = max(
        f_dividends,
        _non_neg(actual.get("unfranked_dividends", actual.get("ais_dividends", f_dividends))),
    )

    a_ltcg_gross = _non_neg(actual.get("gross_ltcg_held_12m", actual.get("ais_capital_gains", 0.0)))
    has_actual_ltcg = (actual.get("gross_ltcg_held_12m") is not None) or (
        _non_neg(actual.get("ais_capital_gains", 0.0)) > 0.0
    )

    # Substantiated deductions
    if "substantiated_deductions" in actual:
        a_ded_total = _non_neg(actual.get("substantiated_deductions"))
        a_wfh_hrs = 0.0
        a_car_km = 0.0
        a_dgr = 0.0
        a_super = _round_aud(min(f_super, a_ded_total))
        a_other_ded = _round_aud(max(0.0, a_ded_total - a_super))
    elif any(
        k in actual
        for k in (
            "eligible_wfh_hours",
            "eligible_car_km",
            "eligible_dgr_donations",
            "eligible_personal_super",
            "other_substantiated_deductions",
        )
    ):
        a_wfh_hrs = _non_neg(actual.get("eligible_wfh_hours", 0.0))
        a_car_km = _non_neg(actual.get("eligible_car_km", 0.0))
        a_dgr = _non_neg(actual.get("eligible_dgr_donations", 0.0))
        a_super = _non_neg(actual.get("eligible_personal_super", 0.0))
        a_other_ded = _non_neg(actual.get("other_substantiated_deductions", 0.0))
        a_ded_total = _round_aud(
            a_wfh_hrs * float(ded_cfg.get("wfh_fixed_rate_per_hour", 0.70))
            + min(a_car_km, car_km_cap) * car_rate
            + a_dgr
            + a_super
            + a_other_ded
        )
    else:
        a_ded_total = _round_aud(max(0.0, f_ded_total - car_excess_amt))
        a_wfh_hrs = 0.0
        a_car_km = 0.0
        a_dgr = f_dgr
        a_super = f_super
        a_other_ded = _round_aud(max(0.0, (f_wfh_car_work + f_other_ded) - car_excess_amt))

    a_payg = max(
        f_payg,
        _non_neg(actual.get("ato_prefill_payg_withheld", actual.get("payg_withheld", actual.get("form26as_total_tds", f_payg)))),
    )
    a_payg_inst = max(f_payg_inst, _non_neg(actual.get("payg_instalments", f_payg_inst)))
    a_has_cover = parse_bool_flag(actual.get("has_private_hospital_cover"), default=f_has_cover)
    a_has_help = parse_bool_flag(actual.get("has_help_debt"), default=f_has_help)

    a_turnover = max(
        f_turnover,
        _non_neg(
            actual.get(
                "abn_turnover",
                actual.get("turnover", actual_bp.get("abn_turnover", actual_bp.get("turnover", f_turnover))),
            )
        ),
    )
    a_biz_exp = _non_neg(actual.get("operating_expenses", actual_bp.get("operating_expenses", f_biz_exp)))
    a_iawo = _non_neg(
        actual.get(
            "instant_asset_write_off",
            actual.get("asset_cost", actual_bp.get("instant_asset_write_off", actual_bp.get("asset_cost", f_iawo))),
        )
    )
    a_co_rev = max(
        f_co_rev,
        _non_neg(
            actual_ci.get(
                "trading_revenue",
                actual_bp.get(
                    "trading_revenue",
                    actual_bp.get(
                        "trading_income",
                        actual.get(
                            "trading_revenue",
                            actual.get("trading_income", actual.get("abn_turnover", actual.get("turnover", f_co_rev))),
                        ),
                    ),
                ),
            )
        ),
    )
    a_co_pass = max(
        f_co_pass,
        _non_neg(
            actual_ci.get(
                "passive_interest_income",
                actual_bp.get(
                    "passive_income",
                    actual.get("passive_interest_income", actual.get("passive_income", f_co_pass)),
                ),
            )
        ),
    )
    a_reg_biz_profit = max(
        f_reg_biz_profit,
        _non_neg(
            actual.get(
                "regular_business_profit",
                actual.get(
                    "regular_business_net_profit",
                    actual_bp.get("regular_business_profit", actual_bp.get("regular_business_net_profit", f_reg_biz_profit)),
                ),
            )
        ),
    )
    a_undist_trust = max(
        f_undist_trust,
        _non_neg(
            actual.get(
                "undistributed_trust_income",
                actual_bp.get("undistributed_trust_income", f_undist_trust),
            )
        ),
    )
    a_co_exp = _non_neg(
        actual_ci.get(
            "deductible_expenses",
            actual_bp.get("operating_expenses", actual.get("deductible_expenses", actual.get("operating_expenses", f_co_exp))),
        )
    )

    is_rideshare = pick_bool_flag(
        actual.get("is_taxi_or_rideshare"),
        actual.get("is_rideshare"),
        actual_bp.get("is_taxi_or_rideshare"),
        actual_bp.get("is_rideshare"),
        filed.get("is_taxi_or_rideshare"),
        filed.get("is_rideshare"),
        filed_bp.get("is_taxi_or_rideshare"),
        filed_bp.get("is_rideshare"),
        raw_bp.get("is_taxi_or_rideshare"),
        raw_bp.get("is_rideshare"),
        raw.get("is_taxi_or_rideshare"),
        raw.get("is_rideshare"),
        default=False,
    )
    is_nfp = pick_bool_flag(
        actual.get("is_nfp"),
        actual_bp.get("is_nfp"),
        filed.get("is_nfp"),
        filed_bp.get("is_nfp"),
        raw_bp.get("is_nfp"),
        raw_prof.get("is_nfp"),
        raw.get("is_nfp"),
        default=False,
    )
    psi_passed_val = pick_optional_bool(
        actual.get("psi_results_test_passed"),
        actual.get("psi_passed"),
        actual_bp.get("psi_results_test_passed"),
        actual_bp.get("psi_passed"),
        filed.get("psi_results_test_passed"),
        filed.get("psi_passed"),
        filed_bp.get("psi_results_test_passed"),
        filed_bp.get("psi_passed"),
        raw_bp.get("psi_results_test_passed"),
        raw_bp.get("psi_passed"),
        raw.get("psi_results_test_passed"),
        raw.get("psi_passed"),
    )

    # Build filed vs actual calculation payloads
    filed_profile: dict[str, Any] = {
        "residential_status": residency_status,
        "entity_type": entity_type,
        "family_status": family_status,
        "dependent_children": dependent_children,
        "age": age,
        "has_private_hospital_cover": f_has_cover,
        "has_help_debt": f_has_help,
    }
    actual_profile: dict[str, Any] = {
        "residential_status": residency_status,
        "entity_type": entity_type,
        "family_status": family_status,
        "dependent_children": dependent_children,
        "age": age,
        "has_private_hospital_cover": a_has_cover,
        "has_help_debt": a_has_help,
    }
    if sapto_eligible is not None:
        filed_profile["sapto_eligible"] = sapto_eligible
        actual_profile["sapto_eligible"] = sapto_eligible

    filed_payload: dict[str, Any] = {
        "country": "AU",
        "financial_year": fy,
        "entity_type": entity_type,
        "taxpayer_profile": filed_profile,
        "salary": {"gross_salary": f_salary},
        "capital_gains": {"au_ltcg_gross": f_cg_net, "held_over_12_months": False},
        "other_income": {
            "bank_interest": f_interest,
            "franked_dividends": f_franked_cash,
            "franking_credits": f_franking_credits,
            "unfranked_dividends": f_dividends,
        },
        "deductions": {
            "personal_super_contribution": f_super,
            "other_deductions": _round_aud(max(0.0, f_ded_total - f_super)),
        },
        "taxes_paid": {"payg_withheld": f_payg, "payg_instalments": f_payg_inst},
    }
    actual_payload: dict[str, Any] = {
        "country": "AU",
        "financial_year": fy,
        "entity_type": entity_type,
        "taxpayer_profile": actual_profile,
        "salary": {"gross_salary": a_salary},
        "capital_gains": {
            "au_ltcg_gross": a_ltcg_gross if has_actual_ltcg else f_cg_net,
            "held_over_12_months": has_actual_ltcg,
        },
        "other_income": {
            "bank_interest": a_interest,
            "franked_dividends": a_franked_cash,
            "franking_credits": a_franking_credits,
            "unfranked_dividends": a_dividends,
        },
        "deductions": {
            "wfh_hours": a_wfh_hrs,
            "car_km": a_car_km,
            "dgr_donations": a_dgr,
            "personal_super_contribution": a_super,
            "other_deductions": a_other_ded,
        },
        "taxes_paid": {"payg_withheld": a_payg, "payg_instalments": a_payg_inst},
    }
    if entity_type in ("sole_trader", "partnership_trust") or f_turnover > 0 or a_turnover > 0:
        filed_payload["business_profession"] = {
            "entity_type": entity_type,
            "turnover": f_turnover,
            "operating_expenses": f_biz_exp,
            "instant_asset_write_off": f_iawo,
            "regular_business_profit": f_reg_biz_profit,
            "undistributed_trust_income": f_undist_trust,
            "is_taxi_or_rideshare": is_rideshare,
            "is_nfp": is_nfp,
            "psi_results_test_passed": psi_passed_val,
        }
        actual_payload["business_profession"] = {
            "entity_type": entity_type,
            "turnover": a_turnover,
            "operating_expenses": a_biz_exp,
            "instant_asset_write_off": a_iawo,
            "regular_business_profit": a_reg_biz_profit,
            "undistributed_trust_income": a_undist_trust,
            "is_taxi_or_rideshare": is_rideshare,
            "is_nfp": is_nfp,
            "psi_results_test_passed": psi_passed_val,
        }
    if entity_type == "company":
        f_agg = _non_neg(filed_bp.get("aggregated_turnover", raw_prof.get("aggregated_turnover", f_co_rev + f_co_pass)))
        a_agg = max(f_agg, _non_neg(actual_bp.get("aggregated_turnover", a_co_rev + a_co_pass)))
        f_bre = pick_optional_bool(
            filed.get("is_base_rate_entity"),
            filed_bp.get("is_base_rate_entity"),
            raw_bp.get("is_base_rate_entity"),
            raw_prof.get("is_base_rate_entity"),
            raw.get("is_base_rate_entity"),
        )
        a_bre = pick_optional_bool(
            actual.get("is_base_rate_entity"),
            actual_bp.get("is_base_rate_entity"),
        )
        if a_bre is None:
            a_bre = f_bre
        filed_payload["company_income"] = {
            "trading_revenue": f_co_rev,
            "passive_interest_income": f_co_pass,
            "deductible_expenses": f_co_exp,
        }
        filed_payload["business_profession"] = {
            "entity_type": "company",
            "aggregated_turnover": f_agg,
            "is_nfp": is_nfp,
        }
        if f_bre is not None:
            filed_payload["business_profession"]["is_base_rate_entity"] = f_bre
        actual_payload["company_income"] = {
            "trading_revenue": a_co_rev,
            "passive_interest_income": a_co_pass,
            "deductible_expenses": a_co_exp,
        }
        actual_payload["business_profession"] = {
            "entity_type": "company",
            "aggregated_turnover": a_agg,
            "is_nfp": is_nfp,
        }
        if a_bre is not None:
            actual_payload["business_profession"]["is_base_rate_entity"] = a_bre

    filed_calc = calculate(filed_payload)["selected_regime_result"]
    actual_calc = calculate(actual_payload)["selected_regime_result"]

    tax_filed_raw = filed.get("tax_liability_filed", filed.get("tax_liability_lodged"))
    tax_as_filed = _round_aud(
        _non_neg(tax_filed_raw)
        if tax_filed_raw is not None
        else filed_calc["total_tax_liability"]
    )
    correct_tax = actual_calc["total_tax_liability"]

    def _au_net_tax(calc_res: dict[str, Any]) -> float:
        ttl = float(calc_res.get("total_tax_liability", 0.0))
        excess_franking = max(
            0.0,
            float(calc_res.get("refund_due", 0.0)) - float(calc_res.get("taxes_paid_total", 0.0)),
        )
        return _round_signed_aud(ttl - excess_franking)

    def _au_cf_net_tax(patch: dict[str, Any]) -> float:
        cf_payload = {**actual_payload}
        for k, v in patch.items():
            if isinstance(v, dict) and isinstance(cf_payload.get(k), dict):
                cf_payload[k] = {**cf_payload[k], **v}
            else:
                cf_payload[k] = v
        return _au_net_tax(calculate(cf_payload)["selected_regime_result"])

    actual_net_tax = _au_net_tax(actual_calc)

    discrepancies: list[dict[str, Any]] = []
    underreported_income_total = 0.0
    health_penalty = 0
    high_risk_count = 0

    def _add_disc(
        disc_id: str,
        category: str,
        source: str,
        severity: str,
        item: str,
        f_amt: float,
        a_amt: float,
        tax_imp: float,
        section: str,
        explanation: str,
    ) -> None:
        imp = _round_aud(abs(tax_imp)) * (-1 if tax_imp < 0 else 1)
        discrepancies.append(
            {
                "id": disc_id,
                "category": category,
                "source": source,
                "source_ref": "tax_data/au/tax_knowledge_base.json",
                "severity": severity,
                "item": item,
                "filed_amount": _round_aud(f_amt),
                "actual_amount": _round_aud(a_amt),
                "ais_or_26as_amount": _round_aud(a_amt),
                "difference": round(a_amt - f_amt, 2),
                "tax_impact": imp,
                "tax_impact_aud": imp,
                "tax_impact_inr": imp,
                "section": section,
                "plain_english": explanation,
                "explanation": explanation,
            }
        )

    # 1. Salary STP mismatch
    if a_salary - f_salary >= 10:
        diff = a_salary - f_salary
        underreported_income_total += diff
        health_penalty += 22
        high_risk_count += 1
        without_sal = _au_cf_net_tax({"salary": {"gross_salary": f_salary}})
        sal_tax_imp = max(0.0, _round_aud(actual_net_tax - without_sal))
        _add_disc(
            "au_unreported_stp_salary",
            "Unreported Income",
            "ATO Single Touch Payroll (STP)",
            "high",
            "Salary & Wages (STP)",
            f_salary,
            a_salary,
            sal_tax_imp,
            "ITAA 1997 s 6-5",
            f"ATO STP pre-fill reports A${a_salary:,.2f} gross salary vs A${f_salary:,.2f} lodged.",
        )

    # 2. Unreported Bank Interest / Unfranked Dividends
    f_int_unfr = f_interest + f_dividends
    a_int_unfr = a_interest + a_dividends
    if a_int_unfr - f_int_unfr >= 10:
        diff = a_int_unfr - f_int_unfr
        underreported_income_total += diff
        health_penalty += 18
        high_risk_count += 1
        without_int_unfr = _au_cf_net_tax(
            {"other_income": {"bank_interest": f_interest, "unfranked_dividends": f_dividends}}
        )
        int_unfr_imp = max(0.0, _round_aud(actual_net_tax - without_int_unfr))
        _add_disc(
            "au_omitted_prefill_interest_dividends",
            "Unreported Pre-Fill Income",
            "ATO Pre-Fill (Bank / Share Registry)",
            "high",
            "Bank Interest & Unfranked Dividends",
            f_int_unfr,
            a_int_unfr,
            int_unfr_imp,
            "ITAA 1997 s 6-5 / ITAA 1936 s 44",
            f"ATO Pre-fill records A${a_int_unfr:,.2f} interest/dividends vs A${f_int_unfr:,.2f} lodged.",
        )

    # 2b. Unreported Franked Dividends (Cash Component)
    if a_franked_cash - f_franked_cash >= 10:
        diff_fr_cash = a_franked_cash - f_franked_cash
        underreported_income_total += diff_fr_cash
        health_penalty += 18
        high_risk_count += 1
        without_fr_cash = _au_cf_net_tax({"other_income": {"franked_dividends": f_franked_cash}})
        fr_cash_imp = max(0.0, _round_aud(actual_net_tax - without_fr_cash))
        _add_disc(
            "au_omitted_franked_dividends",
            "Unreported Pre-Fill Income",
            "ATO Pre-Fill / Share Registry",
            "high",
            "Franked Dividends (Cash Component)",
            f_franked_cash,
            a_franked_cash,
            fr_cash_imp,
            "ITAA 1936 s 44",
            f"ATO Pre-fill records A${a_franked_cash:,.2f} cash franked dividends vs A${f_franked_cash:,.2f} lodged.",
        )

    # 3. Missed Franking Credits
    if a_franking_credits - f_franking_credits >= 10:
        health_penalty += 8
        without_fc = _au_cf_net_tax({"other_income": {"franking_credits": f_franking_credits}})
        fc_imp = -max(0.0, _round_aud(without_fc - actual_net_tax))
        _add_disc(
            "au_unclaimed_franking_credits",
            "Missed Refundable Tax Offset",
            "ATO Pre-Fill / Dividend Statement",
            "medium",
            "Franking Credits (Div 207)",
            f_franking_credits,
            a_franking_credits,
            fc_imp,
            "ITAA 1997 Div 207",
            f"A${a_franking_credits:,.2f} franking credits in pre-fill were omitted from your return (refundable tax offset).",
        )

    # 4. Missed 50% CGT discount OR Omitted Capital Gains
    if has_actual_ltcg and f_cg_net > actual_calc["special_rate_income"] + 10:
        health_penalty += 8
        without_cgt_disc = _au_cf_net_tax(
            {"capital_gains": {"au_ltcg_gross": f_cg_net, "held_over_12_months": False}}
        )
        cgt_disc_imp = -max(0.0, _round_aud(without_cgt_disc - actual_net_tax))
        _add_disc(
            "au_missed_cgt_50pct_discount",
            "Overstated Capital Gain",
            "Div 115 CGT Review",
            "medium",
            "50% CGT Discount (>= 12 Months)",
            f_cg_net,
            actual_calc["special_rate_income"],
            cgt_disc_imp,
            "ITAA 1997 Div 115",
            f"Lodged A${f_cg_net:,.2f} capital gain without applying 50% CGT discount (eligible discounted gain A${actual_calc['special_rate_income']:,.2f}).",
        )
    elif has_actual_ltcg and actual_calc["special_rate_income"] > f_cg_net + 10:
        diff_cg = actual_calc["special_rate_income"] - f_cg_net
        underreported_income_total += diff_cg
        health_penalty += 20
        high_risk_count += 1
        without_cgt = _au_cf_net_tax(
            {"capital_gains": {"au_ltcg_gross": f_cg_net, "held_over_12_months": False}}
        )
        cgt_tax_imp = max(0.0, _round_aud(actual_net_tax - without_cgt))
        _add_disc(
            "au_omitted_capital_gains",
            "Unreported Capital Gains",
            "ATO Pre-Fill / Share & Property Registry",
            "high",
            "Discounted Net Capital Gains (Div 102 / Div 115)",
            f_cg_net,
            actual_calc["special_rate_income"],
            cgt_tax_imp,
            "ITAA 1997 Div 102 / Div 115",
            f"ATO records indicate A${actual_calc['special_rate_income']:,.2f} net capital gain (50% discount on A${a_ltcg_gross:,.2f} LTCG) vs A${f_cg_net:,.2f} lodged.",
        )

    # 5. Work-related deductions overclaim or missed super/DGR (deduplicated against 5,000 km cap excess)
    f_ded_excl_car_cap = max(0.0, f_ded_total - car_excess_amt)
    if f_ded_excl_car_cap - a_ded_total >= 10:
        diff_ded = f_ded_excl_car_cap - a_ded_total
        health_penalty += 18
        high_risk_count += 1
        with_filed_ded = _au_cf_net_tax(
            {
                "deductions": {
                    "wfh_hours": 0.0,
                    "car_km": 0.0,
                    "dgr_donations": 0.0,
                    "personal_super_contribution": f_super,
                    "other_deductions": _round_aud(max(0.0, f_ded_excl_car_cap - f_super)),
                }
            }
        )
        over_ded_imp = max(0.0, _round_aud(actual_net_tax - with_filed_ded))
        _add_disc(
            "au_unsubstantiated_deductions",
            "Over-Claimed Deductions",
            "Substantiation / PCG 2023/1 Check",
            "high",
            "Work-Related Deductions (WFH / Car)",
            f_ded_excl_car_cap,
            a_ded_total,
            over_ded_imp,
            "ITAA 1997 s 8-1 / Div 28",
            f"Claimed A${f_ded_excl_car_cap:,.2f} deductions vs A${a_ded_total:,.2f} substantiated by logs/receipts (excess A${diff_ded:,.2f}).",
        )
    elif a_ded_total - f_ded_total >= 10:
        diff_ded = a_ded_total - f_ded_total
        health_penalty += 8
        with_filed_ded_under = _au_cf_net_tax(
            {
                "deductions": {
                    "wfh_hours": 0.0,
                    "car_km": 0.0,
                    "dgr_donations": 0.0,
                    "personal_super_contribution": f_super,
                    "other_deductions": _round_aud(max(0.0, f_ded_total - f_super)),
                }
            }
        )
        missed_ded_imp = -max(0.0, _round_aud(with_filed_ded_under - actual_net_tax))
        _add_disc(
            "au_missed_deductions",
            "Missed Eligible Deductions",
            "Super / DGR / WFH Records",
            "medium",
            "Eligible Personal Super, DGR & Work Deductions",
            f_ded_total,
            a_ded_total,
            missed_ded_imp,
            "ITAA 1997 s 290-150 / Div 30",
            f"Substantiated eligible deductions total A${a_ded_total:,.2f} vs A${f_ded_total:,.2f} claimed (missed A${diff_ded:,.2f}).",
        )

    # 6. Car > 5,000 km cap check
    if f_car_km > car_km_cap:
        health_penalty += 12
        with_excess_car = _au_cf_net_tax(
            {
                "deductions": {
                    **actual_payload["deductions"],
                    "other_deductions": _round_aud(a_other_ded + car_excess_amt),
                }
            }
        )
        car_cap_imp = max(0.0, _round_aud(actual_net_tax - with_excess_car))
        _add_disc(
            "au_car_5000km_cap_breach",
            "Statutory Cap Exceeded",
            "ATO Cents-per-km Cap",
            "medium",
            f"Car Cents-per-km Claim (> {int(car_km_cap):,} km)",
            f_car_km,
            car_km_cap,
            car_cap_imp,
            "ITAA 1997 Div 28",
            f"Cents-per-km car claim used {f_car_km:.0f} km exceeding the {int(car_km_cap):,} km statutory limit (A${car_excess_amt:,.2f} disallowed).",
        )

    # 7. PAYG Withheld mismatch
    unclaimed_payg = max(0.0, a_payg - f_payg)
    if unclaimed_payg >= 10:
        health_penalty += 8
        _add_disc(
            "au_unclaimed_payg_withheld",
            "Unclaimed Tax Credit",
            "ATO STP PAYG Summary",
            "medium",
            "PAYG Withholding Credit",
            f_payg,
            a_payg,
            -unclaimed_payg,
            "TAA 1953 Sch 1",
            f"ATO STP records A${a_payg:,.2f} PAYG withheld vs A${f_payg:,.2f} claimed.",
        )

    # 7b. Missing / Overpaid MLS & Private Hospital Cover Mismatch
    mls_diff = _round_signed_aud(actual_calc["medicare_levy_surcharge"] - filed_calc["medicare_levy_surcharge"])
    if mls_diff > 1.0 and (not a_has_cover or f_has_cover != a_has_cover):
        health_penalty += 15
        high_risk_count += 1
        _add_disc(
            "au_missing_mls_no_cover",
            "Medicare Levy Surcharge (MLS)",
            "ATO Private Health Insurance Statement",
            "high",
            "Medicare Levy Surcharge Without Private Hospital Cover",
            filed_calc["medicare_levy_surcharge"],
            actual_calc["medicare_levy_surcharge"],
            mls_diff,
            "Medicare Levy Surcharge Act 1999",
            (
                f"Lodged return claimed private hospital cover (MLS A${filed_calc['medicare_levy_surcharge']:,.2f}), "
                f"but records show no eligible cover for MLS income A${actual_calc['mls_and_repayment_income']:,.2f}, "
                f"triggering A${actual_calc['medicare_levy_surcharge']:,.2f} MLS."
                if f_has_cover and not a_has_cover
                else f"Reconciled MLS income A${actual_calc['mls_and_repayment_income']:,.2f} without private hospital cover increases MLS from A${filed_calc['medicare_levy_surcharge']:,.2f} to A${actual_calc['medicare_levy_surcharge']:,.2f}."
            ),
        )
    elif mls_diff < -1.0 and (a_has_cover or f_has_cover != a_has_cover):
        health_penalty += 8
        _add_disc(
            "au_overpaid_mls_with_cover",
            "Medicare Levy Surcharge (MLS)",
            "ATO Private Health Insurance Statement",
            "medium",
            "Overpaid Medicare Levy Surcharge (Private Hospital Cover Omitted)",
            filed_calc["medicare_levy_surcharge"],
            actual_calc["medicare_levy_surcharge"],
            mls_diff,
            "Medicare Levy Surcharge Act 1999",
            (
                f"Lodged return omitted private hospital cover (MLS A${filed_calc['medicare_levy_surcharge']:,.2f}), "
                f"whereas health fund records confirm eligible cover (MLS A${actual_calc['medicare_levy_surcharge']:,.2f}), "
                f"enabling an A${abs(mls_diff):,.2f} refund amendment."
            ),
        )

    # 8. Business Compliance & Revenue Omission Checks (Sole Trader, Company, Partnership/Trust, Div 7A, PSI, SG, GST)
    if entity_type == "sole_trader" and a_turnover - f_turnover >= 10:
        diff_turn = a_turnover - f_turnover
        underreported_income_total += diff_turn
        health_penalty += 20
        high_risk_count += 1
        turn_tax_imp = max(0.0, _round_aud(actual_calc["total_tax_liability"] - filed_calc["total_tax_liability"]))
        _add_disc(
            "au_omitted_abn_turnover",
            "Unreported Business Income",
            "ATO BAS / ABN Turnover Records",
            "high",
            "Sole Trader ABN Gross Turnover",
            f_turnover,
            a_turnover,
            turn_tax_imp,
            "ITAA 1997 s 6-5",
            f"ATO BAS / business records show A${a_turnover:,.2f} ABN turnover vs A${f_turnover:,.2f} lodged in Business Schedule (underreported A${diff_turn:,.2f}).",
        )

    if entity_type == "company" and a_co_rev - f_co_rev >= 10:
        diff_co_rev = a_co_rev - f_co_rev
        underreported_income_total += diff_co_rev
        health_penalty += 20
        high_risk_count += 1
        co_rev_imp = max(0.0, _round_aud(actual_calc["total_tax_liability"] - filed_calc["total_tax_liability"]))
        _add_disc(
            "au_company_omitted_revenue",
            "Unreported Corporate Trading Revenue",
            "BAS G1 / Company Ledger Reconciliation",
            "high",
            "Company Trading Revenue (NAT 0656)",
            f_co_rev,
            a_co_rev,
            co_rev_imp,
            "ITAA 1997 s 6-5",
            f"Company BAS/sales records show A${a_co_rev:,.2f} trading revenue vs A${f_co_rev:,.2f} lodged on Company Tax Return (underreported A${diff_co_rev:,.2f}).",
        )

    if entity_type == "partnership_trust":
        if a_turnover - f_turnover >= 10:
            diff_pt_turn = a_turnover - f_turnover
            underreported_income_total += diff_pt_turn
            health_penalty += 20
            high_risk_count += 1
            pt_turn_imp = max(0.0, _round_aud(actual_calc["total_tax_liability"] - filed_calc["total_tax_liability"]))
            _add_disc(
                "au_partnership_trust_omitted_turnover",
                "Unreported Partnership / Trust Turnover",
                "Partnership / Trust BAS & Ledger",
                "high",
                "Partnership / Trust Gross Turnover",
                f_turnover,
                a_turnover,
                pt_turn_imp,
                "ITAA 1997 s 6-5 / ITAA 1936 Div 5 & Div 6",
                f"Partnership / Trust records show A${a_turnover:,.2f} gross turnover vs A${f_turnover:,.2f} lodged (underreported A${diff_pt_turn:,.2f}).",
            )
        elif a_reg_biz_profit - f_reg_biz_profit >= 10:
            diff_pt_prof = a_reg_biz_profit - f_reg_biz_profit
            underreported_income_total += diff_pt_prof
            health_penalty += 20
            high_risk_count += 1
            pt_prof_imp = max(0.0, _round_aud(actual_calc["total_tax_liability"] - filed_calc["total_tax_liability"]))
            _add_disc(
                "au_partnership_trust_omitted_profit",
                "Unreported Partnership / Trust Distribution",
                "Partnership / Trust Distribution Statement",
                "high",
                "Partnership / Trust Net Income Distribution",
                f_reg_biz_profit,
                a_reg_biz_profit,
                pt_prof_imp,
                "ITAA 1936 s 92 / s 97",
                f"Distribution records show A${a_reg_biz_profit:,.2f} net partnership/trust income vs A${f_reg_biz_profit:,.2f} lodged.",
            )
        if a_undist_trust - f_undist_trust >= 10:
            diff_ut = a_undist_trust - f_undist_trust
            underreported_income_total += diff_ut
            health_penalty += 20
            high_risk_count += 1
            ut_imp = max(0.0, _round_aud(actual_calc.get("s99a_trustee_tax", 0.0) - filed_calc.get("s99a_trustee_tax", 0.0)))
            _add_disc(
                "au_trust_omitted_undistributed_income",
                "Unreported Undistributed Trust Income (s 99A)",
                "Trust Deed / Beneficiary Resolution Review",
                "high",
                "Undistributed Trust Income (47% Trustee Tax)",
                f_undist_trust,
                a_undist_trust,
                ut_imp,
                "ITAA 1936 s 99A",
                f"Trust resolution records show A${a_undist_trust:,.2f} undistributed net trust income vs A${f_undist_trust:,.2f} lodged (taxed at 47% s 99A).",
            )

    compliance_tax_impact_due = 0.0
    div7a_loan = _non_neg(
        actual.get("div7a_loan_balance", actual_bp.get("div7a_loan_balance", raw.get("div7a_loan_balance", 0.0)))
    )
    div7a_int_paid = _non_neg(
        actual.get("div7a_interest_paid", actual_bp.get("div7a_interest_paid", raw.get("div7a_interest_paid", 0.0)))
    )
    div7a_rate = float(biz_cfg.get("div_7a_benchmark_interest_rate", 0.0837))
    if div7a_loan > 0.0 and div7a_int_paid < div7a_loan * div7a_rate * 0.99:
        req_int = _round_aud(div7a_loan * div7a_rate)
        div7a_imp = _round_aud(div7a_loan * 0.30)
        compliance_tax_impact_due += div7a_imp
        health_penalty += 22
        high_risk_count += 1
        _add_disc(
            "au_div7a_uncomplying_loan",
            "Division 7A Deemed Dividend Risk",
            "Company Loan Ledger",
            "high",
            "Shareholder Loan Below ATO Benchmark Rate",
            div7a_int_paid,
            req_int,
            div7a_imp,
            "ITAA 1936 Div 7A",
            f"Shareholder loan A${div7a_loan:,.2f} requires A${req_int:,.2f} benchmark interest ({div7a_rate*100:.2f}% in FY {fy}) or risks unfranked deemed dividend.",
        )

    if psi_passed_val is False:
        compliance_tax_impact_due += 2500.0
        health_penalty += 15
        high_risk_count += 1
        _add_disc(
            "au_psi_attribution_risk",
            "Personal Services Income (PSI)",
            "PSI Self-Assessment",
            "high",
            "Failed PSI Results Test / 80% Rule",
            0.0,
            1.0,
            2500.0,
            "ITAA 1997 Part 2-42",
            "Contractor income fails the PSI Results Test; business-style deductions (home office occupancy, associate wages) are restricted.",
        )

    emp_ote = _non_neg(
        actual.get("employee_ote_wages", actual_bp.get("employee_ote_wages", raw_bp.get("employee_ote_wages", raw.get("employee_ote_wages", 0.0))))
    )
    sg_paid = _non_neg(actual.get("sg_paid", actual_bp.get("sg_paid", raw_bp.get("sg_paid", raw.get("sg_paid", 0.0)))))
    sg_rate = float(ded_cfg.get("super_guarantee_rate", 0.12))
    if emp_ote > 0.0 and sg_paid + 10.0 < emp_ote * sg_rate:
        req_sg = _round_aud(emp_ote * sg_rate)
        sg_imp = _round_aud(req_sg - sg_paid)
        compliance_tax_impact_due += sg_imp
        health_penalty += 20
        high_risk_count += 1
        _add_disc(
            "au_sg_shortfall_sgc",
            "Superannuation Guarantee Shortfall",
            "STP vs SuperStream",
            "high",
            f"Super Guarantee ({sg_rate*100:.1f}%) Underpayment",
            sg_paid,
            req_sg,
            sg_imp,
            "SGAA 1992 (SGC)",
            f"Paid A${sg_paid:,.2f} SG vs A${req_sg:,.2f} required ({sg_rate*100:.1f}% on A${emp_ote:,.2f} OTE). Late SG triggers non-deductible SGC.",
        )

    gst_registered_val = pick_optional_bool(
        actual.get("gst_registered"),
        actual_bp.get("gst_registered"),
        filed.get("gst_registered"),
        filed_bp.get("gst_registered"),
        raw_bp.get("gst_registered"),
        raw.get("gst_registered"),
    )
    biz_turnover = _non_neg(
        actual.get(
            "abn_turnover",
            actual.get(
                "turnover",
                actual_bp.get(
                    "abn_turnover",
                    actual_bp.get("turnover", a_turnover or raw.get("abn_turnover", raw.get("turnover", 0.0))),
                ),
            ),
        )
    )
    gst_thresh = (
        float(biz_cfg.get("gst_taxi_rideshare_threshold", 0))
        if is_rideshare
        else float(biz_cfg.get("gst_nfp_threshold", 150000) if is_nfp else biz_cfg.get("gst_threshold", 75000))
    )
    gst_breach = (
        (biz_turnover > 0.0 if is_rideshare else biz_turnover >= gst_thresh)
        and gst_registered_val is False
    )
    if gst_breach:
        gst_imp = _round_aud(biz_turnover / 11.0)
        compliance_tax_impact_due += gst_imp
        health_penalty += 18
        high_risk_count += 1
        if is_rideshare:
            gst_item = "Rideshare / Taxi Turnover > A$0 Without GST Registration"
            gst_expl = f"Taxi/rideshare turnover A${biz_turnover:,.2f} requires mandatory GST registration from the first dollar (A$0 threshold)."
        elif is_nfp:
            gst_item = f"NFP Turnover >= A${int(gst_thresh):,} Without GST Registration"
            gst_expl = f"Non-profit turnover A${biz_turnover:,.2f} meets/exceeds the A${int(gst_thresh):,} mandatory GST registration threshold."
        else:
            gst_item = f"Turnover >= A${int(gst_thresh):,} Without GST Registration"
            gst_expl = f"Turnover A${biz_turnover:,.2f} meets/exceeds the A${int(gst_thresh):,} mandatory GST registration threshold."
        _add_disc(
            "au_unregistered_gst_threshold",
            "GST Registration Required",
            "BAS / Turnover Check",
            "high",
            gst_item,
            0.0,
            biz_turnover,
            gst_imp,
            "GST Act 1999 s 23-5" + (" / s 144-5" if is_rideshare else ""),
            gst_expl,
        )

    # Financial impact summary
    filed_net_tax = tax_as_filed if tax_filed_raw is not None else _au_net_tax(filed_calc)
    raw_delta_user_favor = (filed_net_tax - actual_net_tax) + unclaimed_payg - compliance_tax_impact_due
    overpaid_recoverable = _round_aud(max(0.0, raw_delta_user_favor))
    underpaid_due = _round_aud(max(0.0, -raw_delta_user_favor))

    health_score = max(10, min(100, 100 - health_penalty))
    health_status = (
        "healthy"
        if health_score >= 85 and high_risk_count == 0
        else ("needs_review" if health_score >= 60 else "action_required")
    )
    notice_risk = "high" if high_risk_count >= 1 else ("medium" if len(discrepancies) > 0 else "low")

    reconciliation_matrix = [
        {
            "head": "Gross Salary & Wages (STP)",
            "filed": _round_aud(f_salary),
            "form16": _round_aud(a_salary),
            "ais": _round_aud(a_salary),
            "form26as": _round_aud(a_salary),
            "status": "matched" if abs(a_salary - f_salary) < 10 else "mismatch",
        },
        {
            "head": "Interest & Dividends (ATO Pre-Fill)",
            "filed": _round_aud(f_int_unfr + f_franked_cash),
            "form16": 0.0,
            "ais": _round_aud(a_int_unfr + a_franked_cash + a_franking_credits),
            "form26as": _round_aud(a_franking_credits),
            "status": "matched"
            if abs((a_int_unfr + a_franked_cash + a_franking_credits) - (f_int_unfr + f_franked_cash + f_franking_credits)) < 10
            else "omitted_in_itr",
        },
        {
            "head": "Capital Gains (Net Div 102/115)",
            "filed": _round_aud(f_cg_net),
            "form16": 0.0,
            "ais": _round_aud(actual_calc["special_rate_income"]),
            "form26as": 0.0,
            "status": "matched"
            if abs(actual_calc["special_rate_income"] - f_cg_net) < 10
            else ("omitted_in_itr" if actual_calc["special_rate_income"] > f_cg_net else "mismatch"),
        },
        {
            "head": "Work & Super Deductions",
            "filed": _round_aud(f_ded_total),
            "form16": _round_aud(a_ded_total),
            "ais": _round_aud(a_ded_total),
            "form26as": 0.0,
            "status": "matched" if abs(f_ded_total - a_ded_total) < 10 else "mismatch",
        },
        {
            "head": "PAYG Withheld Credits",
            "filed": _round_aud(f_payg),
            "form16": _round_aud(a_payg),
            "ais": _round_aud(a_payg),
            "form26as": _round_aud(a_payg),
            "status": "matched" if unclaimed_payg < 10 else "unclaimed_tds",
        },
    ]
    if entity_type == "sole_trader":
        reconciliation_matrix.append(
            {
                "head": "ABN Business Turnover",
                "filed": _round_aud(f_turnover),
                "form16": _round_aud(a_turnover),
                "ais": _round_aud(a_turnover),
                "form26as": 0.0,
                "status": "matched" if abs(a_turnover - f_turnover) < 10 else "omitted_in_itr",
            }
        )
    elif entity_type == "company":
        reconciliation_matrix.append(
            {
                "head": "Company Trading Revenue (NAT 0656)",
                "filed": _round_aud(f_co_rev),
                "form16": _round_aud(a_co_rev),
                "ais": _round_aud(a_co_rev),
                "form26as": 0.0,
                "status": "matched" if abs(a_co_rev - f_co_rev) < 10 else "omitted_in_itr",
            }
        )
    elif entity_type == "partnership_trust":
        f_pt_val = f_turnover if (a_turnover > 0 or f_turnover > 0) else f_reg_biz_profit
        a_pt_val = a_turnover if (a_turnover > 0 or f_turnover > 0) else a_reg_biz_profit
        reconciliation_matrix.append(
            {
                "head": "Partnership / Trust Income",
                "filed": _round_aud(f_pt_val),
                "form16": _round_aud(a_pt_val),
                "ais": _round_aud(a_pt_val),
                "form26as": 0.0,
                "status": "matched" if abs(a_pt_val - f_pt_val) < 10 else "omitted_in_itr",
            }
        )

    if len(discrepancies) == 0:
        remediation = {
            "recommended_section": "s 170 ITAA 1936 (No Amendment Needed)",
            "form_type": "ATO Notice of Assessment Confirmed",
            "deadline": "N/A",
            "additional_tax_pct": 0.0,
            "can_claim_refund": False,
            "steps": ["Your lodged return matches ATO Pre-Fill, STP, and substantiated deduction records."],
        }
    else:
        remediation = {
            "recommended_section": "s 170 ITAA 1936",
            "form_type": "myGov ATO Online Amendment (Individual / Business)",
            "deadline": f"Within 2 years of NOA issue date (individuals/SBEs) or 4 years (complex entities) for FY {fy}",
            "additional_tax_pct": 0.0,
            "can_claim_refund": overpaid_recoverable > 0,
            "steps": [
                "Log in to myGov -> Australian Taxation Office -> Tax -> Lodgments -> Income tax -> Amend.",
                f"Reconcile ATO Pre-Fill income (A${a_int_unfr:,.2f} interest/dividends, A${a_franking_credits:,.2f} franking credits) and substantiated deductions (A${a_ded_total:,.2f}).",
                "Submit voluntary amendment before an ATO audit review letter to minimise shortfall interest charge (SIC) and administrative penalties.",
            ],
        }

    summary = (
        f"AU FY {fy} Audit: "
        + (
            f"Found {len(discrepancies)} discrepancy(ies) across ATO Pre-Fill & records."
            if discrepancies
            else "Lodged return reconciles cleanly with ATO Pre-Fill & STP."
        )
    )

    fin_impact = {
        "tax_as_filed": tax_as_filed,
        "correct_optimal_tax": correct_tax,
        "optimal_regime": actual_calc["regime"],
        "net_overpaid_or_refundable": overpaid_recoverable,
        "overpaid_refund_recoverable": overpaid_recoverable,
        "additional_tax_due": underpaid_due,
        "underpaid_tax_due": underpaid_due,
        "unclaimed_tds": _round_aud(unclaimed_payg),
        "unclaimed_payg": _round_aud(unclaimed_payg),
        "underreported_income_total": _round_aud(underreported_income_total),
        "net_delta": round(overpaid_recoverable - underpaid_due, 2),
    }

    return {
        "country": "AU",
        "assessment_year": fy,
        "financial_year": fy,
        "health_score": health_score,
        "audit_health_score": health_score,
        "status": health_status,
        "notice_risk": notice_risk,
        "notice_risk_level": notice_risk,
        "summary": summary,
        "filed_summary": filed_calc,
        "recomputed_optimal_summary": actual_calc,
        "financial_impact": fin_impact,
        "net_financial_impact": fin_impact,
        "discrepancies": discrepancies,
        "reconciliation_matrix": reconciliation_matrix,
        "remediation": remediation,
        "remediation_recommendation": remediation,
    }
