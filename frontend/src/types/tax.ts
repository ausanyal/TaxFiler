export type CountryCode = 'AU' | 'IN' | 'US';
export type AssessmentYear = '2026-27' | '2025-26' | '2024-25' | '2027-28' | '2024' | '2025' | '2026';

export type EntityType =
  | 'individual'
  | 'sole_trader'
  | 'company'
  | 'partnership_trust'
  | 'sole_proprietor_presumptive'
  | 'partnership_firm'
  | 'domestic_company'
  | 'sole_proprietor'
  | 'partnership'
  | 's_corp'
  | 'c_corp';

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
  | 'intimation_143_1'
  | 'ato_prefill'
  | 'ato_bas'
  | 'ato_noa'
  | 'irs_transcript'
  | 'form_w2'
  | 'form_1099'
  | 'form_1120s';

export interface TaxpayerProfile {
  name?: string;
  pan?: string;
  age?: number;
  age_category?: 'below_60' | 'senior_60_79' | 'super_senior_80_plus' | string;
  residential_status?: 'ROR' | 'RNOR' | 'NRI' | 'resident' | 'non_resident' | 'whm' | 'resident_alien' | 'nonresident_alien' | string;
  residency_status?: string;
  employer_type?: 'private' | 'central_govt' | 'state_govt' | 'psu' | 'pensioner' | string;
  filing_status?: 'single' | 'mfj' | 'mfs' | 'hoh' | 'married_filing_jointly' | 'head_of_household' | string;
  entity_type?: EntityType;
  preferred_regime?: string;
  tax_regime_section?: string;

  // AU fields
  family_status?: string;
  dependent_children?: number;
  has_private_hospital_cover?: boolean;
  days_without_private_hospital_cover?: number;
  sapto_eligible?: boolean;
  has_help_debt?: boolean;
  help_debt_balance?: number;
  abn?: string;
  aggregated_turnover?: number;
  is_base_rate_entity?: boolean;
  is_nfp?: boolean;

  // US fields
  is_blind?: boolean;
  spouse_age?: number;
  spouse_blind?: boolean;
  spouse_itemizes?: boolean;
  qualifying_children_under_17?: number;
  qualifying_children_eitc?: number;
  is_full_time_student?: boolean;
  is_dependent?: boolean;
}

export interface SalaryInput {
  gross_salary?: number;
  w2_wages?: number;
  basic_salary?: number;
  basic_plus_da?: number;
  dearness_allowance?: number;
  hra_received?: number;
  rent_paid?: number;
  is_metro?: boolean;
  professional_tax?: number;
  employer_nps_80ccd2?: number;
  other_exempt_allowances?: number;
  perquisites?: number;
  profits_in_lieu?: number;
  reportable_fringe_benefits?: number;
  employer_sg_super?: number;
}

export interface HousePropertyInput {
  type?: 'self_occupied' | 'let_out' | string;
  gross_rent_received?: number;
  municipal_taxes_paid?: number;
  home_loan_interest?: number;
  pre_construction_interest?: number;
  pre_construction_interest_total?: number;
  renovation_loan_interest?: number;
  net_rental_income?: number;
}

export interface BusinessProfessionInput {
  entity_type?: EntityType;
  turnover?: number;
  gross_revenue?: number;
  operating_expenses?: number;
  trading_income?: number;
  passive_income?: number;
  abn_turnover?: number;

  // IN fields
  sec_44ada_gross_receipts?: number;
  sec_44ada_declared_profit_pct?: number;
  sec_44ad_digital_turnover?: number;
  sec_44ad_cash_turnover?: number;
  regular_business_net_profit?: number;
  regular_business_profit?: number;
  regular_business_profit_is_post_remuneration?: boolean;
  book_profit?: number;
  partner_remuneration?: number;
  partner_interest?: number;
  partner_interest_rate_pct?: number;
  sec_115baa_opted?: boolean;
  corporate_regime?: string;
  form_10ic_filed?: boolean;
  form_10id_filed?: boolean;
  digital_receipts_pct?: number;
  msme_overdue_43bh?: number;
  tds_default_40aia?: number;
  cash_disallowed_40a3?: number;

  // AU fields
  instant_asset_write_off?: number;
  asset_cost?: number;
  psi_results_test_passed?: boolean;
  gst_registered?: boolean;
  is_taxi_or_rideshare?: boolean;
  is_nfp?: boolean;
  employee_ote_wages?: number;
  sg_paid?: number;
  is_base_rate_entity?: boolean;
  aggregated_turnover?: number;
  undistributed_trust_income?: number;

