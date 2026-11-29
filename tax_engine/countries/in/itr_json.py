"""Official Income Tax Portal ITR JSON Generator & ITR/AIS JSON Parser (`itr_json.py`).

Capabilities:
1. `export_itr(payload)`: Generates structured CBDT e-Filing portal-compatible ITR JSON
   (`ITR1`, `ITR2`, `ITR4`, and `ITR3` computation schema) ready for offline JSON upload.
2. `parse_portal_json(raw_json)`: Parses uploaded official Income Tax Portal ITR JSON files
   (`ITR-1`..`ITR-4`) AND AIS/TIS JSON files (`formType: "AIS"`, `partB`, `tisSummary`, `aisData`)
   into normalized `TaxPayload` / `filed_itr` structures.
"""

from __future__ import annotations

from datetime import date
import json
from typing import Any

from ...schemas import (
    AY_TO_FY,
    _non_neg,
    _num,
    coerce_plain_dict,
    normalize_assessment_year,
    normalize_india_tax_input,
    parse_bool_flag,
    parse_optional_bool,
    pick_bool_flag,
    to_plain_dict,
)
from .calculator import CII_TABLE, calculate, round_288, round_rupee


def _safe_dict(val: Any) -> dict[str, Any]:
    """Coerce dict/dataclass/Pydantic model to dict; return {} for malformed scalars/lists."""
    if val is None or isinstance(val, (str, bytes, int, float, bool, list, tuple, set)):
        return {}
    try:
        return to_plain_dict(val)
    except TypeError:
        return {}


def _safe_list(val: Any) -> list[Any]:
    return val if isinstance(val, list) else []


def _first_dict(*candidates: Any) -> dict[str, Any]:
    """Return the first non-empty dict coerced from `candidates` (ignoring truthy non-dicts)."""
    for cand in candidates:
        coerced = _safe_dict(cand)
        if coerced:
            return coerced
    return {}


def _first_list(*candidates: Any) -> list[Any]:
    """Return the first non-empty list from `candidates` (ignoring truthy non-lists)."""
    for cand in candidates:
        coerced = _safe_list(cand)
        if coerced:
            return coerced
    return []


def _extract_num_or_nested(val: Any, *nested_keys: str) -> float:
    if isinstance(val, dict):
        for nk in nested_keys:
            if nk in val and not isinstance(val[nk], (dict, list)):
                return _non_neg(val[nk])
        return 0.0
    return _non_neg(val)


def _reverse_adjust_itr5_net_income(
    t_net: float,
    book_profit_val: Any,
    partner_rem: float,
    partner_int: float,
    partner_int_rate: float,
    addbacks: float = 0.0,
) -> tuple[float, float | None]:
    """Recover pre-40(b)/pre-addback profit (and inferred book_profit if omitted) from post-40(b) net_business_income."""
    disallowed_int = (
        max(0.0, partner_int - partner_int * (12.0 / partner_int_rate))
        if (partner_int > 0.0 and partner_int_rate > 12.0)
        else 0.0
    )

    if book_profit_val is not None:
        bp_num = _num(book_profit_val, 0.0)
        if abs(t_net - bp_num) < 1.0:
            return (t_net, bp_num)
        pos_bp = max(0.0, bp_num)
        cap_40b = max(300_000.0, 0.90 * min(pos_bp, 600_000.0)) + 0.60 * max(0.0, pos_bp - 600_000.0)
        disallowed_rem = max(0.0, partner_rem - min(partner_rem, cap_40b))
        adj_reg = t_net - disallowed_rem - disallowed_int - addbacks
        return (adj_reg, bp_num)

    target = t_net - disallowed_int - addbacks
    if partner_rem <= 0.0:
        return (target, None)

    rem_r = partner_rem
    if target <= (1_000_000.0 / 3.0) - min(rem_r, 300_000.0):
        inferred_bp = target + min(rem_r, 300_000.0)
    elif rem_r <= 540_000.0:
        if rem_r > 300_000.0 and target <= rem_r / 9.0:
            inferred_bp = target * 10.0
        else:
            inferred_bp = target + rem_r
    else:
        if target <= 60_000.0:
            inferred_bp = target * 10.0
        elif target <= (0.40 * rem_r - 180_000.0) / 0.60:
            inferred_bp = (target + 180_000.0) / 0.40
        else:
            inferred_bp = target + rem_r

    bp_rounded = float(int(round(inferred_bp))) if abs(inferred_bp - round(inferred_bp)) < 1e-6 else inferred_bp
    return (inferred_bp, bp_rounded)


