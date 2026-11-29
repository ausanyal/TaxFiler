"""Schemas and payload normalization for the multi-country TaxFiler tax engine.

Designed for 100% deterministic tax computation across Australia (AU), India (IN), and USA (US).
Works seamlessly with both plain Python dicts and Pydantic v1/v2 BaseModel instances
without requiring external packages when run in bare stdlib environments.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
import math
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

SUPPORTED_ENTITY_TYPES: dict[str, list[str]] = {
    "AU": ["individual", "sole_trader", "company", "partnership_trust"],
    "IN": ["individual", "sole_proprietor_presumptive", "partnership_firm", "domestic_company"],
    "US": ["individual", "sole_proprietor", "partnership", "s_corp", "c_corp"],
}

ENTITY_ALIASES: dict[str, str] = {
    "pty_ltd": "company",
    "corporate": "company",
    "abn": "sole_trader",
    "abn_business": "sole_trader",
    "trust": "partnership_trust",
    "discretionary_trust": "partnership_trust",
    "unit_trust": "partnership_trust",
    "sole_proprietor": "sole_proprietor",
    "presumptive": "sole_proprietor_presumptive",
    "firm_llp": "partnership_firm",
    "llp": "partnership_firm",
    "scorp": "s_corp",
    "1120s": "s_corp",
    "ccorp": "c_corp",
    "1120": "c_corp",
}

SUPPORTED_COUNTRIES: list[dict[str, Any]] = [
    {
        "code": "AU",
        "name": "Australia",
        "currency": "AUD",
        "currency_symbol": "A$",
        "status": "active",
        "supported_years": ["2024-25", "2025-26"],
        "supported_forms": [
            "Individual Tax Return",
            "Business Schedule",
            "Company Tax Return",
            "Partnership / Trust Tax Return",
        ],
        "authority": "Australian Taxation Office (ATO)",
        "portal_url": "https://www.ato.gov.au",
    },
    {
        "code": "IN",
        "name": "India",
        "currency": "INR",
        "currency_symbol": "₹",
        "status": "active",
        "supported_years": SUPPORTED_ASSESSMENT_YEARS,
        "supported_forms": ["ITR-1", "ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6"],
        "authority": "Income Tax Department, Government of India",
        "portal_url": "https://eportal.incometax.gov.in",
    },
    {
        "code": "US",
        "name": "United States",
        "currency": "USD",
        "currency_symbol": "$",
        "status": "active",
        "supported_years": ["2025", "2026"],
        "supported_forms": ["Form 1040", "Schedule C", "Form 1065", "Form 1120-S", "Form 1120"],
        "authority": "Internal Revenue Service (IRS)",
        "portal_url": "https://www.irs.gov",
    },
]


_PRIMITIVE_TYPES: tuple[type, ...] = (int, float, str, bytes, bytearray, bool, list, tuple, set)


def _is_mapping_or_model(val: Any) -> bool:
    """Return True if val is a dict, dataclass, Pydantic model, or custom object (not primitive/None/type)."""
    return val is not None and not isinstance(val, _PRIMITIVE_TYPES) and not isinstance(val, type)


def to_plain_dict(obj: Any) -> dict[str, Any]:
    """Convert a dict, dataclass, Pydantic BaseModel (v1/v2), or attribute object into a plain dict."""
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
    if not isinstance(obj, _PRIMITIVE_TYPES) and not isinstance(obj, type) and hasattr(obj, "__dict__"):
        return {k: v for k, v in vars(obj).items() if not k.startswith("_")}
    raise TypeError(f"Expected dict, dataclass, or Pydantic model, got {type(obj).__name__}")


def coerce_plain_dict(val: Any) -> dict[str, Any]:
    """Safely convert a non-primitive mapping/model object into a plain dict; return {} for primitives/None."""
    if not _is_mapping_or_model(val):
        return {}
    return to_plain_dict(val)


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


def parse_optional_bool(val: Any) -> bool | None:
    """Parse a tri-state optional boolean (None/bool/int/float/string -> True | False | None)."""
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        s_val = val.strip().lower()
        if s_val in ("true", "1", "yes"):
            return True
        if s_val in ("false", "0", "no"):
            return False
        return None
    if isinstance(val, (int, float)):
        if isinstance(val, float) and math.isnan(val):
            return None
        return bool(val)
    return None


def parse_bool_flag(val: Any, default: bool = False) -> bool:
    """Parse a boolean flag using `parse_optional_bool`, falling back to `default` when None/empty."""
    parsed = parse_optional_bool(val)
    return default if parsed is None else parsed


def pick_optional_bool(*vals: Any) -> bool | None:
    """Return the first non-None parsed tri-state boolean across candidate values."""
    for val in vals:
        parsed = parse_optional_bool(val)
        if parsed is not None:
            return parsed
    return None


def pick_bool_flag(*vals: Any, default: bool = False) -> bool:
    """Return the first non-None parsed boolean across candidate values, or `default`."""
    parsed = pick_optional_bool(*vals)
    return default if parsed is None else parsed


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


def normalize_au_financial_year(val: Any, default: str = "2025-26") -> str:
    """Normalize Australian financial year strings into '2024-25' or '2025-26'."""
    if val is None:
        return default
    raw = str(val).strip().upper()
    if not raw:
        return default
    cleaned = (
        raw.replace("FINANCIAL YEAR", "")
        .replace("TAX YEAR", "")
        .replace("FY", "")
        .replace("TY", "")
        .replace(" ", "")
        .strip()
    )
    parts = cleaned.split("-")
    if len(parts) == 2 and len(parts[0]) == 4 and len(parts[1]) == 4:
        cleaned = f"{parts[0]}-{parts[1][2:]}"
    if cleaned in ("2024-25", "2025-26"):
        return cleaned
    if cleaned in ("2025", "2024"):
        return "2024-25"
    if cleaned in ("2026", "2026-27"):
        return "2025-26"
    return default


_STRICT_NON_NEGATIVE_GROSS_KEYS: tuple[str, ...] = (
    "gross_salary",
    "salary_wages",
    "w2_wages",
    "turnover",
    "abn_turnover",
    "trading_income",
    "trading_revenue",
    "gross_revenue",
    "sec_44ada_gross_receipts",
    "sec_44ad_digital_turnover",
    "sec_44ad_cash_turnover",
)


def _check_non_negative_field(mapping: dict[str, Any], key: str, path: str) -> None:
    if key not in mapping or mapping[key] is None or isinstance(mapping[key], bool):
        return
    raw_val = mapping[key]
    if isinstance(raw_val, (dict, list)):
        return
    num_val = _num(raw_val, 0.0)
    if num_val < 0.0:
        raise ValueError(f"Invalid negative value for '{path}': {raw_val}. Gross income/turnover must be >= 0.")


def validate_tax_payload(raw: dict[str, Any] | Any) -> None:
    """Validate critical taxpayer boundaries (age in 0..120, non-negative gross income/turnover).

    Preserves negative values on profit/loss & capital-loss fields (e.g. `regular_business_profit`,
    `book_profit`, `stcg_111a`, `ltcg_112a`, `vda_crypto_gains`) for loss carryforward/setoff.
    """
    data = to_plain_dict(raw)

    # Check age in taxpayer_profile, profile, or top-level
    for container_name, container_raw in (
        ("taxpayer_profile", data.get("taxpayer_profile")),
        ("profile", data.get("profile")),
        ("root", data),
    ):
        container = data if container_name == "root" else coerce_plain_dict(container_raw)
        if container and "age" in container and container["age"] is not None:
            age_raw = container["age"]
            if not isinstance(age_raw, bool):
                age_val = _num(age_raw, 30.0)
                if age_val < 0.0 or age_val > 120.0:
                    raise ValueError(
                        f"Invalid taxpayer age ({age_raw}) in '{container_name}': age must be between 0 and 120."
                    )

    # Check strictly non-negative gross income/revenue fields on root and relevant sub-dicts
    for key in _STRICT_NON_NEGATIVE_GROSS_KEYS:
        _check_non_negative_field(data, key, key)

    for sub_key in ("salary", "business_profession", "business", "income", "company_income"):
        sub = coerce_plain_dict(data.get(sub_key))
        if sub:
            for key in _STRICT_NON_NEGATIVE_GROSS_KEYS:
                _check_non_negative_field(sub, key, f"{sub_key}.{key}")


@dataclass
class TaxpayerProfileInput:
    name: str = ""
    pan: str = ""
    age: int = 30
    residential_status: str = "ROR"  # ROR | RNOR | NRI
    employer_type: str = "private"  # private | central_govt | state_govt | psu
    preferred_regime: str = "auto"  # auto | new | old
    entity_type: str = "individual"
    tax_regime_section: str = ""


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
    regular_business_profit_is_post_remuneration: bool | None = None
    has_intraday_or_fno: bool = False
    is_partner_in_firm: bool = False
    entity_type: str = "individual"
    corporate_regime: str = ""
    sec_115baa_opted: bool = False
    form_10ic_filed: bool = False
    form_10id_filed: bool = False
    turnover: float = 0.0
    digital_receipts_pct: float = 0.0
    cash_receipts_pct: float = 0.0
    cash_payments_pct: float = 0.0
    book_profit: float | None = None
    partner_remuneration: float = 0.0
    partner_interest: float = 0.0
    partner_interest_rate_pct: float = 12.0
    sec_44ae_heavy_vehicles: int = 0
    sec_44ae_heavy_tonnage: float = 0.0
    sec_44ae_other_vehicles: int = 0
    sec_44ae_months: int = 12
    msme_overdue_43bh: float = 0.0
    tds_default_40aia: float = 0.0
    cash_disallowed_40a3: float = 0.0
    gst_supply_type: str = "services"
    special_category_state: bool = False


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

    prof_raw = coerce_plain_dict(raw.get("taxpayer_profile")) or coerce_plain_dict(raw.get("profile"))
    bp_raw_peek = coerce_plain_dict(raw.get("business_profession")) or coerce_plain_dict(raw.get("business"))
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

    raw_entity = str(
        bp_raw_peek.get("entity_type")
        or prof_raw.get("entity_type")
        or raw.get("entity_type")
        or "individual"
    ).strip().lower()
    raw_tax_sec = str(
        prof_raw.get("tax_regime_section")
        or raw.get("tax_regime_section")
        or raw.get("corporate_regime")
        or ""
    ).strip().lower()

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
        entity_type=raw_entity,
        tax_regime_section=raw_tax_sec,
    )

    raw_sal = raw.get("salary")
    if _is_mapping_or_model(raw_sal):
        sal_raw = to_plain_dict(raw_sal)
    else:
        sal_raw = {"gross_salary": _non_neg(raw_sal)}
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
    is_metro = pick_bool_flag(sal_raw.get("is_metro"), raw.get("is_metro"), default=False) or city_str in {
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

    hp_raw = coerce_plain_dict(raw.get("house_property"))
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

    bp_raw = coerce_plain_dict(raw.get("business_profession")) or coerce_plain_dict(raw.get("business"))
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
    reg_biz_profit_raw = bp_raw.get(
        "regular_business_profit",
        bp_raw.get(
            "regular_business_net_profit",
            bp_raw.get(
                "taxable_profit",
                raw.get("regular_business_profit", raw.get("regular_business_net_profit", raw.get("taxable_profit", 0.0))),
            ),
        ),
    )
    book_profit_raw = bp_raw.get("book_profit", raw.get("book_profit"))
    sec_115baa_raw = pick_optional_bool(bp_raw.get("sec_115baa_opted"), raw.get("sec_115baa_opted"))
    corp_regime_val = str(
        bp_raw.get("corporate_regime")
        or raw.get("corporate_regime")
        or profile.tax_regime_section
        or (raw.get("chosen_regime") if str(raw.get("chosen_regime") or "").lower() in ("115baa", "115bab", "normal") else "")
        or ("115baa" if sec_115baa_raw is True else "")
    ).strip().lower()
    sec_115baa_opted = (sec_115baa_raw is True) or (corp_regime_val == "115baa")
    dig_pct = _non_neg(bp_raw.get("digital_receipts_pct", raw.get("digital_receipts_pct", 0.0)))
    cash_rec_pct = _non_neg(
        bp_raw.get("cash_receipts_pct", raw.get("cash_receipts_pct", max(0.0, 100.0 - dig_pct)))
    )
    cash_pay_pct = _non_neg(bp_raw.get("cash_payments_pct", raw.get("cash_payments_pct", cash_rec_pct)))

    is_post_rem = parse_optional_bool(bp_raw.get("regular_business_profit_is_post_remuneration"))
    if is_post_rem is None:
        is_post_rem = parse_optional_bool(raw.get("regular_business_profit_is_post_remuneration"))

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
        regular_business_profit=_num(reg_biz_profit_raw, 0.0),
        regular_business_profit_is_post_remuneration=is_post_rem,
        has_intraday_or_fno=pick_bool_flag(
            bp_raw.get("has_intraday_or_fno"), raw.get("has_intraday_or_fno"), default=False
        ),
        is_partner_in_firm=pick_bool_flag(
            bp_raw.get("is_partner_in_firm"), raw.get("is_partner_in_firm"), default=False
        ),
        entity_type=profile.entity_type,
        corporate_regime=corp_regime_val,
        sec_115baa_opted=sec_115baa_opted,
        form_10ic_filed=pick_bool_flag(
            bp_raw.get("form_10ic_filed"), raw.get("form_10ic_filed"), default=sec_115baa_opted
        ),
        form_10id_filed=pick_bool_flag(
            bp_raw.get("form_10id_filed"), raw.get("form_10id_filed"), default=(corp_regime_val == "115bab")
        ),
        turnover=_non_neg(bp_raw.get("turnover", raw.get("turnover", 0.0))),
        digital_receipts_pct=dig_pct,
        cash_receipts_pct=cash_rec_pct,
        cash_payments_pct=cash_pay_pct,
        book_profit=_num(book_profit_raw) if book_profit_raw is not None else None,
        partner_remuneration=_non_neg(bp_raw.get("partner_remuneration", raw.get("partner_remuneration", 0.0))),
        partner_interest=_non_neg(bp_raw.get("partner_interest", raw.get("partner_interest", 0.0))),
        partner_interest_rate_pct=_non_neg(bp_raw.get("partner_interest_rate_pct", raw.get("partner_interest_rate_pct", 12.0)), 12.0),
        sec_44ae_heavy_vehicles=max(0, int(_num(bp_raw.get("sec_44ae_heavy_vehicles", raw.get("sec_44ae_heavy_vehicles", 0)), 0))),
        sec_44ae_heavy_tonnage=_non_neg(bp_raw.get("sec_44ae_heavy_tonnage", raw.get("sec_44ae_heavy_tonnage", 0.0))),
        sec_44ae_other_vehicles=max(0, int(_num(bp_raw.get("sec_44ae_other_vehicles", raw.get("sec_44ae_other_vehicles", 0)), 0))),
        sec_44ae_months=max(1, min(12, int(_num(bp_raw.get("sec_44ae_months", raw.get("sec_44ae_months", 12)), 12)))),
        msme_overdue_43bh=_non_neg(bp_raw.get("msme_overdue_43bh", raw.get("msme_overdue_43bh", 0.0))),
        tds_default_40aia=_non_neg(bp_raw.get("tds_default_40aia", raw.get("tds_default_40aia", 0.0))),
        cash_disallowed_40a3=_non_neg(bp_raw.get("cash_disallowed_40a3", raw.get("cash_disallowed_40a3", 0.0))),
        gst_supply_type=str(bp_raw.get("gst_supply_type", raw.get("gst_supply_type", "services")) or "services").strip().lower(),
        special_category_state=pick_bool_flag(
            bp_raw.get("special_category_state"), raw.get("special_category_state"), default=False
        ),
    )

    cg_raw = coerce_plain_dict(raw.get("capital_gains"))
    re_raw = coerce_plain_dict(cg_raw.get("real_estate_ltcg")) or coerce_plain_dict(raw.get("real_estate_ltcg"))
    prop_sale = _non_neg(
        re_raw.get("sale_price", cg_raw.get("property_sale_consideration", 0.0))
    )
    prop_cost = _non_neg(
        re_raw.get("purchase_cost", cg_raw.get("property_purchase_cost", 0.0))
    )
    prop_fy = str(
        re_raw.get("purchase_fy", cg_raw.get("property_purchase_fy", "2015-16")) or "2015-16"
    )
    prop_post_jul23 = pick_bool_flag(
        re_raw.get("sold_on_or_after_23_jul_2024"),
        cg_raw.get("property_sale_post_jul23"),
        default=True,
    )
    real_estate_ltcg = RealEstateLTCGInput(
        sale_price=prop_sale,
        transfer_expenses=_non_neg(re_raw.get("transfer_expenses", 0.0)),
        purchase_cost=prop_cost,
        improvement_cost=_non_neg(re_raw.get("improvement_cost", 0.0)),
        purchase_fy=prop_fy,
        improvement_fy=re_raw.get("improvement_fy"),
        sale_fy=re_raw.get("sale_fy"),
        acquired_before_23_jul_2024=parse_bool_flag(
            re_raw.get("acquired_before_23_jul_2024"), default=True
        ),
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

    os_sources_dict = coerce_plain_dict(raw.get("other_sources"))
    raw_other_income = raw.get("other_income")
    is_other_income_obj = _is_mapping_or_model(raw_other_income)
    os_income_dict = to_plain_dict(raw_other_income) if is_other_income_obj else {}
    os_raw = {**os_income_dict, **os_sources_dict}
    flat_other_inc = _non_neg(raw_other_income) if not is_other_income_obj else 0.0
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

    ded_raw = coerce_plain_dict(raw.get("deductions"))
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
        parents_senior=pick_bool_flag(
            ded_raw.get("parents_senior"),
            raw.get("parents_senior"),
            ded_raw.get("parents_senior_citizen"),
            ded_raw.get("sec_80d_parents_senior"),
            default=False,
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

    tp_raw = coerce_plain_dict(raw.get("taxes_paid"))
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

    flags_raw = coerce_plain_dict(raw.get("flags"))
    raw_fi_flag = flags_raw.get("foreign_income", raw.get("foreign_income"))
    fi_is_bool_str = isinstance(raw_fi_flag, str) and raw_fi_flag.strip().lower() in ("true", "false", "yes", "no")
    fi_bool_hint = (raw_fi_flag is True) or (fi_is_bool_str and parse_optional_bool(raw_fi_flag) is True)
    resolved_foreign_inc = (
        foreign_inc_os
        if isinstance(raw_fi_flag, bool) or fi_is_bool_str or raw_fi_flag is None
        else max(foreign_inc_os, _non_neg(raw_fi_flag))
    )
    flags = ForeignAndEligibilityFlags(
        has_foreign_assets=pick_bool_flag(
            flags_raw.get("has_foreign_assets"),
            raw.get("has_foreign_assets"),
            default=(fi_bool_hint or resolved_foreign_inc > 0.0 or foreign_tax_os > 0.0),
        ),
        foreign_income=resolved_foreign_inc,
        is_director=pick_bool_flag(
            flags_raw.get("is_director"), raw.get("is_director"), default=False
        ),
        holds_unlisted_equity=pick_bool_flag(
            flags_raw.get("holds_unlisted_equity"), raw.get("holds_unlisted_equity"), default=False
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