  // US fields
  nec_1099_income?: number;
  qbi_eligible?: boolean;
  is_sstb?: boolean;
  officer_w2_salary?: number;
  k1_ordinary_income?: number;
  employer_fica?: number;
  guaranteed_payments_707c?: number;
  sec_179_expense?: number;
  bonus_depreciation?: number;
  post_jan19_bonus_depreciation?: boolean;
  meals_expense?: number;
  home_office_sqft?: number;
  biz_w2_wages_paid?: number;
  ubia_qualified_property?: number;
}

export interface CapitalGainsInput {
  stcg_111a?: number;
  ltcg_112a?: number;
  stcg_other?: number;
  ltcg_112_other?: number;
  stcl_setoff_or_bf?: number;
  ltcl_setoff_or_bf?: number;
  stcg_111a_pre_jul23?: number;
  stcg_111a_post_jul23?: number;
  ltcg_112a_pre_jul23?: number;
  ltcg_112a_post_jul23?: number;
  property_sale_consideration?: number;
  property_purchase_cost?: number;
  property_purchase_fy?: string;
  property_sale_fy?: string;
  property_sale_post_jul23?: boolean;
  property_ltcg_gain?: number;
  debt_mf_gains?: number;
  vda_crypto_gains?: number;
  vda_crypto_losses?: number;

  // AU fields
  au_ltcg_gross?: number;
  au_stcg_gross?: number;
  capital_losses?: number;
  held_over_12_months?: boolean;

  // US fields
  us_long_term_gains?: number;
  us_short_term_gains?: number;
}

export interface OtherIncomeInput {
  savings_interest?: number;
  fd_interest?: number;
  dividends?: number;
  family_pension?: number;
  other_taxable_income?: number;
  foreign_income_inr?: number;
  foreign_income_usd?: number;
  foreign_tax_paid_inr?: number;

  // AU fields
  bank_interest?: number;
  franked_dividends?: number;
  franking_credits?: number;
  unfranked_dividends?: number;
  net_rental_income?: number;
  net_investment_loss?: number;

  // US fields
  qualified_dividends?: number;
}

export interface DeductionsInput {
  sec_80c?: number;
  sec_80ccd_1b?: number;
  sec_80ccd_2?: number;
  sec_80d_self?: number;
  sec_80d_parents?: number;
  self_senior_citizen?: boolean;
  parents_senior_citizen?: boolean;
  sec_80e?: number;
  sec_80eeb?: number;
  sec_80ee_80eea?: number;
  sec_80gg?: number;
  sec_80g?: number;
  sec_80tta_ttb?: number;
  other_chapter_via?: number;

  // AU fields
  wfh_hours?: number;
  wfh_deduction?: number;
  car_km?: number;
  car_deduction?: number;
  self_education?: number;
  self_education_expenses?: number;
  dgr_donations?: number;
  personal_super_contribution?: number;
  personal_super_deductible?: number;
  concessional_super?: number;
  employer_sg_super?: number;
  prior_30_june_tsb?: number;
  unused_concessional_cap_carry_forward?: number;
  work_related_deductions?: number;
  other_deductions?: number;

  // US fields
  us_itemized_deductions?: number;
  k401_contribution?: number;
  ira_contribution?: number;
  hsa_contribution?: number;
  hsa_coverage?: string;
  salt_paid?: number;
  mortgage_interest?: number;
  mortgage_principal?: number;
  medical_expenses?: number;
  charitable_donations?: number;
  aotc_education_expenses?: number;
  savers_credit_contribution?: number;
}

export interface TaxesPaidInput {
  tds_salary?: number;
  tds_other?: number;
  tcs?: number;
  advance_tax?: number;
  self_assessment_tax?: number;
  payg_withheld?: number;
  payg_instalments?: number;
  federal_withheld?: number;
}

