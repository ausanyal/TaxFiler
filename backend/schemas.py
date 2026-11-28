"""Pydantic request and response models for TaxFiler REST API."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from backend._compat import BaseModel, ConfigDict, Field


class TaxpayerProfile(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str = ""
    pan: str = "ABCDE1234F"
    age: int = Field(default=30, ge=0, le=120)
    age_category: str = "below_60"  # below_60 | senior_60_79 | super_senior_80_plus
    residential_status: str = "ROR"  # ROR | RNOR | NRI
    employer_type: str = "private"  # private | central_govt | state_govt | psu | pensioner
    filing_status: str = "single"  # single | mfj | hoh (used by US adapter)


class SalaryInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    gross_salary: float = 0.0
    basic_plus_da: float = 0.0
    hra_received: float = 0.0
    rent_paid: float = 0.0
    is_metro: bool = True
    professional_tax: float = 0.0
    employer_nps_80ccd2: float = 0.0
    other_exempt_allowances: float = 0.0
    perquisites: float = 0.0


class HousePropertyInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = "self_occupied"  # self_occupied | let_out
    gross_rent_received: float = 0.0
    municipal_taxes_paid: float = 0.0
    home_loan_interest: float = 0.0
    pre_construction_interest: float = 0.0
    pre_construction_interest_total: float = 0.0
    renovation_loan_interest: float = 0.0


class BusinessProfessionInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    sec_44ada_gross_receipts: float = 0.0
    sec_44ada_declared_profit_pct: float = 50.0
    sec_44ad_digital_turnover: float = 0.0
    sec_44ad_cash_turnover: float = 0.0
    regular_business_net_profit: float = 0.0


class CapitalGainsInput(BaseModel):
    model_config = ConfigDict(extra="allow")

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


class DeductionsInput(BaseModel):
    model_config = ConfigDict(extra="allow")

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
    us_itemized_deductions: float = 0.0


class TaxesPaidInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    tds_salary: float = 0.0
    tds_other: float = 0.0
    tcs: float = 0.0
    advance_tax: float = 0.0
    self_assessment_tax: float = 0.0


class WhatIfInput(BaseModel):
    model_config = ConfigDict(extra="allow")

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


class TaxPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: str = "IN"
    assessment_year: str = "2026-27"
    tax_year: Optional[str] = None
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


class DocumentParseJsonRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    raw_text: Optional[str] = None
    raw_json: Optional[Dict[str, Any]] = None
    filename: Optional[str] = None
    doc_type_hint: Optional[str] = None
    password: Optional[str] = None
    pan_hint: Optional[str] = None


class FiledItrInput(BaseModel):
    model_config = ConfigDict(extra="allow")

    itr_form: str = "ITR-1"
    regime_chosen: str = "old"
    reported_gross_salary: float = 0.0
    reported_house_property_income: float = 0.0
    reported_business_income: float = 0.0
    reported_capital_gains: float = 0.0
    reported_other_income: float = 0.0
    claimed_deductions: Dict[str, Any] = Field(default_factory=dict)
    tax_paid_claimed: float = 0.0
    tax_liability_filed: float = 0.0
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
    ais_capital_gains: float = 0.0
    ais_stcg_111a: float = 0.0
    ais_ltcg_112a: float = 0.0
    ais_sft_high_value_txns: float = 0.0
    form26as_total_tds: Optional[float] = None
    form26as_tcs: float = 0.0
    advance_tax_paid: float = 0.0


class AuditRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: str = "IN"
    assessment_year: str = "2025-26"
    filing_date: Optional[str] = "2025-07-20"
    current_date: Optional[str] = "2026-11-27"
    age: int = 32
    parents_senior_citizen: bool = True
    filed_itr: Optional[FiledItrInput] = None
    actual_truth_or_ais: Optional[ActualTruthOrAisInput] = None
    supporting_documents: List[Dict[str, Any]] = Field(default_factory=list)


class NoticeDecodeRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    notice_text: str = ""
    section_hint: Optional[str] = None
    assessment_year: Optional[str] = None


class AssistantAskRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    question: str = Field(..., min_length=2)
    assessment_year: str = "2026-27"
    country: str = "IN"
    include_live_web: bool = True
    user_context: Optional[Dict[str, Any]] = None


class ResidencyCheckRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    country: str = "IN"
    assessment_year: str = "2026-27"
    days_in_india_current_fy: int = Field(default=182, ge=0, le=366)
    days_in_india_preceding_4_fys: int = Field(default=365, ge=0, le=1464)
    days_in_india_preceding_7_fys: int = Field(default=730, ge=0, le=2560)
    resident_in_2_of_10_preceding_fys: bool = True
    is_indian_citizen_or_pio: bool = True
    left_india_for_employment_or_crew: bool = False
    visiting_india_from_abroad: bool = False
    india_sourced_income_exceeds_15l: bool = False
    tax_liable_in_any_other_country: bool = True
