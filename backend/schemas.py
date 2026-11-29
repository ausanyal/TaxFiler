"""Pydantic request and response models for TaxFiler REST API across AU, IN, and US."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional
from backend._compat import BaseModel, ConfigDict, Field


SUPPORTED_COUNTRY_CODES = {"AU", "IN", "US"}

_NON_NEGATIVE_GROSS_KEYS = (
    "gross_salary",
    "salary_wages",
    "w2_wages",
    "turnover",
    "gross_revenue",
    "abn_turnover",
    "trading_income",
    "trading_revenue",
    "nec_1099_income",
    "sec_44ad_digital_turnover",
    "sec_44ad_cash_turnover",
    "sec_44ad_gross_turnover_digital",
    "sec_44ad_gross_turnover_cash",
    "sec_44ada_gross_receipts",
    "employee_ote_wages",
    "sg_paid",
    "tds_salary",
    "tds_other",
    "tcs",
    "payg_withheld",
    "payg_instalments",
    "federal_withheld",
    "advance_tax",
    "self_assessment_tax",
)


def _normalize_country(value: Any, default: str = "IN") -> str:
    """Strip, uppercase, and validate jurisdiction code in {AU, IN, US}."""
    if value is None:
        return default
    code = str(value).strip().upper()
    if not code:
        return default
    if code not in SUPPORTED_COUNTRY_CODES:
        raise ValueError(f"Unsupported country '{value}'. Supported countries: AU, IN, US.")
    return code


def _coerce_num(val: Any) -> Optional[float]:
    if val is None or isinstance(val, (bool, dict, list)):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        cleaned = re.sub(r"(?i)(rs\.?|inr|aud|usd|a\$|₹|\$|,|\s)", "", val.strip())
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _validate_non_negative_mapping(mapping: Optional[Dict[str, Any]], prefix: str = "") -> None:
    if not isinstance(mapping, dict):
        return
    for key in _NON_NEGATIVE_GROSS_KEYS:
        if key not in mapping or mapping[key] is None:
            continue
        num = _coerce_num(mapping[key])
        if num is not None and num < 0.0:
            path = f"{prefix}.{key}" if prefix else key
            raise ValueError(f"Invalid negative value for '{path}': {mapping[key]}. Must be >= 0.")


class TaxpayerProfile(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = ""
    pan: str = "ABCDE1234F"
    age: int = Field(default=32, ge=0, le=120)
    age_category: str = "below_60"  # below_60 | senior_60_79 | super_senior_80_plus
    residential_status: str = "ROR"  # ROR | RNOR | NRI (IN) or resident | non_resident | whm (AU)
    residency_status: Optional[str] = None
    employer_type: str = "private"  # private | central_govt | state_govt | psu | pensioner
    filing_status: str = "single"  # single | mfj | mfs | hoh (US)
    entity_type: str = "individual"
    preferred_regime: Optional[str] = None
    tax_regime_section: str = ""

    # AU fields
    family_status: str = "single"
    dependent_children: int = Field(default=0, ge=0)
    has_private_hospital_cover: bool = False
    days_without_private_hospital_cover: Optional[int] = Field(default=None, ge=0, le=366)
    sapto_eligible: Optional[bool] = None
    has_help_debt: bool = False
    help_debt_balance: Optional[float] = Field(default=None, ge=0)
    abn: Optional[str] = None
    aggregated_turnover: Optional[float] = Field(default=None, ge=0)
    is_base_rate_entity: Optional[bool] = None
    is_nfp: bool = False

    # US fields
    is_blind: bool = False
    spouse_age: Optional[int] = Field(default=None, ge=0, le=120)
    spouse_blind: bool = False
    spouse_itemizes: bool = False
    qualifying_children_under_17: int = Field(default=0, ge=0)
    qualifying_children_eitc: int = Field(default=0, ge=0)
    is_full_time_student: bool = False
    is_dependent: bool = False


class SalaryInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    gross_salary: float = Field(default=0.0, ge=0)
    w2_wages: float = Field(default=0.0, ge=0)
    basic_salary: float = Field(default=0.0, ge=0)
    basic_plus_da: float = Field(default=0.0, ge=0)
    dearness_allowance: float = Field(default=0.0, ge=0)
    hra_received: float = Field(default=0.0, ge=0)
    rent_paid: float = Field(default=0.0, ge=0)
    is_metro: bool = True
    professional_tax: float = Field(default=0.0, ge=0)
    employer_nps_80ccd2: float = Field(default=0.0, ge=0)
    other_exempt_allowances: float = Field(default=0.0, ge=0)
    perquisites: float = Field(default=0.0, ge=0)
    profits_in_lieu: float = Field(default=0.0, ge=0)
    reportable_fringe_benefits: float = Field(default=0.0, ge=0)
    employer_sg_super: float = Field(default=0.0, ge=0)


class HousePropertyInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = "self_occupied"  # self_occupied | let_out
    gross_rent_received: float = Field(default=0.0, ge=0)
    municipal_taxes_paid: float = Field(default=0.0, ge=0)
    home_loan_interest: float = Field(default=0.0, ge=0)
    pre_construction_interest: float = Field(default=0.0, ge=0)
    pre_construction_interest_total: float = Field(default=0.0, ge=0)
    renovation_loan_interest: float = Field(default=0.0, ge=0)
    net_rental_income: Optional[float] = None


class BusinessProfessionInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    entity_type: Optional[str] = None
    turnover: float = Field(default=0.0, ge=0)
    gross_revenue: float = Field(default=0.0, ge=0)
    operating_expenses: float = Field(default=0.0, ge=0)
    trading_income: float = Field(default=0.0, ge=0)
    passive_income: float = Field(default=0.0, ge=0)
    abn_turnover: float = Field(default=0.0, ge=0)

    # IN fields
    sec_44ada_gross_receipts: float = Field(default=0.0, ge=0)
    sec_44ada_declared_profit_pct: float = Field(default=50.0, ge=0)
    sec_44ad_digital_turnover: float = Field(default=0.0, ge=0)
    sec_44ad_cash_turnover: float = Field(default=0.0, ge=0)
    regular_business_net_profit: float = 0.0
    regular_business_profit: float = 0.0
    regular_business_profit_is_post_remuneration: Optional[bool] = None
    book_profit: Optional[float] = None
    partner_remuneration: float = Field(default=0.0, ge=0)
    partner_interest: float = Field(default=0.0, ge=0)
    partner_interest_rate_pct: float = Field(default=12.0, ge=0)
    sec_115baa_opted: bool = False
    corporate_regime: Optional[str] = None
    form_10ic_filed: Optional[bool] = None
    form_10id_filed: Optional[bool] = None
    digital_receipts_pct: float = Field(default=0.0, ge=0)
    msme_overdue_43bh: float = Field(default=0.0, ge=0)
    tds_default_40aia: float = Field(default=0.0, ge=0)
    cash_disallowed_40a3: float = Field(default=0.0, ge=0)

    # AU fields
    instant_asset_write_off: float = Field(default=0.0, ge=0)
    asset_cost: float = Field(default=0.0, ge=0)
    psi_results_test_passed: Optional[bool] = None
    gst_registered: Optional[bool] = None
    is_taxi_or_rideshare: bool = False
    is_nfp: bool = False
    employee_ote_wages: float = Field(default=0.0, ge=0)
    sg_paid: float = Field(default=0.0, ge=0)
    is_base_rate_entity: Optional[bool] = None
    aggregated_turnover: Optional[float] = Field(default=None, ge=0)
    undistributed_trust_income: float = Field(default=0.0, ge=0)

    # US fields
    nec_1099_income: float = Field(default=0.0, ge=0)
    qbi_eligible: Optional[bool] = None
    is_sstb: bool = False
    officer_w2_salary: float = Field(default=0.0, ge=0)
    k1_ordinary_income: Optional[float] = Field(default=None, ge=0)
    employer_fica: float = Field(default=0.0, ge=0)
    guaranteed_payments_707c: float = Field(default=0.0, ge=0)
    sec_179_expense: float = Field(default=0.0, ge=0)
    bonus_depreciation: float = Field(default=0.0, ge=0)
    post_jan19_bonus_depreciation: bool = True
    meals_expense: float = Field(default=0.0, ge=0)
    home_office_sqft: float = Field(default=0.0, ge=0)
    biz_w2_wages_paid: float = Field(default=0.0, ge=0)
    ubia_qualified_property: float = Field(default=0.0, ge=0)


class CapitalGainsInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    # IN fields
    stcg_111a: float = 0.0
    ltcg_112a: float = 0.0
    stcg_other: float = 0.0
    ltcg_112_other: float = 0.0
    stcl_setoff_or_bf: float = 0.0
    ltcl_setoff_or_bf: float = 0.0
    stcg_111a_pre_jul23: float = 0.0
    stcg_111a_post_jul23: float = 0.0
    ltcg_112a_pre_jul23: float = 0.0
    ltcg_112a_post_jul23: float = 0.0
    property_sale_consideration: float = 0.0
    property_purchase_cost: float = 0.0
    property_purchase_fy: str = "2018-19"
    property_sale_fy: str = "2025-26"
    property_sale_post_jul23: bool = True
    property_ltcg_gain: float = 0.0
    debt_mf_gains: float = 0.0
    vda_crypto_gains: float = 0.0
    vda_crypto_losses: float = 0.0

    # AU fields
    au_ltcg_gross: float = 0.0
    au_stcg_gross: float = 0.0
    capital_losses: float = 0.0
    held_over_12_months: bool = True

    # US fields
    us_long_term_gains: float = 0.0
    us_short_term_gains: float = 0.0


class OtherIncomeInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    savings_interest: float = 0.0
    fd_interest: float = 0.0
    dividends: float = 0.0
    family_pension: float = 0.0
    other_taxable_income: float = 0.0
    foreign_income_inr: float = 0.0
    foreign_income_usd: float = 0.0
    foreign_tax_paid_inr: float = 0.0

    # AU fields
    bank_interest: float = 0.0
    franked_dividends: float = 0.0
    franking_credits: float = 0.0
    unfranked_dividends: float = 0.0
    net_rental_income: float = 0.0
    net_investment_loss: float = 0.0

    # US fields
    qualified_dividends: float = 0.0


class DeductionsInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    # IN fields
    sec_80c: float = 0.0
    sec_80ccd_1b: float = 0.0
    sec_80ccd_2: float = 0.0
    sec_80d_self: float = 0.0
    sec_80d_parents: float = 0.0
    self_senior_citizen: bool = False
    parents_senior_citizen: bool = False
    sec_80e: float = 0.0
    sec_80eeb: float = 0.0
    sec_80ee_80eea: float = 0.0
    sec_80gg: Optional[float] = None
    sec_80g: float = 0.0
    sec_80tta_ttb: float = 0.0
    other_chapter_via: float = 0.0

    # AU fields
    wfh_hours: float = 0.0
    wfh_deduction: float = 0.0
    car_km: float = 0.0
    car_deduction: float = 0.0
    self_education: float = 0.0
    self_education_expenses: float = 0.0
    dgr_donations: float = 0.0
    personal_super_contribution: float = 0.0
    personal_super_deductible: float = 0.0
    concessional_super: float = 0.0
    employer_sg_super: float = 0.0
    prior_30_june_tsb: Optional[float] = None
    unused_concessional_cap_carry_forward: float = 0.0
    work_related_deductions: float = 0.0
    other_deductions: float = 0.0

    # US fields (Schedule A components default to None so us_itemized_deductions is not shadowed)
    us_itemized_deductions: float = 0.0
    k401_contribution: float = 0.0
    ira_contribution: float = 0.0
    hsa_contribution: float = 0.0
    hsa_coverage: str = "self"
    salt_paid: Optional[float] = None
    mortgage_interest: Optional[float] = None
    mortgage_principal: Optional[float] = None
    medical_expenses: Optional[float] = None
    charitable_donations: Optional[float] = None
    aotc_education_expenses: float = 0.0
    savers_credit_contribution: float = 0.0


class TaxesPaidInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    tds_salary: float = Field(default=0.0, ge=0)
    tds_other: float = Field(default=0.0, ge=0)
    tcs: float = Field(default=0.0, ge=0)
    advance_tax: float = Field(default=0.0, ge=0)
    self_assessment_tax: float = Field(default=0.0, ge=0)
    payg_withheld: float = Field(default=0.0, ge=0)
    payg_instalments: float = Field(default=0.0, ge=0)
    federal_withheld: float = Field(default=0.0, ge=0)


class WhatIfInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    # IN What-If sliders
    extra_80c: float = 0.0
    extra_80d: float = 0.0
    extra_nps_80ccd1b: float = 0.0
    employer_nps_80ccd2: float = 0.0
    extra_hra_rent_paid: float = 0.0
    extra_80e: float = 0.0
    extra_80eeb: float = 0.0
    extra_home_loan_interest: float = 0.0
    unrealized_ltcg_equity: float = 0.0
    unrealized_stcg_loss: float = 0.0

    # AU What-If sliders
    extra_personal_super: float = 0.0
    extra_super: float = 0.0
    extra_wfh_hours: float = 0.0
    extra_dgr_donations: float = 0.0
    extra_iawo: float = 0.0
    has_private_hospital_cover: Optional[bool] = None

    # US What-If sliders
    extra_401k: float = 0.0
    extra_hsa: float = 0.0
    extra_ira: float = 0.0
    extra_itemized_deductions: float = 0.0


class TaxPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: str = "IN"
    assessment_year: str = "2026-27"
    financial_year: Optional[str] = None
    tax_year: Optional[str] = None
    entity_type: Optional[str] = None
    corporate_regime: Optional[str] = None
    filing_status: Optional[str] = None
    chosen_regime: Optional[str] = None
    filing_date: Optional[str] = None
    due_date: Optional[str] = None
    taxpayer_profile: TaxpayerProfile = Field(default_factory=TaxpayerProfile)
    salary: SalaryInput = Field(default_factory=SalaryInput)
    house_property: HousePropertyInput = Field(default_factory=HousePropertyInput)
    business_profession: BusinessProfessionInput = Field(default_factory=BusinessProfessionInput)
    capital_gains: CapitalGainsInput = Field(default_factory=CapitalGainsInput)
    other_income: OtherIncomeInput = Field(default_factory=OtherIncomeInput)
    deductions: DeductionsInput = Field(default_factory=DeductionsInput)
    taxes_paid: TaxesPaidInput = Field(default_factory=TaxesPaidInput)
    what_if: Optional[WhatIfInput] = None
    income: Optional[Dict[str, Any]] = None
    business: Optional[Dict[str, Any]] = None
    company_income: Optional[Dict[str, Any]] = None
    other_sources: Optional[Dict[str, Any]] = None
    flags: Optional[Dict[str, Any]] = None
    portfolio: Optional[Dict[str, Any]] = None

    def model_post_init(self, __context: Any) -> None:
        self.country = _normalize_country(self.country, default="IN")
        raw = self.model_dump()
        _validate_non_negative_mapping(raw, "")
        for sub_name in ("salary", "business_profession", "business", "income", "company_income", "taxes_paid"):
            sub = raw.get(sub_name)
            if isinstance(sub, dict):
                _validate_non_negative_mapping(sub, sub_name)


ExportRequest = TaxPayload


class DocumentParseJsonRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: Optional[str] = None
    raw_text: Optional[str] = None
    raw_json: Optional[Dict[str, Any]] = None
    filename: Optional[str] = None
    doc_type_hint: Optional[str] = None
    password: Optional[str] = None
    pan_hint: Optional[str] = None

    def model_post_init(self, __context: Any) -> None:
        if self.country is not None:
            self.country = _normalize_country(self.country, default="IN")


class FiledItrInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    itr_form: Optional[str] = None
    regime_chosen: Optional[str] = None
    reported_gross_salary: float = 0.0
    reported_house_property_income: float = 0.0
    reported_business_income: float = 0.0
    reported_capital_gains: float = 0.0
    reported_other_income: float = 0.0
    claimed_deductions: Dict[str, Any] = Field(default_factory=dict)
    tax_paid_claimed: float = 0.0
    tax_liability_filed: Optional[float] = None
    refund_claimed: float = 0.0


class ActualTruthOrAisInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    form16_gross_salary: Optional[float] = None
    basic_plus_da: float = 0.0
    hra_received: float = 0.0
    rent_paid: float = 0.0
    professional_tax: float = 0.0
    employer_nps_80ccd2_eligible: float = 0.0
    eligible_80c: float = 0.0
    eligible_80ccd_1b: float = 0.0
    eligible_80d_self: float = 0.0
    eligible_80d_senior_parents: float = 0.0
    home_loan_interest: float = 0.0
    ais_savings_interest: float = 0.0
    ais_fd_interest: float = 0.0
    ais_dividends: float = 0.0
    ais_capital_gains: Optional[float] = None
    ais_stcg_111a: float = 0.0
    ais_ltcg_112a: float = 0.0
    ais_sft_high_value_txns: float = 0.0
    form26as_total_tds: Optional[float] = None
    form26as_tcs: float = 0.0
    advance_tax_paid: float = 0.0


class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: str = "IN"
    assessment_year: Optional[str] = None
    financial_year: Optional[str] = None
    tax_year: Optional[str] = None
    filing_date: Optional[str] = None
    current_date: Optional[str] = None
    age: Optional[int] = Field(default=None, ge=0, le=120)
    parents_senior_citizen: Optional[bool] = None
    filed_itr: Optional[FiledItrInput] = None
    actual_truth_or_ais: Optional[ActualTruthOrAisInput] = None
    lodged_return: Optional[Dict[str, Any]] = None
    ato_prefill_and_records: Optional[Dict[str, Any]] = None
    filed_return: Optional[Dict[str, Any]] = None
    irs_transcript_and_records: Optional[Dict[str, Any]] = None
    supporting_documents: List[Dict[str, Any]] = Field(default_factory=list)

    def model_post_init(self, __context: Any) -> None:
        self.country = _normalize_country(self.country, default="IN")
        if self.country == "IN":
            if self.assessment_year is None:
                self.assessment_year = "2025-26"
            if self.filing_date is None:
                self.filing_date = "2025-07-20"
            if self.current_date is None:
                self.current_date = "2026-11-27"
            if self.age is None:
                tp = getattr(self, "taxpayer_profile", None)
                tp_age = tp.get("age") if isinstance(tp, dict) else getattr(tp, "age", None)
                self.age = int(tp_age) if tp_age is not None else 32
            if self.parents_senior_citizen is None:
                self.parents_senior_citizen = True
            if self.filed_itr is not None:
                if self.filed_itr.itr_form is None:
                    self.filed_itr.itr_form = "ITR-1"
                if self.filed_itr.regime_chosen is None:
                    self.filed_itr.regime_chosen = "old"
            if self.actual_truth_or_ais is not None:
                if self.actual_truth_or_ais.ais_capital_gains is None:
                    self.actual_truth_or_ais.ais_capital_gains = 0.0


class NoticeDecodeRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: str = "IN"
    notice_text: str = ""
    section_hint: Optional[str] = None
    assessment_year: Optional[str] = None

    def model_post_init(self, __context: Any) -> None:
        self.country = _normalize_country(self.country, default="IN")


class AssistantAskRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    question: str = Field(..., min_length=2)
    assessment_year: Optional[str] = None
    country: str = "IN"
    include_live_web: bool = True
    user_context: Optional[Dict[str, Any]] = None

    def model_post_init(self, __context: Any) -> None:
        self.country = _normalize_country(self.country, default="IN")
        self.question = str(self.question or "").strip()
        if len(self.question) < 2:
            raise ValueError("Question must not be empty or whitespace-only.")
        if self.assessment_year is None or not str(self.assessment_year).strip():
            ctx = self.user_context if isinstance(self.user_context, dict) else {}
            ctx_yr = ctx.get("assessment_year") or ctx.get("financial_year") or ctx.get("tax_year")
            if ctx_yr is not None and str(ctx_yr).strip():
                self.assessment_year = str(ctx_yr).strip()
            else:
                self.assessment_year = (
                    "2025-26" if self.country == "AU" else ("2025" if self.country == "US" else "2026-27")
                )


class ResidencyCheckRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: str = "IN"
    assessment_year: Optional[str] = None
    financial_year: Optional[str] = None
    tax_year: Optional[str] = None

    # IN fields (optional when country != IN; IN defaults applied in model_post_init)
    days_in_india_current_fy: Optional[int] = Field(default=None, ge=0, le=366)
    days_in_india_preceding_4_fys: Optional[int] = Field(default=None, ge=0, le=1464)
    days_in_india_preceding_7_fys: Optional[int] = Field(default=None, ge=0, le=2560)
    resident_in_2_of_10_preceding_fys: Optional[bool] = None
    is_indian_citizen_or_pio: Optional[bool] = None
    left_india_for_employment_or_crew: Optional[bool] = None
    visiting_india_from_abroad: Optional[bool] = None
    india_sourced_income_exceeds_15l: Optional[bool] = None
    tax_liable_in_any_other_country: Optional[bool] = None

    # AU fields
    days_in_australia: Optional[int] = Field(default=None, ge=0, le=366)
    days_in_australia_current_fy: Optional[int] = Field(default=None, ge=0, le=366)
    days_in_country: Optional[int] = Field(default=None, ge=0, le=366)
    resides_in_australia: Optional[bool] = None
    resides_ordinarily: Optional[bool] = None
    australian_domicile: Optional[bool] = None
    domicile_in_country: Optional[bool] = None
    permanent_place_of_abode_abroad: Optional[bool] = None
    commonwealth_super_scheme_member: Optional[bool] = None
    working_holiday_maker_visa: Optional[bool] = None
    temporary_resident_visa: Optional[bool] = None

    # US fields
    days_current_year: Optional[int] = Field(default=None, ge=0, le=366)
    days_in_us_current_year: Optional[int] = Field(default=None, ge=0, le=366)
    days_prev_year_1: Optional[int] = Field(default=None, ge=0, le=366)
    days_prev_year_2: Optional[int] = Field(default=None, ge=0, le=366)
    is_us_citizen: Optional[bool] = None
    has_green_card: Optional[bool] = None
    closer_connection_exception: Optional[bool] = None

    def model_post_init(self, __context: Any) -> None:
        self.country = _normalize_country(self.country, default="IN")
        if self.country == "IN":
            if self.assessment_year is None:
                self.assessment_year = "2026-27"
            if self.days_in_india_current_fy is None:
                self.days_in_india_current_fy = 182
            if self.days_in_india_preceding_4_fys is None:
                self.days_in_india_preceding_4_fys = 365
            if self.days_in_india_preceding_7_fys is None:
                self.days_in_india_preceding_7_fys = 730
            if self.resident_in_2_of_10_preceding_fys is None:
                self.resident_in_2_of_10_preceding_fys = True
            if self.is_indian_citizen_or_pio is None:
                self.is_indian_citizen_or_pio = True
            if self.left_india_for_employment_or_crew is None:
                self.left_india_for_employment_or_crew = False
            if self.visiting_india_from_abroad is None:
                self.visiting_india_from_abroad = False
            if self.india_sourced_income_exceeds_15l is None:
                self.india_sourced_income_exceeds_15l = False
            if self.tax_liable_in_any_other_country is None:
                self.tax_liable_in_any_other_country = True