export interface TaxPayload {
  country: CountryCode;
  assessment_year: AssessmentYear;
  financial_year?: string;
  tax_year?: string | number;
  entity_type?: EntityType;
  corporate_regime?: string;
  filing_status?: string;
  chosen_regime?: string;
  filing_date?: string;
  due_date?: string;
  taxpayer_profile?: TaxpayerProfile;
  salary?: SalaryInput;
  house_property?: HousePropertyInput;
  business_profession?: BusinessProfessionInput;
  capital_gains?: CapitalGainsInput;
  other_income?: OtherIncomeInput;
  deductions?: DeductionsInput;
  taxes_paid?: TaxesPaidInput;
  what_if?: Partial<WhatIfSliders>;
  income?: Record<string, unknown>;
  business?: Record<string, unknown>;
  company_income?: Record<string, unknown>;
  other_sources?: Record<string, unknown>;
  flags?: Record<string, unknown>;
  portfolio?: Record<string, unknown>;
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
  // AU & US statutory extras
  medicare_levy?: number;
  medicare_levy_surcharge?: number;
  help_repayment?: number;
  lito_offset?: number;
  sbito_offset?: number;
  franking_credits?: number;
  self_employment_tax?: number;
  qbi_deduction?: number;
  k1_ordinary_income?: number;
  niit_tax?: number;
  child_tax_credit?: number;
  eitc_credit?: number;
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
  financial_year?: string;
  tax_year?: string | number;
  entity_type?: EntityType | string;
  currency?: string;
  currency_symbol?: string;
  recommended_regime:
    | 'new'
    | 'old'
    | 'standard'
    | 'itemized'
    | 'resident_stage3'
    | 'foreign_resident'
    | 'temporary_resident'
    | 'whm'
    | 'base_rate_entity'
    | 'standard_company'
    | 'partnership_llp'
    | '115baa'
    | '115bab'
    | 'normal'
    | 'c_corp_1120';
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
  selected_regime_result?: RegimeResult;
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
  extra_hra_rent_paid?: number;
  extra_80e?: number;
  extra_80eeb?: number;
  extra_home_loan_interest?: number;
  extra_personal_super?: number;
  extra_super?: number;
  extra_wfh_hours?: number;
  extra_dgr_donations?: number;
  extra_iawo?: number;
  has_private_hospital_cover?: boolean;
  extra_401k?: number;
  extra_hsa?: number;
  extra_ira?: number;
  extra_itemized_deductions?: number;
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
  eligibility_conditions?: string[];
  source_ref?: string;
  net_after_super_tax_saved?: number;
}

export interface OptimizeResponse {
  country?: CountryCode;
  assessment_year?: string;
  financial_year?: string;
  tax_year?: string | number;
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
    filed_itr?: Partial<FiledItrInput>;
  };
  warnings: string[];
}

export interface FiledItrInput {
  itr_form?: string;
  regime_chosen?: 'old' | 'new' | string;
  reported_gross_salary?: number;
  reported_house_property_income?: number;
  reported_business_income?: number;
  reported_other_income?: number;
  reported_capital_gains?: number;
  claimed_deductions?: {
    sec_80c?: number;
    sec_80d_self?: number;
    sec_80d_parents?: number;
    sec_80ccd_1b?: number;
    sec_80ccd_2?: number;
    sec_80tta?: number;
    sec_80tta_ttb?: number;
    standard_deduction?: number;
  };
  tax_paid_claimed?: number;
  tax_liability_filed?: number | null;
  refund_claimed?: number;
}

export interface ActualTruthOrAisInput {
  form16_gross_salary?: number;
  basic_plus_da?: number;
  hra_received?: number;
  rent_paid?: number;
  professional_tax?: number;
  employer_nps_80ccd2_eligible?: number;
  eligible_80c?: number;
  eligible_80ccd_1b?: number;
  eligible_80d_self?: number;
  eligible_80d_senior_parents?: number;
  home_loan_interest?: number;
  ais_savings_interest?: number;
  ais_fd_interest?: number;
  ais_dividends?: number;
  ais_capital_gains?: number;
  ais_stcg_111a?: number;
  ais_ltcg_112a?: number;
  ais_sft_high_value_txns?: number;
  form26as_total_tds?: number;
  form26as_tcs?: number;
  advance_tax_paid?: number;
}

export interface AuditPayload {
  country: CountryCode;
  assessment_year?: string;
  financial_year?: string;
  tax_year?: string | number;
  filing_date?: string;
  current_date?: string;
  age?: number;
  parents_senior_citizen?: boolean;
  filed_itr?: FiledItrInput;
  actual_truth_or_ais?: ActualTruthOrAisInput;
  lodged_return?: Record<string, unknown>;
  ato_prefill_and_records?: Record<string, unknown>;
  filed_return?: Record<string, unknown>;
  irs_transcript_and_records?: Record<string, unknown>;
  supporting_documents?: Record<string, unknown>[];
}

