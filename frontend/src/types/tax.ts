export type CountryCode = 'IN' | 'US';
export type AssessmentYear = '2026-27' | '2025-26' | '2024-25' | '2027-28';

export type NavTab =
  | 'wizard'
  | 'audit'
  | 'optimizer'
  | 'portal-guide'
  | 'notice-decoder'
  | 'copilot';

export type KnowHowDocId =
  | 'past_itr'
  | 'ais'
  | 'form26as'
  | 'form16'
  | 'broker_cg'
  | 'intimation_143_1';

export interface TaxpayerProfile {
  name: string;
  pan: string;
  age: number;
  age_category: 'below_60' | 'senior_60_79' | 'super_senior_80_plus';
  residential_status: 'ROR' | 'RNOR' | 'NRI';
  employer_type: 'private' | 'central_govt' | 'state_govt' | 'psu' | 'pensioner';
  filing_status: 'single' | 'mfj' | 'hoh' | 'married_filing_jointly' | 'head_of_household';
}

export interface SalaryInput {
  gross_salary: number;
  basic_plus_da: number;
  hra_received: number;
  rent_paid: number;
  is_metro: boolean;
  professional_tax: number;
  employer_nps_80ccd2: number;
  other_exempt_allowances: number;
}

export interface HousePropertyInput {
  type: 'self_occupied' | 'let_out';
  gross_rent_received: number;
  municipal_taxes_paid: number;
  home_loan_interest: number;
  pre_construction_interest_total?: number;
  renovation_loan_interest?: number;
}

export interface BusinessProfessionInput {
  sec_44ada_gross_receipts: number;
  sec_44ada_declared_profit_pct: number;
  sec_44ad_digital_turnover: number;
  sec_44ad_cash_turnover: number;
}

export interface CapitalGainsInput {
  stcg_111a_pre_jul23: number;
  stcg_111a_post_jul23: number;
  ltcg_112a_pre_jul23: number;
  ltcg_112a_post_jul23: number;
  property_sale_consideration: number;
  property_purchase_cost: number;
  property_purchase_fy: string;
  property_sale_post_jul23: boolean;
  debt_mf_gains: number;
  vda_crypto_gains: number;
  vda_crypto_losses: number;
}

export interface OtherIncomeInput {
  savings_interest: number;
  fd_interest: number;
  dividends: number;
  family_pension: number;
  other_taxable_income: number;
  foreign_income_inr: number;
  foreign_tax_paid_inr: number;
}

export interface DeductionsInput {
  sec_80c: number;
  sec_80ccd_1b: number;
  sec_80ccd_2: number;
  sec_80d_self: number;
  sec_80d_parents: number;
  parents_senior_citizen: boolean;
  sec_80e: number;
  sec_80eeb?: number;
  sec_80ee_80eea?: number;
  sec_80g: number;
  sec_80tta_ttb: number;
  us_itemized_deductions: number;
}

export interface TaxesPaidInput {
  tds_salary: number;
  tds_other: number;
  tcs: number;
  advance_tax: number;
  self_assessment_tax: number;
}

export interface TaxPayload {
  country: CountryCode;
  assessment_year: AssessmentYear;
  taxpayer_profile: TaxpayerProfile;
  salary: SalaryInput;
  house_property: HousePropertyInput;
  business_profession: BusinessProfessionInput;
  capital_gains: CapitalGainsInput;
  other_income: OtherIncomeInput;
  deductions: DeductionsInput;
  taxes_paid: TaxesPaidInput;
}

export interface SlabItem {
  range: string;
  rate_pct: number;
  taxable_amount: number;
  tax: number;
}

