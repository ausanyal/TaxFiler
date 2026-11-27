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

from ...schemas import _non_neg, _num, normalize_assessment_year, to_plain_dict
from .calculator import calculate, round_288, round_rupee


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
    if raw.get("raw_itr_json"):
        from .itr_json import parse_portal_json

        parsed_res = parse_portal_json(to_plain_dict(raw["raw_itr_json"]))
        parsed_itr_payload = to_plain_dict(parsed_res.get("normalized_tax_payload") or {})

    filed = to_plain_dict(
        raw.get("filed_return") or raw.get("filed_itr") or parsed_itr_payload or {}
    )
    truth = to_plain_dict(
        raw.get("actual_truth_or_ais")
        or raw.get("actual_data")
        or raw.get("supporting_docs")
        or {}
    )
    form16 = to_plain_dict(raw.get("form16") or truth.get("form16") or {})
    ais = to_plain_dict(raw.get("ais") or raw.get("ais_tis") or truth.get("ais") or {})
    form26as = to_plain_dict(raw.get("form26as") or truth.get("form26as") or {})
    missed_ded = to_plain_dict(raw.get("missed_deductions") or truth.get("missed_deductions") or {})

    # Extract filed numbers
    regime_filed = str(
        filed.get("regime_filed", filed.get("regime_chosen", filed.get("regime", "old"))) or "old"
    ).lower()
    if regime_filed not in ("new", "old"):
        regime_filed = "old"

    itr_form_filed = str(filed.get("itr_form_filed", filed.get("itr_form", "ITR-1")) or "ITR-1").upper()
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

    filed_sal_dict = to_plain_dict(filed.get("salary")) if isinstance(filed.get("salary"), dict) else {}
    filed_gross_salary = _non_neg(
        filed.get(
            "reported_gross_salary",
            filed.get("declared_salary", filed.get("gross_salary", filed_sal_dict.get("gross_salary", 0.0))),
        )
    )

    filed_os_dict = to_plain_dict(filed.get("other_sources") or filed.get("other_income_breakdown") or {})
    filed_sav_int = _non_neg(filed.get("savings_interest", filed_os_dict.get("savings_interest", 0.0)))
    filed_fd_int = _non_neg(filed.get("fd_interest", filed_os_dict.get("fd_interest", 0.0)))
    filed_dividends = _non_neg(filed.get("dividends", filed_os_dict.get("dividends", 0.0)))
    filed_other_flat = _non_neg(
        filed.get("reported_other_income", filed.get("declared_other_income", filed.get("other_income", 0.0)))
        if not isinstance(filed.get("other_income"), dict)
        else 0.0
    )
    ais_sav_peek = _non_neg(truth.get("ais_savings_interest", ais.get("savings_interest", 0.0)))
    ais_fd_peek = _non_neg(truth.get("ais_fd_interest", ais.get("fd_interest", 0.0)))
    ais_div_peek = _non_neg(truth.get("ais_dividends", ais.get("dividends", 0.0)))

    # When `reported_other_income` is given as a single lump sum without breakdown, attribute against known AIS heads first
    if (filed_sav_int + filed_fd_int + filed_dividends) == 0.0 and filed_other_flat > 0.0:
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

    filed_cg_raw = filed.get("reported_capital_gains", filed.get("declared_capital_gains", 0.0))
    if isinstance(filed_cg_raw, dict):
        filed_stcg_111a = _non_neg(filed_cg_raw.get("stcg_111a", 0.0))
        filed_ltcg_112a = _non_neg(filed_cg_raw.get("ltcg_112a", 0.0))
    else:
        filed_stcg_111a = _non_neg(filed_cg_raw)
        filed_ltcg_112a = 0.0
        if isinstance(filed.get("capital_gains"), dict):
            cg_d = to_plain_dict(filed.get("capital_gains"))
            filed_stcg_111a = _non_neg(cg_d.get("stcg_111a", filed_stcg_111a))
            filed_ltcg_112a = _non_neg(cg_d.get("ltcg_112a", 0.0))

    filed_ded_raw = filed.get("claimed_deductions", filed.get("deductions_claimed", filed.get("deductions", {})))
    if isinstance(filed_ded_raw, (int, float)):
        filed_ded_dict: dict[str, Any] = {"sec_80c": min(150_000.0, float(filed_ded_raw)), "other_deductions": max(0.0, float(filed_ded_raw) - 150_000.0)}
    else:
        filed_ded_dict = to_plain_dict(filed_ded_raw)

    f_80c = _non_neg(filed_ded_dict.get("sec_80c", filed_ded_dict.get("80C", 0.0)))
    f_80ccd1b = _non_neg(filed_ded_dict.get("sec_80ccd_1b", filed_ded_dict.get("80CCD(1B)", 0.0)))
    f_80ccd2 = _non_neg(filed_ded_dict.get("sec_80ccd_2", filed_ded_dict.get("80CCD(2)", 0.0)))
    f_80d_self = _non_neg(filed_ded_dict.get("sec_80d_self", filed_ded_dict.get("sec_80d", filed_ded_dict.get("80D", 0.0))))
    f_80d_parents = _non_neg(filed_ded_dict.get("sec_80d_parents", 0.0))
    f_80tta = filed_ded_dict.get("sec_80tta")
    f_hra = _non_neg(filed.get("hra_claimed", filed_sal_dict.get("hra_received", 0.0)))
    f_hp_int = _non_neg(filed.get("self_occupied_interest", 0.0))

    tds_claimed = _non_neg(
        filed.get(
            "tds_claimed",
            filed.get("tax_paid_claimed", to_plain_dict(filed.get("taxes_paid") or {}).get("tds_salary", 0.0)),
        )
    )

    age_val = int(_num(raw.get("age", filed.get("age", truth.get("age", 34))), 34))

    # Build synthetic payload representing what the user FILED, and compute exact statutory tax on those filed inputs
    filed_calc_payload = {
        "assessment_year": ay,
        "taxpayer_profile": {"age": age_val, "preferred_regime": regime_filed},
        "salary": {
            "gross_salary": filed_gross_salary,
            "basic_salary": _non_neg(truth.get("basic_plus_da", form16.get("basic_salary", filed_gross_salary * 0.5))),
        },
        "house_property": {"self_occupied_interest": f_hp_int},
        "capital_gains": {"stcg_111a": filed_stcg_111a, "ltcg_112a": filed_ltcg_112a},
        "other_sources": {
            "savings_interest": filed_sav_int,
            "fd_interest": filed_fd_int,
            "dividends": filed_dividends,
            "other_income": filed_misc_other,
        },
        "deductions": {
            "sec_80c": f_80c,
            "sec_80ccd_1b": f_80ccd1b,
            "sec_80ccd_2": f_80ccd2,
            "sec_80d_self": f_80d_self,
            "sec_80d_parents": f_80d_parents,
            "parents_senior": bool(filed_ded_dict.get("parents_senior", False)),
            "sec_80tta": _non_neg(f_80tta) if f_80tta is not None else 0.0,
        },
        "taxes_paid": {"tds_salary": tds_claimed},
    }
    filed_recomp_all = calculate(filed_calc_payload)
    filed_statutory_on_declared = filed_recomp_all[f"{regime_filed}_regime"]["total_tax_liability"]

    explicit_tax_filed = filed.get("tax_liability_filed", filed.get("tax_paid_or_computed", filed.get("tax_paid")))
    tax_as_filed = (
        round_rupee(_non_neg(explicit_tax_filed))
        if explicit_tax_filed is not None
        else filed_statutory_on_declared
    )

    # Reconcile TRUE income & eligible deductions across Form 16, AIS/TIS, Form 26AS & missed deductions
    true_gross_salary = max(
        filed_gross_salary,
        _non_neg(truth.get("form16_gross_salary", form16.get("gross_salary", truth.get("gross_salary", 0.0)))),
    )
    true_basic_da = _non_neg(
        truth.get(
            "basic_plus_da",
            form16.get("basic_salary", form16.get("basic_plus_da", true_gross_salary * 0.5)),
        )
    )
    true_hra_rec = _non_neg(truth.get("hra_received", form16.get("hra_received", f_hra)))
    true_rent_paid = _non_neg(truth.get("rent_paid", form16.get("rent_paid", 0.0)))
    true_prof_tax = _non_neg(truth.get("professional_tax", form16.get("professional_tax", 0.0)))

    ais_sav_int = _non_neg(truth.get("ais_savings_interest", ais.get("savings_interest", filed_sav_int)))
    ais_fd_int = _non_neg(truth.get("ais_fd_interest", ais.get("fd_interest", filed_fd_int)))
    ais_div = _non_neg(truth.get("ais_dividends", ais.get("dividends", filed_dividends)))

    true_sav_int = max(filed_sav_int, ais_sav_int)
    true_fd_int = max(filed_fd_int, ais_fd_int)
    true_div = max(filed_dividends, ais_div)

    ais_cg_raw = truth.get("ais_capital_gains", ais.get("capital_gains", 0.0))
    if isinstance(ais_cg_raw, dict):
        true_stcg_111a = max(filed_stcg_111a, _non_neg(ais_cg_raw.get("stcg_111a", 0.0)))
        true_ltcg_112a = max(filed_ltcg_112a, _non_neg(ais_cg_raw.get("ltcg_112a", 0.0)))
    else:
        true_stcg_111a = max(filed_stcg_111a, _non_neg(ais_cg_raw))
        true_ltcg_112a = max(filed_ltcg_112a, _non_neg(ais.get("ltcg_112a", truth.get("ais_ltcg_112a", 0.0))))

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
    parents_are_senior = bool(
        truth.get(
            "parents_senior",
            missed_ded.get(
                "parents_senior",
                truth.get("eligible_80d_senior_parents") is not None
                or missed_ded.get("sec_80d_senior_parents") is not None
                or true_80d_parents > 25_000.0,
            ),
        )
    )
    true_hp_int = max(f_hp_int, _non_neg(truth.get("self_occupied_interest", missed_ded.get("self_occupied_interest", 0.0))))

    tds_26as_total = _non_neg(
        truth.get(
            "form26as_total_tds",
            form26as.get("total_tds", _non_neg(form16.get("tds_deducted", 0.0)) + _non_neg(ais.get("tds_other", 0.0))),
        )
    )
    true_tds_total = max(tds_claimed, tds_26as_total)

    # Allow caller to pass a full `actual_tax_input` override merged with reconciled values
    true_calc_payload: dict[str, Any] = {
        "assessment_year": ay,
        "taxpayer_profile": {
            "age": age_val,
            "residential_status": str(raw.get("residential_status", "ROR")),
            "employer_type": str(raw.get("employer_type", "private")),
        },
        "salary": {
            "gross_salary": true_gross_salary,
            "basic_salary": true_basic_da,
            "hra_received": true_hra_rec,
            "rent_paid": true_rent_paid,
            "is_metro": bool(truth.get("is_metro", form16.get("is_metro", True))),
            "professional_tax": true_prof_tax,
        },
        "house_property": {"self_occupied_interest": true_hp_int},
        "capital_gains": {
            "stcg_111a": true_stcg_111a,
            "ltcg_112a": true_ltcg_112a,
        },
        "other_sources": {
            "savings_interest": true_sav_int,
            "fd_interest": true_fd_int,
            "dividends": true_div,
            "other_income": filed_misc_other,
        },
        "deductions": {
            "sec_80c": true_80c,
            "sec_80ccd_1b": true_80ccd1b,
            "sec_80ccd_2": true_80ccd2,
            "sec_80d_self": true_80d_self,
            "sec_80d_parents": true_80d_parents,
            "parents_senior": parents_are_senior,
        },
        "taxes_paid": {"tds_salary": true_tds_total},
    }
    if isinstance(raw.get("actual_tax_input"), dict):
        true_calc_payload.update(raw["actual_tax_input"])
        true_calc_payload["assessment_year"] = ay

    true_recomp = calculate(true_calc_payload)

    # Note u/s 115BAC(6): if original return was filed belatedly after 139(1) due date, cannot switch to Old Regime!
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
            }
        )

    # 1. Math error check on filed figures
    if explicit_tax_filed is not None and abs(tax_as_filed - filed_statutory_on_declared) >= 100:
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

    # 7. Missed Deductions (80CCD(2), 80D Senior Parents / Self, 80C)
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
            )

    # 8. Wrong Regime Choice Check
    if optimal_regime != regime_filed:
        regime_diff_tax = correct_same_regime_res["total_tax_liability"] - correct_optimal_tax
        if regime_diff_tax >= 500:
            health_penalty += 12
            _add_disc(
                disc_id="suboptimal_regime_choice",
                category="Wrong Regime Choice",
                source="Regime Optimizer Check",
                severity="medium",
                item=f"Filed under {regime_filed.upper()} Regime instead of {optimal_regime.upper()} Regime",
                f_amt=correct_same_regime_res["total_tax_liability"],
                a_amt=correct_optimal_tax,
                tax_imp=-regime_diff_tax,
                section="Section 115BAC",
                explanation=(
                    f"On reconciled income & deductions, {optimal_regime.upper()} Regime yields ₹{correct_optimal_tax:,} tax vs "
                    f"₹{correct_same_regime_res['total_tax_liability']:,} in {regime_filed.upper()} Regime — overpaying by ₹{regime_diff_tax:,}!"
                ),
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
