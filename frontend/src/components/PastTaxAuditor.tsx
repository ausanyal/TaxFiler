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
import type { AuditPayload, AuditResponse, KnowHowDocId } from '../types/tax';
import { auditPastReturnApi, parseDocumentApi } from '../lib/api';
import { FALLBACK_PERSONAS, fallbackAuditPastReturn } from '../lib/fallbacks';
import { formatMoney } from '../lib/format';
import { CurrencyInput } from './CurrencyInput';
import { DocumentKnowHowDrawer } from './DocumentKnowHowDrawer';
import { Eli5Tooltip } from './Eli5Tooltip';

interface PastTaxAuditorProps {
  initialAuditPayload?: AuditPayload;
}

const DEFAULT_BOTCHED_AUDIT: AuditPayload =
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
      claimed_deductions: { sec_80c: 0, sec_80d: 0, sec_80ccd_1b: 0, sec_80ccd_2: 0, sec_80tta: 0 },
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
      claimed_deductions: { sec_80c: 0, sec_80d: 0, sec_80ccd_1b: 0, sec_80ccd_2: 0, sec_80tta: 0 },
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

const AUDIT_SLOTS: {
  key: string;
  knowHowId: KnowHowDocId;
  title: string;
  sub: string;
  pwdHint: string;
}[] = [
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
];