export interface RegimeResult {
  regime: string;
  gross_total_income: number;
  exemptions_total: number;
  standard_deduction: number;
  chapter_via_deductions: number;
  normal_taxable_income: number;
  special_rate_income: number;
  total_taxable_income: number;
  slab_tax: number;
  special_rate_tax: number;
  rebate_87a: number;
  marginal_relief: number;
  tax_after_rebate: number;
  surcharge: number;
  surcharge_marginal_relief: number;
  cess: number;
  total_tax_liability: number;
  interest_and_fees: {
    sec_234a: number;
    sec_234b: number;
    sec_234c: number;
    sec_234f: number;
    total: number;
  };
  taxes_paid_total: number;
  net_tax_payable: number;
  refund_due: number;
  effective_tax_rate_pct: number;
  slab_breakdown: SlabItem[];
  deduction_breakdown?: Record<string, number>;
}

export interface LineItemExplanation {
  id: string;
  label: string;
  eli5: string;
  amount_new: number;
  amount_old: number;
}

export interface CalculateResponse {
  country: CountryCode;
  assessment_year: string;
  recommended_regime: 'new' | 'old' | 'standard' | 'itemized';
  net_savings: number;
  recommendation_summary: string;
  itr_form: {
    recommended: string;
    title: string;
    reasons: string[];
    disqualifiers_triggered: string[];
  };
  new_regime: RegimeResult;
  old_regime: RegimeResult;
  schedules?: Record<string, unknown>;
  line_item_explanations: LineItemExplanation[];
}

export interface WhatIfSliders {
  extra_80c: number;
  extra_80d: number;
  extra_nps_80ccd1b: number;
  employer_nps_80ccd2: number;
  unrealized_ltcg_equity: number;
  unrealized_stcg_loss: number;
}

export interface OptimizeRecommendation {
  id: string;
  title: string;
  section: string;
  regime_applicable: string;
  additional_investment_needed: number;
  annual_tax_saved: number;
  priority: 'high' | 'medium' | 'low' | string;
  plain_english: string;
  action_steps: string[];
}

export interface OptimizeResponse {
  baseline_best_tax: number;
  optimized_best_tax: number;
  max_potential_savings: number;
  breakeven_deductions_for_old_regime: number;
  recommendations: OptimizeRecommendation[];
  what_if_result: {
    scenario_tax_new: number;
    scenario_tax_old: number;
    best_scenario_tax: number;
    delta_saved: number;
  };
  capital_gains_harvesting: {
    ltcg_exemption_limit: number;
    ltcg_used: number;
    remaining_tax_free_ltcg_headroom: number;
    tax_saved_by_harvesting_ltcg: number;
    loss_harvesting_offset_tax_saved: number;
    explanation: string;
  };
}

export interface ExtractedField {
  field_key: string;
  label: string;
  value: number | string;
  confidence: number;
  source_snippet: string;
}

export interface DocumentParseResponse {
  detected_doc_type: string;
  doc_type_label: string;
  parser_used: string;
  ai_enhanced: boolean;
  overall_confidence: number;
  requires_password?: boolean;
  is_encrypted?: boolean;
  assessment_year: string;
  extracted_fields: ExtractedField[];
  mapped_tax_payload: Partial<TaxPayload> & {
    filed_itr?: Partial<AuditPayload['filed_itr']>;
  };
  warnings: string[];
}

export interface AuditPayload {
  country: CountryCode;
  assessment_year: string;
  filing_date?: string;
  filed_itr: {
    itr_form: string;
    regime_chosen: 'old' | 'new';
    reported_gross_salary: number;
    reported_other_income: number;
    reported_capital_gains: number;
    claimed_deductions: {
      sec_80c?: number;
      sec_80d?: number;
      sec_80ccd_1b?: number;
      sec_80ccd_2?: number;
      sec_80tta?: number;
    };
    tax_paid_claimed: number;
    tax_liability_filed: number;
    refund_claimed: number;
  };
  actual_truth_or_ais: {
    form16_gross_salary: number;
    basic_plus_da: number;
    employer_nps_80ccd2_eligible: number;
    eligible_80c: number;
    eligible_80d_self: number;
    eligible_80d_senior_parents: number;
    ais_savings_interest: number;
    ais_fd_interest: number;
    ais_dividends: number;
    ais_capital_gains: number;
    form26as_total_tds: number;
  };
}

