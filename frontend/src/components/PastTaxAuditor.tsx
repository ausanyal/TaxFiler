import React, { useEffect, useRef, useState } from 'react';
import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FileCheck,
  FileSearch,
  HelpCircle,
  KeyRound,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import type {
  ActualTruthOrAisInput,
  AuditPayload,
  AuditResponse,
  CountryCode,
  FiledItrInput,
  KnowHowDocId,
} from '../types/tax';
import { auditPastReturnApi, parseDocumentApi } from '../lib/api';
import { FALLBACK_PERSONAS, fallbackAuditPastReturn } from '../lib/fallbacks';
import { formatMoney } from '../lib/format';
import { CurrencyInput } from './CurrencyInput';
import { DocumentKnowHowDrawer } from './DocumentKnowHowDrawer';
import { Eli5Tooltip } from './Eli5Tooltip';

interface PastTaxAuditorProps {
  country?: CountryCode;
  initialAuditPayload?: AuditPayload;
}

const DEFAULT_IN_AUDIT: AuditPayload =
  FALLBACK_PERSONAS.find((p) => p.id === 'rohan')?.audit_input || {
    country: 'IN',
    assessment_year: '2025-26',
    filing_date: '2025-07-24',
    filed_itr: {
      itr_form: 'ITR-1',
      regime_chosen: 'new',
      reported_gross_salary: 1850000,
      reported_other_income: 12000,
      reported_capital_gains: 0,
      claimed_deductions: {
        sec_80c: 0,
        sec_80d_self: 0,
        sec_80d_parents: 0,
        sec_80ccd_1b: 0,
        sec_80ccd_2: 0,
        sec_80tta: 0,
      },
      tax_paid_claimed: 245000,
      tax_liability_filed: 246168,
      refund_claimed: 0,
    },
    actual_truth_or_ais: {
      form16_gross_salary: 1850000,
      basic_plus_da: 960000,
      employer_nps_80ccd2_eligible: 96000,
      eligible_80c: 150000,
      eligible_80d_self: 25000,
      eligible_80d_senior_parents: 50000,
      ais_savings_interest: 12000,
      ais_fd_interest: 42000,
      ais_dividends: 0,
      ais_capital_gains: 0,
      form26as_total_tds: 249200,
    },
  };

const DEFAULT_AU_AUDIT: AuditPayload =
  FALLBACK_PERSONAS.find((p) => p.id === 'au_individual_maya')?.audit_input || {
    country: 'AU',
    financial_year: '2025-26',
    lodged_return: {
      reported_salary: 115000,
      reported_franked_dividend_cash: 3500,
      reported_franking_credits: 0,
      reported_capital_gains_net: 8000,
      claimed_deductions: 1336,
      taxable_income_lodged: 125164,
      payg_withheld_claimed: 28000,
      has_private_hospital_cover: false,
    },
    ato_prefill_and_records: {
      stp_salary: 115000,
      franked_dividend_cash: 3500,
      franking_credits: 1500,
      gross_ltcg_held_12m: 8000,
      eligible_wfh_hours: 400,
      eligible_car_km: 1200,
      eligible_dgr_donations: 500,
      eligible_personal_super: 5000,
      payg_withheld: 28000,
      has_help_debt: true,
    },
  };

const DEFAULT_US_AUDIT: AuditPayload =
  FALLBACK_PERSONAS.find((p) => p.id === 'us_audit_cp2000_dana')?.audit_input || {
    country: 'US',
    tax_year: 2025,
    filed_return: {
      form: 'Form 1040',
      reported_w2_wages: 95000,
      reported_nec_1099: 0,
      reported_interest_dividends: 0,
      standard_deduction: 15750,
      tax_paid_withheld: 13500,
    },
    irs_transcript_and_records: {
      w2_wages: 95000,
      nec_1099_gross: 12400,
      eligible_schedule_c_expenses: 2200,
      interest_1099_int: 1850,
      federal_withheld: 13500,
    },
  };

function getDefaultAuditForCountry(cc: CountryCode): AuditPayload {
  if (cc === 'AU') return DEFAULT_AU_AUDIT;
  if (cc === 'US') return DEFAULT_US_AUDIT;
  return DEFAULT_IN_AUDIT;
}

function createZeroAuditPayload(assessmentYear = '2025-26'): AuditPayload {
  return {
    country: 'IN',
    assessment_year: assessmentYear,
    filed_itr: {
      itr_form: 'ITR-1',
      regime_chosen: 'new',
      reported_gross_salary: 0,
      reported_other_income: 0,
      reported_capital_gains: 0,
      claimed_deductions: {
        sec_80c: 0,
        sec_80d_self: 0,
        sec_80d_parents: 0,
        sec_80ccd_1b: 0,
        sec_80ccd_2: 0,
        sec_80tta: 0,
      },
      tax_paid_claimed: 0,
      tax_liability_filed: 0,
      refund_claimed: 0,
    },
    actual_truth_or_ais: {
      form16_gross_salary: 0,
      basic_plus_da: 0,
      employer_nps_80ccd2_eligible: 0,
      eligible_80c: 0,
      eligible_80d_self: 0,
      eligible_80d_senior_parents: 0,
      ais_savings_interest: 0,
      ais_fd_interest: 0,
      ais_dividends: 0,
      ais_capital_gains: 0,
      form26as_total_tds: 0,
    },
  };
}

const AUDIT_SLOTS_BY_COUNTRY: Record<
  CountryCode,
  { key: string; knowHowId: KnowHowDocId; title: string; sub: string; pwdHint: string }[]
