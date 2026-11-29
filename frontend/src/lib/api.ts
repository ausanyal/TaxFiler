import type {
  AssistantAskResponse,
  AuditPayload,
  AuditResponse,
  CalculateResponse,
  CountryCode,
  DemoPersona,
  DocumentParseResponse,
  NoticeDecodeResponse,
  OptimizeResponse,
  PortalGuide,
  PortalGuidesResponse,
  ResidencyCheckPayload,
  ResidencyCheckResponse,
  TaxLawUpdate,
  TaxPayload,
  WhatIfSliders,
} from '../types/tax';
import {
  FALLBACK_PERSONAS,
  fallbackAskCopilot,
  fallbackAuditPastReturn,
  fallbackCalculateTaxes,
  fallbackDecodeNotice,
  fallbackOptimizeTaxes,
  fallbackParseDocument,
  fallbackResidencyCheck,
  getFallbackLiveUpdates,
  getFallbackPortalGuides,
} from './fallbacks';

export interface HealthInfo {
  status: string;
  ai_available: boolean;
  live_web_enabled: boolean;
  backend_connected: boolean;
}

async function fetchJson<T>(url: string, init?: RequestInit, timeoutMs = 8000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const headers = new Headers(init?.headers);
    if (!(init?.body instanceof FormData) && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }
    const res = await fetch(url, {
      ...init,
      signal: controller.signal,
      headers,
    });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

export async function checkBackendHealth(): Promise<HealthInfo> {
  try {
    const data = await fetchJson<{
      status?: string;
      ai_capabilities?: { gemini_available?: boolean };
      live_web_access?: { enabled?: boolean };
    }>('/api/health', undefined, 4000);
    return {
      status: data.status || 'ok',
      ai_available: Boolean(data.ai_capabilities?.gemini_available),
      live_web_enabled: Boolean(data.live_web_access?.enabled ?? true),
      backend_connected: true,
    };
  } catch {
    return {
      status: 'local-engine',
      ai_available: false,
      live_web_enabled: false,
      backend_connected: false,
    };
  }
}

export async function fetchPersonas(country?: CountryCode): Promise<DemoPersona[]> {
  try {
    const url = country ? `/api/personas?country=${encodeURIComponent(country)}` : '/api/personas';
    const data = await fetchJson<{ personas?: DemoPersona[] }>(url);
    if (Array.isArray(data.personas) && data.personas.length > 0) {
      return data.personas;
    }
  } catch {
    // Graceful fallback
  }
  return country ? FALLBACK_PERSONAS.filter((p) => p.country === country) : FALLBACK_PERSONAS;
}

export async function fetchPersonaById(id: string): Promise<DemoPersona | null> {
  try {
    const data = await fetchJson<{ persona?: DemoPersona }>(`/api/personas/${encodeURIComponent(id)}`);
    if (data.persona) return data.persona;
  } catch {
    // Graceful fallback
  }
  return FALLBACK_PERSONAS.find((p) => p.id === id) || null;
}

export async function calculateTaxesApi(payload: TaxPayload): Promise<CalculateResponse> {
  const fallback = fallbackCalculateTaxes(payload);
  try {
    const res = await fetchJson<Partial<CalculateResponse>>('/api/calculate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (res && res.new_regime && res.old_regime) {
      return {
        ...fallback,
        ...res,
        country: res.country || payload.country,
        new_regime: {
          ...fallback.new_regime,
          ...res.new_regime,
          slab_breakdown: res.new_regime.slab_breakdown || fallback.new_regime.slab_breakdown,
          interest_and_fees: res.new_regime.interest_and_fees || fallback.new_regime.interest_and_fees,
        },
        old_regime: {
          ...fallback.old_regime,
          ...res.old_regime,
          slab_breakdown: res.old_regime.slab_breakdown || fallback.old_regime.slab_breakdown,
          interest_and_fees: res.old_regime.interest_and_fees || fallback.old_regime.interest_and_fees,
        },
        itr_form: {
          ...fallback.itr_form,
          ...(res.itr_form || {}),
          reasons: res.itr_form?.reasons || fallback.itr_form.reasons,
          disqualifiers_triggered:
            res.itr_form?.disqualifiers_triggered || fallback.itr_form.disqualifiers_triggered,
        },
        line_item_explanations:
          Array.isArray(res.line_item_explanations) && res.line_item_explanations.length > 0
            ? res.line_item_explanations
            : fallback.line_item_explanations,
      };
    }
  } catch {
    // Use client-side deterministic calculation fallback
  }
  return fallback;
}

export async function optimizeTaxesApi(
  payload: TaxPayload,
  whatIf?: Partial<WhatIfSliders>
): Promise<OptimizeResponse> {
  const fallback = fallbackOptimizeTaxes(payload, whatIf);
  try {
    const res = await fetchJson<Partial<OptimizeResponse>>('/api/optimize', {
      method: 'POST',
      body: JSON.stringify({ ...payload, what_if: whatIf }),
    });
    if (res && Array.isArray(res.recommendations)) {
      return {
        ...fallback,
        ...res,
        what_if_result: { ...fallback.what_if_result, ...(res.what_if_result || {}) },
        capital_gains_harvesting: {
          ...fallback.capital_gains_harvesting,
          ...(res.capital_gains_harvesting || {}),
        },
      };
    }
  } catch {
    // Fallback
  }
  return fallback;
}

export async function exportItrJsonApi(
  payload: TaxPayload,
  chosenRegime: string,
  calc: CalculateResponse
): Promise<{ filename: string; itr_json: Record<string, unknown>; upload_checklist: string[] }> {
  const prof = payload.taxpayer_profile ?? {};
  const sal = payload.salary ?? {};
  const hp = payload.house_property ?? {};
  const oi = payload.other_income ?? {};
  const tp = payload.taxes_paid ?? {};
  try {
    const res = await fetchJson<{
      filename?: string;
      itr_json?: Record<string, unknown>;
      return_json?: Record<string, unknown>;
      upload_checklist?: string[];
    }>('/api/itr/export-json', {
      method: 'POST',
      body: JSON.stringify({ ...payload, chosen_regime: chosenRegime }),
    });
    const exportObj = res?.itr_json || res?.return_json;
    if (res && exportObj) {
      return {
        filename:
          res.filename ||
          `${calc.itr_form.recommended.replace(/\s+/g, '_')}_${payload.assessment_year}_${prof.pan || 'TAXFILER'}.json`,
        itr_json: exportObj,
        upload_checklist: res.upload_checklist || [],
      };
    }
  } catch {
    // Fallback structured portal-compatible JSON
  }

  const selected = chosenRegime === 'old' || chosenRegime === 'itemized' ? calc.old_regime : calc.new_regime;
  if (payload.country === 'AU') {
    return {
      filename: `ATO_${calc.itr_form.recommended.replace(/\s+/g, '_')}_FY_${payload.assessment_year}.json`,
      itr_json: {
        ATO_Return: {
          Jurisdiction: 'AU',
          FinancialYear: payload.assessment_year,
          EntityType: payload.entity_type || 'individual',
          Taxpayer: prof.name || 'Taxpayer',
          AssessableIncome: selected.gross_total_income,
          Deductions: selected.chapter_via_deductions,
          TaxableIncome: selected.total_taxable_income,
          MedicareLevy: selected.medicare_levy ?? selected.cess,
          TotalTaxLiability: selected.total_tax_liability,
          PAYGCredits: selected.taxes_paid_total,
          RefundDue: selected.refund_due,
          BalancePayable: selected.net_tax_payable,
        },
      },
      upload_checklist: [
        'Confirm employer Single Touch Payroll (STP) Income Statement is marked "Tax ready" in myGov.',
        'Verify bank interest, ASX franked dividends & franking credits (Div 207) in ATO Pre-Fill.',
        'Log in to my.gov.au -> Australian Taxation Office -> Prepare Return (or Online Services for Business).',
        'Keep WFH diary (70c/hr), car logbook/km, and s 290-170 Super Notice of Intent acknowledgment.',
        'Lodge return and save your Notice of Assessment (NOA) from your myGov Inbox.',
      ],
    };
  }
  if (payload.country === 'US') {
    return {
      filename: `IRS_${calc.itr_form.recommended.replace(/\s+/g, '_')}_TY_${payload.assessment_year}.json`,
      itr_json: {
        IRS_Return: {
          Jurisdiction: 'US',
          TaxYear: payload.assessment_year,
          Form: calc.itr_form.recommended,
          FilingStatus: payload.filing_status || prof.filing_status || 'single',
          Regime: chosenRegime,
          GrossIncome: selected.gross_total_income,
          DeductionUsed: Math.max(selected.standard_deduction, selected.chapter_via_deductions),
          TaxableIncome: selected.total_taxable_income,
          TotalFederalTax: selected.total_tax_liability,
          FederalWithheldAndEstimated: selected.taxes_paid_total,
          RefundDue: selected.refund_due,
          BalanceDue: selected.net_tax_payable,
        },
      },
      upload_checklist: [
        'Reconcile all W-2, 1099-NEC, 1099-INT, 1099-DIV, and 1099-B boxes against your IRS Wage & Income Transcript.',
        'Attach Schedule C & Schedule SE (if self-employed) and Form 8995 for the 20% QBI § 199A deduction.',
        'Confirm Standard Deduction vs OBBBA Schedule A Itemized ($40k SALT cap).',
        'E-file Form 1040 (or Form 1120-S by March 15) and verify routing/account number for Direct Deposit.',
        'If paying a balance due, submit via irs.gov/payments/direct-pay under the primary taxpayer SSN by April 15.',
      ],
    };
  }

  return {
    filename: `${calc.itr_form.recommended}_AY_${payload.assessment_year}_${prof.pan || 'PAN'}.json`,
    itr_json: {
      ITR: {
        [calc.itr_form.recommended.replace('-', '')]: {
          CreationInfo: {
            SWVersionNo: 'TaxFiler-2026.11',
            IntermediaryCity: 'Bengaluru',
            JSONCreationDate: new Date().toISOString().slice(0, 10),
          },
          Form_ITR: {
            FormName: calc.itr_form.recommended,
            AssessmentYear: payload.assessment_year.slice(0, 4),
            SchemaVer: 'Ver1.0',
          },
          PersonalInfo: {
            AssesseeName: { SurNameOrOrgName: prof.name || 'Taxpayer' },
            PAN: prof.pan || 'ABCDE1234F',
            Status: 'I',
          },
          FilingStatus: {
            ReturnFileSec: 11,
            OptOutNewTaxRegime: chosenRegime === 'old' ? 'Y' : 'N',
            ResidentialStatus: prof.residential_status || 'ROR',
          },
          IncomeDeductions: {
            GrossSalary: sal.gross_salary ?? 0,
            StandardDeduction: selected.standard_deduction,
            IncomeFromHP: (hp.gross_rent_received ?? 0) - (hp.home_loan_interest ?? 0),
            IncomeOthSrc: (oi.savings_interest ?? 0) + (oi.fd_interest ?? 0) + (oi.dividends ?? 0),
            GrossTotIncome: selected.gross_total_income,
            TotalChapVIADeductions: selected.chapter_via_deductions,
            TotalIncome: selected.total_taxable_income,
          },
          TaxComputation: {
            TotalTaxPayable: selected.slab_tax + selected.special_rate_tax,
            Rebate87A: selected.rebate_87a,
            MarginalRelief: selected.marginal_relief,
            EducationCess: selected.cess,
            GrossTaxLiability: selected.total_tax_liability,
          },
          TaxPaid: {
            TaxesPaid: {
              TDS: (tp.tds_salary ?? 0) + (tp.tds_other ?? 0),
              TCS: tp.tcs ?? 0,
              AdvanceTax: tp.advance_tax ?? 0,
              SelfAssessmentTax: tp.self_assessment_tax ?? 0,
              TotalTaxesPaid: selected.taxes_paid_total,
            },
            BalTaxPayable: selected.net_tax_payable,
          },
          Refund: {
            RefundDue: selected.refund_due,
          },
        },
      },
    },
    upload_checklist: [
      'Log in to eportal.incometax.gov.in with PAN & password.',
      'Go to e-File → Income Tax Returns → File Income Tax Return → Select AY & Mode: Offline.',
      'Attach this downloaded .json file and run Portal Pre-Validation.',
      'Confirm bank account has "Validated & EVC Enabled" badge for refund credit.',
      'e-Verify immediately using 6-digit Aadhaar OTP within 30 days.',
    ],
  };
}

export async function parseDocumentApi(
  file?: File,
  rawText?: string,
  docTypeHint?: string,
  password?: string,
  panHint?: string,
  country?: CountryCode
): Promise<DocumentParseResponse> {
  try {
    if (file) {
      const form = new FormData();
      form.append('file', file);
      if (docTypeHint) form.append('doc_type_hint', docTypeHint);
      if (password && password.trim()) form.append('password', password.trim());
      if (panHint && panHint.trim()) form.append('pan_hint', panHint.trim());
      if (country) form.append('country', country);
      const res = await fetchJson<DocumentParseResponse>('/api/documents/parse', {
        method: 'POST',
        body: form,
      });
      if (res && (res.requires_password || Array.isArray(res.extracted_fields))) return res;
    } else if (rawText) {
      let parsedJson: Record<string, unknown> | undefined;
      try {
        const trimmed = rawText.trim();
        if (trimmed.startsWith('{')) parsedJson = JSON.parse(trimmed) as Record<string, unknown>;
      } catch {
        parsedJson = undefined;
      }
      const res = await fetchJson<DocumentParseResponse>('/api/documents/parse', {
        method: 'POST',
        body: JSON.stringify({
          country,
          raw_text: rawText,
          raw_json: parsedJson,
          doc_type_hint: docTypeHint,
          password: password?.trim() || undefined,
          pan_hint: panHint?.trim() || undefined,
        }),
      });
      if (res && (res.requires_password || Array.isArray(res.extracted_fields))) return res;
    }
  } catch {
    // Fallback
  }
  return fallbackParseDocument(file?.name || docTypeHint || 'form16', rawText || '', password || '', country);
}

export async function auditPastReturnApi(payload: AuditPayload): Promise<AuditResponse> {
  const fallback = fallbackAuditPastReturn(payload);
  try {
    const res = await fetchJson<Partial<AuditResponse>>('/api/audit', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (res && typeof res.health_score === 'number') {
      return {
        ...fallback,
        ...res,
        country: res.country || payload.country,
        financial_impact: { ...fallback.financial_impact, ...(res.financial_impact || {}) },
        discrepancies: Array.isArray(res.discrepancies) ? res.discrepancies : fallback.discrepancies,
        reconciliation_matrix: Array.isArray(res.reconciliation_matrix)
          ? res.reconciliation_matrix
          : fallback.reconciliation_matrix,
        remediation: {
          ...fallback.remediation,
          ...(res.remediation || {}),
          steps: res.remediation?.steps || fallback.remediation.steps,
        },
      };
    }
  } catch {
    // Fallback
  }
  return fallback;
}

export async function fetchPortalGuidesApi(country: CountryCode = 'IN'): Promise<PortalGuide[]> {
  try {
    const res = await fetchJson<Partial<PortalGuidesResponse>>(
      `/api/portal-guides?country=${encodeURIComponent(country)}`
    );
    if (Array.isArray(res.guides) && res.guides.length > 0) return res.guides;
  } catch {
    // Fallback
  }
  return getFallbackPortalGuides(country);
}

export async function decodeNoticeApi(
  noticeText: string,
  file?: File,
  sectionHint?: string,
  password?: string,
  country?: CountryCode,
  assessmentYear?: string
): Promise<NoticeDecodeResponse> {
  try {
    if (file) {
      const form = new FormData();
      form.append('file', file);
      if (password && password.trim()) form.append('password', password.trim());
      if (country) form.append('country', country);
      const res = await fetchJson<NoticeDecodeResponse>('/api/notices/decode', {
        method: 'POST',
        body: form,
      });
      if (res && res.detected_section) return res;
    } else {
      const res = await fetchJson<NoticeDecodeResponse>('/api/notices/decode', {
        method: 'POST',
        body: JSON.stringify({
          country: country || 'IN',
          notice_text: noticeText,
          section_hint: sectionHint,
          assessment_year: assessmentYear,
          password: password?.trim() || undefined,
        }),
      });
      if (res && res.detected_section) return res;
    }
  } catch {
    // Fallback
  }
  const defaultHint = country === 'AU' ? 'ATO_NOA' : country === 'US' ? 'IRS_CP2000' : '143(1)';
  return fallbackDecodeNotice(noticeText || sectionHint || defaultHint, country);
}

export async function askAssistantApi(
  question: string,
  assessmentYear: string,
  country: string,
  userContext?: Record<string, unknown>
): Promise<AssistantAskResponse> {
  try {
    const res = await fetchJson<AssistantAskResponse>(
      '/api/assistant/ask',
      {
        method: 'POST',
        body: JSON.stringify({
          question,
          assessment_year: assessmentYear,
          country,
          include_live_web: true,
          user_context: userContext,
        }),
      },
      12000
    );
    if (res && res.answer_markdown) {
      return {
        ...res,
        citations: Array.isArray(res.citations) ? res.citations : [],
        sources: Array.isArray(res.sources) ? res.sources : [],
        suggested_followups: Array.isArray(res.suggested_followups) ? res.suggested_followups : [],
      };
    }
  } catch {
    // Fallback
  }
  const cc: CountryCode = country === 'AU' ? 'AU' : country === 'US' ? 'US' : 'IN';
  return fallbackAskCopilot(question, assessmentYear, cc);
}

export async function fetchLiveUpdatesApi(
  country?: CountryCode
): Promise<{ updates: TaxLawUpdate[]; live_web_fetched: boolean }> {
  try {
    const url = country
      ? `/api/tax-laws/live-updates?country=${encodeURIComponent(country)}`
      : '/api/tax-laws/live-updates';
    const res = await fetchJson<{ updates?: TaxLawUpdate[]; live_web_fetched?: boolean }>(
      url,
      undefined,
      10000
    );
    if (Array.isArray(res.updates) && res.updates.length > 0) {
      return { updates: res.updates, live_web_fetched: Boolean(res.live_web_fetched) };
    }
  } catch {
    // Fallback
  }
  return { updates: getFallbackLiveUpdates(country), live_web_fetched: false };
}

export async function checkResidencyApi(payload: ResidencyCheckPayload): Promise<ResidencyCheckResponse> {
  try {
    const res = await fetchJson<ResidencyCheckResponse>('/api/residency/check', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    if (res && res.status) return res;
  } catch {
    // Fallback
  }
  return fallbackResidencyCheck(payload);
}
