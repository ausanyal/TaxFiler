import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Award,
  Briefcase,
  Building2,
  Car,
  CheckCircle2,
  Coins,
  Download,
  FileCheck2,
  FileSpreadsheet,
  Globe2,
  GraduationCap,
  HeartPulse,
  Home,
  KeyRound,
  Landmark,
  Layers,
  Printer,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  UploadCloud,
} from 'lucide-react';
import type {
  AssessmentYear,
  CalculateResponse,
  DocumentParseResponse,
  ExtractedField,
  KnowHowDocId,
  NavTab,
  SlabItem,
  TaxPayload,
} from '../types/tax';
import { exportItrJsonApi, parseDocumentApi } from '../lib/api';
import { CII_TABLE, formatMoney } from '../lib/format';
import { CurrencyInput } from './CurrencyInput';
import { DocumentKnowHowDrawer } from './DocumentKnowHowDrawer';
import { Eli5Tooltip } from './Eli5Tooltip';

interface GuidedWizardProps {
  payload: TaxPayload;
  onChangePayload: (updater: (prev: TaxPayload) => TaxPayload) => void;
  calculation: CalculateResponse;
  isCalculating: boolean;
  selectedSituations: string[];
  onToggleSituation: (id: string) => void;
  onNavigateTab: (tab: NavTab) => void;
}

const LIFE_SITUATIONS = [
  {
    id: 'salary',
    title: 'Salaried Job (Form 16)',
    subtitle: 'Monthly paycheck, HRA, Standard Deduction & EPF',
    icon: Briefcase,
  },
  {
    id: 'interest',
    title: 'Savings & Bank FD Interest',
    subtitle: 'Interest reported in AIS + 80TTA/80TTB shield',
    icon: Landmark,
  },
  {
    id: 'rent',
    title: 'Paying House Rent (HRA / 80GG)',
    subtitle: 'Monthly rent to landlord or parents (can be claimed WITH a Home Loan!)',
    icon: KeyRound,
  },
  {
    id: 'homeloan',
    title: 'Home Loan / Property (Sec 24b & 80C)',
    subtitle: 'Self-occupied or Let-Out flat EMI & pre-construction interest',
    icon: Home,
  },
  {
    id: 'loans',
    title: 'Education, Car / EV, or Personal Loans',
    subtitle: 'Uncapped 80E Education loan, ₹1.5L 80EEB EV loan & Car/Personal loan check',
    icon: GraduationCap,
  },
  {
    id: 'stocks',
    title: 'Stocks & Mutual Funds',
    subtitle: 'Zerodha/Groww/CAMS STCG 20% & ₹1.25L tax-free LTCG',
    icon: TrendingUp,
  },
  {
    id: 'crypto',
    title: 'Crypto / Web3 (VDA)',
    subtitle: 'Flat 30% u/s 115BBH + 1% 194S TDS reconciliation',
    icon: Coins,
  },
  {
    id: 'freelance',
    title: 'Freelance / Consulting',
    subtitle: 'Pay tax on just 50% of receipts via Sec 44ADA!',
    icon: Building2,
  },
  {
    id: 'foreign',
    title: 'US RSUs / Foreign Stocks',
    subtitle: 'Tech RSUs, Schedule FA disclosure & Form 67 DTAA credit',
    icon: Globe2,
  },
  {
    id: 'parents',
    title: 'Health Insurance & Parents',
    subtitle: 'Up to ₹50,000 Senior Citizen Parents 80D deduction',
    icon: HeartPulse,
  },
];

const WIZARD_STEPS = [
  { num: 1, title: 'Life Interview', sub: 'Your year in 30s' },
  { num: 2, title: 'Smart Doc Scan', sub: 'Form 16 / AIS / 26AS' },
  { num: 3, title: 'Income Walkthrough', sub: 'Salary, CG & 44ADA' },
  { num: 4, title: 'Deductions & TDS', sub: '80CCD(2), 80C, 80D' },
  { num: 5, title: 'Regime Showdown', sub: 'Export ITR JSON' },
];

const CAR_LOAN_OPTIONS: { id: 'none' | 'ev_80eeb' | 'petrol_salaried' | 'business_car'; label: string }[] = [
  { id: 'none', label: 'None' },
  { id: 'ev_80eeb', label: 'Electric Vehicle u/s 80EEB (Up to ₹1.5L)' },
  { id: 'petrol_salaried', label: 'Petrol/Diesel Car — Salaried Personal Use' },
  { id: 'business_car', label: 'Car for Freelance / Business' },
];

const PERSONAL_LOAN_OPTIONS: { id: 'none' | 'personal_spend' | 'home_renovation'; label: string }[] = [
  { id: 'none', label: 'None' },
  { id: 'personal_spend', label: 'Personal Spend (Travel / Wedding / Credit Card)' },
  { id: 'home_renovation', label: 'Used for Home Repair / Renovation / Purchase u/s 24(b)' },
];

const VALID_AYS: AssessmentYear[] = ['2026-27', '2025-26', '2024-25', '2027-28'];

const STEP2_KNOWHOW_PILLS: { id: KnowHowDocId; label: string }[] = [
  { id: 'ais', label: 'AIS / TIS (Insight)' },
  { id: 'form26as', label: 'Form 26AS (TRACES)' },
  { id: 'form16', label: 'Form 16 (Current / Ex-Employer)' },
  { id: 'past_itr', label: 'Past ITR JSON' },
  { id: 'broker_cg', label: 'Stock / RSU P&L' },
];

