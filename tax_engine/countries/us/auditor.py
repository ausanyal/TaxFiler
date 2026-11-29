"""United States (`US`) IRS Transcript & CP2000 Past Return Auditor (`tax_engine/countries/us/auditor.py`).

Reconciles filed Form 1040 / 1120-S against IRS Wage & Income Transcripts
(W-2, 1099-NEC, 1099-INT, 1099-DIV, 1099-B), computes exact CP2000 Schedule C/SE/QBI
rebuttals, and flags IRS DIF audit triggers (S-Corp $0 W-2, § 183 hobby loss, 100% vehicle, SALT cap).
"""

from __future__ import annotations

from typing import Any

from ...schemas import _non_neg, _num, coerce_plain_dict, parse_optional_bool, pick_bool_flag, to_plain_dict
from .calculator import _get_ty_table, _normalize_entity_type, _normalize_filing_status, _round_cents, calculate


def _pick_non_none(*vals: Any, default: Any = None) -> Any:
    for v in vals:
        if v is not None:
            return v
    return default


def audit(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Audit a US return against IRS Wage & Income Transcript and substantiation records."""
    raw = to_plain_dict(payload)
    yr_raw = str(raw.get("tax_year") or raw.get("assessment_year") or "2025")
    tax_year = "2025" if "2025" in yr_raw and "2026" not in yr_raw else "2026"
    ty_tbl = _get_ty_table(tax_year)
    sch_a_cfg = ty_tbl.get("schedule_a") or {}

    filed = coerce_plain_dict(raw.get("filed_return") or raw.get("filed_itr"))
    transcript = coerce_plain_dict(
        raw.get("irs_transcript_and_records")
        or raw.get("actual_truth_or_ais")
        or raw.get("actual_data")
    )
    raw_prof = coerce_plain_dict(raw.get("taxpayer_profile")) or coerce_plain_dict(raw.get("profile"))
    filed_prof = coerce_plain_dict(filed.get("taxpayer_profile"))
    actual_prof = coerce_plain_dict(transcript.get("taxpayer_profile"))
    raw_bp = coerce_plain_dict(raw.get("business_profession")) or coerce_plain_dict(raw.get("business"))
    filed_bp = coerce_plain_dict(filed.get("business_profession")) or coerce_plain_dict(filed.get("business"))
    actual_bp = coerce_plain_dict(transcript.get("business_profession")) or coerce_plain_dict(transcript.get("business"))
    raw_ded = coerce_plain_dict(raw.get("deductions"))

    filing_status = _normalize_filing_status(
        raw.get("filing_status") or raw_prof.get("filing_status") or filed.get("filing_status") or "single"
    )
    age = int(
        _num(
            _pick_non_none(
                raw_prof.get("age"),
                raw.get("age"),
                filed_prof.get("age"),
                filed.get("age"),
                actual_prof.get("age"),
                transcript.get("age"),
                default=32,
            ),
            32,
        )
    )
    is_blind = pick_bool_flag(
        raw_prof.get("is_blind"),
        raw.get("is_blind"),
        filed_prof.get("is_blind"),
        filed.get("is_blind"),
        actual_prof.get("is_blind"),
        transcript.get("is_blind"),
        default=False,
    )
    spouse_age = int(
        _num(
            _pick_non_none(
                raw_prof.get("spouse_age"),
                raw.get("spouse_age"),
                filed_prof.get("spouse_age"),
                filed.get("spouse_age"),
                actual_prof.get("spouse_age"),
                transcript.get("spouse_age"),
                default=age,
            ),
            age,
        )
    )
    spouse_blind = pick_bool_flag(
        raw_prof.get("spouse_blind"),
        raw.get("spouse_blind"),
        filed_prof.get("spouse_blind"),
        filed.get("spouse_blind"),
        actual_prof.get("spouse_blind"),
        transcript.get("spouse_blind"),
        default=False,
    )
    spouse_itemizes = pick_bool_flag(
        raw_prof.get("spouse_itemizes"),
        raw.get("spouse_itemizes"),
        filed_prof.get("spouse_itemizes"),
        filed.get("spouse_itemizes"),
        actual_prof.get("spouse_itemizes"),
        transcript.get("spouse_itemizes"),
        default=False,
    )
    qualifying_children_under_17 = max(
        0,
        int(
            _num(
                _pick_non_none(
                    raw_prof.get("qualifying_children_under_17"),
                    raw.get("qualifying_children_under_17"),
                    filed_prof.get("qualifying_children_under_17"),
                    filed.get("qualifying_children_under_17"),
                    actual_prof.get("qualifying_children_under_17"),
                    transcript.get("qualifying_children_under_17"),
                    default=0,
                ),
                0,
            )
        ),
    )
    qualifying_children_eitc = max(
        qualifying_children_under_17,
        int(
            _num(
                _pick_non_none(
                    raw_prof.get("qualifying_children_eitc"),
                    raw.get("qualifying_children_eitc"),
                    filed_prof.get("qualifying_children_eitc"),
                    filed.get("qualifying_children_eitc"),
                    actual_prof.get("qualifying_children_eitc"),
                    transcript.get("qualifying_children_eitc"),
                    default=0,
                ),
                0,
            )
        ),
    )
    is_full_time_student = pick_bool_flag(
        raw_prof.get("is_full_time_student"),
        raw.get("is_full_time_student"),
        filed_prof.get("is_full_time_student"),
        filed.get("is_full_time_student"),
        actual_prof.get("is_full_time_student"),
        transcript.get("is_full_time_student"),
        default=False,
    )
    is_dependent = pick_bool_flag(
        raw_prof.get("is_dependent"),
        raw.get("is_dependent"),
        filed_prof.get("is_dependent"),
        filed.get("is_dependent"),
        actual_prof.get("is_dependent"),
        transcript.get("is_dependent"),
        default=False,
    )
    itr_hint = str(filed.get("itr_form") or filed.get("itr_form_filed") or raw.get("itr_form") or "").strip().upper()
    ent_bp_merged = {**raw_bp, **filed_bp, **actual_bp}
    if (
        not ent_bp_merged.get("entity_type")
        and not raw_prof.get("entity_type")
        and not raw.get("entity_type")
    ):
        if filed.get("entity_type"):
            ent_bp_merged["entity_type"] = filed.get("entity_type")
        elif "1120-S" in itr_hint or "1120S" in itr_hint:
            ent_bp_merged["entity_type"] = "s_corp"
        elif "1120" in itr_hint:
            ent_bp_merged["entity_type"] = "c_corp"
        elif "1065" in itr_hint:
            ent_bp_merged["entity_type"] = "partnership"
    entity_type = _normalize_entity_type(raw, raw_prof, ent_bp_merged)

    # Filed amounts
    f_w2 = _non_neg(
        filed.get("reported_w2_wages", filed.get("reported_gross_salary", filed.get("gross_salary", 0.0)))
    )
    f_nec = _non_neg(
        filed.get("reported_nec_1099", filed.get("reported_business_income", 0.0))
        if entity_type in ("individual", "sole_proprietor")
        else filed.get("reported_nec_1099", 0.0)
    )
    f_int_div = _non_neg(
        filed.get("reported_interest_dividends", filed.get("reported_other_income", 0.0))
    )
    f_cg = _non_neg(filed.get("reported_capital_gains", 0.0))
    f_withheld = _non_neg(
        filed.get("tax_paid_withheld", filed.get("tax_paid_claimed", filed.get("tds_claimed", 0.0)))
    )

    f_ded_raw = filed.get("claimed_deductions", {})
    f_salt_claimed = _non_neg(
        filed.get("salt_paid", raw_ded.get("salt_paid", raw.get("salt_paid", 0.0)))
    )
    f_k401 = _non_neg(filed.get("k401_contribution", raw_ded.get("k401_contribution", raw.get("k401_contribution", 0.0))))
    f_hsa = _non_neg(filed.get("hsa_contribution", raw_ded.get("hsa_contribution", raw.get("hsa_contribution", 0.0))))
    f_ira = _non_neg(filed.get("ira_contribution", raw_ded.get("ira_contribution", raw.get("ira_contribution", 0.0))))
    f_hsa_cov = str(
        filed.get("hsa_coverage")
        or raw_ded.get("hsa_coverage")
        or raw.get("hsa_coverage")
        or "self"
    ).strip().lower()
    f_itemized = _non_neg(filed.get("itemized_deductions", raw_ded.get("us_itemized_deductions", 0.0)))
    f_ded_dict = coerce_plain_dict(f_ded_raw)
    if f_ded_dict:
        f_k401 = max(f_k401, _non_neg(f_ded_dict.get("k401_contribution", f_ded_dict.get("sec_80c", 0.0))))
        f_hsa = max(f_hsa, _non_neg(f_ded_dict.get("hsa_contribution", 0.0)))
        f_ira = max(f_ira, _non_neg(f_ded_dict.get("ira_contribution", 0.0)))
        if f_ded_dict.get("hsa_coverage"):
            f_hsa_cov = str(f_ded_dict.get("hsa_coverage")).strip().lower()
        f_salt_claimed = max(f_salt_claimed, _non_neg(f_ded_dict.get("salt_paid", 0.0)))
        f_itemized = max(f_itemized, _non_neg(f_ded_dict.get("us_itemized_deductions", f_ded_dict.get("itemized_deductions", 0.0))))
    if f_hsa_cov not in ("self", "family"):
        f_hsa_cov = "family" if "family" in f_hsa_cov else "self"
    f_itemized_filed = max(f_itemized, f_salt_claimed) if f_salt_claimed > 0.0 else f_itemized

    # Business entity amounts (S-Corp / Partnership / C-Corp)
    f_k1 = _non_neg(
        filed.get("k1_ordinary_income", filed_bp.get("k1_ordinary_income", raw.get("k1_ordinary_income", raw_bp.get("k1_ordinary_income", 0.0))))
    )
    f_officer_w2 = _non_neg(
        filed.get("officer_w2_salary", filed_bp.get("officer_w2_salary", raw.get("scorp_officer_w2", raw_bp.get("officer_w2_salary", f_w2))))
    )
    f_707c = _non_neg(
        filed.get(
            "guaranteed_payments_707c",
            filed_bp.get("guaranteed_payments_707c", raw.get("guaranteed_payments_707c", raw_bp.get("guaranteed_payments_707c", 0.0))),
        )
    )
    f_gross_rev = _non_neg(
        filed.get(
            "gross_revenue",
            filed.get(
                "reported_business_income",
                filed_bp.get(
                    "gross_revenue",
                    filed_bp.get("turnover", raw_bp.get("gross_revenue", raw.get("scorp_revenue", raw.get("gross_revenue", 0.0)))),
                ),
            ),
        )
    )
    f_op_exp = _non_neg(
        filed.get(
            "operating_expenses",
            filed_bp.get("operating_expenses", raw_bp.get("operating_expenses", raw.get("scorp_operating_expenses", raw.get("operating_expenses", 0.0)))),
        )
    )
    f_meals = _non_neg(
        filed.get("meals_expense", filed_bp.get("meals_expense", raw.get("meals_expense", raw.get("scorp_meals_gross", 0.0))))
    )
    f_sec179 = _non_neg(filed.get("sec_179_expense", filed_bp.get("sec_179_expense", raw.get("sec_179_expense", raw_bp.get("sec_179_expense", 0.0)))))
    f_bonus = _non_neg(filed.get("bonus_depreciation", filed_bp.get("bonus_depreciation", raw.get("bonus_depreciation", raw_bp.get("bonus_depreciation", 0.0)))))
    f_reg_biz_profit = _non_neg(
        filed.get("regular_business_profit", filed_bp.get("regular_business_profit", raw_bp.get("regular_business_profit", 0.0)))
    )

    # Actual / IRS Transcript amounts
    a_w2 = max(
        f_w2,
        _non_neg(transcript.get("w2_wages", transcript.get("form16_gross_salary", f_w2))),
    )
    a_nec_gross = _non_neg(
        transcript.get("nec_1099_gross", transcript.get("nec_1099_income", f_nec))
    )
    a_sch_c_exp = _non_neg(transcript.get("eligible_schedule_c_expenses", 0.0))
    a_nec_net = max(f_nec, max(0.0, a_nec_gross - a_sch_c_exp))

    a_int = _non_neg(
        transcript.get(
            "interest_1099_int",
            transcript.get("ais_savings_interest", transcript.get("ais_fd_interest", 0.0)),
        )
    )
    a_div = _non_neg(transcript.get("dividends_1099_div", transcript.get("ais_dividends", 0.0)))
    a_int_div = max(f_int_div, a_int + a_div)
    a_cg = max(f_cg, _non_neg(transcript.get("cg_1099_b", transcript.get("ais_capital_gains", f_cg))))
    a_withheld = max(
        f_withheld,
        _non_neg(
            transcript.get(
                "federal_withheld",
                transcript.get("irs_transcript_withheld", transcript.get("form26as_total_tds", f_withheld)),
            )
        ),
    )

    a_k1 = max(f_k1, _non_neg(transcript.get("k1_ordinary_income", actual_bp.get("k1_ordinary_income", f_k1))))
    a_officer_w2 = max(f_officer_w2, _non_neg(transcript.get("officer_w2_salary", actual_bp.get("officer_w2_salary", f_officer_w2))))
    a_707c = max(f_707c, _non_neg(transcript.get("guaranteed_payments_707c", actual_bp.get("guaranteed_payments_707c", f_707c))))
    a_gross_rev = max(
        f_gross_rev,
        _non_neg(transcript.get("gross_revenue", actual_bp.get("gross_revenue", actual_bp.get("turnover", f_gross_rev)))),
    )
    a_op_exp = _non_neg(transcript.get("operating_expenses", actual_bp.get("operating_expenses", f_op_exp)))
    a_meals = _non_neg(transcript.get("meals_expense", actual_bp.get("meals_expense", f_meals)))
    a_sec179 = _non_neg(transcript.get("sec_179_expense", actual_bp.get("sec_179_expense", f_sec179)))
    a_bonus = _non_neg(transcript.get("bonus_depreciation", actual_bp.get("bonus_depreciation", f_bonus)))
    a_reg_biz_profit = max(
        f_reg_biz_profit,
        _non_neg(transcript.get("regular_business_profit", actual_bp.get("regular_business_profit", f_reg_biz_profit))),
    )

    has_t_hsa = any(
        k in transcript
        for k in ("hsa_contribution", "eligible_hsa_contribution", "form_5498_sa_hsa", "w2_box12_w_hsa")
    )
    a_hsa = (
        _non_neg(
            transcript.get(
                "hsa_contribution",
                transcript.get(
                    "eligible_hsa_contribution",
                    transcript.get("form_5498_sa_hsa", transcript.get("w2_box12_w_hsa", f_hsa)),
                ),
            )
        )
        if has_t_hsa
        else f_hsa
    )
    a_hsa_cov = str(transcript.get("hsa_coverage") or f_hsa_cov).strip().lower()
    if a_hsa_cov not in ("self", "family"):
        a_hsa_cov = "family" if "family" in a_hsa_cov else "self"

    has_t_ira = any(
        k in transcript
        for k in ("ira_contribution", "eligible_ira_contribution", "form_5498_ira")
    )
    a_ira = (
        _non_neg(
            transcript.get(
                "ira_contribution",
                transcript.get("eligible_ira_contribution", transcript.get("form_5498_ira", f_ira)),
            )
        )
        if has_t_ira
        else f_ira
    )

    ccorp_meals_100pct = entity_type == "c_corp" and (
        parse_optional_bool(filed.get("meals_deducted_100pct")) is True
        or parse_optional_bool(transcript.get("meals_100pct_claimed")) is True
        or parse_optional_bool(raw.get("meals_deducted_100pct")) is True
    )
    ccorp_meals_modeled_in_filed = ccorp_meals_100pct and f_meals > 0

    filed_bp_payload: dict[str, Any] = {"entity_type": entity_type}
    actual_bp_payload: dict[str, Any] = {"entity_type": entity_type}
    if entity_type in ("s_corp", "partnership", "c_corp"):
        if f_gross_rev > 0:
            filed_bp_payload["gross_revenue"] = f_gross_rev
        if f_op_exp > 0:
            filed_bp_payload["operating_expenses"] = f_op_exp
        if f_meals > 0:
            filed_bp_payload["meals_expense"] = f_meals * 2.0 if (ccorp_meals_modeled_in_filed and f_gross_rev > 0) else f_meals
        if f_sec179 > 0:
            filed_bp_payload["sec_179_expense"] = f_sec179
        if f_bonus > 0:
            filed_bp_payload["bonus_depreciation"] = f_bonus
        if f_reg_biz_profit > 0:
            filed_bp_payload["regular_business_profit"] = (
                max(0.0, f_reg_biz_profit - f_meals * 0.50)
                if (ccorp_meals_modeled_in_filed and f_gross_rev == 0)
                else f_reg_biz_profit
            )
        if entity_type == "s_corp":
            filed_bp_payload["officer_w2_salary"] = f_officer_w2
            if f_k1 > 0 or any("k1_ordinary_income" in d for d in (filed, filed_bp, raw, raw_bp)):
                filed_bp_payload["k1_ordinary_income"] = f_k1
        elif entity_type == "partnership":
            filed_bp_payload["guaranteed_payments_707c"] = f_707c
            if f_k1 > 0 or any("k1_ordinary_income" in d for d in (filed, filed_bp, raw, raw_bp)):
                filed_bp_payload["k1_ordinary_income"] = f_k1

        if a_gross_rev > 0:
            actual_bp_payload["gross_revenue"] = a_gross_rev
        if a_op_exp > 0:
            actual_bp_payload["operating_expenses"] = a_op_exp
        if a_meals > 0:
            actual_bp_payload["meals_expense"] = a_meals
        if a_sec179 > 0:
            actual_bp_payload["sec_179_expense"] = a_sec179
        if a_bonus > 0:
            actual_bp_payload["bonus_depreciation"] = a_bonus
        if a_reg_biz_profit > 0:
            actual_bp_payload["regular_business_profit"] = a_reg_biz_profit
        if entity_type == "s_corp":
            actual_bp_payload["officer_w2_salary"] = a_officer_w2
            if a_k1 > 0 or any("k1_ordinary_income" in d for d in (transcript, actual_bp)) or "k1_ordinary_income" in filed_bp_payload:
                actual_bp_payload["k1_ordinary_income"] = a_k1
        elif entity_type == "partnership":
            actual_bp_payload["guaranteed_payments_707c"] = a_707c
            if a_k1 > 0 or any("k1_ordinary_income" in d for d in (transcript, actual_bp)) or "k1_ordinary_income" in filed_bp_payload:
                actual_bp_payload["k1_ordinary_income"] = a_k1

    us_profile_payload: dict[str, Any] = {
        "filing_status": filing_status,
        "entity_type": entity_type,
        "age": age,
        "is_blind": is_blind,
        "spouse_age": spouse_age,
        "spouse_blind": spouse_blind,
        "spouse_itemizes": spouse_itemizes,
        "qualifying_children_under_17": qualifying_children_under_17,
        "qualifying_children_eitc": qualifying_children_eitc,
        "is_full_time_student": is_full_time_student,
        "is_dependent": is_dependent,
    }

    filed_payload: dict[str, Any] = {
        "country": "US",
        "tax_year": tax_year,
        "filing_status": filing_status,
        "entity_type": entity_type,
        "taxpayer_profile": dict(us_profile_payload),
        "business_profession": filed_bp_payload,
        "deductions": {
            "k401_contribution": f_k401,
            "hsa_contribution": f_hsa,
            "hsa_coverage": f_hsa_cov,
            "ira_contribution": f_ira,
        },
        "w2_wages": f_w2,
        "nec_1099_income": f_nec,
        "interest_dividends": f_int_div,
        "long_term_cg": f_cg,
        "k401_contribution": f_k401,
        "hsa_contribution": f_hsa,
        "hsa_coverage": f_hsa_cov,
        "ira_contribution": f_ira,
        "itemized_deductions": f_itemized_filed,
        "federal_withheld": f_withheld,
    }
    filed_calc = calculate(filed_payload)["selected_regime_result"]

    actual_base_payload: dict[str, Any] = {
        "country": "US",
        "tax_year": tax_year,
        "filing_status": filing_status,
        "entity_type": entity_type,
        "taxpayer_profile": dict(us_profile_payload),
        "business_profession": actual_bp_payload,
        "deductions": {
            "k401_contribution": f_k401,
            "hsa_contribution": a_hsa,
            "hsa_coverage": a_hsa_cov,
            "ira_contribution": a_ira,
        },
        "w2_wages": a_w2,
        "nec_1099_income": a_nec_net,
        "interest_dividends": a_int_div,
        "long_term_cg": a_cg,
        "k401_contribution": f_k401,
        "hsa_contribution": a_hsa,
        "hsa_coverage": a_hsa_cov,
        "ira_contribution": a_ira,
        "itemized_deductions": f_itemized_filed,
        "federal_withheld": a_withheld,
    }
    actual_pre_itemized_agi = calculate(actual_base_payload)["selected_regime_result"]["adjusted_gross_income"]

    salt_cap_base = float(sch_a_cfg.get("salt_cap_mfs", 20000) if filing_status == "mfs" else sch_a_cfg.get("salt_cap", 40000))
    salt_phase_magi = float(sch_a_cfg.get("salt_phaseout_magi_mfs", 250000) if filing_status == "mfs" else sch_a_cfg.get("salt_phaseout_magi", 500000))
    salt_floor = float(sch_a_cfg.get("salt_floor_mfs", 5000) if filing_status == "mfs" else sch_a_cfg.get("salt_floor", 10000))
    salt_rate = float(sch_a_cfg.get("salt_phaseout_rate", 0.30))
    eff_salt_cap = max(salt_floor, salt_cap_base - max(0.0, actual_pre_itemized_agi - salt_phase_magi) * salt_rate)
    salt_excess = max(0.0, f_salt_claimed - eff_salt_cap)
    if "verified_itemized_deductions" in transcript and transcript.get("verified_itemized_deductions") is not None:
        a_itemized = _round_cents(_non_neg(transcript.get("verified_itemized_deductions")))
    elif "itemized_deductions" in transcript and transcript.get("itemized_deductions") is not None:
        a_itemized = _round_cents(max(0.0, _non_neg(transcript.get("itemized_deductions")) - salt_excess))
    else:
        a_itemized = _round_cents(max(0.0, f_itemized_filed - salt_excess))

    actual_payload: dict[str, Any] = {
        **actual_base_payload,
        "itemized_deductions": a_itemized,
    }
    actual_calc = calculate(actual_payload)["selected_regime_result"]

    tax_as_filed = _round_cents(
        _non_neg(filed["tax_liability_filed"])
        if filed.get("tax_liability_filed") is not None
        else filed_calc["total_tax_liability"]
    )
    rebuttal_total_tax = actual_calc["total_tax_liability"]
    rebuttal_extra_tax = _round_cents(max(0.0, rebuttal_total_tax - tax_as_filed))

    # Naive IRS CP2000 initial proposal (gross 1099-NEC, no Schedule C expenses, no QBI, no 50% SE ded)
    cp2000_naive_tax = tax_as_filed
    if a_nec_gross > f_nec:
        naive_calc = calculate(
            {
                **actual_payload,
                "nec_1099_income": a_nec_gross,
                "qbi_eligible": False,
                "apply_half_se_deduction": False,
            }
        )["selected_regime_result"]
        cp2000_naive_tax = naive_calc["total_tax_liability"]
    cp2000_savings = _round_cents(max(0.0, cp2000_naive_tax - rebuttal_total_tax))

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
        imp = _round_cents(abs(tax_imp)) * (-1 if tax_imp < 0 else 1)
        discrepancies.append(
            {
                "id": disc_id,
                "category": category,
                "source": source,
                "source_ref": "tax_data/us/tax_knowledge_base.json",
                "severity": severity,
                "item": item,
                "filed_amount": _round_cents(f_amt),
                "actual_amount": _round_cents(a_amt),
                "ais_or_26as_amount": _round_cents(a_amt),
                "difference": round(a_amt - f_amt, 2),
                "tax_impact": imp,
                "tax_impact_usd": imp,
                "tax_impact_inr": imp,
                "section": section,
                "plain_english": explanation,
                "explanation": explanation,
            }
        )

    # 1. W-2 mismatch
    if a_w2 - f_w2 >= 10:
        diff = a_w2 - f_w2
        underreported_income_total += diff
        health_penalty += 20
        high_risk_count += 1
        without_w2_tax = calculate({**actual_payload, "w2_wages": f_w2})["selected_regime_result"][
            "total_tax_liability"
        ]
        w2_imp = max(0.0, _round_cents(rebuttal_total_tax - without_w2_tax))
        _add_disc(
            "us_unreported_w2",
            "Unreported Wage Income",
            "IRS Wage & Income Transcript (W-2)",
            "high",
            "W-2 Box 1 Wages",
            f_w2,
            a_w2,
            w2_imp,
            "IRC § 61(a)(1)",
            f"IRS W-2 transcript shows ${a_w2:,.2f} vs ${f_w2:,.2f} reported on Form 1040.",
        )

    # 2. 1099-NEC omission / Schedule C SE + QBI rebuttal
    if a_nec_gross - f_nec >= 10:
        diff_gross = a_nec_gross - f_nec
        underreported_income_total += diff_gross
        health_penalty += 22
        high_risk_count += 1
        _add_disc(
            "us_omitted_1099_nec",
            "Unreported 1099-NEC / CP2000 AUR Trigger",
            "IRS Transcript (Form 1099-NEC)",
            "high",
            "1099-NEC Nonemployee Compensation (Schedule C + SE)",
            f_nec,
            a_nec_gross,
            actual_calc["self_employment_tax"] + max(0.0, rebuttal_extra_tax - actual_calc["self_employment_tax"]),
            "IRC §§ 1401, 164(f), 199A",
            (
                f"IRS Transcript reports ${a_nec_gross:,.2f} 1099-NEC vs ${f_nec:,.2f} filed. "
                f"Triggers Schedule SE (${actual_calc['self_employment_tax']:,.2f} SE tax), "
                f"offsettable by ${a_sch_c_exp:,.2f} Schedule C expenses, 50% SE deduction, and 20% QBI § 199A."
            ),
        )

    # 3. 1099-INT / 1099-DIV omission
    if a_int_div - f_int_div >= 10:
        diff_id = a_int_div - f_int_div
        underreported_income_total += diff_id
        health_penalty += 15
        high_risk_count += 1
        without_id_tax = calculate({**actual_payload, "interest_dividends": f_int_div})["selected_regime_result"][
            "total_tax_liability"
        ]
        id_imp = max(0.0, _round_cents(rebuttal_total_tax - without_id_tax))
        _add_disc(
            "us_omitted_1099_int_div",
            "Unreported Investment Income",
            "IRS Transcript (1099-INT / 1099-DIV)",
            "high",
            "Interest & Dividend Income",
            f_int_div,
            a_int_div,
            id_imp,
            "IRC § 61(a)(4)/(7)",
            f"IRS Transcript shows ${a_int_div:,.2f} in 1099-INT/DIV vs ${f_int_div:,.2f} reported.",
        )

    # 3b. 1099-B Capital Gains omission
    if a_cg - f_cg >= 10:
        diff_cg = a_cg - f_cg
        underreported_income_total += diff_cg
        health_penalty += 18
        high_risk_count += 1
        cg_tax_imp = max(0.0, actual_calc["special_rate_tax"] - filed_calc["special_rate_tax"])
        if cg_tax_imp <= 0.0:
            cg_tax_imp = max(0.0, rebuttal_total_tax - filed_calc["total_tax_liability"])
        _add_disc(
            "us_omitted_1099_b",
            "Unreported Capital Gains",
            "IRS Transcript (Form 1099-B)",
            "high",
            "Capital Gains (Form 1099-B / Schedule D)",
            f_cg,
            a_cg,
            cg_tax_imp,
            "IRC § 1001 / § 1(h)",
            f"IRS Form 1099-B transcript shows ${a_cg:,.2f} capital gains vs ${f_cg:,.2f} reported on Schedule D.",
        )

    # 4. Withholding discrepancy
    unclaimed_withholding = max(0.0, a_withheld - f_withheld)
    if unclaimed_withholding >= 10:
        health_penalty += 8
        _add_disc(
            "us_unclaimed_withholding",
            "Unclaimed Federal Withholding",
            "IRS Wage & Income Transcript",
            "medium",
            "Federal Income Tax Withheld",
            f_withheld,
            a_withheld,
            -unclaimed_withholding,
            "IRC § 31",
            f"IRS Transcript confirms ${a_withheld:,.2f} withheld vs ${f_withheld:,.2f} claimed.",
        )

    # 5. Business Compliance & IRS DIF Audit Triggers
    compliance_tax_impact_due = 0.0
    has_non_refund_compliance_flag = False
    scorp_k1_val = max(f_k1, a_k1, float(actual_calc.get("k1_ordinary_income", 0.0)))
    if entity_type == "s_corp" and scorp_k1_val > 0 and f_officer_w2 == 0:
        scorp_zero_imp = _round_cents(scorp_k1_val * 0.40 * 0.153)
        compliance_tax_impact_due += scorp_zero_imp
        has_non_refund_compliance_flag = True
        health_penalty += 20
        high_risk_count += 1
        _add_disc(
            "us_dif_scorp_zero_w2",
            "IRS DIF Red Flag — Reasonable Compensation",
            "Form 1120-S Compensation Review",
            "high",
            "S-Corp $0 Officer W-2 Compensation",
            0.0,
            scorp_k1_val * 0.40,
            scorp_zero_imp,
            "IRC § 3121 / Rev. Rul. 74-44",
            "S-Corp reported K-1 profit with $0 Officer W-2 wages, a primary IRS examination trigger.",
        )
    elif entity_type == "s_corp" and scorp_k1_val > 0 and (
        f_officer_w2 < 0.25 * (f_officer_w2 + scorp_k1_val)
        or (scorp_k1_val > 100_000.0 and f_officer_w2 < 40_000.0)
    ):
        target_w2 = _round_cents(max(40_000.0 if scorp_k1_val > 100_000.0 else 0.0, 0.35 * (f_officer_w2 + scorp_k1_val)))
        scorp_low_imp = _round_cents(max(0.0, target_w2 - f_officer_w2) * 0.153)
        compliance_tax_impact_due += scorp_low_imp
        has_non_refund_compliance_flag = True
        health_penalty += 18
        high_risk_count += 1
        _add_disc(
            "us_dif_scorp_low_w2",
            "IRS DIF Red Flag — Reasonable Compensation",
            "Form 1120-S Compensation Review",
            "high",
            "Low S-Corp Officer W-2 Reasonable Compensation",
            f_officer_w2,
            target_w2,
            scorp_low_imp,
            "IRC § 3121 / Rev. Rul. 74-44",
            f"Officer W-2 salary (${f_officer_w2:,.2f}) is disproportionately low relative to K-1 profit (${scorp_k1_val:,.2f}); IRS recommends benchmark reasonable compensation (~${target_w2:,.2f}).",
        )

    if entity_type == "partnership":
        if a_707c - f_707c >= 10:
            diff_707c = a_707c - f_707c
            underreported_income_total += diff_707c
            has_non_refund_compliance_flag = True
            health_penalty += 20
            high_risk_count += 1
            without_707c_tax = calculate(
                {**actual_payload, "business_profession": {**actual_bp_payload, "guaranteed_payments_707c": f_707c}}
            )["selected_regime_result"]["total_tax_liability"]
            p707c_imp = max(0.0, _round_cents(rebuttal_total_tax - without_707c_tax))
            _add_disc(
                "us_partnership_omitted_707c",
                "Unreported Partnership Guaranteed Payments",
                "Form 1065 / Schedule K-1 Box 4",
                "high",
                "IRC § 707(c) Guaranteed Payments (Subject to SE Tax)",
                f_707c,
                a_707c,
                p707c_imp,
                "IRC § 707(c) / § 1402(a)",
                f"Schedule K-1 Box 4 records ${a_707c:,.2f} § 707(c) guaranteed payments vs ${f_707c:,.2f} reported (subject to ordinary + 15.3% SE tax, excluded from QBI).",
            )
        if a_k1 - f_k1 >= 10:
            diff_k1 = a_k1 - f_k1
            underreported_income_total += diff_k1
            has_non_refund_compliance_flag = True
            health_penalty += 18
            high_risk_count += 1
            without_k1_bp = {**actual_bp_payload}
            if f_k1 > 0 or "k1_ordinary_income" in filed_bp_payload:
                without_k1_bp["k1_ordinary_income"] = f_k1
            else:
                without_k1_bp.pop("k1_ordinary_income", None)
            without_k1_tax = calculate({**actual_payload, "business_profession": without_k1_bp})[
                "selected_regime_result"
            ]["total_tax_liability"]
            pk1_imp = max(0.0, _round_cents(rebuttal_total_tax - without_k1_tax))
            _add_disc(
                "us_partnership_omitted_k1",
                "Unreported Partnership K-1 Income",
                "Form 1065 / Schedule K-1 Box 1",
                "high",
                "Partnership Ordinary Business Income (Schedule E + SE)",
                f_k1,
                a_k1,
                pk1_imp,
                "IRC § 702 / § 1402(a)",
                f"Schedule K-1 Box 1 shows ${a_k1:,.2f} ordinary partnership income vs ${f_k1:,.2f} reported.",
            )
        if (f_k1 > 0 or f_707c > 0) and (
            parse_optional_bool(transcript.get("se_tax_omitted")) is True
            or (filed.get("tax_liability_filed") is not None and tax_as_filed + 10 < filed_calc["total_tax_liability"] and filed_calc["self_employment_tax"] > 0)
        ):
            se_omitted_imp = actual_calc["self_employment_tax"]
            has_non_refund_compliance_flag = True
            health_penalty += 18
            high_risk_count += 1
            _add_disc(
                "us_partnership_se_tax_omission",
                "Omitted Schedule SE Self-Employment Tax",
                "Form 1065 Schedule K-1 / Schedule SE",
                "high",
                "General Partner / LLC Self-Employment Tax",
                0.0,
                se_omitted_imp,
                se_omitted_imp,
                "IRC § 1401 / § 1402(a)",
                f"Partnership K-1 / § 707(c) earnings require Schedule SE self-employment tax (${se_omitted_imp:,.2f}).",
            )

    if entity_type == "c_corp":
        if a_gross_rev - f_gross_rev >= 10:
            diff_rev = a_gross_rev - f_gross_rev
            underreported_income_total += diff_rev
            has_non_refund_compliance_flag = True
            health_penalty += 20
            high_risk_count += 1
            without_rev_bp = {**actual_bp_payload}
            if f_gross_rev > 0:
                without_rev_bp["gross_revenue"] = f_gross_rev
            else:
                without_rev_bp.pop("gross_revenue", None)
            without_rev_tax = calculate({**actual_payload, "business_profession": without_rev_bp})[
                "selected_regime_result"
            ]["total_tax_liability"]
            rev_imp = max(0.0, _round_cents(rebuttal_total_tax - without_rev_tax))
            _add_disc(
                "us_ccorp_omitted_revenue",
                "Unreported Corporate Gross Receipts",
                "Form 1120 / 1099-K Reconciliation",
                "high",
                "C-Corp Gross Revenue (Form 1120 Line 1)",
                f_gross_rev,
                a_gross_rev,
                rev_imp,
                "IRC § 11 / § 61",
                f"Corporate records/1099-K report ${a_gross_rev:,.2f} gross revenue vs ${f_gross_rev:,.2f} filed on Form 1120 (taxed at flat 21%).",
            )
        if f_op_exp - a_op_exp >= 10:
            has_non_refund_compliance_flag = True
            health_penalty += 16
            high_risk_count += 1
            with_filed_exp_bp = {**actual_bp_payload}
            if f_op_exp > 0:
                with_filed_exp_bp["operating_expenses"] = f_op_exp
            else:
                with_filed_exp_bp.pop("operating_expenses", None)
            with_filed_exp_tax = calculate({**actual_payload, "business_profession": with_filed_exp_bp})[
                "selected_regime_result"
            ]["total_tax_liability"]
            exp_imp = max(0.0, _round_cents(rebuttal_total_tax - with_filed_exp_tax))
            _add_disc(
                "us_ccorp_unsubstantiated_expenses",
                "Over-Claimed Corporate Deductions",
                "Form 1120 Expense Audit",
                "high",
                "C-Corp Operating Expenses (IRC § 162)",
                f_op_exp,
                a_op_exp,
                exp_imp,
                "IRC § 162",
                f"Form 1120 claimed ${f_op_exp:,.2f} expenses vs ${a_op_exp:,.2f} substantiated.",
            )
        if (f_meals > 0 or a_meals > 0) and ccorp_meals_100pct:
            meals_gross_val = max(f_meals, a_meals)
            meals_disallowed = _round_cents(meals_gross_val * 0.50)
            with_100pct_meals_bp = {**actual_bp_payload}
            if a_gross_rev > 0:
                with_100pct_meals_bp["meals_expense"] = meals_gross_val * 2.0
            elif a_reg_biz_profit > 0:
                with_100pct_meals_bp["regular_business_profit"] = max(0.0, a_reg_biz_profit - meals_disallowed)
            with_100pct_meals_tax = calculate({**actual_payload, "business_profession": with_100pct_meals_bp})[
                "selected_regime_result"
            ]["total_tax_liability"]
            meals_tax_imp = max(0.0, _round_cents(rebuttal_total_tax - with_100pct_meals_tax))
            if not ccorp_meals_modeled_in_filed:
                compliance_tax_impact_due += meals_tax_imp
            has_non_refund_compliance_flag = True
            health_penalty += 12
            _add_disc(
                "us_ccorp_meals_274n_overclaim",
                "Corporate Meals Limitation Violation",
                "Form 1120 Schedule M-1",
                "medium",
                "50% Business Meals Disallowance (IRC § 274(n))",
                meals_gross_val,
                meals_disallowed,
                meals_tax_imp,
                "IRC § 274(n)",
                f"Claimed 100% of ${meals_gross_val:,.2f} business meals on Form 1120; IRC § 274(n) limits deduction to 50% (${meals_disallowed:,.2f} disallowed -> ${meals_tax_imp:,.2f} corporate tax at 21%).",
            )
        if (
            filed.get("tax_liability_filed") is not None
            and filed_calc["total_tax_liability"] > tax_as_filed + 10
            and (a_gross_rev - f_gross_rev < 10)
            and (f_op_exp - a_op_exp < 10)
        ):
            shortfall_1120 = _round_cents(filed_calc["total_tax_liability"] - tax_as_filed)
            has_non_refund_compliance_flag = True
            health_penalty += 15
            high_risk_count += 1
            _add_disc(
                "us_ccorp_1120_tax_shortfall",
                "Corporate Tax Computation Shortfall",
                "Form 1120 Tax Check (IRC § 11)",
                "high",
                "Form 1120 Flat 21% Tax Liability",
                tax_as_filed,
                filed_calc["total_tax_liability"],
                shortfall_1120,
                "IRC § 11",
                f"Form 1120 reported ${tax_as_filed:,.2f} tax vs ${filed_calc['total_tax_liability']:,.2f} required under flat 21% corporate rate.",
            )

    if int(_non_neg(raw.get("consecutive_loss_years", filed.get("consecutive_loss_years", 0)))) >= 3:
        compliance_tax_impact_due += 1500.0
        has_non_refund_compliance_flag = True
        health_penalty += 15
        high_risk_count += 1
        _add_disc(
            "us_dif_hobby_loss_183",
            "IRS DIF Red Flag — Hobby Loss",
            "IRC § 183 3-of-5 Profit Presumption",
            "high",
            "Schedule C Consecutive Loss Years (>= 3)",
            0.0,
            1.0,
            1500.0,
            "IRC § 183",
            "Three or more Schedule C loss years in 5 years may trigger IRS hobby loss disallowance unless profit motive is documented.",
        )

    if _non_neg(filed.get("vehicle_business_use_pct", raw.get("vehicle_business_use_pct", 0.0))) >= 100.0:
        compliance_tax_impact_due += 500.0
        has_non_refund_compliance_flag = True
        health_penalty += 10
        _add_disc(
            "us_dif_100pct_vehicle",
            "IRS DIF Red Flag — Listed Property",
            "IRC § 274(d) Substantiation",
            "medium",
            "100% Business Vehicle Use Claimed",
            100.0,
            80.0,
            500.0,
            "IRC § 274(d)",
            "Claiming 100% business use on a single passenger vehicle is a classic IRS DIF audit flag without a contemporaneous mileage log.",
        )

    if f_salt_claimed > eff_salt_cap:
        has_non_refund_compliance_flag = True
        health_penalty += 10
        salt_tax_imp = max(0.0, rebuttal_total_tax - filed_calc["total_tax_liability"])
        _add_disc(
            "us_salt_cap_exceeded",
            "Schedule A Cap Violation",
            "IRC § 164(b)(6) OBBBA SALT Cap",
            "medium",
            "SALT Deduction Above Statutory Cap",
            f_salt_claimed,
            eff_salt_cap,
            salt_tax_imp,
            "IRC § 164(b)(6)",
            f"Claimed ${f_salt_claimed:,.2f} SALT deduction exceeds ${eff_salt_cap:,.2f} OBBBA cap.",
        )

    if has_t_hsa and f_hsa - a_hsa >= 10:
        has_non_refund_compliance_flag = True
        health_penalty += 12
        with_filed_hsa = calculate(
            {
                **actual_payload,
                "hsa_contribution": f_hsa,
                "hsa_coverage": f_hsa_cov,
                "deductions": {
                    **actual_payload["deductions"],
                    "hsa_contribution": f_hsa,
                    "hsa_coverage": f_hsa_cov,
                },
            }
        )["selected_regime_result"]["total_tax_liability"]
        hsa_imp = max(0.0, _round_cents(rebuttal_total_tax - with_filed_hsa))
        _add_disc(
            "us_unsubstantiated_hsa_deduction",
            "Over-Claimed Adjustment to Income",
            "IRS Form 5498-SA / W-2 Box 12 Code W",
            "medium",
            "HSA Deduction (Form 8889)",
            f_hsa,
            a_hsa,
            hsa_imp,
            "IRC § 223",
            f"Claimed ${f_hsa:,.2f} HSA deduction vs ${a_hsa:,.2f} substantiated by Form 5498-SA / W-2 Box 12 Code W.",
        )
    elif has_t_hsa and a_hsa - f_hsa >= 10:
        health_penalty += 8
        with_filed_hsa = calculate(
            {
                **actual_payload,
                "hsa_contribution": f_hsa,
                "hsa_coverage": f_hsa_cov,
                "deductions": {
                    **actual_payload["deductions"],
                    "hsa_contribution": f_hsa,
                    "hsa_coverage": f_hsa_cov,
                },
            }
        )["selected_regime_result"]["total_tax_liability"]
        hsa_underclaim_imp = -max(0.0, _round_cents(with_filed_hsa - rebuttal_total_tax))
        _add_disc(
            "us_underclaimed_hsa_deduction",
            "Unclaimed Adjustment to Income",
            "IRS Form 5498-SA / W-2 Box 12 Code W",
            "medium",
            "HSA Deduction Underclaimed (Form 8889)",
            f_hsa,
            a_hsa,
            hsa_underclaim_imp,
            "IRC § 223",
            f"Form 5498-SA / W-2 Box 12 Code W confirms ${a_hsa:,.2f} eligible HSA contribution vs ${f_hsa:,.2f} claimed on Form 1040 (IRC § 223).",
        )

    if has_t_ira and f_ira - a_ira >= 10:
        has_non_refund_compliance_flag = True
        health_penalty += 12
        with_filed_ira = calculate(
            {
                **actual_payload,
                "ira_contribution": f_ira,
                "deductions": {
                    **actual_payload["deductions"],
                    "ira_contribution": f_ira,
                },
            }
        )["selected_regime_result"]["total_tax_liability"]
        ira_imp = max(0.0, _round_cents(rebuttal_total_tax - with_filed_ira))
        _add_disc(
            "us_unsubstantiated_ira_deduction",
            "Over-Claimed Adjustment to Income",
            "IRS Form 5498",
            "medium",
            "Traditional IRA Deduction (Schedule 1)",
            f_ira,
            a_ira,
            ira_imp,
            "IRC § 219",
            f"Claimed ${f_ira:,.2f} IRA deduction vs ${a_ira:,.2f} substantiated by Form 5498.",
        )
    elif has_t_ira and a_ira - f_ira >= 10:
        health_penalty += 8
        with_filed_ira = calculate(
            {
                **actual_payload,
                "ira_contribution": f_ira,
                "deductions": {
                    **actual_payload["deductions"],
                    "ira_contribution": f_ira,
                },
            }
        )["selected_regime_result"]["total_tax_liability"]
        ira_underclaim_imp = -max(0.0, _round_cents(with_filed_ira - rebuttal_total_tax))
        _add_disc(
            "us_underclaimed_ira_deduction",
            "Unclaimed Adjustment to Income",
            "IRS Form 5498",
            "medium",
            "Traditional IRA Deduction Underclaimed (Schedule 1)",
            f_ira,
            a_ira,
            ira_underclaim_imp,
            "IRC § 219",
            f"IRS Form 5498 reports ${a_ira:,.2f} eligible Traditional IRA contribution vs ${f_ira:,.2f} claimed on Form 1040 (IRC § 219).",
        )

    raw_delta_user_favor = (tax_as_filed - rebuttal_total_tax) + unclaimed_withholding - compliance_tax_impact_due
    overpaid_recoverable = _round_cents(max(0.0, raw_delta_user_favor))
    underpaid_due = _round_cents(max(0.0, -raw_delta_user_favor))

    health_score = max(10, min(100, 100 - health_penalty))
    health_status = (
        "healthy"
        if health_score >= 85 and high_risk_count == 0
        else ("needs_review" if health_score >= 60 else "action_required")
    )
    notice_risk = "high" if high_risk_count >= 1 else ("medium" if len(discrepancies) > 0 else "low")

    reconciliation_matrix = [
        {
            "head": "W-2 Wages",
            "filed": _round_cents(f_w2),
            "form16": _round_cents(a_w2),
            "ais": _round_cents(a_w2),
            "form26as": _round_cents(a_w2),
            "status": "matched" if abs(a_w2 - f_w2) < 10 else "mismatch",
        },
        {
            "head": "1099-NEC / Schedule C",
            "filed": _round_cents(f_nec),
            "form16": 0.0,
            "ais": _round_cents(a_nec_gross),
            "form26as": _round_cents(a_nec_net),
            "status": "matched" if abs(a_nec_gross - f_nec) < 10 else "omitted_in_itr",
        },
        {
            "head": "1099-INT / 1099-DIV",
            "filed": _round_cents(f_int_div),
            "form16": 0.0,
            "ais": _round_cents(a_int_div),
            "form26as": _round_cents(a_int_div),
            "status": "matched" if abs(a_int_div - f_int_div) < 10 else "omitted_in_itr",
        },
        {
            "head": "1099-B Capital Gains (Sch D)",
            "filed": _round_cents(f_cg),
            "form16": 0.0,
            "ais": _round_cents(a_cg),
            "form26as": _round_cents(a_cg),
            "status": "matched" if abs(a_cg - f_cg) < 10 else "omitted_in_itr",
        },
        {
            "head": "Federal Withholding",
            "filed": _round_cents(f_withheld),
            "form16": _round_cents(a_withheld),
            "ais": _round_cents(a_withheld),
            "form26as": _round_cents(a_withheld),
            "status": "matched" if unclaimed_withholding < 10 else "unclaimed_tds",
        },
    ]

    if len(discrepancies) == 0:
        remediation = {
            "recommended_section": "No Action Required",
            "form_type": "Form 1040 Transcript Matched",
            "deadline": "N/A",
            "additional_tax_pct": 0.0,
            "can_claim_refund": False,
            "steps": ["Your filed return matches your IRS Wage & Income Transcript."],
        }
    elif a_nec_gross - f_nec >= 10:
        remediation = {
            "recommended_section": "IRC § 6213 / CP2000 Response",
            "form_type": "CP2000 Response + Schedule C / Schedule SE / Form 8995",
            "deadline": "30 days from IRS CP2000 notice date (60 days if outside US)",
            "additional_tax_pct": 0.0,
            "can_claim_refund": False,
            "steps": [
                "Do NOT file Form 1040-X if responding to an IRS CP2000 notice — complete the CP2000 Response Form instead.",
                f"Attach Schedule C (${a_sch_c_exp:,.2f} expenses -> ${a_nec_net:,.2f} net profit), Schedule SE (${actual_calc['self_employment_tax']:,.2f} SE tax), and Form 8995 (${actual_calc['qbi_deduction']:,.2f} QBI deduction).",
                f"Submit supporting receipts via irs.gov/reply to reduce proposed tax to ${rebuttal_total_tax:,.2f} (extra tax ${rebuttal_extra_tax:,.2f}).",
            ],
        }
    elif underreported_income_total > 0:
        amend_form = (
            "Form 1120-X"
            if entity_type == "c_corp"
            else ("Form 1065-X / AAR + Form 1040-X" if entity_type == "partnership" else "CP2000 Response or Form 1040-X")
        )
        remediation = {
            "recommended_section": "IRC § 6213 / CP2000 or Amended Return (Tax Due)",
            "form_type": amend_form,
            "deadline": "30 days from IRS CP2000 notice date, or file amended return promptly to stop interest",
            "additional_tax_pct": 0.0,
            "can_claim_refund": False,
            "steps": [
                f"Reconcile ${underreported_income_total:,.2f} omitted income (W-2 / 1099-INT / 1099-DIV / 1099-B / K-1 / revenue) against your IRS Transcript.",
                f"Prepare {amend_form} (or CP2000 Response if a notice was issued) reflecting reconciled tax of ${rebuttal_total_tax:,.2f}.",
                f"Pay net additional tax due of ${underpaid_due:,.2f} via IRS Direct Pay / EFTPS to minimize IRC § 6601 interest and failure-to-pay penalties.",
            ],
        }
    elif overpaid_recoverable > 0 and underpaid_due == 0 and not has_non_refund_compliance_flag:
        remediation = {
            "recommended_section": "IRC § 6511 / Form 1040-X",
            "form_type": "Form 1040-X Amended U.S. Individual Income Tax Return",
            "deadline": "Within 3 years of original filing date (or 2 years from tax payment)",
            "additional_tax_pct": 0.0,
            "can_claim_refund": True,
            "steps": [
                "Prepare Form 1040-X correcting deductions, credits, or federal withholding.",
                f"E-file Form 1040-X to recover your federal refund of ${overpaid_recoverable:,.2f}.",
            ],
        }
    else:
        if entity_type == "s_corp":
            comp_form = "Form 1120-S / Form 941 Payroll Correction & Form 1040-X"
            comp_steps = [
                "Establish documented Officer W-2 reasonable compensation via Form 941 / W-2 payroll before taking K-1 shareholder distributions.",
                "Retain comparable market salary benchmarks to defend against IRS Rev. Rul. 74-44 reclassification and 15.3% FICA assessments.",
            ]
        elif entity_type == "c_corp":
            comp_form = "Form 1120-X Amended U.S. Corporation Income Tax Return"
            comp_steps = [
                "File Form 1120-X applying the flat 21% IRC § 11 rate and IRC § 274(n) 50% meals limitation on Schedule M-1.",
                f"Remit net corporate tax balance due of ${underpaid_due:,.2f} via EFTPS.",
            ]
        elif entity_type == "partnership":
            comp_form = "Form 1065 Amended / Schedule SE & Form 1040-X"
            comp_steps = [
                "Recompute partner Schedule SE self-employment tax on K-1 ordinary income and § 707(c) guaranteed payments.",
                f"File amended Form 1040-X / Form 1065 and remit ${underpaid_due:,.2f} via IRS Direct Pay.",
            ]
        else:
            comp_form = "Form 1040-X Tax Due / Substantiation Remediation"
            comp_steps = [
                "Maintain contemporaneous logs/records (IRC § 274(d) mileage log, IRC § 183 profit-motive business plan) or correct Schedule A SALT cap on Form 1040-X.",
                (
                    f"Remit additional tax due of ${underpaid_due:,.2f} via IRS Direct Pay to eliminate accuracy-related penalty risk."
                    if underpaid_due > 0
                    else "Archive substantiation records in case of an IRS correspondence examination."
                ),
            ]
        remediation = {
            "recommended_section": "IRC § 6201 / Compliance & Amended Return (No Refund)",
            "form_type": comp_form,
            "deadline": "Before IRS examination notice or within 3 years of original filing",
            "additional_tax_pct": 0.0,
            "can_claim_refund": False,
            "steps": comp_steps,
        }

    fin_impact = {
        "tax_as_filed": tax_as_filed,
        "correct_optimal_tax": rebuttal_total_tax,
        "optimal_regime": actual_calc["regime"],
        "net_overpaid_or_refundable": overpaid_recoverable,
        "overpaid_refund_recoverable": overpaid_recoverable,
        "additional_tax_due": underpaid_due,
        "underpaid_tax_due": underpaid_due,
        "unclaimed_tds": _round_cents(unclaimed_withholding),
        "underreported_income_total": _round_cents(underreported_income_total),
        "net_delta": round(overpaid_recoverable - underpaid_due, 2),
    }

    return {
        "country": "US",
        "assessment_year": tax_year,
        "tax_year": int(tax_year),
        "health_score": health_score,
        "audit_health_score": health_score,
        "status": health_status,
        "notice_risk": notice_risk,
        "notice_risk_level": notice_risk,
        "summary": (
            f"US TY {tax_year} Audit: Found {len(discrepancies)} discrepancy(ies); "
            f"reconciled tax ${rebuttal_total_tax:,.2f} vs filed ${tax_as_filed:,.2f}."
            if discrepancies
            else f"US TY {tax_year} Audit: Filed return matches IRS Transcript."
        ),
        "filed_summary": filed_calc,
        "recomputed_optimal_summary": actual_calc,
        "cp2000_rebuttal": {
            "filed_tax_usd": tax_as_filed,
            "net_schedule_c_profit_usd": _round_cents(a_nec_net),
            "se_tax_usd": actual_calc.get("self_employment_tax", 0.0),
            "half_se_deduction_usd": (actual_calc.get("deductions_breakdown") or {}).get("half_se_tax_deduction", 0.0),
            "qbi_deduction_usd": actual_calc.get("qbi_deduction", 0.0),
            "rebuttal_extra_tax_usd": rebuttal_extra_tax,
            "rebuttal_total_tax_usd": rebuttal_total_tax,
            "tax_savings_vs_initial_cp2000_usd": cp2000_savings,
        },
        "financial_impact": fin_impact,
        "net_financial_impact": fin_impact,
        "discrepancies": discrepancies,
        "reconciliation_matrix": reconciliation_matrix,
        "remediation": remediation,
        "remediation_recommendation": remediation,
    }