> = {
  AU: [
    {
      key: 'ato_noa',
      knowHowId: 'ato_noa',
      title: '1. ATO Notice of Assessment',
      sub: 'From myGov ATO Inbox',
      pwdHint: 'No password · NOA PDF',
    },
    {
      key: 'ato_prefill',
      knowHowId: 'ato_prefill',
      title: '2. ATO Pre-Fill & STP',
      sub: 'Catches bank interest & franking credits',
      pwdHint: 'myGov ATO Pre-Fill JSON/PDF',
    },
    {
      key: 'ato_bas',
      knowHowId: 'ato_bas',
      title: '3. OSfB BAS / PAYG',
      sub: 'Verifies PAYG instalments & GST',
      pwdHint: 'CSV / PDF from OSfB',
    },
    {
      key: 'past_itr',
      knowHowId: 'ato_prefill',
      title: '4. Lodged Return Summary',
      sub: 'Checks s 290-170 Super & WFH',
      pwdHint: 'Optional if Slots 1–2 loaded',
    },
  ],
  IN: [
    {
      key: 'itr_json',
      knowHowId: 'past_itr',
      title: '1. Past Filed ITR (JSON/PDF)',
      sub: 'From View Filed Returns',
      pwdHint: 'No password · <15-digit-ack>.json',
    },
    {
      key: 'ais',
      knowHowId: 'ais',
      title: '2. AIS / TIS Statement',
      sub: 'Catches forgotten FD/Stock entries',
      pwdHint: 'Password: pan + DDMMYYYY',
    },
    {
      key: 'form26as',
      knowHowId: 'form26as',
      title: '3. Form 26AS (TRACES)',
      sub: 'Verifies 100% of TDS credits',
      pwdHint: 'DOB: DDMMYYYY · SSO via Portal',
    },
    {
      key: 'form16',
      knowHowId: 'form16',
      title: '4. Employer Form 16',
      sub: 'Checks 80CCD(2) & HRA breakup',
      pwdHint: 'HR / Alumni · Optional if 1–3 uploaded',
    },
  ],
  US: [
    {
      key: 'irs_transcript',
      knowHowId: 'irs_transcript',
      title: '1. IRS Wage & Income Transcript',
      sub: 'Via ID.me IRS Online Account',
      pwdHint: 'PDF / JSON Transcript',
    },
    {
      key: 'form_w2',
      knowHowId: 'form_w2',
      title: '2. Form W-2 Statement',
      sub: 'Verifies Box 1, 2 & Box 12 401(k)',
      pwdHint: 'Employer Payroll PDF',
    },
    {
      key: 'form_1099',
      knowHowId: 'form_1099',
      title: '3. 1099-NEC / INT / B',
      sub: 'Matches Schedule C & 1099 boxes',
      pwdHint: 'Client / Bank / Broker PDF',
    },
    {
      key: 'past_itr',
      knowHowId: 'form_1120s',
      title: '4. Filed Form 1040 / CP2000',
      sub: 'Compares Filed vs IRS AUR',
      pwdHint: 'Optional Form 1040 / CP2000 PDF',
    },
  ],
};