export const PastTaxAuditor: React.FC<PastTaxAuditorProps> = ({ initialAuditPayload }) => {
  const [auditInput, setAuditInput] = useState<AuditPayload>(initialAuditPayload || DEFAULT_BOTCHED_AUDIT);
  const [auditResult, setAuditResult] = useState<AuditResponse>(() =>
    fallbackAuditPastReturn(initialAuditPayload || DEFAULT_BOTCHED_AUDIT)
  );
  const [loading, setLoading] = useState<boolean>(false);
  const [uploadedSlots, setUploadedSlots] = useState<Record<string, string>>({});
  const [lockedSlots, setLockedSlots] = useState<Record<string, boolean>>({});
  const [slotFiles, setSlotFiles] = useState<Record<string, File>>({});
  const [portalPassword, setPortalPassword] = useState<string>('');
  const [hasRealUserUpload, setHasRealUserUpload] = useState<boolean>(false);
  const [realSlotsLoaded, setRealSlotsLoaded] = useState<Record<string, boolean>>({});
  const [showKnowHow, setShowKnowHow] = useState<boolean>(false);
  const [knowHowDoc, setKnowHowDoc] = useState<KnowHowDocId>('form26as');
  const [dragOverSlot, setDragOverSlot] = useState<string | null>(null);
  const fileInputRefs = useRef<Record<string, HTMLInputElement | null>>({});

  useEffect(() => {
    if (initialAuditPayload) {
      setAuditInput(initialAuditPayload);
      setHasRealUserUpload(false);
      setRealSlotsLoaded({});
    }
  }, [initialAuditPayload]);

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
    const parsed = await parseDocumentApi(file, undefined, slotKey, overridePwd ?? portalPassword);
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
        (mapped.capital_gains?.stcg_111a_pre_jul23 || 0) +
        (mapped.capital_gains?.stcg_111a_post_jul23 || 0) +
        (mapped.capital_gains?.ltcg_112a_pre_jul23 || 0) +
        (mapped.capital_gains?.ltcg_112a_post_jul23 || 0) +
        (mapped.capital_gains?.debt_mf_gains || 0);
      const taxesTotal =
        (mapped.taxes_paid?.tds_salary || 0) +
        (mapped.taxes_paid?.tds_other || 0) +
        (mapped.taxes_paid?.tcs || 0) +
        (mapped.taxes_paid?.advance_tax || 0) +
        (mapped.taxes_paid?.self_assessment_tax || 0);
      const otherIncTotal =
        (mapped.other_income?.savings_interest || 0) +
        (mapped.other_income?.fd_interest || 0) +
        (mapped.other_income?.dividends || 0) +
        (mapped.other_income?.other_taxable_income || 0);
      const cleanAy = String(mapped.assessment_year || parsed.assessment_year || '').replace(/^AY\s*/i, '').trim();

      setAuditInput((prev) => {
        const base = wasRealBefore ? prev : createZeroAuditPayload(cleanAy || prev.assessment_year);
        const nextAy = (isItrJson || !wasRealBefore) && cleanAy ? cleanAy : base.assessment_year;

        if (isItrJson) {
          const fi = mapped.filed_itr || {};
          const nextRegime: 'old' | 'new' =
            fi.regime_chosen === 'old' || fi.regime_chosen === 'new'
              ? fi.regime_chosen
              : base.filed_itr.regime_chosen;
          const repSal = fi.reported_gross_salary ?? mapped.salary?.gross_salary ?? base.filed_itr.reported_gross_salary;
          const repOth = fi.reported_other_income ?? (otherIncTotal > 0 ? otherIncTotal : base.filed_itr.reported_other_income);
          const repCg = fi.reported_capital_gains ?? (cgTotal > 0 ? cgTotal : base.filed_itr.reported_capital_gains);
          const repTaxPaid = fi.tax_paid_claimed ?? (taxesTotal > 0 ? taxesTotal : base.filed_itr.tax_paid_claimed);

          const nextFiledItr: AuditPayload['filed_itr'] = {
            itr_form: fi.itr_form || base.filed_itr.itr_form || 'ITR-1',
            regime_chosen: nextRegime,
            reported_gross_salary: repSal,
            reported_other_income: repOth,
            reported_capital_gains: repCg,
            claimed_deductions: {
              ...base.filed_itr.claimed_deductions,
              ...(fi.claimed_deductions || {}),
            },
            tax_paid_claimed: repTaxPaid,
            tax_liability_filed: fi.tax_liability_filed ?? base.filed_itr.tax_liability_filed,
            refund_claimed: fi.refund_claimed ?? base.filed_itr.refund_claimed,
          };

          const nextTruth: AuditPayload['actual_truth_or_ais'] = {
            ...base.actual_truth_or_ais,
            form16_gross_salary:
              !nextRealSlots.ais && !nextRealSlots.form16 && base.actual_truth_or_ais.form16_gross_salary === 0
                ? repSal
                : base.actual_truth_or_ais.form16_gross_salary,
            basic_plus_da:
              !nextRealSlots.ais && !nextRealSlots.form16 && base.actual_truth_or_ais.basic_plus_da === 0
                ? mapped.salary?.basic_plus_da || Math.round(repSal * 0.5)
                : base.actual_truth_or_ais.basic_plus_da,
            form26as_total_tds:
              !nextRealSlots.ais && !nextRealSlots.form26as && !nextRealSlots.form16 && base.actual_truth_or_ais.form26as_total_tds === 0
                ? repTaxPaid
                : base.actual_truth_or_ais.form26as_total_tds,
          };

          return {
            ...base,
            assessment_year: nextAy,
            filed_itr: nextFiledItr,
            actual_truth_or_ais: nextTruth,
          };
        }

        const nextTruth: AuditPayload['actual_truth_or_ais'] = { ...base.actual_truth_or_ais };
        if ((isForm16 || (!nextRealSlots.form16 && isAis)) && (mapped.salary?.gross_salary ?? 0) > 0) {
          nextTruth.form16_gross_salary = mapped.salary?.gross_salary ?? nextTruth.form16_gross_salary;
          nextTruth.basic_plus_da =
            mapped.salary?.basic_plus_da || Math.round(nextTruth.form16_gross_salary * 0.5);
        }
        if ((mapped.salary?.employer_nps_80ccd2 ?? 0) > 0 || (mapped.deductions?.sec_80ccd_2 ?? 0) > 0) {
          nextTruth.employer_nps_80ccd2_eligible = Math.max(
            mapped.salary?.employer_nps_80ccd2 || 0,
            mapped.deductions?.sec_80ccd_2 || 0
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
              : Math.max(nextTruth.form26as_total_tds, taxesTotal);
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
    setAuditInput(DEFAULT_BOTCHED_AUDIT);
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
    setAuditInput({
      ...DEFAULT_BOTCHED_AUDIT,
      filed_itr: {
        itr_form: 'ITR-1',
        regime_chosen: 'old',
        reported_gross_salary: 1850000,
        reported_other_income: 54000,
        reported_capital_gains: 0,
        claimed_deductions: {
          sec_80c: 150000,
          sec_80d: 75000,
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

  return (
    <div className="space-y-6">
      {/* Header Card */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800/60 px-3 py-1 text-xs font-semibold text-amber-800 dark:text-amber-300 mb-3">
              <FileSearch className="w-3.5 h-3.5" />
              <span>Forensic Past Return Auditor · AIS × 26AS × Form 16</span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
              Did you file past taxes accurately —{' '}
              <span className="italic text-emerald-700 dark:text-emerald-400">or leave refund money behind?</span>
            </h1>
            <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">
              Cross-examine any previously filed ITR against your AIS, TRACES Form 26AS, and Form 16. Uncover omitted FD
              interest before CPC sends a notice, catch unclaimed TDS, and verify whether switching regimes unlocks a
              refund.
            </p>
          </div>

          <div className="flex flex-wrap gap-2 shrink-0">
            <button
              type="button"
              onClick={loadBotchedSample}
              className="inline-flex items-center gap-2 rounded-full bg-amber-600 hover:bg-amber-700 text-white px-4 py-2.5 text-xs font-bold shadow-sm transition-colors cursor-pointer"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>1-Click Load Sample Botched Filing (Rohan)</span>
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

        {/* Compact Portal Unlock Password Bar + 4 Multi-Document Drop Slots */}
        <div className="mt-6 pt-5 border-t border-stone-200/80 dark:border-slate-800 space-y-3">
          <div className="flex flex-wrap items-center gap-2.5 rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 px-3.5 py-2.5">
            <KeyRound className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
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
              <span>{showKnowHow ? 'Hide Document Guide' : '? How to get Form 26AS, Form 16, AIS & Past ITR'}</span>
            </button>
          </div>

          {showKnowHow && (
            <DocumentKnowHowDrawer
              activeDoc={knowHowDoc}
              assessmentYear={auditInput.assessment_year}
              onSelectDoc={setKnowHowDoc}
              onClose={() => setShowKnowHow(false)}
            />
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {AUDIT_SLOTS.map((slot) => (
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

      {/* Top Executive Scoreboard: Health Score + Refund Left on Table + Notice Risk */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Health Score */}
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

        {/* Refund Left on Table */}
        <div className="rounded-3xl border border-emerald-300/80 dark:border-emerald-800/70 bg-emerald-50/70 dark:bg-emerald-950/30 p-6 shadow-editorial">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-emerald-800 dark:text-emerald-300">
              Total Refund Left on the Table
            </span>
            <Eli5Tooltip
              term="Recoverable Refund"
              explanation="Exact difference between the TDS reflected in your Form 26AS and your true lowest legal tax liability once missed deductions, optimal regime, and omitted AIS income are reconciled."
            />
          </div>
          <div className="text-3xl font-mono font-bold text-emerald-700 dark:text-emerald-400 mt-2 tabular-nums">
            {formatMoney(auditResult.financial_impact.net_overpaid_or_refundable)}
          </div>
          <div className="text-xs text-stone-600 dark:text-slate-300 mt-1.5">
            Tax Filed: <span className="font-mono">{formatMoney(auditResult.financial_impact.tax_as_filed)}</span> →
            True Optimal ({auditResult.financial_impact.optimal_regime.toUpperCase()}):{' '}
            <span className="font-mono font-semibold">
              {formatMoney(auditResult.financial_impact.correct_optimal_tax)}
            </span>
          </div>
        </div>

        {/* Audit / Notice Risk Meter */}
        <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-wider text-stone-500 dark:text-slate-400">
              CPC Automated Notice Risk
            </span>
            <span className={`text-xs font-bold uppercase px-2.5 py-0.5 rounded-full border ${riskBadge}`}>
              {auditResult.notice_risk} Risk
            </span>
          </div>
          <div className="mt-3 space-y-1.5 text-xs text-stone-600 dark:text-slate-300">
            <div className="flex justify-between">
              <span>Unreported AIS Income:</span>
              <span className="font-mono font-semibold text-amber-700 dark:text-amber-400">
                {formatMoney(auditResult.financial_impact.underreported_income_total)}
              </span>
            </div>
            <div className="flex justify-between">
              <span>Unclaimed 26AS TDS Credit:</span>
              <span className="font-mono font-semibold text-emerald-700 dark:text-emerald-400">
                {formatMoney(auditResult.financial_impact.unclaimed_tds)}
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

      {/* AIS vs Form 26AS vs Form 16 vs Filed ITR Reconciliation Matrix */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">
              AIS × Form 26AS × Form 16 × Filed ITR Reconciliation Table
            </h2>
            <p className="text-xs text-stone-500 dark:text-slate-400">
              Every single mismatch CPC Bengaluru’s automated engine checks under Section 143(1)(a).
            </p>
          </div>
        </div>

        <div className="overflow-x-auto rounded-2xl border border-stone-200 dark:border-slate-800">
          <table className="w-full text-xs sm:text-sm text-left">
            <thead className="bg-[#F4F2EC] dark:bg-slate-950 text-[11px] uppercase tracking-wider text-stone-600 dark:text-slate-400">
              <tr>
                <th className="py-3 px-4">Tax Head / Schedule</th>
                <th className="py-3 px-4 text-right">Filed ITR</th>
                <th className="py-3 px-4 text-right">Form 16</th>
                <th className="py-3 px-4 text-right">AIS / TIS</th>
                <th className="py-3 px-4 text-right">Form 26AS</th>
                <th className="py-3 px-4 text-center">Audit Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-200/80 dark:divide-slate-800 font-mono tabular-nums">
              {auditResult.reconciliation_matrix.map((row, idx) => (
                <tr key={idx}>
                  <td className="py-3 px-4 font-sans font-semibold text-slate-800 dark:text-slate-200">{row.head}</td>
                  <td className="py-3 px-4 text-right">{formatMoney(row.filed)}</td>
                  <td className="py-3 px-4 text-right text-stone-500">
                    {row.form16 !== null ? formatMoney(row.form16) : '—'}
                  </td>
                  <td className="py-3 px-4 text-right text-stone-500">
                    {row.ais !== null ? formatMoney(row.ais) : '—'}
                  </td>
                  <td className="py-3 px-4 text-right text-stone-500">
                    {row.form26as !== null ? formatMoney(row.form26as) : '—'}
                  </td>
                  <td className="py-3 px-4 text-center font-sans">
                    {row.status === 'match' ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 px-2.5 py-0.5 text-[11px] font-semibold">
                        <CheckCircle2 className="w-3 h-3" /> Matched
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

        {/* Detailed Discrepancy Cards */}
        {auditResult.discrepancies.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 pt-2">
            {auditResult.discrepancies.map((d) => (
              <div
                key={d.id}
                className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-4 space-y-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-mono uppercase px-2 py-0.5 rounded-full bg-amber-100 dark:bg-amber-950/70 text-amber-900 dark:text-amber-300 font-semibold">
                    {d.category}
                  </span>
                  <span
                    className={`font-mono text-xs font-bold tabular-nums ${
                      d.tax_impact_inr < 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
                    }`}
                  >
                    {d.tax_impact_inr < 0
                      ? `Saves ${formatMoney(Math.abs(d.tax_impact_inr))}`
                      : `+${formatMoney(d.tax_impact_inr)} tax`}
                  </span>
                </div>
                <div className="text-sm font-bold text-slate-900 dark:text-white">{d.item}</div>
                <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">{d.explanation}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Remediation Guide + Interactive Audit Sandbox */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Statutory Fix Action Plan */}
        <div className="lg:col-span-6 rounded-3xl border border-emerald-300/80 dark:border-emerald-800/70 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-mono uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
              Exact Legal Remediation Path
            </span>
            <span className="rounded-full bg-emerald-600 text-white px-3 py-0.5 text-xs font-mono font-bold">
              Section {auditResult.remediation.recommended_section}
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
          </div>
        </div>

        {/* Editable Numbers to Audit Custom Past Return */}
        <div className="lg:col-span-6 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Customize Past ITR vs AIS Numbers
              </h3>
              <p className="text-xs text-stone-500 dark:text-slate-400">
                Edit any figure below to recalculate your audit health score live.
              </p>
            </div>
            <RefreshCw className={`w-4 h-4 text-emerald-600 ${loading ? 'animate-spin' : ''}`} />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-3.5">
              <label className="block text-xs font-semibold text-stone-600 dark:text-slate-300 mb-1.5">
                Regime Chosen in Past ITR
              </label>
              <select
                value={auditInput.filed_itr.regime_chosen}
                onChange={(e) =>
                  setAuditInput((p) => ({
                    ...p,
                    filed_itr: { ...p.filed_itr, regime_chosen: e.target.value as 'new' | 'old' },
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
              value={auditInput.filed_itr.reported_other_income}
              onChange={(v) =>
                setAuditInput((p) => ({ ...p, filed_itr: { ...p.filed_itr, reported_other_income: v } }))
              }
            />
            <CurrencyInput
              label="Actual FD Interest in AIS"
              value={auditInput.actual_truth_or_ais.ais_fd_interest}
              onChange={(v) =>
                setAuditInput((p) => ({
                  ...p,
                  actual_truth_or_ais: { ...p.actual_truth_or_ais, ais_fd_interest: v },
                }))
              }
            />
            <CurrencyInput
              label="Eligible Employer NPS 80CCD(2)"
              value={auditInput.actual_truth_or_ais.employer_nps_80ccd2_eligible}
              onChange={(v) =>
                setAuditInput((p) => ({
                  ...p,
                  actual_truth_or_ais: { ...p.actual_truth_or_ais, employer_nps_80ccd2_eligible: v },
                }))
              }
            />
            <CurrencyInput
              label="TDS Claimed in Filed ITR"
              value={auditInput.filed_itr.tax_paid_claimed}
              onChange={(v) => setAuditInput((p) => ({ ...p, filed_itr: { ...p.filed_itr, tax_paid_claimed: v } }))}
            />
            <CurrencyInput
              label="Actual Total TDS in Form 26AS"
              value={auditInput.actual_truth_or_ais.form26as_total_tds}
              onChange={(v) =>
                setAuditInput((p) => ({
                  ...p,
                  actual_truth_or_ais: { ...p.actual_truth_or_ais, form26as_total_tds: v },
                }))
              }
            />
          </div>

          <div className="flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-400 font-medium pt-1">
            <AlertOctagon className="w-4 h-4 shrink-0" />
            <span>Every edit above automatically triggers a deterministic AIS vs ITR audit check.</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </div>
        </div>
      </div>
    </div>
  );
};