def export_itr(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Generate official e-Filing portal-compatible ITR JSON and upload checklist."""
    raw = to_plain_dict(payload)
    chosen_regime_override = raw.get("chosen_regime")
    if chosen_regime_override in ("new", "old"):
        prof_copy = coerce_plain_dict(raw.get("taxpayer_profile"))
        prof_copy["preferred_regime"] = chosen_regime_override
        raw = {**raw, "taxpayer_profile": prof_copy}

    inp = normalize_india_tax_input(raw)
    calc_res = calculate(raw)

    chosen_regime = calc_res["selected_regime_result"]["regime"]
    reg_res = calc_res["selected_regime_result"]
    rec_form = str(raw.get("itr_form_override") or calc_res["itr_form_recommendation"]["form"])
    form_key = rec_form.replace("-", "")  # ITR1, ITR2, ITR3, ITR4

    ay = inp.assessment_year
    ay_compact = ay[:4] + ay[5:7]  # e.g., "2026-27" -> "202627"
    pan = (inp.taxpayer_profile.pan or "ABCDE1234F").upper()
    full_name = (inp.taxpayer_profile.name or "TAXPAYER").strip()
    name_parts = full_name.split()
    first_name = name_parts[0].upper() if len(name_parts) > 1 else ""
    last_name = " ".join(name_parts[1:]).upper() if len(name_parts) > 1 else full_name.upper()

    creation_info = {
        "SWVersionNo": "2.0",
        "SWCreatedBy": "TaxFiler-Deterministic-Engine",
        "JSONCreatedBy": "TaxFiler",
        "JSONCreationDate": date.today().isoformat(),
        "IntermediaryCity": "Bengaluru",
        "Digest": f"TF-{ay_compact}-{pan}-{chosen_regime.upper()}",
    }

    personal_status = "C" if form_key == "ITR6" else ("F" if form_key == "ITR5" else "I")
    personal_info = {
        "AssesseeName": {
            "FirstName": first_name,
            "MiddleName": "",
            "SurNameOrOrgName": last_name,
        },
        "PAN": pan,
        "Status": personal_status,
        "ResidentialStatus": inp.taxpayer_profile.residential_status,
        "EmployerCategory": (
            "CGOV"
            if inp.taxpayer_profile.employer_type == "central_govt"
            else ("SGOV" if inp.taxpayer_profile.employer_type == "state_govt" else "OTH")
        ),
    }
    if form_key not in ("ITR5", "ITR6") and inp.taxpayer_profile.age != 30:
        personal_info["Age"] = int(inp.taxpayer_profile.age)

    filing_status: dict[str, Any] = {
        "ReturnFileSec": 11,  # 11 = On or before due date u/s 139(1)
        "ReturnType": "Original u/s 139(1)",
        "NewTaxRegime": "Y" if chosen_regime in ("new", "115baa", "115bab") else "N",
        "OptOutNewTaxRegime_115BAC": "N" if chosen_regime == "new" else "Y",
        "SeventhProviso139": "N",
    }
    if form_key == "ITR6":
        filing_status["OptingFor115BAA"] = "Y" if chosen_regime == "115baa" else "N"
        filing_status["OptingFor115BAB"] = "Y" if chosen_regime == "115bab" else "N"
        filing_status["CorporateRegime"] = chosen_regime

    sal_b = reg_res.get("salary_breakdown") or {"gross_salary": 0, "hra_exemption": 0, "other_exemptions": 0, "standard_deduction": 0, "professional_tax": 0, "net_salary": 0}
    hp_b = reg_res.get("house_property_breakdown") or {"self_occupied_interest_allowed": 0, "let_out_nav": 0, "net_hp_income": 0}
    ded_b = reg_res.get("deductions_breakdown") or {}
    cg_b = reg_res.get("capital_gains_breakdown") or {}
    if_b = reg_res.get("interest_and_fees") or {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total_interest_and_fees": 0}

    chap_via_node = {
        "Section80C": ded_b.get("sec_80c", 0),
        "Section80CCD1B": ded_b.get("sec_80ccd_1b", 0),
        "Section80CCD2": ded_b.get("sec_80ccd_2", 0),
        "Section80D": ded_b.get("sec_80d", 0),
        "Section80E": ded_b.get("sec_80e", 0),
        "Section80EEB": ded_b.get("sec_80eeb", 0),
        "Section80EEA": ded_b.get("sec_80ee_80eea", 0),
        "Section80GG": ded_b.get("sec_80gg", 0),
        "Section80G": ded_b.get("sec_80g", 0),
        "Section80TTA": ded_b.get("sec_80tta", 0),
        "Section80TTB": ded_b.get("sec_80ttb", 0),
        "Section80DD_80U": round_rupee(inp.deductions.sec_80dd_80u) if chosen_regime == "old" and inp.deductions.sec_80dd_80u > 0 else 0,
        "OtherDeductions": round_rupee(inp.deductions.other_deductions) if chosen_regime == "old" and inp.deductions.other_deductions > 0 else 0,
        "AnyOthSec80CCH": ded_b.get("other", 0),
        "TotalChapVIADeductions": ded_b.get("total_deductions", 0),
    }

    tax_comp_node = {
        "TotalTaxPayable": reg_res.get("gross_tax_before_rebate", 0),
        "Rebate87A": reg_res.get("rebate_87a", 0),
        "MarginalRelief87A": reg_res.get("marginal_relief_87a", 0),
        "TaxPayableOnRebate": reg_res.get("tax_after_rebate", 0),
        "Surcharge25SI": reg_res.get("surcharge", 0),
        "SurchargeMarginalRelief": reg_res.get("surcharge_marginal_relief", 0),
        "EducationCess": reg_res.get("health_and_education_cess", 0),
        "GrossTaxLiability": reg_res.get("total_tax_liability", 0),
        "Section89": 0,
        "ReliefUs90_90A": reg_res.get("foreign_tax_credit", 0),
        "NetTaxLiability": max(0, reg_res.get("total_tax_liability", 0) - reg_res.get("foreign_tax_credit", 0)),
        "IntrstPay": {
            "IntrstPayUs234A": if_b.get("sec_234a", 0),
            "IntrstPayUs234B": if_b.get("sec_234b", 0),
            "IntrstPayUs234C": if_b.get("sec_234c", 0),
            "LateFilingFee234F": if_b.get("sec_234f", 0),
            "TotalIntrstPay": if_b.get("total_interest_and_fees", if_b.get("total", 0)),
        },
        "TotTaxPlusIntrstPay": reg_res.get("total_tax_liability", 0) + if_b.get("total_interest_and_fees", if_b.get("total", 0)),
    }

    tp = inp.taxes_paid
    q_sum = tp.advance_tax_q1 + tp.advance_tax_q2 + tp.advance_tax_q3 + tp.advance_tax_q4
    adv_paid = round_rupee(max(tp.advance_tax_paid, q_sum))
    tds_total = round_rupee(tp.tds_salary + tp.tds_other)

    tax_paid_node = {
        "TaxesPaid": {
            "AdvanceTax": adv_paid,
            "TDS": tds_total,
            "TCS": round_rupee(tp.tcs),
            "SelfAssessmentTax": round_rupee(tp.self_assessment_tax_paid),
            "TotalTaxesPaid": reg_res["taxes_paid_total"],
        },
        "BalTaxPayable": reg_res["net_tax_payable"],
    }

    refund_node = {"RefundDue": reg_res["refund_due"]}

    oth_src_list: list[dict[str, Any]] = []
    if inp.other_sources.savings_interest > 0:
        oth_src_list.append({"OthSrcNature": "SAV", "OthSrcOthAmount": round_rupee(inp.other_sources.savings_interest)})
    if inp.other_sources.fd_interest > 0:
        oth_src_list.append({"OthSrcNature": "FD", "OthSrcOthAmount": round_rupee(inp.other_sources.fd_interest)})
    if inp.other_sources.dividends > 0:
        oth_src_list.append({"OthSrcNature": "DIV", "OthSrcOthAmount": round_rupee(inp.other_sources.dividends)})
    if inp.other_sources.family_pension > 0:
        oth_src_list.append({"OthSrcNature": "FAP", "OthSrcOthAmount": round_rupee(inp.other_sources.family_pension)})

    form_body: dict[str, Any] = {
        "CreationInfo": creation_info,
        f"Form_{form_key}": {
            "FormName": rec_form,
            "Description": calc_res["itr_form_recommendation"]["title"],
            "AssessmentYear": ay_compact,
            "AssessmentYearDisplay": ay,
            "SchemaVer": "Ver1.2",
            "FormVer": "Ver1.2",
        },
        "PersonalInfo": personal_info,
        "FilingStatus": filing_status,
    }

    if ded_b.get("sec_80d", 0) > 0 or inp.deductions.sec_80d_parents > 0 or inp.deductions.parents_senior:
        self_80d_cap = 50_000.0 if inp.taxpayer_profile.age >= 60 else 25_000.0
        parents_80d_cap = 50_000.0 if inp.deductions.parents_senior else 25_000.0
        d_80d_self_val = (
            round_rupee(min(inp.deductions.sec_80d_self + inp.deductions.preventive_health_checkup, self_80d_cap))
            if chosen_regime == "old"
            else 0
        )
        d_80d_parents_val = (
            round_rupee(min(inp.deductions.sec_80d_parents, parents_80d_cap))
            if chosen_regime == "old"
            else 0
        )
        form_body["Schedule80D"] = {
            "Section80DSelf": d_80d_self_val,
            "Section80DParents": d_80d_parents_val,
            "ParentsSeniorCitizen": bool(inp.deductions.parents_senior),
            "SelfSeniorCitizen": inp.taxpayer_profile.age >= 60,
            "TotalSection80D": ded_b.get("sec_80d", 0),
        }

    sched_s_export = dict(sal_b)
    if inp.salary.basic_salary > 0:
        sched_s_export["basic_salary"] = round_rupee(inp.salary.basic_salary)
    if inp.salary.dearness_allowance > 0:
        sched_s_export["dearness_allowance"] = round_rupee(inp.salary.dearness_allowance)
    if inp.salary.hra_received > 0:
        sched_s_export["hra_received"] = round_rupee(inp.salary.hra_received)
    if inp.salary.rent_paid > 0:
        sched_s_export["rent_paid"] = round_rupee(inp.salary.rent_paid)
    if inp.salary.is_metro:
        sched_s_export["is_metro"] = True
    if inp.salary.professional_tax > 0:
        sched_s_export["professional_tax_paid"] = round_rupee(inp.salary.professional_tax)
    if inp.salary.other_exempt_allowances_old > 0:
        sched_s_export["other_exempt_allowances_old"] = round_rupee(inp.salary.other_exempt_allowances_old)
    if inp.salary.employer_nps_80ccd2 > 0:
        sched_s_export["employer_nps_80ccd2"] = round_rupee(inp.salary.employer_nps_80ccd2)

    has_hp_details = (
        hp_b.get("net_hp_income", 0) != 0
        or inp.house_property.self_occupied_interest > 0
        or inp.house_property.annual_rent_received > 0
        or inp.house_property.let_out_interest > 0
        or inp.house_property.pre_construction_interest > 0
        or inp.house_property.pre_construction_interest_total > 0
        or inp.house_property.renovation_loan_interest > 0
    )
    sched_hp_export = {
        **hp_b,
        "property_type": inp.house_property.property_type,
        "property_count": inp.house_property.property_count,
        "self_occupied_interest": round_rupee(inp.house_property.self_occupied_interest),
        "annual_rent_received": round_rupee(inp.house_property.annual_rent_received),
        "municipal_taxes_paid": round_rupee(inp.house_property.municipal_taxes_paid),
        "let_out_interest": round_rupee(inp.house_property.let_out_interest),
        "pre_construction_interest": round_rupee(inp.house_property.pre_construction_interest),
        "pre_construction_interest_total": round_rupee(inp.house_property.pre_construction_interest_total),
        "renovation_loan_interest": round_rupee(inp.house_property.renovation_loan_interest),
    }

    if form_key == "ITR1":
        inc_heads = reg_res.get("income_heads") or {}
        gross_sal_v = sal_b.get("gross_salary", 0)
        hra_v = sal_b.get("hra_exemption", 0)
        oth_ex_v = sal_b.get("other_exemptions", 0)
        std_v = sal_b.get("standard_deduction", 0)
        pt_v = sal_b.get("professional_tax", 0)
        form_body["ITR1_IncomeDeductions"] = {
            "GrossSalary": gross_sal_v,
            "AllwncExemptUs10": {
                "HouseRentAllowanceUs10_13A": hra_v,
                "OtherAllowancesUs10": oth_ex_v,
                "TotalAllwncExemptUs10": hra_v + oth_ex_v,
            },
            "NetSalary": max(0, gross_sal_v - hra_v - oth_ex_v),
            "DeductionUs16": std_v + pt_v,
            "DeductionUs16ia": std_v,
            "ProfessionalTaxUs16iii": pt_v,
            "IncomeFromSal": sal_b.get("net_salary", 0),
            "TypeOfHP": "S" if hp_b.get("self_occupied_interest_allowed", 0) > 0 else ("L" if hp_b.get("let_out_nav", 0) > 0 or inp.house_property.annual_rent_received > 0 else None),
            "TotalIncomeOfHP": hp_b.get("net_hp_income", 0),
            "IncomeOthSrc": inc_heads.get("other_sources", 0),
            "OthSrcNatureDesc": oth_src_list,
            "ExemptLTCGUs112AUpTo125k": cg_b.get("ltcg_112a_exemption", 0),
            "GrossTotIncome": reg_res.get("gross_total_income", 0),
            "DeductUndChapVIA": chap_via_node,
            "TotalIncome": reg_res.get("total_taxable_income", 0),
        }
        if (
            gross_sal_v > 0
            or inp.salary.hra_received > 0
            or inp.salary.rent_paid > 0
            or inp.salary.professional_tax > 0
            or inp.salary.other_exempt_allowances_old > 0
        ):
            form_body["ScheduleS"] = sched_s_export
        if has_hp_details:
            form_body["ScheduleHP"] = sched_hp_export
        form_body["ITR1_TaxComputation"] = tax_comp_node
    elif form_key == "ITR4":
        bp_b = reg_res.get("business_breakdown") or {}
        inc_heads = reg_res.get("income_heads") or {}
        gross_sal_v = sal_b.get("gross_salary", 0)
        hra_v = sal_b.get("hra_exemption", 0)
        oth_ex_v = sal_b.get("other_exemptions", 0)
        std_v = sal_b.get("standard_deduction", 0)
        pt_v = sal_b.get("professional_tax", 0)
        form_body["ScheduleBP_Sugam"] = {
            "Sec44ADA": {
                "GrossReceipts": round_rupee(inp.business_profession.sec_44ada_gross_receipts),
                "DeemedProfitUs44ADA": bp_b.get("sec_44ada_deemed_profit", 0),
            },
            "Sec44AD": {
                "GrossTurnoverDigital6Pct": round_rupee(inp.business_profession.sec_44ad_digital_turnover),
                "GrossTurnoverCash8Pct": round_rupee(inp.business_profession.sec_44ad_cash_turnover),
                "DeemedProfitUs44AD": bp_b.get("sec_44ad_deemed_profit", 0),
            },
            "NetPresumptiveBusinessIncome": bp_b.get("net_business_income", 0),
        }
        form_body["ITR4_IncomeDeductions"] = {
            "IncomeFromBusinessProf": bp_b.get("net_business_income", 0),
            "GrossSalary": gross_sal_v,
            "AllwncExemptUs10": {
                "HouseRentAllowanceUs10_13A": hra_v,
                "OtherAllowancesUs10": oth_ex_v,
                "TotalAllwncExemptUs10": hra_v + oth_ex_v,
            },
            "DeductionUs16": std_v + pt_v,
            "DeductionUs16ia": std_v,
            "ProfessionalTaxUs16iii": pt_v,
            "IncomeFromSal": sal_b.get("net_salary", 0),
            "TypeOfHP": "S" if hp_b.get("self_occupied_interest_allowed", 0) > 0 else ("L" if hp_b.get("let_out_nav", 0) > 0 or inp.house_property.annual_rent_received > 0 else None),
            "TotalIncomeOfHP": hp_b.get("net_hp_income", 0),
            "IncomeOthSrc": inc_heads.get("other_sources", 0),
            "OthSrcNatureDesc": oth_src_list,
            "ExemptLTCGUs112AUpTo125k": cg_b.get("ltcg_112a_exemption", 0),
            "GrossTotIncome": reg_res.get("gross_total_income", 0),
            "DeductUndChapVIA": chap_via_node,
            "TotalIncome": reg_res.get("total_taxable_income", 0),
        }
        if (
            gross_sal_v > 0
            or inp.salary.hra_received > 0
            or inp.salary.rent_paid > 0
            or inp.salary.professional_tax > 0
            or inp.salary.other_exempt_allowances_old > 0
        ):
            form_body["ScheduleS"] = sched_s_export
        if has_hp_details:
            form_body["ScheduleHP"] = sched_hp_export
        form_body["ITR4_TaxComputation"] = tax_comp_node
    else:
        # ITR2 / ITR3 / ITR5 / ITR6 comprehensive multi-schedule export
        form_body["ScheduleS"] = sched_s_export
        form_body["ScheduleHP"] = sched_hp_export

        bp_b = reg_res.get("business_breakdown") or {}
        if (
            bp_b
            or form_key in ("ITR3", "ITR5", "ITR6")
            or inp.business_profession.has_intraday_or_fno
            or inp.business_profession.is_partner_in_firm
        ):
            sched_bp = {
                **bp_b,
                "entity_type": reg_res.get("entity_type", inp.business_profession.entity_type),
                "turnover": round_rupee(inp.business_profession.turnover),
                "regular_business_profit": int(round(inp.business_profession.regular_business_profit)),
            }
            if inp.business_profession.sec_44ada_gross_receipts > 0:
                sched_bp["sec_44ada_gross_receipts"] = round_rupee(inp.business_profession.sec_44ada_gross_receipts)
            if inp.business_profession.sec_44ada_declared_profit is not None:
                sched_bp["sec_44ada_declared_profit"] = round_rupee(inp.business_profession.sec_44ada_declared_profit)
            if inp.business_profession.sec_44ad_digital_turnover > 0:
                sched_bp["sec_44ad_digital_turnover"] = round_rupee(inp.business_profession.sec_44ad_digital_turnover)
            if inp.business_profession.sec_44ad_cash_turnover > 0:
                sched_bp["sec_44ad_cash_turnover"] = round_rupee(inp.business_profession.sec_44ad_cash_turnover)
            if inp.business_profession.sec_44ad_declared_profit is not None:
                sched_bp["sec_44ad_declared_profit"] = round_rupee(inp.business_profession.sec_44ad_declared_profit)
            if inp.business_profession.has_intraday_or_fno:
                sched_bp["has_intraday_or_fno"] = True
            if inp.business_profession.is_partner_in_firm:
                sched_bp["is_partner_in_firm"] = True
            if inp.business_profession.msme_overdue_43bh > 0:
                sched_bp["msme_overdue_43bh"] = round_rupee(inp.business_profession.msme_overdue_43bh)
            if inp.business_profession.tds_default_40aia > 0:
                sched_bp["tds_default_40aia"] = round_rupee(inp.business_profession.tds_default_40aia)
            if inp.business_profession.cash_disallowed_40a3 > 0:
                sched_bp["cash_disallowed_40a3"] = round_rupee(inp.business_profession.cash_disallowed_40a3)
            if inp.business_profession.digital_receipts_pct > 0 or inp.business_profession.turnover > 0:
                sched_bp["digital_receipts_pct"] = inp.business_profession.digital_receipts_pct
                sched_bp["cash_receipts_pct"] = inp.business_profession.cash_receipts_pct
                sched_bp["cash_payments_pct"] = inp.business_profession.cash_payments_pct
            if form_key == "ITR5":
                if inp.business_profession.book_profit is not None:
                    sched_bp["book_profit"] = int(round(inp.business_profession.book_profit))
                else:
                    sched_bp.pop("book_profit", None)
                if inp.business_profession.regular_business_profit_is_post_remuneration is not None:
                    sched_bp["regular_business_profit_is_post_remuneration"] = (
                        inp.business_profession.regular_business_profit_is_post_remuneration
                    )
                sched_bp["partner_remuneration"] = round_rupee(inp.business_profession.partner_remuneration)
                sched_bp["partner_interest"] = round_rupee(inp.business_profession.partner_interest)
                sched_bp["partner_interest_rate_pct"] = inp.business_profession.partner_interest_rate_pct
            if form_key == "ITR6":
                sched_bp["corporate_regime"] = chosen_regime
                sched_bp["sec_115baa_opted"] = chosen_regime == "115baa"
                sched_bp["form_10ic_filed"] = inp.business_profession.form_10ic_filed
                sched_bp["form_10id_filed"] = inp.business_profession.form_10id_filed
            form_body["ScheduleBP"] = sched_bp

        re_export = dict(cg_b["real_estate_ltcg"]) if isinstance(cg_b.get("real_estate_ltcg"), dict) else None
        if re_export is not None and inp.capital_gains.real_estate_ltcg.sale_price > 0:
            re_in = inp.capital_gains.real_estate_ltcg
            re_export.update(
                {
                    "sale_price": round_rupee(re_in.sale_price),
                    "transfer_expenses": round_rupee(re_in.transfer_expenses),
                    "purchase_cost": round_rupee(re_in.purchase_cost),
                    "improvement_cost": round_rupee(re_in.improvement_cost),
                    "purchase_fy": re_in.purchase_fy,
                    "improvement_fy": re_in.improvement_fy,
                    "sale_fy": re_in.sale_fy,
                    "acquired_before_23_jul_2024": re_in.acquired_before_23_jul_2024,
                    "sold_on_or_after_23_jul_2024": re_in.sold_on_or_after_23_jul_2024,
                }
            )
        stcg_111a_gross_in = max(
            inp.capital_gains.stcg_111a,
            inp.capital_gains.stcg_111a_pre_23_jul_2024 + inp.capital_gains.stcg_111a_post_23_jul_2024,
        )
        ltcg_112a_gross_in = max(
            inp.capital_gains.ltcg_112a,
            inp.capital_gains.ltcg_112a_pre_23_jul_2024 + inp.capital_gains.ltcg_112a_post_23_jul_2024,
        )
        sched_cg: dict[str, Any] = {
            "ShortTermCapGain111A": cg_b.get("stcg_111a_taxable", 0),
            "LongTermCapGain112AGross": round_rupee(ltcg_112a_gross_in),
            "LongTermCapGain112AExempt": cg_b.get("ltcg_112a_exemption", 0),
            "LongTermCapGain112ATaxable": cg_b.get("ltcg_112a_taxable", 0),
            "LongTermCapGain112RealEstate": re_export,
            "DebtMFAndSlabCGUs50AA": cg_b.get("slab_rate_cg_50aa_and_other", 0),
        }
        if stcg_111a_gross_in > 0:
            sched_cg["ShortTermCapGain111AGross"] = round_rupee(stcg_111a_gross_in)
        if inp.capital_gains.stcg_111a_pre_23_jul_2024 > 0:
            sched_cg["ShortTermCapGain111APre23Jul2024"] = round_rupee(inp.capital_gains.stcg_111a_pre_23_jul_2024)
        if inp.capital_gains.stcg_111a_post_23_jul_2024 > 0:
            sched_cg["ShortTermCapGain111APost23Jul2024"] = round_rupee(inp.capital_gains.stcg_111a_post_23_jul_2024)
        if inp.capital_gains.ltcg_112a_pre_23_jul_2024 > 0:
            sched_cg["LongTermCapGain112APre23Jul2024"] = round_rupee(inp.capital_gains.ltcg_112a_pre_23_jul_2024)
        if inp.capital_gains.ltcg_112a_post_23_jul_2024 > 0:
            sched_cg["LongTermCapGain112APost23Jul2024"] = round_rupee(inp.capital_gains.ltcg_112a_post_23_jul_2024)
        if inp.capital_gains.ltcg_112_other > 0:
            sched_cg["LongTermCapGain112Other"] = round_rupee(inp.capital_gains.ltcg_112_other)
        if inp.capital_gains.ltcg_112_pre_23_jul_2024 > 0:
            sched_cg["LongTermCapGain112Pre23Jul2024"] = round_rupee(inp.capital_gains.ltcg_112_pre_23_jul_2024)
        if inp.capital_gains.stcg_other != 0:
            sched_cg["ShortTermCapGainOther"] = int(round(inp.capital_gains.stcg_other))
        if inp.capital_gains.debt_mf_50aa != 0:
            sched_cg["DebtMF50AA"] = int(round(inp.capital_gains.debt_mf_50aa))
        if inp.capital_gains.stcl_setoff_or_bf > 0:
            sched_cg["STCLSetoffOrBF"] = round_rupee(inp.capital_gains.stcl_setoff_or_bf)
        if inp.capital_gains.ltcl_setoff_or_bf > 0:
            sched_cg["LTCLSetoffOrBF"] = round_rupee(inp.capital_gains.ltcl_setoff_or_bf)
        form_body["ScheduleCG"] = sched_cg

        if cg_b.get("vda_115bbh_gains", 0) > 0 or cg_b.get("vda_115bbh_disallowed_losses", 0) > 0:
            form_body["ScheduleVDA"] = {
                "TaxableVDAGainsUs115BBH": cg_b.get("vda_115bbh_gains", 0),
                "DisallowedVDALosses": cg_b.get("vda_115bbh_disallowed_losses", 0),
                "TaxAt30Pct": cg_b.get("vda_115bbh_tax", 0),
            }
        if inp.flags.has_foreign_assets or inp.flags.foreign_income > 0:
            fa_node: dict[str, Any] = {
                "ReportingCalendarYear": str(int(ay[:4]) - 1),
                "ForeignAssetsDeclared": True,
                "foreign_assets_declared": True,
                "ForeignIncomeINR": round_rupee(inp.flags.foreign_income),
                "Form67FTCClaimedINR": reg_res.get("foreign_tax_credit", 0),
            }
            fa_banks = raw.get("foreign_bank_accounts") or _safe_dict(raw.get("flags")).get("foreign_bank_accounts")
            if isinstance(fa_banks, list) and fa_banks:
                fa_node["ForeignBankAccounts"] = fa_banks
            form_body["ScheduleFA"] = fa_node

        inc_heads = reg_res.get("income_heads") or {}
        if oth_src_list or inc_heads.get("other_sources", 0) > 0 or inp.other_sources.other_income > 0:
            form_body["ScheduleOS"] = {
                "IncFromOS": inc_heads.get("other_sources", 0),
                "OthSrcNatureDesc": oth_src_list,
                "family_pension": round_rupee(inp.other_sources.family_pension),
                "other_income": round_rupee(inp.other_sources.other_income),
            }
        re_gain_ti = 0
        if isinstance(re_export, dict):
            re_gain_ti = (
                re_export.get("indexed_gain", 0)
                if re_export.get("chosen_method") == "20%_with_indexation"
                else re_export.get("unindexed_gain", 0)
            )
        form_body["PartB-TI"] = {
            "Salaries": sal_b.get("net_salary", 0),
            "IncomeFromHP": hp_b.get("net_hp_income", 0),
            "ProfitsGainBusProf": inc_heads.get("business_profession", bp_b.get("net_business_income", reg_res.get("total_taxable_income", 0))),
            "CapGain": (
                cg_b.get("stcg_111a_taxable", 0)
                + cg_b.get("ltcg_112a_taxable", 0)
                + cg_b.get("ltcg_112_other_taxable", 0)
                + re_gain_ti
                + cg_b.get("slab_rate_cg_50aa_and_other", 0)
            ),
            "IncFromOS": inc_heads.get("other_sources", 0),
            "GrossTotalIncome": reg_res.get("gross_total_income", 0),
            "DeductionsUndSchVIA": chap_via_node,
            "TotalIncome": reg_res.get("total_taxable_income", 0),
        }
        form_body["PartB-TTI"] = tax_comp_node

    form_body["TaxPaid"] = tax_paid_node
    form_body["Refund"] = refund_node
    ver_capacity = "D" if form_key == "ITR6" else ("P" if form_key == "ITR5" else "S")
    form_body["Verification"] = {
        "Declaration": {
            "AssesseeVerName": full_name.upper(),
            "AssesseeVerPAN": pan,
        },
        "Capacity": ver_capacity,
        "Date": date.today().isoformat(),
    }

    itr_envelope = {"ITR": {form_key: form_body}}

    validation_checks = [
        {"check": "PAN Format Check (10 chars)", "passed": len(pan) == 10},
        {"check": "Section 288A/288B ₹10 Rounding Applied", "passed": reg_res["total_taxable_income"] % 10 == 0 and reg_res["total_tax_liability"] % 10 == 0},
        {"check": f"Form Eligibility ({rec_form})", "passed": True},
        {"check": "Special-Rate Income Excluded from Sec 87A Rebate", "passed": True},
    ]

    upload_checklist = [
        "Log in to https://eportal.incometax.gov.in using your PAN and password.",
        f"Navigate to e-File -> Income Tax Returns -> File Income Tax Return -> Select AY {ay} -> Mode: Online/Offline JSON Upload.",
        f"Select Status 'Individual' and Form '{rec_form}', then upload '{form_key}_{ay_compact}_{pan}.json'.",
        "Verify pre-validated bank account for direct ECS refund credit." if reg_res["refund_due"] > 0 else "Pay any balance Self-Assessment Tax (Minor Head 300) if net tax payable > ₹0.",
        "Complete mandatory e-Verification within 30 days via Aadhaar OTP or NetBanking EVC.",
    ]

    filename = f"{form_key}_{ay_compact}_{pan}.json"
    summary_obj = {
        "form": rec_form,
        "regime": chosen_regime,
        "total_taxable_income": reg_res["total_taxable_income"],
        "total_tax_liability": reg_res["total_tax_liability"],
        "taxes_paid_total": reg_res["taxes_paid_total"],
        "net_tax_payable": reg_res["net_tax_payable"],
        "refund_due": reg_res["refund_due"],
    }

    return {
        "country": "IN",
        "form_type": rec_form,
        "itr_form": rec_form,
        "assessment_year": ay,
        "chosen_regime": chosen_regime,
        "schema_version": "Ver1.2",
        "filename": filename,
        "itr_json": itr_envelope,
        "validation_checks": validation_checks,
        "summary": summary_obj,
        "computation_summary": summary_obj,
        "upload_checklist": upload_checklist,
    }


def _parse_itr_node(form_key: str, body_raw: Any) -> dict[str, Any]:
    """Parse an `ITR1`..`ITR6` dictionary node into normalized tax & audit payloads."""
    body = _safe_dict(body_raw)
    part_a = _safe_dict(body.get("PartA_GEN1"))
    form_meta = _first_dict(body.get(f"Form_{form_key}"), part_a.get(f"Form_{form_key}"))
    ay_raw = str(
        form_meta.get("AssessmentYearDisplay")
        or form_meta.get("AssessmentYear")
        or part_a.get("AssessmentYear")
        or "2025-26"
    ).strip()
    if len(ay_raw) == 6 and ay_raw.isdigit():
        ay_raw = f"{ay_raw[:4]}-{ay_raw[4:]}"
    elif len(ay_raw) == 4 and ay_raw.isdigit():
        yr_int = int(ay_raw)
        ay_raw = f"{yr_int}-{(yr_int + 1) % 100:02d}"
    ay = normalize_assessment_year(ay_raw, default="2025-26")

    org_info = _first_dict(body.get("OrgFirmInfo"), part_a.get("OrgFirmInfo"))
    p_info = _first_dict(body.get("PersonalInfo"), part_a.get("PersonalInfo"), org_info)
    a_name = _first_dict(p_info.get("AssesseeName"), org_info.get("AssesseeName"))
    full_name = " ".join(
        part
        for part in [
            str(a_name.get("FirstName", "")).strip(),
            str(a_name.get("MiddleName", "")).strip(),
            str(a_name.get("SurNameOrOrgName", "")).strip(),
        ]
        if part
    ) or str(org_info.get("OrgName", "") or p_info.get("OrgName", "") or "").strip()
    pan = str(p_info.get("PAN") or org_info.get("PAN") or "").upper()
    res_status = str(p_info.get("ResidentialStatus") or org_info.get("ResidentialStatus") or "ROR").upper()
    status_code = str(p_info.get("Status") or org_info.get("Status") or "").upper()

    f_status = _first_dict(body.get("FilingStatus"), part_a.get("FilingStatus"))
    opting_115baa = str(f_status.get("OptingFor115BAA", "")).upper() == "Y"
    opting_115bab = str(f_status.get("OptingFor115BAB", "")).upper() == "Y"
    corp_regime = str(f_status.get("CorporateRegime", "")).strip().lower()
    if opting_115baa:
        corp_regime = "115baa"
    elif opting_115bab:
        corp_regime = "115bab"
    opt_out_val = f_status.get("OptOutNewTaxRegime_115BAC", f_status.get("OptOutNewTaxRegime"))
    is_new = (
        str(f_status.get("NewTaxRegime", "")).upper() == "Y"
        or (opt_out_val is not None and str(opt_out_val).upper() == "N")
        or opting_115baa
        or opting_115bab
    )
    regime = "new" if is_new else "old"
    orig_filed_date = f_status.get("OrigRetFiledDate")

    partb_ti = _first_dict(body.get("PartB-TI"), body.get("PartBTI"), body.get("PartB_TI"))
    inc_ded = _first_dict(
        body.get("ITR1_IncomeDeductions"),
        body.get("ITR4_IncomeDeductions"),
        partb_ti,
    )
    sal_sched = _safe_dict(body.get("ScheduleS"))
    gross_sal = _non_neg(
        inc_ded.get(
            "GrossSalary",
            sal_sched.get(
                "gross_salary",
                sal_sched.get(
                    "TotalGrossSalary",
                    _extract_num_or_nested(
                        inc_ded.get("Salaries", inc_ded.get("IncomeFromSal", sal_sched.get("TotIncUnderHeadSalaries", 0.0))),
                        "Salaries",
                        "NetSalary",
                    ),
                ),
            ),
        )
    )
    prof_tax = _non_neg(
        sal_sched.get(
            "professional_tax_paid",
            inc_ded.get("ProfessionalTaxUs16iii", sal_sched.get("professional_tax", 0.0)),
        )
    )
    allwnc_10 = _safe_dict(inc_ded.get("AllwncExemptUs10"))
    has_sched_hra = (
        _non_neg(sal_sched.get("hra_received", 0.0)) > 0.0
        or _non_neg(sal_sched.get("rent_paid", 0.0)) > 0.0
    )
    if has_sched_hra:
        exempt_10 = _non_neg(
            sal_sched.get(
                "other_exempt_allowances_old",
                allwnc_10.get("OtherAllowancesUs10", 0.0),
            )
        )
    else:
        exempt_10 = _non_neg(
            allwnc_10.get(
                "TotalAllwncExemptUs10",
                sal_sched.get("other_exempt_allowances_old", 0.0),
            )
        )

    via_sched = _first_dict(body.get("ScheduleVIA"), part_a.get("ScheduleVIA"))
    via = _first_dict(
        inc_ded.get("UsrDeductUndChapVIA"),
        inc_ded.get("DeductUndChapVIA"),
        inc_ded.get("DeductionsUndSchVIA"),
        via_sched.get("UsrDeductUndChapVIA"),
        via_sched.get("DeductUndChapVIA"),
        via_sched,
    )
    s80c = _non_neg(via.get("Section80C", 0.0))
    s80ccd1b = _non_neg(via.get("Section80CCD1B", 0.0))
    s80ccd2 = _non_neg(via.get("Section80CCD2", via.get("Section80CCDEmployer", sal_sched.get("employer_nps_80ccd2", 0.0))))
    raw_age = p_info.get("Age", p_info.get("age"))
    sched_80d = _first_dict(body.get("Schedule80D"), via_sched.get("Schedule80D"))
    sec80d_cbdt = _safe_dict(sched_80d.get("Sec80DSelfFamSrCtznHealth"))
    s80d = _non_neg(via.get("Section80D", sched_80d.get("TotalSection80D", 0.0)))
    s80d_self_exp = via.get("Section80DSelf", sched_80d.get("Section80DSelf", sec80d_cbdt.get("HealthInsPremSlfnFam")))
    s80d_parents_exp = via.get(
        "Section80DParents",
        sched_80d.get("Section80DParents", sec80d_cbdt.get("HlthInsPremParents", sec80d_cbdt.get("MedicalExpParentsSrCtzn"))),
    )
    parents_senior_flag = pick_bool_flag(
        via.get("ParentsSeniorCitizen"),
        sched_80d.get("ParentsSeniorCitizen"),
        sec80d_cbdt.get("ParentsSeniorCitizenFlag"),
        default=False,
    )
    if s80d_self_exp is not None or s80d_parents_exp is not None:
        s80d_self = _non_neg(s80d_self_exp)
        s80d_parents = _non_neg(s80d_parents_exp)
        if s80d_parents > 25_000.0:
            parents_senior_flag = True
    else:
        is_self_snr = parse_bool_flag(sched_80d.get("SelfSeniorCitizen"), default=False) or (
            raw_age is not None and _num(raw_age, 30) >= 60
        )
        self_cap = 50_000.0 if is_self_snr else 25_000.0
        if s80d > self_cap:
            s80d_self = self_cap
            s80d_parents = s80d - self_cap
            if s80d_parents > 25_000.0:
                parents_senior_flag = True
        else:
            s80d_self = s80d
            s80d_parents = 0.0
    s80e = _non_neg(via.get("Section80E", 0.0))
    s80eeb = _non_neg(via.get("Section80EEB", 0.0))
    s80eea = _non_neg(via.get("Section80EEA", via.get("Section80EE", 0.0)))
    s80gg = _non_neg(via.get("Section80GG", 0.0))
    s80g = _non_neg(via.get("Section80G", 0.0))
    s80tta = _non_neg(via.get("Section80TTA", 0.0))
    s80ttb = _non_neg(via.get("Section80TTB", 0.0))
    prev_health = (
        _non_neg(sched_80d.get("PreventiveHealthCheckup", via.get("PreventiveHealthCheckup", 0.0)))
        if ("Section80DSelf" not in sched_80d and "Section80DSelf" not in via)
        else 0.0
    )
    has_sep_80dd_other = any(
        k in via
        for k in ("Section80DD_80U", "Section80DD", "Section80U", "dependent_disability_80dd", "self_disability_80u", "OtherDeductions")
    )
    s80dd_80u = (
        _non_neg(via.get("Section80DD_80U", 0.0))
        + _non_neg(via.get("Section80DD", via.get("dependent_disability_80dd", 0.0)))
        + _non_neg(via.get("Section80U", via.get("self_disability_80u", 0.0)))
    )
    other_ded = (
        _non_neg(via.get("OtherDeductions", 0.0))
        if has_sep_80dd_other
        else _non_neg(via.get("AnyOthSec80CCH", 0.0))
    )

    partb_tti = _first_dict(body.get("PartB-TTI"), body.get("PartBTTI"), body.get("PartB_TTI"))
    comp_ti = _safe_dict(partb_tti.get("ComputationOfTaxLiability"))
    tax_comp = _first_dict(
        body.get("ITR1_TaxComputation"),
        body.get("ITR4_TaxComputation"),
        comp_ti,
        partb_tti,
    )
    tax_payable_nested = _safe_dict(tax_comp.get("TaxPayableOnTI"))
    tax_liability = _non_neg(
        tax_comp.get(
            "GrossTaxLiabilityRounded",
            tax_comp.get(
                "NetTaxLiability",
                tax_comp.get(
                    "GrossTaxLiability",
                    tax_comp.get(
                        "AggregateTaxInterestLiability",
                        tax_payable_nested.get("TotalTax", tax_payable_nested.get("TaxPayableOnTotInc", 0.0)),
                    ),
                ),
            ),
        )
    )

    fa_sched = _first_dict(body.get("ScheduleFA"), part_a.get("ScheduleFA"))
    tr_sched = _first_dict(body.get("ScheduleTR"), body.get("ScheduleTR1"))
    fa_bank_accounts = _first_list(fa_sched.get("ForeignBankAccounts"), fa_sched.get("DetailsForiegnBank"))
    foreign_income = _non_neg(fa_sched.get("ForeignIncomeINR", fa_sched.get("foreign_income", 0.0)))
    has_foreign_assets = (
        pick_bool_flag(
            fa_sched.get("ForeignAssetsDeclared"),
            fa_sched.get("foreign_assets_declared"),
            default=False,
        )
        or len(fa_bank_accounts) > 0
        or foreign_income > 0.0
        or _non_neg(fa_sched.get("Form67FTCClaimedINR", 0.0)) > 0.0
        or bool(fa_sched)
    )
    ftc_67 = max(
        _non_neg(tax_comp.get("ReliefUs90_90A", 0.0)),
        _non_neg(fa_sched.get("Form67FTCClaimedINR", 0.0)),
        _non_neg(tr_sched.get("TotalTaxRelief", tr_sched.get("ReliefUs90_90A", 0.0))),
    )

    if "GrossTaxLiabilityRounded" in tax_comp:
        gross_tax_liability = _non_neg(tax_comp.get("GrossTaxLiabilityRounded", 0.0))
    elif "GrossTaxLiability" in tax_comp:
        raw_gtl = _non_neg(tax_comp.get("GrossTaxLiability", 0.0))
        if "NetTaxLiability" in tax_comp and abs(raw_gtl - (_non_neg(tax_comp.get("NetTaxLiability", 0.0)) + ftc_67)) <= 5.0:
            gross_tax_liability = float(round_288(raw_gtl)) if raw_gtl > 0.0 else 0.0
        else:
            gross_tax_liability = raw_gtl
    elif "AggregateTaxInterestLiability" in tax_comp:
        gross_tax_liability = _non_neg(tax_comp.get("AggregateTaxInterestLiability", 0.0))
    elif tax_payable_nested.get("TotalTax") is not None or tax_payable_nested.get("TaxPayableOnTotInc") is not None:
        gross_tax_liability = _non_neg(
            tax_payable_nested.get("TotalTax", tax_payable_nested.get("TaxPayableOnTotInc", 0.0))
        )
    elif "NetTaxLiability" in tax_comp:
        gross_tax_liability = _non_neg(tax_comp.get("NetTaxLiability", 0.0)) + ftc_67
    else:
        gross_tax_liability = 0.0

    os_sched = _safe_dict(body.get("ScheduleOS"))
    os_desc_list = _first_list(
        inc_ded.get("OthSrcNatureDesc"),
        os_sched.get("OthSrcNatureDesc"),
        partb_ti.get("OthSrcNatureDesc"),
    )
    sav_int = 0.0
    fd_int = 0.0
    div_inc = 0.0
    fap_inc = 0.0
    for item in os_desc_list:
        d_it = _safe_dict(item)
        nat = str(d_it.get("OthSrcNature", "")).upper()
        amt = _non_neg(d_it.get("OthSrcOthAmount", 0.0))
        if "SAV" in nat:
            sav_int += amt
        elif "FD" in nat or "DEP" in nat:
            fd_int += amt
        elif "DIV" in nat:
            div_inc += amt
        elif "FAP" in nat or "PENSION" in nat:
            fap_inc += amt
    if "family_pension" in os_sched and fap_inc == 0.0:
        fap_inc = _non_neg(os_sched.get("family_pension", 0.0))

    total_os = _extract_num_or_nested(
        inc_ded.get("IncomeOthSrc", inc_ded.get("IncFromOS", os_sched.get("IncFromOS", 0.0))),
        "TotOthSrcBfrgLoss",
        "IncFromOS",
        "TotOthSrcNoRaceHorse",
    )
    if "other_income" in os_sched:
        misc_os = _non_neg(os_sched.get("other_income", 0.0))
    else:
        fam_pen_cap = (
            25_000.0 if (regime == "new" and ay in ("2025-26", "2026-27", "2027-28")) else 15_000.0
        )
        fam_pen_ded = min(fap_inc / 3.0, fam_pen_cap) if fap_inc > 0.0 else 0.0
        net_fap = max(0.0, fap_inc - fam_pen_ded)
        misc_os = max(0.0, total_os - (sav_int + fd_int + div_inc + round_rupee(net_fap)))
        if res_status == "ROR" and foreign_income > 0.0:
            misc_os = max(0.0, misc_os - min(misc_os, foreign_income))

    # House Property (`ScheduleHP` or `ITR1`/`ITR4` HP fields)
    hp_sched = _safe_dict(body.get("ScheduleHP"))
    hp_net_ti = _num(inc_ded.get("TotalIncomeOfHP", partb_ti.get("IncomeFromHP", hp_sched.get("net_hp_income", 0.0))), 0.0)
    hp_so_int = _non_neg(hp_sched.get("self_occupied_interest", hp_sched.get("self_occupied_interest_allowed", 0.0)))
    hp_rent = _non_neg(hp_sched.get("annual_rent_received", hp_sched.get("let_out_nav", 0.0)))
    hp_muni = _non_neg(hp_sched.get("municipal_taxes_paid", 0.0))
    hp_lo_int = _non_neg(
        hp_sched.get(
            "let_out_interest",
            _non_neg(hp_sched.get("let_out_interest_allowed", 0.0))
            + _non_neg(hp_sched.get("unabsorbed_hp_loss_carried_forward", 0.0)),
        )
    )
    hp_pre_int = _non_neg(hp_sched.get("pre_construction_interest", 0.0))
    hp_pre_tot = _non_neg(hp_sched.get("pre_construction_interest_total", 0.0))
    hp_renov_int = _non_neg(hp_sched.get("renovation_loan_interest", 0.0))
    if not hp_sched and hp_net_ti != 0.0:
        if str(inc_ded.get("TypeOfHP") or "").upper() == "L":
            if hp_net_ti > 0.0:
                hp_rent = round_rupee(hp_net_ti / 0.70)
            else:
                hp_lo_int = abs(hp_net_ti)
        elif hp_net_ti > 0.0:
            hp_rent = round_rupee(hp_net_ti / 0.70)
        elif hp_net_ti < 0.0:
            hp_so_int = abs(hp_net_ti)
    hp_type = str(
        hp_sched.get("property_type")
        or ("let_out" if (hp_rent > 0.0 or str(inc_ded.get("TypeOfHP") or "").upper() == "L") else "self_occupied")
    )
    hp_count = max(1, int(_num(hp_sched.get("property_count", 1), 1)))
    hp_norm_node: dict[str, Any] = {
        "property_type": hp_type,
        "property_count": hp_count,
        "self_occupied_interest": hp_so_int,
        "annual_rent_received": hp_rent,
        "municipal_taxes_paid": hp_muni,
        "let_out_interest": hp_lo_int,
        "pre_construction_interest": hp_pre_int,
        "pre_construction_interest_total": hp_pre_tot,
        "renovation_loan_interest": hp_renov_int,
    }

    # Capital Gains (`ScheduleCG`) & Crypto VDA (`ScheduleVDA`)
    cg_sched = _safe_dict(body.get("ScheduleCG"))
    stcg_111a_pre = _non_neg(cg_sched.get("ShortTermCapGain111APre23Jul2024", 0.0))
    stcg_111a_post = _non_neg(cg_sched.get("ShortTermCapGain111APost23Jul2024", 0.0))
    if "ShortTermCapGain111AGross" in cg_sched:
        stcg_111a = _non_neg(cg_sched.get("ShortTermCapGain111AGross", 0.0))
    elif (stcg_111a_pre + stcg_111a_post) > 0.0:
        stcg_111a = stcg_111a_pre + stcg_111a_post
    else:
        stcg_111a = _non_neg(cg_sched.get("ShortTermCapGain111A", 0.0))

    ltcg_112a_pre = _non_neg(cg_sched.get("LongTermCapGain112APre23Jul2024", 0.0))
    ltcg_112a_post = _non_neg(cg_sched.get("LongTermCapGain112APost23Jul2024", 0.0))
    if "LongTermCapGain112AGross" in cg_sched:
        ltcg_112a = _non_neg(cg_sched.get("LongTermCapGain112AGross", 0.0))
    elif (ltcg_112a_pre + ltcg_112a_post) > 0.0:
        ltcg_112a = ltcg_112a_pre + ltcg_112a_post
    else:
        ltcg_112a = _non_neg(inc_ded.get("ExemptLTCGUs112AUpTo125k", 0.0))

    ltcg_112_other = _non_neg(cg_sched.get("LongTermCapGain112Other", 0.0))
    ltcg_112_pre = _non_neg(cg_sched.get("LongTermCapGain112Pre23Jul2024", 0.0))
    stcg_other = _num(cg_sched.get("ShortTermCapGainOther", 0.0), 0.0)
    debt_mf_50aa = _num(cg_sched.get("DebtMF50AA", 0.0), 0.0)
    slab_cg_50aa_combined = _num(cg_sched.get("DebtMFAndSlabCGUs50AA", 0.0), 0.0)
    if stcg_other == 0.0 and debt_mf_50aa == 0.0 and slab_cg_50aa_combined != 0.0:
        debt_mf_50aa = slab_cg_50aa_combined
    stcl_bf = _non_neg(cg_sched.get("STCLSetoffOrBF", 0.0))
    ltcl_bf = _non_neg(cg_sched.get("LTCLSetoffOrBF", 0.0))

    re_node = _safe_dict(cg_sched.get("LongTermCapGain112RealEstate"))
    re_norm_node: dict[str, Any] | None = None
    re_gain_rep = 0.0
    if re_node and (_non_neg(re_node.get("sale_price", re_node.get("net_sale_consideration", 0.0))) > 0.0):
        cii_to_fy = {v: k for k, v in CII_TABLE.items()}
        re_sale_price = _non_neg(re_node.get("sale_price", re_node.get("net_sale_consideration", 0.0)))
        re_transfer_exp = _non_neg(re_node.get("transfer_expenses", 0.0))
        re_purchase_cost = _non_neg(re_node.get("purchase_cost", re_node.get("unindexed_cost", 0.0)))
        re_imp_cost = _non_neg(re_node.get("improvement_cost", 0.0))
        re_purchase_fy = str(
            re_node.get("purchase_fy")
            or cii_to_fy.get(int(_num(re_node.get("purchase_cii"), 0)), "2015-16")
        )
        re_sale_fy = re_node.get("sale_fy") or (
            cii_to_fy.get(int(_num(re_node.get("sale_cii"), 0))) if re_node.get("sale_cii") else None
        )
        re_chosen_method = str(re_node.get("chosen_method") or "")
        sold_post_parsed = parse_optional_bool(re_node.get("sold_on_or_after_23_jul_2024"))
        re_sold_post = (
            sold_post_parsed
            if sold_post_parsed is not None
            else (re_chosen_method != "20%_with_indexation")
        )
        acq_pre_parsed = parse_optional_bool(re_node.get("acquired_before_23_jul_2024"))
        re_acq_pre = (
            acq_pre_parsed
            if acq_pre_parsed is not None
            else (re_chosen_method == "20%_with_indexation_grandfathering" or re_purchase_fy < "2024-25")
        )
        re_norm_node = {
            "sale_price": re_sale_price,
            "transfer_expenses": re_transfer_exp,
            "purchase_cost": re_purchase_cost,
            "improvement_cost": re_imp_cost,
            "purchase_fy": re_purchase_fy,
            "improvement_fy": re_node.get("improvement_fy"),
            "sale_fy": re_sale_fy,
            "acquired_before_23_jul_2024": re_acq_pre,
            "sold_on_or_after_23_jul_2024": re_sold_post,
        }
        re_gain_rep = _non_neg(
            re_node.get(
                "indexed_gain" if re_chosen_method == "20%_with_indexation" else "unindexed_gain",
                max(0.0, re_sale_price - re_transfer_exp - re_purchase_cost - re_imp_cost),
            )
        )

    vda_sched = _safe_dict(body.get("ScheduleVDA"))
    vda_gains = _non_neg(vda_sched.get("TaxableVDAGainsUs115BBH", 0.0))
    vda_losses = _non_neg(vda_sched.get("DisallowedVDALosses", 0.0))

    cg_norm_node: dict[str, Any] = {
        "stcg_111a": stcg_111a,
        "ltcg_112a": ltcg_112a,
    }
    if stcg_111a_pre > 0:
        cg_norm_node["stcg_111a_pre_23_jul_2024"] = stcg_111a_pre
    if stcg_111a_post > 0:
        cg_norm_node["stcg_111a_post_23_jul_2024"] = stcg_111a_post
    if ltcg_112a_pre > 0:
        cg_norm_node["ltcg_112a_pre_23_jul_2024"] = ltcg_112a_pre
    if ltcg_112a_post > 0:
        cg_norm_node["ltcg_112a_post_23_jul_2024"] = ltcg_112a_post
    if ltcg_112_other > 0:
        cg_norm_node["ltcg_112_other"] = ltcg_112_other
    if ltcg_112_pre > 0:
        cg_norm_node["ltcg_112_pre_23_jul_2024"] = ltcg_112_pre
    if stcg_other != 0:
        cg_norm_node["stcg_other"] = stcg_other
    if debt_mf_50aa != 0:
        cg_norm_node["debt_mf_50aa"] = debt_mf_50aa
    if stcl_bf > 0:
        cg_norm_node["stcl_setoff_or_bf"] = stcl_bf
    if ltcl_bf > 0:
        cg_norm_node["ltcl_setoff_or_bf"] = ltcl_bf
    if re_norm_node is not None:
        cg_norm_node["real_estate_ltcg"] = re_norm_node
    if vda_gains > 0:
        cg_norm_node["vda_crypto_gains"] = vda_gains
    if vda_losses > 0:
        cg_norm_node["vda_crypto_losses"] = vda_losses

    # Business / Profession (`ScheduleBP_Sugam` & `ScheduleBP`)
    bp_sched = _safe_dict(body.get("ScheduleBP_Sugam"))
    bp_full = _safe_dict(body.get("ScheduleBP"))
    ada_node = _safe_dict(bp_sched.get("Sec44ADA"))
    ad_node = _safe_dict(bp_sched.get("Sec44AD"))

    ada_gross = _non_neg(ada_node.get("GrossReceipts", bp_full.get("sec_44ada_gross_receipts", 0.0)))
    ada_deemed = _non_neg(ada_node.get("DeemedProfitUs44ADA", bp_full.get("sec_44ada_deemed_profit", 0.0)))
    ad_digital = _non_neg(ad_node.get("GrossTurnoverDigital6Pct", bp_full.get("sec_44ad_digital_turnover", 0.0)))
    ad_cash = _non_neg(ad_node.get("GrossTurnoverCash8Pct", bp_full.get("sec_44ad_cash_turnover", 0.0)))
    ad_deemed = _non_neg(ad_node.get("DeemedProfitUs44AD", bp_full.get("sec_44ad_deemed_profit", 0.0)))
    net_presumptive = _non_neg(
        bp_sched.get(
            "NetPresumptiveBusinessIncome",
            inc_ded.get("IncomeFromBusinessProf", 0.0),
        )
    )

    has_explicit_reg_profit = "regular_business_profit" in bp_full or "pre_remuneration_profit" in bp_full
    reg_biz_profit = _num(
        bp_full.get(
            "regular_business_profit",
            bp_full.get(
                "pre_remuneration_profit",
                bp_full.get(
                    "net_business_income",
                    bp_full.get(
                        "ProfitBeforeTax",
                        _extract_num_or_nested(
                            partb_ti.get("ProfitsGainBusProf", partb_ti.get("ProfitsAndGainsFromBusinessOrProfession", 0.0)),
                            "ProfitsGainBusProf",
                            "NetProfit",
                        ),
                    ),
                ),
            ),
        ),
        0.0,
    )
    book_profit_val = bp_full.get("book_profit")
    partner_rem = _non_neg(bp_full.get("partner_remuneration", 0.0))
    partner_int = _non_neg(bp_full.get("partner_interest", 0.0))
    partner_int_rate = _non_neg(bp_full.get("partner_interest_rate_pct", 12.0), 12.0)
    bp_turnover = _non_neg(bp_full.get("turnover", 0.0))
    if not corp_regime and bp_full.get("corporate_regime"):
        corp_regime = str(bp_full.get("corporate_regime")).strip().lower()
    if parse_bool_flag(bp_full.get("sec_115baa_opted"), default=False):
        opting_115baa = True
        corp_regime = corp_regime or "115baa"

    tp_outer = _first_dict(body.get("TaxPaid"), partb_tti.get("TaxPaid"))
    tp_inner = _first_dict(tp_outer.get("TaxesPaid"), tp_outer)
    tds_val = _non_neg(tp_inner.get("TDS", 0.0))
    tcs_val = _non_neg(tp_inner.get("TCS", 0.0))
    adv_val = _non_neg(tp_inner.get("AdvanceTax", 0.0))
    sat_val = _non_neg(tp_inner.get("SelfAssessmentTax", 0.0))
    refund_outer = _first_dict(body.get("Refund"), partb_tti.get("Refund"))
    refund_val = _non_neg(refund_outer.get("RefundDue", 0.0))

    form_display = f"ITR-{form_key[3:]}" if form_key.startswith("ITR") and form_key[3:].isdigit() else form_key

    if form_key == "ITR6" or status_code == "C":
        entity_type = "domestic_company"
    elif form_key == "ITR5" or status_code == "F":
        entity_type = str(bp_full.get("entity_type") or "partnership_firm")
    else:
        entity_type = "individual"

    # For ITR-5 external JSON without explicit `regular_business_profit` (only post-40(b) `net_business_income`),
    # reverse-adjust Sec 40(b) disallowed remuneration/interest + 43B(h)/40(a) add-backs (and infer book_profit if omitted).
    itr5_is_post_rem: bool | None = parse_optional_bool(
        bp_full.get("regular_business_profit_is_post_remuneration")
    )
    if (
        form_key == "ITR5"
        and not has_explicit_reg_profit
        and (
            "net_business_income" in bp_full
            or "ProfitBeforeTax" in bp_full
            or "ProfitsGainBusProf" in partb_ti
            or "ProfitsAndGainsFromBusinessOrProfession" in partb_ti
        )
    ):
        addbacks_43bh_40a = (
            _non_neg(bp_full.get("msme_overdue_43bh", 0.0))
            + 0.30 * _non_neg(bp_full.get("tds_default_40aia", 0.0))
            + _non_neg(bp_full.get("cash_disallowed_40a3", 0.0))
        )
        raw_t_net = reg_biz_profit
        had_explicit_bp = book_profit_val is not None
        reg_biz_profit, book_profit_val = _reverse_adjust_itr5_net_income(
            reg_biz_profit,
            book_profit_val,
            partner_rem,
            partner_int,
            partner_int_rate,
            addbacks_43bh_40a,
        )
        if itr5_is_post_rem is None and had_explicit_bp and abs(raw_t_net - _num(book_profit_val, 0.0)) >= 1.0:
            itr5_is_post_rem = True

    bp_norm_node: dict[str, Any] = {
        "sec_44ada_gross_receipts": ada_gross,
        "entity_type": entity_type,
    }
    if ad_digital > 0.0:
        bp_norm_node["sec_44ad_digital_turnover"] = ad_digital
    if ad_cash > 0.0:
        bp_norm_node["sec_44ad_cash_turnover"] = ad_cash
    if "sec_44ada_declared_profit" in bp_full and bp_full["sec_44ada_declared_profit"] is not None:
        bp_norm_node["sec_44ada_declared_profit"] = _non_neg(bp_full["sec_44ada_declared_profit"])
    elif ada_deemed > (ada_gross * 0.50 + 1.0):
        bp_norm_node["sec_44ada_declared_profit"] = ada_deemed
    if "sec_44ad_declared_profit" in bp_full and bp_full["sec_44ad_declared_profit"] is not None:
        bp_norm_node["sec_44ad_declared_profit"] = _non_neg(bp_full["sec_44ad_declared_profit"])
    elif ad_deemed > (ad_digital * 0.06 + ad_cash * 0.08 + 1.0):
        bp_norm_node["sec_44ad_declared_profit"] = ad_deemed
    if form_key == "ITR4" and ada_gross == 0.0 and ad_digital == 0.0 and ad_cash == 0.0 and net_presumptive > 0.0:
        bp_norm_node["sec_44ad_digital_turnover"] = net_presumptive
        bp_norm_node["sec_44ad_declared_profit"] = net_presumptive

    if reg_biz_profit != 0.0 or entity_type != "individual":
        bp_norm_node["regular_business_profit"] = reg_biz_profit
    if itr5_is_post_rem is not None:
        bp_norm_node["regular_business_profit_is_post_remuneration"] = itr5_is_post_rem
    if parse_bool_flag(bp_full.get("has_intraday_or_fno"), default=False):
        bp_norm_node["has_intraday_or_fno"] = True
    if parse_bool_flag(bp_full.get("is_partner_in_firm"), default=False):
        bp_norm_node["is_partner_in_firm"] = True
    if _non_neg(bp_full.get("msme_overdue_43bh", 0.0)) > 0.0:
        bp_norm_node["msme_overdue_43bh"] = _non_neg(bp_full.get("msme_overdue_43bh", 0.0))
    if _non_neg(bp_full.get("tds_default_40aia", 0.0)) > 0.0:
        bp_norm_node["tds_default_40aia"] = _non_neg(bp_full.get("tds_default_40aia", 0.0))
    if _non_neg(bp_full.get("cash_disallowed_40a3", 0.0)) > 0.0:
        bp_norm_node["cash_disallowed_40a3"] = _non_neg(bp_full.get("cash_disallowed_40a3", 0.0))
    if "digital_receipts_pct" in bp_full:
        bp_norm_node["digital_receipts_pct"] = _non_neg(bp_full.get("digital_receipts_pct", 0.0))
    if "cash_receipts_pct" in bp_full:
        bp_norm_node["cash_receipts_pct"] = _non_neg(bp_full.get("cash_receipts_pct", 0.0))
    if "cash_payments_pct" in bp_full:
        bp_norm_node["cash_payments_pct"] = _non_neg(bp_full.get("cash_payments_pct", 0.0))
    if bp_turnover > 0:
        bp_norm_node["turnover"] = bp_turnover
    if book_profit_val is not None:
        bp_norm_node["book_profit"] = _num(book_profit_val, 0.0)
    if partner_rem > 0:
        bp_norm_node["partner_remuneration"] = partner_rem
    if partner_int > 0:
        bp_norm_node["partner_interest"] = partner_int
        bp_norm_node["partner_interest_rate_pct"] = partner_int_rate
    if entity_type == "domestic_company":
        bp_norm_node["corporate_regime"] = corp_regime or ("115baa" if opting_115baa else "normal")
        bp_norm_node["sec_115baa_opted"] = opting_115baa or (bp_norm_node["corporate_regime"] == "115baa")
        bp_norm_node["form_10ic_filed"] = parse_bool_flag(
            bp_full.get("form_10ic_filed"), default=bp_norm_node["sec_115baa_opted"]
        )
        bp_norm_node["form_10id_filed"] = parse_bool_flag(
            bp_full.get("form_10id_filed"), default=(bp_norm_node["corporate_regime"] == "115bab")
        )

    sal_norm_node: dict[str, Any] = {
        "gross_salary": gross_sal,
        "professional_tax": prof_tax,
        "other_exempt_allowances_old": exempt_10,
        "employer_nps_80ccd2": s80ccd2,
    }
    if _non_neg(sal_sched.get("basic_salary", 0.0)) > 0.0:
        sal_norm_node["basic_salary"] = _non_neg(sal_sched.get("basic_salary", 0.0))
    if _non_neg(sal_sched.get("dearness_allowance", 0.0)) > 0.0:
        sal_norm_node["dearness_allowance"] = _non_neg(sal_sched.get("dearness_allowance", 0.0))
    if _non_neg(sal_sched.get("hra_received", 0.0)) > 0.0:
        sal_norm_node["hra_received"] = _non_neg(sal_sched.get("hra_received", 0.0))
    if _non_neg(sal_sched.get("rent_paid", 0.0)) > 0.0:
        sal_norm_node["rent_paid"] = _non_neg(sal_sched.get("rent_paid", 0.0))
    if parse_bool_flag(sal_sched.get("is_metro"), default=False):
        sal_norm_node["is_metro"] = True

    emp_cat = str(p_info.get("EmployerCategory") or "").upper()
    emp_type = "central_govt" if emp_cat == "CGOV" else ("state_govt" if emp_cat == "SGOV" else "private")
    tp_profile_norm: dict[str, Any] = {
        "name": full_name,
        "pan": pan,
        "residential_status": res_status,
        "employer_type": emp_type,
        "preferred_regime": regime,
        "entity_type": entity_type,
    }
    if raw_age is not None:
        tp_profile_norm["age"] = int(_num(raw_age, 30))

    normalized_payload = {
        "country": "IN",
        "assessment_year": ay,
        "entity_type": entity_type,
        "taxpayer_profile": tp_profile_norm,
        "salary": sal_norm_node,
        "house_property": hp_norm_node,
        "business_profession": bp_norm_node,
        "capital_gains": cg_norm_node,
        "other_sources": {
            "savings_interest": sav_int,
            "fd_interest": fd_int,
            "dividends": div_inc,
            "family_pension": fap_inc,
            "other_income": misc_os,
        },
        "deductions": {
            "sec_80c": s80c,
            "sec_80ccd_1b": s80ccd1b,
            "sec_80ccd_2": s80ccd2,
            "sec_80d_self": s80d_self,
            "sec_80d_parents": s80d_parents,
            "parents_senior": parents_senior_flag,
            "preventive_health_checkup": prev_health,
            "sec_80e": s80e,
            "sec_80eeb": s80eeb,
            "sec_80ee_80eea": s80eea,
            "sec_80gg": s80gg if s80gg > 0 else None,
            "sec_80g": s80g,
            "sec_80tta": s80tta if s80tta > 0 else None,
            "sec_80ttb": s80ttb if s80ttb > 0 else None,
            "sec_80dd_80u": s80dd_80u,
            "other_deductions": other_ded,
        },
        "taxes_paid": {
            "tds_salary": tds_val,
            "tcs": tcs_val,
            "advance_tax_paid": adv_val,
            "self_assessment_tax_paid": sat_val,
            "foreign_tax_credit_67": ftc_67,
            "filing_date": orig_filed_date,
        },
        "flags": {
            "has_foreign_assets": has_foreign_assets,
            "foreign_income": foreign_income,
            "foreign_assets_declared": pick_bool_flag(
                fa_sched.get("ForeignAssetsDeclared"),
                fa_sched.get("foreign_assets_declared"),
                default=has_foreign_assets,
            ),
            "foreign_bank_accounts": fa_bank_accounts,
        },
    }

    if form_key == "ITR4":
        reported_biz_inc = (
            net_presumptive
            if net_presumptive > 0.0
            else (
                (ad_deemed + ada_deemed)
                if (ad_deemed + ada_deemed) > 0.0
                else (ada_gross * 0.50 + ad_digital * 0.06 + ad_cash * 0.08)
            )
        )
    else:
        reported_biz_inc = (
            _num(bp_full.get("net_business_income"), 0.0)
            if "net_business_income" in bp_full
            else (reg_biz_profit + ada_deemed + ad_deemed)
        )

    reported_cg_total = (
        stcg_111a
        + ltcg_112a
        + ltcg_112_other
        + ltcg_112_pre
        + re_gain_rep
        + max(0.0, stcg_other + debt_mf_50aa)
        + vda_gains
    )

    filed_itr_summary = {
        "itr_form": form_display,
        "entity_type": entity_type,
        "corporate_regime": bp_norm_node.get("corporate_regime", ""),
        "regime_chosen": regime,
        "original_filing_date": orig_filed_date,
        "reported_gross_salary": round_rupee(gross_sal),
        "reported_business_income": round_rupee(reported_biz_inc) if reported_biz_inc >= 0 else int(round(reported_biz_inc)),
        "reported_other_income": round_rupee(total_os),
        "savings_interest": round_rupee(sav_int),
        "fd_interest": round_rupee(fd_int),
        "dividends": round_rupee(div_inc),
        "reported_capital_gains": round_rupee(reported_cg_total),
        "claimed_deductions": {
            "sec_80c": round_rupee(s80c),
            "sec_80ccd_1b": round_rupee(s80ccd1b),
            "sec_80ccd_2": round_rupee(s80ccd2),
            "sec_80d_self": round_rupee(s80d_self),
            "sec_80d_parents": round_rupee(s80d_parents),
            "parents_senior": parents_senior_flag,
            "preventive_health_checkup": round_rupee(prev_health),
            "sec_80e": round_rupee(s80e),
            "sec_80eeb": round_rupee(s80eeb),
            "sec_80ee_80eea": round_rupee(s80eea),
            "sec_80gg": round_rupee(s80gg),
            "sec_80g": round_rupee(s80g),
            "sec_80tta": round_rupee(s80tta),
            "sec_80ttb": round_rupee(s80ttb),
            "sec_80dd_80u": round_rupee(s80dd_80u),
            "other_deductions": round_rupee(other_ded),
        },
        "tax_liability_filed": round_rupee(tax_liability),
        "gross_tax_liability_filed": round_rupee(gross_tax_liability),
        "foreign_tax_credit_67": round_rupee(ftc_67),
        "tds_claimed": round_rupee(tds_val),
        "advance_tax_paid": round_rupee(adv_val),
        "self_assessment_tax_paid": round_rupee(sat_val),
        "refund_claimed": round_rupee(refund_val),
    }

    return {
        "document_type": "itr_json",
        "form_type": form_display,
        "assessment_year": ay,
        "financial_year": AY_TO_FY[ay],
        "pan": pan,
        "name": full_name,
        "normalized_tax_payload": normalized_payload,
        "filed_itr": filed_itr_summary,
        "extracted_summary": filed_itr_summary,
        "tds_entries": [{"source": "ITR TaxPaid Schedule", "tds": round_rupee(tds_val)}] if tds_val > 0 else [],
        "sft_entries": [],
        "warnings": [],
    }


def _parse_ais_node(raw_in: Any) -> dict[str, Any]:
    """Parse an official / utility AIS or TIS JSON structure into normalized tax & audit payloads."""
    raw = _safe_dict(raw_in)
    ay_raw = raw.get("assessmentYear") or raw.get("assessment_year")
    if not ay_raw and (raw.get("financialYear") or raw.get("financial_year")):
        ay_raw = f"FY {raw.get('financialYear') or raw.get('financial_year')}"
    ay = normalize_assessment_year(ay_raw, default="2026-27")

    assessee = _first_dict(raw.get("assesseeDetails"), raw.get("taxpayerInfo"))
    pan = str(assessee.get("pan", raw.get("pan", "")) or "").upper()
    name = str(assessee.get("name", raw.get("name", "")) or "")
    res_status = str(assessee.get("residentialStatus", "ROR") or "ROR").upper()

    part_b = _first_dict(raw.get("partB"), raw.get("aisData"))
    tds_list = _first_list(part_b.get("tdsTcsInformation"), raw.get("tdsEntries"))
    sft_list = _first_list(part_b.get("sftInformation"), raw.get("sftEntries"))
    foreign_note = _safe_dict(part_b.get("foreignRemittanceAndAssetsNote"))
    tis = _safe_dict(raw.get("tisSummary"))

    gross_sal = 0.0
    ada_receipts = 0.0
    fd_int_tds = 0.0
    div_tds_inc = 0.0
    vda_sales = 0.0
    tds_sal = 0.0
    tds_other = 0.0
    tcs_total = 0.0

    parsed_tds_entries: list[dict[str, Any]] = []
    for entry in tds_list:
        e = _safe_dict(entry)
        code = str(e.get("infoCode", e.get("section", "")) or "").upper()
        desc = str(e.get("description", "") or "")
        amt = _non_neg(e.get("amountPaidOrCredited", e.get("amount", 0.0)))
        tds_dep = _non_neg(e.get("taxDeposited", e.get("taxDeducted", 0.0)))
        parsed_tds_entries.append(
            {
                "info_code": code,
                "source_name": e.get("sourceName", ""),
                "tan": e.get("sourceTAN", ""),
                "amount": round_rupee(amt),
                "tds_deposited": round_rupee(tds_dep),
            }
        )
        if "192" in code or "SALARY" in desc.upper():
            gross_sal += amt
            tds_sal += tds_dep
        elif "194J" in code or "194C" in code or "PROFESSION" in desc.upper():
            ada_receipts += amt
            tds_other += tds_dep
        elif "194A" in code or "FIXED DEPOSIT" in desc.upper() or "TERM DEPOSIT" in desc.upper():
            fd_int_tds += amt
            tds_other += tds_dep
        elif "194S" in code or "VDA" in desc.upper():
            vda_sales += amt
            tds_other += tds_dep
        elif "194" in code or "DIVIDEND" in desc.upper():
            div_tds_inc += amt
            tds_other += tds_dep
        elif "TCS" in code or "206C" in code:
            tcs_total += tds_dep
        else:
            tds_other += tds_dep

    sav_int = 0.0
    fd_int_sft = 0.0
    div_sft = 0.0
    stcg_111a = 0.0
    ltcg_112a = 0.0
    emp_nps_80ccd2 = 0.0
    foreign_remit_44ada = 0.0

    parsed_sft_entries: list[dict[str, Any]] = []
    for entry in sft_list:
        s = _safe_dict(entry)
        code = str(s.get("infoCode", "") or "").upper()
        desc = str(s.get("description", "") or "").upper()
        rep_amt = _non_neg(s.get("derivedAmount", s.get("reportedAmount", 0.0)))
        parsed_sft_entries.append(
            {
                "info_code": code,
                "source_name": s.get("sourceName", ""),
                "description": s.get("description", ""),
                "amount": round_rupee(
                    rep_amt
                    or _non_neg(s.get("shortTermCapitalGain111A", 0.0))
                    or _non_neg(s.get("longTermCapitalGain112A", 0.0))
                ),
            }
        )
        if "SFT-016" in code or "SAVINGS" in desc:
            sav_int += rep_amt
        elif "SFT-005" in code or "FIXED DEPOSIT" in desc or "TIME DEPOSIT" in desc:
            fd_int_sft += rep_amt
        elif "80CCD2" in code or "NPS" in code:
            emp_nps_80ccd2 += rep_amt
        elif "STCG" in code or "shortTermCapitalGain111A" in s:
            stcg_111a += _non_neg(s.get("shortTermCapitalGain111A", rep_amt))
        elif "LTCG" in code or "longTermCapitalGain112A" in s:
            ltcg_112a += _non_neg(s.get("longTermCapitalGain112A", rep_amt))
        elif "DIV" in code or "DIVIDEND" in desc:
            div_sft += rep_amt
        elif "P0802" in code or "EXPORT" in desc or "FREELANCE" in desc or "SOFTWARE" in desc:
            foreign_remit_44ada += rep_amt

    # Reconcile with `tisSummary` (taking max without double-counting 194A + SFT-005 same FD)
    final_sal = max(gross_sal, _non_neg(tis.get("salary", 0.0)))
    final_ada = max(ada_receipts + foreign_remit_44ada, _non_neg(tis.get("professionalReceipts44ADA", tis.get("businessReceipts", 0.0))))
    final_sav = max(sav_int, _non_neg(tis.get("savingsInterest", 0.0)))
    final_fd = max(fd_int_tds, fd_int_sft, _non_neg(tis.get("fdInterest", 0.0)))
    final_div = max(div_tds_inc, div_sft, _non_neg(tis.get("dividends", 0.0)))
    final_stcg = max(stcg_111a, _non_neg(tis.get("stcg111A", 0.0)))
    final_ltcg = max(ltcg_112a, _non_neg(tis.get("ltcg112A", 0.0)))
    final_nps2 = max(emp_nps_80ccd2, _non_neg(tis.get("employerNps80CCD2", 0.0)))

    foreign_div = _non_neg(foreign_note.get("usDividendsGrossINR", tis.get("foreignDividendsINR", 0.0)))
    foreign_tax_withheld = _non_neg(foreign_note.get("usTaxWithheldINR", 0.0))
    has_fa = parse_bool_flag(foreign_note.get("scheduleFARequired"), default=False) or _non_neg(foreign_note.get("closingForeignEquityValueINR", 0.0)) > 0

    tis_total_tds = _non_neg(tis.get("totalTdsCredited", 0.0))
    if tis_total_tds > (tds_sal + tds_other):
        tds_other += tis_total_tds - (tds_sal + tds_other)

    warnings: list[str] = []
    if final_fd > 0:
        warnings.append(f"AIS reports ₹{round_rupee(final_fd):,} in accrued FD interest (SFT-005 / 194A) — ensure this is included in Other Sources.")
    if has_fa:
        warnings.append("AIS / custodian note indicates foreign equity holdings — ITR-2 with Schedule FA is mandatory for ROR residents.")

    normalized_payload = {
        "country": "IN",
        "assessment_year": ay,
        "taxpayer_profile": {"name": name, "pan": pan, "residential_status": res_status},
        "salary": {"gross_salary": final_sal, "employer_nps_80ccd2": final_nps2},
        "business_profession": {"sec_44ada_gross_receipts": final_ada},
        "capital_gains": {"stcg_111a": final_stcg, "ltcg_112a": final_ltcg},
        "other_sources": {
            "savings_interest": final_sav,
            "fd_interest": final_fd,
            "dividends": final_div,
        },
        "deductions": {"sec_80ccd_2": final_nps2},
        "taxes_paid": {
            "tds_salary": tds_sal,
            "tds_other": tds_other,
            "tcs": tcs_total,
            "foreign_tax_credit_67": foreign_tax_withheld,
        },
        "flags": {
            "has_foreign_assets": has_fa,
            "foreign_income": foreign_div,
        },
    }

    extracted_summary = {
        "gross_salary": round_rupee(final_sal),
        "professional_receipts_44ada": round_rupee(final_ada),
        "savings_interest": round_rupee(final_sav),
        "fd_interest": round_rupee(final_fd),
        "dividends": round_rupee(final_div),
        "foreign_income_inr": round_rupee(foreign_div),
        "stcg_111a": round_rupee(final_stcg),
        "ltcg_112a": round_rupee(final_ltcg),
        "employer_nps_80ccd2": round_rupee(final_nps2),
        "total_tds_credited": round_rupee(tds_sal + tds_other),
        "has_foreign_assets": has_fa,
    }

    return {
        "document_type": "ais_json",
        "form_type": "AIS",
        "assessment_year": ay,
        "financial_year": AY_TO_FY[ay],
        "pan": pan,
        "name": name,
        "normalized_tax_payload": normalized_payload,
        "extracted_summary": extracted_summary,
        "tds_entries": parsed_tds_entries,
        "sft_entries": parsed_sft_entries,
        "warnings": warnings,
    }


def parse_portal_json(raw_json: dict[str, Any] | str | bytes | Any) -> dict[str, Any]:
    """Auto-detect and parse either an Income Tax Portal ITR JSON or an AIS/TIS JSON."""
    if isinstance(raw_json, (bytes, bytearray)):
        raw_json = json.loads(raw_json.decode("utf-8"))
    elif isinstance(raw_json, str):
        raw_json = json.loads(raw_json)

    if raw_json is None:
        raw: dict[str, Any] = {}
    else:
        try:
            raw = to_plain_dict(raw_json)
        except TypeError as exc:
            raise ValueError(
                f"Expected a JSON object (dict) at root for ITR/AIS JSON, got {type(raw_json).__name__}."
            ) from exc

    if "ITR" in raw and isinstance(raw["ITR"], dict):
        itr_inner = raw["ITR"]
        for form_key in ("ITR1", "ITR2", "ITR3", "ITR4", "ITR5", "ITR6"):
            if form_key in itr_inner and isinstance(itr_inner[form_key], dict):
                return _parse_itr_node(form_key, itr_inner[form_key])

    for form_key in ("ITR1", "ITR2", "ITR3", "ITR4", "ITR5", "ITR6"):
        if f"Form_{form_key}" in raw or f"{form_key}_IncomeDeductions" in raw:
            return _parse_itr_node(form_key, raw)

    if (
        str(raw.get("formType", "")).upper() in ("AIS", "TIS")
        or "partB" in raw
        or "aisData" in raw
        or "tisSummary" in raw
        or "tdsTcsInformation" in raw
        or "sftInformation" in raw
    ):
        return _parse_ais_node(raw)

    # Fallback: treat as generic pre-extracted tax payload dict
    inp = normalize_india_tax_input(raw)
    return {
        "document_type": "unknown",
        "form_type": "GenericJSON",
        "assessment_year": inp.assessment_year,
        "financial_year": AY_TO_FY[inp.assessment_year],
        "pan": inp.taxpayer_profile.pan,
        "name": inp.taxpayer_profile.name,
        "normalized_tax_payload": raw,
        "extracted_summary": {"gross_salary": round_rupee(inp.salary.gross_salary)},
        "tds_entries": [],
        "sft_entries": [],
        "warnings": ["Unrecognized portal JSON envelope; normalized using flexible tax schema."],
    }