export const PastTaxAuditor: React.FC<PastTaxAuditorProps> = ({ country, initialAuditPayload }) => {
  const activeCountry: CountryCode = country || initialAuditPayload?.country || 'IN';
  const [auditInput, setAuditInput] = useState<AuditPayload>(
    () => initialAuditPayload || getDefaultAuditForCountry(activeCountry)
  );
  const [auditResult, setAuditResult] = useState<AuditResponse>(() =>
    fallbackAuditPastReturn(initialAuditPayload || getDefaultAuditForCountry(activeCountry))
  );
  const [loading, setLoading] = useState<boolean>(false);
  const [uploadedSlots, setUploadedSlots] = useState<Record<string, string>>({});
  const [lockedSlots, setLockedSlots] = useState<Record<string, boolean>>({});
  const [slotFiles, setSlotFiles] = useState<Record<string, File>>({});
  const [portalPassword, setPortalPassword] = useState<string>('');
  const [hasRealUserUpload, setHasRealUserUpload] = useState<boolean>(false);
  const [realSlotsLoaded, setRealSlotsLoaded] = useState<Record<string, boolean>>({});
  const [showKnowHow, setShowKnowHow] = useState<boolean>(false);
  const [knowHowDoc, setKnowHowDoc] = useState<KnowHowDocId>(
    activeCountry === 'AU' ? 'ato_prefill' : activeCountry === 'US' ? 'irs_transcript' : 'form26as'
  );
  const [dragOverSlot, setDragOverSlot] = useState<string | null>(null);
  const fileInputRefs = useRef<Record<string, HTMLInputElement | null>>({});

  useEffect(() => {
    if (initialAuditPayload && (!country || initialAuditPayload.country === country)) {
      setAuditInput(initialAuditPayload);
    } else {
      setAuditInput(getDefaultAuditForCountry(activeCountry));
    }
    setUploadedSlots({});
    setLockedSlots({});
    setHasRealUserUpload(false);
    setRealSlotsLoaded({});
    setKnowHowDoc(activeCountry === 'AU' ? 'ato_prefill' : activeCountry === 'US' ? 'irs_transcript' : 'form26as');
  }, [activeCountry, initialAuditPayload]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    auditPastReturnApi(auditInput)
      .then((res) => {
        if (!cancelled) setAuditResult(res);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [auditInput]);

  const handleSlotUpload = async (slotKey: string, file: File, overridePwd?: string) => {
    setSlotFiles((prev) => ({ ...prev, [slotKey]: file }));
    setUploadedSlots((prev) => ({ ...prev, [slotKey]: `Scanning ${file.name}...` }));
    const parsed = await parseDocumentApi(
      file,
      undefined,
      slotKey,
      overridePwd ?? portalPassword,
      undefined,
      activeCountry
    );
    if (parsed.requires_password) {
      setLockedSlots((prev) => ({ ...prev, [slotKey]: true }));
      setUploadedSlots((prev) => ({
        ...prev,
        [slotKey]: 'Locked — enter PAN+DOB password above',
      }));
      return;
    }
    setLockedSlots((prev) => ({ ...prev, [slotKey]: false }));
    setUploadedSlots((prev) => ({
      ...prev,
      [slotKey]: `${file.name} (${Math.round((parsed.overall_confidence || 0.96) * 100)}% conf)`,
    }));

    const mapped = parsed.mapped_tax_payload;
    if (activeCountry !== 'IN') {
      setHasRealUserUpload(true);
      setRealSlotsLoaded((prev) => ({ ...prev, [slotKey]: true }));
      if (mapped && activeCountry === 'AU') {
        setAuditInput((prev) => {
          const prefill = { ...(prev.ato_prefill_and_records ?? {}) };
          if ((mapped.salary?.gross_salary ?? 0) > 0) prefill.stp_salary = mapped.salary?.gross_salary;
          if ((mapped.other_income?.franking_credits ?? 0) > 0) prefill.franking_credits = mapped.other_income?.franking_credits;
          if ((mapped.taxes_paid?.payg_withheld ?? 0) > 0) prefill.payg_withheld = mapped.taxes_paid?.payg_withheld;
          return { ...prev, ato_prefill_and_records: prefill };
        });
      } else if (mapped && activeCountry === 'US') {
        setAuditInput((prev) => {
          const irsRec = { ...(prev.irs_transcript_and_records ?? {}) };
          if ((mapped.salary?.w2_wages ?? mapped.salary?.gross_salary ?? 0) > 0) {
            irsRec.w2_wages = mapped.salary?.w2_wages ?? mapped.salary?.gross_salary;
          }
          if ((mapped.business_profession?.nec_1099_income ?? 0) > 0) {
            irsRec.nec_1099_gross = mapped.business_profession?.nec_1099_income;
          }
          if ((mapped.taxes_paid?.federal_withheld ?? 0) > 0) {
            irsRec.federal_withheld = mapped.taxes_paid?.federal_withheld;
          }
          return { ...prev, irs_transcript_and_records: irsRec };
        });
      }
      return;
    }

    const isItrJson = slotKey === 'itr_json' || parsed.detected_doc_type === 'itr_json';
    const isAis = slotKey === 'ais' || parsed.detected_doc_type === 'ais';
    const is26as = slotKey === 'form26as' || parsed.detected_doc_type === 'form26as';
    const isForm16 = slotKey === 'form16' || parsed.detected_doc_type === 'form16';

    const wasRealBefore = hasRealUserUpload;
    const nextRealSlots: Record<string, boolean> = {
      ...(wasRealBefore ? realSlotsLoaded : {}),
      [slotKey]: true,
    };
    setHasRealUserUpload(true);
    setRealSlotsLoaded(nextRealSlots);

    if (mapped) {
      const cgTotal =
        (mapped.capital_gains?.stcg_111a_pre_jul23 ?? 0) +
        (mapped.capital_gains?.stcg_111a_post_jul23 ?? 0) +
        (mapped.capital_gains?.ltcg_112a_pre_jul23 ?? 0) +
        (mapped.capital_gains?.ltcg_112a_post_jul23 ?? 0) +
        (mapped.capital_gains?.debt_mf_gains ?? 0);
      const taxesTotal =
        (mapped.taxes_paid?.tds_salary ?? 0) +
        (mapped.taxes_paid?.tds_other ?? 0) +
        (mapped.taxes_paid?.tcs ?? 0) +
        (mapped.taxes_paid?.advance_tax ?? 0) +
        (mapped.taxes_paid?.self_assessment_tax ?? 0);
      const otherIncTotal =
        (mapped.other_income?.savings_interest ?? 0) +
        (mapped.other_income?.fd_interest ?? 0) +
        (mapped.other_income?.dividends ?? 0) +
        (mapped.other_income?.other_taxable_income ?? 0);
      const cleanAy = String(mapped.assessment_year || parsed.assessment_year || '').replace(/^AY\s*/i, '').trim();

      setAuditInput((prev) => {
        const base = wasRealBefore ? prev : createZeroAuditPayload(cleanAy || prev.assessment_year || '2025-26');
        const nextAy = (isItrJson || !wasRealBefore) && cleanAy ? cleanAy : base.assessment_year || '2025-26';
        const baseFiled: FiledItrInput = base.filed_itr ?? {};
        const baseTruth: ActualTruthOrAisInput = base.actual_truth_or_ais ?? {};

        if (isItrJson) {
          const fi = mapped.filed_itr ?? {};
          const nextRegime: 'old' | 'new' =
            fi.regime_chosen === 'old' || fi.regime_chosen === 'new'
              ? fi.regime_chosen
              : baseFiled.regime_chosen === 'old'
              ? 'old'
              : 'new';
          const repSal = fi.reported_gross_salary ?? mapped.salary?.gross_salary ?? baseFiled.reported_gross_salary ?? 0;
          const repOth = fi.reported_other_income ?? (otherIncTotal > 0 ? otherIncTotal : baseFiled.reported_other_income ?? 0);
          const repCg = fi.reported_capital_gains ?? (cgTotal > 0 ? cgTotal : baseFiled.reported_capital_gains ?? 0);
          const repTaxPaid = fi.tax_paid_claimed ?? (taxesTotal > 0 ? taxesTotal : baseFiled.tax_paid_claimed ?? 0);

          const nextFiledItr: FiledItrInput = {
            itr_form: fi.itr_form || baseFiled.itr_form || 'ITR-1',
            regime_chosen: nextRegime,
            reported_gross_salary: repSal,
            reported_other_income: repOth,
            reported_capital_gains: repCg,
            claimed_deductions: {
              ...(baseFiled.claimed_deductions ?? {}),
              ...(fi.claimed_deductions ?? {}),
            },
            tax_paid_claimed: repTaxPaid,
            tax_liability_filed: fi.tax_liability_filed ?? baseFiled.tax_liability_filed ?? 0,
            refund_claimed: fi.refund_claimed ?? baseFiled.refund_claimed ?? 0,
          };

          const nextTruth: ActualTruthOrAisInput = {
            ...baseTruth,
            form16_gross_salary:
              !nextRealSlots.ais && !nextRealSlots.form16 && (baseTruth.form16_gross_salary ?? 0) === 0
                ? repSal
                : baseTruth.form16_gross_salary ?? 0,
            basic_plus_da:
              !nextRealSlots.ais && !nextRealSlots.form16 && (baseTruth.basic_plus_da ?? 0) === 0
                ? mapped.salary?.basic_plus_da || Math.round(repSal * 0.5)
                : baseTruth.basic_plus_da ?? 0,
            form26as_total_tds:
              !nextRealSlots.ais && !nextRealSlots.form26as && !nextRealSlots.form16 && (baseTruth.form26as_total_tds ?? 0) === 0
                ? repTaxPaid
                : baseTruth.form26as_total_tds ?? 0,
          };

          return {
            ...base,
            assessment_year: nextAy,
            filed_itr: nextFiledItr,
            actual_truth_or_ais: nextTruth,
          };
        }

        const nextTruth: ActualTruthOrAisInput = { ...baseTruth };
        if ((isForm16 || (!nextRealSlots.form16 && isAis)) && (mapped.salary?.gross_salary ?? 0) > 0) {
          nextTruth.form16_gross_salary = mapped.salary?.gross_salary ?? nextTruth.form16_gross_salary;
          nextTruth.basic_plus_da =
            mapped.salary?.basic_plus_da || Math.round((nextTruth.form16_gross_salary ?? 0) * 0.5);
        }
        if ((mapped.salary?.employer_nps_80ccd2 ?? 0) > 0 || (mapped.deductions?.sec_80ccd_2 ?? 0) > 0) {
          nextTruth.employer_nps_80ccd2_eligible = Math.max(
            mapped.salary?.employer_nps_80ccd2 ?? 0,
            mapped.deductions?.sec_80ccd_2 ?? 0
          );
        }
        if ((mapped.deductions?.sec_80c ?? 0) > 0) {
          nextTruth.eligible_80c = mapped.deductions?.sec_80c ?? nextTruth.eligible_80c;
        }
        if ((mapped.deductions?.sec_80d_self ?? 0) > 0) {
          nextTruth.eligible_80d_self = mapped.deductions?.sec_80d_self ?? nextTruth.eligible_80d_self;
        }
        if ((mapped.deductions?.sec_80d_parents ?? 0) > 0) {
          nextTruth.eligible_80d_senior_parents =
            mapped.deductions?.sec_80d_parents ?? nextTruth.eligible_80d_senior_parents;
        }
        if (isAis || mapped.other_income) {
          if (mapped.other_income?.savings_interest !== undefined) {
            nextTruth.ais_savings_interest = mapped.other_income.savings_interest;
          }
          if (mapped.other_income?.fd_interest !== undefined) {
            nextTruth.ais_fd_interest = mapped.other_income.fd_interest;
          }
          if (mapped.other_income?.dividends !== undefined) {
            nextTruth.ais_dividends = mapped.other_income.dividends;
          }
        }
        if (cgTotal > 0 || isAis) {
          if (cgTotal > 0) nextTruth.ais_capital_gains = cgTotal;
        }
        if (taxesTotal > 0) {
          if (is26as || !nextRealSlots.form26as) {
            nextTruth.form26as_total_tds = is26as
              ? taxesTotal
              : Math.max(nextTruth.form26as_total_tds ?? 0, taxesTotal);
          }
        }

        return {
          ...base,
          assessment_year: nextAy,
          actual_truth_or_ais: nextTruth,
        };
      });
    }
  };

  const loadBotchedSample = () => {
    setHasRealUserUpload(false);
    setRealSlotsLoaded({});
    setLockedSlots({});
    if (activeCountry === 'AU') {
      setAuditInput(DEFAULT_AU_AUDIT);
      setUploadedSlots({
        ato_noa: 'Maya_Lodged_Return_FY2025-26.json (Missed Franking & 50% CGT)',
        ato_prefill: 'Maya_ATO_PreFill_FY2025-26.json (A$1,500 Franking + A$5k Super)',
      });
      return;
    }
    if (activeCountry === 'US') {
      setAuditInput(DEFAULT_US_AUDIT);
      setUploadedSlots({
        irs_transcript: 'Dana_IRS_Transcript_2025.json ($12.4k 1099-NEC + $1.85k 1099-INT)',
        past_itr: 'Dana_CP2000_Notice_2025.pdf (Proposed $4,887 w/ $0 Sch C)',
      });
      return;
    }
    setAuditInput(DEFAULT_IN_AUDIT);
    setUploadedSlots({
      itr_json: 'Rohan_Filed_ITR1_AY2025-26.json (Loaded)',
      ais: 'Rohan_AIS_FY2024-25.json (₹42k FD Mismatch)',
      form26as: 'Rohan_Form26AS_TRACES.pdf (₹4,200 Unclaimed TDS)',
      form16: 'Rohan_Form16_PartAB.pdf (₹96k 80CCD(2) Missed)',
    });
  };

  const loadCleanSample = () => {
    setHasRealUserUpload(false);
    setRealSlotsLoaded({});
    setLockedSlots({});
    if (activeCountry === 'AU') {
      setAuditInput({
        country: 'AU',
        financial_year: '2025-26',
        lodged_return: {
          reported_salary: 115000,
          reported_franked_dividend_cash: 3500,
          reported_franking_credits: 1500,
          reported_capital_gains_net: 4000,
          claimed_deductions: 6836,
          taxable_income_lodged: 117164,
          payg_withheld_claimed: 28000,
          has_private_hospital_cover: false,
        },
        ato_prefill_and_records: DEFAULT_AU_AUDIT.ato_prefill_and_records,
      });
      setUploadedSlots({ ato_prefill: 'Clean_Reconciled_AU_PreFill.json' });
      return;
    }
    if (activeCountry === 'US') {
      setAuditInput({
        country: 'US',
        tax_year: 2025,
        filed_return: {
          form: 'Form 1040',
          reported_w2_wages: 95000,
          reported_nec_1099: 10200,
          reported_interest_dividends: 1850,
          standard_deduction: 15750,
          tax_paid_withheld: 13500,
        },
        irs_transcript_and_records: {
          w2_wages: 95000,
          nec_1099_gross: 10200,
          eligible_schedule_c_expenses: 0,
          interest_1099_int: 1850,
          federal_withheld: 13500,
        },
      });
      setUploadedSlots({ irs_transcript: 'Clean_Reconciled_1040_Transcript.json' });
      return;
    }
    setAuditInput({
      ...DEFAULT_IN_AUDIT,
      filed_itr: {
        itr_form: 'ITR-1',
        regime_chosen: 'old',
        reported_gross_salary: 1850000,
        reported_other_income: 54000,
        reported_capital_gains: 0,
        claimed_deductions: {
          sec_80c: 150000,
          sec_80d_self: 25000,
          sec_80d_parents: 50000,
          sec_80ccd_1b: 50000,
          sec_80ccd_2: 96000,
          sec_80tta: 10000,
        },
        tax_paid_claimed: 249200,
        tax_liability_filed: 183040,
        refund_claimed: 66160,
      },
    });
    setUploadedSlots({
      itr_json: 'Clean_Reconciled_ITR1.json',
      ais: 'AIS_Matched.json',
    });
  };

  const scoreColor =
    auditResult.health_score >= 80
      ? 'text-emerald-600 dark:text-emerald-400 border-emerald-500'
      : auditResult.health_score >= 55
      ? 'text-amber-600 dark:text-amber-400 border-amber-500'
      : 'text-rose-600 dark:text-rose-400 border-rose-500';

  const riskBadge =
    auditResult.notice_risk === 'high'
      ? 'bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300 border-rose-300 dark:border-rose-800'
      : auditResult.notice_risk === 'medium'
      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 border-amber-300 dark:border-amber-800'
      : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800';

  const slots = AUDIT_SLOTS_BY_COUNTRY[activeCountry] || AUDIT_SLOTS_BY_COUNTRY.IN;
  const inFiled: FiledItrInput = auditInput.filed_itr ?? {};
  const inTruth: ActualTruthOrAisInput = auditInput.actual_truth_or_ais ?? {};
  const auLodged = auditInput.lodged_return ?? {};
  const auPrefill = auditInput.ato_prefill_and_records ?? {};
  const usFiled = auditInput.filed_return ?? {};
  const usIrs = auditInput.irs_transcript_and_records ?? {};

  return (
    <div className="space-y-6">
      {/* Header Card */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800/60 px-3 py-1 text-xs font-semibold text-amber-800 dark:text-amber-300 mb-3">
              <FileSearch className="w-3.5 h-3.5" />
              <span>
                {activeCountry === 'AU'
                  ? 'Forensic ATO Past Return Auditor · myTax × STP × ATO Pre-Fill'
                  : activeCountry === 'US'
                  ? 'Forensic IRS Return & CP2000 Auditor · Form 1040 × IRS Transcript'
                  : 'Forensic Past Return Auditor · AIS × 26AS × Form 16'}
              </span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
              Did you file past taxes accurately —{' '}
              <span className="italic text-emerald-700 dark:text-emerald-400">or leave refund money behind?</span>
            </h1>
            <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">
              {activeCountry === 'AU'
                ? 'Cross-examine your lodged ATO return against STP, ASX franking credits, 50% CGT discount (Div 115), and s 290-170 personal super deductions.'
                : activeCountry === 'US'
                ? 'Cross-examine your Form 1040 against IRS Wage & Income Transcripts, Schedule C expenses, 50% SE deduction, and 20% QBI (§ 199A) to rebut CP2000 notices.'
                : 'Cross-examine any previously filed ITR against your AIS, TRACES Form 26AS, and Form 16. Uncover omitted FD interest before CPC sends a notice, catch unclaimed TDS, and verify whether switching regimes unlocks a refund.'}
            </p>
          </div>

          <div className="flex flex-wrap gap-2 shrink-0">
            <button
              type="button"
              onClick={loadBotchedSample}
              className="inline-flex items-center gap-2 rounded-full bg-amber-600 hover:bg-amber-700 text-white px-4 py-2.5 text-xs font-bold shadow-sm transition-colors cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>
                {activeCountry === 'AU'
                  ? 'Load Sample AU Audit (Maya)'
                  : activeCountry === 'US'
                  ? 'Load Sample US CP2000 Audit (Dana)'
                  : '1-Click Load Sample Botched Filing (Rohan)'}
              </span>
            </button>
            <button
              type="button"
              onClick={loadCleanSample}
              className="inline-flex items-center gap-2 rounded-full border border-stone-300 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-800 px-4 py-2.5 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
            >
              <span>Compare Healthy Filing</span>
            </button>
          </div>
        </div>

        {/* Compact Password Bar (IN) + 4 Multi-Document Drop Slots */}
        <div className="mt-6 pt-5 border-t border-stone-200/80 dark:border-slate-800 space-y-3">
          <div className="flex flex-wrap items-center gap-2.5 rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 px-3.5 py-2.5">
            <KeyRound className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
            {activeCountry === 'IN' ? (
              <>
                <span className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                  Portal Password (AIS JSON / PDF / 143(1)):
                </span>
                <input
                  type="text"
                  value={portalPassword}
                  onChange={(e) => setPortalPassword(e.target.value)}
                  placeholder="lowercase PAN + DDMMYYYY (e.g. abcde1234f15081995)"
                  className="flex-1 min-w-[220px] rounded-xl border border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-mono text-slate-900 dark:text-white"
                />
                {Object.keys(lockedSlots).some((k: string) => lockedSlots[k]) && (
                  <button
                    type="button"
                    disabled={!portalPassword.trim()}
                    onClick={() => {
                      Object.keys(lockedSlots).forEach((k: string) => {
                        if (lockedSlots[k] && slotFiles[k]) {
                          handleSlotUpload(k, slotFiles[k], portalPassword);
                        }
                      });
                    }}
                    className="rounded-full bg-emerald-600 hover:bg-emerald-700 text-white px-3.5 py-1.5 text-xs font-bold disabled:opacity-40 cursor-pointer"
                  >
                    Unlock & Rescan
                  </button>
                )}
              </>
            ) : (
              <span className="flex-1 text-xs font-semibold text-slate-800 dark:text-slate-200">
                {activeCountry === 'AU'
                  ? 'Drop ATO Notice of Assessment, STP Summary, ASX Dividend Statement, or BAS CSV below:'
                  : 'Drop IRS Wage & Income Transcript, Form W-2, 1099-NEC, or CP2000 Notice below:'}
              </span>
            )}
            <button
              type="button"
              onClick={() => setShowKnowHow((v) => !v)}
              className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-bold border transition-colors cursor-pointer ${
                showKnowHow
                  ? 'border-emerald-600 bg-emerald-600 text-white'
                  : 'border-emerald-400 dark:border-emerald-700 bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 hover:bg-emerald-100'
              }`}
            >
              <HelpCircle className="w-3.5 h-3.5" />
              <span>{showKnowHow ? 'Hide Document Guide' : `? How to get ${activeCountry} Audit Docs`}</span>
            </button>
          </div>

          {showKnowHow && (
            <DocumentKnowHowDrawer
              country={activeCountry}
              activeDoc={knowHowDoc}
              assessmentYear={String(auditInput.assessment_year || auditInput.financial_year || auditInput.tax_year || '2025-26')}
              onSelectDoc={setKnowHowDoc}
              onClose={() => setShowKnowHow(false)}
            />
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {slots.map((slot) => (
              <div
                key={slot.key}
                role="button"
                tabIndex={0}
                onClick={() => fileInputRefs.current[slot.key]?.click()}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    fileInputRefs.current[slot.key]?.click();
                  }
                }}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOverSlot(slot.key);
                }}
                onDragLeave={() => setDragOverSlot((prev) => (prev === slot.key ? null : prev))}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOverSlot(null);
                  const f = e.dataTransfer.files?.[0];
                  if (f) handleSlotUpload(slot.key, f);
                }}
                className={`rounded-2xl border border-dashed p-3.5 transition-colors cursor-pointer flex flex-col justify-between ${
                  dragOverSlot === slot.key
                    ? 'border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/40'
                    : 'border-stone-300 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950/50 hover:border-emerald-500'
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-1.5">
                    <div className="text-xs font-bold text-slate-800 dark:text-slate-100">{slot.title}</div>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setKnowHowDoc(slot.knowHowId);
                        setShowKnowHow(true);
                      }}
                      className="inline-flex items-center gap-0.5 rounded-full border border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/60 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:text-emerald-300 hover:bg-emerald-100 shrink-0 cursor-pointer"
                    >
                      <span>? How to get</span>
                    </button>
                  </div>
                  <div className="text-[11px] text-stone-500 dark:text-slate-400 mt-0.5">{slot.sub}</div>
                  <div className="text-[10px] font-mono text-stone-400 dark:text-slate-500 mt-1">{slot.pwdHint}</div>
                </div>
                <div className="flex items-center justify-between gap-2 mt-2.5">
                  {uploadedSlots[slot.key] ? (
                    <div
                      className={`inline-flex items-center gap-1 text-[11px] font-mono truncate ${
                        lockedSlots[slot.key]
                          ? 'text-amber-700 dark:text-amber-400 font-semibold'
                          : 'text-emerald-700 dark:text-emerald-400'
                      }`}
                    >
                      {lockedSlots[slot.key] ? (
                        <KeyRound className="w-3.5 h-3.5 shrink-0" />
                      ) : (
                        <FileCheck className="w-3.5 h-3.5 shrink-0" />
                      )}
                      <span className="truncate">{uploadedSlots[slot.key]}</span>
                    </div>
                  ) : (
                    <div className="text-[11px] font-medium text-stone-400">Click or Drop File →</div>
                  )}
                  <span className="w-7 h-7 rounded-lg bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200/80 dark:border-emerald-800/60 flex items-center justify-center shrink-0">
                    <UploadCloud className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                  </span>
                </div>
                <input
                  ref={(el) => {
                    fileInputRefs.current[slot.key] = el;
                  }}
                  id={`audit-slot-upload-${slot.key}`}
                  type="file"
                  accept=".json,.pdf,.txt,.csv"
                  className="hidden"
                  onClick={(e) => e.stopPropagation()}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.currentTarget.value = '';
                    if (f) handleSlotUpload(slot.key, f);
                  }}
                />
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Top Executive Scoreboard */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial flex items-center gap-5">
          <div
            className={`w-20 h-20 rounded-full border-4 flex flex-col items-center justify-center shrink-0 font-mono ${scoreColor}`}
          >
            <span className="text-2xl font-bold tabular-nums">{auditResult.health_score}</span>
            <span className="text-[10px] uppercase">/ 100</span>
          </div>
          <div>
            <div className="text-xs font-mono uppercase tracking-wider text-stone-500 dark:text-slate-400">
              Filing Health Score ({auditResult.assessment_year})
            </div>
            <div className="text-base font-bold text-slate-900 dark:text-white mt-0.5 capitalize">
              {auditResult.status.replace('_', ' ')}
            </div>
            <p className="text-xs text-stone-500 dark:text-slate-400 mt-1">
              {loading ? 'Recomputing audit math...' : `${auditResult.discrepancies.length} issue(s) flagged`}
            </p>
          </div>
        </div>

        <div className="rounded-3xl border border-emerald-300/80 dark:border-emerald-800/70 bg-emerald-50/70 dark:bg-emerald-950/30 p-6 shadow-editorial">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-emerald-800 dark:text-emerald-300">
              {activeCountry === 'US' ? 'Net Overpaid / Tax Savings' : 'Total Refund Left on the Table'}
            </span>
            <Eli5Tooltip
              term="Recoverable Refund"
              explanation="Difference between taxes paid/claimed and your true lowest legal tax liability once missed deductions, optimal regime, and omitted records are reconciled."
            />
          </div>
          <div className="text-3xl font-mono font-bold text-emerald-700 dark:text-emerald-400 mt-2 tabular-nums">
            {formatMoney(auditResult.financial_impact.net_overpaid_or_refundable, activeCountry)}
          </div>
          <div className="text-xs text-stone-600 dark:text-slate-300 mt-1.5">
            Tax Filed:{' '}
            <span className="font-mono">{formatMoney(auditResult.financial_impact.tax_as_filed, activeCountry)}</span> →
            True Optimal ({auditResult.financial_impact.optimal_regime.toUpperCase()}):{' '}
            <span className="font-mono font-semibold">
              {formatMoney(auditResult.financial_impact.correct_optimal_tax, activeCountry)}
            </span>
          </div>
        </div>

        <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-stone-500 dark:text-slate-400">
              {activeCountry === 'AU'
                ? 'ATO Pre-Fill Notice Risk'
                : activeCountry === 'US'
                ? 'IRS AUR / CP2000 Risk'
                : 'CPC Automated Notice Risk'}
            </span>
            <span className={`text-xs font-bold uppercase px-2.5 py-0.5 rounded-full border ${riskBadge}`}>
              {auditResult.notice_risk} Risk
            </span>
          </div>
          <div className="mt-3 space-y-1.5 text-xs text-stone-600 dark:text-slate-300">
            <div className="flex justify-between">
              <span>Unreported Records Income:</span>
              <span className="font-mono font-semibold text-amber-700 dark:text-amber-400">
                {formatMoney(auditResult.financial_impact.underreported_income_total, activeCountry)}
              </span>
            </div>
            <div className="flex justify-between">
              <span>
                {activeCountry === 'AU'
                  ? 'Unclaimed PAYG / Credits:'
                  : activeCountry === 'US'
                  ? 'Unclaimed Withholding:'
                  : 'Unclaimed 26AS TDS Credit:'}
              </span>
              <span className="font-mono font-semibold text-emerald-700 dark:text-emerald-400">
                {formatMoney(auditResult.financial_impact.unclaimed_tds, activeCountry)}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Summary Banner */}
      <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#F4F2EC] dark:bg-slate-900 p-4 flex items-start gap-3">
        <ShieldAlert className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
        <p className="text-sm font-medium text-slate-800 dark:text-slate-200">{auditResult.summary}</p>
      </div>

      {/* Reconciliation Matrix */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              {activeCountry === 'AU'
                ? 'ATO Pre-Fill × STP × Lodged Return Reconciliation Table'
                : activeCountry === 'US'
                ? 'IRS Transcript × W-2 / 1099 × Filed 1040 Reconciliation Table'
                : 'AIS × Form 26AS × Form 16 × Filed ITR Reconciliation Table'}
            </h2>
            <p className="text-xs text-stone-500 dark:text-slate-400">
              {activeCountry === 'AU'
                ? 'Line-by-line comparison against ATO STP, Div 207 Franking Credits, and Div 115 CGT rules.'
                : activeCountry === 'US'
                ? 'Line-by-line comparison against IRS Automated Underreporter (CP2000) transcript figures.'
                : 'Every single mismatch CPC Bengaluru’s automated engine checks under Section 143(1)(a).'}
            </p>
          </div>
        </div>

        <div className="overflow-x-auto rounded-2xl border border-stone-200 dark:border-slate-800">
          <table className="w-full text-xs sm:text-sm text-left">
            <thead className="bg-[#F4F2EC] dark:bg-slate-950 text-[11px] uppercase tracking-wider text-stone-600 dark:text-slate-400">
              <tr>
                <th className="py-3 px-4">Tax Head / Schedule</th>
                <th className="py-3 px-4 text-right">
                  {activeCountry === 'AU' ? 'Lodged Return' : activeCountry === 'US' ? 'Filed 1040' : 'Filed ITR'}
                </th>
                <th className="py-3 px-4 text-right">
                  {activeCountry === 'AU' ? 'STP / Records' : activeCountry === 'US' ? 'W-2 / Sch C' : 'Form 16'}
                </th>
                <th className="py-3 px-4 text-right">
                  {activeCountry === 'AU' ? 'ATO Pre-Fill' : activeCountry === 'US' ? 'IRS Transcript' : 'AIS / TIS'}
                </th>
                <th className="py-3 px-4 text-right">
                  {activeCountry === 'AU' ? 'PAYG / Credits' : activeCountry === 'US' ? 'Withheld' : 'Form 26AS'}
                </th>
                <th className="py-3 px-4 text-center">Audit Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-200/80 dark:divide-slate-800 font-mono tabular-nums">
              {auditResult.reconciliation_matrix.map((row, idx) => (
                <tr key={idx}>
                  <td className="py-3 px-4 font-sans font-semibold text-slate-800 dark:text-slate-200">{row.head}</td>
                  <td className="py-3 px-4 text-right">{formatMoney(row.filed, activeCountry)}</td>
                  <td className="py-3 px-4 text-right text-stone-500">
                    {row.form16 !== null ? formatMoney(row.form16, activeCountry) : '—'}
                  </td>
                  <td className="py-3 px-4 text-right text-stone-500">
                    {row.ais !== null ? formatMoney(row.ais, activeCountry) : '—'}
                  </td>
                  <td className="py-3 px-4 text-right text-stone-500">
                    {row.form26as !== null ? formatMoney(row.form26as, activeCountry) : '—'}
                  </td>
                  <td className="py-3 px-4 text-center font-sans">
                    {row.status === 'match' || row.status === 'matched' || row.status === 'optimal' ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 px-2.5 py-0.5 text-[11px] font-semibold">
                        <CheckCircle2 className="w-3 h-3" /> {row.status === 'optimal' ? 'Optimal' : 'Matched'}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-300 px-2.5 py-0.5 text-[11px] font-semibold uppercase">
                        <AlertTriangle className="w-3 h-3" /> {row.status}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Detailed Discrepancy Cards with Cited Input Figures & Statutory Rules */}
        {auditResult.discrepancies.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 pt-2">
            {auditResult.discrepancies.map((d) => {
              const actualVal = d.ais_or_26as_amount ?? d.actual_amount ?? 0;
              return (
                <div
                  key={d.id}
                  className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-4 space-y-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded-full bg-amber-100 dark:bg-amber-950/70 text-amber-900 dark:text-amber-300 font-semibold">
                        {d.category}
                      </span>
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 font-semibold">
                        {d.section || d.source_ref || 'Statutory Rule'}
                      </span>
                    </div>
                    <span
                      className={`font-mono text-xs font-bold tabular-nums ${
                        d.tax_impact_inr < 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
                      }`}
                    >
                      {d.tax_impact_inr < 0
                        ? `Saves ${formatMoney(Math.abs(d.tax_impact_inr), activeCountry)}`
                        : `+${formatMoney(d.tax_impact_inr, activeCountry)} tax`}
                    </span>
                  </div>
                  <div className="text-sm font-bold text-slate-900 dark:text-white">{d.item}</div>
                  <div className="grid grid-cols-3 gap-2 rounded-xl border border-stone-200/80 dark:border-slate-800 bg-white dark:bg-slate-900 px-3 py-2 text-[11px] font-mono tabular-nums">
                    <div>
                      <div className="text-stone-400 uppercase text-[10px]">Filed</div>
                      <div className="font-bold text-slate-800 dark:text-slate-200">
                        {formatMoney(d.filed_amount, activeCountry)}
                      </div>
                    </div>
                    <div>
                      <div className="text-stone-400 uppercase text-[10px]">Actual / Records</div>
                      <div className="font-bold text-emerald-700 dark:text-emerald-400">
                        {formatMoney(actualVal, activeCountry)}
                      </div>
                    </div>
                    <div>
                      <div className="text-stone-400 uppercase text-[10px]">Difference</div>
                      <div className="font-bold text-amber-700 dark:text-amber-400">
                        {formatMoney(d.difference, activeCountry)}
                      </div>
                    </div>
                  </div>
                  <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">{d.explanation}</p>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Remediation Guide + Interactive Audit Sandbox */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-6 rounded-3xl border border-emerald-300/80 dark:border-emerald-800/70 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-mono uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
              Exact Legal Remediation Path
            </span>
            <span className="rounded-full bg-emerald-600 text-white px-3 py-0.5 text-xs font-mono font-bold">
              {auditResult.remediation.recommended_section.startsWith('IRC') ||
              auditResult.remediation.recommended_section.startsWith('s ')
                ? auditResult.remediation.recommended_section
                : `Section ${auditResult.remediation.recommended_section}`}
            </span>
          </div>
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">{auditResult.remediation.form_type}</h3>
          <div className="text-xs text-stone-600 dark:text-slate-300">
            <strong>Statutory Window:</strong> {auditResult.remediation.deadline}
          </div>

          <div className="space-y-2.5 pt-2">
            {auditResult.remediation.steps.map((stepText, idx) => (
              <div key={idx} className="flex items-start gap-3 rounded-xl bg-[#FAF9F6] dark:bg-slate-950/60 p-3">
                <span className="w-5 h-5 rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 text-xs font-mono font-bold flex items-center justify-center shrink-0">
                  {idx + 1}
                </span>
                <span className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed">{stepText}</span>
              </div>
            ))}
          </div>

          <div className="rounded-2xl border border-stone-200 dark:border-slate-800 p-3.5 text-xs text-stone-600 dark:text-slate-400 space-y-1">
            {activeCountry === 'AU' ? (
              <>
                <div className="font-semibold text-slate-800 dark:text-slate-200">
                  Quick Cheat-Sheet: s 170 ATO Online Amendment Rules
                </div>
                <p>
                  • <strong>2-Year Window (Individuals & SBEs):</strong> Amend online in myGov within 2 years from your
                  Notice of Assessment issue date to claim missed Div 207 franking credits, Div 115 50% CGT discount, or
                  s 290-170 personal super deductions.
                </p>
                <p>
                  • <strong>4-Year Window:</strong> Applies to complex affairs, trusts, and certain companies.
                </p>
              </>
            ) : activeCountry === 'US' ? (
              <>
                <div className="font-semibold text-slate-800 dark:text-slate-200">
                  Quick Cheat-Sheet: CP2000 Response vs Form 1040-X
                </div>
                <p>
                  • <strong>CP2000 Response (IRC § 6213):</strong> NEVER file Form 1040-X for a CP2000 notice — submit
                  the CP2000 Response Form with Schedule C, Schedule SE & Form 8995 (20% QBI) within 30 days.
                </p>
                <p>
                  • <strong>Form 1040-X Amended Return:</strong> Use within 3 years of original filing when you discover
                  missed credits or deductions on your own.
                </p>
              </>
            ) : (
              <>
                <div className="font-semibold text-slate-800 dark:text-slate-200">
                  Quick Cheat-Sheet: 139(5) vs 154 vs 139(8A) ITR-U
                </div>
                <p>
                  • <strong>Sec 139(5) Revised Return:</strong> Best when switching regimes, adding omitted AIS income, or
                  claiming missed deductions before Dec 31 of the Assessment Year (allows full refunds!).
                </p>
                <p>
                  • <strong>Sec 154 Rectification:</strong> Best when your ITR was right, and CPC ignored a 26AS TDS entry.
                </p>
                <p>
                  • <strong>Sec 139(8A) ITR-U Updated Return:</strong> Available up to 48 months later to voluntarily pay
                  omitted tax (+25% / 50% additional tax), preventing Sec 148 penalty notices.
                </p>
              </>
            )}
          </div>
        </div>

        {/* Country-Aware Editable Sandbox */}
        <div className="lg:col-span-6 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {activeCountry === 'AU'
                  ? 'Customize Lodged Return vs ATO Pre-Fill'
                  : activeCountry === 'US'
                  ? 'Customize Filed 1040 vs IRS Transcript'
                  : 'Customize Past ITR vs AIS Numbers'}
              </h3>
              <p className="text-xs text-stone-500 dark:text-slate-400">
                Edit any figure below to recalculate your audit health score live.
              </p>
            </div>
            <RefreshCw className={`w-4 h-4 text-emerald-600 ${loading ? 'animate-spin' : ''}`} />
          </div>

          {activeCountry === 'AU' ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <CurrencyInput
                label="Franking Credits Claimed (Lodged)"
                country={activeCountry}
                value={Number(auLodged.reported_franking_credits ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    lodged_return: { ...(p.lodged_return ?? {}), reported_franking_credits: v },
                  }))
                }
              />
              <CurrencyInput
                label="Actual Franking Credits (ATO Pre-Fill)"
                country={activeCountry}
                value={Number(auPrefill.franking_credits ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    ato_prefill_and_records: { ...(p.ato_prefill_and_records ?? {}), franking_credits: v },
                  }))
                }
              />
              <CurrencyInput
                label="Capital Gains Reported (Lodged)"
                country={activeCountry}
                value={Number(auLodged.reported_capital_gains_net ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    lodged_return: { ...(p.lodged_return ?? {}), reported_capital_gains_net: v },
                  }))
                }
              />
              <CurrencyInput
                label="Eligible Personal Super (s 290-170)"
                country={activeCountry}
                value={Number(auPrefill.eligible_personal_super ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    ato_prefill_and_records: { ...(p.ato_prefill_and_records ?? {}), eligible_personal_super: v },
                  }))
                }
              />
              <CurrencyInput
                label="PAYG Withheld Claimed"
                country={activeCountry}
                value={Number(auLodged.payg_withheld_claimed ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    lodged_return: { ...(p.lodged_return ?? {}), payg_withheld_claimed: v },
                  }))
                }
              />
              <CurrencyInput
                label="Actual PAYG Withheld (STP)"
                country={activeCountry}
                value={Number(auPrefill.payg_withheld ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    ato_prefill_and_records: { ...(p.ato_prefill_and_records ?? {}), payg_withheld: v },
                  }))
                }
              />
            </div>
          ) : activeCountry === 'US' ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <CurrencyInput
                label="1099-NEC Reported on Filed 1040"
                country={activeCountry}
                value={Number(usFiled.reported_nec_1099 ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    filed_return: { ...(p.filed_return ?? {}), reported_nec_1099: v },
                  }))
                }
              />
              <CurrencyInput
                label="Gross 1099-NEC (IRS Transcript)"
                country={activeCountry}
                value={Number(usIrs.nec_1099_gross ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    irs_transcript_and_records: { ...(p.irs_transcript_and_records ?? {}), nec_1099_gross: v },
                  }))
                }
              />
              <CurrencyInput
                label="Eligible Schedule C Expenses"
                country={activeCountry}
                value={Number(usIrs.eligible_schedule_c_expenses ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    irs_transcript_and_records: { ...(p.irs_transcript_and_records ?? {}), eligible_schedule_c_expenses: v },
                  }))
                }
              />
              <CurrencyInput
                label="1099-INT Interest (IRS Transcript)"
                country={activeCountry}
                value={Number(usIrs.interest_1099_int ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    irs_transcript_and_records: { ...(p.irs_transcript_and_records ?? {}), interest_1099_int: v },
                  }))
                }
              />
              <CurrencyInput
                label="Federal Withheld Claimed"
                country={activeCountry}
                value={Number(usFiled.tax_paid_withheld ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    filed_return: { ...(p.filed_return ?? {}), tax_paid_withheld: v },
                  }))
                }
              />
              <CurrencyInput
                label="Actual Federal Withheld (IRS)"
                country={activeCountry}
                value={Number(usIrs.federal_withheld ?? 0)}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    irs_transcript_and_records: { ...(p.irs_transcript_and_records ?? {}), federal_withheld: v },
                  }))
                }
              />
            </div>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-3.5">
                <label className="block text-xs font-semibold text-stone-600 dark:text-slate-300 mb-1.5">
                  Regime Chosen in Past ITR
                </label>
                <select
                  value={inFiled.regime_chosen || 'new'}
                  onChange={(e) =>
                    setAuditInput((p) => ({
                      ...p,
                      filed_itr: { ...(p.filed_itr ?? {}), regime_chosen: e.target.value as 'new' | 'old' },
                    }))
                  }
                  className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm font-semibold"
                >
                  <option value="new">Filed under New Regime</option>
                  <option value="old">Filed under Old Regime</option>
                </select>
              </div>
              <CurrencyInput
                label="Other Income Reported in ITR"
                country={activeCountry}
                value={inFiled.reported_other_income ?? 0}
                onChange={(v) =>
                  setAuditInput((p) => ({ ...p, filed_itr: { ...(p.filed_itr ?? {}), reported_other_income: v } }))
                }
              />
              <CurrencyInput
                label="Actual FD Interest in AIS"
                country={activeCountry}
                value={inTruth.ais_fd_interest ?? 0}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    actual_truth_or_ais: { ...(p.actual_truth_or_ais ?? {}), ais_fd_interest: v },
                  }))
                }
              />
              <CurrencyInput
                label="Eligible Employer NPS 80CCD(2)"
                country={activeCountry}
                value={inTruth.employer_nps_80ccd2_eligible ?? 0}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    actual_truth_or_ais: { ...(p.actual_truth_or_ais ?? {}), employer_nps_80ccd2_eligible: v },
                  }))
                }
              />
              <CurrencyInput
                label="TDS Claimed in Filed ITR"
                country={activeCountry}
                value={inFiled.tax_paid_claimed ?? 0}
                onChange={(v) =>
                  setAuditInput((p) => ({ ...p, filed_itr: { ...(p.filed_itr ?? {}), tax_paid_claimed: v } }))
                }
              />
              <CurrencyInput
                label="Actual Total TDS in Form 26AS"
                country={activeCountry}
                value={inTruth.form26as_total_tds ?? 0}
                onChange={(v) =>
                  setAuditInput((p) => ({
                    ...p,
                    actual_truth_or_ais: { ...(p.actual_truth_or_ais ?? {}), form26as_total_tds: v },
                  }))
                }
              />
            </div>
          )}

          <div className="flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-400 font-medium pt-1">
            <AlertOctagon className="w-4 h-4 shrink-0" />
            <span>Every edit above automatically triggers a deterministic {activeCountry} audit check.</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </div>
        </div>
      </div>
    </div>
  );
};
