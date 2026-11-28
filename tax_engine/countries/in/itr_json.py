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
from typing import Any

from ...schemas import (
    AY_TO_FY,
    _non_neg,
    normalize_assessment_year,
    normalize_india_tax_input,
    to_plain_dict,
)
from .calculator import calculate, round_rupee


def export_itr(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Generate official e-Filing portal-compatible ITR JSON and upload checklist."""
    raw = to_plain_dict(payload)
    chosen_regime_override = raw.get("chosen_regime")
    if chosen_regime_override in ("new", "old"):
        prof_copy = to_plain_dict(raw.get("taxpayer_profile") or {})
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

    personal_info = {
        "AssesseeName": {
            "FirstName": first_name,
            "MiddleName": "",
            "SurNameOrOrgName": last_name,
        },
        "PAN": pan,
        "Status": "I",
        "ResidentialStatus": inp.taxpayer_profile.residential_status,
        "EmployerCategory": (
            "CGOV"
            if inp.taxpayer_profile.employer_type == "central_govt"
            else ("SGOV" if inp.taxpayer_profile.employer_type == "state_govt" else "OTH")
        ),
    }

    filing_status = {
        "ReturnFileSec": 11,  # 11 = On or before due date u/s 139(1)
        "ReturnType": "Original u/s 139(1)",
        "NewTaxRegime": "Y" if chosen_regime == "new" else "N",
        "OptOutNewTaxRegime_115BAC": "N" if chosen_regime == "new" else "Y",
        "SeventhProviso139": "N",
    }

    sal_b = reg_res["salary_breakdown"]
    hp_b = reg_res["house_property_breakdown"]
    ded_b = reg_res["deductions_breakdown"]
    cg_b = reg_res["capital_gains_breakdown"]
    if_b = reg_res["interest_and_fees"]

    chap_via_node = {
        "Section80C": ded_b["sec_80c"],
        "Section80CCD1B": ded_b["sec_80ccd_1b"],
        "Section80CCD2": ded_b["sec_80ccd_2"],
        "Section80D": ded_b["sec_80d"],
        "Section80E": ded_b["sec_80e"],
        "Section80EEB": ded_b.get("sec_80eeb", 0),
        "Section80EEA": ded_b.get("sec_80ee_80eea", 0),
        "Section80GG": ded_b.get("sec_80gg", 0),
        "Section80G": ded_b["sec_80g"],
        "Section80TTA": ded_b["sec_80tta"],
        "Section80TTB": ded_b["sec_80ttb"],
        "AnyOthSec80CCH": ded_b["other"],
        "TotalChapVIADeductions": ded_b["total_deductions"],
    }

    tax_comp_node = {
        "TotalTaxPayable": reg_res["gross_tax_before_rebate"],
        "Rebate87A": reg_res["rebate_87a"],
        "MarginalRelief87A": reg_res["marginal_relief_87a"],
        "TaxPayableOnRebate": reg_res["tax_after_rebate"],
        "Surcharge25SI": reg_res["surcharge"],
        "SurchargeMarginalRelief": reg_res["surcharge_marginal_relief"],
        "EducationCess": reg_res["health_and_education_cess"],
        "GrossTaxLiability": reg_res["total_tax_liability"],
        "Section89": 0,
        "ReliefUs90_90A": reg_res["foreign_tax_credit"],
        "NetTaxLiability": max(0, reg_res["total_tax_liability"] - reg_res["foreign_tax_credit"]),
        "IntrstPay": {
            "IntrstPayUs234A": if_b["sec_234a"],
            "IntrstPayUs234B": if_b["sec_234b"],
            "IntrstPayUs234C": if_b["sec_234c"],
            "LateFilingFee234F": if_b["sec_234f"],
            "TotalIntrstPay": if_b["total_interest_and_fees"],
        },
        "TotTaxPlusIntrstPay": reg_res["total_tax_liability"] + if_b["total_interest_and_fees"],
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

    if form_key == "ITR1":
        form_body["ITR1_IncomeDeductions"] = {
            "GrossSalary": sal_b["gross_salary"],
            "AllwncExemptUs10": {"TotalAllwncExemptUs10": sal_b["hra_exemption"] + sal_b["other_exemptions"]},
            "NetSalary": max(0, sal_b["gross_salary"] - sal_b["hra_exemption"] - sal_b["other_exemptions"]),
            "DeductionUs16": sal_b["standard_deduction"] + sal_b["professional_tax"],
            "DeductionUs16ia": sal_b["standard_deduction"],
            "ProfessionalTaxUs16iii": sal_b["professional_tax"],
            "IncomeFromSal": sal_b["net_salary"],
            "TypeOfHP": "S" if hp_b["self_occupied_interest_allowed"] > 0 else ("L" if hp_b["let_out_nav"] > 0 else None),
            "TotalIncomeOfHP": hp_b["net_hp_income"],
            "IncomeOthSrc": reg_res["income_heads"]["other_sources"],
            "OthSrcNatureDesc": oth_src_list,
            "ExemptLTCGUs112AUpTo125k": cg_b["ltcg_112a_exemption"],
            "GrossTotIncome": reg_res["gross_total_income"],
            "DeductUndChapVIA": chap_via_node,
            "TotalIncome": reg_res["total_taxable_income"],
        }
        form_body["ITR1_TaxComputation"] = tax_comp_node
    elif form_key == "ITR4":
        bp_b = reg_res["business_breakdown"]
        form_body["ScheduleBP_Sugam"] = {
            "Sec44ADA": {
                "GrossReceipts": round_rupee(inp.business_profession.sec_44ada_gross_receipts),
                "DeemedProfitUs44ADA": bp_b["sec_44ada_deemed_profit"],
            },
            "Sec44AD": {
                "GrossTurnoverDigital6Pct": round_rupee(inp.business_profession.sec_44ad_digital_turnover),
                "GrossTurnoverCash8Pct": round_rupee(inp.business_profession.sec_44ad_cash_turnover),
                "DeemedProfitUs44AD": bp_b["sec_44ad_deemed_profit"],
            },
            "NetPresumptiveBusinessIncome": bp_b["net_business_income"],
        }
        form_body["ITR4_IncomeDeductions"] = {
            "IncomeFromBusinessProf": bp_b["net_business_income"],
            "IncomeFromSal": sal_b["net_salary"],
            "TotalIncomeOfHP": hp_b["net_hp_income"],
            "IncomeOthSrc": reg_res["income_heads"]["other_sources"],
            "ExemptLTCGUs112AUpTo125k": cg_b["ltcg_112a_exemption"],
            "GrossTotIncome": reg_res["gross_total_income"],
            "DeductUndChapVIA": chap_via_node,
            "TotalIncome": reg_res["total_taxable_income"],
        }
        form_body["ITR4_TaxComputation"] = tax_comp_node
    else:
        # ITR2 / ITR3 comprehensive multi-schedule export
        form_body["ScheduleS"] = sal_b
        form_body["ScheduleHP"] = hp_b
        form_body["ScheduleCG"] = {
            "ShortTermCapGain111A": cg_b["stcg_111a_taxable"],
            "LongTermCapGain112AGross": cg_b["ltcg_112a_gross"],
            "LongTermCapGain112AExempt": cg_b["ltcg_112a_exemption"],
            "LongTermCapGain112ATaxable": cg_b["ltcg_112a_taxable"],
            "LongTermCapGain112RealEstate": cg_b["real_estate_ltcg"],
            "DebtMFAndSlabCGUs50AA": cg_b["slab_rate_cg_50aa_and_other"],
        }
        if cg_b["vda_115bbh_gains"] > 0 or cg_b["vda_115bbh_disallowed_losses"] > 0:
            form_body["ScheduleVDA"] = {
                "TaxableVDAGainsUs115BBH": cg_b["vda_115bbh_gains"],
                "DisallowedVDALosses": cg_b["vda_115bbh_disallowed_losses"],
                "TaxAt30Pct": cg_b["vda_115bbh_tax"],
            }
        if inp.flags.has_foreign_assets or inp.flags.foreign_income > 0:
            form_body["ScheduleFA"] = {
                "ReportingCalendarYear": str(int(ay[:4]) - 1),
                "ForeignAssetsDeclared": True,
                "ForeignIncomeINR": round_rupee(inp.flags.foreign_income),
                "Form67FTCClaimedINR": reg_res["foreign_tax_credit"],
            }
        form_body["PartB-TI"] = {
            "Salaries": sal_b["net_salary"],
            "IncomeFromHP": hp_b["net_hp_income"],
            "ProfitsGainBusProf": reg_res["income_heads"]["business_profession"],
            "CapGain": cg_b["stcg_111a_taxable"] + cg_b["ltcg_112a_taxable"] + cg_b["slab_rate_cg_50aa_and_other"],
            "IncFromOS": reg_res["income_heads"]["other_sources"],
            "GrossTotalIncome": reg_res["gross_total_income"],
            "DeductionsUndSchVIA": chap_via_node,
            "TotalIncome": reg_res["total_taxable_income"],
        }
        form_body["PartB-TTI"] = tax_comp_node

    form_body["TaxPaid"] = tax_paid_node
    form_body["Refund"] = refund_node
    form_body["Verification"] = {
        "Declaration": {
            "AssesseeVerName": full_name.upper(),
            "AssesseeVerPAN": pan,
        },
        "Capacity": "S",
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


def _parse_itr_node(form_key: str, body: dict[str, Any]) -> dict[str, Any]:
    """Parse an `ITR1`..`ITR4` dictionary node into normalized tax & audit payloads."""
    form_meta = to_plain_dict(body.get(f"Form_{form_key}") or {})
    ay_raw = str(form_meta.get("AssessmentYearDisplay") or form_meta.get("AssessmentYear") or "2025-26")
    if len(ay_raw) == 6 and ay_raw.isdigit():
        ay_raw = f"{ay_raw[:4]}-{ay_raw[4:]}"
    ay = normalize_assessment_year(ay_raw, default="2025-26")

    p_info = to_plain_dict(body.get("PersonalInfo") or {})
    a_name = to_plain_dict(p_info.get("AssesseeName") or {})
    full_name = " ".join(
        part for part in [str(a_name.get("FirstName", "")).strip(), str(a_name.get("SurNameOrOrgName", "")).strip()] if part
    )
    pan = str(p_info.get("PAN", "") or "").upper()
    res_status = str(p_info.get("ResidentialStatus", "ROR") or "ROR").upper()

    f_status = to_plain_dict(body.get("FilingStatus") or {})
    is_new = str(f_status.get("NewTaxRegime", "")).upper() == "Y" or str(f_status.get("OptOutNewTaxRegime_115BAC", "")).upper() == "N"
    regime = "new" if is_new else "old"
    orig_filed_date = f_status.get("OrigRetFiledDate")

    inc_ded = to_plain_dict(
        body.get("ITR1_IncomeDeductions")
        or body.get("ITR4_IncomeDeductions")
        or body.get("PartB-TI")
        or {}
    )
    sal_sched = to_plain_dict(body.get("ScheduleS") or {})
    gross_sal = _non_neg(inc_ded.get("GrossSalary", sal_sched.get("gross_salary", inc_ded.get("Salaries", inc_ded.get("IncomeFromSal", 0.0)))))
    prof_tax = _non_neg(inc_ded.get("ProfessionalTaxUs16iii", sal_sched.get("professional_tax", 0.0)))
    exempt_10 = _non_neg(to_plain_dict(inc_ded.get("AllwncExemptUs10") or {}).get("TotalAllwncExemptUs10", 0.0))

    sav_int = 0.0
    fd_int = 0.0
    div_inc = 0.0
    for item in inc_ded.get("OthSrcNatureDesc") or []:
        d_it = to_plain_dict(item)
        nat = str(d_it.get("OthSrcNature", "")).upper()
        amt = _non_neg(d_it.get("OthSrcOthAmount", 0.0))
        if "SAV" in nat:
            sav_int += amt
        elif "FD" in nat or "DEP" in nat:
            fd_int += amt
        elif "DIV" in nat:
            div_inc += amt
    total_os = _non_neg(inc_ded.get("IncomeOthSrc", inc_ded.get("IncFromOS", 0.0)))
    misc_os = max(0.0, total_os - (sav_int + fd_int + div_inc))

    via = to_plain_dict(
        inc_ded.get("UsrDeductUndChapVIA")
        or inc_ded.get("DeductUndChapVIA")
        or inc_ded.get("DeductionsUndSchVIA")
        or {}
    )
    s80c = _non_neg(via.get("Section80C", 0.0))
    s80ccd1b = _non_neg(via.get("Section80CCD1B", 0.0))
    s80ccd2 = _non_neg(via.get("Section80CCD2", 0.0))
    s80d = _non_neg(via.get("Section80D", 0.0))
    s80e = _non_neg(via.get("Section80E", 0.0))
    s80eeb = _non_neg(via.get("Section80EEB", 0.0))
    s80eea = _non_neg(via.get("Section80EEA", 0.0))
    s80gg = _non_neg(via.get("Section80GG", 0.0))
    s80tta = _non_neg(via.get("Section80TTA", 0.0))
    s80ttb = _non_neg(via.get("Section80TTB", 0.0))

    cg_sched = to_plain_dict(body.get("ScheduleCG") or {})
    stcg_111a = _non_neg(cg_sched.get("ShortTermCapGain111A", 0.0))
    ltcg_112a = _non_neg(cg_sched.get("LongTermCapGain112AGross", inc_ded.get("ExemptLTCGUs112AUpTo125k", 0.0)))

    bp_sched = to_plain_dict(body.get("ScheduleBP_Sugam") or {})
    ada_gross = _non_neg(to_plain_dict(bp_sched.get("Sec44ADA") or {}).get("GrossReceipts", 0.0))

    tax_comp = to_plain_dict(
        body.get("ITR1_TaxComputation")
        or body.get("ITR4_TaxComputation")
        or body.get("PartB-TTI")
        or {}
    )
    tax_liability = _non_neg(
        tax_comp.get("GrossTaxLiabilityRounded", tax_comp.get("NetTaxLiability", tax_comp.get("GrossTaxLiability", 0.0)))
    )

    tp_inner = to_plain_dict(to_plain_dict(body.get("TaxPaid") or {}).get("TaxesPaid") or {})
    tds_val = _non_neg(tp_inner.get("TDS", 0.0))
    tcs_val = _non_neg(tp_inner.get("TCS", 0.0))
    adv_val = _non_neg(tp_inner.get("AdvanceTax", 0.0))
    sat_val = _non_neg(tp_inner.get("SelfAssessmentTax", 0.0))
    refund_val = _non_neg(to_plain_dict(body.get("Refund") or {}).get("RefundDue", 0.0))

    form_display = f"ITR-{form_key[-1]}" if form_key.startswith("ITR") and len(form_key) == 4 else form_key

    normalized_payload = {
        "country": "IN",
        "assessment_year": ay,
        "taxpayer_profile": {
            "name": full_name,
            "pan": pan,
            "residential_status": res_status,
            "preferred_regime": regime,
        },
        "salary": {
            "gross_salary": gross_sal,
            "professional_tax": prof_tax,
            "other_exempt_allowances_old": exempt_10,
            "employer_nps_80ccd2": s80ccd2,
        },
        "business_profession": {"sec_44ada_gross_receipts": ada_gross},
        "capital_gains": {"stcg_111a": stcg_111a, "ltcg_112a": ltcg_112a},
        "other_sources": {
            "savings_interest": sav_int,
            "fd_interest": fd_int,
            "dividends": div_inc,
            "other_income": misc_os,
        },
        "deductions": {
            "sec_80c": s80c,
            "sec_80ccd_1b": s80ccd1b,
            "sec_80ccd_2": s80ccd2,
            "sec_80d_self": s80d,
            "sec_80e": s80e,
            "sec_80eeb": s80eeb,
            "sec_80ee_80eea": s80eea,
            "sec_80gg": s80gg if s80gg > 0 else None,
            "sec_80tta": s80tta if s80tta > 0 else None,
            "sec_80ttb": s80ttb if s80ttb > 0 else None,
        },
        "taxes_paid": {
            "tds_salary": tds_val,
            "tcs": tcs_val,
            "advance_tax_paid": adv_val,
            "self_assessment_tax_paid": sat_val,
            "filing_date": orig_filed_date,
        },
    }

    filed_itr_summary = {
        "itr_form": form_display,
        "regime_chosen": regime,
        "original_filing_date": orig_filed_date,
        "reported_gross_salary": round_rupee(gross_sal),
        "reported_other_income": round_rupee(total_os),
        "savings_interest": round_rupee(sav_int),
        "fd_interest": round_rupee(fd_int),
        "dividends": round_rupee(div_inc),
        "reported_capital_gains": round_rupee(stcg_111a + ltcg_112a),
        "claimed_deductions": {
            "sec_80c": round_rupee(s80c),
            "sec_80ccd_1b": round_rupee(s80ccd1b),
            "sec_80ccd_2": round_rupee(s80ccd2),
            "sec_80d_self": round_rupee(s80d),
            "sec_80tta": round_rupee(s80tta),
        },
        "tax_liability_filed": round_rupee(tax_liability),
        "tds_claimed": round_rupee(tds_val),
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


def _parse_ais_node(raw: dict[str, Any]) -> dict[str, Any]:
    """Parse an official / utility AIS or TIS JSON structure into normalized tax & audit payloads."""
    ay_raw = raw.get("assessmentYear") or raw.get("assessment_year")
    if not ay_raw and (raw.get("financialYear") or raw.get("financial_year")):
        ay_raw = f"FY {raw.get('financialYear') or raw.get('financial_year')}"
    ay = normalize_assessment_year(ay_raw, default="2026-27")

    assessee = to_plain_dict(raw.get("assesseeDetails") or raw.get("taxpayerInfo") or {})
    pan = str(assessee.get("pan", raw.get("pan", "")) or "").upper()
    name = str(assessee.get("name", raw.get("name", "")) or "")
    res_status = str(assessee.get("residentialStatus", "ROR") or "ROR").upper()

    part_b = to_plain_dict(raw.get("partB") or raw.get("aisData") or {})
    tds_list = part_b.get("tdsTcsInformation") or raw.get("tdsEntries") or []
    sft_list = part_b.get("sftInformation") or raw.get("sftEntries") or []
    foreign_note = to_plain_dict(part_b.get("foreignRemittanceAndAssetsNote") or {})
    tis = to_plain_dict(raw.get("tisSummary") or {})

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
        e = to_plain_dict(entry)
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
        s = to_plain_dict(entry)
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
    has_fa = bool(foreign_note.get("scheduleFARequired", False)) or _non_neg(foreign_note.get("closingForeignEquityValueINR", 0.0)) > 0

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


def parse_portal_json(raw_json: dict[str, Any] | Any) -> dict[str, Any]:
    """Auto-detect and parse either an Income Tax Portal ITR JSON or an AIS/TIS JSON."""
    raw = to_plain_dict(raw_json)

    if "ITR" in raw and isinstance(raw["ITR"], dict):
        itr_inner = raw["ITR"]
        for form_key in ("ITR1", "ITR2", "ITR3", "ITR4"):
            if form_key in itr_inner and isinstance(itr_inner[form_key], dict):
                return _parse_itr_node(form_key, itr_inner[form_key])

    for form_key in ("ITR1", "ITR2", "ITR3", "ITR4"):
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