export interface AuditDiscrepancy {
  id: string;
  category: string;
  section?: string;
  source?: string;
  source_ref?: string;
  severity: 'high' | 'medium' | 'low' | string;
  item: string;
  filed_amount: number;
  ais_or_26as_amount: number;
  actual_amount?: number;
  difference: number;
  tax_impact_inr: number;
  tax_impact?: number;
  tax_impact_aud?: number;
  tax_impact_usd?: number;
  plain_english?: string;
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
  country?: CountryCode;
  assessment_year: string;
  financial_year?: string;
  tax_year?: string | number;
  health_score: number;
  audit_health_score?: number;
  status: 'healthy' | 'needs_review' | 'action_required' | string;
  notice_risk: 'low' | 'medium' | 'high';
  notice_risk_level?: 'low' | 'medium' | 'high' | string;
  summary: string;
  financial_impact: {
    tax_as_filed: number;
    correct_optimal_tax: number;
    optimal_regime: string;
    net_overpaid_or_refundable: number;
    additional_tax_due: number;
    unclaimed_tds: number;
    underreported_income_total: number;
    overpaid_refund_recoverable?: number;
    underpaid_tax_due?: number;
    unclaimed_payg?: number;
    net_delta?: number;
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
  short_title?: string;
  category: string;
  difficulty?: string;
  document_type?: string;
  estimated_minutes: number;
  what_it_is: string;
  why_needed: string;
  file_formats: string[];
  password_hint: string;
  portal_navigation_path?: string;
  direct_url?: string;
  steps: {
    step: number;
    action: string;
    portal_path: string;
    tip: string;
  }[];
}

export interface PortalGuidesResponse {
  country: CountryCode;
  portal_name?: string;
  portal_url: string;
  business_portal_url?: string;
  ais_portal_url?: string;
  prerequisites?: { id: string; title: string; description: string }[];
  guides: PortalGuide[];
}

export interface NoticeDecodeResponse {
  country?: CountryCode;
  detected_section: string;
  notice_code?: string;
  statutory_section?: string;
  cited_rules?: string[];
  assessment_year?: string;
  din_reference?: string | null;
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
  official_url?: string | null;
}

export interface AssistantAskResponse {
  country?: CountryCode;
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
  country?: CountryCode;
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
  assessment_year?: string;
  financial_year?: string;
  tax_year?: string;

  // IN fields
  days_in_india_current_fy?: number;
  days_in_india_preceding_4_fys?: number;
  days_in_india_preceding_7_fys?: number;
  resident_in_2_of_10_preceding_fys?: boolean;
  is_indian_citizen_or_pio?: boolean;
  left_india_for_employment_or_crew?: boolean;
  visiting_india_from_abroad?: boolean;
  india_sourced_income_exceeds_15l?: boolean;
  tax_liable_in_any_other_country?: boolean;

  // AU fields
  days_in_australia?: number;
  days_in_australia_current_fy?: number;
  days_in_country?: number;
  resides_in_australia?: boolean;
  resides_ordinarily?: boolean;
  australian_domicile?: boolean;
  domicile_in_country?: boolean;
  permanent_place_of_abode_abroad?: boolean;
  commonwealth_super_scheme_member?: boolean;
  working_holiday_maker_visa?: boolean;
  temporary_resident_visa?: boolean;

  // US fields
  days_current_year?: number;
  days_in_us_current_year?: number;
  days_prev_year_1?: number;
  days_prev_year_2?: number;
  is_us_citizen?: boolean;
  has_green_card?: boolean;
  closer_connection_exception?: boolean;
}

export interface ResidencyCheckResponse {
  country?: CountryCode;
  assessment_year?: string;
  financial_year?: string;
  status:
    | 'ROR'
    | 'RNOR'
    | 'NRI'
    | 'RESIDENT'
    | 'FOREIGN_RESIDENT'
    | 'WORKING_HOLIDAY_MAKER'
    | 'TEMPORARY_RESIDENT'
    | 'RESIDENT_ALIEN'
    | 'NONRESIDENT_ALIEN'
    | string;
  status_full: string;
  section: string;
  rule_triggered: string;
  taxable_scope: {
    indian_income?: string;
    australian_income?: string;
    us_income?: string;
    foreign_income: string;
    schedule_fa_required?: boolean;
    form_67_dtaa_applicable?: boolean;
    cgt_50_discount?: boolean;
    medicare_levy?: string;
    fbar_fincen_114_required?: boolean;
  };
  plain_english: string;
  checklist: string[];
}

export interface DemoPersona {
  id: string;
  slug?: string;
  name: string;
  badge: string;
  tagline: string;
  story?: string;
  country: CountryCode;
  assessment_year: AssessmentYear;
  financial_year?: string;
  tax_year?: string;
  entity_type?: EntityType;
  filing_status?: string;
  recommended_itr: string;
  recommended_form?: string;
  mode: 'filing' | 'audit';
  life_situations: string[];
  tax_input: TaxPayload;
  audit_input?: AuditPayload;
  expected_highlights?: Record<string, unknown>;
  sample_documents?: {
    id: string;
    filename: string;
    path?: string;
    doc_type: string;
    title: string;
    description?: string;
    raw_content?: string;
    raw_json?: Record<string, unknown>;
  }[];
}
