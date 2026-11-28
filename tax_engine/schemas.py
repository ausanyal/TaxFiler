"""Schemas and payload normalization for the multi-country TaxFiler tax engine.

Designed for 100% deterministic tax computation across India (IN) and USA (US).
Works seamlessly with both plain Python dicts and Pydantic v1/v2 BaseModel instances
without requiring external packages when run in bare stdlib environments.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Any

SUPPORTED_ASSESSMENT_YEARS: list[str] = [
    "2024-25",
    "2025-26",
    "2026-27",
    "2027-28",
]

AY_TO_FY: dict[str, str] = {
    "2024-25": "2023-24",
    "2025-26": "2024-25",
    "2026-27": "2025-26",
    "2027-28": "2026-27",
}

FY_TO_AY: dict[str, str] = {v: k for k, v in AY_TO_FY.items()}

SUPPORTED_COUNTRIES: list[dict[str, Any]] = [
    {
        "code": "IN",
        "name": "India",
        "currency": "INR",
        "currency_symbol": "₹",
        "status": "active",
        "supported_years": SUPPORTED_ASSESSMENT_YEARS,
        "supported_forms": ["ITR-1", "ITR-2", "ITR-3", "ITR-4"],
        "authority": "Income Tax Department, Government of India",
        "portal_url": "https://eportal.incometax.gov.in",
    },
    {
        "code": "US",
        "name": "United States",
        "currency": "USD",
        "currency_symbol": "$",
        "status": "preview",
        "supported_years": ["2025", "2026"],
        "supported_forms": ["Form 1040"],
        "authority": "Internal Revenue Service (IRS)",
        "portal_url": "https://www.irs.gov",
    },
]


def to_plain_dict(obj: Any) -> dict[str, Any]:
    """Convert a dict, dataclass, or Pydantic BaseModel (v1/v2) into a plain dict."""
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return dict(obj)
    if is_dataclass(obj) and not isinstance(obj, type):
        return asdict(obj)
    if hasattr(obj, "model_dump") and callable(obj.model_dump):
        return dict(obj.model_dump())
    if hasattr(obj, "dict") and callable(obj.dict):
        return dict(obj.dict())
    raise TypeError(f"Expected dict, dataclass, or Pydantic model, got {type(obj).__name__}")


def _num(val: Any, default: float = 0.0) -> float:
    """Safely coerce numeric input (int, float, numeric string with commas/₹) to float."""
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        cleaned = (
            val.strip()
            .replace(",", "")
            .replace("₹", "")
            .replace("$", "")
            .replace("INR", "")
            .replace("Rs.", "")
            .replace("Rs", "")
            .strip()
        )
        if not cleaned:
            return default
        try:
            return float(cleaned)
        except ValueError:
            return default
    return default


def _non_neg(val: Any, default: float = 0.0) -> float:
    return max(0.0, _num(val, default))


def normalize_assessment_year(ay_or_fy: Any, default: str = "2026-27") -> str:
    """Normalize AY strings like 'AY 2026-27', '2026-27', or 'FY 2025-26' into '2026-27'."""
    if not ay_or_fy or not isinstance(ay_or_fy, str):
        return default
    raw = ay_or_fy.strip().upper()
    is_fy = raw.startswith("FY") or raw.startswith("TAX YEAR") or raw.startswith("TY")
    cleaned = (
        raw.replace("ASSESSMENT YEAR", "")
        .replace("FINANCIAL YEAR", "")
        .replace("TAX YEAR", "")
        .replace("AY", "")
        .replace("FY", "")
        .replace("TY", "")
        .replace(" ", "")
        .strip()
    )
    # Normalize 2025-2026 -> 2025-26
    parts = cleaned.split("-")
    if len(parts) == 2 and len(parts[0]) == 4 and len(parts[1]) == 4:
        cleaned = f"{parts[0]}-{parts[1][2:]}"
    if is_fy and cleaned in FY_TO_AY:
        return FY_TO_AY[cleaned]
    if cleaned in SUPPORTED_ASSESSMENT_YEARS:
        return cleaned
    return default


@dataclass
class TaxpayerProfileInput:
    name: str = ""
    pan: str = ""
    age: int = 30
    residential_status: str = "ROR"  # ROR | RNOR | NRI
    employer_type: str = "private"  # private | central_govt | state_govt | psu
    preferred_regime: str = "auto"  # auto | new | old


@dataclass
class SalaryInput:
    gross_salary: float = 0.0
    basic_salary: float = 0.0
    dearness_allowance: float = 0.0
    hra_received: float = 0.0
    rent_paid: float = 0.0
    is_metro: bool = False
    professional_tax: float = 0.0
    employer_nps_80ccd2: float = 0.0
    other_exempt_allowances_old: float = 0.0
    perquisites: float = 0.0
    profits_in_lieu: float = 0.0


@dataclass
class HousePropertyInput:
    self_occupied_interest: float = 0.0
    annual_rent_received: float = 0.0
    municipal_taxes_paid: float = 0.0
    let_out_interest: float = 0.0
    pre_construction_interest: float = 0.0
    pre_construction_interest_total: float = 0.0
    renovation_loan_interest: float = 0.0
    property_type: str = "self_occupied"
    property_count: int = 1


@dataclass
class BusinessProfessionInput:
    sec_44ada_gross_receipts: float = 0.0
    sec_44ada_declared_profit: float | None = None
    sec_44ada_cash_pct: float = 0.0
    sec_44ad_digital_turnover: float = 0.0
    sec_44ad_cash_turnover: float = 0.0
    sec_44ad_declared_profit: float | None = None
    regular_business_profit: float = 0.0
    has_intraday_or_fno: bool = False
    is_partner_in_firm: bool = False


@dataclass
class RealEstateLTCGInput:
    sale_price: float = 0.0
    transfer_expenses: float = 0.0
    purchase_cost: float = 0.0
    improvement_cost: float = 0.0
    purchase_fy: str = "2015-16"
    improvement_fy: str | None = None
    sale_fy: str | None = None
    acquired_before_23_jul_2024: bool = True
    sold_on_or_after_23_jul_2024: bool = True


@dataclass
class CapitalGainsInput:
    stcg_111a: float = 0.0
    stcg_111a_pre_23_jul_2024: float = 0.0
    stcg_111a_post_23_jul_2024: float = 0.0
    ltcg_112a: float = 0.0
    ltcg_112a_pre_23_jul_2024: float = 0.0
    ltcg_112a_post_23_jul_2024: float = 0.0
    stcg_other: float = 0.0
    debt_mf_50aa: float = 0.0
    ltcg_112_other: float = 0.0
    ltcg_112_pre_23_jul_2024: float = 0.0
    real_estate_ltcg: RealEstateLTCGInput = field(default_factory=RealEstateLTCGInput)
    vda_crypto_gains: float = 0.0
    vda_crypto_losses: float = 0.0
    stcl_setoff_or_bf: float = 0.0
    ltcl_setoff_or_bf: float = 0.0


@dataclass
class OtherSourcesInput:
    savings_interest: float = 0.0
    fd_interest: float = 0.0
    dividends: float = 0.0
    family_pension: float = 0.0
    other_income: float = 0.0
    lottery_winnings_115bb: float = 0.0
    agricultural_income: float = 0.0


@dataclass
class DeductionsInput:
    sec_80c: float = 0.0
    sec_80ccd_1b: float = 0.0
    sec_80ccd_2: float = 0.0
    sec_80d_self: float = 0.0
    sec_80d_parents: float = 0.0
    parents_senior: bool = False
    preventive_health_checkup: float = 0.0
    sec_80e: float = 0.0
    sec_80eeb: float = 0.0
    sec_80ee_80eea: float = 0.0
    sec_80gg: float | None = None
    sec_80g: float = 0.0
    sec_80tta: float | None = None
    sec_80ttb: float | None = None
    sec_80dd_80u: float = 0.0
    other_deductions: float = 0.0


@dataclass
class TaxesPaidAndFilingInput:
    tds_salary: float = 0.0
    tds_other: float = 0.0
    tcs: float = 0.0
    advance_tax_paid: float = 0.0
    advance_tax_q1: float = 0.0  # by Jun 15
    advance_tax_q2: float = 0.0  # Jul 16 - Sep 15 (or cumulative if specified)
    advance_tax_q3: float = 0.0  # Sep 16 - Dec 15
    advance_tax_q4: float = 0.0  # Dec 16 - Mar 15
    self_assessment_tax_paid: float = 0.0
    foreign_tax_credit_67: float = 0.0
    filing_date: str | None = None
    due_date: str | None = None


@dataclass
class ForeignAndEligibilityFlags:
    has_foreign_assets: bool = False
    foreign_income: float = 0.0
    is_director: bool = False
    holds_unlisted_equity: bool = False


@dataclass
class IndiaTaxCalculationInput:
    assessment_year: str = "2026-27"
    taxpayer_profile: TaxpayerProfileInput = field(default_factory=TaxpayerProfileInput)
    salary: SalaryInput = field(default_factory=SalaryInput)
    house_property: HousePropertyInput = field(default_factory=HousePropertyInput)
    business_profession: BusinessProfessionInput = field(default_factory=BusinessProfessionInput)
    capital_gains: CapitalGainsInput = field(default_factory=CapitalGainsInput)
    other_sources: OtherSourcesInput = field(default_factory=OtherSourcesInput)
    deductions: DeductionsInput = field(default_factory=DeductionsInput)
    taxes_paid: TaxesPaidAndFilingInput = field(default_factory=TaxesPaidAndFilingInput)
    flags: ForeignAndEligibilityFlags = field(default_factory=ForeignAndEligibilityFlags)


def normalize_india_tax_input(payload: dict[str, Any] | Any) -> IndiaTaxCalculationInput:
    """Normalize flexible nested OR flat dictionary payloads into IndiaTaxCalculationInput."""
    raw = to_plain_dict(payload)

    ay_raw = raw.get("assessment_year") or raw.get("ay")
    if not ay_raw and raw.get("financial_year"):
        ay_raw = f"FY {raw['financial_year']}"
    ay = normalize_assessment_year(ay_raw, default="2026-27")

    prof_raw = to_plain_dict(raw.get("taxpayer_profile") or raw.get("profile") or {})
    age_val = int(_num(prof_raw.get("age", raw.get("age", 30)), 30))
    age_cat = str(prof_raw.get("age_category", raw.get("age_category", ""))).lower()
    if "below" not in age_cat:
        if "super" in age_cat or "80" in age_cat:
            age_val = max(age_val, 80)
        elif "senior" in age_cat or "60_79" in age_cat or "60+" in age_cat:
            age_val = max(age_val, 60)

    res_status = str(
        prof_raw.get("residential_status", raw.get("residential_status", "ROR"))
    ).upper()
    if res_status not in ("ROR", "RNOR", "NRI"):
        res_status = "NRI" if "NR" in res_status and "RNOR" not in res_status else "ROR"

    profile = TaxpayerProfileInput(
        name=str(prof_raw.get("name", raw.get("name", "")) or ""),
        pan=str(prof_raw.get("pan", raw.get("pan", "")) or "").upper(),
        age=max(0, age_val),
        residential_status=res_status,
        employer_type=str(
            prof_raw.get("employer_type", raw.get("employer_type", "private")) or "private"
        ).lower(),
        preferred_regime=str(
            prof_raw.get("preferred_regime", raw.get("preferred_regime", "auto")) or "auto"
        ).lower(),
    )

    sal_raw = (
        to_plain_dict(raw.get("salary"))
        if isinstance(raw.get("salary"), dict)
        else {"gross_salary": _non_neg(raw.get("salary", 0.0))}
    )
    basic_sal = _non_neg(
        sal_raw.get(
            "basic_salary",
            raw.get("basic_salary", sal_raw.get("basic_plus_da", raw.get("basic_plus_da", 0.0))),
        )
    )
    da_sal = _non_neg(sal_raw.get("dearness_allowance", raw.get("dearness_allowance", 0.0)))
    hra_rec = _non_neg(sal_raw.get("hra_received", raw.get("hra_received", 0.0)))
    perq = _non_neg(sal_raw.get("perquisites", raw.get("perquisites", 0.0)))
    profits_lieu = _non_neg(sal_raw.get("profits_in_lieu", raw.get("profits_in_lieu", 0.0)))
    other_allow = _non_neg(sal_raw.get("other_allowances", raw.get("other_allowances", 0.0)))

    gross_sal = _non_neg(
        sal_raw.get("gross_salary", raw.get("gross_salary", sal_raw.get("gross", 0.0)))
    )
    component_sum = basic_sal + da_sal + hra_rec + perq + profits_lieu + other_allow
    if gross_sal == 0.0 and component_sum > 0.0:
        gross_sal = component_sum

    city_str = str(sal_raw.get("city", raw.get("city", "")) or "").strip().lower()
    is_metro = bool(sal_raw.get("is_metro", raw.get("is_metro", False))) or city_str in {
        "mumbai",
        "delhi",
        "new delhi",
        "kolkata",
        "chennai",
    }

    salary = SalaryInput(
        gross_salary=gross_sal,
        basic_salary=basic_sal,
        dearness_allowance=da_sal,
        hra_received=hra_rec,
        rent_paid=_non_neg(sal_raw.get("rent_paid", raw.get("rent_paid", 0.0))),
        is_metro=is_metro,
        professional_tax=_non_neg(
            sal_raw.get("professional_tax", raw.get("professional_tax", 0.0))
        ),
        employer_nps_80ccd2=_non_neg(
            sal_raw.get("employer_nps_80ccd2", raw.get("employer_nps_80ccd2", 0.0))
        ),
        other_exempt_allowances_old=_non_neg(
            sal_raw.get(
                "other_exempt_allowances_old",
                raw.get(
                    "other_exempt_allowances_old",
                    sal_raw.get("other_exempt_allowances", sal_raw.get("lta_exempt", 0.0)),
                ),
            )
        ),
        perquisites=perq,
        profits_in_lieu=profits_lieu,
    )

    hp_raw = to_plain_dict(raw.get("house_property") or {})
    hp_type = str(hp_raw.get("type", hp_raw.get("property_type", "self_occupied")) or "").lower()
    rent_rec = _non_neg(
        hp_raw.get(
            "annual_rent_received",
            raw.get(
                "annual_rent_received",
                hp_raw.get("gross_rent_received", hp_raw.get("rental_income", 0.0)),
            ),
        )
    )
    hl_int_generic = _non_neg(
        hp_raw.get("home_loan_interest", hp_raw.get("interest_paid", raw.get("home_loan_interest", 0.0)))
    )
    self_occ_int = _non_neg(
        hp_raw.get("self_occupied_interest", raw.get("self_occupied_interest", 0.0))
    )
    let_out_int = _non_neg(
        hp_raw.get("let_out_interest", raw.get("let_out_interest", 0.0))
    )
    if hl_int_generic > 0.0 and self_occ_int == 0.0 and let_out_int == 0.0:
        if hp_type == "let_out" or rent_rec > 0.0:
            let_out_int = hl_int_generic
        else:
            self_occ_int = hl_int_generic

    house_property = HousePropertyInput(
        self_occupied_interest=self_occ_int,
        annual_rent_received=rent_rec,
        municipal_taxes_paid=_non_neg(
            hp_raw.get("municipal_taxes_paid", raw.get("municipal_taxes_paid", 0.0))
        ),
        let_out_interest=let_out_int,
        pre_construction_interest=_non_neg(hp_raw.get("pre_construction_interest", 0.0)),
        pre_construction_interest_total=_non_neg(
            hp_raw.get("pre_construction_interest_total", raw.get("pre_construction_interest_total", 0.0))
        ),
        renovation_loan_interest=_non_neg(
            hp_raw.get("renovation_loan_interest", raw.get("renovation_loan_interest", 0.0))
        ),
        property_type="let_out" if (hp_type == "let_out" or rent_rec > 0.0) else "self_occupied",
        property_count=max(1, int(_num(hp_raw.get("property_count", 1), 1))),
    )

    bp_raw = to_plain_dict(raw.get("business_profession") or raw.get("business") or {})
    ada_gross = _non_neg(
        bp_raw.get(
            "sec_44ada_gross_receipts",
            raw.get("sec_44ada_gross_receipts", bp_raw.get("freelance_receipts", 0.0)),
        )
    )
    decl_44ada = bp_raw.get("sec_44ada_declared_profit", raw.get("sec_44ada_declared_profit"))
    if decl_44ada is None and bp_raw.get("sec_44ada_declared_profit_pct") is not None and ada_gross > 0:
        pct_val = max(50.0, _non_neg(bp_raw.get("sec_44ada_declared_profit_pct"), 50.0))
        decl_44ada = ada_gross * (pct_val / 100.0)
    decl_44ad = bp_raw.get("sec_44ad_declared_profit", raw.get("sec_44ad_declared_profit"))
    business_profession = BusinessProfessionInput(
        sec_44ada_gross_receipts=ada_gross,
        sec_44ada_declared_profit=_non_neg(decl_44ada) if decl_44ada is not None else None,
        sec_44ada_cash_pct=_non_neg(bp_raw.get("sec_44ada_cash_pct", 0.0)),
        sec_44ad_digital_turnover=_non_neg(
            bp_raw.get("sec_44ad_digital_turnover", raw.get("sec_44ad_digital_turnover", 0.0))
        ),
        sec_44ad_cash_turnover=_non_neg(
            bp_raw.get("sec_44ad_cash_turnover", raw.get("sec_44ad_cash_turnover", 0.0))
        ),
        sec_44ad_declared_profit=_non_neg(decl_44ad) if decl_44ad is not None else None,
        regular_business_profit=_num(
            bp_raw.get("regular_business_profit", raw.get("regular_business_profit", 0.0))
        ),
        has_intraday_or_fno=bool(
            bp_raw.get("has_intraday_or_fno", raw.get("has_intraday_or_fno", False))
        ),
        is_partner_in_firm=bool(
            bp_raw.get("is_partner_in_firm", raw.get("is_partner_in_firm", False))
        ),
    )

    cg_raw = to_plain_dict(raw.get("capital_gains") or {})
    re_raw = to_plain_dict(cg_raw.get("real_estate_ltcg") or raw.get("real_estate_ltcg") or {})
    prop_sale = _non_neg(
        re_raw.get("sale_price", cg_raw.get("property_sale_consideration", 0.0))
    )
    prop_cost = _non_neg(
        re_raw.get("purchase_cost", cg_raw.get("property_purchase_cost", 0.0))
    )
    prop_fy = str(
        re_raw.get("purchase_fy", cg_raw.get("property_purchase_fy", "2015-16")) or "2015-16"
    )
    prop_post_jul23 = bool(
        re_raw.get(
            "sold_on_or_after_23_jul_2024",
            cg_raw.get("property_sale_post_jul23", True),
        )
    )
    real_estate_ltcg = RealEstateLTCGInput(
        sale_price=prop_sale,
        transfer_expenses=_non_neg(re_raw.get("transfer_expenses", 0.0)),
        purchase_cost=prop_cost,
        improvement_cost=_non_neg(re_raw.get("improvement_cost", 0.0)),
        purchase_fy=prop_fy,
        improvement_fy=re_raw.get("improvement_fy"),
        sale_fy=re_raw.get("sale_fy"),
        acquired_before_23_jul_2024=bool(re_raw.get("acquired_before_23_jul_2024", True)),
        sold_on_or_after_23_jul_2024=prop_post_jul23,
    )

    vda_raw_gain = _num(
        cg_raw.get("vda_crypto_gains", raw.get("vda_crypto_gains", cg_raw.get("crypto_gains", 0.0)))
    )
    vda_losses = _non_neg(
        cg_raw.get("vda_crypto_losses", raw.get("vda_crypto_losses", cg_raw.get("crypto_losses", 0.0)))
    )
    if vda_raw_gain < 0:
        vda_losses += abs(vda_raw_gain)
        vda_raw_gain = 0.0
    if "vda_sale_consideration" in cg_raw:
        vda_net = _non_neg(cg_raw.get("vda_sale_consideration")) - _non_neg(
            cg_raw.get("vda_cost_of_acquisition", 0.0)
        )
        if vda_net >= 0:
            vda_raw_gain += vda_net
        else:
            vda_losses += abs(vda_net)

    stcg_111a_val = _num(cg_raw.get("stcg_111a", raw.get("stcg_111a", cg_raw.get("stcg_equity", 0.0))))
    ltcg_112a_val = _num(cg_raw.get("ltcg_112a", raw.get("ltcg_112a", cg_raw.get("ltcg_equity", 0.0))))
    stcl_extra = 0.0
    ltcl_extra = 0.0
    if stcg_111a_val < 0:
        stcl_extra += abs(stcg_111a_val)
        stcg_111a_val = 0.0
    if ltcg_112a_val < 0:
        ltcl_extra += abs(ltcg_112a_val)
        ltcg_112a_val = 0.0

    capital_gains = CapitalGainsInput(
        stcg_111a=stcg_111a_val,
        stcg_111a_pre_23_jul_2024=_non_neg(
            cg_raw.get("stcg_111a_pre_23_jul_2024", cg_raw.get("stcg_111a_pre_jul23", 0.0))
        ),
        stcg_111a_post_23_jul_2024=_non_neg(
            cg_raw.get("stcg_111a_post_23_jul_2024", cg_raw.get("stcg_111a_post_jul23", 0.0))
        ),
        ltcg_112a=ltcg_112a_val,
        ltcg_112a_pre_23_jul_2024=_non_neg(
            cg_raw.get("ltcg_112a_pre_23_jul_2024", cg_raw.get("ltcg_112a_pre_jul23", 0.0))
        ),
        ltcg_112a_post_23_jul_2024=_non_neg(
            cg_raw.get("ltcg_112a_post_23_jul_2024", cg_raw.get("ltcg_112a_post_jul23", 0.0))
        ),
        stcg_other=_num(cg_raw.get("stcg_other", raw.get("stcg_other", 0.0))),
        debt_mf_50aa=_num(
            cg_raw.get("debt_mf_50aa", raw.get("debt_mf_50aa", cg_raw.get("debt_mf_gains", 0.0)))
        ),
        ltcg_112_other=_non_neg(cg_raw.get("ltcg_112_other", raw.get("ltcg_112_other", 0.0))),
        ltcg_112_pre_23_jul_2024=_non_neg(cg_raw.get("ltcg_112_pre_23_jul_2024", 0.0)),
        real_estate_ltcg=real_estate_ltcg,
        vda_crypto_gains=vda_raw_gain,
        vda_crypto_losses=vda_losses,
        stcl_setoff_or_bf=_non_neg(cg_raw.get("stcl_setoff_or_bf", cg_raw.get("stcl", 0.0))) + stcl_extra,
        ltcl_setoff_or_bf=_non_neg(cg_raw.get("ltcl_setoff_or_bf", cg_raw.get("ltcl", 0.0))) + ltcl_extra,
    )

    os_sources_dict = to_plain_dict(raw.get("other_sources")) if isinstance(raw.get("other_sources"), dict) else {}
    os_income_dict = to_plain_dict(raw.get("other_income")) if isinstance(raw.get("other_income"), dict) else {}
    os_raw = {**os_income_dict, **os_sources_dict}
    flat_other_inc = _non_neg(raw.get("other_income")) if not isinstance(raw.get("other_income"), dict) else 0.0
    foreign_inc_os = _non_neg(os_income_dict.get("foreign_income_inr", os_sources_dict.get("foreign_income_inr", 0.0)))
    foreign_tax_os = _non_neg(os_income_dict.get("foreign_tax_paid_inr", os_sources_dict.get("foreign_tax_paid_inr", 0.0)))

    raw_misc_other = _non_neg(
        os_sources_dict.get(
            "other_income",
            os_income_dict.get("other_taxable_income", os_income_dict.get("other_income", flat_other_inc)),
        )
    )
    # Prevent double counting when caller passes BOTH `other_income.foreign_income_inr` AND puts that same figure in `other_sources.other_income`
    if (
        foreign_inc_os > 0.0
        and os_sources_dict
        and os_income_dict
        and _non_neg(os_income_dict.get("other_taxable_income", 0.0)) == 0.0
        and abs(raw_misc_other - foreign_inc_os) < 1e-6
    ):
        raw_misc_other = 0.0

    other_sources = OtherSourcesInput(
        savings_interest=_non_neg(
            os_raw.get("savings_interest", raw.get("savings_interest", 0.0))
        ),
        fd_interest=_non_neg(os_raw.get("fd_interest", raw.get("fd_interest", 0.0))),
        dividends=_non_neg(os_raw.get("dividends", raw.get("dividends", 0.0))),
        family_pension=_non_neg(os_raw.get("family_pension", raw.get("family_pension", 0.0))),
        other_income=raw_misc_other,
        lottery_winnings_115bb=_non_neg(
            os_raw.get("lottery_winnings_115bb", raw.get("lottery_winnings_115bb", 0.0))
        ),
        agricultural_income=_non_neg(
            os_raw.get("agricultural_income", raw.get("agricultural_income", 0.0))
        ),
    )

    ded_raw = to_plain_dict(raw.get("deductions") or {})
    tta_raw = ded_raw.get("sec_80tta", raw.get("sec_80tta", ded_raw.get("80TTA")))
    ttb_raw = ded_raw.get("sec_80ttb", raw.get("sec_80ttb", ded_raw.get("80TTB")))
    combined_tta_ttb = ded_raw.get("sec_80tta_ttb")
    if combined_tta_ttb is not None and tta_raw is None and ttb_raw is None:
        if profile.age >= 60:
            ttb_raw = combined_tta_ttb
        else:
            tta_raw = combined_tta_ttb

    emp_nps_ded = _non_neg(
        ded_raw.get(
            "sec_80ccd_2",
            raw.get("sec_80ccd_2", ded_raw.get("80CCD(2)", salary.employer_nps_80ccd2)),
        )
    )
    deductions = DeductionsInput(
        sec_80c=_non_neg(ded_raw.get("sec_80c", raw.get("sec_80c", ded_raw.get("80C", 0.0)))),
        sec_80ccd_1b=_non_neg(
            ded_raw.get("sec_80ccd_1b", raw.get("sec_80ccd_1b", ded_raw.get("80CCD(1B)", 0.0)))
        ),
        sec_80ccd_2=emp_nps_ded,
        sec_80d_self=_non_neg(
            ded_raw.get("sec_80d_self", raw.get("sec_80d_self", ded_raw.get("80D", ded_raw.get("sec_80d", 0.0))))
        ),
        sec_80d_parents=_non_neg(
            ded_raw.get("sec_80d_parents", raw.get("sec_80d_parents", ded_raw.get("80D_parents", 0.0)))
        ),
        parents_senior=bool(
            ded_raw.get(
                "parents_senior",
                raw.get(
                    "parents_senior",
                    ded_raw.get(
                        "parents_senior_citizen",
                        ded_raw.get("sec_80d_parents_senior", False),
                    ),
                ),
            )
        ),
        preventive_health_checkup=_non_neg(ded_raw.get("preventive_health_checkup", 0.0)),
        sec_80e=_non_neg(ded_raw.get("sec_80e", raw.get("sec_80e", ded_raw.get("80E", 0.0)))),
        sec_80eeb=_non_neg(ded_raw.get("sec_80eeb", raw.get("sec_80eeb", ded_raw.get("80EEB", 0.0)))),
        sec_80ee_80eea=_non_neg(
            ded_raw.get(
                "sec_80ee_80eea",
                raw.get(
                    "sec_80ee_80eea",
                    ded_raw.get("sec_80eea", ded_raw.get("sec_80ee", ded_raw.get("80EEA", 0.0))),
                ),
            )
        ),
        sec_80gg=(
            _non_neg(ded_raw.get("sec_80gg", raw.get("sec_80gg")))
            if ded_raw.get("sec_80gg", raw.get("sec_80gg")) is not None
            else None
        ),
        sec_80g=_non_neg(ded_raw.get("sec_80g", raw.get("sec_80g", ded_raw.get("80G", 0.0)))),
        sec_80tta=_non_neg(tta_raw) if tta_raw is not None else None,
        sec_80ttb=_non_neg(ttb_raw) if ttb_raw is not None else None,
        sec_80dd_80u=_non_neg(ded_raw.get("sec_80dd_80u", 0.0)),
        other_deductions=_non_neg(
            ded_raw.get("other_deductions", raw.get("other_deductions", 0.0))
        ),
    )

    tp_raw = to_plain_dict(raw.get("taxes_paid") or {})
    taxes_paid = TaxesPaidAndFilingInput(
        tds_salary=_non_neg(tp_raw.get("tds_salary", raw.get("tds_salary", tp_raw.get("tds", raw.get("tds", 0.0))))),
        tds_other=_non_neg(tp_raw.get("tds_other", raw.get("tds_other", 0.0))),
        tcs=_non_neg(tp_raw.get("tcs", raw.get("tcs", 0.0))),
        advance_tax_paid=_non_neg(
            tp_raw.get("advance_tax_paid", raw.get("advance_tax_paid", tp_raw.get("advance_tax", 0.0)))
        ),
        advance_tax_q1=_non_neg(tp_raw.get("advance_tax_q1", 0.0)),
        advance_tax_q2=_non_neg(tp_raw.get("advance_tax_q2", 0.0)),
        advance_tax_q3=_non_neg(tp_raw.get("advance_tax_q3", 0.0)),
        advance_tax_q4=_non_neg(tp_raw.get("advance_tax_q4", 0.0)),
        self_assessment_tax_paid=_non_neg(
            tp_raw.get(
                "self_assessment_tax_paid",
                raw.get("self_assessment_tax_paid", tp_raw.get("self_assessment_tax", 0.0)),
            )
        ),
        foreign_tax_credit_67=_non_neg(
            tp_raw.get("foreign_tax_credit_67", raw.get("foreign_tax_credit_67", foreign_tax_os))
        ),
        filing_date=tp_raw.get("filing_date", raw.get("filing_date")),
        due_date=tp_raw.get("due_date", raw.get("due_date")),
    )

    flags_raw = to_plain_dict(raw.get("flags") or {})
    raw_fi_flag = flags_raw.get("foreign_income", raw.get("foreign_income"))
    fi_bool_hint = raw_fi_flag is True
    resolved_foreign_inc = (
        foreign_inc_os
        if isinstance(raw_fi_flag, bool) or raw_fi_flag is None
        else max(foreign_inc_os, _non_neg(raw_fi_flag))
    )
    flags = ForeignAndEligibilityFlags(
        has_foreign_assets=bool(
            flags_raw.get(
                "has_foreign_assets",
                raw.get(
                    "has_foreign_assets",
                    fi_bool_hint or resolved_foreign_inc > 0.0 or foreign_tax_os > 0.0,
                ),
            )
        ),
        foreign_income=resolved_foreign_inc,
        is_director=bool(flags_raw.get("is_director", raw.get("is_director", False))),
        holds_unlisted_equity=bool(
            flags_raw.get("holds_unlisted_equity", raw.get("holds_unlisted_equity", False))
        ),
    )

    return IndiaTaxCalculationInput(
        assessment_year=ay,
        taxpayer_profile=profile,
        salary=salary,
        house_property=house_property,
        business_profession=business_profession,
        capital_gains=capital_gains,
        other_sources=other_sources,
        deductions=deductions,
        taxes_paid=taxes_paid,
        flags=flags,
    )
