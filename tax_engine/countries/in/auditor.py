"""Past Tax Return Auditor (`tax_engine/countries/in/auditor.py`).

Recomputes past filed returns for their exact Assessment Year, cross-verifies
Filed ITR vs Form 16 vs AIS/TIS vs Form 26AS, detects wrong regime choices,
missed deductions (80CCD(2), 80D Senior Parents, 80C, 80TTA/80TTB), omitted AIS
interest/dividends/CG, and unclaimed TDS credits, and recommends exact statutory
remediation: Section 139(5) Revised Return, Section 154 Rectification, or
Section 139(8A) ITR-U Updated Return (with 25%/50%/60%/70% additional tax math).
"""

from __future__ import annotations

from datetime import date
from typing import Any

from ...schemas import (
    _is_mapping_or_model,
    _non_neg,
    _num,
    coerce_plain_dict,
    normalize_assessment_year,
    parse_bool_flag,
    parse_optional_bool,
    pick_bool_flag,
    to_plain_dict,
)
from .calculator import calculate, round_288, round_rupee
from .itr_json import _reverse_adjust_itr5_net_income


def _parse_iso(val: Any) -> date | None:
    if not val or not isinstance(val, str):
        return None
    parts = val.strip()[:10].split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        try:
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
        except ValueError:
            return None
    return None


def _months_after_end_of_ay(ay: str, audit_dt: date) -> int:
    """Months elapsed after March 31 of the Assessment Year (for Sec 139(8A) ITR-U slabs)."""
    ay_start_yr = int(ay[:4])
    ay_end_dt = date(ay_start_yr + 1, 3, 31)
    if audit_dt <= ay_end_dt:
        return 0
    months = (audit_dt.year - ay_end_dt.year) * 12 + (audit_dt.month - ay_end_dt.month)
    if audit_dt.day > 1 and audit_dt.month == ay_end_dt.month and audit_dt.year == ay_end_dt.year:
        months = 1
    return max(1, months)


def _compute_itr_u_139_8a(
    ay: str,
    audit_dt: date,
    additional_tax_payable: float,
    estimated_interest: float = 0.0,
) -> dict[str, Any]:
    """Compute Section 139(8A) / 140B Updated Return (ITR-U) eligibility and additional tax."""
    months_post_ay = _months_after_end_of_ay(ay, audit_dt)
    ay_start_yr = int(ay[:4])
    ay_end_year = ay_start_yr + 1

    if months_post_ay <= 12:
        addl_pct = 25
        window_label = f"Within 12 months from end of AY (up to 31 Mar {ay_end_year + 1})"
        eligible_time = True
    elif months_post_ay <= 24:
        addl_pct = 50
        window_label = f"12 to 24 months from end of AY (up to 31 Mar {ay_end_year + 2})"
        eligible_time = True
    elif months_post_ay <= 36:
        addl_pct = 60
        window_label = f"24 to 36 months from end of AY (up to 31 Mar {ay_end_year + 3} — Finance Act 2025)"
        eligible_time = True
    elif months_post_ay <= 48:
        addl_pct = 70
        window_label = f"36 to 48 months from end of AY (up to 31 Mar {ay_end_year + 4} — Finance Act 2025)"
        eligible_time = True
    else:
        addl_pct = 0
        window_label = "Beyond 48-month statutory window for ITR-U"
        eligible_time = False

    base_tax_and_interest = max(0.0, additional_tax_payable + estimated_interest)
    additional_tax_140b = round_rupee(base_tax_and_interest * (addl_pct / 100.0)) if eligible_time else 0
    late_fee_234f = 5_000 if additional_tax_payable > 0 else 0
    total_itr_u_outflow = round_288(base_tax_and_interest + additional_tax_140b + late_fee_234f) if additional_tax_payable > 0 else 0

    return {
        "eligible_by_time_window": eligible_time,
        "can_be_used_for_refund": False,
        "months_since_end_of_ay": months_post_ay,
        "window_description": window_label,
        "additional_tax_rate_pct": addl_pct,
        "base_shortfall_tax": round_rupee(additional_tax_payable),
        "estimated_interest": round_rupee(estimated_interest),
        "additional_tax_u_s_140b": additional_tax_140b,
        "late_fee_234f_if_not_paid": late_fee_234f if additional_tax_payable > 0 else 0,
        "total_itr_u_payable": total_itr_u_outflow,
        "statutory_note": (
            "Per proviso to Section 139(8A), ITR-U CANNOT be filed to claim a fresh/higher refund "
            "or reduce total tax liability; it is strictly for disclosing omitted income and paying shortfall tax."
        ),
    }