export const GuidedWizard: React.FC<GuidedWizardProps> = ({
  payload,
  onChangePayload,
  calculation,
  isCalculating,
  selectedSituations,
  onToggleSituation,
  onNavigateTab,
}) => {
  const [step, setStep] = useState<number>(1);
  const [expertMode, setExpertMode] = useState<boolean>(false);
  const [docParsing, setDocParsing] = useState<boolean>(false);
  const [parsedDoc, setParsedDoc] = useState<DocumentParseResponse | null>(null);
  const [pasteText, setPasteText] = useState<string>('');
  const [docPassword, setDocPassword] = useState<string>('');
  const [showDocPassword, setShowDocPassword] = useState<boolean>(false);
  const [lastUploadedFile, setLastUploadedFile] = useState<File | undefined>(undefined);
  const [knowHowOpen, setKnowHowOpen] = useState<boolean>(false);
  const [knowHowDoc, setKnowHowDoc] = useState<KnowHowDocId>('ais');
  const [wizardDragOver, setWizardDragOver] = useState<boolean>(false);
  const [chosenRegimeOverride, setChosenRegimeOverride] = useState<'new' | 'old' | null>(null);
  const [exportingJson, setExportingJson] = useState<boolean>(false);
  const [jsonPreview, setJsonPreview] = useState<string | null>(null);
  const [checkedSteps, setCheckedSteps] = useState<Record<number, boolean>>({ 0: true });
  const [carLoanKind, setCarLoanKind] = useState<'none' | 'ev_80eeb' | 'petrol_salaried' | 'business_car'>('none');
  const [personalLoanUse, setPersonalLoanUse] = useState<'none' | 'personal_spend' | 'home_renovation'>('none');

  const country = payload.country;
  const bothRentAndHomeLoan =
    country === 'IN' &&
    ((selectedSituations.includes('rent') && selectedSituations.includes('homeloan')) ||
      (payload.salary.rent_paid > 0 &&
        (payload.house_property.home_loan_interest > 0 ||
          (payload.house_property.pre_construction_interest_total || 0) > 0)));
  const activeRegimeChoice: 'new' | 'old' =
    chosenRegimeOverride ||
    (calculation.recommended_regime === 'old' || calculation.recommended_regime === 'itemized' ? 'old' : 'new');

  // Live HRA helper preview
  const basic = payload.salary.basic_plus_da || Math.round(payload.salary.gross_salary * 0.5);
  const hraActual = payload.salary.hra_received;
  const rentMinus10 = Math.max(0, payload.salary.rent_paid - Math.round(basic * 0.1));
  const pctBasic = Math.round(basic * (payload.salary.is_metro ? 0.5 : 0.4));
  const computedHraExemption =
    hraActual > 0 && payload.salary.rent_paid > 0 ? Math.min(hraActual, rentMinus10, pctBasic) : 0;

  // Property CII Indexation preview
  const propSale = payload.capital_gains.property_sale_consideration;
  const propCost = payload.capital_gains.property_purchase_cost;
  const buyCii = CII_TABLE[payload.capital_gains.property_purchase_fy] || 280;
  const saleCii = CII_TABLE['2025-26'] || 376;
  const indexedCost = propCost > 0 ? Math.round((propCost * saleCii) / buyCii) : 0;
  const unindexedTax = propSale > propCost ? Math.round((propSale - propCost) * 0.125) : 0;
  const indexedTax = propSale > indexedCost ? Math.round((propSale - indexedCost) * 0.2) : 0;

  const handleFileDrop = async (file?: File, hint?: string, sampleText?: string, overridePassword?: string) => {
    if (file) setLastUploadedFile(file);
    setDocParsing(true);
    try {
      const effectivePwd = overridePassword !== undefined ? overridePassword : docPassword;
      const result = await parseDocumentApi(
        file,
        sampleText ?? (file ? undefined : pasteText),
        hint,
        effectivePwd,
        payload.taxpayer_profile.pan
      );
      setParsedDoc(result);
    } finally {
      setDocParsing(false);
    }
  };

  const applyExtractedFields = () => {
    if (!parsedDoc?.mapped_tax_payload) return;
    const mapped = parsedDoc.mapped_tax_payload;
    const candidateAy = String(mapped.assessment_year || parsedDoc.assessment_year || '').replace(/^AY\s*/i, '');
    const matchedAy = VALID_AYS.find((a: AssessmentYear) => a === candidateAy);
    onChangePayload((prev) => ({
      ...prev,
      assessment_year: matchedAy || prev.assessment_year,
      taxpayer_profile: { ...prev.taxpayer_profile, ...(mapped.taxpayer_profile || {}) },
      salary: { ...prev.salary, ...(mapped.salary || {}) },
      house_property: { ...prev.house_property, ...(mapped.house_property || {}) },
      business_profession: { ...prev.business_profession, ...(mapped.business_profession || {}) },
      capital_gains: { ...prev.capital_gains, ...(mapped.capital_gains || {}) },
      other_income: { ...prev.other_income, ...(mapped.other_income || {}) },
      deductions: { ...prev.deductions, ...(mapped.deductions || {}) },
      taxes_paid: { ...prev.taxes_paid, ...(mapped.taxes_paid || {}) },
    }));
  };

  const handleDownloadItrJson = async () => {
    setExportingJson(true);
    try {
      const exported = await exportItrJsonApi(payload, activeRegimeChoice, calculation);
      const formatted = JSON.stringify(exported.itr_json, null, 2);
      setJsonPreview(formatted);
      const blob = new Blob([formatted], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = exported.filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } finally {
      setExportingJson(false);
    }
  };

  const bestResult =
    calculation.recommended_regime === 'old' || calculation.recommended_regime === 'itemized'
      ? calculation.old_regime
      : calculation.new_regime;

  return (
    <div className="space-y-6">
      {/* Editorial Hero Strip */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200/80 dark:border-emerald-800/60 px-3 py-1 text-xs font-semibold text-emerald-800 dark:text-emerald-300 mb-3">
              <Sparkles className="w-3.5 h-3.5" />
              <span>
                {country === 'US'
                  ? 'US Federal Form 1040 Interactive Preview'
                  : `${payload.assessment_year} · Zero Jargon Guided ITR-1 to ITR-4`}
              </span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl lg:text-[42px] leading-[1.08] tracking-tight text-slate-900 dark:text-white">
              File with calm certainty —{' '}
              <span className="italic text-emerald-700 dark:text-emerald-400">every rupee explained.</span>
            </h1>
            <p className="mt-2.5 text-sm sm:text-base text-stone-600 dark:text-slate-300">
              Answer plain-English life questions or drop your Form 16 & AIS. We compare Old vs New Regime down to the
              last rupee, catch hidden deductions like <span className="font-semibold">80CCD(2) Employer NPS</span>, and
              export your portal-ready ITR JSON.
            </p>
          </div>

          {/* Mode Toggle + Quick Jump to Step 5 */}
          <div className="flex flex-wrap items-center gap-2.5 shrink-0 no-print">
            <button
              type="button"
              onClick={() => setExpertMode((v) => !v)}
              className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold border transition-all cursor-pointer ${
                expertMode
                  ? 'border-slate-900 bg-slate-900 text-white dark:bg-white dark:text-slate-950'
                  : 'border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-800 text-slate-700 dark:text-slate-200'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              <span>{expertMode ? 'Showing Expert Single-Page View' : 'Switch to Expert Quick-Edit'}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setExpertMode(false);
                setStep(5);
              }}
              className="inline-flex items-center gap-2 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 text-xs font-semibold shadow-sm transition-colors cursor-pointer"
            >
              <span>Regime Showdown & Export</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

        {/* Stepper Bar (when not in Expert all-in-one mode) */}
        {!expertMode && (
          <div className="mt-6 pt-5 border-t border-stone-200/80 dark:border-slate-800 grid grid-cols-2 sm:grid-cols-5 gap-2 no-print">
            {WIZARD_STEPS.map((s) => {
              const active = step === s.num;
              const done = step > s.num;
              return (
                <button
                  key={s.num}
                  type="button"
                  onClick={() => setStep(s.num)}
                  className={`flex items-center gap-2.5 rounded-2xl p-3 text-left transition-all border cursor-pointer ${
                    active
                      ? 'border-slate-900 dark:border-emerald-400 bg-slate-900 text-white dark:bg-emerald-500/15 dark:text-white shadow-sm'
                      : done
                      ? 'border-emerald-200 dark:border-emerald-900/70 bg-emerald-50/60 dark:bg-emerald-950/30 text-slate-800 dark:text-slate-200'
                      : 'border-stone-200/80 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-900/40 text-stone-500 dark:text-slate-400 hover:border-stone-300'
                  }`}
                >
                  <span
                    className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-mono font-bold shrink-0 ${
                      active
                        ? 'bg-emerald-400 text-slate-950'
                        : done
                        ? 'bg-emerald-600 text-white'
                        : 'bg-stone-200 dark:bg-slate-800 text-stone-600 dark:text-slate-400'
                    }`}
                  >
                    {done ? '✓' : s.num}
                  </span>
                  <div className="min-w-0">
                    <div className="text-xs font-semibold truncate">{s.title}</div>
                    <div
                      className={`text-[10px] truncate ${
                        active ? 'text-stone-300 dark:text-emerald-300' : 'text-stone-400 dark:text-slate-500'
                      }`}
                    >
                      {s.sub}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Main Two-Column Grid: Left Active Step(s) + Right Sticky Live Tax Scoreboard */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-6">
          {/* STEP 1: FRIENDLY LIFE-SITUATION INTERVIEW */}
          {(expertMode || step === 1) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-6">
              <div>
                <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
                  Step 01 · Friendly Interview
                </span>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                  What happened in your financial year?
                </h2>
                <p className="text-sm text-stone-600 dark:text-slate-400 mt-1">
                  Tap everything that applies — we tailor your schedules and automatically pick the right ITR form.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {LIFE_SITUATIONS.map((item) => {
                  const Icon = item.icon;
                  const active = selectedSituations.includes(item.id);
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => onToggleSituation(item.id)}
                      className={`flex items-start gap-3.5 rounded-2xl p-4 text-left border transition-all cursor-pointer ${
                        active
                          ? 'border-emerald-600 dark:border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/40 shadow-sm'
                          : 'border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 hover:border-stone-300 dark:hover:border-slate-700'
                      }`}
                    >
                      <div
                        className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                          active
                            ? 'bg-emerald-600 text-white'
                            : 'bg-stone-200/70 dark:bg-slate-800 text-stone-600 dark:text-slate-300'
                        }`}
                      >
                        <Icon className="w-5 h-5" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-semibold text-slate-900 dark:text-white">{item.title}</span>
                          {active && <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />}
                        </div>
                        <p className="text-xs text-stone-500 dark:text-slate-400 mt-0.5 leading-relaxed">
                          {item.subtitle}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>

              {bothRentAndHomeLoan && (
                <div className="rounded-2xl border border-emerald-300/90 dark:border-emerald-700/80 bg-emerald-50/70 dark:bg-emerald-950/40 p-4 flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                  <div className="text-xs text-slate-800 dark:text-slate-200 leading-relaxed space-y-1">
                    <div className="font-bold text-emerald-900 dark:text-emerald-300">
                      Claiming BOTH Rent (HRA) & Home Loan? 100% Allowed!
                    </div>
                    <p>
                      Under Indian tax law, <strong>Sec 10(13A) HRA</strong>, <strong>Sec 24(b) Home Loan Interest</strong>, and{' '}
                      <strong>Sec 80C Principal</strong> operate under completely separate sections and stack together legally when you
                      live on rent due to workplace distance/city, while your owned flat is in another city, Let-Out, or newly handed over!
                      {payload.salary.hra_received === 0 &&
                        ' (Note: When HRA received is ₹0, Section 80GG applies only if you do not own a self-occupied home.)'}
                    </p>
                  </div>
                </div>
              )}

              {/* Taxpayer Basics */}
              <div className="pt-4 border-t border-stone-200/80 dark:border-slate-800">
                <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200 mb-3">
                  Taxpayer Profile & Age Slab
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">Full Name</label>
                    <input
                      type="text"
                      value={payload.taxpayer_profile.name}
                      onChange={(e) =>
                        onChangePayload((p) => ({
                          ...p,
                          taxpayer_profile: { ...p.taxpayer_profile, name: e.target.value },
                        }))
                      }
                      className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                      {country === 'US' ? 'SSN / TIN (Preview)' : 'PAN Number'}
                    </label>
                    <input
                      type="text"
                      maxLength={10}
                      value={payload.taxpayer_profile.pan}
                      onChange={(e) =>
                        onChangePayload((p) => ({
                          ...p,
                          taxpayer_profile: { ...p.taxpayer_profile, pan: e.target.value.toUpperCase() },
                        }))
                      }
                      className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm font-mono uppercase text-slate-900 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">Age (Years)</label>
                    <input
                      type="number"
                      min={18}
                      max={105}
                      value={payload.taxpayer_profile.age}
                      onChange={(e) => {
                        const age = Math.max(18, Number(e.target.value) || 30);
                        const age_category =
                          age >= 80 ? 'super_senior_80_plus' : age >= 60 ? 'senior_60_79' : 'below_60';
                        onChangePayload((p) => ({
                          ...p,
                          taxpayer_profile: { ...p.taxpayer_profile, age, age_category },
                        }));
                      }}
                      className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm font-mono text-slate-900 dark:text-white"
                    />
                  </div>
                  {country === 'IN' ? (
                    <div>
                      <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                        Residential Status
                      </label>
                      <select
                        value={payload.taxpayer_profile.residential_status}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            taxpayer_profile: {
                              ...p.taxpayer_profile,
                              residential_status: e.target.value as 'ROR' | 'RNOR' | 'NRI',
                            },
                          }))
                        }
                        className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-white"
                      >
                        <option value="ROR">Resident (ROR)</option>
                        <option value="RNOR">RNOR (Returning NRI Shield)</option>
                        <option value="NRI">Non-Resident (NRI)</option>
                      </select>
                    </div>
                  ) : (
                    <div>
                      <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                        US Filing Status
                      </label>
                      <select
                        value={payload.taxpayer_profile.filing_status}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            taxpayer_profile: {
                              ...p.taxpayer_profile,
                              filing_status: e.target.value as 'single' | 'mfj' | 'hoh',
                            },
                          }))
                        }
                        className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-white"
                      >
                        <option value="single">Single ($15,000 Std Ded)</option>
                        <option value="mfj">Married Filing Jointly ($30,000)</option>
                        <option value="hoh">Head of Household ($22,500)</option>
                      </select>
                    </div>
                  )}
                </div>
              </div>
            </section>
          )}

          {/* STEP 2: SMART DOCUMENT DROPZONE */}
          {(expertMode || step === 2) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
                    Step 02 · Smart Document Scanner
                  </span>
                  <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                    Drop Form 16, AIS, Form 26AS, or Broker Statement
                  </h2>
                  <p className="text-sm text-stone-600 dark:text-slate-400 mt-1">
                    Deterministic PDF/JSON/CSV extraction with confidence badges — or skip and enter numbers directly.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigateTab('portal-guide')}
                  className="rounded-full border border-emerald-300 dark:border-emerald-800 bg-emerald-50 dark:bg-emerald-950/50 px-3.5 py-1.5 text-xs font-semibold text-emerald-800 dark:text-emerald-300 hover:bg-emerald-100 transition-colors cursor-pointer"
                >
                  Full Portal Concierge →
                </button>
              </div>

              {/* Inline Quick-Help Know-How Pills */}
              <div className="flex flex-wrap items-center gap-1.5 rounded-2xl border border-stone-200/90 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 px-3.5 py-2.5">
                <span className="text-xs font-bold text-stone-600 dark:text-slate-300 mr-1">
                  ? How to get:
                </span>
                {STEP2_KNOWHOW_PILLS.map((pill) => (
                  <button
                    key={pill.id}
                    type="button"
                    onClick={() => {
                      if (knowHowOpen && knowHowDoc === pill.id) {
                        setKnowHowOpen(false);
                      } else {
                        setKnowHowDoc(pill.id);
                        setKnowHowOpen(true);
                      }
                    }}
                    className={`rounded-full px-3 py-1 text-xs font-semibold border transition-colors cursor-pointer ${
                      knowHowOpen && knowHowDoc === pill.id
                        ? 'border-emerald-600 bg-emerald-600 text-white'
                        : 'border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-slate-700 dark:text-slate-200 hover:border-emerald-500'
                    }`}
                  >
                    {pill.label}
                  </button>
                ))}
              </div>

              {knowHowOpen && (
                <DocumentKnowHowDrawer
                  activeDoc={knowHowDoc}
                  assessmentYear={payload.assessment_year}
                  onSelectDoc={setKnowHowDoc}
                  onClose={() => setKnowHowOpen(false)}
                />
              )}

              {/* Document Unlock Password Bar (CBDT AES-256 AIS JSON & Encrypted PDFs) */}
              <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-4 space-y-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <KeyRound className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" />
                  <label className="text-xs font-bold text-slate-800 dark:text-slate-200">
                    Document Unlock Password (Optional):
                  </label>
                  <div className="flex-1 min-w-[230px] flex items-center gap-2">
                    <input
                      type={showDocPassword ? 'text' : 'password'}
                      value={docPassword}
                      onChange={(e) => setDocPassword(e.target.value)}
                      placeholder="lowercase PAN + DDMMYYYY (e.g. abcde1234f15081995)"
                      className="flex-1 rounded-xl border border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-1.5 text-xs font-mono text-slate-900 dark:text-white focus:outline-none focus:border-emerald-500"
                    />
                    <button
                      type="button"
                      onClick={() => setShowDocPassword((v) => !v)}
                      className="rounded-xl border border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 px-2.5 py-1.5 text-[11px] font-semibold text-stone-600 dark:text-slate-300 hover:border-emerald-500 cursor-pointer"
                    >
                      {showDocPassword ? 'Hide' : 'Show'}
                    </button>
                  </div>
                </div>
                <p className="text-[11px] text-stone-500 dark:text-slate-400 leading-relaxed">
                  Downloaded <strong>“AIS - JSON (for AIS Utility)”</strong> and saw encrypted gibberish? That’s normal
                  — CBDT AES-256 encrypts it! Enter <code className="font-mono">lowercase PAN + DDMMYYYY</code> here and
                  TaxFiler decrypts both AIS JSON & AIS PDF automatically.
                </p>
              </div>

              {/* Upload Box */}
              <label
                htmlFor="wizard-doc-upload"
                onDragOver={(e) => {
                  e.preventDefault();
                  setWizardDragOver(true);
                }}
                onDragLeave={() => setWizardDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setWizardDragOver(false);
                  const f = e.dataTransfer.files?.[0];
                  if (f) handleFileDrop(f);
                }}
                className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center transition-colors cursor-pointer ${
                  wizardDragOver
                    ? 'border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/40'
                    : 'border-stone-300 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950/60 hover:border-emerald-500'
                }`}
              >
                <UploadCloud className="w-9 h-9 text-emerald-600 dark:text-emerald-400 mb-2" />
                <span className="text-sm font-semibold text-slate-900 dark:text-white">
                  {docParsing ? 'Scanning document fields...' : 'Click to upload or drag & drop PDF, JSON, CSV, or TXT'}
                </span>
                <span className="text-xs text-stone-500 dark:text-slate-400 mt-1">
                  Supports Form 16 (Part A & B), Official AIS JSON/PDF, TRACES Form 26AS, Past ITR JSON & Zerodha/CAMS P&L
                </span>
                <input
                  id="wizard-doc-upload"
                  type="file"
                  accept=".pdf,.json,.csv,.txt,.png,.jpg,.jpeg"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.currentTarget.value = '';
                    if (f) handleFileDrop(f);
                  }}
                />
              </label>

              {/* 1-Click Sample Document Scans + Paste */}
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-stone-500 dark:text-slate-400">No file handy? Try instant scan:</span>
                <button
                  type="button"
                  onClick={() =>
                    handleFileDrop(
                      undefined,
                      'form16',
                      'FORM NO. 16 PART B Gross Salary u/s 17(1): 1650000 HRA 10(13A): 330000 Deduction 80CCD(2): 92000 Deduction 80C: 150000 Total TDS Deposited: 148500'
                    )
                  }
                  className="rounded-full border border-stone-200 dark:border-slate-700 bg-stone-50 dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
                >
                  Scan Sample Form 16
                </button>
                <button
                  type="button"
                  onClick={() =>
                    handleFileDrop(
                      undefined,
                      'ais',
                      'Annual Information Statement AIS SFT-005 Savings Interest: 14800 Term Deposit FD Interest 194A: 42000 TDS: 4200 Salary 192: 1850000 Equity LTCG SFT-017: 96000'
                    )
                  }
                  className="rounded-full border border-stone-200 dark:border-slate-700 bg-stone-50 dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
                >
                  Scan Sample AIS Statement
                </button>
              </div>

              {/* Optional Raw Text / JSON Paste */}
              <details className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 p-3.5">
                <summary className="text-xs font-semibold text-stone-700 dark:text-slate-300 cursor-pointer">
                  Or paste Form 16 / AIS / JSON text snippet directly
                </summary>
                <div className="mt-3 space-y-2">
                  <textarea
                    rows={3}
                    value={pasteText}
                    onChange={(e) => setPasteText(e.target.value)}
                    placeholder="Paste text from Form 16 Part B, AIS JSON, or Form 26AS..."
                    className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-3 text-xs font-mono text-slate-800 dark:text-slate-200"
                  />
                  <button
                    type="button"
                    disabled={!pasteText.trim() || docParsing}
                    onClick={() => handleFileDrop(undefined, undefined, pasteText)}
                    className="rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-4 py-1.5 text-xs font-semibold disabled:opacity-40 cursor-pointer"
                  >
                    Extract Fields
                  </button>
                </div>
              </details>

              {/* Unlock Encrypted Tax File Prompt */}
              {parsedDoc && parsedDoc.requires_password && (
                <div className="rounded-2xl border border-amber-300 dark:border-amber-700/80 bg-amber-50/80 dark:bg-amber-950/40 p-5 space-y-3">
                  <div className="flex items-start gap-3">
                    <KeyRound className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                    <div className="space-y-1">
                      <div className="text-sm font-bold text-slate-900 dark:text-white">
                        Unlock Encrypted Tax File ({parsedDoc.doc_type_label})
                      </div>
                      <p className="text-xs text-amber-950 dark:text-amber-200 leading-relaxed">
                        {parsedDoc.warnings?.length > 0
                          ? parsedDoc.warnings.join(' ')
                          : 'This file is password-protected by the Income Tax Portal. Enter lowercase PAN + DDMMYYYY below to decrypt and scan in one click.'}
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <input
                      type={showDocPassword ? 'text' : 'password'}
                      value={docPassword}
                      onChange={(e) => setDocPassword(e.target.value)}
                      placeholder="e.g. abcde1234f15081995"
                      className="flex-1 min-w-[220px] rounded-xl border border-amber-300 dark:border-amber-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-xs font-mono text-slate-900 dark:text-white"
                    />
                    <button
                      type="button"
                      disabled={!docPassword.trim() || docParsing}
                      onClick={() =>
                        handleFileDrop(
                          lastUploadedFile,
                          undefined,
                          lastUploadedFile ? undefined : pasteText,
                          docPassword
                        )
                      }
                      className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 text-xs font-bold shadow-sm disabled:opacity-40 cursor-pointer"
                    >
                      <KeyRound className="w-3.5 h-3.5" />
                      <span>{docParsing ? 'Unlocking...' : 'Unlock & Scan Now'}</span>
                    </button>
                  </div>
                </div>
              )}

              {/* Extracted Results Panel */}
              {parsedDoc && !parsedDoc.requires_password && (
                <div className="rounded-2xl border border-emerald-300/80 dark:border-emerald-800/70 bg-emerald-50/50 dark:bg-emerald-950/30 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <FileSpreadsheet className="w-5 h-5 text-emerald-700 dark:text-emerald-400" />
                      <div>
                        <div className="text-sm font-bold text-slate-900 dark:text-white">{parsedDoc.doc_type_label}</div>
                        <div className="text-[11px] text-stone-600 dark:text-slate-400">
                          Overall Confidence: {Math.round((parsedDoc.overall_confidence || 0.95) * 100)}% · Parser:{' '}
                          {parsedDoc.parser_used}
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={applyExtractedFields}
                      className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 text-xs font-semibold shadow-sm cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      <span>Apply Extracted Numbers to Return</span>
                    </button>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {parsedDoc.extracted_fields.map((f: ExtractedField) => (
                      <div
                        key={f.field_key}
                        className="rounded-xl border border-stone-200/80 dark:border-slate-800 bg-white dark:bg-slate-900 p-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-medium text-stone-600 dark:text-slate-300">{f.label}</span>
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300">
                            {Math.round((f.confidence || 0.95) * 100)}% conf
                          </span>
                        </div>
                        <div className="text-base font-mono font-bold text-slate-900 dark:text-white mt-1 tabular-nums">
                          {typeof f.value === 'number' ? formatMoney(f.value, country) : String(f.value ?? '')}
                        </div>
                        {f.source_snippet && (
                          <div className="text-[11px] text-stone-400 dark:text-slate-500 mt-0.5 truncate">
                            {f.source_snippet}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>

                  {parsedDoc.warnings?.length > 0 && (
                    <div className="rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800/60 p-3 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
                      <div>{parsedDoc.warnings.join(' · ')}</div>
                    </div>
                  )}
                </div>
              )}
            </section>
          )}

          {/* STEP 3: GUIDED INCOME WALKTHROUGH */}
          {(expertMode || step === 3) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-6">
              <div>
                <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
                  Step 03 · Guided Income Walkthrough
                </span>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                  Enter Your Income Streams
                </h2>
                <p className="text-sm text-stone-600 dark:text-slate-400 mt-1">
                  Standard Deduction, HRA math, July 23 capital gains split, and CII property indexation are all handled automatically.
                </p>
              </div>

              {/* 3A: Salary & HRA Helper */}
              <div className="space-y-3">
                <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                  1. Salary & HRA Exemption Helper
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  <CurrencyInput
                    label={country === 'US' ? 'W-2 Gross Wages' : 'Gross Salary (Form 16 Sec 17(1))'}
                    section={country === 'US' ? 'Form W-2' : 'Sec 17(1)'}
                    value={payload.salary.gross_salary}
                    country={country}
                    badge={country === 'IN' ? 'Auto ₹75k Std Ded (New)' : undefined}
                    eli5="Your total annual salary before deductions (found in Form 16 Part B under 'Gross Salary'). Do not subtract Standard Deduction yourself — TaxFiler subtracts ₹75,000 (New) / ₹50,000 (Old) automatically!"
                    quickPresets={
                      country === 'IN'
                        ? [
                            { label: '₹12.75L (Zero Tax)', value: 1275000 },
                            { label: '₹12.90L (Marginal Relief)', value: 1290000 },
                            { label: '₹24L', value: 2400000 },
                          ]
                        : [
                            { label: '$95K', value: 95000 },
                            { label: '$165K', value: 165000 },
                          ]
                    }
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        salary: {
                          ...p.salary,
                          gross_salary: v,
                          basic_plus_da: p.salary.basic_plus_da || Math.round(v * 0.5),
                        },
                      }))
                    }
                  />
                  {country === 'IN' && (
                    <CurrencyInput
                      label="Basic Salary + DA"
                      section="Sec 10(13A)"
                      value={payload.salary.basic_plus_da}
                      eli5="Used to calculate your HRA rent exemption AND your 14% Employer NPS u/s 80CCD(2) cap. Typically 40%–50% of CTC."
                      onChange={(v) => onChangePayload((p) => ({ ...p, salary: { ...p.salary, basic_plus_da: v } }))}
                    />
                  )}
                </div>

                {country === 'IN' && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                    <CurrencyInput
                      label="HRA Received from Employer"
                      section="Sec 10(13A)"
                      value={payload.salary.hra_received}
                      eli5="House Rent Allowance component on your payslip. Exempt in Old Regime if you actually pay rent."
                      onChange={(v) => onChangePayload((p) => ({ ...p, salary: { ...p.salary, hra_received: v } }))}
                    />
                    <CurrencyInput
                      label="Annual Rent Paid to Landlord"
                      section={payload.salary.hra_received > 0 ? 'Sec 10(13A)' : 'Sec 80GG'}
                      value={payload.salary.rent_paid}
                      hint={
                        computedHraExemption > 0
                          ? `Auto-computed Old Regime HRA Exemption: ${formatMoney(computedHraExemption)} (stacks 100% legally with Home Loan u/s 24b!)`
                          : payload.salary.rent_paid > 0 && payload.salary.hra_received === 0
                          ? 'No HRA in salary? TaxFiler auto-evaluates Sec 80GG (up to ₹60,000/yr in Old Regime if no self-occupied home)!'
                          : 'Landlord PAN mandatory if annual rent > ₹1,00,000'
                      }
                      eli5="HRA exemption is the lowest of: (1) HRA received, (2) Rent paid minus 10% of Basic, or (3) 50% of Basic in Metro (40% Non-Metro). If you get ₹0 HRA in salary and own no self-occupied property, Sec 80GG gives up to ₹5,000/mo deduction!"
                      onChange={(v) => onChangePayload((p) => ({ ...p, salary: { ...p.salary, rent_paid: v } }))}
                    />
                  </div>
                )}

                {bothRentAndHomeLoan && (
                  <div className="rounded-2xl border border-emerald-300/80 dark:border-emerald-800/70 bg-emerald-50/60 dark:bg-emerald-950/30 p-3.5 text-xs text-emerald-950 dark:text-emerald-200">
                    <strong>Simultaneous Rent + Home Loan Active:</strong> Your Old Regime computation stacks{' '}
                    <span className="font-mono font-semibold">{formatMoney(computedHraExemption)}</span> HRA exemption
                    alongside your <span className="font-mono font-semibold">Sec 24(b)</span> home loan interest &{' '}
                    <span className="font-mono font-semibold">Sec 80C</span> principal repayment!
                  </div>
                )}
              </div>

              {/* 3B: Capital Gains & Crypto VDA */}
              <div className="space-y-3 pt-4 border-t border-stone-200/80 dark:border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                    2. Stocks, Mutual Funds, Real Estate & Crypto (VDA)
                  </h3>
                  {country === 'IN' && (
                    <span className="text-[11px] font-medium text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800/60 px-2.5 py-0.5 rounded-full">
                      Special-rate CG & Crypto are excluded from Sec 87A rebate
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  <CurrencyInput
                    label={country === 'US' ? 'Short-Term Capital Gains' : 'Equity / MF STCG (20% u/s 111A)'}
                    section={country === 'US' ? 'Sched D' : 'Sec 111A'}
                    country={country}
                    value={payload.capital_gains.stcg_111a_post_jul23}
                    eli5="Listed shares or equity mutual funds sold within 12 months. Taxed at 20% post-July 23, 2024."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        capital_gains: { ...p.capital_gains, stcg_111a_post_jul23: v },
                      }))
                    }
                  />
                  <CurrencyInput
                    label={
                      country === 'US'
                        ? 'Long-Term Capital Gains (15%)'
                        : 'Equity / MF LTCG (₹1.25L Free, then 12.5%)'
                    }
                    section={country === 'US' ? 'Sched D' : 'Sec 112A'}
                    country={country}
                    value={payload.capital_gains.ltcg_112a_post_jul23}
                    badge={country === 'IN' ? 'First ₹1.25L Tax-Free' : undefined}
                    eli5="Listed shares or equity mutual funds held >12 months. The first ₹1,25,000 of gains every year is 0% tax; gains above ₹1.25L are taxed at 12.5%."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        capital_gains: { ...p.capital_gains, ltcg_112a_post_jul23: v },
                      }))
                    }
                  />
                </div>

                {country === 'IN' && (
                  <>
                    {/* Crypto VDA 30% */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      <CurrencyInput
                        label="Crypto / VDA Profitable Trades (Flat 30%)"
                        section="Sec 115BBH"
                        value={payload.capital_gains.vda_crypto_gains}
                        eli5="Every profitable crypto/NFT transfer is taxed at flat 30% + 4% cess. No basic exemption or 87A rebate applies."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            capital_gains: { ...p.capital_gains, vda_crypto_gains: v },
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Crypto / VDA Losses (Non-Offsettable Check)"
                        section="Sec 115BBH(2)"
                        value={payload.capital_gains.vda_crypto_losses}
                        hint={
                          payload.capital_gains.vda_crypto_losses > 0
                            ? 'Compliance Guard: Losses ignored in tax math per Sec 115BBH(2)(b)!'
                            : 'Verify zero illegal loss set-off'
                        }
                        eli5="Crucial trap: By law, crypto losses CANNOT offset crypto gains on other coins, stock gains, or salary!"
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            capital_gains: { ...p.capital_gains, vda_crypto_losses: v },
                          }))
                        }
                      />
                    </div>

                    {/* Collapsible Pre-Jul 23 & Real Estate Property CII Helper */}
                    <details className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 p-4">
                      <summary className="text-xs font-semibold text-slate-800 dark:text-slate-200 cursor-pointer">
                        Sold Real Estate Property (CII Indexation Grandfathering Helper) or Pre-23-July-2024 Equity?
                      </summary>
                      <div className="mt-4 space-y-3">
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                          <CurrencyInput
                            label="Property Sale Value"
                            section="Sec 112"
                            value={payload.capital_gains.property_sale_consideration}
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                capital_gains: { ...p.capital_gains, property_sale_consideration: v },
                              }))
                            }
                          />
                          <CurrencyInput
                            label="Original Purchase Cost"
                            value={payload.capital_gains.property_purchase_cost}
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                capital_gains: { ...p.capital_gains, property_purchase_cost: v },
                              }))
                            }
                          />
                          <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
                            <label className="block text-sm font-semibold text-slate-800 dark:text-slate-100 mb-2">
                              Purchase Financial Year (CII)
                            </label>
                            <select
                              value={payload.capital_gains.property_purchase_fy}
                              onChange={(e) =>
                                onChangePayload((p) => ({
                                  ...p,
                                  capital_gains: { ...p.capital_gains, property_purchase_fy: e.target.value },
                                }))
                              }
                              className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2.5 text-sm font-mono"
                            >
                              {Object.keys(CII_TABLE).map((fy: string) => (
                                <option key={fy} value={fy}>
                                  FY {fy} (CII: {String(CII_TABLE[fy])})
                                </option>
                              ))}
                            </select>
                          </div>
                        </div>
                        {propSale > propCost && propCost > 0 && (
                          <div className="rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 p-3 text-xs text-emerald-900 dark:text-emerald-200">
                            <strong>Grandfathering Lower-Tax Winner:</strong> 12.5% Unindexed Tax ={' '}
                            <span className="font-mono">{formatMoney(unindexedTax)}</span> vs 20% CII-Indexed Tax
                            (Indexed Cost {formatMoney(indexedCost)}) ={' '}
                            <span className="font-mono">{formatMoney(indexedTax)}</span> → TaxFiler automatically picks{' '}
                            <strong>{formatMoney(Math.min(unindexedTax, indexedTax))}</strong>!
                          </div>
                        )}
                      </div>
                    </details>
                  </>
                )}
              </div>

              {/* 3C: House Property (Self-Occupied vs Let-Out), Presumptive Freelance (44ADA) & Bank Interest */}
              <div className="space-y-4 pt-4 border-t border-stone-200/80 dark:border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                    3. Home Loan / Property (Sec 24b), Freelance (44ADA) & Bank Interest
                  </h3>
                  {country === 'IN' && (
                    <div className="inline-flex rounded-full border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-900 p-0.5">
                      <button
                        type="button"
                        onClick={() =>
                          onChangePayload((p) => ({
                            ...p,
                            house_property: { ...p.house_property, type: 'self_occupied' },
                          }))
                        }
                        className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                          payload.house_property.type === 'self_occupied'
                            ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950'
                            : 'text-stone-600 dark:text-slate-400'
                        }`}
                      >
                        Self-Occupied Property
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          onChangePayload((p) => ({
                            ...p,
                            house_property: { ...p.house_property, type: 'let_out' },
                          }))
                        }
                        className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                          payload.house_property.type === 'let_out'
                            ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950'
                            : 'text-stone-600 dark:text-slate-400'
                        }`}
                      >
                        Let-Out (Rented Out)
                      </button>
                    </div>
                  )}
                </div>

                {country === 'IN' && payload.house_property.type === 'let_out' && (
                  <div className="rounded-2xl border border-emerald-200 dark:border-emerald-800/70 bg-emerald-50/50 dark:bg-emerald-950/30 p-4 space-y-3">
                    <div className="text-xs text-emerald-900 dark:text-emerald-200 font-medium">
                      <strong>New Regime Perk for Let-Out Property:</strong> Standard 30% repair deduction + Home Loan
                      Interest u/s 24(b) reduce your taxable rental income in <strong>BOTH New & Old Regimes</strong> (in
                      New Regime net loss is capped at ₹0; in Old Regime up to ₹2L loss offsets salary)!
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      <CurrencyInput
                        label="Annual Gross Rent Received"
                        section="Sec 23"
                        value={payload.house_property.gross_rent_received}
                        eli5="Total annual rent received from your tenant before deducting municipal taxes or the automatic 30% standard maintenance allowance."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            house_property: { ...p.house_property, gross_rent_received: v },
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Municipal / Property Taxes Paid"
                        section="Sec 23(1)"
                        value={payload.house_property.municipal_taxes_paid}
                        eli5="Local municipal/corporation property tax actually paid by you during the financial year."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            house_property: { ...p.house_property, municipal_taxes_paid: v },
                          }))
                        }
                      />
                    </div>
                  </div>
                )}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  <CurrencyInput
                    label={country === 'US' ? 'Mortgage Interest Paid' : 'Home Loan Interest Paid (Sec 24b)'}
                    section={country === 'US' ? 'Sched A' : 'Sec 24(b)'}
                    country={country}
                    maxCap={
                      country === 'IN' && payload.house_property.type === 'self_occupied' ? 200000 : undefined
                    }
                    badge={
                      country === 'IN' && payload.house_property.type === 'let_out'
                        ? 'Works in New Regime!'
                        : undefined
                    }
                    value={payload.house_property.home_loan_interest}
                    eli5="For self-occupied homes in India, up to ₹2,00,000 of annual home loan interest reduces taxable income under the Old Regime (and stacks with HRA if you rent near work!). For Let-Out homes, interest reduces rental income in BOTH regimes."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        house_property: { ...p.house_property, home_loan_interest: v },
                      }))
                    }
                  />
                  {country === 'IN' && (
                    <CurrencyInput
                      label="Pre-Construction Total Interest (Auto 1/5th per yr)"
                      section="Sec 24(b)"
                      badge="20% Added / Yr"
                      value={payload.house_property.pre_construction_interest_total || 0}
                      hint={
                        (payload.house_property.pre_construction_interest_total || 0) > 0
                          ? `1/5th Annual Deduction Added: ${formatMoney(
                              Math.round((payload.house_property.pre_construction_interest_total || 0) * 0.2)
                            )} (for 5 yrs from possession FY)`
                          : 'Paid EMI before flat handover? Claim 20% every year for 5 years!'
                      }
                      eli5="Total interest paid while your flat was under construction can be claimed in 5 equal annual installments (20% per year) starting from the year construction completes, within the ₹2L self-occupied cap (or uncapped against Let-Out rent)."
                      onChange={(v) =>
                        onChangePayload((p) => ({
                          ...p,
                          house_property: { ...p.house_property, pre_construction_interest_total: v },
                        }))
                      }
                    />
                  )}
                  {country === 'IN' && (
                    <CurrencyInput
                      label="Freelance / Consulting Receipts (Sec 44ADA)"
                      section="Sec 44ADA"
                      badge="Only 50% Taxed!"
                      value={payload.business_profession.sec_44ada_gross_receipts}
                      hint={
                        payload.business_profession.sec_44ada_gross_receipts > 0
                          ? `50% Deemed Taxable Profit: ${formatMoney(
                              Math.round(payload.business_profession.sec_44ada_gross_receipts * 0.5)
                            )}`
                          : 'Engineers, designers, doctors, consultants up to ₹75L'
                      }
                      eli5="Presumptive superpower: Declare 50% of gross freelance receipts as profit and pay ₹0 tax on the remaining 50% without maintaining complex expense books!"
                      onChange={(v) =>
                        onChangePayload((p) => ({
                          ...p,
                          business_profession: { ...p.business_profession, sec_44ada_gross_receipts: v },
                        }))
                      }
                    />
                  )}
                  <CurrencyInput
                    label="Savings Account Interest"
                    section={country === 'IN' ? 'Sec 80TTA' : '1099-INT'}
                    country={country}
                    value={payload.other_income.savings_interest}
                    eli5="Check your AIS! Even ₹2,000 of bank interest is reported to the tax department by banks."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        other_income: { ...p.other_income, savings_interest: v },
                      }))
                    }
                  />
                  <CurrencyInput
                    label="Fixed Deposit (FD) & Dividend Income"
                    section={country === 'IN' ? 'AIS SFT-005' : '1099-DIV'}
                    country={country}
                    value={payload.other_income.fd_interest + payload.other_income.dividends}
                    eli5="Accrued FD interest is taxed every year at your slab rate — check AIS so you don't get a 143(1) mismatch notice."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        other_income: { ...p.other_income, fd_interest: v, dividends: 0 },
                      }))
                    }
                  />
                </div>
              </div>
            </section>
          )}

          {/* STEP 4: SMART DEDUCTIONS & TAXES PAID */}
          {(expertMode || step === 4) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-6">
              <div>
                <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
                  Step 04 · Deductions & Taxes Already Paid
                </span>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                  Unlock Every Legal Tax Shield & Claim Your TDS
                </h2>
              </div>

              {/* NEW REGIME 80CCD(2) EMPLOYER NPS CALLOUT */}
              {country === 'IN' && (
                <div className="rounded-2xl border border-emerald-300 dark:border-emerald-700/80 bg-gradient-to-br from-emerald-50 via-white to-emerald-50/40 dark:from-emerald-950/60 dark:via-slate-900 dark:to-emerald-950/30 p-5">
                  <div className="flex flex-wrap items-center gap-2 mb-2">
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 text-white px-2.5 py-0.5 text-[11px] font-bold">
                      <Award className="w-3.5 h-3.5" /> NEW REGIME SECRET GEM
                    </span>
                    <span className="text-sm font-bold text-slate-900 dark:text-white">
                      Section 80CCD(2) Employer NPS Works in BOTH New & Old Regimes!
                    </span>
                  </div>
                  <p className="text-xs text-stone-600 dark:text-slate-300 mb-3 leading-relaxed">
                    While 80C and 80D apply only to the Old Regime, employer contributions to your NPS Tier-I account up
                    to <strong>14% of Basic + DA</strong> ({formatMoney(Math.round(basic * 0.14))} for your salary) are
                    100% deductible inside the <strong>New Regime</strong> too!
                  </p>
                  <CurrencyInput
                    label="Employer NPS Contribution u/s 80CCD(2)"
                    section="Sec 80CCD(2)"
                    badge="Works in New Regime!"
                    maxCap={Math.max(50000, Math.round(basic * 0.14))}
                    value={Math.max(payload.salary.employer_nps_80ccd2, payload.deductions.sec_80ccd_2)}
                    quickPresets={[
                      { label: '10% Basic', value: Math.round(basic * 0.1) },
                      { label: '14% Max New Regime', value: Math.round(basic * 0.14) },
                    ]}
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        salary: { ...p.salary, employer_nps_80ccd2: v },
                        deductions: { ...p.deductions, sec_80ccd_2: v },
                      }))
                    }
                  />
                </div>
              )}

              {country === 'IN' ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  <CurrencyInput
                    label="PF, PPF, ELSS, Life Insurance & Tuition"
                    section="Sec 80C"
                    maxCap={150000}
                    value={payload.deductions.sec_80c}
                    eli5="Up to ₹1,50,000 deduction in the Old Regime for EPF, PPF, ELSS mutual funds, life insurance, and home loan principal."
                    quickPresets={[{ label: 'Max ₹1.5L', value: 150000 }]}
                    onChange={(v) => onChangePayload((p) => ({ ...p, deductions: { ...p.deductions, sec_80c: v } }))}
                  />
                  <CurrencyInput
                    label="Voluntary Self NPS Contribution"
                    section="Sec 80CCD(1B)"
                    maxCap={50000}
                    value={payload.deductions.sec_80ccd_1b}
                    eli5="Extra ₹50,000 deduction over and above ₹1.5L 80C limit in the Old Regime."
                    quickPresets={[{ label: 'Max ₹50k', value: 50000 }]}
                    onChange={(v) =>
                      onChangePayload((p) => ({ ...p, deductions: { ...p.deductions, sec_80ccd_1b: v } }))
                    }
                  />
                  <CurrencyInput
                    label="Health Insurance — Self, Spouse & Kids"
                    section="Sec 80D"
                    maxCap={payload.taxpayer_profile.age >= 60 ? 50000 : 25000}
                    value={payload.deductions.sec_80d_self}
                    eli5="Up to ₹25,000 (₹50,000 if 60+) including ₹5,000 preventive health checkups."
                    quickPresets={[{ label: '₹25k', value: 25000 }]}
                    onChange={(v) =>
                      onChangePayload((p) => ({ ...p, deductions: { ...p.deductions, sec_80d_self: v } }))
                    }
                  />
                  <div className="space-y-2">
                    <CurrencyInput
                      label="Parents Health Insurance / Medical Spend"
                      section="Sec 80D"
                      maxCap={payload.deductions.parents_senior_citizen ? 50000 : 25000}
                      value={payload.deductions.sec_80d_parents}
                      eli5="Up to ₹50,000 if either parent is 60+ (even uninsured senior citizen medical bills paid digitally count!)."
                      quickPresets={[{ label: 'Senior ₹50k', value: 50000 }]}
                      onChange={(v) =>
                        onChangePayload((p) => ({ ...p, deductions: { ...p.deductions, sec_80d_parents: v } }))
                      }
                    />
                    <label className="inline-flex items-center gap-2 text-xs text-stone-600 dark:text-slate-300 px-1 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={payload.deductions.parents_senior_citizen}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            deductions: { ...p.deductions, parents_senior_citizen: e.target.checked },
                          }))
                        }
                        className="rounded accent-emerald-600"
                      />
                      <span>Parents are Senior Citizens (60+ years) — doubles limit to ₹50,000</span>
                    </label>
                  </div>
                </div>
              ) : (
                <CurrencyInput
                  label="US Schedule A Itemized Deductions (SALT + Charity + Medical)"
                  section="Schedule A"
                  country="US"
                  value={payload.deductions.us_itemized_deductions}
                  eli5="Enter total Schedule A itemized deductions to compare against the flat Standard Deduction."
                  onChange={(v) =>
                    onChangePayload((p) => ({
                      ...p,
                      deductions: { ...p.deductions, us_itemized_deductions: v },
                    }))
                  }
                />
              )}

              {/* DEDICATED LOANS & EMIs TAX SHIELD CHECKUP */}
              {country === 'IN' && (
                <div className="pt-4 border-t border-stone-200/80 dark:border-slate-800 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Car className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                      <h3 className="text-sm font-bold uppercase tracking-wider text-stone-600 dark:text-slate-300">
                        Loans & EMIs Tax Shield Checkup (Education, Car / EV, Personal & 80EE)
                      </h3>
                    </div>
                    <span className="text-[11px] text-stone-500 dark:text-slate-400">
                      Every loan type checked for statutory deductibility
                    </span>
                  </div>

                  {/* 1. Education Loan Interest u/s 80E */}
                  <CurrencyInput
                    label="Education Loan Interest Paid (Self, Spouse, or Children)"
                    section="Sec 80E"
                    badge="100% Uncapped · 8 Yrs"
                    value={payload.deductions.sec_80e}
                    hint="Old Regime deduction on interest component only (principal is not deductible u/s 80E)."
                    eli5="Every rupee of interest paid to a bank or notified financial institution for higher education (in India or abroad) is 100% deductible with NO upper rupee cap for up to 8 consecutive years in the Old Regime!"
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        deductions: { ...p.deductions, sec_80e: v },
                      }))
                    }
                  />

                  {/* 2. Car / Two-Wheeler Loan Selector */}
                  <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                        Do you have a Car or Two-Wheeler Loan?
                      </span>
                      <Eli5Tooltip
                        term="Car & EV Loan Tax Rules"
                        section="Sec 80EEB / 37"
                        explanation="Personal petrol/diesel car loans have ₹0 tax benefit for salaried employees. Electric Vehicle loans sanctioned between Apr 2019 & Mar 2023 get up to ₹1.5L u/s 80EEB, and business vehicles get expense/depreciation under regular ITR-3!"
                      />
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {CAR_LOAN_OPTIONS.map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => {
                            setCarLoanKind(opt.id);
                            if (opt.id !== 'ev_80eeb') {
                              onChangePayload((p) => ({ ...p, deductions: { ...p.deductions, sec_80eeb: 0 } }));
                            }
                          }}
                          className={`rounded-full px-3 py-1.5 text-xs font-semibold border transition-colors cursor-pointer ${
                            carLoanKind === opt.id
                              ? 'border-emerald-600 bg-emerald-600 text-white'
                              : 'border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-stone-700 dark:text-slate-300'
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>

                    {carLoanKind === 'ev_80eeb' && (
                      <CurrencyInput
                        label="Electric Vehicle (EV) Loan Interest u/s 80EEB"
                        section="Sec 80EEB"
                        maxCap={150000}
                        value={payload.deductions.sec_80eeb || 0}
                        hint="Applicable in Old Regime for EV loans sanctioned between 1 Apr 2019 and 31 Mar 2023."
                        onChange={(v) =>
                          onChangePayload((p) => ({ ...p, deductions: { ...p.deductions, sec_80eeb: v } }))
                        }
                      />
                    )}
                    {carLoanKind === 'petrol_salaried' && (
                      <div className="rounded-xl bg-amber-50/80 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 p-3 text-xs text-amber-950 dark:text-amber-200">
                        <strong>Myth-Buster — ₹0 Deduction (No ITR Entry Needed):</strong> Personal petrol/diesel car or
                        bike loan EMIs are treated as personal consumption for salaried taxpayers and cannot be deducted
                        under either Old or New Regime. Leaving it out keeps your ITR 100% compliant!
                      </div>
                    )}
                    {carLoanKind === 'business_car' && (
                      <div className="rounded-xl bg-emerald-50/80 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 p-3 text-xs text-emerald-950 dark:text-emerald-200">
                        <strong>Freelance / Business Vehicle Rule:</strong> If you opt for{' '}
                        <strong>Sec 44ADA / 44AD Presumptive Taxation</strong>, all car loan interest, fuel, and
                        depreciation are already deemed covered inside your flat 50% expense allowance. If filing regular
                        books under <strong>ITR-3</strong>, actual business-use loan interest & 15% vehicle depreciation
                        are deductible u/s 36/32!
                      </div>
                    )}
                  </div>

                  {/* 3. Personal / Gold / Top-Up Loan End-Use Selector */}
                  <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                        Do you have a Personal, Gold, or Top-Up Loan? (End-Use Check)
                      </span>
                      <Eli5Tooltip
                        term="End-Use of Borrowed Funds Rule"
                        section="Sec 24(b)"
                        explanation="Tax law cares about WHERE the loan money was spent, not what the bank called the loan! A Personal/Gold loan used with bank proof to renovate or buy your house qualifies under Section 24(b)!"
                      />
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {PERSONAL_LOAN_OPTIONS.map((opt) => (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => {
                            setPersonalLoanUse(opt.id);
                            if (opt.id !== 'home_renovation') {
                              onChangePayload((p) => ({
                                ...p,
                                house_property: { ...p.house_property, renovation_loan_interest: 0 },
                              }));
                            }
                          }}
                          className={`rounded-full px-3 py-1.5 text-xs font-semibold border transition-colors cursor-pointer ${
                            personalLoanUse === opt.id
                              ? 'border-emerald-600 bg-emerald-600 text-white'
                              : 'border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-stone-700 dark:text-slate-300'
                          }`}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>

                    {personalLoanUse === 'personal_spend' && (
                      <div className="rounded-xl bg-amber-50/80 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 p-3 text-xs text-amber-950 dark:text-amber-200">
                        <strong>₹0 Tax Deduction:</strong> Personal, gold, or credit-card EMIs spent on travel, weddings,
                        medical emergencies, or gadgets have zero income tax deduction.
                      </div>
                    )}
                    {personalLoanUse === 'home_renovation' && (
                      <CurrencyInput
                        label="Personal / Gold / Top-Up Loan Interest Used for Home Repair / Renovation"
                        section="Sec 24(b)"
                        badge="End-Use Allowed!"
                        maxCap={payload.house_property.type === 'self_occupied' ? 30000 : undefined}
                        value={payload.house_property.renovation_loan_interest || 0}
                        hint="Capped at ₹30,000/yr for Self-Occupied home repair within the overall ₹2,00,000 Sec 24(b) Old Regime cap (keep invoices & bank trail!)."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            house_property: { ...p.house_property, renovation_loan_interest: v },
                          }))
                        }
                      />
                    )}
                  </div>

                  {/* 4. Collapsible First-Time Affordable Home Buyer Extra Interest u/s 80EE / 80EEA */}
                  <details className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 p-4">
                    <summary className="text-xs font-semibold text-slate-800 dark:text-slate-200 cursor-pointer">
                      First-Time Affordable Home Buyer Extra Interest u/s 80EE / 80EEA (Over & Above ₹2L Sec 24b)?
                    </summary>
                    <div className="mt-3">
                      <CurrencyInput
                        label="Additional Home Loan Interest u/s 80EE / 80EEA"
                        section="Sec 80EEA"
                        maxCap={150000}
                        value={payload.deductions.sec_80ee_80eea || 0}
                        hint="Up to ₹1,50,000 extra Old Regime deduction over ₹2L Sec 24(b) for eligible affordable housing loans sanctioned up to Mar 2022."
                        onChange={(v) =>
                          onChangePayload((p) => ({ ...p, deductions: { ...p.deductions, sec_80ee_80eea: v } }))
                        }
                      />
                    </div>
                  </details>
                </div>
              )}

              {/* Taxes Already Paid (TDS / TCS / Advance Tax) */}
              <div className="pt-4 border-t border-stone-200/80 dark:border-slate-800 space-y-3">
                <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                  Taxes Already Deducted (TDS / Form 26AS / Advance Tax)
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                  <CurrencyInput
                    label={country === 'US' ? 'Federal W-2 Withholding' : 'TDS on Salary (Form 16)'}
                    country={country}
                    value={payload.taxes_paid.tds_salary}
                    eli5="Total tax already deducted by your employer and deposited against your PAN."
                    onChange={(v) =>
                      onChangePayload((p) => ({ ...p, taxes_paid: { ...p.taxes_paid, tds_salary: v } }))
                    }
                  />
                  <CurrencyInput
                    label={country === 'US' ? '1099 Withholding' : 'Other TDS (Bank FD 194A / Freelance 194J)'}
                    country={country}
                    value={payload.taxes_paid.tds_other}
                    eli5="Check Form 26AS! Banks deduct 10% TDS on FD interest and clients deduct 10% TDS on freelance invoices."
                    onChange={(v) =>
                      onChangePayload((p) => ({ ...p, taxes_paid: { ...p.taxes_paid, tds_other: v } }))
                    }
                  />
                  <CurrencyInput
                    label="Advance Tax & TCS Paid"
                    country={country}
                    value={payload.taxes_paid.advance_tax + payload.taxes_paid.tcs}
                    eli5="Quarterly advance tax challans paid + TCS collected on foreign travel/remittances (Form 26AS Part B)."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        taxes_paid: { ...p.taxes_paid, advance_tax: v, tcs: 0 },
                      }))
                    }
                  />
                </div>
              </div>
            </section>
          )}

          {/* STEP 5: INTERACTIVE OLD VS NEW REGIME SHOWDOWN & FINAL FILING PACK */}
          {(expertMode || step === 5) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-6">
              {/* Winner Banner */}
              <div className="rounded-2xl bg-slate-900 dark:bg-emerald-950/70 border border-slate-800 dark:border-emerald-700/60 p-6 text-white">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 border border-emerald-400/40 px-3 py-0.5 text-xs font-semibold text-emerald-300 mb-2">
                      <Sparkles className="w-3.5 h-3.5" />
                      <span>Optimal Regime Verdict · {calculation.assessment_year}</span>
                    </div>
                    <h2 className="font-serif text-2xl sm:text-3xl text-white">
                      {calculation.recommendation_summary}
                    </h2>
                    {calculation.new_regime.marginal_relief > 0 && (
                      <div className="mt-2 inline-flex items-center gap-1.5 rounded-xl bg-amber-400/15 border border-amber-300/40 px-3 py-1 text-xs text-amber-200">
                        <ShieldAlert className="w-4 h-4 text-amber-300" />
                        <span>
                          <strong>Marginal Relief Active:</strong> Saved you{' '}
                          {formatMoney(calculation.new_regime.marginal_relief, country)} because income slightly crossed
                          the Sec 87A threshold!
                        </span>
                      </div>
                    )}
                  </div>
                  <div className="text-left sm:text-right">
                    <div className="text-xs uppercase tracking-wider text-slate-400">
                      {bestResult.refund_due > 0 ? 'Net Refund Due to Bank' : 'Net Balance Tax Payable'}
                    </div>
                    <div
                      className={`text-3xl font-mono font-bold tabular-nums ${
                        bestResult.refund_due > 0 ? 'text-emerald-400' : 'text-amber-300'
                      }`}
                    >
                      {bestResult.refund_due > 0
                        ? `+${formatMoney(bestResult.refund_due, country)}`
                        : formatMoney(bestResult.net_tax_payable, country)}
                    </div>
                    <div className="text-xs text-slate-400 mt-0.5">
                      Effective Tax Rate: {bestResult.effective_tax_rate_pct}%
                    </div>
                  </div>
                </div>
              </div>

              {/* Side-by-Side Rupee Waterfall Table */}
              <div className="overflow-x-auto rounded-2xl border border-stone-200 dark:border-slate-800">
                <table className="w-full text-sm text-left">
                  <thead className="bg-[#F4F2EC] dark:bg-slate-950 text-xs uppercase tracking-wider text-stone-600 dark:text-slate-400">
                    <tr>
                      <th className="py-3.5 px-4">Computation Line Item</th>
                      <th className="py-3.5 px-4 text-right">
                        {country === 'US' ? 'Standard Deduction' : 'New Regime (115BAC)'}
                        {(calculation.recommended_regime === 'new' || calculation.recommended_regime === 'standard') && (
                          <span className="ml-1.5 px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[10px]">
                            WINNER
                          </span>
                        )}
                      </th>
                      <th className="py-3.5 px-4 text-right">
                        {country === 'US' ? 'Schedule A Itemized' : 'Old Regime'}
                        {(calculation.recommended_regime === 'old' || calculation.recommended_regime === 'itemized') && (
                          <span className="ml-1.5 px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[10px]">
                            WINNER
                          </span>
                        )}
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-200/80 dark:divide-slate-800 font-mono text-xs sm:text-sm tabular-nums">
                    <tr>
                      <td className="py-3 px-4 font-sans font-medium text-slate-800 dark:text-slate-200">
                        Gross Total Income
                      </td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.new_regime.gross_total_income, country)}</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.old_regime.gross_total_income, country)}</td>
                    </tr>
                    <tr>
                      <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                        Less: Standard Deduction & Exemptions (HRA / 24b)
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -{formatMoney(calculation.new_regime.standard_deduction + calculation.new_regime.exemptions_total, country)}
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -{formatMoney(calculation.old_regime.standard_deduction + calculation.old_regime.exemptions_total, country)}
                      </td>
                    </tr>
                    <tr>
                      <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                        Less: Chapter VI-A Deductions (80CCD(2) / 80C / 80D)
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -{formatMoney(calculation.new_regime.chapter_via_deductions, country)}
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -{formatMoney(calculation.old_regime.chapter_via_deductions, country)}
                      </td>
                    </tr>
                    <tr className="bg-stone-50/80 dark:bg-slate-900/50 font-semibold">
                      <td className="py-3 px-4 font-sans text-slate-900 dark:text-white">
                        Net Taxable Income (Normal + Special Rate)
                      </td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.new_regime.total_taxable_income, country)}</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.old_regime.total_taxable_income, country)}</td>
                    </tr>
                    <tr>
                      <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">Normal Slab Tax</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.new_regime.slab_tax, country)}</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.old_regime.slab_tax, country)}</td>
                    </tr>
                    {(calculation.new_regime.special_rate_tax > 0 || calculation.old_regime.special_rate_tax > 0) && (
                      <tr>
                        <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                          Special Rate Tax (STCG 20% / LTCG 12.5% / Crypto 30%)
                        </td>
                        <td className="py-3 px-4 text-right">{formatMoney(calculation.new_regime.special_rate_tax, country)}</td>
                        <td className="py-3 px-4 text-right">{formatMoney(calculation.old_regime.special_rate_tax, country)}</td>
                      </tr>
                    )}
                    {country === 'IN' && (
                      <tr>
                        <td className="py-3 px-4 font-sans text-emerald-700 dark:text-emerald-400 flex items-center gap-1.5">
                          <span>Less: Sec 87A Rebate & Marginal Relief</span>
                          <Eli5Tooltip
                            term="Sec 87A & Marginal Relief"
                            explanation="Up to ₹60,000 rebate makes normal income up to ₹12L tax-free in AY 2026-27. If you earn ₹12.15L, Marginal Relief caps slab tax at ₹15,000!"
                          />
                        </td>
                        <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                          -{formatMoney(calculation.new_regime.rebate_87a + calculation.new_regime.marginal_relief, country)}
                        </td>
                        <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                          -{formatMoney(calculation.old_regime.rebate_87a + calculation.old_regime.marginal_relief, country)}
                        </td>
                      </tr>
                    )}
                    {country === 'IN' && (
                      <tr>
                        <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                          Add: Surcharge + 4% Health & Education Cess
                        </td>
                        <td className="py-3 px-4 text-right">
                          {formatMoney(calculation.new_regime.surcharge + calculation.new_regime.cess, country)}
                        </td>
                        <td className="py-3 px-4 text-right">
                          {formatMoney(calculation.old_regime.surcharge + calculation.old_regime.cess, country)}
                        </td>
                      </tr>
                    )}
                    <tr className="bg-stone-100/90 dark:bg-slate-800/80 font-bold text-slate-900 dark:text-white">
                      <td className="py-3.5 px-4 font-sans">Total Tax Liability</td>
                      <td className="py-3.5 px-4 text-right">{formatMoney(calculation.new_regime.total_tax_liability, country)}</td>
                      <td className="py-3.5 px-4 text-right">{formatMoney(calculation.old_regime.total_tax_liability, country)}</td>
                    </tr>
                    <tr>
                      <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                        Less: Total Taxes Paid (TDS / TCS / Advance Tax)
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -{formatMoney(calculation.new_regime.taxes_paid_total, country)}
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -{formatMoney(calculation.old_regime.taxes_paid_total, country)}
                      </td>
                    </tr>
                    <tr className="font-bold">
                      <td className="py-3.5 px-4 font-sans text-slate-900 dark:text-white">
                        Final Refund (+) / Balance Tax Payable (-)
                      </td>
                      <td
                        className={`py-3.5 px-4 text-right ${
                          calculation.new_regime.refund_due > 0
                            ? 'text-emerald-700 dark:text-emerald-400'
                            : 'text-amber-700 dark:text-amber-400'
                        }`}
                      >
                        {calculation.new_regime.refund_due > 0
                          ? `+${formatMoney(calculation.new_regime.refund_due, country)} Refund`
                          : `${formatMoney(calculation.new_regime.net_tax_payable, country)} Due`}
                      </td>
                      <td
                        className={`py-3.5 px-4 text-right ${
                          calculation.old_regime.refund_due > 0
                            ? 'text-emerald-700 dark:text-emerald-400'
                            : 'text-amber-700 dark:text-amber-400'
                        }`}
                      >
                        {calculation.old_regime.refund_due > 0
                          ? `+${formatMoney(calculation.old_regime.refund_due, country)} Refund`
                          : `${formatMoney(calculation.old_regime.net_tax_payable, country)} Due`}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>

              {/* Auto-Selected ITR Form Card + 1-Click JSON Download */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-5 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-mono uppercase tracking-wider text-stone-500 dark:text-slate-400">
                      Auto-Selected Return Form
                    </span>
                    <span className="rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-3 py-0.5 text-xs font-mono font-bold">
                      {calculation.itr_form.recommended}
                    </span>
                  </div>
                  <div className="text-sm font-bold text-slate-900 dark:text-white">{calculation.itr_form.title}</div>
                  <ul className="space-y-1 text-xs text-stone-600 dark:text-slate-300">
                    {calculation.itr_form.reasons.map((r: string, idx: number) => (
                      <li key={idx} className="flex items-start gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                        <span>{r}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Final Export Actions */}
                <div className="rounded-2xl border border-emerald-300/80 dark:border-emerald-800/70 bg-emerald-50/50 dark:bg-emerald-950/30 p-5 flex flex-col justify-between gap-4 no-print">
                  <div>
                    <div className="text-sm font-bold text-slate-900 dark:text-white mb-1">
                      Ready-to-Upload Filing Pack
                    </div>
                    <p className="text-xs text-stone-600 dark:text-slate-300">
                      Choose your filing regime below and export your portal-compatible JSON for{' '}
                      <code className="font-mono">eportal.incometax.gov.in</code>:
                    </p>
                    <div className="mt-3 inline-flex rounded-full border border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-900 p-0.5">
                      <button
                        type="button"
                        onClick={() => setChosenRegimeOverride('new')}
                        className={`rounded-full px-3 py-1 text-xs font-semibold cursor-pointer ${
                          activeRegimeChoice === 'new'
                            ? 'bg-emerald-600 text-white'
                            : 'text-stone-600 dark:text-slate-400'
                        }`}
                      >
                        {country === 'US' ? 'Standard' : 'New Regime'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setChosenRegimeOverride('old')}
                        className={`rounded-full px-3 py-1 text-xs font-semibold cursor-pointer ${
                          activeRegimeChoice === 'old'
                            ? 'bg-emerald-600 text-white'
                            : 'text-stone-600 dark:text-slate-400'
                        }`}
                      >
                        {country === 'US' ? 'Itemized' : 'Old Regime'}
                      </button>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={exportingJson}
                      onClick={handleDownloadItrJson}
                      className="inline-flex items-center gap-2 rounded-full bg-slate-900 hover:bg-slate-800 dark:bg-emerald-500 dark:hover:bg-emerald-400 text-white dark:text-slate-950 px-4 py-2.5 text-xs font-bold shadow-sm transition-colors cursor-pointer"
                    >
                      <Download className="w-4 h-4" />
                      <span>
                        {exportingJson
                          ? 'Generating JSON...'
                          : `1-Click Download ${calculation.itr_form.recommended} JSON`}
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={() => window.print()}
                      className="inline-flex items-center gap-1.5 rounded-full border border-stone-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2.5 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-slate-500 cursor-pointer"
                    >
                      <Printer className="w-3.5 h-3.5" />
                      <span>Print Summary</span>
                    </button>
                  </div>
                </div>
              </div>

              {jsonPreview && (
                <details open className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-slate-950 p-4 text-slate-100 no-print">
                  <summary className="text-xs font-mono font-semibold text-emerald-400 cursor-pointer">
                    Downloaded Portal ITR JSON Preview (Ready for eportal Offline Upload)
                  </summary>
                  <pre className="mt-3 max-h-56 overflow-auto text-[11px] font-mono text-slate-300">{jsonPreview}</pre>
                </details>
              )}

              {/* 5-Step e-Verification Checklist */}
              <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-5">
                <div className="flex items-center gap-2 mb-3">
                  <FileCheck2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                    5-Step Portal Upload & Aadhaar OTP e-Verification Checklist
                  </h3>
                </div>
                <div className="space-y-2">
                  {[
                    'Cross-verify AIS & Form 26AS savings/FD interest and TDS entries match this computation.',
                    'Log in to eportal.incometax.gov.in → e-File → File Income Tax Return → Select AY & Mode: Offline.',
                    `Upload your downloaded ${calculation.itr_form.recommended} JSON file and confirm green validation.`,
                    'Ensure primary bank account shows "Validated & EVC Enabled" for direct refund credit.',
                    'Complete Aadhaar OTP e-Verification within 30 days and save your ITR-V Acknowledgement PDF!',
                  ].map((item, idx) => (
                    <label
                      key={idx}
                      className="flex items-start gap-2.5 text-xs text-stone-700 dark:text-slate-300 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={Boolean(checkedSteps[idx])}
                        onChange={(e) => setCheckedSteps((prev) => ({ ...prev, [idx]: e.target.checked }))}
                        className="mt-0.5 rounded accent-emerald-600"
                      />
                      <span className={checkedSteps[idx] ? 'line-through text-stone-400' : ''}>{item}</span>
                    </label>
                  ))}
                </div>
              </div>
            </section>
          )}

          {/* Bottom Step Navigation Buttons */}
          {!expertMode && (
            <div className="flex items-center justify-between pt-1 no-print">
              <button
                type="button"
                disabled={step === 1}
                onClick={() => setStep((s) => Math.max(1, s - 1))}
                className="inline-flex items-center gap-2 rounded-full border border-stone-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-5 py-2.5 text-xs font-semibold text-slate-700 dark:text-slate-200 disabled:opacity-40 cursor-pointer"
              >
                <ArrowLeft className="w-4 h-4" />
                <span>Previous Step</span>
              </button>
              {step < 5 && (
                <button
                  type="button"
                  onClick={() => setStep((s) => Math.min(5, s + 1))}
                  className="inline-flex items-center gap-2 rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-6 py-2.5 text-xs font-bold shadow-sm cursor-pointer"
                >
                  <span>Continue to {WIZARD_STEPS[step]?.title}</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              )}
            </div>
          )}
        </div>

        {/* RIGHT STICKY LIVE SCOREBOARD */}
        <aside className="lg:col-span-4 lg:sticky lg:top-36 space-y-4">
          <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/90 p-5 shadow-editorial space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase tracking-widest text-stone-500 dark:text-slate-400">
                Live Regime Meter
              </span>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-stone-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                {isCalculating ? 'Updating...' : calculation.itr_form.recommended}
              </span>
            </div>

            {/* Two Regime Mini Cards */}
            <div className="grid grid-cols-2 gap-2.5">
              <div
                className={`rounded-2xl p-3.5 border ${
                  calculation.recommended_regime === 'new' || calculation.recommended_regime === 'standard'
                    ? 'border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/40'
                    : 'border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50'
                }`}
              >
                <div className="text-[11px] font-semibold text-stone-600 dark:text-slate-300">
                  {country === 'US' ? 'Standard' : 'New Regime'}
                </div>
                <div className="text-lg font-mono font-bold text-slate-900 dark:text-white mt-1 tabular-nums">
                  {formatMoney(calculation.new_regime.total_tax_liability, country)}
                </div>
                <div className="text-[10px] text-emerald-700 dark:text-emerald-400 mt-0.5">
                  Eff. {calculation.new_regime.effective_tax_rate_pct}%
                </div>
              </div>

              <div
                className={`rounded-2xl p-3.5 border ${
                  calculation.recommended_regime === 'old' || calculation.recommended_regime === 'itemized'
                    ? 'border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/40'
                    : 'border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50'
                }`}
              >
                <div className="text-[11px] font-semibold text-stone-600 dark:text-slate-300">
                  {country === 'US' ? 'Itemized' : 'Old Regime'}
                </div>
                <div className="text-lg font-mono font-bold text-slate-900 dark:text-white mt-1 tabular-nums">
                  {formatMoney(calculation.old_regime.total_tax_liability, country)}
                </div>
                <div className="text-[10px] text-stone-500 dark:text-slate-400 mt-0.5">
                  Eff. {calculation.old_regime.effective_tax_rate_pct}%
                </div>
              </div>
            </div>

            {/* Savings Callout */}
            <div className="rounded-2xl bg-emerald-600 dark:bg-emerald-500 text-white dark:text-slate-950 p-4">
              <div className="text-[11px] uppercase tracking-wider font-semibold opacity-90">
                Automatic Regime Savings
              </div>
              <div className="text-2xl font-mono font-bold tabular-nums mt-0.5">
                {formatMoney(calculation.net_savings, country)}
              </div>
              <div className="text-xs opacity-90 mt-1">
                {bestResult.refund_due > 0
                  ? `Estimated Refund: ${formatMoney(bestResult.refund_due, country)}`
                  : `Balance Payable: ${formatMoney(bestResult.net_tax_payable, country)}`}
              </div>
            </div>

            {/* Slab Breakdown Bars */}
            <div className="space-y-2 pt-2 border-t border-stone-200/80 dark:border-slate-800">
              <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                {country === 'US' ? 'Federal Bracket Breakdown' : 'Winning Regime Slab Breakdown'}
              </div>
              <div className="space-y-1.5">
                {bestResult.slab_breakdown.map((s: SlabItem, i: number) => (
                  <div key={i} className="flex items-center justify-between text-xs">
                    <span className="text-stone-500 dark:text-slate-400 truncate pr-2">
                      {s.range} ({s.rate_pct}%)
                    </span>
                    <span className="font-mono font-medium text-slate-800 dark:text-slate-200 tabular-nums">
                      {formatMoney(s.tax, country)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <button
              type="button"
              onClick={() => onNavigateTab('optimizer')}
              className="w-full rounded-full border border-emerald-600/40 bg-emerald-50 dark:bg-emerald-950/40 py-2 text-xs font-semibold text-emerald-800 dark:text-emerald-300 hover:bg-emerald-100 transition-colors cursor-pointer no-print"
            >
              Simulate Extra Tax Savings & LTCG Harvesting →
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
};