export interface AuditDiscrepancy {
  id: string;
  category: string;
  severity: 'high' | 'medium' | 'low' | string;
  item: string;
  filed_amount: number;
  ais_or_26as_amount: number;
  difference: number;
  tax_impact_inr: number;
  explanation: string;
}

export interface ReconciliationRow {
  head: string;
  filed: number;
  form16: number | null;
  ais: number | null;
  form26as: number | null;
  status: 'match' | 'mismatch' | 'omitted' | 'unclaimed' | string;
}

export interface AuditResponse {
  assessment_year: string;
  health_score: number;
  status: 'healthy' | 'needs_review' | 'action_required' | string;
  notice_risk: 'low' | 'medium' | 'high';
  summary: string;
  financial_impact: {
    tax_as_filed: number;
    correct_optimal_tax: number;
    optimal_regime: string;
    net_overpaid_or_refundable: number;
    additional_tax_due: number;
    unclaimed_tds: number;
    underreported_income_total: number;
  };
  discrepancies: AuditDiscrepancy[];
  reconciliation_matrix: ReconciliationRow[];
  remediation: {
    recommended_section: string;
    form_type: string;
    deadline: string;
    additional_tax_pct: number;
    can_claim_refund: boolean;
    steps: string[];
  };
}

export interface PortalGuide {
  id: string;
  title: string;
  category: string;
  estimated_minutes: number;
  what_it_is: string;
  why_needed: string;
  file_formats: string[];
  password_hint: string;
  steps: {
    step: number;
    action: string;
    portal_path: string;
    tip: string;
  }[];
}

export interface NoticeDecodeResponse {
  detected_section: string;
  notice_title: string;
  severity: 'low' | 'medium' | 'high';
  urgency_deadline: string;
  demand_amount_detected: number;
  refund_amount_detected: number;
  is_demand_likely_valid: string;
  plain_english_why: string;
  what_to_check: string[];
  portal_response_steps: {
    step: number;
    action: string;
    detail: string;
  }[];
}

export interface AssistantAskResponse {
  question: string;
  answer_markdown: string;
  eli5_summary: string;
  assessment_year: string;
  citations: {
    section: string;
    act: string;
    ay_applicability: string;
    summary: string;
  }[];
  sources: {
    title: string;
    url: string;
    source_type: string;
  }[];
  retrieval_mode: string;
  suggested_followups: string[];
}

export interface TaxLawUpdate {
  id: string;
  date: string;
  category: string;
  assessment_year: string;
  title: string;
  summary: string;
  sections: string[];
  source_url: string;
}

export interface ResidencyCheckPayload {
  country: CountryCode;
  assessment_year: string;
  days_in_india_current_fy: number;
  days_in_india_preceding_4_fys: number;
  days_in_india_preceding_7_fys: number;
  resident_in_2_of_10_preceding_fys: boolean;
  is_indian_citizen_or_pio: boolean;
  left_india_for_employment_or_crew: boolean;
  visiting_india_from_abroad: boolean;
  india_sourced_income_exceeds_15l: boolean;
  tax_liable_in_any_other_country: boolean;
}

export interface ResidencyCheckResponse {
  status: 'ROR' | 'RNOR' | 'NRI';
  status_full: string;
  section: string;
  rule_triggered: string;
  taxable_scope: {
    indian_income: string;
    foreign_income: string;
    schedule_fa_required: boolean;
    form_67_dtaa_applicable: boolean;
  };
  plain_english: string;
  checklist: string[];
}

export interface DemoPersona {
  id: string;
  name: string;
  badge: string;
  tagline: string;
  country: CountryCode;
  assessment_year: AssessmentYear;
  recommended_itr: string;
  mode: 'filing' | 'audit';
  life_situations: string[];
  tax_input: TaxPayload;
  audit_input?: AuditPayload;
  sample_documents?: {
    id: string;
    filename: string;
    doc_type: string;
    title: string;
    raw_content?: string;
    raw_json?: Record<string, unknown>;
  }[];
}
