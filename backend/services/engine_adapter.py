"""Bidirectional adapter between TaxFiler REST API payloads and `tax_engine`."""

from __future__ import annotations

import copy
from typing import Any, Dict, List

from backend.services.document_scanner import parse_indian_number, parse_tax_document


def _f(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    return parse_indian_number(val)


def _strip_none(d: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None}


def _pick_nz(*vals: Any, default: float = 0.0) -> float:
    """Return the first numeric value that is non-None and != 0.0 (preserves negative losses)."""
    for v in vals:
        if v is None or isinstance(v, (bool, dict, list)):
            continue
        num = parse_indian_number(v)
        if num != 0.0:
            return num
    return default


def _merge_nz(primary: Dict[str, Any], secondary: Dict[str, Any]) -> Dict[str, Any]:
    """Copy `primary` and fill keys missing or empty/zero from non-zero/non-empty `secondary` values."""
    out = dict(primary)
    for k, v in secondary.items():
        if v is None or v == "":
            continue
        cur = out.get(k)
        if cur is None or cur == "" or (isinstance(cur, (int, float)) and not isinstance(cur, bool) and cur == 0.0):
            out[k] = v
    return out


def to_engine_calc_payload(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Translate canonical REST TaxPayload (or flat keys) into `tax_engine` exact schema."""
    data = _strip_none(copy.deepcopy(raw or {}))
    country = str(data.get("country") or "IN").strip().upper()
    data["country"] = country

    prof = _strip_none(dict(data.get("taxpayer_profile") or {}))
    sal_raw = data.get("salary")
    sal = _strip_none(dict(sal_raw)) if isinstance(sal_raw, dict) else {"gross_salary": _f(sal_raw)}
    hp = _strip_none(dict(data.get("house_property") or {}))
    bp = _strip_none(dict(data.get("business_profession") or {}))
    biz = _strip_none(dict(data.get("business") or {}))
    if biz:
        bp = _merge_nz(bp, biz)
    cg = _strip_none(dict(data.get("capital_gains") or {}))
    oi = _strip_none(dict(data.get("other_income") or {}))
    osrc = _strip_none(dict(data.get("other_sources") or {}))
    ded = _strip_none(dict(data.get("deductions") or {}))
    tp = _strip_none(dict(data.get("taxes_paid") or {}))
    flags = _strip_none(dict(data.get("flags") or {}))

    if country == "AU":
        fy = str(
            data.get("fy")
            or data.get("financial_year")
            or data.get("assessment_year")
            or "2025-26"
        ).strip()
        if fy not in ("2024-25", "2025-26"):
            fy = "2025-26"

        inc = _strip_none(dict(data.get("income") or {}))
        ci = _strip_none(dict(data.get("company_income") or {}))

        entity_type = (
            data.get("entity_type")
            or prof.get("entity_type")
            or bp.get("entity_type")
            or ("company" if ci else "individual")
        )
        prof["entity_type"] = entity_type
        if prof.get("residency_status"):
            prof["residency_status"] = str(prof["residency_status"]).strip().lower()
        elif str(prof.get("residential_status") or "").upper() in ("", "ROR"):
            prof["residential_status"] = "resident"
            prof["residency_status"] = "resident"
        else:
            prof["residency_status"] = str(prof["residential_status"]).strip().lower()

        merged_os = _merge_nz(oi, osrc)
        sal["gross_salary"] = _pick_nz(sal.get("gross_salary"), inc.get("salary_wages"), data.get("gross_salary"), data.get("salary_wages"))
        sal["employer_sg_super"] = _pick_nz(sal.get("employer_sg_super"), ded.get("employer_sg_super"), data.get("employer_sg_super"))
        merged_os["bank_interest"] = _pick_nz(merged_os.get("bank_interest"), merged_os.get("savings_interest"), inc.get("bank_interest"), data.get("bank_interest"))
        merged_os["franked_dividends"] = _pick_nz(merged_os.get("franked_dividends"), inc.get("franked_dividend_cash"), data.get("franked_dividends"))
        merged_os["franking_credits"] = _pick_nz(merged_os.get("franking_credits"), inc.get("franking_credits"), data.get("franking_credits"))
        merged_os["unfranked_dividends"] = _pick_nz(merged_os.get("unfranked_dividends"), merged_os.get("dividends"), inc.get("unfranked_dividends"), data.get("unfranked_dividends"))
        merged_os["other_taxable_income"] = _pick_nz(merged_os.get("other_taxable_income"), merged_os.get("other_income"), inc.get("other_income"))
        merged_os["net_rental_income"] = _pick_nz(merged_os.get("net_rental_income"), inc.get("net_rental_income"), hp.get("net_rental_income"), data.get("net_rental_income"))
        cg["au_ltcg_gross"] = _pick_nz(cg.get("au_ltcg_gross"), cg.get("ltcg_gross"), inc.get("gross_long_term_capital_gains"), cg.get("ltcg_112a_post_jul23"), cg.get("ltcg_112a"), data.get("au_ltcg_gross"))
        cg["au_stcg_gross"] = _pick_nz(cg.get("au_stcg_gross"), cg.get("stcg_gross"), inc.get("short_term_capital_gains"), cg.get("stcg_111a_post_jul23"), cg.get("stcg_111a"), data.get("au_stcg_gross"))
        cg["capital_losses"] = _pick_nz(cg.get("capital_losses"), inc.get("capital_losses"), data.get("capital_losses"))
        ded["self_education"] = _pick_nz(ded.get("self_education"), ded.get("self_education_expenses"), data.get("self_education"))
        ded["personal_super_contribution"] = _pick_nz(ded.get("personal_super_contribution"), ded.get("personal_super_deductible"), data.get("personal_super_contribution"))
        ded["other_deductions"] = _pick_nz(ded.get("other_deductions"), ded.get("work_related_deductions"), data.get("other_deductions"))
        ded["employer_sg_super"] = _pick_nz(ded.get("employer_sg_super"), sal.get("employer_sg_super"), data.get("employer_sg_super"))
        bp["turnover"] = _pick_nz(bp.get("turnover"), bp.get("abn_turnover"), bp.get("gross_revenue"), ci.get("trading_revenue"), prof.get("aggregated_turnover"), data.get("turnover"), data.get("abn_turnover"))
        bp["operating_expenses"] = _pick_nz(bp.get("operating_expenses"), ci.get("deductible_expenses"), data.get("operating_expenses"))
        bp["asset_cost"] = _pick_nz(bp.get("asset_cost"), bp.get("instant_asset_write_off"), data.get("asset_cost"), data.get("instant_asset_write_off"))
        bp["trading_income"] = _pick_nz(bp.get("trading_income"), ci.get("trading_revenue"), bp.get("turnover"), data.get("trading_income"))
        bp["passive_income"] = _pick_nz(bp.get("passive_income"), ci.get("passive_interest_income"), data.get("passive_income"))
        bp["employee_ote_wages"] = _pick_nz(bp.get("employee_ote_wages"), bp.get("employee_ote"), ci.get("employee_ote_wages"), data.get("employee_ote_wages"))
        bp["sg_paid"] = _pick_nz(bp.get("sg_paid"), ci.get("sg_paid"), data.get("sg_paid"))
        tp["payg_withheld"] = _pick_nz(tp.get("payg_withheld"), tp.get("tds_salary"), data.get("payg_withheld"))
        tp["payg_instalments"] = _pick_nz(tp.get("payg_instalments"), tp.get("advance_tax"), data.get("payg_instalments"))

        out_au: Dict[str, Any] = {
            **data,
            "country": "AU",
            "fy": fy,
            "financial_year": fy,
            "assessment_year": fy,
            "entity_type": entity_type,
            "taxpayer_profile": prof,
            "salary": sal,
            "house_property": hp,
            "business_profession": bp,
            "capital_gains": cg,
            "other_income": merged_os,
            "other_sources": merged_os,
            "deductions": ded,
            "taxes_paid": tp,
            "flags": flags,
        }
        return out_au

    if country == "US":
        ty_raw = str(data.get("tax_year") or data.get("assessment_year") or "2026")
        ty = int(ty_raw[:4]) if ty_raw[:4].isdigit() else 2026
        if ty not in (2025, 2026):
            ty = 2026

        entity_type = (
            data.get("entity_type")
            or prof.get("entity_type")
            or bp.get("entity_type")
            or "individual"
        )
        prof["entity_type"] = entity_type
        if prof.get("residency_status"):
            prof["residency_status"] = str(prof["residency_status"]).strip().lower()
        elif str(prof.get("residential_status") or "").upper() in ("", "ROR"):
            prof["residential_status"] = "resident_alien"

        if bp and "entity_type" not in bp:
            bp["entity_type"] = entity_type

        bp["gross_revenue"] = _pick_nz(bp.get("gross_revenue"), bp.get("turnover"), data.get("scorp_revenue"), data.get("gross_revenue"))
        bp["operating_expenses"] = _pick_nz(bp.get("operating_expenses"), data.get("scorp_operating_expenses"), data.get("operating_expenses"))
        bp["bonus_depreciation"] = _pick_nz(bp.get("bonus_depreciation"), data.get("scorp_bonus_depreciation_post_jan19"))
        bp["meals_expense"] = _pick_nz(bp.get("meals_expense"), data.get("scorp_meals_gross"))
        bp["officer_w2_salary"] = _pick_nz(bp.get("officer_w2_salary"), data.get("scorp_officer_w2"))
        bp["biz_w2_wages_paid"] = _pick_nz(bp.get("biz_w2_wages_paid"), bp.get("officer_w2_salary"), data.get("scorp_officer_w2"))
        bp["regular_business_profit"] = _pick_nz(bp.get("regular_business_profit"), bp.get("regular_business_net_profit"), data.get("regular_business_profit"))
        emp_fica_val = _pick_nz(bp.get("employer_fica"), data.get("scorp_employer_fica"))
        if emp_fica_val > 0:
            bp["employer_fica"] = emp_fica_val
        else:
            bp.pop("employer_fica", None)

        oi_merged = _merge_nz(oi, osrc)
        oi_merged["savings_interest"] = _pick_nz(oi_merged.get("savings_interest"), oi_merged.get("taxable_interest"), oi_merged.get("bank_interest"))
        oi_merged["dividends"] = _pick_nz(oi_merged.get("dividends"), oi_merged.get("ordinary_dividends"))

        w2_val = _pick_nz(data.get("w2_wages"), sal.get("w2_wages"), sal.get("gross_salary"), data.get("gross_salary"))
        sal["w2_wages"] = w2_val
        sal["gross_salary"] = max(_f(sal.get("gross_salary")), w2_val)

        nec_val = _pick_nz(
            data.get("nec_1099_income"),
            bp.get("nec_1099_income"),
            bp.get("sec_44ada_gross_receipts"),
            data.get("sec_44ada_gross_receipts"),
            bp.get("regular_business_profit") if entity_type in ("individual", "sole_proprietor") else None,
            bp.get("regular_business_net_profit") if entity_type in ("individual", "sole_proprietor") else None,
            data.get("regular_business_profit") if entity_type in ("individual", "sole_proprietor") else None,
        )
        stcg_val = _pick_nz(data.get("short_term_cg"), cg.get("us_short_term_gains"), cg.get("short_term_gains"), cg.get("stcg_other"), cg.get("stcg_111a_post_jul23"), cg.get("stcg_111a"))
        ltcg_val = _pick_nz(data.get("long_term_cg"), cg.get("us_long_term_gains"), cg.get("long_term_gains"), cg.get("ltcg_112a_post_jul23"), cg.get("ltcg_112a"), cg.get("ltcg_112_other"))
        item_val = _pick_nz(data.get("itemized_deductions"), ded.get("us_itemized_deductions"), ded.get("other_deductions"))
        k401_val = _pick_nz(data.get("k401_contribution"), ded.get("k401_contribution"), ded.get("sec_80c"))
        ded["k401_contribution"] = k401_val
        ira_val = _pick_nz(data.get("ira_contribution"), ded.get("ira_contribution"))
        hsa_val = _pick_nz(data.get("hsa_contribution"), ded.get("hsa_contribution"))
        fed_wh = _pick_nz(
            data.get("federal_withheld"),
            tp.get("federal_withheld"),
            _f(tp.get("tds_salary")) + _f(tp.get("tds_other")) + _f(tp.get("advance_tax")),
        )
        tp["federal_withheld"] = fed_wh

        out_us: Dict[str, Any] = {
            **data,
            "country": "US",
            "tax_year": ty,
            "assessment_year": str(ty),
            "entity_type": entity_type,
            "filing_status": data.get("filing_status") or prof.get("filing_status") or "single",
            "taxpayer_profile": prof,
            "salary": sal,
            "house_property": hp,
            "business_profession": bp,
            "capital_gains": cg,
            "other_income": oi_merged,
            "other_sources": oi_merged,
            "deductions": ded,
            "taxes_paid": tp,
            "flags": flags,
            "w2_wages": w2_val,
            "short_term_cg": stcg_val,
            "long_term_cg": ltcg_val,
            "itemized_deductions": item_val,
            "k401_contribution": k401_val,
            "ira_contribution": ira_val,
            "hsa_contribution": hsa_val,
            "federal_withheld": fed_wh,
        }
        if nec_val != 0.0:
            out_us["nec_1099_income"] = nec_val
        else:
            out_us.pop("nec_1099_income", None)

        if _f(data.get("interest_dividends")) > 0:
            out_us["interest_dividends"] = _f(data.get("interest_dividends"))
        else:
            out_us.pop("interest_dividends", None)
        return out_us

    # India (IN) normalization
    age = int(_f(prof.get("age", data.get("age", 30)), 30))
    age_cat = str(prof.get("age_category", "")).lower()
    if "super" in age_cat or "80" in age_cat:
        age = max(age, 80)
    elif "below" not in age_cat and ("senior" in age_cat or "60" in age_cat):
        age = max(age, 60)
    prof["age"] = age
    if data.get("chosen_regime") and not prof.get("preferred_regime"):
        prof["preferred_regime"] = str(data["chosen_regime"]).lower()

    # Salary mapping
    if _f(sal.get("basic_salary")) == 0 and _f(sal.get("basic_plus_da")) > 0:
        sal["basic_salary"] = _f(sal["basic_plus_da"])
    if _f(sal.get("other_exempt_allowances_old")) == 0 and _f(sal.get("other_exempt_allowances")) > 0:
        sal["other_exempt_allowances_old"] = _f(sal["other_exempt_allowances"])
    emp_nps = max(_f(sal.get("employer_nps_80ccd2")), _f(ded.get("sec_80ccd_2")))
    sal["employer_nps_80ccd2"] = emp_nps
    ded["sec_80ccd_2"] = emp_nps

    # House Property mapping (supports Self-Occupied + Let-Out + Pre-Construction 1/5th + Renovation u/s 24(b))
    hp_type = str(hp.get("type") or hp.get("property_type") or "self_occupied").lower()
    hp["type"] = hp_type
    hp["property_type"] = hp_type
    rent_rec = max(_f(hp.get("annual_rent_received")), _f(hp.get("gross_rent_received")))
    loan_int = _f(hp.get("home_loan_interest"))
    hp["pre_construction_interest"] = _f(hp.get("pre_construction_interest", data.get("pre_construction_interest")))
    hp["pre_construction_interest_total"] = _f(
        hp.get("pre_construction_interest_total", data.get("pre_construction_interest_total"))
    )
    hp["renovation_loan_interest"] = _f(
        hp.get("renovation_loan_interest", data.get("renovation_loan_interest"))
    )
    if hp_type == "let_out" or rent_rec > 0:
        hp["annual_rent_received"] = rent_rec
        if _f(hp.get("let_out_interest")) == 0 and loan_int > 0:
            hp["let_out_interest"] = loan_int
    else:
        if _f(hp.get("self_occupied_interest")) == 0 and loan_int > 0:
            hp["self_occupied_interest"] = loan_int

    # Business / Profession 44ADA & 44AD mapping
    gross_44ada = _f(bp.get("sec_44ada_gross_receipts"))
    pct_44ada = _f(bp.get("sec_44ada_declared_profit_pct"), 50.0)
    if gross_44ada > 0 and bp.get("sec_44ada_declared_profit") is None and pct_44ada > 50.0:
        bp["sec_44ada_declared_profit"] = round(gross_44ada * (pct_44ada / 100.0), 2)
    if _f(bp.get("regular_business_profit")) == 0 and _f(bp.get("regular_business_net_profit")) != 0:
        bp["regular_business_profit"] = _f(bp.get("regular_business_net_profit"))

    # Capital Gains mapping
    if _f(cg.get("stcg_111a_pre_23_jul_2024")) == 0 and _f(cg.get("stcg_111a_pre_jul23")) != 0:
        cg["stcg_111a_pre_23_jul_2024"] = _f(cg["stcg_111a_pre_jul23"])
    if _f(cg.get("stcg_111a_post_23_jul_2024")) == 0 and _f(cg.get("stcg_111a_post_jul23")) != 0:
        cg["stcg_111a_post_23_jul_2024"] = _f(cg["stcg_111a_post_jul23"])
    if _f(cg.get("ltcg_112a_pre_23_jul_2024")) == 0 and _f(cg.get("ltcg_112a_pre_jul23")) != 0:
        cg["ltcg_112a_pre_23_jul_2024"] = _f(cg["ltcg_112a_pre_jul23"])
    if _f(cg.get("ltcg_112a_post_23_jul_2024")) == 0 and _f(cg.get("ltcg_112a_post_jul23")) != 0:
        cg["ltcg_112a_post_23_jul_2024"] = _f(cg["ltcg_112a_post_jul23"])
    if _f(cg.get("debt_mf_50aa")) == 0 and _f(cg.get("debt_mf_gains")) != 0:
        cg["debt_mf_50aa"] = _f(cg["debt_mf_gains"])

    if _f(cg.get("property_sale_consideration")) > 0 and not isinstance(cg.get("real_estate_ltcg"), dict):
        p_fy = str(cg.get("property_purchase_fy") or "2018-19")
        cg["real_estate_ltcg"] = {
            "sale_price": _f(cg.get("property_sale_consideration")),
            "purchase_cost": _f(cg.get("property_purchase_cost")),
            "purchase_fy": p_fy,
            "sale_fy": str(cg.get("property_sale_fy") or "2025-26"),
            "acquired_before_23_jul_2024": p_fy < "2024-25",
            "sold_on_or_after_23_jul_2024": bool(cg.get("property_sale_post_jul23", True)),
        }

    # Other Sources + Foreign Income mapping
    merged_os = {**oi, **osrc}
    foreign_inr = _f(oi.get("foreign_income_inr")) or (_f(oi.get("foreign_income_usd")) * 85.0)
    other_misc = _f(merged_os.get("other_income")) + _f(oi.get("other_taxable_income"))
    merged_os["other_income"] = other_misc
    if foreign_inr > 0:
        flags["has_foreign_assets"] = True
        flags["foreign_income"] = foreign_inr

    # Deductions mapping (including 80E education, 80EEB EV, 80EE/80EEA home buyer, and 80GG rent)
    if "parents_senior" not in ded and "parents_senior_citizen" in ded:
        ded["parents_senior"] = bool(ded["parents_senior_citizen"])
    ded["sec_80e"] = _f(ded.get("sec_80e", data.get("sec_80e")))
    ded["sec_80eeb"] = _f(ded.get("sec_80eeb", data.get("sec_80eeb")))
    ded["sec_80ee_80eea"] = _f(ded.get("sec_80ee_80eea", data.get("sec_80ee_80eea")))
    if _f(ded.get("sec_80gg", data.get("sec_80gg"))) > 0:
        ded["sec_80gg"] = _f(ded.get("sec_80gg", data.get("sec_80gg")))
    else:
        ded.pop("sec_80gg", None)
    tta_ttb = _f(ded.get("sec_80tta_ttb"))
    if tta_ttb > 0:
        if age >= 60 and ded.get("sec_80ttb") is None:
            ded["sec_80ttb"] = tta_ttb
        elif age < 60 and ded.get("sec_80tta") is None:
            ded["sec_80tta"] = tta_ttb
    if _f(ded.get("other_deductions")) == 0 and _f(ded.get("other_chapter_via")) > 0:
        ded["other_deductions"] = _f(ded["other_chapter_via"])

    # Taxes Paid mapping
    if _f(tp.get("advance_tax_paid")) == 0 and _f(tp.get("advance_tax")) > 0:
        tp["advance_tax_paid"] = _f(tp["advance_tax"])
    if _f(tp.get("self_assessment_tax_paid")) == 0 and _f(tp.get("self_assessment_tax")) > 0:
        tp["self_assessment_tax_paid"] = _f(tp["self_assessment_tax"])
    if _f(tp.get("foreign_tax_credit_67")) == 0 and _f(oi.get("foreign_tax_paid_inr")) > 0:
        tp["foreign_tax_credit_67"] = _f(oi["foreign_tax_paid_inr"])
    if data.get("filing_date") and not tp.get("filing_date"):
        tp["filing_date"] = data["filing_date"]
    if data.get("due_date") and not tp.get("due_date"):
        tp["due_date"] = data["due_date"]

    data["taxpayer_profile"] = prof
    data["salary"] = sal
    data["house_property"] = hp
    data["business_profession"] = bp
    data["capital_gains"] = cg
    data["other_sources"] = merged_os
    data["deductions"] = ded
    data["taxes_paid"] = tp
    data["flags"] = flags
    return data


def _normalize_regime_dict(reg: Dict[str, Any], default_name: str = "new") -> Dict[str, Any]:
    if not isinstance(reg, dict):
        return {"regime": default_name, "total_tax_liability": 0.0}
    out = dict(reg)
    sal_bd = out.get("salary_breakdown") or {}
    ded_bd = out.get("deductions_breakdown") or out.get("deduction_breakdown") or {}
    int_fees = dict(out.get("interest_and_fees") or {})
    int_total = _f(
        int_fees.get("total", int_fees.get("total_interest_and_fees")),
        _f(int_fees.get("sec_234a")) + _f(int_fees.get("sec_234b")) + _f(int_fees.get("sec_234c")) + _f(int_fees.get("sec_234f")),
    )
    int_fees["total"] = int_total
    int_fees.setdefault("sec_234a", 0.0)
    int_fees.setdefault("sec_234b", 0.0)
    int_fees.setdefault("sec_234c", 0.0)
    int_fees.setdefault("sec_234f", 0.0)

    std_ded = _f(out.get("standard_deduction"), _f(sal_bd.get("standard_deduction")))
    exemptions = _f(
        out.get("exemptions_total"),
        _f(sal_bd.get("hra_exemption")) + _f(sal_bd.get("other_exempt_allowances")) + _f(sal_bd.get("professional_tax")),
    )
    chap_via = _f(
        out.get("chapter_via_deductions"),
        _f(ded_bd.get("total_deductions", ded_bd.get("total_allowed", out.get("total_deductions")))),
    )

    slabs_norm: List[Dict[str, Any]] = []
    for sb in out.get("slab_breakdown") or []:
        if isinstance(sb, dict):
            slabs_norm.append({
                **sb,
                "range": sb.get("range") or sb.get("slab") or sb.get("label") or "",
                "rate_pct": _f(sb.get("rate_pct", sb.get("rate"))),
                "taxable_amount": _f(sb.get("taxable_amount", sb.get("amount"))),
                "tax": _f(sb.get("tax", sb.get("tax_amount"))),
            })

    out.setdefault("regime", default_name)
    out["standard_deduction"] = std_ded
    out["exemptions_total"] = exemptions
    out["chapter_via_deductions"] = chap_via
    out["special_rate_income"] = _f(out.get("special_rate_income", out.get("special_rate_taxable_income")))
    out["slab_tax"] = _f(out.get("slab_tax", out.get("tax_on_normal_income")))
    out["special_rate_tax"] = _f(out.get("special_rate_tax", out.get("tax_on_special_income")))
    out["rebate_87a"] = _f(out.get("rebate_87a"))
    out["marginal_relief"] = _f(out.get("marginal_relief", out.get("marginal_relief_87a")))
    out["surcharge"] = _f(out.get("surcharge"))
    out["surcharge_marginal_relief"] = _f(out.get("surcharge_marginal_relief"))
    out["cess"] = _f(out.get("cess", out.get("health_and_education_cess")))
    out["interest_and_fees"] = int_fees
    out["slab_breakdown"] = slabs_norm
    out["deduction_breakdown"] = ded_bd
    return out


def run_calculate(raw_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run `tax_engine.calculate_taxes` and return unified superset response."""
    from tax_engine import calculate_taxes

    eng_in = to_engine_calc_payload(raw_payload)
    res = dict(calculate_taxes(eng_in, country=eng_in.get("country", "IN")))

    new_reg = _normalize_regime_dict(
        res.get("new_regime") or res.get("standard_deduction_regime") or res.get("standard") or {},
        "new" if eng_in.get("country") == "IN" else "standard",
    )
    old_reg = _normalize_regime_dict(
        res.get("old_regime") or res.get("itemized_deduction_regime") or res.get("itemized") or {},
        "old" if eng_in.get("country") == "IN" else "itemized",
    )

    default_form = (
        "Individual Tax Return"
        if eng_in.get("country") == "AU"
        else ("Form 1040" if eng_in.get("country") == "US" else "ITR-1")
    )
    itr_raw = res.get("itr_form_recommendation") or res.get("itr_form") or {}
    if isinstance(itr_raw, str):
        itr_obj = {"recommended": itr_raw, "title": itr_raw, "reasons": [], "disqualifiers_triggered": []}
    else:
        rec_form = itr_raw.get("recommended") or itr_raw.get("form") or default_form
        itr_obj = {
            **itr_raw,
            "recommended": rec_form,
            "title": itr_raw.get("title") or rec_form,
            "reasons": itr_raw.get("reasons") or [],
            "disqualifiers_triggered": itr_raw.get("disqualifiers_triggered") or itr_raw.get("disqualified_forms") or [],
        }

    explanations_raw = res.get("line_item_explanations") or res.get("explanations") or []
    line_explanations: List[Dict[str, Any]] = []
    for idx, exp in enumerate(explanations_raw):
        if isinstance(exp, str):
            line_explanations.append({
                "id": f"exp_{idx+1}",
                "label": f"Tax Insight #{idx+1}",
                "eli5": exp,
                "amount_new": 0,
                "amount_old": 0,
            })
        elif isinstance(exp, dict):
            line_explanations.append({
                "id": exp.get("id") or f"exp_{idx+1}",
                "label": exp.get("label") or exp.get("title") or exp.get("item") or "Tax Rule",
                "eli5": exp.get("eli5") or exp.get("explanation") or exp.get("text") or "",
                "amount_new": _f(exp.get("amount_new")),
                "amount_old": _f(exp.get("amount_old")),
            })

    if not line_explanations and eng_in.get("country") == "IN":
        line_explanations = [
            {
                "id": "std_deduction",
                "label": "Standard Deduction u/s 16(ia)",
                "eli5": "Automatic flat discount on salary income with zero bills or receipts required.",
                "amount_new": new_reg.get("standard_deduction", 0),
                "amount_old": old_reg.get("standard_deduction", 0),
            },
            {
                "id": "rebate_87a",
                "label": "Section 87A Tax Rebate & Marginal Relief",
                "eli5": "Wipes out normal slab tax up to ₹12L in AY 2026-27 New Regime (special-rate CG & Crypto excluded).",
                "amount_new": new_reg.get("rebate_87a", 0) + new_reg.get("marginal_relief", 0),
                "amount_old": old_reg.get("rebate_87a", 0),
            },
        ]

    # Append contextual Loan & Simultaneous HRA + Home Loan ELI5 insights when applicable
    if eng_in.get("country") == "IN":
        existing_ids = {str(e.get("id", "")).lower() for e in line_explanations}
        sal_in = eng_in.get("salary") or {}
        hp_in = eng_in.get("house_property") or {}
        ded_in = eng_in.get("deductions") or {}
        old_sal_bd = old_reg.get("salary_breakdown") or {}
        old_hp_bd = old_reg.get("house_property_breakdown") or {}
        new_hp_bd = new_reg.get("house_property_breakdown") or {}
        old_ded_bd = old_reg.get("deduction_breakdown") or {}

        rent_paid_val = _f(sal_in.get("rent_paid"))
        hra_rec_val = _f(sal_in.get("hra_received"))
        has_home_loan = any(
            _f(hp_in.get(k)) > 0
            for k in (
                "home_loan_interest",
                "self_occupied_interest",
                "let_out_interest",
                "pre_construction_interest",
                "pre_construction_interest_total",
                "renovation_loan_interest",
            )
        )

        if rent_paid_val > 0 and has_home_loan and "hra_plus_homeloan" not in existing_ids:
            old_hra = _f(old_sal_bd.get("hra_exemption"))
            old_hp_shield = _f(
                old_hp_bd.get("self_occupied_interest_allowed"),
                _f(old_hp_bd.get("let_out_interest_allowed", _f(hp_in.get("home_loan_interest")))),
            )
            new_hp_shield = _f(new_hp_bd.get("let_out_interest_allowed"))
            line_explanations.append({
                "id": "hra_plus_homeloan",
                "label": "Simultaneous Rent (HRA) + Home Loan Shield (Sec 10(13A) + Sec 24(b))",
                "eli5": (
                    "100% Legal to Claim BOTH! Indian tax law allows claiming HRA rent exemption u/s 10(13A) "
                    "alongside Home Loan Interest u/s 24(b) and Principal u/s 80C when your owned home is in another city, "
                    "far from your workplace, or let out on rent."
                ),
                "amount_new": new_hp_shield,
                "amount_old": old_hra + old_hp_shield,
            })

        sec_80gg_allowed = _f(old_ded_bd.get("sec_80gg", old_ded_bd.get("80GG")))
        if (sec_80gg_allowed > 0 or (rent_paid_val > 0 and hra_rec_val == 0 and not has_home_loan)) and "sec_80gg" not in existing_ids:
            line_explanations.append({
                "id": "sec_80gg",
                "label": "House Rent Deduction Without HRA u/s 80GG",
                "eli5": (
                    "Paying house rent without receiving employer HRA (e.g., freelancer or non-HRA CTC) and own no self-occupied house? "
                    "Old Regime grants up to ₹5,000/month (₹60,000/year) u/s 80GG via Form 10BA."
                ),
                "amount_new": 0.0,
                "amount_old": sec_80gg_allowed,
            })

        pre_tot = _f(hp_in.get("pre_construction_interest_total"))
        renov_int = _f(hp_in.get("renovation_loan_interest"))
        if (pre_tot > 0 or renov_int > 0) and "pre_construction_and_renovation_24b" not in existing_ids:
            annual_pre = round(pre_tot * 0.20, 2)
            renov_cap = min(30000.0, renov_int)
            line_explanations.append({
                "id": "pre_construction_and_renovation_24b",
                "label": "Pre-Construction (1/5th) & Home Renovation Loan u/s 24(b)",
                "eli5": (
                    "Pre-construction interest is deductible in 5 equal annual slices (20%/year) after possession, and "
                    "Personal/Gold/Top-up loans used for home repair or renovation qualify u/s 24(b) up to ₹30,000 within the ₹2L Old Regime cap."
                ),
                "amount_new": annual_pre if str(hp_in.get("type", "")).lower() == "let_out" else 0.0,
                "amount_old": min(200000.0, annual_pre + renov_cap) if str(hp_in.get("type", "")).lower() != "let_out" else (annual_pre + renov_int),
            })

        if _f(ded_in.get("sec_80e")) > 0 and "sec_80e_loan" not in existing_ids:
            amt_80e = _f(old_ded_bd.get("sec_80e"), _f(ded_in.get("sec_80e")))
            line_explanations.append({
                "id": "sec_80e_loan",
                "label": "Education Loan Interest u/s 80E (100% Uncapped)",
                "eli5": "100% of interest paid on an education loan for higher studies (self, spouse, or children) is deductible with NO rupee ceiling for 8 years in the Old Regime.",
                "amount_new": 0.0,
                "amount_old": amt_80e,
            })

        if _f(ded_in.get("sec_80eeb")) > 0 and "sec_80eeb_ev_loan" not in existing_ids:
            amt_80eeb = _f(old_ded_bd.get("sec_80eeb"), min(150000.0, _f(ded_in.get("sec_80eeb"))))
            line_explanations.append({
                "id": "sec_80eeb_ev_loan",
                "label": "Electric Vehicle (EV) Loan Interest u/s 80EEB",
                "eli5": "EV car or 2-wheeler loans sanctioned between Apr 2019 and Mar 2023 get up to ₹1,50,000 deduction u/s 80EEB in the Old Regime (petrol/diesel personal car loans get ₹0 for salaried).",
                "amount_new": 0.0,
                "amount_old": amt_80eeb,
            })

        if _f(ded_in.get("sec_80ee_80eea")) > 0 and "sec_80ee_80eea_home_loan" not in existing_ids:
            amt_80eea = _f(old_ded_bd.get("sec_80ee_80eea"), min(150000.0, _f(ded_in.get("sec_80ee_80eea"))))
            line_explanations.append({
                "id": "sec_80ee_80eea_home_loan",
                "label": "First-Time Affordable Home Buyer Extra Interest u/s 80EE / 80EEA",
                "eli5": "Stacks up to ₹1,50,000 extra home loan interest ON TOP of the ₹2,00,000 Section 24(b) limit for eligible first-time affordable home buyers in the Old Regime.",
                "amount_new": 0.0,
                "amount_old": amt_80eea,
            })

    savings = _f(
        res.get("net_savings", res.get("tax_savings_by_switching")),
        abs(_f(old_reg.get("total_tax_liability")) - _f(new_reg.get("total_tax_liability"))),
    )
    rec_regime = str(res.get("recommended_regime") or "new").lower()
    summary = (
        res.get("recommendation_summary")
        or res.get("regime_comparison_summary")
        or f"{rec_regime.upper()} Regime is optimal, saving {res.get('currency_symbol', '₹')}{savings:,.0f}."
    )

    return {
        **res,
        "country": eng_in.get("country", "IN"),
        "assessment_year": (
            res.get("assessment_year")
            or res.get("financial_year")
            or res.get("tax_year")
            or eng_in.get("assessment_year", "2026-27")
        ),
        "recommended_regime": rec_regime,
        "net_savings": savings,
        "recommendation_summary": summary,
        "itr_form": itr_obj,
        "new_regime": new_reg,
        "old_regime": old_reg,
        "schedules": res.get("schedules") or {"advance_tax_schedule": res.get("advance_tax_schedule", [])},
        "line_item_explanations": line_explanations,
    }


def run_optimize(raw_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run `tax_engine.optimize_taxes` + What-If scenario delta analysis."""
    from tax_engine import calculate_taxes, optimize_taxes

    eng_in = to_engine_calc_payload(raw_payload)
    country = eng_in.get("country", "IN")
    what_if = dict(raw_payload.get("what_if") or {})
    if what_if:
        eng_in["what_if"] = what_if
        port = dict(eng_in.get("portfolio") or {})
        if _f(what_if.get("unrealized_ltcg_equity")) > 0:
            port["unrealized_ltcg_equity"] = _f(what_if.get("unrealized_ltcg_equity"))
        if _f(what_if.get("unrealized_stcg_loss")) > 0:
            port["unrealized_stcl"] = _f(what_if.get("unrealized_stcg_loss"))
        eng_in["portfolio"] = port

    opt_res = dict(optimize_taxes(eng_in, country=country))
    base_calc = run_calculate(raw_payload)
    if country == "IN":
        base_best = min(
            _f(base_calc["new_regime"].get("total_tax_liability")),
            _f(base_calc["old_regime"].get("total_tax_liability")),
        )
    else:
        base_best = _f(
            opt_res.get("baseline_best_tax"),
            _f(
                (base_calc.get("selected_regime_result") or base_calc.get("new_regime") or {}).get(
                    "total_tax_liability"
                )
            ),
        )

    # Exact deterministic What-If calculation when user moves sliders
    if country == "IN":
        scenario_payload = copy.deepcopy(raw_payload)
        if what_if:
            s_ded = dict(scenario_payload.get("deductions") or {})
            s_sal = dict(scenario_payload.get("salary") or {})
            s_cg = dict(scenario_payload.get("capital_gains") or {})
            s_hp = dict(scenario_payload.get("house_property") or {})
            s_ded["sec_80c"] = _f(s_ded.get("sec_80c")) + _f(what_if.get("extra_80c"))
            s_ded["sec_80d_self"] = _f(s_ded.get("sec_80d_self")) + _f(what_if.get("extra_80d"))
            s_ded["sec_80ccd_1b"] = _f(s_ded.get("sec_80ccd_1b")) + _f(what_if.get("extra_nps_80ccd1b"))
            if _f(what_if.get("extra_80e")) > 0:
                s_ded["sec_80e"] = _f(s_ded.get("sec_80e")) + _f(what_if.get("extra_80e"))
            if _f(what_if.get("extra_80eeb")) > 0:
                s_ded["sec_80eeb"] = _f(s_ded.get("sec_80eeb")) + _f(what_if.get("extra_80eeb"))
            if _f(what_if.get("extra_home_loan_interest")) > 0:
                s_hp["home_loan_interest"] = _f(s_hp.get("home_loan_interest")) + _f(what_if.get("extra_home_loan_interest"))
                scenario_payload["house_property"] = s_hp
            if _f(what_if.get("employer_nps_80ccd2")) > 0:
                s_ded["sec_80ccd_2"] = _f(s_ded.get("sec_80ccd_2")) + _f(what_if.get("employer_nps_80ccd2"))
                s_sal["employer_nps_80ccd2"] = s_ded["sec_80ccd_2"]
            if _f(what_if.get("extra_hra_rent_paid")) > 0:
                s_sal["rent_paid"] = _f(s_sal.get("rent_paid")) + _f(what_if.get("extra_hra_rent_paid"))
            if _f(what_if.get("unrealized_stcg_loss")) > 0:
                s_cg["stcl_setoff_or_bf"] = _f(s_cg.get("stcl_setoff_or_bf")) + _f(what_if.get("unrealized_stcg_loss"))
            scenario_payload["deductions"] = s_ded
            scenario_payload["salary"] = s_sal
            scenario_payload["capital_gains"] = s_cg

        scen_calc = run_calculate(scenario_payload) if what_if else base_calc
        scen_new = _f(scen_calc["new_regime"].get("total_tax_liability"))
        scen_old = _f(scen_calc["old_regime"].get("total_tax_liability"))
        scen_best = min(scen_new, scen_old)
        what_if_block = {
            "scenario_tax_new": scen_new,
            "scenario_tax_old": scen_old,
            "best_scenario_tax": scen_best,
            "delta_saved": max(0.0, round(base_best - scen_best, 2)),
        }
    else:
        scenario_payload = copy.deepcopy(raw_payload)
        what_if_applied = False
        if what_if:
            s_ded = dict(scenario_payload.get("deductions") or {})
            s_prof = dict(scenario_payload.get("taxpayer_profile") or {})
            s_cg = dict(scenario_payload.get("capital_gains") or {})
            s_bp = _merge_nz(
                dict(scenario_payload.get("business_profession") or {}),
                dict(scenario_payload.get("business") or {}),
            )
            if country == "AU":
                extra_sup = _pick_nz(what_if.get("extra_personal_super"), what_if.get("extra_super"), what_if.get("extra_80c"))
                if extra_sup > 0:
                    cur_sup = _pick_nz(
                        s_ded.get("personal_super_contribution"),
                        s_ded.get("personal_super_deductible"),
                        scenario_payload.get("personal_super_contribution"),
                    )
                    new_sup = cur_sup + extra_sup
                    s_ded["personal_super_contribution"] = new_sup
                    s_ded["personal_super_deductible"] = new_sup
                    if "personal_super_contribution" in scenario_payload:
                        scenario_payload["personal_super_contribution"] = new_sup
                    what_if_applied = True
                if _f(what_if.get("extra_wfh_hours")) > 0:
                    cur_wfh = _pick_nz(s_ded.get("wfh_hours"), scenario_payload.get("wfh_hours"))
                    new_wfh = cur_wfh + _f(what_if.get("extra_wfh_hours"))
                    s_ded["wfh_hours"] = new_wfh
                    if "wfh_hours" in scenario_payload:
                        scenario_payload["wfh_hours"] = new_wfh
                    what_if_applied = True
                if _f(what_if.get("extra_dgr_donations")) > 0:
                    cur_dgr = _pick_nz(s_ded.get("dgr_donations"), scenario_payload.get("dgr_donations"))
                    new_dgr = cur_dgr + _f(what_if.get("extra_dgr_donations"))
                    s_ded["dgr_donations"] = new_dgr
                    if "dgr_donations" in scenario_payload:
                        scenario_payload["dgr_donations"] = new_dgr
                    what_if_applied = True
                if _f(what_if.get("extra_iawo")) > 0:
                    cur_iawo = _pick_nz(
                        s_bp.get("asset_cost"),
                        s_bp.get("instant_asset_write_off"),
                        scenario_payload.get("asset_cost"),
                        scenario_payload.get("instant_asset_write_off"),
                    )
                    new_iawo = cur_iawo + _f(what_if.get("extra_iawo"))
                    s_bp["asset_cost"] = new_iawo
                    s_bp["instant_asset_write_off"] = new_iawo
                    if isinstance(scenario_payload.get("business"), dict):
                        s_biz = dict(scenario_payload.get("business") or {})
                        s_biz["asset_cost"] = new_iawo
                        s_biz["instant_asset_write_off"] = new_iawo
                        scenario_payload["business"] = s_biz
                    if "asset_cost" in scenario_payload:
                        scenario_payload["asset_cost"] = new_iawo
                    if "instant_asset_write_off" in scenario_payload:
                        scenario_payload["instant_asset_write_off"] = new_iawo
                    what_if_applied = True
                if what_if.get("has_private_hospital_cover") is True and not (
                    s_prof.get("has_private_hospital_cover") or scenario_payload.get("has_private_hospital_cover")
                ):
                    s_prof["has_private_hospital_cover"] = True
                    s_prof.pop("days_without_private_hospital_cover", None)
                    scenario_payload.pop("days_without_private_hospital_cover", None)
                    if "has_private_hospital_cover" in scenario_payload:
                        scenario_payload["has_private_hospital_cover"] = True
                    what_if_applied = True
                if _f(what_if.get("unrealized_stcg_loss")) > 0:
                    s_inc = dict(scenario_payload.get("income") or {})
                    cur_cl = _pick_nz(
                        s_cg.get("capital_losses"),
                        s_inc.get("capital_losses"),
                        scenario_payload.get("capital_losses"),
                    )
                    new_cl = cur_cl + _f(what_if.get("unrealized_stcg_loss"))
                    s_cg["capital_losses"] = new_cl
                    if "capital_losses" in s_inc:
                        s_inc["capital_losses"] = new_cl
                        scenario_payload["income"] = s_inc
                    if "capital_losses" in scenario_payload:
                        scenario_payload["capital_losses"] = new_cl
                    what_if_applied = True
            elif country == "US":
                extra_401k = _pick_nz(what_if.get("extra_401k"), what_if.get("extra_80c"))
                if extra_401k > 0:
                    cur_401k = _pick_nz(scenario_payload.get("k401_contribution"), s_ded.get("k401_contribution"), s_ded.get("sec_80c"))
                    new_401k = cur_401k + extra_401k
                    s_ded["k401_contribution"] = new_401k
                    scenario_payload["k401_contribution"] = new_401k
                    if "sec_80c" in s_ded:
                        s_ded["sec_80c"] = new_401k
                    what_if_applied = True
                extra_hsa = _pick_nz(what_if.get("extra_hsa"), what_if.get("extra_80d"))
                if extra_hsa > 0:
                    cur_hsa = _pick_nz(scenario_payload.get("hsa_contribution"), s_ded.get("hsa_contribution"))
                    s_ded["hsa_contribution"] = cur_hsa + extra_hsa
                    scenario_payload["hsa_contribution"] = s_ded["hsa_contribution"]
                    what_if_applied = True
                extra_ira = _pick_nz(what_if.get("extra_ira"), what_if.get("extra_nps_80ccd1b"))
                if extra_ira > 0:
                    cur_ira = _pick_nz(scenario_payload.get("ira_contribution"), s_ded.get("ira_contribution"))
                    s_ded["ira_contribution"] = cur_ira + extra_ira
                    scenario_payload["ira_contribution"] = s_ded["ira_contribution"]
                    what_if_applied = True
                extra_itm = _f(what_if.get("extra_itemized_deductions"))
                if extra_itm > 0:
                    if any(
                        s_ded.get(k) is not None or scenario_payload.get(k) is not None
                        for k in ("salt_paid", "mortgage_interest", "medical_expenses", "charitable_donations")
                    ):
                        cur_char = _pick_nz(s_ded.get("charitable_donations"), scenario_payload.get("charitable_donations"))
                        new_char = cur_char + extra_itm
                        s_ded["charitable_donations"] = new_char
                        if "charitable_donations" in scenario_payload:
                            scenario_payload["charitable_donations"] = new_char
                    else:
                        cur_itm = _pick_nz(
                            scenario_payload.get("itemized_deductions"),
                            s_ded.get("us_itemized_deductions"),
                            s_ded.get("other_deductions"),
                        )
                        new_itm = cur_itm + extra_itm
                        s_ded["us_itemized_deductions"] = new_itm
                        scenario_payload["itemized_deductions"] = new_itm
                        if "other_deductions" in s_ded:
                            s_ded["other_deductions"] = new_itm
                    what_if_applied = True
                if _f(what_if.get("unrealized_stcg_loss")) > 0:
                    loss = _f(what_if.get("unrealized_stcg_loss"))
                    cur_stcg = _pick_nz(
                        scenario_payload.get("short_term_cg"),
                        s_cg.get("us_short_term_gains"),
                        s_cg.get("short_term_gains"),
                        s_cg.get("stcg_other"),
                        s_cg.get("stcg_111a_post_jul23"),
                        s_cg.get("stcg_111a"),
                    )
                    new_stcg = cur_stcg - loss
                    scenario_payload["short_term_cg"] = new_stcg
                    s_cg["us_short_term_gains"] = new_stcg
                    for alias_k in ("short_term_gains", "stcg_other", "stcg_111a_post_jul23", "stcg_111a"):
                        if alias_k in s_cg:
                            s_cg[alias_k] = 0.0
                    what_if_applied = True
            scenario_payload["deductions"] = s_ded
            scenario_payload["taxpayer_profile"] = s_prof
            scenario_payload["capital_gains"] = s_cg
            scenario_payload["business_profession"] = s_bp

        if what_if_applied:
            scen_calc = run_calculate(scenario_payload)
            scen_new = _f(scen_calc["new_regime"].get("total_tax_liability"), base_best)
            scen_old = _f(scen_calc["old_regime"].get("total_tax_liability"), base_best)
            scen_best = _f((scen_calc.get("selected_regime_result") or {}).get("total_tax_liability"), min(scen_new, scen_old))
            what_if_block = {
                "scenario_tax_new": scen_new,
                "scenario_tax_old": scen_old,
                "best_scenario_tax": scen_best,
                "delta_saved": max(0.0, round(base_best - scen_best, 2)),
            }
        else:
            eng_wi = opt_res.get("what_if_result")
            if isinstance(eng_wi, dict) and eng_wi:
                scen_best = _f(eng_wi.get("best_scenario_tax", eng_wi.get("scenario_tax")), base_best)
                what_if_block = {
                    **eng_wi,
                    "scenario_tax_new": _f(eng_wi.get("scenario_tax_new"), scen_best),
                    "scenario_tax_old": _f(eng_wi.get("scenario_tax_old"), scen_best),
                    "best_scenario_tax": scen_best,
                    "delta_saved": _f(eng_wi.get("delta_saved"), max(0.0, round(base_best - scen_best, 2))),
                }
            else:
                scen_new = _f(base_calc["new_regime"].get("total_tax_liability"), base_best)
                scen_old = _f(base_calc["old_regime"].get("total_tax_liability"), base_best)
                what_if_block = {
                    "scenario_tax_new": scen_new,
                    "scenario_tax_old": scen_old,
                    "best_scenario_tax": base_best,
                    "delta_saved": 0.0,
                }

    default_section = (
        "ATO Statutory Rule"
        if country == "AU"
        else ("IRC Statutory Provision" if country == "US" else "Chapter VI-A")
    )
    norm_recs: List[Dict[str, Any]] = []
    for idx, r in enumerate(opt_res.get("recommendations") or []):
        if isinstance(r, dict):
            norm_recs.append({
                **r,
                "id": r.get("id") or f"rec_{idx+1}",
                "title": r.get("title") or r.get("name") or "Tax Saving Opportunity",
                "section": r.get("section") or default_section,
                "regime_applicable": r.get("regime_applicable") or r.get("regime") or "both",
                "additional_investment_needed": _f(
                    r.get("additional_investment_needed", r.get("additional_amount", r.get("investment_needed")))
                ),
                "annual_tax_saved": _f(r.get("annual_tax_saved", r.get("tax_saved", r.get("estimated_savings")))),
                "priority": r.get("priority") or "high",
                "plain_english": r.get("plain_english") or r.get("description") or r.get("explanation") or "",
                "action_steps": r.get("action_steps") or r.get("steps") or [],
            })

    cgh = dict(opt_res.get("capital_gains_harvesting") or {})
    if country == "IN":
        realized_ltcg = (
            _f(eng_in.get("capital_gains", {}).get("ltcg_112a_pre_23_jul_2024"))
            + _f(eng_in.get("capital_gains", {}).get("ltcg_112a_post_23_jul_2024"))
            + _f(eng_in.get("capital_gains", {}).get("ltcg_112a"))
        )
        headroom = max(0.0, 125000.0 - realized_ltcg)
        cgh.setdefault("ltcg_exemption_limit", 125000.0)
        cgh.setdefault("ltcg_used", min(125000.0, realized_ltcg))
        cgh["remaining_tax_free_ltcg_headroom"] = _f(
            cgh.get("remaining_tax_free_ltcg_headroom", cgh.get("unused_exemption_headroom")),
            headroom,
        )
        cgh["tax_saved_by_harvesting_ltcg"] = _f(
            cgh.get("tax_saved_by_harvesting_ltcg", cgh.get("potential_tax_saved")),
            round(cgh["remaining_tax_free_ltcg_headroom"] * 0.13, 0),
        )
        cgh.setdefault("loss_harvesting_offset_tax_saved", 0.0)
        cgh.setdefault(
            "explanation",
            f"You have ₹{cgh['remaining_tax_free_ltcg_headroom']:,.0f} of unused ₹1.25L tax-free LTCG u/s 112A this FY. Realize & re-buy long-term equity winners before March 31 to step up your cost basis at ₹0 tax!",
        )

    max_sav = _f(
        opt_res.get("max_potential_savings", opt_res.get("potential_total_additional_savings")),
        sum(r["annual_tax_saved"] for r in norm_recs),
    )
    opt_best = _f(opt_res.get("optimized_best_tax", opt_res.get("optimized_lowest_tax")), max(0.0, base_best - max_sav))
    breakeven_obj = opt_res.get("regime_breakeven_analysis") or {}
    breakeven_default = 425000.0 if country == "IN" else 0.0
    breakeven_val = _f(
        opt_res.get("breakeven_deductions_for_old_regime"),
        _f(
            breakeven_obj.get("breakeven_total_deductions", breakeven_obj.get("breakeven_deductions"))
            if isinstance(breakeven_obj, dict)
            else breakeven_obj,
            breakeven_default,
        ),
    )

    return {
        **opt_res,
        "country": country,
        "baseline_best_tax": base_best,
        "optimized_best_tax": opt_best,
        "max_potential_savings": max_sav,
        "breakeven_deductions_for_old_regime": breakeven_val,
        "recommendations": norm_recs,
        "what_if_result": what_if_block,
        "capital_gains_harvesting": cgh,
    }


def run_audit(raw_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Hydrate supporting documents if present, run `tax_engine.audit_past_return`, and normalize response."""
    from tax_engine import audit_past_return

    data = _strip_none(copy.deepcopy(raw_payload or {}))
    if isinstance(data.get("taxpayer_profile"), dict):
        data["taxpayer_profile"] = _strip_none(data["taxpayer_profile"])
    country = str(data.get("country") or "IN").strip().upper()
    data["country"] = country

    if country in ("AU", "US"):
        # Parse any attached supporting_documents automatically
        ato_records = _strip_none(
            _merge_nz(
                dict(data.get("ato_prefill_and_records") or {}),
                dict(data.get("actual_truth_or_ais") or {}),
            )
        )
        irs_records = _strip_none(
            _merge_nz(
                dict(data.get("irs_transcript_and_records") or {}),
                dict(data.get("actual_truth_or_ais") or {}),
            )
        )
        for doc in data.get("supporting_documents") or []:
            if not isinstance(doc, dict):
                continue
            parsed = (
                doc
                if "detected_doc_type" in doc and "mapped_tax_payload" in doc
                else parse_tax_document(
                    raw_text=doc.get("raw_content") or doc.get("raw_text"),
                    raw_json=doc.get("raw_json"),
                    filename=str(doc.get("filename") or ""),
                    doc_type_hint=doc.get("doc_type"),
                    country_hint=country,
                )
            )
            dtype = parsed.get("detected_doc_type")
            mp = parsed.get("mapped_tax_payload") or {}
            if country == "AU":
                sal = mp.get("salary") or {}
                bp = mp.get("business_profession") or {}
                tp = mp.get("taxes_paid") or {}
                oi = mp.get("other_income") or {}
                cg = mp.get("capital_gains") or {}
                ded_mp = mp.get("deductions") or {}
                if _f(sal.get("gross_salary")) > 0:
                    ato_records.setdefault("stp_salary", _f(sal.get("gross_salary")))
                if _f(tp.get("payg_withheld")) > 0:
                    ato_records.setdefault("payg_withheld", _f(tp.get("payg_withheld")))
                if _f(tp.get("payg_instalments")) > 0:
                    ato_records.setdefault("payg_instalments", _f(tp.get("payg_instalments")))
                if _f(oi.get("bank_interest")) > 0:
                    ato_records.setdefault("bank_interest", _f(oi.get("bank_interest")))
                if _f(oi.get("franked_dividends")) > 0:
                    ato_records.setdefault("franked_dividends", _f(oi.get("franked_dividends")))
                    ato_records.setdefault("franked_dividend_cash", _f(oi.get("franked_dividends")))
                if _f(oi.get("franking_credits")) > 0:
                    ato_records.setdefault("franking_credits", _f(oi.get("franking_credits")))
                if _f(cg.get("au_ltcg_gross")) > 0:
                    ato_records.setdefault("gross_ltcg_held_12m", _f(cg.get("au_ltcg_gross")))
                if _f(ded_mp.get("personal_super_contribution")) > 0:
                    ato_records.setdefault("eligible_personal_super", _f(ded_mp.get("personal_super_contribution")))
                abn_t = _pick_nz(bp.get("turnover"), bp.get("abn_turnover"))
                if abn_t > 0:
                    ato_records.setdefault("abn_turnover", abn_t)
                if _f(bp.get("operating_expenses")) > 0:
                    ato_records.setdefault("operating_expenses", _f(bp.get("operating_expenses")))
                if dtype == "ato_noa":
                    noa_obj = mp.get("lodged_return") or parsed.get("notice_of_assessment")
                    if isinstance(noa_obj, dict) and noa_obj and not data.get("lodged_return"):
                        hydrated_noa = dict(noa_obj)
                        if (
                            hydrated_noa.get("taxable_income_lodged") is not None
                            and hydrated_noa.get("reported_salary") is None
                            and hydrated_noa.get("reported_gross_salary") is None
                            and hydrated_noa.get("gross_salary") is None
                        ):
                            hydrated_noa["reported_salary"] = hydrated_noa["taxable_income_lodged"]
                        if (
                            hydrated_noa.get("tax_liability_lodged") is not None
                            and hydrated_noa.get("tax_liability_filed") is None
                        ):
                            hydrated_noa["tax_liability_filed"] = hydrated_noa["tax_liability_lodged"]
                        data["lodged_return"] = hydrated_noa
            else:
                sal = mp.get("salary") or {}
                bp = mp.get("business_profession") or {}
                tp = mp.get("taxes_paid") or {}
                oi = mp.get("other_income") or {}
                cg = mp.get("capital_gains") or {}
                w2_v = _pick_nz(mp.get("w2_wages"), sal.get("w2_wages"), sal.get("gross_salary"))
                if w2_v > 0:
                    irs_records.setdefault("w2_wages", w2_v)
                nec_v = _pick_nz(mp.get("nec_1099_income"), bp.get("nec_1099_income"))
                if nec_v > 0:
                    irs_records.setdefault("nec_1099_gross", nec_v)
                    irs_records.setdefault("nec_1099_income", nec_v)
                wh_v = _pick_nz(mp.get("federal_withheld"), tp.get("federal_withheld"), tp.get("tds_salary"))
                if wh_v > 0:
                    irs_records.setdefault("federal_withheld", wh_v)
                int_v = _pick_nz(oi.get("taxable_interest"), oi.get("savings_interest"), oi.get("interest_1099_int"))
                if int_v > 0:
                    irs_records.setdefault("interest_1099_int", int_v)
                div_v = _pick_nz(oi.get("ordinary_dividends"), oi.get("dividends"), oi.get("dividends_1099_div"))
                if div_v > 0:
                    irs_records.setdefault("dividends_1099_div", div_v)
                cg_v = _pick_nz(cg.get("us_long_term_gains"), cg.get("us_short_term_gains"), mp.get("long_term_cg"), mp.get("short_term_cg"))
                if cg_v != 0.0:
                    irs_records.setdefault("cg_1099_b", cg_v)
        if country == "AU" and ato_records:
            data["ato_prefill_and_records"] = ato_records
        if country == "US" and irs_records:
            data["irs_transcript_and_records"] = irs_records

        aud_res = dict(audit_past_return(data, country=country))
        score = int(round(_f(aud_res.get("health_score", aud_res.get("audit_health_score")), 75)))
        status = aud_res.get("status") or (
            "healthy" if score >= 85 else ("needs_review" if score >= 65 else "action_required")
        )
        risk = str(aud_res.get("notice_risk") or aud_res.get("notice_risk_level") or "low").lower()
        ay_val = str(
            aud_res.get("financial_year")
            or aud_res.get("tax_year")
            or aud_res.get("assessment_year")
            or data.get("assessment_year")
            or ("2025-26" if country == "AU" else "2025")
        )
        return {
            **aud_res,
            "country": country,
            "assessment_year": ay_val,
            "health_score": score,
            "audit_health_score": score,
            "status": status,
            "notice_risk": risk,
            "notice_risk_level": risk,
        }

    ay = str(data.get("assessment_year") or "2025-26")
    filed = _strip_none(dict(data.get("filed_itr") or data.get("filed_return") or {}))
    truth = _strip_none(dict(data.get("actual_truth_or_ais") or data.get("actual_data") or {}))

    # Parse any attached supporting_documents automatically
    for doc in data.get("supporting_documents") or []:
        if not isinstance(doc, dict):
            continue
        parsed = (
            doc
            if "detected_doc_type" in doc and "mapped_tax_payload" in doc
            else parse_tax_document(
                raw_text=doc.get("raw_content") or doc.get("raw_text"),
                raw_json=doc.get("raw_json"),
                filename=str(doc.get("filename") or ""),
                doc_type_hint=doc.get("doc_type"),
                country_hint="IN",
            )
        )
        dtype = parsed.get("detected_doc_type")
        mp = parsed.get("mapped_tax_payload") or {}
        if dtype == "itr_json" and mp.get("filed_itr"):
            filed = {**mp["filed_itr"], **filed}
        elif dtype == "ais":
            oi = mp.get("other_income") or {}
            tp = mp.get("taxes_paid") or {}
            truth.setdefault("ais_savings_interest", _f(oi.get("savings_interest")))
            truth.setdefault("ais_fd_interest", _f(oi.get("fd_interest")))
            truth.setdefault("ais_dividends", _f(oi.get("dividends")))
            if _f(mp.get("salary", {}).get("gross_salary")) > 0:
                truth.setdefault("form16_gross_salary", _f(mp["salary"]["gross_salary"]))
            if (_f(tp.get("tds_salary")) + _f(tp.get("tds_other"))) > 0:
                truth.setdefault("form26as_total_tds", _f(tp.get("tds_salary")) + _f(tp.get("tds_other")))
        elif dtype == "form16":
            sal = mp.get("salary") or {}
            ded = mp.get("deductions") or {}
            if _f(sal.get("gross_salary")) > 0:
                truth.setdefault("form16_gross_salary", _f(sal.get("gross_salary")))
            if _f(sal.get("basic_plus_da")) > 0:
                truth.setdefault("basic_plus_da", _f(sal.get("basic_plus_da")))
            if _f(ded.get("sec_80ccd_2")) > 0:
                truth.setdefault("employer_nps_80ccd2_eligible", _f(ded.get("sec_80ccd_2")))

    claimed_ded = dict(filed.get("claimed_deductions") or filed.get("deductions_claimed") or {})
    if "sec_80d_self" not in claimed_ded and "sec_80d" in claimed_ded:
        claimed_ded["sec_80d_self"] = claimed_ded["sec_80d"]
    sal_actual = _f(truth.get("form16_gross_salary"), _f(filed.get("reported_gross_salary", filed.get("gross_salary"))))
    sav_int = _f(truth.get("ais_savings_interest"))
    fd_int = _f(truth.get("ais_fd_interest"))
    div_int = _f(truth.get("ais_dividends"))
    cg_ais = _f(truth.get("ais_capital_gains")) + _f(truth.get("ais_stcg_111a")) + _f(truth.get("ais_ltcg_112a"))
    claimed_tds_val = (
        _f(filed.get("tds_claimed"))
        if filed.get("tds_claimed") is not None
        else _f(filed.get("tax_paid_claimed"))
    )
    tds_actual = _f(truth.get("form26as_total_tds"), claimed_tds_val)
    sat_paid = _f(truth.get("self_assessment_tax_paid", filed.get("self_assessment_tax_paid")))

    filed_return_payload: Dict[str, Any] = {
        **filed,
        "itr_form_filed": filed.get("itr_form") or filed.get("itr_form_filed") or "ITR-1",
        "regime_filed": str(filed.get("regime_chosen") or filed.get("regime_filed") or "old").lower(),
        "gross_salary": _f(filed.get("reported_gross_salary", filed.get("gross_salary"))),
        "other_income": _f(filed.get("reported_other_income", filed.get("other_income"))),
        "capital_gains": _f(filed.get("reported_capital_gains", filed.get("capital_gains"))),
        "deductions_claimed": claimed_ded,
        "tds_claimed": claimed_tds_val,
        "self_assessment_tax_paid": sat_paid,
        "refund_claimed": _f(filed.get("refund_claimed")),
        "original_filing_date": data.get("filing_date") or "2025-07-20",
    }
    if filed.get("tax_liability_filed") is not None:
        filed_return_payload["tax_liability"] = _f(filed.get("tax_liability_filed"))
    elif filed.get("tax_paid") is not None:
        filed_return_payload["tax_liability"] = _f(filed.get("tax_paid"))
        filed_return_payload["tax_paid"] = _f(filed.get("tax_paid"))

    engine_audit_input: Dict[str, Any] = {
        **data,
        "assessment_year": ay,
        "original_filing_date": data.get("filing_date") or filed.get("original_filing_date") or "2025-07-20",
        "current_date": data.get("current_date") or "2026-11-27",
        "filed_return": filed_return_payload,
        "form16": {
            "gross_salary": sal_actual,
            "basic_salary": _f(truth.get("basic_plus_da"), sal_actual * 0.5),
            "hra_received": _f(truth.get("hra_received")),
            "rent_paid": _f(truth.get("rent_paid")),
            "is_metro": bool(truth.get("is_metro", False)),
            "professional_tax": _f(truth.get("professional_tax")),
            "employer_nps_80ccd2": _f(truth.get("employer_nps_80ccd2_eligible")),
            "tds_salary": min(tds_actual, claimed_tds_val or tds_actual),
        },
        "ais": {
            "salary": sal_actual,
            "savings_interest": sav_int,
            "fd_interest": fd_int,
            "dividends": div_int,
            "stcg_111a": _pick_nz(truth.get("ais_stcg_111a"), truth.get("ais_capital_gains")),
            "ltcg_112a": _f(truth.get("ais_ltcg_112a")),
            "sft_high_value_transactions": _f(truth.get("ais_sft_high_value_txns")),
        },
        "form26as": {
            "total_tds": tds_actual,
            "tds_total": tds_actual,
            "tcs_total": _f(truth.get("form26as_tcs")),
            "advance_tax": _f(truth.get("advance_tax_paid")),
            "self_assessment_tax": sat_paid,
        },
        "missed_deductions": {
            "sec_80c": max(0.0, _f(truth.get("eligible_80c")) - _f(claimed_ded.get("sec_80c"))),
            "sec_80ccd_1b": max(0.0, _f(truth.get("eligible_80ccd_1b")) - _f(claimed_ded.get("sec_80ccd_1b"))),
            "sec_80ccd_2": max(0.0, _f(truth.get("employer_nps_80ccd2_eligible")) - _f(claimed_ded.get("sec_80ccd_2"))),
            "sec_80d_self": max(0.0, _f(truth.get("eligible_80d_self")) - _f(claimed_ded.get("sec_80d_self"))),
            "sec_80d_parents": max(0.0, _f(truth.get("eligible_80d_senior_parents")) - _f(claimed_ded.get("sec_80d_parents"))),
            "parents_senior": bool(data.get("parents_senior_citizen", True)),
        },
        "actual_data": {
            "assessment_year": ay,
            "taxpayer_profile": {"age": int(_f(data.get("age"), 32)), "residential_status": "ROR"},
            "salary": {
                "gross_salary": sal_actual,
                "basic_salary": _f(truth.get("basic_plus_da"), sal_actual * 0.5),
                "hra_received": _f(truth.get("hra_received")),
                "rent_paid": _f(truth.get("rent_paid")),
                "is_metro": bool(truth.get("is_metro", False)),
                "professional_tax": _f(truth.get("professional_tax")),
                "employer_nps_80ccd2": _f(truth.get("employer_nps_80ccd2_eligible")),
            },
            "other_sources": {
                "savings_interest": sav_int,
                "fd_interest": fd_int,
                "dividends": div_int,
            },
            "deductions": {
                "sec_80c": max(_f(truth.get("eligible_80c")), _f(claimed_ded.get("sec_80c"))),
                "sec_80ccd_1b": max(_f(truth.get("eligible_80ccd_1b")), _f(claimed_ded.get("sec_80ccd_1b"))),
                "sec_80ccd_2": max(_f(truth.get("employer_nps_80ccd2_eligible")), _f(claimed_ded.get("sec_80ccd_2"))),
                "sec_80d_self": max(_f(truth.get("eligible_80d_self")), _f(claimed_ded.get("sec_80d_self"))),
                "sec_80d_parents": max(_f(truth.get("eligible_80d_senior_parents")), _f(claimed_ded.get("sec_80d_parents"))),
                "parents_senior": bool(data.get("parents_senior_citizen", True)),
            },
            "taxes_paid": {"tds_salary": tds_actual, "self_assessment_tax_paid": sat_paid},
        },
    }

    aud_res = dict(audit_past_return(engine_audit_input, country="IN"))

    score = int(round(_f(aud_res.get("health_score", aud_res.get("audit_health_score")), 70)))
    status = "healthy" if score >= 85 else ("needs_review" if score >= 65 else "action_required")
    risk = str(aud_res.get("notice_risk") or aud_res.get("notice_risk_level") or ("high" if fd_int > 0 else "low")).lower()

    nfi = dict(aud_res.get("net_financial_impact") or aud_res.get("financial_impact") or {})
    filed_sum = dict(aud_res.get("filed_summary") or {})
    opt_sum = dict(aud_res.get("recomputed_optimal_summary") or {})

    tax_filed = _f(nfi.get("tax_as_filed", filed_sum.get("total_tax_liability", filed.get("tax_liability_filed"))))
    opt_tax = _f(nfi.get("correct_optimal_tax", opt_sum.get("total_tax_liability")))
    opt_regime = str(nfi.get("optimal_regime") or opt_sum.get("recommended_regime") or opt_sum.get("regime") or "new").lower()
    overpaid = _f(nfi.get("net_overpaid_or_refundable", nfi.get("overpaid_refund_recoverable")))
    underpaid = _f(nfi.get("additional_tax_due", nfi.get("underpaid_tax_due")))
    unclaimed_tds = max(0.0, tds_actual - claimed_tds_val)
    underrep = max(0.0, (sav_int + fd_int + div_int) - _f(filed.get("reported_other_income", filed.get("other_income"))))

    norm_disc: List[Dict[str, Any]] = []
    for idx, d in enumerate(aud_res.get("discrepancies") or []):
        if isinstance(d, dict):
            norm_disc.append({
                **d,
                "id": d.get("id") or f"disc_{idx+1}",
                "category": d.get("category") or "mismatch",
                "severity": str(d.get("severity") or "medium").lower(),
                "item": d.get("item") or d.get("title") or d.get("source") or d.get("category") or "Discrepancy",
                "filed_amount": _f(d.get("filed_amount")),
                "ais_or_26as_amount": _f(d.get("ais_or_26as_amount", d.get("actual_amount"))),
                "difference": _f(d.get("difference")),
                "tax_impact_inr": _f(d.get("tax_impact_inr", d.get("tax_impact"))),
                "explanation": d.get("explanation") or d.get("plain_english") or "",
            })

    filed_other = _f(filed.get("reported_other_income", filed.get("other_income")))
    ais_other = sav_int + fd_int + div_int
    filed_tds = _f(filed.get("tax_paid_claimed", filed.get("tds_claimed")))
    matrix = aud_res.get("reconciliation_matrix") or [
        {
            "head": "Gross Salary (Sec 17)",
            "filed": _f(filed.get("reported_gross_salary", filed.get("gross_salary"))),
            "form16": sal_actual,
            "ais": sal_actual,
            "form26as": sal_actual,
            "status": "matched" if abs(_f(filed.get("reported_gross_salary", filed.get("gross_salary"))) - sal_actual) < 1 else "mismatch",
        },
        {
            "head": "Bank Interest & Dividends (AIS / 194A)",
            "filed": filed_other,
            "form16": 0.0,
            "ais": ais_other,
            "form26as": fd_int,
            "status": "matched" if abs(filed_other - ais_other) < 1 else "omitted_in_itr",
        },
        {
            "head": "Employer NPS u/s 80CCD(2)",
            "filed": _f(claimed_ded.get("sec_80ccd_2")),
            "form16": _f(truth.get("employer_nps_80ccd2_eligible")),
            "ais": _f(truth.get("employer_nps_80ccd2_eligible")),
            "form26as": 0.0,
            "status": "matched" if _f(claimed_ded.get("sec_80ccd_2")) >= _f(truth.get("employer_nps_80ccd2_eligible")) else "missed_deduction",
        },
        {
            "head": "Total TDS / Taxes Credited",
            "filed": filed_tds,
            "form16": filed_tds,
            "ais": tds_actual,
            "form26as": tds_actual,
            "status": "matched" if abs(filed_tds - tds_actual) < 1 else "unclaimed_tds",
        },
    ]

    rem_raw = dict(aud_res.get("remediation") or aud_res.get("remediation_recommendation") or {})
    rec_sec = str(rem_raw.get("recommended_section") or "139(5)")
    remediation = {
        **rem_raw,
        "recommended_section": rec_sec,
        "form_type": rem_raw.get("form_type") or rem_raw.get("filing_type_label") or f"Return u/s {rec_sec}",
        "deadline": rem_raw.get("deadline") or "December 31 of Assessment Year (or 48 months from end of AY for ITR-U u/s 139(8A))",
        "additional_tax_pct": _f(rem_raw.get("additional_tax_pct")),
        "can_claim_refund": bool(rem_raw.get("can_claim_refund", "139(8A)" not in rec_sec)),
        "steps": rem_raw.get("steps") or rem_raw.get("step_by_step_fix") or [
            "Download AIS JSON and Form 26AS from eportal.incometax.gov.in to confirm all 194A/192 entries.",
            f"Export corrected ITR JSON from TaxFiler under optimal ({opt_regime.upper()}) regime.",
            f"Submit online under Section {rec_sec} referencing your original 15-digit Ack Number and e-Verify with Aadhaar OTP.",
        ],
    }

    summary_str = (
        aud_res.get("summary")
        or (
            f"Audit found {len(norm_disc)} issue(s): net ₹{overpaid:,.0f} recoverable tax/TDS savings"
            if overpaid > 0
            else f"Audit found {len(norm_disc)} compliance item(s) across AIS & Form 26AS."
        )
    )

    return {
        **aud_res,
        "country": "IN",
        "assessment_year": ay,
        "health_score": score,
        "audit_health_score": score,
        "status": status,
        "notice_risk": risk,
        "notice_risk_level": risk,
        "summary": summary_str,
        "financial_impact": {
            "tax_as_filed": tax_filed,
            "correct_optimal_tax": opt_tax,
            "optimal_regime": opt_regime,
            "net_overpaid_or_refundable": overpaid,
            "additional_tax_due": underpaid,
            "unclaimed_tds": unclaimed_tds,
            "underreported_income_total": underrep,
        },
        "discrepancies": norm_disc,
        "reconciliation_matrix": matrix,
        "remediation": remediation,
    }


def run_export_itr_json(raw_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run `tax_engine.export_return_json` and return downloadable portal JSON + summary."""
    from tax_engine import export_return_json

    eng_in = to_engine_calc_payload(raw_payload)
    country = eng_in.get("country", "IN")
    res = dict(export_return_json(eng_in, country=country))
    calc = run_calculate(raw_payload)

    default_regime = "new" if country == "IN" else ("resident_stage3" if country == "AU" else "standard")
    chosen = str(
        raw_payload.get("chosen_regime")
        or calc.get("recommended_regime")
        or default_regime
    ).lower()

    itr_form = str(res.get("itr_form") or res.get("form_type") or calc["itr_form"]["recommended"])
    ay = str(res.get("assessment_year") or res.get("financial_year") or res.get("tax_year") or calc["assessment_year"])
    return_payload = res.get("itr_json") or res.get("return_json") or {}

    if country == "AU":
        filename = res.get("filename") or f"TaxFiler_AU_{itr_form.replace(' ', '')}_FY{ay}.json"
        upload_checklist = res.get("upload_checklist") or [
            "Log in to myGov -> ATO Online Services (myTax) or share with your Registered Tax Agent.",
            f"Verify pre-filled STP Income Statements, bank interest, and franked dividends for FY {ay}.",
            f"Review {itr_form} schedule totals in `{filename}` and submit before 31 October (or agent lodgement deadline).",
        ]
    elif country == "US":
        filename = res.get("filename") or f"TaxFiler_US_{itr_form.replace(' ', '')}_TY{ay}.json"
        upload_checklist = res.get("upload_checklist") or [
            "Verify W-2, 1099-NEC, 1099-INT/DIV, and 1099-B totals against your IRS Wage & Income Transcript.",
            f"Review {itr_form} schedules and elections in `{filename}`.",
            f"E-file TY {ay} {itr_form} via IRS Free File, Direct File, or an authorized e-file provider by April 15 (or Oct 15 with Form 4868).",
        ]
    else:
        pan = eng_in.get("taxpayer_profile", {}).get("pan") or "ABCDE1234F"
        filename = res.get("filename") or f"TaxFiler_{itr_form.replace('-', '')}_AY{ay}_{pan}.json"
        upload_checklist = res.get("upload_checklist") or [
            "Log in to https://eportal.incometax.gov.in with PAN / Aadhaar.",
            f"Go to e-File -> Income Tax Returns -> File Income Tax Return -> AY {ay} -> Mode: Offline.",
            f"Attach `{filename}` and verify pre-validated Refund Bank Account.",
            "Complete Aadhaar OTP e-Verification within 30 days of submission!",
        ]

    return {
        **res,
        "country": country,
        "itr_form": itr_form,
        "assessment_year": ay,
        "chosen_regime": chosen,
        "filename": filename,
        "itr_json": return_payload,
        "return_json": return_payload,
        "computation_summary": res.get("summary") or calc.get(f"{chosen}_regime", calc["new_regime"]),
        "upload_checklist": upload_checklist,
    }


def run_residency_check(raw_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run `tax_engine.check_residential_status` with clean input/output mapping."""
    from tax_engine import check_residential_status

    country = str(raw_payload.get("country") or "IN").strip().upper()
    if country in ("AU", "US"):
        res = dict(check_residential_status(dict(raw_payload), country=country))
        status = str(res.get("status") or ("RESIDENT" if country == "AU" else "RESIDENT_ALIEN")).upper()
        ay_val = str(
            res.get("assessment_year")
            or res.get("financial_year")
            or res.get("tax_year")
            or raw_payload.get("assessment_year")
            or raw_payload.get("financial_year")
            or raw_payload.get("tax_year")
            or ("2025-26" if country == "AU" else "2025")
        )
        return {
            **res,
            "country": country,
            "assessment_year": ay_val,
            "status": status,
            "status_full": res.get("status_full") or res.get("category_title") or status,
            "section": res.get("section") or (
                "ITAA 1936 s 6(1)" if country == "AU" else "IRC § 7701(b) Substantial Presence Test"
            ),
            "rule_triggered": res.get("rule_triggered") or "",
            "taxable_scope": res.get("taxable_scope") or {},
            "plain_english": res.get("plain_english") or "",
            "checklist": res.get("checklist") or [],
        }

    days_curr = int(_f(raw_payload.get("days_in_india_current_fy"), 182))
    days_4 = int(_f(raw_payload.get("days_in_india_preceding_4_fys", raw_payload.get("days_in_india_prev_4_fys")), 365))
    days_7 = int(_f(raw_payload.get("days_in_india_preceding_7_fys", raw_payload.get("days_in_india_prev_7_fys")), 730))
    res_2_of_10 = bool(raw_payload.get("resident_in_2_of_10_preceding_fys", True))

    eng_in = {
        **raw_payload,
        "country": country,
        "days_in_india_current_fy": days_curr,
        "days_in_india_prev_4_fys": days_4,
        "days_in_india_prev_7_fys": days_7,
        "resident_years_in_prev_10_fys": 2 if res_2_of_10 else 0,
        "indian_citizen_or_pio": bool(raw_payload.get("is_indian_citizen_or_pio", True)),
        "left_india_for_employment": bool(raw_payload.get("left_india_for_employment_or_crew", False)),
        "visiting_india": bool(raw_payload.get("visiting_india_from_abroad", False)),
        "indian_income_exceeds_15l": bool(raw_payload.get("india_sourced_income_exceeds_15l", False)),
        "liable_to_tax_abroad": bool(raw_payload.get("tax_liable_in_any_other_country", True)),
    }

    res = dict(check_residential_status(eng_in, country=country))
    status = str(res.get("status") or "ROR").upper()
    titles = {
        "ROR": "Resident and Ordinarily Resident (ROR)",
        "RNOR": "Resident but Not Ordinarily Resident (RNOR)",
        "NRI": "Non-Resident (NRI)",
    }
    sched_fa = bool(res.get("schedule_fa_required", status == "ROR"))
    f67 = bool(res.get("dtaa_form_67_eligible", status == "ROR"))
    rules = res.get("rules_triggered") or []
    rule_str = "; ".join(str(x) for x in rules) if isinstance(rules, list) else str(rules or "Section 6 physical presence test")

    scope_map = {
        "ROR": ("Taxable in India", "Taxable in India (claim DTAA credit via Form 67)"),
        "RNOR": ("Taxable in India", "Exempt outside India (unless derived from business controlled in India)"),
        "NRI": ("Taxable in India", "Exempt — foreign salary, foreign RSUs & overseas gains not taxable in India"),
    }
    ind_scope, for_scope = scope_map.get(status, scope_map["ROR"])

    return {
        **res,
        "country": country,
        "status": status,
        "status_full": res.get("category_title") or titles.get(status, status),
        "section": "Section 6",
        "rule_triggered": rule_str,
        "taxable_scope": {
            "indian_income": ind_scope,
            "foreign_income": for_scope,
            "schedule_fa_required": sched_fa,
            "form_67_dtaa_applicable": f67,
        },
        "plain_english": res.get("tax_scope_summary") or f"Based on {days_curr} days in India in the current FY, your status under Section 6 is {titles.get(status, status)}.",
        "checklist": [
            "Maintain passport entry/exit stamps & travel log for Section 6 verification.",
            "Mandatory Schedule FA disclosure in ITR-2/ITR-3 for all foreign RSUs/ESPP/bank accounts (₹10L Black Money Act penalty if omitted)!" if sched_fa else "Schedule FA is NOT required for NRI / RNOR taxpayers.",
            "File Form 67 online before ITR submission to claim US/foreign tax credit under DTAA." if f67 else "Report NRO interest & Indian capital gains in ITR-2 (ITR-1 is not allowed for NRIs).",
        ],
    }