def audit(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Audit a past filed return against Form 16, AIS/TIS, Form 26AS, and eligible deductions."""
    raw = to_plain_dict(payload)
    ay = normalize_assessment_year(raw.get("assessment_year") or raw.get("ay"), default="2025-26")
    ay_start_yr = int(ay[:4])

    # Optional auto-parse if `raw_itr_json` was supplied
    parsed_itr_payload: dict[str, Any] = {}
    parsed_filed_itr: dict[str, Any] = {}
    if raw.get("raw_itr_json"):
        from .itr_json import parse_portal_json

        raw_itr_input = raw["raw_itr_json"]
        if isinstance(raw_itr_input, (str, bytes, bytearray)):
            parsed_res = parse_portal_json(raw_itr_input)
        else:
            try:
                parsed_res = parse_portal_json(to_plain_dict(raw_itr_input))
            except TypeError as exc:
                raise ValueError(
                    f"Expected a JSON object (dict) or JSON string for 'raw_itr_json', got {type(raw_itr_input).__name__}."
                ) from exc
        parsed_itr_payload = coerce_plain_dict(parsed_res.get("normalized_tax_payload"))
        parsed_filed_itr = coerce_plain_dict(parsed_res.get("filed_itr"))
        if not (raw.get("assessment_year") or raw.get("ay")) and parsed_res.get("assessment_year"):
            ay = normalize_assessment_year(parsed_res["assessment_year"], default=ay)
            ay_start_yr = int(ay[:4])

    filed_from_raw_itr = (
        {**parsed_itr_payload, **parsed_filed_itr}
        if (parsed_itr_payload or parsed_filed_itr)
        else {}
    )
    filed = coerce_plain_dict(
        raw.get("filed_return") or raw.get("filed_itr") or filed_from_raw_itr
    )
    truth = coerce_plain_dict(
        raw.get("actual_truth_or_ais")
        or raw.get("actual_data")
        or raw.get("supporting_docs")
    )
    form16 = coerce_plain_dict(raw.get("form16") or truth.get("form16"))
    ais = coerce_plain_dict(raw.get("ais") or raw.get("ais_tis") or truth.get("ais"))
    form26as = coerce_plain_dict(raw.get("form26as") or truth.get("form26as"))
    missed_ded = coerce_plain_dict(raw.get("missed_deductions") or truth.get("missed_deductions"))

    raw_prof = coerce_plain_dict(raw.get("taxpayer_profile"))
    raw_bp = coerce_plain_dict(raw.get("business_profession")) or coerce_plain_dict(raw.get("business"))
    filed_bp = coerce_plain_dict(filed.get("business_profession")) or coerce_plain_dict(filed.get("business"))
    truth_bp = coerce_plain_dict(truth.get("business_profession")) or coerce_plain_dict(truth.get("business"))

    itr_form_raw = filed.get("itr_form_filed", filed.get("itr_form"))
    ent_raw = (
        raw.get("entity_type")
        or raw_prof.get("entity_type")
        or raw_bp.get("entity_type")
        or filed.get("entity_type")
        or filed_bp.get("entity_type")
        or truth.get("entity_type")
        or truth_bp.get("entity_type")
        or (
            "domestic_company"
            if itr_form_raw and ("ITR-6" in str(itr_form_raw).upper() or "ITR6" in str(itr_form_raw).upper())
            else (
                "partnership_firm"
                if itr_form_raw and ("ITR-5" in str(itr_form_raw).upper() or "ITR5" in str(itr_form_raw).upper())
                else "individual"
            )
        )
    )
    ent_norm = str(ent_raw).strip().lower().replace("-", "_").replace(" ", "_")
    is_company = ent_norm in ("domestic_company", "company", "corporate")
    is_firm = ent_norm in ("partnership_firm", "partnership", "firm_llp", "llp")

    # Extract filed numbers
    regime_filed_raw = str(
        filed.get("corporate_regime")
        or filed.get("regime_filed")
        or filed.get("regime_chosen")
        or filed.get("regime")
        or raw.get("corporate_regime")
        or "old"
    ).strip().lower()
    if is_company:
        if regime_filed_raw in ("115baa", "new") or pick_bool_flag(
            filed.get("sec_115baa_opted"), filed_bp.get("sec_115baa_opted"), default=False
        ):
            filed_corp_regime = "115baa"
            regime_filed = "new"
        elif regime_filed_raw == "115bab":
            filed_corp_regime = "115bab"
            regime_filed = "new"
        else:
            filed_corp_regime = "normal"
            regime_filed = "old"
    elif is_firm:
        filed_corp_regime = ""
        regime_filed = "partnership_llp"
    else:
        filed_corp_regime = ""
        regime_filed = regime_filed_raw if regime_filed_raw in ("new", "old") else "old"

    itr_form_filed = str(
        itr_form_raw or ("ITR-6" if is_company else ("ITR-5" if is_firm else "ITR-1"))
    ).upper()
    orig_filing_str = (
        filed.get("original_filing_date")
        or raw.get("filing_date")
        or filed.get("filing_date")
    )
    orig_filing_dt = _parse_iso(orig_filing_str)
    due_dt = date(ay_start_yr, 7, 31)
    filed_on_time_139_1 = True if orig_filing_dt is None else (orig_filing_dt <= due_dt)

    audit_dt = _parse_iso(raw.get("audit_date") or raw.get("current_date")) or date(2026, 11, 27)
    revised_deadline_dt = date(ay_start_yr, 12, 31)
    is_within_139_5 = audit_dt <= revised_deadline_dt

    filed_sal_dict = coerce_plain_dict(filed.get("salary"))
    filed_gross_salary = _non_neg(
        filed.get(
            "reported_gross_salary",
            filed.get("declared_salary", filed.get("gross_salary", filed_sal_dict.get("gross_salary", 0.0))),
        )
    )
    f_basic_sal = _non_neg(
        filed.get(
            "basic_salary",
            filed.get("basic_plus_da", filed_sal_dict.get("basic_salary", filed_sal_dict.get("basic_plus_da", 0.0))),
        )
    )
    f_da = _non_neg(filed.get("dearness_allowance", filed_sal_dict.get("dearness_allowance", 0.0)))
    f_rent_paid = _non_neg(filed.get("rent_paid", filed_sal_dict.get("rent_paid", 0.0)))
    f_is_metro = pick_bool_flag(filed.get("is_metro"), filed_sal_dict.get("is_metro"), default=False)
    f_prof_tax = _non_neg(filed.get("professional_tax", filed_sal_dict.get("professional_tax", 0.0)))
    f_other_sal_exempt = _non_neg(
        filed.get("other_exempt_allowances_old", filed_sal_dict.get("other_exempt_allowances_old", 0.0))
    )

    filed_os_dict = coerce_plain_dict(filed.get("other_sources")) or coerce_plain_dict(filed.get("other_income_breakdown"))
    filed_sav_int = _non_neg(filed.get("savings_interest", filed_os_dict.get("savings_interest", 0.0)))
    filed_fd_int = _non_neg(filed.get("fd_interest", filed_os_dict.get("fd_interest", 0.0)))
    filed_dividends = _non_neg(filed.get("dividends", filed_os_dict.get("dividends", 0.0)))
    filed_fam_pension = _non_neg(filed.get("family_pension", filed_os_dict.get("family_pension", 0.0)))
    filed_lottery = _non_neg(filed.get("lottery_winnings_115bb", filed_os_dict.get("lottery_winnings_115bb", 0.0)))
    filed_agri = _non_neg(filed.get("agricultural_income", filed_os_dict.get("agricultural_income", 0.0)))
    filed_other_flat = _non_neg(
        filed.get("reported_other_income", filed.get("declared_other_income", filed.get("other_income", 0.0)))
        if not _is_mapping_or_model(filed.get("other_income"))
        else 0.0
    )
    ais_sav_peek = _non_neg(truth.get("ais_savings_interest", ais.get("savings_interest", 0.0)))
    ais_fd_peek = _non_neg(truth.get("ais_fd_interest", ais.get("fd_interest", 0.0)))
    ais_div_peek = _non_neg(truth.get("ais_dividends", ais.get("dividends", 0.0)))

    # When `reported_other_income` is given as a single lump sum without breakdown, attribute against known AIS heads first
    if "other_income" in filed_os_dict:
        filed_misc_other = _non_neg(filed_os_dict.get("other_income", 0.0))
    elif (filed_sav_int + filed_fd_int + filed_dividends) == 0.0 and filed_other_flat > 0.0:
        rem_os = filed_other_flat
        if ais_sav_peek > 0.0:
            filed_sav_int = min(rem_os, ais_sav_peek)
            rem_os -= filed_sav_int
        if rem_os > 0.0 and ais_fd_peek > 0.0:
            filed_fd_int = min(rem_os, ais_fd_peek)
            rem_os -= filed_fd_int
        if rem_os > 0.0 and ais_div_peek > 0.0:
            filed_dividends = min(rem_os, ais_div_peek)
            rem_os -= filed_dividends
        filed_misc_other = max(0.0, rem_os)
    else:
        filed_misc_other = max(0.0, filed_other_flat - (filed_sav_int + filed_fd_int + filed_dividends))

    filed_cg_dict: dict[str, Any] = coerce_plain_dict(filed.get("capital_gains"))
    filed_cg_raw = filed.get("reported_capital_gains", filed.get("declared_capital_gains", 0.0))
    if _is_mapping_or_model(filed_cg_raw):
        filed_cg_dict = {**filed_cg_dict, **coerce_plain_dict(filed_cg_raw)}
    elif _non_neg(filed_cg_raw) > 0.0 and not filed_cg_dict:
        filed_cg_dict["stcg_111a"] = _non_neg(filed_cg_raw)

    filed_stcg_pre = _non_neg(
        filed_cg_dict.get("stcg_111a_pre_23_jul_2024", filed_cg_dict.get("stcg_111a_pre_jul23", 0.0))
    )
    filed_stcg_post = _non_neg(
        filed_cg_dict.get("stcg_111a_post_23_jul_2024", filed_cg_dict.get("stcg_111a_post_jul23", 0.0))
    )
    filed_stcg_111a = max(
        _non_neg(filed_cg_dict.get("stcg_111a", 0.0)),
        filed_stcg_pre + filed_stcg_post,
    )
    filed_ltcg_pre = _non_neg(
        filed_cg_dict.get("ltcg_112a_pre_23_jul_2024", filed_cg_dict.get("ltcg_112a_pre_jul23", 0.0))
    )
    filed_ltcg_post = _non_neg(
        filed_cg_dict.get("ltcg_112a_post_23_jul_2024", filed_cg_dict.get("ltcg_112a_post_jul23", 0.0))
    )
    filed_ltcg_112a = max(
        _non_neg(filed_cg_dict.get("ltcg_112a", 0.0)),
        filed_ltcg_pre + filed_ltcg_post,
    )

    filed_ded_raw = filed.get("claimed_deductions", filed.get("deductions_claimed", filed.get("deductions", {})))
    if isinstance(filed_ded_raw, (int, float)):
        filed_ded_dict: dict[str, Any] = {"sec_80c": min(150_000.0, float(filed_ded_raw)), "other_deductions": max(0.0, float(filed_ded_raw) - 150_000.0)}
    else:
        filed_ded_dict = coerce_plain_dict(filed_ded_raw)
    if _is_mapping_or_model(filed.get("deductions")):
        filed_ded_dict = {**coerce_plain_dict(filed.get("deductions")), **filed_ded_dict}

    f_80c = _non_neg(filed_ded_dict.get("sec_80c", filed_ded_dict.get("80C", 0.0)))
    f_80ccd1b = _non_neg(filed_ded_dict.get("sec_80ccd_1b", filed_ded_dict.get("80CCD(1B)", 0.0)))
    f_80ccd2 = _non_neg(filed_ded_dict.get("sec_80ccd_2", filed_ded_dict.get("80CCD(2)", 0.0)))
    f_emp_nps_sal = _non_neg(filed_sal_dict.get("employer_nps_80ccd2", f_80ccd2))
    f_80d_self = _non_neg(filed_ded_dict.get("sec_80d_self", filed_ded_dict.get("sec_80d", filed_ded_dict.get("80D", 0.0))))
    f_80d_parents = _non_neg(filed_ded_dict.get("sec_80d_parents", 0.0))
    f_prev_health = _non_neg(filed_ded_dict.get("preventive_health_checkup", 0.0))
    f_80e = _non_neg(filed_ded_dict.get("sec_80e", filed_ded_dict.get("80E", 0.0)))
    f_80eeb = _non_neg(filed_ded_dict.get("sec_80eeb", filed_ded_dict.get("80EEB", 0.0)))
    f_80eea = _non_neg(filed_ded_dict.get("sec_80ee_80eea", filed_ded_dict.get("sec_80eea", filed_ded_dict.get("80EEA", 0.0))))
    f_80gg = filed_ded_dict.get("sec_80gg")
    f_80g = _non_neg(filed_ded_dict.get("sec_80g", filed_ded_dict.get("80G", 0.0)))
    f_80tta = filed_ded_dict.get("sec_80tta")
    f_80ttb = filed_ded_dict.get("sec_80ttb")
    f_80dd_80u = _non_neg(
        filed_ded_dict.get("sec_80dd_80u", 0.0)
    ) + _non_neg(filed_ded_dict.get("dependent_disability_80dd", 0.0)) + _non_neg(filed_ded_dict.get("self_disability_80u", 0.0))
    f_other_ded = _non_neg(filed_ded_dict.get("other_deductions", 0.0))

    f_hra = _non_neg(filed.get("hra_claimed", filed_sal_dict.get("hra_received", 0.0)))
    filed_hp = coerce_plain_dict(filed.get("house_property"))
    f_hp_type = str(filed_hp.get("property_type", filed_hp.get("type", filed.get("property_type", "self_occupied"))))
    f_hp_count = max(1, int(_num(filed_hp.get("property_count", filed.get("property_count", 1)), 1)))
    f_hp_int = _non_neg(filed.get("self_occupied_interest", filed_hp.get("self_occupied_interest", 0.0)))
    f_hp_rent = _non_neg(filed.get("annual_rent_received", filed_hp.get("annual_rent_received", filed_hp.get("gross_rent_received", 0.0))))
    f_hp_muni = _non_neg(filed.get("municipal_taxes_paid", filed_hp.get("municipal_taxes_paid", 0.0)))
    f_hp_lo_int = _non_neg(filed.get("let_out_interest", filed_hp.get("let_out_interest", 0.0)))
    f_hp_pre_int = _non_neg(filed.get("pre_construction_interest", filed_hp.get("pre_construction_interest", 0.0)))
    f_hp_pre_tot = _non_neg(filed.get("pre_construction_interest_total", filed_hp.get("pre_construction_interest_total", 0.0)))
    f_hp_renov = _non_neg(filed.get("renovation_loan_interest", filed_hp.get("renovation_loan_interest", 0.0)))
    if f_hp_int == 0.0 and f_hp_lo_int == 0.0 and _non_neg(filed_hp.get("home_loan_interest", 0.0)) > 0.0:
        hl_gen = _non_neg(filed_hp.get("home_loan_interest", 0.0))
        if f_hp_type == "let_out" or f_hp_rent > 0.0:
            f_hp_lo_int = hl_gen
        else:
            f_hp_int = hl_gen
    filed_business_income = _num(
        filed.get(
            "reported_business_income",
            filed.get(
                "declared_business_income",
                filed.get(
                    "regular_business_profit",
                    filed.get(
                        "regular_business_net_profit",
                        filed.get(
                            "taxable_profit",
                            filed_bp.get(
                                "regular_business_profit",
                                filed_bp.get(
                                    "regular_business_net_profit",
                                    filed_bp.get(
                                        "taxable_profit",
                                        raw_bp.get(
                                            "regular_business_profit",
                                            raw_bp.get("regular_business_net_profit", raw_bp.get("taxable_profit", 0.0)),
                                        ),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        ),
        0.0,
    )

    filed_tp = coerce_plain_dict(filed.get("taxes_paid"))
    tds_claimed = _non_neg(
        filed.get(
            "tds_claimed",
            filed.get("tax_paid_claimed", filed_tp.get("tds_salary", 0.0)),
        )
    )
    f_tds_other = _non_neg(filed.get("tds_other", filed_tp.get("tds_other", 0.0)))
    f_tcs = _non_neg(filed.get("tcs", filed_tp.get("tcs", 0.0)))
    f_adv_tax = _non_neg(filed.get("advance_tax_paid", filed_tp.get("advance_tax_paid", 0.0)))
    f_sat_tax = _non_neg(filed.get("self_assessment_tax_paid", filed_tp.get("self_assessment_tax_paid", 0.0)))
    f_ftc_67 = _non_neg(filed.get("foreign_tax_credit_67", filed_tp.get("foreign_tax_credit_67", 0.0)))

    filed_prof = coerce_plain_dict(filed.get("taxpayer_profile"))
    res_status_val = str(
        raw.get("residential_status")
        or raw_prof.get("residential_status")
        or truth.get("residential_status")
        or filed.get("residential_status")
        or filed_prof.get("residential_status")
        or "ROR"
    ).upper()
    emp_type_val = str(
        raw.get("employer_type")
        or raw_prof.get("employer_type")
        or truth.get("employer_type")
        or filed.get("employer_type")
        or filed_prof.get("employer_type")
        or "private"
    ).lower()
    filed_flags = coerce_plain_dict(filed.get("flags"))
    f_has_fa = pick_bool_flag(filed_flags.get("has_foreign_assets"), filed.get("has_foreign_assets"), default=False)
    f_foreign_inc = _non_neg(filed_flags.get("foreign_income", filed.get("foreign_income", 0.0)))
    f_is_dir = pick_bool_flag(filed_flags.get("is_director"), filed.get("is_director"), default=False)
    f_unlisted = pick_bool_flag(filed_flags.get("holds_unlisted_equity"), filed.get("holds_unlisted_equity"), default=False)
    age_raw = next(
        (
            v
            for v in (
                raw_prof.get("age"),
                filed_prof.get("age"),
                raw.get("age"),
                filed.get("age"),
                truth.get("age"),
            )
            if v is not None
        ),
        34,
    )
    age_val = int(_num(age_raw, 34))

    f_book_profit_raw = filed.get("book_profit", filed_bp.get("book_profit", raw.get("book_profit", raw_bp.get("book_profit"))))
    f_partner_rem = _non_neg(filed.get("partner_remuneration", filed_bp.get("partner_remuneration", raw.get("partner_remuneration", raw_bp.get("partner_remuneration", 0.0)))))
    f_partner_int = _non_neg(filed.get("partner_interest", filed_bp.get("partner_interest", raw.get("partner_interest", raw_bp.get("partner_interest", 0.0)))))
    f_partner_int_rate = _non_neg(filed.get("partner_interest_rate_pct", filed_bp.get("partner_interest_rate_pct", raw.get("partner_interest_rate_pct", raw_bp.get("partner_interest_rate_pct", 12.0)))), 12.0)
    f_turnover = _non_neg(filed.get("turnover", filed_bp.get("turnover", raw.get("turnover", raw_bp.get("turnover", 0.0)))))
    f_dig_pct = _non_neg(filed.get("digital_receipts_pct", filed_bp.get("digital_receipts_pct", raw.get("digital_receipts_pct", raw_bp.get("digital_receipts_pct", 0.0)))))
    f_cash_rec = filed.get("cash_receipts_pct", filed_bp.get("cash_receipts_pct", raw.get("cash_receipts_pct", raw_bp.get("cash_receipts_pct"))))
    f_cash_pay = filed.get("cash_payments_pct", filed_bp.get("cash_payments_pct", raw.get("cash_payments_pct", raw_bp.get("cash_payments_pct"))))
    f_sec_115baa = pick_bool_flag(
        filed.get("sec_115baa_opted"), filed_bp.get("sec_115baa_opted"), default=(filed_corp_regime == "115baa")
    )
    f_form_10ic = pick_bool_flag(
        filed.get("form_10ic_filed"),
        filed_bp.get("form_10ic_filed"),
        raw.get("form_10ic_filed"),
        raw_bp.get("form_10ic_filed"),
        default=f_sec_115baa,
    )
    f_form_10id = pick_bool_flag(
        filed.get("form_10id_filed"),
        filed_bp.get("form_10id_filed"),
        raw.get("form_10id_filed"),
        raw_bp.get("form_10id_filed"),
        default=(filed_corp_regime == "115bab"),
    )
    f_msme = _non_neg(filed.get("msme_overdue_43bh", filed_bp.get("msme_overdue_43bh", 0.0)))
    f_tds40 = _non_neg(filed.get("tds_default_40aia", filed_bp.get("tds_default_40aia", 0.0)))
    f_cash40 = _non_neg(filed.get("cash_disallowed_40a3", filed_bp.get("cash_disallowed_40a3", 0.0)))

    # Separate `filed_business_income` (post-40(b)/post-addback for AIS 44AD/44ADA checks)
    # from `filed_calc_reg_profit` (pre-40(b)/pre-addback for `calculate()`).
    explicit_filed_reg_profit: float | None = None
    for _src in (filed, filed_bp, raw_bp):
        for _k in ("regular_business_profit", "regular_business_net_profit", "pre_remuneration_profit", "taxable_profit"):
            if _k in _src and _src[_k] is not None:
                explicit_filed_reg_profit = _num(_src[_k], 0.0)
                break
        if explicit_filed_reg_profit is not None:
            break

    f_is_post_rem: bool | None = None
    for _src in (filed, filed_bp, raw_bp):
        if "regular_business_profit_is_post_remuneration" in _src and _src["regular_business_profit_is_post_remuneration"] is not None:
            parsed_flag = parse_optional_bool(_src["regular_business_profit_is_post_remuneration"])
            if parsed_flag is not None:
                f_is_post_rem = parsed_flag
                break

    if explicit_filed_reg_profit is not None:
        filed_calc_reg_profit = explicit_filed_reg_profit
    elif is_firm and ("reported_business_income" in filed or "declared_business_income" in filed):
        f_addbacks = f_msme + 0.30 * f_tds40 + f_cash40
        had_f_bp = f_book_profit_raw is not None
        filed_calc_reg_profit, inferred_f_bp = _reverse_adjust_itr5_net_income(
            filed_business_income,
            f_book_profit_raw,
            f_partner_rem,
            f_partner_int,
            f_partner_int_rate,
            f_addbacks,
        )
        if f_book_profit_raw is None and inferred_f_bp is not None:
            f_book_profit_raw = inferred_f_bp
        if f_is_post_rem is None and had_f_bp and abs(filed_business_income - _num(f_book_profit_raw, 0.0)) >= 1.0:
            f_is_post_rem = True
    else:
        filed_calc_reg_profit = filed_business_income

    filed_bp_payload: dict[str, Any] = {
        "entity_type": ent_norm,
        "corporate_regime": filed_corp_regime,
        "sec_115baa_opted": f_sec_115baa,
        "form_10ic_filed": f_form_10ic,
        "form_10id_filed": f_form_10id,
        "regular_business_profit": filed_calc_reg_profit,
        "partner_remuneration": f_partner_rem,
        "partner_interest": f_partner_int,
        "partner_interest_rate_pct": f_partner_int_rate,
        "turnover": f_turnover,
        "digital_receipts_pct": f_dig_pct,
        "msme_overdue_43bh": f_msme,
        "tds_default_40aia": f_tds40,
        "cash_disallowed_40a3": f_cash40,
    }
    if f_is_post_rem is not None:
        filed_bp_payload["regular_business_profit_is_post_remuneration"] = f_is_post_rem
    if f_book_profit_raw is not None:
        filed_bp_payload["book_profit"] = _num(f_book_profit_raw)
    if f_cash_rec is not None:
        filed_bp_payload["cash_receipts_pct"] = _non_neg(f_cash_rec)
    if f_cash_pay is not None:
        filed_bp_payload["cash_payments_pct"] = _non_neg(f_cash_pay)

    # Build synthetic payload representing what the user FILED, and compute exact statutory tax on those filed inputs
    filed_calc_payload = {
        "assessment_year": ay,
        "taxpayer_profile": {
            "age": age_val,
            "residential_status": res_status_val,
            "employer_type": emp_type_val,
            "preferred_regime": regime_filed if regime_filed in ("new", "old") else "auto",
            "entity_type": ent_norm,
        },
        "salary": {
            "gross_salary": filed_gross_salary,
            "basic_salary": (
                f_basic_sal
                if f_basic_sal > 0.0
                else _non_neg(truth.get("basic_plus_da", form16.get("basic_salary", filed_gross_salary * 0.5)))
            ),
            "dearness_allowance": f_da,
            "hra_received": f_hra,
            "rent_paid": f_rent_paid,
            "is_metro": f_is_metro,
            "professional_tax": f_prof_tax,
            "other_exempt_allowances_old": f_other_sal_exempt,
            "employer_nps_80ccd2": f_emp_nps_sal,
        },
        "house_property": {
            "property_type": f_hp_type,
            "property_count": f_hp_count,
            "self_occupied_interest": f_hp_int,
            "annual_rent_received": f_hp_rent,
            "municipal_taxes_paid": f_hp_muni,
            "let_out_interest": f_hp_lo_int,
            "pre_construction_interest": f_hp_pre_int,
            "pre_construction_interest_total": f_hp_pre_tot,
            "renovation_loan_interest": f_hp_renov,
        },
        "business_profession": filed_bp_payload,
        "capital_gains": filed_cg_dict or {"stcg_111a": filed_stcg_111a, "ltcg_112a": filed_ltcg_112a},
        "other_sources": {
            "savings_interest": filed_sav_int,
            "fd_interest": filed_fd_int,
            "dividends": filed_dividends,
            "family_pension": filed_fam_pension,
            "other_income": filed_misc_other,
            "lottery_winnings_115bb": filed_lottery,
            "agricultural_income": filed_agri,
        },
        "deductions": {
            "sec_80c": f_80c,
            "sec_80ccd_1b": f_80ccd1b,
            "sec_80ccd_2": f_80ccd2,
            "sec_80d_self": f_80d_self,
            "sec_80d_parents": f_80d_parents,
            "parents_senior": parse_bool_flag(filed_ded_dict.get("parents_senior"), default=False),
            "preventive_health_checkup": f_prev_health,
            "sec_80e": f_80e,
            "sec_80eeb": f_80eeb,
            "sec_80ee_80eea": f_80eea,
            "sec_80gg": _non_neg(f_80gg) if f_80gg is not None else 0.0,
            "sec_80g": f_80g,
            "sec_80tta": _non_neg(f_80tta) if f_80tta is not None else 0.0,
            "sec_80ttb": _non_neg(f_80ttb) if f_80ttb is not None else 0.0,
            "sec_80dd_80u": f_80dd_80u,
            "other_deductions": f_other_ded,
        },
        "taxes_paid": {
            "tds_salary": tds_claimed,
            "tds_other": f_tds_other,
            "tcs": f_tcs,
            "advance_tax_paid": f_adv_tax,
            "self_assessment_tax_paid": f_sat_tax,
            "foreign_tax_credit_67": f_ftc_67,
        },
        "flags": {
            "has_foreign_assets": f_has_fa,
            "foreign_income": f_foreign_inc,
            "is_director": f_is_dir,
            "holds_unlisted_equity": f_unlisted,
        },
    }
    filed_recomp_all = calculate(filed_calc_payload)
    if is_firm or is_company:
        filed_reg_res = filed_recomp_all["selected_regime_result"]
    else:
        filed_reg_res = filed_recomp_all[f"{regime_filed}_regime"]
    filed_statutory_on_declared = filed_reg_res["total_tax_liability"]
    filed_ftc_allowed = filed_reg_res.get("foreign_tax_credit", 0)

    explicit_gross_tax_filed = filed.get("gross_tax_liability_filed")
    explicit_tax_filed = filed.get("tax_liability_filed", filed.get("tax_paid_or_computed", filed.get("tax_paid")))
    if explicit_gross_tax_filed is not None:
        tax_as_filed = round_rupee(_non_neg(explicit_gross_tax_filed))
    elif explicit_tax_filed is not None:
        tax_as_filed = round_rupee(_non_neg(explicit_tax_filed))
        if (
            f_ftc_67 > 0.0
            and filed_ftc_allowed > 0
            and abs(tax_as_filed - max(0, filed_statutory_on_declared - filed_ftc_allowed)) < 100
        ):
            tax_as_filed = tax_as_filed + filed_ftc_allowed
    else:
        tax_as_filed = filed_statutory_on_declared

    # Reconcile TRUE income & eligible deductions across Form 16, AIS/TIS, Form 26AS & missed deductions
    true_gross_salary = max(
        filed_gross_salary,
        _non_neg(truth.get("form16_gross_salary", form16.get("gross_salary", truth.get("gross_salary", 0.0)))),
    )
    true_basic_da = _non_neg(
        truth.get(
            "basic_plus_da",
            form16.get(
                "basic_salary",
                form16.get("basic_plus_da", f_basic_sal if f_basic_sal > 0.0 else true_gross_salary * 0.5),
            ),
        )
    )
    true_da = max(f_da, _non_neg(truth.get("dearness_allowance", form16.get("dearness_allowance", 0.0))))
    true_hra_rec = max(f_hra, _non_neg(truth.get("hra_received", form16.get("hra_received", 0.0))))
    true_rent_paid = max(f_rent_paid, _non_neg(truth.get("rent_paid", form16.get("rent_paid", 0.0))))
    true_is_metro = pick_bool_flag(truth.get("is_metro"), form16.get("is_metro"), default=f_is_metro)
    true_prof_tax = max(f_prof_tax, _non_neg(truth.get("professional_tax", form16.get("professional_tax", 0.0))))
    true_other_sal_exempt = max(
        f_other_sal_exempt,
        _non_neg(truth.get("other_exempt_allowances_old", form16.get("other_exempt_allowances_old", 0.0))),
    )

    ais_sav_int = _non_neg(truth.get("ais_savings_interest", ais.get("savings_interest", filed_sav_int)))
    ais_fd_int = _non_neg(truth.get("ais_fd_interest", ais.get("fd_interest", filed_fd_int)))
    ais_div = _non_neg(truth.get("ais_dividends", ais.get("dividends", filed_dividends)))

    true_sav_int = max(filed_sav_int, ais_sav_int)
    true_fd_int = max(filed_fd_int, ais_fd_int)
    true_div = max(filed_dividends, ais_div)

    ais_cg_raw = truth.get("ais_capital_gains", ais.get("capital_gains", 0.0))
    ais_cg_dict = coerce_plain_dict(ais_cg_raw)
    if ais_cg_dict:
        ais_stcg_pre = _non_neg(
            ais_cg_dict.get("stcg_111a_pre_jul23", ais_cg_dict.get("stcg_111a_pre_23_jul_2024", 0.0))
        )
        ais_stcg_post = _non_neg(
            ais_cg_dict.get("stcg_111a_post_jul23", ais_cg_dict.get("stcg_111a_post_23_jul_2024", 0.0))
        )
        ais_ltcg_pre = _non_neg(
            ais_cg_dict.get("ltcg_112a_pre_jul23", ais_cg_dict.get("ltcg_112a_pre_23_jul_2024", 0.0))
        )
        ais_ltcg_post = _non_neg(
            ais_cg_dict.get("ltcg_112a_post_jul23", ais_cg_dict.get("ltcg_112a_post_23_jul_2024", 0.0))
        )
        ais_stcg_val = max(_non_neg(ais_cg_dict.get("stcg_111a", 0.0)), ais_stcg_pre + ais_stcg_post)
        ais_ltcg_val = max(_non_neg(ais_cg_dict.get("ltcg_112a", 0.0)), ais_ltcg_pre + ais_ltcg_post)
        true_stcg_111a = max(filed_stcg_111a, ais_stcg_val)
        true_ltcg_112a = max(filed_ltcg_112a, ais_ltcg_val)
    else:
        ais_cg_dict = {}
        stcg_cand = max(
            _non_neg(truth.get("ais_stcg_111a", 0.0)),
            _non_neg(ais.get("stcg_111a", 0.0)),
        )
        if stcg_cand <= 0.0:
            stcg_cand = _non_neg(ais_cg_raw)
        true_stcg_111a = max(filed_stcg_111a, stcg_cand)
        true_ltcg_112a = max(
            filed_ltcg_112a,
            _non_neg(truth.get("ais_ltcg_112a", 0.0)),
            _non_neg(ais.get("ltcg_112a", 0.0)),
        )

    true_80c = max(
        f_80c,
        _non_neg(truth.get("eligible_80c", missed_ded.get("sec_80c", form16.get("sec_80c", 0.0)))),
    )
    true_80ccd1b = max(
        f_80ccd1b,
        _non_neg(truth.get("eligible_80ccd_1b", missed_ded.get("sec_80ccd_1b", 0.0))),
    )
    true_80ccd2 = max(
        f_80ccd2,
        _non_neg(
            truth.get(
                "employer_nps_80ccd2_eligible",
                missed_ded.get("sec_80ccd_2", form16.get("employer_nps_80ccd2", 0.0)),
            )
        ),
    )
    true_80d_self = max(
        f_80d_self,
        _non_neg(truth.get("eligible_80d_self", missed_ded.get("sec_80d_self", 0.0))),
    )
    snr_parents_80d = _non_neg(
        truth.get(
            "eligible_80d_senior_parents",
            missed_ded.get("sec_80d_senior_parents", missed_ded.get("sec_80d_parents", 0.0)),
        )
    )
    true_80d_parents = max(f_80d_parents, snr_parents_80d)
    parents_are_senior = pick_bool_flag(
        truth.get("parents_senior"),
        missed_ded.get("parents_senior"),
        default=(
            truth.get("eligible_80d_senior_parents") is not None
            or missed_ded.get("sec_80d_senior_parents") is not None
            or true_80d_parents > 25_000.0
        ),
    )
    truth_hp = coerce_plain_dict(truth.get("house_property"))
    true_hp_type = str(truth_hp.get("property_type", truth_hp.get("type", truth.get("property_type", f_hp_type))))
    true_hp_count = max(f_hp_count, int(_num(truth_hp.get("property_count", truth.get("property_count", f_hp_count)), f_hp_count)))
    true_hp_int = max(f_hp_int, _non_neg(truth.get("self_occupied_interest", truth_hp.get("self_occupied_interest", missed_ded.get("self_occupied_interest", 0.0)))))
    true_hp_rent = max(f_hp_rent, _non_neg(truth.get("annual_rent_received", truth_hp.get("annual_rent_received", truth_hp.get("gross_rent_received", 0.0)))))
    true_hp_muni = max(f_hp_muni, _non_neg(truth.get("municipal_taxes_paid", truth_hp.get("municipal_taxes_paid", 0.0))))
    true_hp_lo_int = max(f_hp_lo_int, _non_neg(truth.get("let_out_interest", truth_hp.get("let_out_interest", 0.0))))
    true_hp_pre_int = max(f_hp_pre_int, _non_neg(truth.get("pre_construction_interest", truth_hp.get("pre_construction_interest", 0.0))))
    true_hp_pre_tot = max(f_hp_pre_tot, _non_neg(truth.get("pre_construction_interest_total", truth_hp.get("pre_construction_interest_total", 0.0))))
    true_hp_renov = max(f_hp_renov, _non_neg(truth.get("renovation_loan_interest", truth_hp.get("renovation_loan_interest", 0.0))))

    true_prev_health = max(f_prev_health, _non_neg(truth.get("preventive_health_checkup", missed_ded.get("preventive_health_checkup", 0.0))))
    true_80e = max(f_80e, _non_neg(truth.get("eligible_80e", truth.get("sec_80e", missed_ded.get("sec_80e", 0.0)))))
    true_80eeb = max(f_80eeb, _non_neg(truth.get("eligible_80eeb", truth.get("sec_80eeb", missed_ded.get("sec_80eeb", 0.0)))))
    true_80eea = max(f_80eea, _non_neg(truth.get("eligible_80ee_80eea", truth.get("sec_80ee_80eea", missed_ded.get("sec_80ee_80eea", 0.0)))))
    true_80g = max(f_80g, _non_neg(truth.get("eligible_80g", truth.get("sec_80g", missed_ded.get("sec_80g", 0.0)))))
    true_80dd_80u = max(f_80dd_80u, _non_neg(truth.get("sec_80dd_80u", missed_ded.get("sec_80dd_80u", 0.0))))
    true_other_ded = max(f_other_ded, _non_neg(truth.get("other_deductions", missed_ded.get("other_deductions", 0.0))))
    if "sec_80gg" in truth or "sec_80gg" in missed_ded:
        true_80gg: float | None = _non_neg(truth.get("sec_80gg", missed_ded.get("sec_80gg")))
    elif f_80gg is not None and _non_neg(f_80gg) > 0.0:
        true_80gg = _non_neg(f_80gg)
    else:
        true_80gg = None
    true_80tta: float | None = _non_neg(truth.get("sec_80tta", missed_ded.get("sec_80tta"))) if ("sec_80tta" in truth or "sec_80tta" in missed_ded) else None
    true_80ttb: float | None = _non_neg(truth.get("sec_80ttb", missed_ded.get("sec_80ttb"))) if ("sec_80ttb" in truth or "sec_80ttb" in missed_ded) else None

    truth_flags = coerce_plain_dict(truth.get("flags")) or coerce_plain_dict(raw.get("flags"))
    t_has_fa = pick_bool_flag(truth_flags.get("has_foreign_assets"), truth.get("has_foreign_assets"), default=f_has_fa)
    t_foreign_inc = max(f_foreign_inc, _non_neg(truth_flags.get("foreign_income", truth.get("foreign_income", 0.0))))
    t_is_dir = pick_bool_flag(truth_flags.get("is_director"), truth.get("is_director"), default=f_is_dir)
    t_unlisted = pick_bool_flag(truth_flags.get("holds_unlisted_equity"), truth.get("holds_unlisted_equity"), default=f_unlisted)
    true_ftc_67 = max(f_ftc_67, _non_neg(truth.get("foreign_tax_credit_67", 0.0)))

    true_cg_dict = dict(filed_cg_dict)
    if ais_cg_dict:
        for _cg_k, _cg_v in ais_cg_dict.items():
            if _cg_k not in ("stcg_111a", "ltcg_112a"):
                true_cg_dict.setdefault(_cg_k, _cg_v)
    if true_stcg_111a > filed_stcg_111a or "stcg_111a" in true_cg_dict:
        true_cg_dict["stcg_111a"] = true_stcg_111a
    if true_ltcg_112a > filed_ltcg_112a or "ltcg_112a" in true_cg_dict:
        true_cg_dict["ltcg_112a"] = true_ltcg_112a

    tds_26as_total = _non_neg(
        truth.get(
            "form26as_total_tds",
            form26as.get("total_tds", _non_neg(form16.get("tds_deducted", 0.0)) + _non_neg(ais.get("tds_other", 0.0))),
        )
    )
    true_tds_total = max(tds_claimed, tds_26as_total)

    ais_194j = _non_neg(truth.get("ais_194j_receipts", ais.get("sec_194j_receipts", 0.0)))
    ais_194c_o = _non_neg(truth.get("ais_194c_194o_turnover", ais.get("sec_194c_194o_turnover", 0.0)))
    ais_min_presumptive = ais_194j * 0.50 + ais_194c_o * 0.06
    t_biz_explicit = truth.get(
        "regular_business_profit",
        truth.get(
            "regular_business_net_profit",
            truth.get(
                "taxable_profit",
                truth_bp.get("regular_business_profit", truth_bp.get("regular_business_net_profit", truth_bp.get("taxable_profit"))),
            ),
        ),
    )
    t_is_post_rem = parse_optional_bool(truth.get("regular_business_profit_is_post_remuneration"))
    if t_is_post_rem is None:
        t_is_post_rem = parse_optional_bool(truth_bp.get("regular_business_profit_is_post_remuneration"))
    if t_biz_explicit is not None:
        true_business_income = max(ais_min_presumptive, _num(t_biz_explicit, 0.0))
        t_is_post_rem_val: bool | None = t_is_post_rem
    elif ais_min_presumptive > filed_business_income:
        true_business_income = ais_min_presumptive
        t_is_post_rem_val = t_is_post_rem
    else:
        true_business_income = filed_calc_reg_profit
        t_is_post_rem_val = t_is_post_rem if t_is_post_rem is not None else f_is_post_rem
    biz_turnover = _non_neg(truth.get("turnover", truth_bp.get("turnover", raw.get("turnover", raw_bp.get("turnover", f_turnover)))))
    biz_dig_pct = _non_neg(truth.get("digital_receipts_pct", truth_bp.get("digital_receipts_pct", raw.get("digital_receipts_pct", raw_bp.get("digital_receipts_pct", f_dig_pct)))))
    biz_cash_rec_pct_raw = truth.get("cash_receipts_pct", truth_bp.get("cash_receipts_pct", raw.get("cash_receipts_pct", raw_bp.get("cash_receipts_pct", f_cash_rec))))
    biz_cash_pay_pct_raw = truth.get("cash_payments_pct", truth_bp.get("cash_payments_pct", raw.get("cash_payments_pct", raw_bp.get("cash_payments_pct", f_cash_pay))))
    msme_43bh = _non_neg(truth.get("msme_overdue_43bh", truth_bp.get("msme_overdue_43bh", raw.get("msme_overdue_43bh", raw_bp.get("msme_overdue_43bh", 0.0)))))
    tds_40aia = _non_neg(truth.get("tds_default_40aia", truth_bp.get("tds_default_40aia", raw.get("tds_default_40aia", raw_bp.get("tds_default_40aia", 0.0)))))
    cash_40a3 = _non_neg(truth.get("cash_40a3", truth.get("cash_disallowed_40a3", truth_bp.get("cash_disallowed_40a3", raw.get("cash_disallowed_40a3", raw_bp.get("cash_disallowed_40a3", 0.0))))))

    t_book_profit_raw = truth.get("book_profit", truth_bp.get("book_profit", f_book_profit_raw))
    t_partner_rem = _non_neg(truth.get("partner_remuneration", truth_bp.get("partner_remuneration", f_partner_rem)))
    t_partner_int = _non_neg(truth.get("partner_interest", truth_bp.get("partner_interest", f_partner_int)))
    t_partner_int_rate = _non_neg(truth.get("partner_interest_rate_pct", truth_bp.get("partner_interest_rate_pct", f_partner_int_rate)), 12.0)
    t_corp_regime = str(truth.get("corporate_regime", truth_bp.get("corporate_regime", raw.get("corporate_regime", raw_bp.get("corporate_regime", "")))) or "").strip().lower()
    t_form_10ic = pick_bool_flag(truth.get("form_10ic_filed"), truth_bp.get("form_10ic_filed"), default=f_form_10ic)
    t_form_10id = pick_bool_flag(truth.get("form_10id_filed"), truth_bp.get("form_10id_filed"), default=f_form_10id)
    t_sec_115baa = pick_bool_flag(
        truth.get("sec_115baa_opted"),
        truth_bp.get("sec_115baa_opted"),
        default=(t_corp_regime == "115baa" or (f_sec_115baa and t_corp_regime != "normal")),
    )

    true_bp_payload: dict[str, Any] = {
        "entity_type": ent_norm,
        "corporate_regime": t_corp_regime,
        "sec_115baa_opted": t_sec_115baa,
        "form_10ic_filed": t_form_10ic,
        "form_10id_filed": t_form_10id,
        "regular_business_profit": true_business_income,
        "partner_remuneration": t_partner_rem,
        "partner_interest": t_partner_int,
        "partner_interest_rate_pct": t_partner_int_rate,
        "turnover": biz_turnover,
        "digital_receipts_pct": biz_dig_pct,
        "msme_overdue_43bh": msme_43bh,
        "tds_default_40aia": tds_40aia,
        "cash_disallowed_40a3": cash_40a3,
    }
    if t_book_profit_raw is not None:
        true_bp_payload["book_profit"] = _num(t_book_profit_raw)
    if t_is_post_rem_val is not None:
        true_bp_payload["regular_business_profit_is_post_remuneration"] = t_is_post_rem_val
    if biz_cash_rec_pct_raw is not None:
        true_bp_payload["cash_receipts_pct"] = _non_neg(biz_cash_rec_pct_raw)
    if biz_cash_pay_pct_raw is not None:
        true_bp_payload["cash_payments_pct"] = _non_neg(biz_cash_pay_pct_raw)

    f_ada_gross = _non_neg(filed_bp.get("sec_44ada_gross_receipts", 0.0))
    f_ad_dig = _non_neg(filed_bp.get("sec_44ad_digital_turnover", 0.0))
    f_ad_cash = _non_neg(filed_bp.get("sec_44ad_cash_turnover", 0.0))
    f_ada_decl = filed_bp.get("sec_44ada_declared_profit")
    f_ad_decl = filed_bp.get("sec_44ad_declared_profit")
    f_pres_min = f_ada_gross * 0.50 + f_ad_dig * 0.06 + f_ad_cash * 0.08
    if (
        itr_form_filed == "ITR-4"
        and not is_firm
        and not is_company
        and (f_ada_gross > 0.0 or f_ad_dig > 0.0 or f_ad_cash > 0.0)
        and _num(filed_bp.get("regular_business_profit", 0.0), 0.0) == 0.0
        and t_biz_explicit is None
        and not parse_bool_flag(truth.get("has_intraday_or_fno"), default=False)
        and true_business_income >= f_pres_min - 1.0
        and ais_min_presumptive <= filed_business_income + 1.0
    ):
        true_bp_payload["regular_business_profit"] = 0.0
        true_bp_payload["sec_44ada_gross_receipts"] = f_ada_gross
        true_bp_payload["sec_44ad_digital_turnover"] = f_ad_dig
        true_bp_payload["sec_44ad_cash_turnover"] = f_ad_cash
        if f_ada_decl is not None:
            true_bp_payload["sec_44ada_declared_profit"] = _non_neg(f_ada_decl)
        if f_ad_decl is not None:
            true_bp_payload["sec_44ad_declared_profit"] = _non_neg(f_ad_decl)
        if f_ada_decl is None and f_ad_decl is None and true_business_income > f_pres_min + 1.0:
            if f_ad_dig > 0.0 or f_ad_cash > 0.0:
                true_bp_payload["sec_44ad_declared_profit"] = max(
                    f_ad_dig * 0.06 + f_ad_cash * 0.08,
                    true_business_income - f_ada_gross * 0.50,
                )
            elif f_ada_gross > 0.0:
                true_bp_payload["sec_44ada_declared_profit"] = true_business_income

    # Allow caller to pass a full `actual_tax_input` override merged with reconciled values
    true_calc_payload: dict[str, Any] = {
        "assessment_year": ay,
        "taxpayer_profile": {
            "age": age_val,
            "residential_status": res_status_val,
            "employer_type": emp_type_val,
            "entity_type": ent_norm,
        },
        "salary": {
            "gross_salary": true_gross_salary,
            "basic_salary": true_basic_da,
            "dearness_allowance": true_da,
            "hra_received": true_hra_rec,
            "rent_paid": true_rent_paid,
            "is_metro": true_is_metro,
            "professional_tax": true_prof_tax,
            "other_exempt_allowances_old": true_other_sal_exempt,
            "employer_nps_80ccd2": max(f_emp_nps_sal, true_80ccd2),
        },
        "house_property": {
            "property_type": true_hp_type,
            "property_count": true_hp_count,
            "self_occupied_interest": true_hp_int,
            "annual_rent_received": true_hp_rent,
            "municipal_taxes_paid": true_hp_muni,
            "let_out_interest": true_hp_lo_int,
            "pre_construction_interest": true_hp_pre_int,
            "pre_construction_interest_total": true_hp_pre_tot,
            "renovation_loan_interest": true_hp_renov,
        },
        "business_profession": true_bp_payload,
        "capital_gains": true_cg_dict or {
            "stcg_111a": true_stcg_111a,
            "ltcg_112a": true_ltcg_112a,
        },
        "other_sources": {
            "savings_interest": true_sav_int,
            "fd_interest": true_fd_int,
            "dividends": true_div,
            "family_pension": filed_fam_pension,
            "other_income": filed_misc_other,
            "lottery_winnings_115bb": filed_lottery,
            "agricultural_income": filed_agri,
        },
        "deductions": {
            "sec_80c": true_80c,
            "sec_80ccd_1b": true_80ccd1b,
            "sec_80ccd_2": true_80ccd2,
            "sec_80d_self": true_80d_self,
            "sec_80d_parents": true_80d_parents,
            "parents_senior": parents_are_senior,
            "preventive_health_checkup": true_prev_health,
            "sec_80e": true_80e,
            "sec_80eeb": true_80eeb,
            "sec_80ee_80eea": true_80eea,
            "sec_80gg": true_80gg,
            "sec_80g": true_80g,
            "sec_80tta": true_80tta,
            "sec_80ttb": true_80ttb,
            "sec_80dd_80u": true_80dd_80u,
            "other_deductions": true_other_ded,
        },
        "taxes_paid": {
            "tds_salary": true_tds_total,
            "tds_other": f_tds_other,
            "tcs": f_tcs,
            "advance_tax_paid": f_adv_tax,
            "self_assessment_tax_paid": f_sat_tax,
            "foreign_tax_credit_67": true_ftc_67,
        },
        "flags": {
            "has_foreign_assets": t_has_fa,
            "foreign_income": t_foreign_inc,
            "is_director": t_is_dir,
            "holds_unlisted_equity": t_unlisted,
        },
    }
    actual_tax_input_dict = coerce_plain_dict(raw.get("actual_tax_input"))
    if actual_tax_input_dict:
        true_calc_payload.update(actual_tax_input_dict)
        true_calc_payload["assessment_year"] = ay

    true_recomp = calculate(true_calc_payload)

    # Note u/s 115BAC(6): belated individual/HUF returns after 139(1) due date cannot opt for Old Regime
    if is_firm:
        optimal_regime = "partnership_llp"
        correct_optimal_res = true_recomp["selected_regime_result"]
        correct_same_regime_res = true_recomp["selected_regime_result"]
    elif is_company:
        optimal_regime = true_recomp["recommended_regime"]
        correct_optimal_res = true_recomp.get(f"{optimal_regime}_regime") or true_recomp["selected_regime_result"]
        correct_same_regime_res = true_recomp.get(f"{regime_filed}_regime") or true_recomp["selected_regime_result"]
    else:
        if not filed_on_time_139_1:
            optimal_regime = "new"
        else:
            optimal_regime = true_recomp["recommended_regime"]
        correct_optimal_res = true_recomp[f"{optimal_regime}_regime"]
        correct_same_regime_res = true_recomp[f"{regime_filed}_regime"]
    correct_optimal_tax = correct_optimal_res["total_tax_liability"]

    # Build Discrepancy List & Reconciliation Matrix
    discrepancies: list[dict[str, Any]] = []
    underreported_income_total = 0.0
    health_penalty = 0
    high_notice_risk_triggers = 0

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
        source_ref: str = "tax_data/in/tax_knowledge_base.json",
    ) -> None:
        discrepancies.append(
            {
                "id": disc_id,
                "category": category,
                "source": source,
                "severity": severity,
                "item": item,
                "filed_amount": round_rupee(f_amt),
                "actual_amount": round_rupee(a_amt),
                "ais_or_26as_amount": round_rupee(a_amt),
                "difference": int(round(a_amt - f_amt)),
                "tax_impact": int(round(tax_imp)),
                "tax_impact_inr": int(round(tax_imp)),
                "section": section,
                "plain_english": explanation,
                "explanation": explanation,
                "source_ref": source_ref,
            }
        )

    # 1. Math error check on filed figures
    if (explicit_gross_tax_filed is not None or explicit_tax_filed is not None) and abs(tax_as_filed - filed_statutory_on_declared) >= 100:
        diff_math = tax_as_filed - filed_statutory_on_declared
        health_penalty += 15
        _add_disc(
            disc_id="math_computation_mismatch",
            category="Math / Computation Error",
            source="ITR Computation Check",
            severity="medium",
            item="Tax Liability Computation on Declared Figures",
            f_amt=tax_as_filed,
            a_amt=filed_statutory_on_declared,
            tax_imp=-diff_math,
            section="Section 143(1)(a)",
            explanation=(
                f"Tax reported on return (₹{tax_as_filed:,}) differs from statutory {regime_filed.upper()} Regime math "
                f"(₹{filed_statutory_on_declared:,}) by ₹{abs(int(diff_math)):,}."
            ),
            source_ref="tax_data/in/tax_knowledge_base.json#sec_139_5_139_8a_154",
        )

    # 2. Salary mismatch (Form 16 / AIS vs Filed)
    if true_gross_salary - filed_gross_salary >= 100:
        diff_sal = true_gross_salary - filed_gross_salary
        underreported_income_total += diff_sal
        health_penalty += 22
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="unreported_salary_form16",
            category="Unreported Income",
            source="Form 16 / AIS",
            severity="high",
            item="Gross Salary u/s 17(1)",
            f_amt=filed_gross_salary,
            a_amt=true_gross_salary,
            tax_imp=round_rupee(diff_sal * 0.208),
            section="Section 17 / 143(1)(a)",
            explanation=f"Form 16 shows ₹{round_rupee(true_gross_salary):,} gross salary vs ₹{round_rupee(filed_gross_salary):,} declared in ITR.",
        )

    # 3. AIS FD Interest omission
    if true_fd_int - filed_fd_int >= 100:
        diff_fd = true_fd_int - filed_fd_int
        underreported_income_total += diff_fd
        health_penalty += 20
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="omitted_ais_fd_interest",
            category="Unreported AIS Income",
            source="AIS / Form 26AS (194A)",
            severity="high",
            item="Fixed Deposit (FD) Interest",
            f_amt=filed_fd_int,
            a_amt=true_fd_int,
            tax_imp=round_rupee(diff_fd * 0.208),
            section="Section 56(2) / AIS SFT-005",
            explanation=(
                f"AIS reports ₹{round_rupee(true_fd_int):,} in bank FD interest (reported by banks on accrual basis), "
                f"but only ₹{round_rupee(filed_fd_int):,} was declared in ITR — #1 trigger for automated CPC 143(1)/133(6) notices!"
            ),
            source_ref="tax_data/in/tax_knowledge_base.json#sec_80tta_80ttb_57iia",
        )

    # 4. AIS Savings Interest omission
    if true_sav_int - filed_sav_int >= 100:
        diff_sav = true_sav_int - filed_sav_int
        underreported_income_total += diff_sav
        health_penalty += 10
        _add_disc(
            disc_id="omitted_ais_savings_interest",
            category="Unreported AIS Income",
            source="AIS / TIS",
            severity="medium",
            item="Savings Bank Account Interest",
            f_amt=filed_sav_int,
            a_amt=true_sav_int,
            tax_imp=round_rupee(max(0.0, diff_sav - 10_000.0) * 0.208),
            section="Section 56 / 80TTA",
            explanation=(
                f"AIS shows ₹{round_rupee(true_sav_int):,} savings interest vs ₹{round_rupee(filed_sav_int):,} declared "
                f"(up to ₹10,000 is deductible u/s 80TTA in Old Regime, but gross interest must still be reported!)."
            ),
        )

    # 5. AIS Dividends omission
    if true_div - filed_dividends >= 100:
        diff_div = true_div - filed_dividends
        underreported_income_total += diff_div
        health_penalty += 15
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="omitted_ais_dividends",
            category="Unreported AIS Income",
            source="AIS / Form 26AS (194)",
            severity="high",
            item="Equity / Mutual Fund Dividends",
            f_amt=filed_dividends,
            a_amt=true_div,
            tax_imp=round_rupee(diff_div * 0.208),
            section="Section 56(2)(i)",
            explanation=f"AIS records ₹{round_rupee(true_div):,} dividend income vs ₹{round_rupee(filed_dividends):,} declared.",
        )

    # 6. AIS Capital Gains omission
    filed_cg_sum = filed_stcg_111a + filed_ltcg_112a
    true_cg_sum = true_stcg_111a + true_ltcg_112a
    if true_cg_sum - filed_cg_sum >= 100:
        diff_cg = true_cg_sum - filed_cg_sum
        underreported_income_total += diff_cg
        health_penalty += 22
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="omitted_ais_capital_gains",
            category="Unreported AIS Capital Gains",
            source="AIS SFT-017 / SFT-018",
            severity="high",
            item="Equity / Mutual Fund Capital Gains",
            f_amt=filed_cg_sum,
            a_amt=true_cg_sum,
            tax_imp=round_rupee(diff_cg * 0.15),
            section="Section 111A / 112A",
            explanation=f"Depository/RTA SFT in AIS shows ₹{round_rupee(true_cg_sum):,} capital gains vs ₹{round_rupee(filed_cg_sum):,} reported.",
        )

    # 7. Missed Deductions (80CCD(2), 80D Senior Parents / Self, 80C) — Individuals/HUFs only
    if not (is_company or is_firm):
        if true_80ccd2 - f_80ccd2 >= 500:
            diff_nps2 = true_80ccd2 - f_80ccd2
            health_penalty += 10
            _add_disc(
                disc_id="missed_80ccd2_employer_nps",
                category="Missed Deduction",
                source="Form 16 / Payslip Audit",
                severity="medium",
                item="Employer NPS Contribution u/s 80CCD(2)",
                f_amt=f_80ccd2,
                a_amt=true_80ccd2,
                tax_imp=-round_rupee(diff_nps2 * 0.312),
                section="Section 80CCD(2)",
                explanation=(
                    f"Missed ₹{round_rupee(diff_nps2):,} Employer NPS deduction — allowed in BOTH New Regime (up to 14% of Basic+DA) "
                    f"and Old Regime!"
                ),
                source_ref="tax_data/in/tax_knowledge_base.json#sec_80ccd_2",
            )

        if true_80d_parents - f_80d_parents >= 500:
            diff_80dp = true_80d_parents - f_80d_parents
            health_penalty += 8
            _add_disc(
                disc_id="missed_80d_parents",
                category="Missed Deduction",
                source="Deduction Audit",
                severity="medium",
                item="Parents Health Insurance / Medical Expenditure u/s 80D",
                f_amt=f_80d_parents,
                a_amt=true_80d_parents,
                tax_imp=-round_rupee(diff_80dp * 0.312 if optimal_regime == "old" else 0),
                section="Section 80D",
                explanation=(
                    f"Unclaimed ₹{round_rupee(diff_80dp):,} u/s 80D for {'Senior Citizen ' if parents_are_senior else ''}parents "
                    f"(eligible up to ₹{'50,000' if parents_are_senior else '25,000'} in Old Regime)."
                ),
                source_ref="tax_data/in/tax_knowledge_base.json#sec_80d",
            )

        if true_80d_self - f_80d_self >= 500:
            diff_80ds = true_80d_self - f_80d_self
            health_penalty += 6
            _add_disc(
                disc_id="missed_80d_self",
                category="Missed Deduction",
                source="Deduction Audit",
                severity="low",
                item="Self/Family Health Insurance u/s 80D",
                f_amt=f_80d_self,
                a_amt=true_80d_self,
                tax_imp=-round_rupee(diff_80ds * 0.312 if optimal_regime == "old" else 0),
                section="Section 80D",
                explanation=f"Unclaimed ₹{round_rupee(diff_80ds):,} self/family health insurance u/s 80D.",
                source_ref="tax_data/in/tax_knowledge_base.json#sec_80d",
            )

        if true_80c - f_80c >= 500:
            diff_80c = min(150_000.0, true_80c) - min(150_000.0, f_80c)
            if diff_80c > 0:
                health_penalty += 8
                _add_disc(
                    disc_id="missed_80c",
                    category="Missed Deduction",
                    source="Form 16 / Investment Proofs",
                    severity="medium",
                    item="Chapter VI-A Section 80C Investments",
                    f_amt=f_80c,
                    a_amt=min(150_000.0, true_80c),
                    tax_imp=-round_rupee(diff_80c * 0.312 if optimal_regime == "old" else 0),
                    section="Section 80C",
                    explanation=f"Missed ₹{round_rupee(diff_80c):,} eligible Section 80C deduction (Old Regime).",
                    source_ref="tax_data/in/tax_knowledge_base.json#sec_80c_80ccd1b",
                )

    # 8. Wrong Regime Choice Check (skip for Partnership Firms; cite 115BAA/115JB for Companies)
    if not is_firm and optimal_regime != regime_filed:
        regime_diff_tax = correct_same_regime_res["total_tax_liability"] - correct_optimal_tax
        if regime_diff_tax >= 500:
            health_penalty += 12
            if is_company:
                opt_label = "Sec 115BAA (22%)" if optimal_regime == "new" else "Normal + MAT"
                filed_label = "Sec 115BAA (22%)" if regime_filed == "new" else "Normal + MAT"
                reg_sec = "Section 115BAA / Section 115JB"
                reg_item = f"Filed under {filed_label} instead of {opt_label}"
                reg_exp = (
                    f"On reconciled corporate profit, {opt_label} yields ₹{correct_optimal_tax:,} tax vs "
                    f"₹{correct_same_regime_res['total_tax_liability']:,} under {filed_label} — saving ₹{regime_diff_tax:,}!"
                )
            else:
                reg_sec = "Section 115BAC"
                reg_item = f"Filed under {regime_filed.upper()} Regime instead of {optimal_regime.upper()} Regime"
                reg_exp = (
                    f"On reconciled income & deductions, {optimal_regime.upper()} Regime yields ₹{correct_optimal_tax:,} tax vs "
                    f"₹{correct_same_regime_res['total_tax_liability']:,} in {regime_filed.upper()} Regime — overpaying by ₹{regime_diff_tax:,}!"
                )
            _add_disc(
                disc_id="suboptimal_regime_choice",
                category="Wrong Regime Choice",
                source="Regime Optimizer Check",
                severity="medium",
                item=reg_item,
                f_amt=correct_same_regime_res["total_tax_liability"],
                a_amt=correct_optimal_tax,
                tax_imp=-regime_diff_tax,
                section=reg_sec,
                explanation=reg_exp,
                source_ref="tax_data/in/tax_knowledge_base.json#sec_115baa" if is_company else "tax_data/in/tax_knowledge_base.json#sec_115bac",
            )

    # 9. Unclaimed Form 26AS TDS Credit
    unclaimed_tds = max(0.0, true_tds_total - tds_claimed)
    if unclaimed_tds >= 100:
        health_penalty += 10
        _add_disc(
            disc_id="unclaimed_26as_tds",
            category="Unclaimed Tax Credit",
            source="Form 26AS (TRACES)",
            severity="medium",
            item="Unclaimed TDS Credit in Form 26AS",
            f_amt=tds_claimed,
            a_amt=true_tds_total,
            tax_imp=-round_rupee(unclaimed_tds),
            section="Section 199 / Form 26AS",
            explanation=(
                f"Form 26AS shows ₹{round_rupee(true_tds_total):,} total TDS deposited against your PAN, "
                f"but only ₹{round_rupee(tds_claimed):,} was claimed in the filed ITR (₹{round_rupee(unclaimed_tds):,} left unclaimed!)."
            ),
        )

    # 10. Business Audit Checks (AIS 194J/194C/194O, Sec 44AB Tax Audit, 43B(h)/40(a)(ia)/40A(3), Form 10-IC, 194T)
    if ais_min_presumptive - filed_business_income >= 100:
        diff_biz = ais_min_presumptive - filed_business_income
        underreported_income_total += diff_biz
        health_penalty += 20
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="omitted_ais_business_receipts",
            category="Unreported Business Receipts",
            source="AIS (194J / 194C / 194O)",
            severity="high",
            item="Presumptive / Business Profit vs AIS 194J/194C/194O",
            f_amt=filed_business_income,
            a_amt=ais_min_presumptive,
            tax_imp=round_rupee(diff_biz * 0.208),
            section="Sections 44AD / 44ADA",
            explanation=(
                f"AIS 194J (₹{round_rupee(ais_194j):,}) and 194C/194O (₹{round_rupee(ais_194c_o):,}) imply minimum "
                f"presumptive profit ₹{round_rupee(ais_min_presumptive):,} vs ₹{round_rupee(filed_business_income):,} reported."
            ),
            source_ref="tax_data/in/tax_knowledge_base.json#sec_44ada_44ad",
        )

    biz_cash_rec_pct = _non_neg(
        biz_cash_rec_pct_raw if biz_cash_rec_pct_raw is not None else max(0.0, 100.0 - biz_dig_pct)
    )
    biz_cash_pay_pct = _non_neg(
        biz_cash_pay_pct_raw if biz_cash_pay_pct_raw is not None else biz_cash_rec_pct
    )
    audit_lim_44ab = (
        100_000_000.0
        if ((biz_dig_pct >= 95.0 or biz_cash_rec_pct <= 5.0) and biz_cash_pay_pct <= 5.0)
        else 10_000_000.0
    )
    if biz_turnover > audit_lim_44ab and parse_optional_bool(truth.get("form_3cd_filed")) is False:
        health_penalty += 18
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="missing_44ab_tax_audit",
            category="Tax Audit Compliance",
            source="Section 44AB / Form 3CD",
            severity="high",
            item="Mandatory CA Tax Audit (Form 3CD)",
            f_amt=0.0,
            a_amt=biz_turnover,
            tax_imp=min(150_000.0, round_rupee(biz_turnover * 0.005)),
            section="Section 44AB & Section 271B",
            explanation=(
                f"Turnover ₹{round_rupee(biz_turnover):,} exceeds ₹{round_rupee(audit_lim_44ab):,} threshold "
                f"({biz_dig_pct:.0f}% digital / {biz_cash_pay_pct:.0f}% cash payments); missing Form 3CD risks 0.5% penalty u/s 271B (up to ₹1.50L)."
            ),
            source_ref="tax_data/in/tax_knowledge_base.json#sec_44ab_44ae_tax_audit",
        )

    if msme_43bh > 0 or tds_40aia > 0 or cash_40a3 > 0:
        addback_tot = msme_43bh + 0.30 * tds_40aia + cash_40a3
        health_penalty += 15
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="business_expense_disallowances_43bh_40a",
            category="Statutory Disallowances",
            source="Tax Audit Clause 21 / 22",
            severity="high",
            item="Sec 43B(h) MSME / 40(a)(ia) TDS / 40A(3) Cash Add-Backs",
            f_amt=0.0,
            a_amt=addback_tot,
            tax_imp=round_rupee(addback_tot * 0.312),
            section="Sections 43B(h), 40(a)(ia), 40A(3)",
            explanation=(
                f"₹{round_rupee(addback_tot):,} must be added back to taxable profit "
                f"(43B(h) MSME ₹{round_rupee(msme_43bh):,}, 30% of 40(a)(ia) ₹{round_rupee(0.30 * tds_40aia):,}, 40A(3) cash ₹{round_rupee(cash_40a3):,})."
            ),
            source_ref="tax_data/in/tax_knowledge_base.json#sec_43b_h_40a_ia_40a_3",
        )

    if is_company and f_sec_115baa and (
        parse_optional_bool(truth.get("form_10ic_filed")) is False
        or parse_optional_bool(raw.get("form_10ic_filed")) is False
    ):
        health_penalty += 20
        high_notice_risk_triggers += 1
        _add_disc(
            disc_id="missing_form_10ic_115baa",
            category="Corporate Election Missing",
            source="ITR-6 / Form 10-IC",
            severity="high",
            item="Form 10-IC Not Filed for Section 115BAA",
            f_amt=0.0,
            a_amt=1.0,
            tax_imp=round_rupee(max(filed_business_income, true_business_income) * 0.04),
            section="Section 115BAA(5)",
            explanation="Section 115BAA 22% rate requires e-filing Form 10-IC on or before the Sec 139(1) due date.",
            source_ref="tax_data/in/tax_knowledge_base.json#sec_115baa",
        )

    partner_total_194t = t_partner_rem + t_partner_int
    if is_firm and partner_total_194t > 20_000.0 and _non_neg(truth.get("tds_194t_deducted", 1.0)) == 0.0:
        health_penalty += 12
        tds_194t_amt = round_rupee(partner_total_194t * 0.10)
        _add_disc(
            disc_id="missing_194t_partner_tds",
            category="TDS Compliance",
            source="Section 194T (w.e.f. 1 Apr 2025)",
            severity="medium",
            item="10% TDS u/s 194T on Partner Remuneration / Interest",
            f_amt=0.0,
            a_amt=tds_194t_amt,
            tax_imp=tds_194t_amt,
            section="Section 194T",
            explanation=(
                f"Partner payments of ₹{round_rupee(partner_total_194t):,} "
                f"(remuneration ₹{round_rupee(t_partner_rem):,} + interest ₹{round_rupee(t_partner_int):,}) "
                "exceed ₹20,000/yr and require 10% TDS u/s 194T."
            ),
            source_ref="tax_data/in/tax_knowledge_base.json#sec_partnership_llp_40b_194t",
        )

    # Financial impact reconciliation:
    # Net actual tax position settled at filing vs true optimal position with full 26AS TDS:
    # Net overpayment = (tax_as_filed - correct_optimal_tax) + unclaimed_tds
    raw_delta_in_user_favor = (tax_as_filed - correct_optimal_tax) + unclaimed_tds
    overpaid_recoverable = round_rupee(max(0.0, raw_delta_in_user_favor))
    underpaid_due = round_rupee(max(0.0, -raw_delta_in_user_favor))

    if overpaid_recoverable >= 100:
        fin_status = "refund_recoverable"
    elif underpaid_due >= 100:
        fin_status = "additional_tax_due"
    else:
        fin_status = "accurate"

    health_score = max(10, min(100, 100 - health_penalty))
    if high_notice_risk_triggers >= 1 and underpaid_due > 0:
        notice_risk = "high"
    elif high_notice_risk_triggers >= 1 or underreported_income_total > 0:
        notice_risk = "medium"
    elif len(discrepancies) > 0:
        notice_risk = "low"
    else:
        notice_risk = "low"

    health_status = (
        "healthy"
        if health_score >= 85 and high_notice_risk_triggers == 0
        else ("needs_review" if health_score >= 60 else "action_required")
    )

    itr_u_calc = _compute_itr_u_139_8a(
        ay=ay,
        audit_dt=audit_dt,
        additional_tax_payable=float(underpaid_due),
        estimated_interest=round_rupee(underpaid_due * 0.08) if underpaid_due > 0 else 0.0,
    )

    # Statutory Remediation Recommendation (139(5) vs 154 vs 139(8A))
    if len(discrepancies) == 0 and overpaid_recoverable < 100 and underpaid_due < 100:
        rec_sec = "none"
        rec_label = "No Action Required — Return Matches Form 16, AIS & 26AS"
        rec_deadline = "N/A"
        can_claim_refund = False
        addl_tax_pct = 0
        steps = ["Your filed return reconciles cleanly with Form 16, AIS/TIS, and Form 26AS. Keep ITR-V and 143(1) intimation archived."]
    elif is_within_139_5:
        rec_sec = "139(5)"
        rec_label = "Revised Return u/s 139(5)"
        rec_deadline = f"31 December {ay_start_yr}"
        can_claim_refund = True
        addl_tax_pct = 0
        steps = [
            f"Download your original filed ITR JSON & Acknowledgement Number from eportal.incometax.gov.in (e-File -> Income Tax Returns -> View Filed Returns).",
            f"Select filing section '139(5) - Revised Return' for AY {ay} (permitted any number of times up to 31 Dec {ay_start_yr}).",
            f"Include all reconciled AIS incomes (₹{round_rupee(true_fd_int):,} FD interest, ₹{round_rupee(true_sav_int):,} savings interest) AND claim missed deductions under {optimal_regime.upper()} Regime.",
            f"Upload TaxFiler's corrected ITR JSON and e-Verify via Aadhaar OTP within 30 days to recover ₹{overpaid_recoverable:,}." if overpaid_recoverable > 0 else f"Pay net shortfall of ₹{underpaid_due:,} via e-Pay Tax (Minor Head 300) and e-Verify Revised Return.",
        ]
    elif underpaid_due >= 100:
        rec_sec = "139(8A)"
        rec_label = f"Updated Return (ITR-U) u/s 139(8A) (+{itr_u_calc['additional_tax_rate_pct']}% u/s 140B)"
        rec_deadline = f"31 March {ay_start_yr + 5} (currently in {itr_u_calc['additional_tax_rate_pct']}% window)"
        can_claim_refund = False
        addl_tax_pct = itr_u_calc["additional_tax_rate_pct"]
        steps = [
            f"Because the 31 Dec {ay_start_yr} Revised Return window for AY {ay} has closed and net additional tax of ₹{underpaid_due:,} is payable, file Form ITR-U u/s 139(8A).",
            f"Pay ₹{itr_u_calc['total_itr_u_payable']:,} via e-Pay Tax (includes ₹{underpaid_due:,} shortfall tax + estimated interest + {addl_tax_pct}% additional tax of ₹{itr_u_calc['additional_tax_u_s_140b']:,} u/s 140B).",
            "Enter Challan BSR Code & Serial Number in Schedule Part B-ATI of ITR-U and e-Verify using Aadhaar OTP to eliminate Section 148 reassessment & 270A penalty risk.",
        ]
    else:
        # Past 139(5) deadline AND net overpaid / refundable!
        # Wait: if revised return window 139(5) is still commonly desired or if 154 Rectification applies:
        rec_sec = "154"
        rec_label = "Rectification Request u/s 154 (+ Sec 119(2)(b) Condonation for Revised Refund)"
        rec_deadline = f"4 years from end of FY in which 143(1) Intimation was passed"
        can_claim_refund = True
        addl_tax_pct = 0
        steps = [
            "Important statutory rule: Do NOT file ITR-U u/s 139(8A) — ITR-U legally bars claiming refunds or reducing tax liability!",
            f"Log in to eportal.incometax.gov.in -> Services -> Rectification -> New Request -> Select AY {ay} to claim unmatched Form 26AS TDS / apparent computation credits u/s 154.",
            f"To claim missed deductions / regime correction after the 31 Dec {ay_start_yr} Revised Return deadline (net recoverable ₹{overpaid_recoverable:,}) while disclosing omitted AIS income (₹{round_rupee(underreported_income_total):,}), submit an online Condonation of Delay application u/s 119(2)(b) to your jurisdictional Pr.CIT/CIT via Services -> Condonation Request.",
        ]
        if underreported_income_total > 0:
            steps.append(
                "Also check 'Pending Actions -> Compliance Portal (e-Campaign)' on the e-Filing portal and submit AIS feedback confirming how the FD/interest income reconciles against your net overpaid tax."
            )

    reconciliation_matrix = [
        {
            "head": "Gross Salary u/s 17",
            "filed": round_rupee(filed_gross_salary),
            "form16": round_rupee(true_gross_salary),
            "ais": round_rupee(true_gross_salary),
            "form26as": round_rupee(true_gross_salary),
            "status": "matched" if abs(true_gross_salary - filed_gross_salary) < 100 else "mismatch",
        },
        {
            "head": "FD & Savings Interest",
            "filed": round_rupee(filed_fd_int + filed_sav_int),
            "form16": 0,
            "ais": round_rupee(true_fd_int + true_sav_int),
            "form26as": round_rupee(true_fd_int),
            "status": "matched" if abs((true_fd_int + true_sav_int) - (filed_fd_int + filed_sav_int)) < 100 else "omitted_in_itr",
        },
        {
            "head": "Dividends & Capital Gains",
            "filed": round_rupee(filed_dividends + filed_cg_sum),
            "form16": 0,
            "ais": round_rupee(true_div + true_cg_sum),
            "form26as": round_rupee(true_div),
            "status": "matched" if abs((true_div + true_cg_sum) - (filed_dividends + filed_cg_sum)) < 100 else "omitted_in_itr",
        },
        {
            "head": "Eligible Deductions (80C/80D/80CCD(2))",
            "filed": round_rupee(f_80c + f_80ccd1b + f_80ccd2 + f_80d_self + f_80d_parents),
            "form16": round_rupee(true_80c + true_80ccd2),
            "ais": 0,
            "form26as": 0,
            "status": "optimal"
            if (true_80ccd2 <= f_80ccd2 and true_80d_parents <= f_80d_parents and true_80c <= f_80c)
            else "missed_deductions",
        },
        {
            "head": "TDS Credits Claimed",
            "filed": round_rupee(tds_claimed),
            "form16": round_rupee(_non_neg(form16.get("tds_deducted", tds_claimed))),
            "ais": round_rupee(true_tds_total),
            "form26as": round_rupee(true_tds_total),
            "status": "matched" if unclaimed_tds < 100 else "unclaimed_tds",
        },
    ]

    if overpaid_recoverable >= 100:
        headline_summary = (
            f"Audit found {len(discrepancies)} issue(s) for AY {ay}: even after accounting for ₹{round_rupee(underreported_income_total):,} "
            f"omitted AIS income, you OVERPAID net ₹{overpaid_recoverable:,} due to suboptimal regime/missed deductions!"
        )
    elif underpaid_due >= 100:
        headline_summary = (
            f"Audit found {len(discrepancies)} issue(s) for AY {ay} resulting in ₹{underpaid_due:,} net underpaid tax "
            f"from ₹{round_rupee(underreported_income_total):,} unreported AIS income."
        )
    else:
        headline_summary = f"Filed return for AY {ay} is mathematically accurate with ₹0 additional tax due."

    remediation_obj = {
        "recommended_section": rec_sec,
        "filing_type_label": rec_label,
        "form_type": "ITR-U" if rec_sec == "139(8A)" else true_recomp["itr_form_recommendation"]["form"],
        "deadline": rec_deadline,
        "is_eligible_for_revised_139_5": is_within_139_5,
        "filed_on_time_u_s_139_1": filed_on_time_139_1,
        "additional_tax_pct": addl_tax_pct,
        "can_claim_refund": can_claim_refund,
        "itr_u_139_8a_calculation": itr_u_calc,
        "step_by_step_fix": steps,
        "steps": steps,
    }

    financial_impact_obj = {
        "tax_as_filed": tax_as_filed,
        "statutory_tax_on_filed_figures": filed_statutory_on_declared,
        "correct_optimal_tax": correct_optimal_tax,
        "optimal_regime": optimal_regime,
        "regime_as_filed": regime_filed,
        "overpaid_refund_recoverable": overpaid_recoverable,
        "net_overpaid_or_refundable": overpaid_recoverable,
        "underpaid_tax_due": underpaid_due,
        "additional_tax_due": underpaid_due,
        "unclaimed_tds": round_rupee(unclaimed_tds),
        "underreported_income_total": round_rupee(underreported_income_total),
        "net_delta": int(overpaid_recoverable - underpaid_due),
        "status": fin_status,
    }

    return {
        "country": "IN",
        "assessment_year": ay,
        "audit_health_score": health_score,
        "health_score": health_score,
        "status": health_status,
        "notice_risk_level": notice_risk,
        "notice_risk": notice_risk,
        "summary": headline_summary,
        "filed_summary": {
            "itr_form_filed": itr_form_filed,
            "regime_filed": regime_filed,
            "declared_gross_salary": round_rupee(filed_gross_salary),
            "declared_other_income": round_rupee(filed_sav_int + filed_fd_int + filed_dividends + filed_misc_other),
            "tax_as_filed": tax_as_filed,
            "tds_claimed": round_rupee(tds_claimed),
        },
        "recomputed_optimal_summary": true_recomp,
        "net_financial_impact": financial_impact_obj,
        "financial_impact": financial_impact_obj,
        "discrepancies": discrepancies,
        "reconciliation_matrix": reconciliation_matrix,
        "remediation_recommendation": remediation_obj,
        "remediation": remediation_obj,
    }
