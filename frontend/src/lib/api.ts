import type {
  AssistantAskResponse,
  AuditPayload,
  AuditResponse,
  CalculateResponse,
  DemoPersona,
  DocumentParseResponse,
  NoticeDecodeResponse,
  OptimizeResponse,
  PortalGuide,
  ResidencyCheckPayload,
  ResidencyCheckResponse,
  TaxLawUpdate,
  TaxPayload,
  WhatIfSliders,
} from '../types/tax';
import {
  FALLBACK_LIVE_UPDATES,
  FALLBACK_PERSONAS,
  FALLBACK_PORTAL_GUIDES,
  fallbackAskCopilot,
  fallbackAuditPastReturn,
  fallbackCalculateTaxes,
  fallbackDecodeNotice,
  fallbackOptimizeTaxes,
  fallbackParseDocument,
  fallbackResidencyCheck,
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

export async function fetchPersonas(): Promise<DemoPersona[]> {
  try {
    const data = await fetchJson<{ personas?: DemoPersona[] }>('/api/personas');
    if (Array.isArray(data.personas) && data.personas.length > 0) {
      return data.personas;
    }
  } catch {
    // Graceful fallback
  }
  return FALLBACK_PERSONAS;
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
  chosenRegime: 'new' | 'old',
  calc: CalculateResponse
): Promise<{ filename: string; itr_json: Record<string, unknown>; upload_checklist: string[] }> {
  try {
    const res = await fetchJson<{
      filename?: string;
      itr_json?: Record<string, unknown>;
      upload_checklist?: string[];
    }>('/api/itr/export-json', {
      method: 'POST',
      body: JSON.stringify({ ...payload, chosen_regime: chosenRegime }),
    });
    if (res && res.itr_json) {
      return {
        filename: res.filename || `${calc.itr_form.recommended}_${payload.assessment_year}_${payload.taxpayer_profile.pan || 'TAXFILER'}.json`,
        itr_json: res.itr_json,
        upload_checklist: res.upload_checklist || [],
      };
    }
  } catch {
    // Fallback structured portal-compatible JSON
  }
  const selected = chosenRegime === 'new' ? calc.new_regime : calc.old_regime;
  return {
    filename: `${calc.itr_form.recommended}_AY_${payload.assessment_year}_${payload.taxpayer_profile.pan || 'PAN'}.json`,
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
            AssesseeName: { SurNameOrOrgName: payload.taxpayer_profile.name || 'Taxpayer' },
            PAN: payload.taxpayer_profile.pan || 'ABCDE1234F',
            Status: 'I',
          },
          FilingStatus: {
            ReturnFileSec: 11,
            OptOutNewTaxRegime: chosenRegime === 'old' ? 'Y' : 'N',
            ResidentialStatus: payload.taxpayer_profile.residential_status,
          },
          IncomeDeductions: {
            GrossSalary: payload.salary.gross_salary,
            StandardDeduction: selected.standard_deduction,
            IncomeFromHP: payload.house_property.gross_rent_received - payload.house_property.home_loan_interest,
            IncomeOthSrc:
              payload.other_income.savings_interest +
              payload.other_income.fd_interest +
              payload.other_income.dividends,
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
              TDS: payload.taxes_paid.tds_salary + payload.taxes_paid.tds_other,
              TCS: payload.taxes_paid.tcs,
              AdvanceTax: payload.taxes_paid.advance_tax,
              SelfAssessmentTax: payload.taxes_paid.self_assessment_tax,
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
  panHint?: string
): Promise<DocumentParseResponse> {
  try {
    if (file) {
      const form = new FormData();
      form.append('file', file);
      if (docTypeHint) form.append('doc_type_hint', docTypeHint);
      if (password && password.trim()) form.append('password', password.trim());
      if (panHint && panHint.trim()) form.append('pan_hint', panHint.trim());
      const res = await fetchJson<DocumentParseResponse>('/api/documents/parse', {
        method: 'POST',
        body: form,
      });
      if (res && (res.requires_password || Array.isArray(res.extracted_fields))) return res;
    } else if (rawText) {
      let parsedJson: Record<string, unknown> | undefined;
      try {
        const trimmed = rawText.trim();
        if (trimmed.startsWith('{')) parsedJson = JSON.parse(trimmed);
      } catch {
        parsedJson = undefined;
      }
      const res = await fetchJson<DocumentParseResponse>('/api/documents/parse', {
        method: 'POST',
        body: JSON.stringify({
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
  return fallbackParseDocument(file?.name || docTypeHint || 'form16', rawText || '', password || '');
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

export async function fetchPortalGuidesApi(): Promise<PortalGuide[]> {
  try {
    const res = await fetchJson<{ guides?: PortalGuide[] }>('/api/portal-guides');
    if (Array.isArray(res.guides) && res.guides.length > 0) return res.guides;
  } catch {
    // Fallback
  }
  return FALLBACK_PORTAL_GUIDES;
}

export async function decodeNoticeApi(
  noticeText: string,
  file?: File,
  sectionHint?: string,
  password?: string
): Promise<NoticeDecodeResponse> {
  try {
    if (file) {
      const form = new FormData();
      form.append('file', file);
      if (password && password.trim()) form.append('password', password.trim());
      const res = await fetchJson<NoticeDecodeResponse>('/api/notices/decode', {
        method: 'POST',
        body: form,
      });
      if (res && res.detected_section) return res;
    } else {
      const res = await fetchJson<NoticeDecodeResponse>('/api/notices/decode', {
        method: 'POST',
        body: JSON.stringify({
          notice_text: noticeText,
          section_hint: sectionHint,
          password: password?.trim() || undefined,
        }),
      });
      if (res && res.detected_section) return res;
    }
  } catch {
    // Fallback
  }
  return fallbackDecodeNotice(noticeText || sectionHint || '143(1)');
}

export async function askAssistantApi(
  question: string,
  assessmentYear: string,
  country: string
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
  return fallbackAskCopilot(question, assessmentYear);
}

export async function fetchLiveUpdatesApi(): Promise<{ updates: TaxLawUpdate[]; live_web_fetched: boolean }> {
  try {
    const res = await fetchJson<{ updates?: TaxLawUpdate[]; live_web_fetched?: boolean }>(
      '/api/tax-laws/live-updates',
      undefined,
      10000
    );
    if (Array.isArray(res.updates) && res.updates.length > 0) {
      return { updates: res.updates, live_web_fetched: Boolean(res.live_web_fetched) };
    }
  } catch {
    // Fallback
  }
  return { updates: FALLBACK_LIVE_UPDATES, live_web_fetched: false };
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
