import React, { useEffect, useState } from 'react';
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
  CountryCode,
  DocumentParseResponse,
  EntityType,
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

interface SituationOption {
  id: string;
  title: string;
  subtitle: string;
  icon: React.FC<{ className?: string }>;
}

const ENTITY_OPTIONS_BY_COUNTRY: Record<CountryCode, { id: EntityType; label: string; sub: string }[]> = {
  AU: [
    { id: 'individual', label: 'Individual / Employee', sub: 'myTax · Stage 3' },
    { id: 'sole_trader', label: 'Sole Trader (ABN)', sub: 'SBITO 16% + IAWO' },
    { id: 'company', label: 'Pty Ltd Company', sub: '25% BRE / 30% NAT 0656' },
    { id: 'partnership_trust', label: 'Partnership / Trust', sub: 'Flow-through' },
  ],
  IN: [
    { id: 'individual', label: 'Individual / Salaried', sub: 'ITR-1 / ITR-2' },
    { id: 'sole_proprietor_presumptive', label: 'Sole Prop / 44ADA', sub: 'ITR-3 / ITR-4' },
    { id: 'partnership_firm', label: 'Partnership / LLP', sub: 'ITR-5 (30% + 40b)' },
    { id: 'domestic_company', label: 'Domestic Company', sub: 'ITR-6 (22% 115BAA)' },
  ],
  US: [
    { id: 'individual', label: 'Individual (W-2 / 1099)', sub: 'Form 1040' },
    { id: 'sole_proprietor', label: 'Sole Proprietor', sub: 'Schedule C + SE + QBI' },
    { id: 'partnership', label: 'Partnership / LLC', sub: 'Form 1065 + K-1' },
    { id: 's_corp', label: 'S-Corp (1120-S)', sub: 'Officer W-2 + K-1' },
    { id: 'c_corp', label: 'C-Corp (Form 1120)', sub: '21% Flat Corporate' },
  ],
};

const LIFE_SITUATIONS_BY_COUNTRY: Record<CountryCode, SituationOption[]> = {
  AU: [
    { id: 'salary', title: 'Salaried Job (STP Income Statement)', subtitle: 'PAYG withheld, 12% Super Guarantee & HELP', icon: Briefcase },
    { id: 'dividends', title: 'Bank Interest & ASX Franked Dividends', subtitle: 'Refundable Div 207 franking credits', icon: Landmark },
    { id: 'wfh', title: 'WFH (70c/hr) & Work Car (88c/km)', subtitle: 'PCG 2023/1 fixed-rate & up to 5,000 km', icon: Car },
    { id: 'stocks', title: 'ASX / Property Capital Gains', subtitle: '50% CGT discount u/s Div 115 (>=12m held)', icon: TrendingUp },
    { id: 'super', title: 'Personal Super & HELP Debt', subtitle: 's 290-170 Notice of Intent & FY25-26 marginal HELP', icon: Award },
    { id: 'hospital', title: 'Private Hospital Cover (MLS Check)', subtitle: 'Avoid 1%–1.5% Medicare Levy Surcharge > A$101k', icon: HeartPulse },
    { id: 'sole_trader', title: 'Sole Trader ABN & < A$20k IAWO', subtitle: '16% Small Business Offset (SBITO) up to A$1,000', icon: Building2 },
    { id: 'company', title: 'Pty Ltd Company (25% BRE)', subtitle: 'NAT 0656 Base Rate Entity vs 30% corporate rate', icon: Layers },
  ],
  IN: [
    { id: 'salary', title: 'Salaried Job (Form 16)', subtitle: 'Monthly paycheck, HRA, Standard Deduction & EPF', icon: Briefcase },
    { id: 'interest', title: 'Savings & Bank FD Interest', subtitle: 'Interest reported in AIS + 80TTA/80TTB shield', icon: Landmark },
    { id: 'rent', title: 'Paying House Rent (HRA / 80GG)', subtitle: 'Monthly rent to landlord or parents (can be claimed WITH a Home Loan!)', icon: KeyRound },
    { id: 'homeloan', title: 'Home Loan / Property (Sec 24b & 80C)', subtitle: 'Self-occupied or Let-Out flat EMI & pre-construction interest', icon: Home },
    { id: 'loans', title: 'Education, Car / EV, or Personal Loans', subtitle: 'Uncapped 80E Education loan, ₹1.5L 80EEB EV loan & Car/Personal loan check', icon: GraduationCap },
    { id: 'stocks', title: 'Stocks & Mutual Funds', subtitle: 'Zerodha/Groww/CAMS STCG 20% & ₹1.25L tax-free LTCG', icon: TrendingUp },
    { id: 'crypto', title: 'Crypto / Web3 (VDA)', subtitle: 'Flat 30% u/s 115BBH + 1% 194S TDS reconciliation', icon: Coins },
    { id: 'freelance', title: 'Freelance / Consulting', subtitle: 'Pay tax on just 50% of receipts via Sec 44ADA!', icon: Building2 },
    { id: 'foreign', title: 'US RSUs / Foreign Stocks', subtitle: 'Tech RSUs, Schedule FA disclosure & Form 67 DTAA credit', icon: Globe2 },
    { id: 'parents', title: 'Health Insurance & Parents', subtitle: 'Up to ₹50,000 Senior Citizen Parents 80D deduction', icon: HeartPulse },
  ],
  US: [
    { id: 'salary', title: 'W-2 Salaried Employment', subtitle: 'Box 1/3/5 wages, Federal Withholding & CTC', icon: Briefcase },
    { id: 'freelance', title: '1099-NEC / Schedule C Freelance', subtitle: 'SE tax, 50% SE deduction & 20% QBI (§ 199A)', icon: Building2 },
    { id: 'retirement', title: '401(k), HSA & Traditional IRA', subtitle: 'Pre-tax $23.5k/$24.5k 401(k) & triple-tax-free HSA', icon: Award },
    { id: 'stocks', title: 'Stocks & Crypto (Form 1099-B)', subtitle: '0%/15%/20% LTCG brackets & $3,000 loss offset', icon: TrendingUp },
    { id: 'interest', title: 'Interest & Qualified Dividends', subtitle: 'Form 1099-INT & Form 1099-DIV', icon: Landmark },
    { id: 'scorp', title: 'S-Corp / Partnership / C-Corp', subtitle: 'Form 1120-S Officer W-2 + K-1 or 21% Form 1120', icon: Layers },
  ],
};

const WIZARD_STEPS = [
  { num: 1, title: 'Life Interview', sub: 'Entity & year in 30s' },
  { num: 2, title: 'Smart Doc Scan', sub: 'Upload or sample scan' },
  { num: 3, title: 'Income Walkthrough', sub: 'Wages, CG & Business' },
  { num: 4, title: 'Deductions & Paid', sub: 'Shields & Withholding' },
  { num: 5, title: 'Showdown & Export', sub: 'Review & Portal JSON' },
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

const VALID_AYS: AssessmentYear[] = ['2026-27', '2025-26', '2024-25', '2027-28', '2025', '2026'];

const STEP2_PILLS_BY_COUNTRY: Record<CountryCode, { id: KnowHowDocId; label: string }[]> = {
  AU: [
    { id: 'ato_prefill', label: 'ATO Pre-Fill & STP' },
    { id: 'ato_noa', label: 'ATO Notice of Assessment' },
    { id: 'ato_bas', label: 'OSfB BAS & PAYG' },
  ],
  IN: [
    { id: 'ais', label: 'AIS / TIS (Insight)' },
    { id: 'form26as', label: 'Form 26AS (TRACES)' },
    { id: 'form16', label: 'Form 16 (Current / Ex-Employer)' },
    { id: 'past_itr', label: 'Past ITR JSON' },
    { id: 'broker_cg', label: 'Stock / RSU P&L' },
  ],
  US: [
    { id: 'irs_transcript', label: 'IRS Transcript (ID.me)' },
    { id: 'form_w2', label: 'Form W-2' },
    { id: 'form_1099', label: '1099-NEC / INT / B' },
    { id: 'form_1120s', label: 'S-Corp 1120-S & K-1' },
  ],
};

function asWizardRec(v: unknown): Record<string, unknown> {
  return v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : {};
}

function asWizardNum(v: unknown): number {
  return typeof v === 'number' && Number.isFinite(v) ? v : 0;
}

function stripRootKeys(p: TaxPayload, keys: string[]): TaxPayload {
  const clone: Record<string, unknown> = { ...asWizardRec(p) };
  for (let i = 0; i < keys.length; i += 1) {
    delete clone[keys[i]];
  }
  return clone as unknown as TaxPayload;
}

export const GuidedWizard: React.FC<GuidedWizardProps> = ({
  payload,
  onChangePayload,
  calculation,
  isCalculating,
  selectedSituations,
  onToggleSituation,
  onNavigateTab,
}) => {
  const country = payload.country;
  const prof = payload.taxpayer_profile ?? {};
  const sal = payload.salary ?? {};
  const hp = payload.house_property ?? {};
  const bp = payload.business_profession ?? {};
  const cg = payload.capital_gains ?? {};
  const oi = payload.other_income ?? {};
  const ded = payload.deductions ?? {};
  const tp = payload.taxes_paid ?? {};
  const ciRec = asWizardRec(payload.company_income);
  const bizRec = asWizardRec(payload.business);
  const incRec = asWizardRec(payload.income);
  const rawPayloadRec = asWizardRec(payload);
  const otherSrcRec = asWizardRec(payload.other_sources);
  const entityType: EntityType = payload.entity_type || prof.entity_type || bp.entity_type || 'individual';

  const [step, setStep] = useState<number>(1);
  const [expertMode, setExpertMode] = useState<boolean>(false);
  const [docParsing, setDocParsing] = useState<boolean>(false);
  const [parsedDoc, setParsedDoc] = useState<DocumentParseResponse | null>(null);
  const [pasteText, setPasteText] = useState<string>('');
  const [docPassword, setDocPassword] = useState<string>('');
  const [showDocPassword, setShowDocPassword] = useState<boolean>(false);
  const [lastUploadedFile, setLastUploadedFile] = useState<File | undefined>(undefined);
  const [knowHowOpen, setKnowHowOpen] = useState<boolean>(false);
  const [knowHowDoc, setKnowHowDoc] = useState<KnowHowDocId>(
    country === 'AU' ? 'ato_prefill' : country === 'US' ? 'irs_transcript' : 'ais'
  );
  const [wizardDragOver, setWizardDragOver] = useState<boolean>(false);
  const [chosenRegimeOverride, setChosenRegimeOverride] = useState<'new' | 'old' | null>(null);
  const [exportingJson, setExportingJson] = useState<boolean>(false);
  const [jsonPreview, setJsonPreview] = useState<string | null>(null);
  const [checkedSteps, setCheckedSteps] = useState<Record<number, boolean>>({ 0: true });
  const [carLoanKind, setCarLoanKind] = useState<'none' | 'ev_80eeb' | 'petrol_salaried' | 'business_car'>('none');
  const [personalLoanUse, setPersonalLoanUse] = useState<'none' | 'personal_spend' | 'home_renovation'>('none');

  useEffect(() => {
    setChosenRegimeOverride(null);
    setParsedDoc(null);
    setJsonPreview(null);
    setPasteText('');
    setDocPassword('');
    setLastUploadedFile(undefined);
    setKnowHowOpen(false);
    setKnowHowDoc(country === 'AU' ? 'ato_prefill' : country === 'US' ? 'irs_transcript' : 'ais');
    setCheckedSteps({ 0: true });
    setStep(1);
    setCarLoanKind('none');
    setPersonalLoanUse('none');
  }, [country]);

  useEffect(() => {
    setChosenRegimeOverride(null);
    setJsonPreview(null);
  }, [entityType]);

  const bothRentAndHomeLoan =
    country === 'IN' &&
    ((selectedSituations.includes('rent') && selectedSituations.includes('homeloan')) ||
      ((sal.rent_paid ?? 0) > 0 &&
        ((hp.home_loan_interest ?? 0) > 0 || (hp.pre_construction_interest_total ?? 0) > 0)));

  const activeRegimeChoice: 'new' | 'old' =
    country === 'AU'
      ? 'new'
      : chosenRegimeOverride ||
        (calculation.recommended_regime === 'old' || calculation.recommended_regime === 'itemized'
          ? 'old'
          : 'new');

  // Live HRA helper preview
  const grossSalVal = sal.gross_salary ?? 0;
  const explicitBasicPreview =
    (sal.basic_plus_da ?? 0) > 0
      ? (sal.basic_plus_da ?? 0)
      : (sal.basic_salary ?? 0) + (sal.dearness_allowance ?? 0);
  const basic = explicitBasicPreview > 0 ? explicitBasicPreview : Math.round(grossSalVal * 0.5);
  const hraActual = sal.hra_received ?? 0;
  const rentPaidVal = sal.rent_paid ?? 0;
  const rentMinus10 = Math.max(0, rentPaidVal - Math.round(basic * 0.1));
  const pctBasic = Math.round(basic * (sal.is_metro ? 0.5 : 0.4));
  const computedHraExemption =
    hraActual > 0 && rentPaidVal > 0 ? Math.min(hraActual, rentMinus10, pctBasic) : 0;

  // Property CII Indexation preview
  const propSale = cg.property_sale_consideration ?? 0;
  const propCost = cg.property_purchase_cost ?? 0;
  const buyCii = CII_TABLE[cg.property_purchase_fy ?? '2018-19'] || 280;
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
        prof.pan,
        country
      );
      setParsedDoc(result);
    } finally {
      setDocParsing(false);
    }
  };

  const applyExtractedFields = () => {
    if (!parsedDoc?.mapped_tax_payload) return;
    const mapped = parsedDoc.mapped_tax_payload;
    const candidateAy = String(mapped.assessment_year || parsedDoc.assessment_year || '')
      .replace(/^(?:AY|FY|TY)\s*/i, '')
      .trim();
    const matchedAy = VALID_AYS.find((a: AssessmentYear) => a === candidateAy);
    onChangePayload((prev) => ({
      ...prev,
      country: mapped.country || prev.country,
      entity_type: mapped.entity_type || prev.entity_type,
      assessment_year: matchedAy || prev.assessment_year,
      taxpayer_profile: { ...(prev.taxpayer_profile ?? {}), ...(mapped.taxpayer_profile ?? {}) },
      salary: { ...(prev.salary ?? {}), ...(mapped.salary ?? {}) },
      house_property: { ...(prev.house_property ?? {}), ...(mapped.house_property ?? {}) },
      business_profession: { ...(prev.business_profession ?? {}), ...(mapped.business_profession ?? {}) },
      capital_gains: { ...(prev.capital_gains ?? {}), ...(mapped.capital_gains ?? {}) },
      other_income: { ...(prev.other_income ?? {}), ...(mapped.other_income ?? {}) },
      deductions: { ...(prev.deductions ?? {}), ...(mapped.deductions ?? {}) },
      taxes_paid: { ...(prev.taxes_paid ?? {}), ...(mapped.taxes_paid ?? {}) },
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
      : country === 'AU' || entityType === 'domestic_company' || entityType === 'partnership_firm'
      ? calculation.selected_regime_result || calculation.new_regime
      : calculation.new_regime;

  const entityOptions = ENTITY_OPTIONS_BY_COUNTRY[country] || ENTITY_OPTIONS_BY_COUNTRY.IN;
  const situations = LIFE_SITUATIONS_BY_COUNTRY[country] || LIFE_SITUATIONS_BY_COUNTRY.IN;
  const step2Pills = STEP2_PILLS_BY_COUNTRY[country] || STEP2_PILLS_BY_COUNTRY.IN;
  const isAuBusiness = country === 'AU' && entityType !== 'individual';
  const isUsBusiness = country === 'US' && entityType !== 'individual';
  const isInBusiness = country === 'IN' && entityType !== 'individual';

  const heroBadge =
    country === 'AU'
      ? `AU FY ${payload.assessment_year} · ATO Stage 3 · Individual, Sole Trader & Company`
      : country === 'US'
      ? `US TY ${payload.assessment_year} · IRS Form 1040 / 1120-S · OBBBA`
      : `${payload.assessment_year} · Zero Jargon Guided ITR-1 to ITR-6`;

  const heroPhrase =
    country === 'AU'
      ? 'every Australian dollar explained.'
      : country === 'US'
      ? 'every tax dollar explained.'
      : 'every rupee explained.';

  return (
    <div className="space-y-6">
      {/* Editorial Hero Strip */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200/80 dark:border-emerald-800/60 px-3 py-1 text-xs font-semibold text-emerald-800 dark:text-emerald-300 mb-3">
              <Sparkles className="w-3.5 h-3.5" />
              <span>{heroBadge}</span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl lg:text-[42px] leading-[1.08] tracking-tight text-slate-900 dark:text-white">
              File with calm certainty —{' '}
              <span className="italic text-emerald-700 dark:text-emerald-400">{heroPhrase}</span>
            </h1>
            <p className="mt-2.5 text-sm sm:text-base text-stone-600 dark:text-slate-300">
              {country === 'AU'
                ? 'Answer plain-English questions or upload STP/ATO Pre-Fill. Computes Stage 3 brackets, LITO, 2% Medicare Levy & MLS, marginal HELP, 50% CGT discount, franking credits, SBITO, and 25% BRE company tax.'
                : country === 'US'
                ? 'Answer plain-English questions or scan Form W-2/1099-NEC. Compares Standard vs OBBBA Schedule A ($40k SALT cap), 401(k)/HSA, Schedule C/SE, 20% QBI § 199A, and S-Corp/C-Corp entities.'
                : 'Answer plain-English life questions or drop your Form 16 & AIS. We compare Old vs New Regime down to the last rupee, catch hidden deductions like 80CCD(2) Employer NPS, and export your portal-ready ITR JSON.'}
            </p>
          </div>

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
              <span>Tax Showdown & Export</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>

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

      {/* Main Two-Column Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-6">
          {/* STEP 1: ENTITY & FRIENDLY INTERVIEW */}
          {(expertMode || step === 1) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-6">
              <div>
                <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
                  Step 01 · Entity & Friendly Interview ({country})
                </span>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                  Who is filing, and what happened this tax year?
                </h2>
                <p className="text-sm text-stone-600 dark:text-slate-400 mt-1">
                  Choose your {country} taxpayer entity and tap everything that applies — we tailor plain-English schedules automatically.
                </p>
              </div>

              {/* Entity Type Selector */}
              <div className="space-y-2">
                <div className="text-xs font-semibold text-stone-600 dark:text-slate-300">
                  Taxpayer Entity Type ({country})
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {entityOptions.map((opt) => {
                    const active = entityType === opt.id;
                    return (
                      <button
                        key={opt.id}
                        type="button"
                        onClick={() =>
                          onChangePayload((p) => ({
                            ...p,
                            entity_type: opt.id,
                            taxpayer_profile: { ...(p.taxpayer_profile ?? {}), entity_type: opt.id },
                            business_profession: { ...(p.business_profession ?? {}), entity_type: opt.id },
                          }))
                        }
                        className={`rounded-2xl p-3 text-left border transition-all cursor-pointer ${
                          active
                            ? 'border-emerald-600 bg-emerald-50/80 dark:bg-emerald-950/40 dark:border-emerald-500 shadow-sm'
                            : 'border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 hover:border-stone-300'
                        }`}
                      >
                        <div className="text-xs font-bold text-slate-900 dark:text-white">{opt.label}</div>
                        <div className="text-[10px] font-mono text-stone-500 dark:text-slate-400 mt-0.5">{opt.sub}</div>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {situations.map((item) => {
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
                      {hraActual === 0 &&
                        ' (Note: When HRA received is ₹0, Section 80GG applies only if you do not own a self-occupied home.)'}
                    </p>
                  </div>
                </div>
              )}

              {/* Taxpayer Basics */}
              <div className="pt-4 border-t border-stone-200/80 dark:border-slate-800 space-y-3">
                <h3 className="text-sm font-semibold text-slate-800 dark:text-slate-200">
                  Taxpayer Profile ({country})
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                      Full / Entity Name
                    </label>
                    <input
                      type="text"
                      value={prof.name ?? ''}
                      onChange={(e) =>
                        onChangePayload((p) => ({
                          ...p,
                          taxpayer_profile: { ...(p.taxpayer_profile ?? {}), name: e.target.value },
                        }))
                      }
                      className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-white"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                      {country === 'AU' ? 'TFN / ABN (Preview)' : country === 'US' ? 'SSN / EIN (Preview)' : 'PAN Number'}
                    </label>
                    <input
                      type="text"
                      maxLength={14}
                      value={country === 'AU' ? prof.abn ?? prof.pan ?? '' : prof.pan ?? ''}
                      onChange={(e) =>
                        onChangePayload((p) => ({
                          ...p,
                          taxpayer_profile: {
                            ...(p.taxpayer_profile ?? {}),
                            pan: e.target.value.toUpperCase(),
                            abn: country === 'AU' ? e.target.value : p.taxpayer_profile?.abn,
                          },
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
                      value={prof.age ?? 30}
                      onChange={(e) => {
                        const age = Math.max(18, Number(e.target.value) || 30);
                        const age_category =
                          age >= 80 ? 'super_senior_80_plus' : age >= 60 ? 'senior_60_79' : 'below_60';
                        onChangePayload((p) => ({
                          ...p,
                          taxpayer_profile: { ...(p.taxpayer_profile ?? {}), age, age_category },
                        }));
                      }}
                      className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm font-mono text-slate-900 dark:text-white"
                    />
                  </div>
                  {country === 'AU' ? (
                    <div>
                      <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                        AU Residency Status
                      </label>
                      <select
                        value={prof.residency_status || prof.residential_status || 'resident'}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            taxpayer_profile: {
                              ...(p.taxpayer_profile ?? {}),
                              residential_status: e.target.value,
                              residency_status: e.target.value,
                            },
                          }))
                        }
                        className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-white"
                      >
                        <option value="resident">Australian Resident (Stage 3)</option>
                        <option value="non_resident">Foreign Resident (30% from A$1)</option>
                        <option value="whm">Working Holiday Maker (15%)</option>
                      </select>
                    </div>
                  ) : country === 'US' ? (
                    <div>
                      <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                        US Filing Status
                      </label>
                      <select
                        value={payload.filing_status || prof.filing_status || 'single'}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            filing_status: e.target.value,
                            taxpayer_profile: { ...(p.taxpayer_profile ?? {}), filing_status: e.target.value },
                          }))
                        }
                        className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-sm text-slate-900 dark:text-white"
                      >
                        <option value="single">Single ($15,750 / $16,100)</option>
                        <option value="mfj">Married Filing Jointly ($31,500 / $32,200)</option>
                        <option value="hoh">Head of Household ($23,625 / $24,150)</option>
                        <option value="mfs">Married Filing Separately</option>
                      </select>
                    </div>
                  ) : (
                    <div>
                      <label className="block text-xs font-medium text-stone-600 dark:text-slate-400 mb-1">
                        Residential Status
                      </label>
                      <select
                        value={prof.residential_status || 'ROR'}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            taxpayer_profile: {
                              ...(p.taxpayer_profile ?? {}),
                              residential_status: e.target.value,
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
                  )}
                </div>

                {country === 'AU' && (
                  <div className="flex flex-wrap gap-3 pt-1 text-xs">
                    <label className="inline-flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 px-3 py-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={Boolean(prof.has_private_hospital_cover)}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            taxpayer_profile: {
                              ...(p.taxpayer_profile ?? {}),
                              has_private_hospital_cover: e.target.checked,
                            },
                          }))
                        }
                        className="accent-emerald-600"
                      />
                      <span>Private Hospital Cover Held (Exempts 1%–1.5% MLS)</span>
                    </label>
                    <label className="inline-flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 px-3 py-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={Boolean(prof.has_help_debt)}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            taxpayer_profile: { ...(p.taxpayer_profile ?? {}), has_help_debt: e.target.checked },
                          }))
                        }
                        className="accent-emerald-600"
                      />
                      <span>Has HELP / HECS Study Debt (Marginal &gt; A$67k)</span>
                    </label>
                  </div>
                )}

                {country === 'US' && (
                  <div className="flex flex-wrap items-center gap-4 pt-1 text-xs">
                    <label className="inline-flex items-center gap-2">
                      <span>Qualifying Children &lt; 17 (CTC):</span>
                      <input
                        type="number"
                        min={0}
                        max={10}
                        value={prof.qualifying_children_under_17 ?? 0}
                        onChange={(e) =>
                          onChangePayload((p) => ({
                            ...p,
                            taxpayer_profile: {
                              ...(p.taxpayer_profile ?? {}),
                              qualifying_children_under_17: Math.max(0, Number(e.target.value) || 0),
                            },
                          }))
                        }
                        className="w-16 rounded-lg border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-2 py-1 font-mono"
                      />
                    </label>
                  </div>
                )}
              </div>
            </section>
          )}

          {/* STEP 2: SMART DOCUMENT DROPZONE */}
          {(expertMode || step === 2) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
                    Step 02 · Smart Document Scanner ({country})
                  </span>
                  <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                    {country === 'AU'
                      ? 'Drop ATO Pre-Fill, STP Statement, Dividend Summary, or BAS CSV'
                      : country === 'US'
                      ? 'Drop Form W-2, 1099-NEC/INT/B, IRS Transcript, or 1120-S Ledger'
                      : 'Drop Form 16, AIS, Form 26AS, or Broker Statement'}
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

              <div className="flex flex-wrap items-center gap-1.5 rounded-2xl border border-stone-200/90 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 px-3.5 py-2.5">
                <span className="text-xs font-bold text-stone-600 dark:text-slate-300 mr-1">? How to get:</span>
                {step2Pills.map((pill) => (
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
                  country={country}
                  activeDoc={knowHowDoc}
                  assessmentYear={payload.assessment_year}
                  onSelectDoc={setKnowHowDoc}
                  onClose={() => setKnowHowOpen(false)}
                />
              )}

              {country === 'IN' && (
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
              )}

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
                  {country === 'AU'
                    ? 'Supports ATO Pre-Fill JSON, STP Income Statement, BAS CSV & ATO NOA'
                    : country === 'US'
                    ? 'Supports IRS Transcript JSON, Form W-2, 1099-NEC/B & Form 1120-S CSV'
                    : 'Supports Form 16 (Part A & B), Official AIS JSON/PDF, TRACES Form 26AS, Past ITR JSON & Zerodha/CAMS P&L'}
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

              {/* 1-Click Sample Document Scans */}
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs text-stone-500 dark:text-slate-400">No file handy? Try instant scan:</span>
                {country === 'AU' ? (
                  <>
                    <button
                      type="button"
                      onClick={() =>
                        handleFileDrop(
                          undefined,
                          'ato_stp',
                          'ATO STP Tax Ready Income Statement FY 2025-26 Gross Payments: A$115,000 Super Guarantee: A$13,800 PAYG Tax Withheld: A$28,000'
                        )
                      }
                      className="rounded-full border border-stone-200 dark:border-slate-700 bg-stone-50 dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
                    >
                      Scan Sample AU STP Statement
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        handleFileDrop(
                          undefined,
                          'ato_dividend',
                          'ATO Pre-Fill ASX Franked Dividends: A$3,500 Franking Credits: A$1,500 Gross LTCG >= 12m: A$8,000'
                        )
                      }
                      className="rounded-full border border-stone-200 dark:border-slate-700 bg-stone-50 dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
                    >
                      Scan Sample AU Dividend & CGT
                    </button>
                  </>
                ) : country === 'US' ? (
                  <>
                    <button
                      type="button"
                      onClick={() =>
                        handleFileDrop(
                          undefined,
                          'form_w2',
                          'FORM W-2 2025 Box 1 Wages: $116,500 Box 3/5 Wages: $140,000 Box 12 Code D 401k: $23,500 Box 2 Federal Tax Withheld: $24,000'
                        )
                      }
                      className="rounded-full border border-stone-200 dark:border-slate-700 bg-stone-50 dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
                    >
                      Scan Sample Form W-2
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        handleFileDrop(
                          undefined,
                          'form_1099_nec',
                          'FORM 1099-NEC 2025 Box 1 Nonemployee Compensation: $30,000'
                        )
                      }
                      className="rounded-full border border-stone-200 dark:border-slate-700 bg-stone-50 dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
                    >
                      Scan Sample Form 1099-NEC
                    </button>
                  </>
                ) : (
                  <>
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
                  </>
                )}
              </div>

              <details className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 p-3.5">
                <summary className="text-xs font-semibold text-stone-700 dark:text-slate-300 cursor-pointer">
                  Or paste tax document / JSON text snippet directly
                </summary>
                <div className="mt-3 space-y-2">
                  <textarea
                    rows={3}
                    value={pasteText}
                    onChange={(e) => setPasteText(e.target.value)}
                    placeholder="Paste text from STP, W-2, 1099-NEC, Form 16, or AIS JSON..."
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
                          : 'This file is password-protected. Enter the unlock password below.'}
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
                  Step 03 · Plain-Language Income Walkthrough ({country})
                </span>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">Enter Your Income Streams</h2>
                <p className="text-sm text-stone-600 dark:text-slate-400 mt-1">
                  {country === 'AU'
                    ? 'Stage 3 thresholds, 50% CGT discount (Div 115), franking credit gross-up (Div 207), SBITO, and BRE corporate rules apply automatically.'
                    : country === 'US'
                    ? 'Box 1 401(k) pre-tax adjustment, 50% SE deduction, 20% QBI (§ 199A), and LTCG preferential rates apply automatically.'
                    : 'Standard Deduction, HRA math, July 23 capital gains split, and CII property indexation are all handled automatically.'}
                </p>
              </div>

              {country === 'AU' ? (
                <>
                  {isAuBusiness && (
                    <div className="space-y-3">
                      <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                        {entityType === 'company'
                          ? '1. Pty Ltd Company Income (NAT 0656 · 25% Base Rate Entity Check)'
                          : '1. Sole Trader / Business Income (ABN · SBITO + IAWO)'}
                      </h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                        {entityType === 'company' ? (
                          <>
                            <CurrencyInput
                              label="Trading Revenue (Active Business)"
                              section="NAT 0656"
                              country="AU"
                              value={bp.trading_income || bp.turnover || asWizardNum(ciRec.trading_revenue)}
                              hint="Active trading sales excluding GST."
                              eli5="Active sales count toward aggregated turnover (< A$50M) and keep passive income <= 80% for the 25% Base Rate Entity rate."
                              onChange={(v) =>
                                onChangePayload((p) =>
                                  stripRootKeys(
                                    {
                                      ...p,
                                      taxpayer_profile: {
                                        ...(p.taxpayer_profile ?? {}),
                                        aggregated_turnover: v,
                                      },
                                      business_profession: {
                                        ...(p.business_profession ?? {}),
                                        trading_income: v,
                                        turnover: v,
                                        aggregated_turnover: v,
                                      },
                                    },
                                    ['company_income']
                                  )
                                )
                              }
                            />
                            <CurrencyInput
                              label="Passive Interest / Rent / Unfranked Dividends"
                              section="BREPI <= 80%"
                              country="AU"
                              value={bp.passive_income || asWizardNum(ciRec.passive_interest_income) || oi.bank_interest || 0}
                              hint="If passive income <= 80% of assessable income and turnover < A$50M, 25% BRE rate applies."
                              eli5="Base Rate Entity Passive Income (BREPI) determines whether your Pty Ltd pays 25% or 30%."
                              onChange={(v) =>
                                onChangePayload((p) =>
                                  stripRootKeys(
                                    {
                                      ...p,
                                      business_profession: { ...(p.business_profession ?? {}), passive_income: v },
                                      other_income: { ...(p.other_income ?? {}), bank_interest: 0 },
                                    },
                                    ['company_income']
                                  )
                                )
                              }
                            />
                          </>
                        ) : (
                          <>
                            <CurrencyInput
                              label="ABN Gross Business Turnover (excl. GST)"
                              section="Business Sch"
                              country="AU"
                              value={
                                bp.abn_turnover ||
                                bp.turnover ||
                                asWizardNum(bizRec.abn_turnover) ||
                                asWizardNum(bizRec.turnover)
                              }
                              hint="Turnover < A$5M unlocks 16% SBITO offset (up to A$1,000)."
                              eli5="Total gross sole trader / consulting revenue reported across your quarterly BAS."
                              onChange={(v) =>
                                onChangePayload((p) =>
                                  stripRootKeys(
                                    {
                                      ...p,
                                      business_profession: {
                                        ...(p.business_profession ?? {}),
                                        abn_turnover: v,
                                        turnover: v,
                                      },
                                    },
                                    ['business']
                                  )
                                )
                              }
                            />
                            <CurrencyInput
                              label="Instant Asset Write-Off (< A$20,000)"
                              section="s 328-180"
                              country="AU"
                              badge="Immediate Write-Off"
                              value={
                                bp.instant_asset_write_off ||
                                bp.asset_cost ||
                                asWizardNum(bizRec.instant_asset_write_off) ||
                                asWizardNum(bizRec.asset_cost)
                              }
                              hint="Assets strictly < A$20,000 qualify for 100% immediate write-off for SBEs (< A$10M turnover)."
                              eli5="Equipment like laptops, tools, or workstations costing under A$20,000 each are deducted in full this year."
                              onChange={(v) =>
                                onChangePayload((p) =>
                                  stripRootKeys(
                                    {
                                      ...p,
                                      business_profession: {
                                        ...(p.business_profession ?? {}),
                                        instant_asset_write_off: v,
                                        asset_cost: v,
                                      },
                                    },
                                    ['business']
                                  )
                                )
                              }
                            />
                          </>
                        )}
                        <CurrencyInput
                          label="Deductible Business Operating Expenses"
                          section="s 8-1"
                          country="AU"
                          value={
                            bp.operating_expenses ||
                            asWizardNum(ciRec.deductible_expenses) ||
                            asWizardNum(bizRec.operating_expenses)
                          }
                          hint="Staff wages, 12% SG super, software, rent, and contractor costs."
                          eli5="All legitimate business expenses incurred in earning your assessable business income."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  business_profession: { ...(p.business_profession ?? {}), operating_expenses: v },
                                },
                                ['business', 'company_income']
                              )
                            )
                          }
                        />
                        {entityType === 'partnership_trust' && (
                          <CurrencyInput
                            label="Undistributed Trust Income (s 99A — 47%)"
                            section="ITAA 1936 s 99A"
                            country="AU"
                            badge="47% Trustee Tax"
                            value={
                              bp.undistributed_trust_income ??
                              asWizardNum(rawPayloadRec.undistributed_trust_income)
                            }
                            hint="Net trust income not presently entitled by 30 June is taxed to the trustee at 47% under s 99A."
                            eli5="Under ITAA 1936 s 99A, any net trust income left undistributed at 30 June is taxed at the top 47% penalty trustee rate."
                            onChange={(v) =>
                              onChangePayload((p) =>
                                stripRootKeys(
                                  {
                                    ...p,
                                    business_profession: {
                                      ...(p.business_profession ?? {}),
                                      undistributed_trust_income: v,
                                    },
                                  },
                                  ['undistributed_trust_income']
                                )
                              )
                            }
                          />
                        )}
                      </div>
                    </div>
                  )}

                  {entityType !== 'company' && (
                    <div className="space-y-3">
                      <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                        {isAuBusiness ? '2. Employment, Dividends & Capital Gains' : '1. Salary (STP), Franked Dividends & Capital Gains'}
                      </h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                        <CurrencyInput
                          label="Gross Salary & Wages (STP Tax Ready)"
                          section="STP"
                          country="AU"
                          value={sal.gross_salary || asWizardNum(incRec.salary_wages)}
                          hint="From your myGov STP Income Statement before PAYG withholding."
                          eli5="Tax-free threshold is A$18,200 for residents under Stage 3."
                          quickPresets={[
                            { label: 'A$85K', value: 85000 },
                            { label: 'A$115K', value: 115000 },
                            { label: 'A$180K', value: 180000 },
                          ]}
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  salary: { ...(p.salary ?? {}), gross_salary: v, basic_plus_da: v },
                                },
                                ['income']
                              )
                            )
                          }
                        />
                        <CurrencyInput
                          label="Bank Interest (Pre-Filled)"
                          section="ATO Pre-Fill"
                          country="AU"
                          value={oi.bank_interest || oi.savings_interest || asWizardNum(incRec.bank_interest)}
                          hint="Check ATO Pre-Fill for all savings & term deposit interest."
                          eli5="Australian bank interest is assessable at your marginal tax rate."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  other_income: { ...(p.other_income ?? {}), bank_interest: v, savings_interest: v },
                                },
                                ['income']
                              )
                            )
                          }
                        />
                        <CurrencyInput
                          label="ASX Franked Dividends (Cash Received)"
                          section="Div 207"
                          country="AU"
                          value={oi.franked_dividends || asWizardNum(incRec.franked_dividend_cash)}
                          hint="Cash dividend paid to your bank; grossed up with franking credits automatically."
                          eli5="Enter cash received here and franking credits next to it."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  other_income: { ...(p.other_income ?? {}), franked_dividends: v, dividends: 0 },
                                },
                                ['income']
                              )
                            )
                          }
                        />
                        <CurrencyInput
                          label="Imputation Franking Credits (Refundable)"
                          section="Div 207"
                          country="AU"
                          badge="Dollar-for-Dollar Offset"
                          value={oi.franking_credits || asWizardNum(incRec.franking_credits)}
                          hint="Usually ~42.86% of fully franked cash dividends (30% corporate rate)."
                          eli5="Company tax already paid on your dividends reduces your personal tax dollar-for-dollar (and is refundable!)."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  other_income: { ...(p.other_income ?? {}), franking_credits: v },
                                },
                                ['income']
                              )
                            )
                          }
                        />
                        <CurrencyInput
                          label="Gross Long-Term Capital Gains (>= 12 Months)"
                          section="Div 115"
                          country="AU"
                          badge="50% CGT Discount"
                          value={cg.au_ltcg_gross || asWizardNum(incRec.gross_long_term_capital_gains)}
                          hint="50% CGT discount u/s Div 115 applied automatically for residents."
                          eli5="Assets held for at least 12 months receive a 50% CGT discount after capital losses."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  capital_gains: { ...(p.capital_gains ?? {}), au_ltcg_gross: v },
                                },
                                ['income']
                              )
                            )
                          }
                        />
                        <CurrencyInput
                          label="Capital Losses (Current Year / Carried Forward)"
                          section="s 102-10"
                          country="AU"
                          value={cg.capital_losses || asWizardNum(incRec.capital_losses)}
                          hint="Applied against gross capital gains before the 50% discount."
                          eli5="Capital losses can only offset capital gains, never salary."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  capital_gains: { ...(p.capital_gains ?? {}), capital_losses: v },
                                },
                                ['income']
                              )
                            )
                          }
                        />
                        <CurrencyInput
                          label="Net Rental Income / Negative Gearing Loss"
                          section="ITAA 1997 s 8-1"
                          country="AU"
                          allowNegative
                          value={
                            oi.net_rental_income ??
                            hp.net_rental_income ??
                            asWizardNum(incRec.net_rental_income)
                          }
                          hint="Enter negative amount (e.g. -15000) for negatively geared property; added back for MLS, HELP & Div 293."
                          eli5="Negative gearing rental losses reduce taxable income, but the ATO adds Net Investment Loss back when testing MLS, HELP repayments, and Div 293."
                          quickPresets={[
                            { label: '-A$15K Loss', value: -15000 },
                            { label: '+A$12K Net', value: 12000 },
                          ]}
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  house_property: { ...(p.house_property ?? {}), net_rental_income: v },
                                  other_income: {
                                    ...(p.other_income ?? {}),
                                    net_rental_income: v,
                                    net_investment_loss: v < 0 ? Math.abs(v) : 0,
                                  },
                                },
                                ['income', 'net_rental_income', 'net_investment_loss']
                              )
                            )
                          }
                        />
                      </div>
                    </div>
                  )}
                </>
              ) : country === 'US' ? (
                <>
                  {isUsBusiness && (
                    <div className="space-y-3">
                      <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                        1. Business Entity Income ({entityType.toUpperCase()})
                      </h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                        <CurrencyInput
                          label={entityType === 'sole_proprietor' ? '1099-NEC / Schedule C Gross Revenue' : 'Gross Business Revenue'}
                          section={entityType === 's_corp' ? 'Form 1120-S' : entityType === 'c_corp' ? 'Form 1120' : 'Schedule C'}
                          country="US"
                          value={bp.gross_revenue || bp.nec_1099_income || asWizardNum(rawPayloadRec.scorp_revenue)}
                          hint="Total gross business receipts before operating expenses."
                          eli5="Gross revenue reported on 1099-NEC or corporate books."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  business_profession: {
                                    ...(p.business_profession ?? {}),
                                    gross_revenue: v,
                                    ...(entityType === 'sole_proprietor' ? { nec_1099_income: v } : {}),
                                  },
                                },
                                ['scorp_revenue', 'gross_revenue', 'nec_1099_income', 'k1_ordinary_income']
                              )
                            )
                          }
                        />
                        <CurrencyInput
                          label="Deductible Operating Expenses"
                          section="IRC § 162"
                          country="US"
                          value={bp.operating_expenses || asWizardNum(rawPayloadRec.scorp_operating_expenses)}
                          hint="Ordinary & necessary business expenses (software, supplies, contractors)."
                          eli5="Reduces net business profit before SE tax and QBI § 199A."
                          onChange={(v) =>
                            onChangePayload((p) =>
                              stripRootKeys(
                                {
                                  ...p,
                                  business_profession: { ...(p.business_profession ?? {}), operating_expenses: v },
                                },
                                ['scorp_operating_expenses', 'operating_expenses', 'k1_ordinary_income']
                              )
                            )
                          }
                        />
                        {entityType === 's_corp' && (
                          <>
                            <CurrencyInput
                              label="Reasonable Officer W-2 Salary"
                              section="Form 1120-S"
                              country="US"
                              value={
                                bp.officer_w2_salary ||
                                asWizardNum(rawPayloadRec.scorp_officer_w2) ||
                                sal.w2_wages ||
                                sal.gross_salary ||
                                asWizardNum(rawPayloadRec.w2_wages)
                              }
                              hint="Subject to FICA payroll tax; remaining K-1 profit avoids 15.3% SE tax."
                              eli5="IRS requires S-Corp shareholder-employees to pay themselves reasonable W-2 compensation."
                              onChange={(v) =>
                                onChangePayload((p) => {
                                  const is2025 = String(p.tax_year || p.assessment_year || '2026').startsWith('2025');
                                  const oasdiCap = is2025 ? 176100 : 184500;
                                  const empFica = Math.round(Math.min(v, oasdiCap) * 0.062 + v * 0.0145);
                                  return stripRootKeys(
                                    {
                                      ...p,
                                      salary: { ...(p.salary ?? {}), w2_wages: v, gross_salary: v },
                                      business_profession: {
                                        ...(p.business_profession ?? {}),
                                        officer_w2_salary: v,
                                        biz_w2_wages_paid: v,
                                        employer_fica: empFica,
                                      },
                                    },
                                    ['w2_wages', 'gross_salary', 'scorp_officer_w2', 'scorp_employer_fica', 'k1_ordinary_income']
                                  );
                                })
                              }
                            />
                            <CurrencyInput
                              label="100% Bonus Depreciation (Post-Jan 19, 2025)"
                              section="IRC § 168(k)"
                              country="US"
                              badge="OBBBA 100%"
                              value={
                                bp.bonus_depreciation ||
                                asWizardNum(rawPayloadRec.scorp_bonus_depreciation_post_jan19)
                              }
                              hint="Restored to 100% first-year write-off for qualified equipment placed in service after Jan 19, 2025."
                              eli5="Immediate 100% write-off under OBBBA 2025."
                              onChange={(v) =>
                                onChangePayload((p) =>
                                  stripRootKeys(
                                    {
                                      ...p,
                                      business_profession: { ...(p.business_profession ?? {}), bonus_depreciation: v },
                                    },
                                    ['scorp_bonus_depreciation_post_jan19', 'k1_ordinary_income']
                                  )
                                )
                              }
                            />
                          </>
                        )}
                      </div>
                    </div>
                  )}

                  {entityType !== 'c_corp' && (
                    <div className="space-y-3">
                      <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                        1. W-2 Wages, 1099-NEC, Interest & Capital Gains (Form 1040)
                      </h3>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                        {entityType !== 's_corp' && (
                          <CurrencyInput
                            label="Gross W-2 Wages (Before 401(k))"
                            section="Form W-2"
                            country="US"
                            value={sal.w2_wages || sal.gross_salary || asWizardNum(rawPayloadRec.w2_wages)}
                            hint="Pre-tax 401(k) in Step 4 is subtracted automatically to compute Box 1 taxable wages."
                            eli5="Box 3/5 Social Security & Medicare wages before 401(k) deferral."
                            quickPresets={[
                              { label: '$95K', value: 95000 },
                              { label: '$140K', value: 140000 },
                              { label: '$220K', value: 220000 },
                            ]}
                            onChange={(v) =>
                              onChangePayload((p) =>
                                stripRootKeys(
                                  {
                                    ...p,
                                    salary: { ...(p.salary ?? {}), gross_salary: v, w2_wages: v },
                                  },
                                  ['w2_wages', 'gross_salary']
                                )
                              )
                            }
                          />
                        )}
                        {entityType === 'individual' && (
                          <CurrencyInput
                            label="1099-NEC Side Freelance Income"
                            section="Schedule C / SE"
                            country="US"
                            badge="20% QBI Eligible"
                            value={bp.nec_1099_income ?? bp.sec_44ada_gross_receipts ?? 0}
                            hint="Unlocks 50% SE tax deduction + 20% QBI (§ 199A) deduction."
                            eli5="Self-employment consulting income reported on Form 1099-NEC."
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                business_profession: {
                                  ...(p.business_profession ?? {}),
                                  nec_1099_income: v,
                                  sec_44ada_gross_receipts: v,
                                },
                              }))
                            }
                          />
                        )}
                        <CurrencyInput
                          label="Long-Term Capital Gains (> 1 Year)"
                          section="Schedule D"
                          country="US"
                          badge="0% / 15% / 20%"
                          value={cg.us_long_term_gains ?? 0}
                          hint="Taxed at preferential 0%, 15%, or 20% federal rates."
                          eli5="Stocks or ETFs held more than 12 months before sale."
                          onChange={(v) =>
                            onChangePayload((p) => ({
                              ...p,
                              capital_gains: { ...(p.capital_gains ?? {}), us_long_term_gains: v },
                            }))
                          }
                        />
                        <CurrencyInput
                          label="Short-Term Capital Gains & 1099-INT Interest"
                          section="1099-B / INT"
                          country="US"
                          value={(cg.us_short_term_gains ?? 0) + (oi.savings_interest ?? 0)}
                          hint="Taxed at ordinary federal income brackets."
                          eli5="Short-term trading gains (<= 1 year) plus bank interest."
                          onChange={(v) =>
                            onChangePayload((p) => ({
                              ...p,
                              capital_gains: { ...(p.capital_gains ?? {}), us_short_term_gains: v },
                              other_income: { ...(p.other_income ?? {}), savings_interest: 0 },
                            }))
                          }
                        />
                      </div>
                    </div>
                  )}
                </>
              ) : (
                <>
                  {/* INDIA INCOME SECTIONS */}
                  <div className="space-y-3">
                    <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                      1. Salary & HRA Exemption Helper
                    </h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      <CurrencyInput
                        label="Gross Salary (Form 16 Sec 17(1))"
                        section="Sec 17(1)"
                        value={grossSalVal}
                        country={country}
                        badge="Auto ₹75k Std Ded (New)"
                        hint="Annual salary before ₹75,000 / ₹50,000 Standard Deduction."
                        eli5="Your total annual salary before deductions (found in Form 16 Part B under 'Gross Salary'). Do not subtract Standard Deduction yourself — TaxFiler subtracts ₹75,000 (New) / ₹50,000 (Old) automatically!"
                        quickPresets={[
                          { label: '₹12.75L (Zero Tax)', value: 1275000 },
                          { label: '₹12.90L (Marginal Relief)', value: 1290000 },
                          { label: '₹24L', value: 2400000 },
                        ]}
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            salary: {
                              ...(p.salary ?? {}),
                              gross_salary: v,
                              basic_plus_da: p.salary?.basic_plus_da || Math.round(v * 0.5),
                            },
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Basic Salary + DA"
                        section="Sec 10(13A)"
                        value={sal.basic_plus_da ?? 0}
                        hint="Typically 40%–50% of CTC; sets HRA and 14% 80CCD(2) caps."
                        eli5="Used to calculate your HRA rent exemption AND your 14% Employer NPS u/s 80CCD(2) cap."
                        onChange={(v) =>
                          onChangePayload((p) => ({ ...p, salary: { ...(p.salary ?? {}), basic_plus_da: v } }))
                        }
                      />
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      <CurrencyInput
                        label="HRA Received from Employer"
                        section="Sec 10(13A)"
                        value={hraActual}
                        hint="House Rent Allowance shown in Form 16 Part B."
                        eli5="House Rent Allowance component on your payslip. Exempt in Old Regime if you actually pay rent."
                        onChange={(v) =>
                          onChangePayload((p) => ({ ...p, salary: { ...(p.salary ?? {}), hra_received: v } }))
                        }
                      />
                      <CurrencyInput
                        label="Annual Rent Paid to Landlord"
                        section={hraActual > 0 ? 'Sec 10(13A)' : 'Sec 80GG'}
                        value={rentPaidVal}
                        hint={
                          computedHraExemption > 0
                            ? `Auto-computed Old Regime HRA Exemption: ${formatMoney(computedHraExemption, country)} (stacks 100% legally with Home Loan u/s 24b!)`
                            : rentPaidVal > 0 && hraActual === 0
                            ? 'No HRA in salary? TaxFiler auto-evaluates Sec 80GG (up to ₹60,000/yr in Old Regime if no self-occupied home)!'
                            : 'Landlord PAN mandatory if annual rent > ₹1,00,000'
                        }
                        eli5="HRA exemption is the lowest of: (1) HRA received, (2) Rent paid minus 10% of Basic, or (3) 50% of Basic in Metro (40% Non-Metro)."
                        onChange={(v) =>
                          onChangePayload((p) => ({ ...p, salary: { ...(p.salary ?? {}), rent_paid: v } }))
                        }
                      />
                    </div>

                    {bothRentAndHomeLoan && (
                      <div className="rounded-2xl border border-emerald-300/80 dark:border-emerald-800/70 bg-emerald-50/60 dark:bg-emerald-950/30 p-3.5 text-xs text-emerald-950 dark:text-emerald-200">
                        <strong>Simultaneous Rent + Home Loan Active:</strong> Your Old Regime computation stacks{' '}
                        <span className="font-mono font-semibold">{formatMoney(computedHraExemption, country)}</span> HRA
                        exemption alongside your <span className="font-mono font-semibold">Sec 24(b)</span> home loan
                        interest & <span className="font-mono font-semibold">Sec 80C</span> principal repayment!
                      </div>
                    )}
                  </div>

                  {/* 3B: Capital Gains & Crypto VDA */}
                  <div className="space-y-3 pt-4 border-t border-stone-200/80 dark:border-slate-800">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                        2. Stocks, Mutual Funds, Real Estate & Crypto (VDA)
                      </h3>
                      <span className="text-[11px] font-medium text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800/60 px-2.5 py-0.5 rounded-full">
                        Special-rate CG & Crypto are excluded from Sec 87A rebate
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      <CurrencyInput
                        label="Equity / MF STCG (20% u/s 111A)"
                        section="Sec 111A"
                        country={country}
                        value={cg.stcg_111a_post_jul23 ?? 0}
                        hint="Listed shares/equity MFs held <= 12 months."
                        eli5="Listed shares or equity mutual funds sold within 12 months. Taxed at 20% post-July 23, 2024."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            capital_gains: { ...(p.capital_gains ?? {}), stcg_111a_post_jul23: v },
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Equity / MF LTCG (₹1.25L Free, then 12.5%)"
                        section="Sec 112A"
                        country={country}
                        value={cg.ltcg_112a_post_jul23 ?? 0}
                        badge="First ₹1.25L Tax-Free"
                        hint="First ₹1,25,000 per FY is 0% tax."
                        eli5="Listed shares or equity mutual funds held >12 months. The first ₹1,25,000 of gains every year is 0% tax; gains above ₹1.25L are taxed at 12.5%."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            capital_gains: { ...(p.capital_gains ?? {}), ltcg_112a_post_jul23: v },
                          }))
                        }
                      />
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      <CurrencyInput
                        label="Crypto / VDA Profitable Trades (Flat 30%)"
                        section="Sec 115BBH"
                        value={cg.vda_crypto_gains ?? 0}
                        hint="30% flat tax + 4% cess with zero deduction except cost."
                        eli5="Every profitable crypto/NFT transfer is taxed at flat 30% + 4% cess. No basic exemption or 87A rebate applies."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            capital_gains: { ...(p.capital_gains ?? {}), vda_crypto_gains: v },
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Crypto / VDA Losses (Non-Offsettable Check)"
                        section="Sec 115BBH(2)"
                        value={cg.vda_crypto_losses ?? 0}
                        hint={
                          (cg.vda_crypto_losses ?? 0) > 0
                            ? 'Compliance Guard: Losses ignored in tax math per Sec 115BBH(2)(b)!'
                            : 'Verify zero illegal loss set-off'
                        }
                        eli5="Crucial trap: By law, crypto losses CANNOT offset crypto gains on other coins, stock gains, or salary!"
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            capital_gains: { ...(p.capital_gains ?? {}), vda_crypto_losses: v },
                          }))
                        }
                      />
                    </div>

                    <details className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 p-4">
                      <summary className="text-xs font-semibold text-slate-800 dark:text-slate-200 cursor-pointer">
                        Sold Real Estate Property (CII Indexation Grandfathering Helper) or Pre-23-July-2024 Equity?
                      </summary>
                      <div className="mt-4 space-y-3">
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                          <CurrencyInput
                            label="Property Sale Value"
                            section="Sec 112"
                            value={propSale}
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                capital_gains: { ...(p.capital_gains ?? {}), property_sale_consideration: v },
                              }))
                            }
                          />
                          <CurrencyInput
                            label="Original Purchase Cost"
                            value={propCost}
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                capital_gains: { ...(p.capital_gains ?? {}), property_purchase_cost: v },
                              }))
                            }
                          />
                          <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-4">
                            <label className="block text-sm font-semibold text-slate-800 dark:text-slate-100 mb-2">
                              Purchase Financial Year (CII)
                            </label>
                            <select
                              value={cg.property_purchase_fy ?? '2018-19'}
                              onChange={(e) =>
                                onChangePayload((p) => ({
                                  ...p,
                                  capital_gains: { ...(p.capital_gains ?? {}), property_purchase_fy: e.target.value },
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
                            <span className="font-mono">{formatMoney(unindexedTax, country)}</span> vs 20% CII-Indexed Tax
                            (Indexed Cost {formatMoney(indexedCost, country)}) ={' '}
                            <span className="font-mono">{formatMoney(indexedTax, country)}</span> → TaxFiler automatically picks{' '}
                            <strong>{formatMoney(Math.min(unindexedTax, indexedTax), country)}</strong>!
                          </div>
                        )}
                      </div>
                    </details>
                  </div>

                  {/* 3C: House Property, 44ADA/Business & Bank Interest */}
                  <div className="space-y-4 pt-4 border-t border-stone-200/80 dark:border-slate-800">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                        3. Home Loan / Property (Sec 24b), Freelance (44ADA) & Bank Interest
                      </h3>
                      <div className="inline-flex rounded-full border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-900 p-0.5">
                        <button
                          type="button"
                          onClick={() =>
                            onChangePayload((p) => ({
                              ...p,
                              house_property: { ...(p.house_property ?? {}), type: 'self_occupied' },
                            }))
                          }
                          className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                            (hp.type ?? 'self_occupied') === 'self_occupied'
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
                              house_property: { ...(p.house_property ?? {}), type: 'let_out' },
                            }))
                          }
                          className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors cursor-pointer ${
                            hp.type === 'let_out'
                              ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950'
                              : 'text-stone-600 dark:text-slate-400'
                          }`}
                        >
                          Let-Out (Rented Out)
                        </button>
                      </div>
                    </div>

                    {hp.type === 'let_out' && (
                      <div className="rounded-2xl border border-emerald-200 dark:border-emerald-800/70 bg-emerald-50/50 dark:bg-emerald-950/30 p-4 space-y-3">
                        <div className="text-xs text-emerald-900 dark:text-emerald-200 font-medium">
                          <strong>New Regime Perk for Let-Out Property:</strong> Standard 30% repair deduction + Home Loan
                          Interest u/s 24(b) reduce your taxable rental income in <strong>BOTH New & Old Regimes</strong>!
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                          <CurrencyInput
                            label="Annual Gross Rent Received"
                            section="Sec 23"
                            value={hp.gross_rent_received ?? 0}
                            eli5="Total annual rent received from your tenant before deducting municipal taxes or the automatic 30% standard maintenance allowance."
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                house_property: { ...(p.house_property ?? {}), gross_rent_received: v },
                              }))
                            }
                          />
                          <CurrencyInput
                            label="Municipal / Property Taxes Paid"
                            section="Sec 23(1)"
                            value={hp.municipal_taxes_paid ?? 0}
                            eli5="Local municipal/corporation property tax actually paid by you during the financial year."
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                house_property: { ...(p.house_property ?? {}), municipal_taxes_paid: v },
                              }))
                            }
                          />
                        </div>
                      </div>
                    )}

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                      <CurrencyInput
                        label="Home Loan Interest Paid (Sec 24b)"
                        section="Sec 24(b)"
                        country={country}
                        maxCap={(hp.type ?? 'self_occupied') === 'self_occupied' ? 200000 : undefined}
                        badge={hp.type === 'let_out' ? 'Works in New Regime!' : undefined}
                        value={hp.home_loan_interest ?? 0}
                        hint="Up to ₹2,00,000 for self-occupied in Old Regime."
                        eli5="For self-occupied homes in India, up to ₹2,00,000 of annual home loan interest reduces taxable income under the Old Regime."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            house_property: { ...(p.house_property ?? {}), home_loan_interest: v },
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Pre-Construction Total Interest (Auto 1/5th per yr)"
                        section="Sec 24(b)"
                        badge="20% Added / Yr"
                        value={hp.pre_construction_interest_total ?? 0}
                        hint={
                          (hp.pre_construction_interest_total ?? 0) > 0
                            ? `1/5th Annual Deduction Added: ${formatMoney(
                                Math.round((hp.pre_construction_interest_total ?? 0) * 0.2),
                                country
                              )} (for 5 yrs from possession FY)`
                            : 'Paid EMI before flat handover? Claim 20% every year for 5 years!'
                        }
                        eli5="Total interest paid while your flat was under construction can be claimed in 5 equal annual installments (20% per year)."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            house_property: { ...(p.house_property ?? {}), pre_construction_interest_total: v },
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Freelance / Consulting Receipts (Sec 44ADA)"
                        section="Sec 44ADA"
                        badge="Only 50% Taxed!"
                        value={bp.sec_44ada_gross_receipts ?? 0}
                        hint={
                          (bp.sec_44ada_gross_receipts ?? 0) > 0
                            ? `50% Deemed Taxable Profit: ${formatMoney(
                                Math.round((bp.sec_44ada_gross_receipts ?? 0) * 0.5),
                                country
                              )}`
                            : 'Engineers, designers, doctors, consultants up to ₹75L'
                        }
                        eli5="Presumptive superpower: Declare 50% of gross freelance receipts as profit and pay ₹0 tax on the remaining 50%!"
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            business_profession: { ...(p.business_profession ?? {}), sec_44ada_gross_receipts: v },
                          }))
                        }
                      />
                      {isInBusiness && (
                        <>
                          <CurrencyInput
                            label="Regular / Corporate Business Net Profit"
                            section={entityType === 'domestic_company' ? 'Sec 115BAA' : 'ITR-3 / 5'}
                            value={bp.regular_business_net_profit ?? bp.regular_business_profit ?? 0}
                            hint="Net profit for Partnership Firm (ITR-5) or Domestic Company (22% u/s 115BAA)."
                            eli5="Taxable business profit after allowable operating expenses."
                            onChange={(v) =>
                              onChangePayload((p) => ({
                                ...p,
                                business_profession: {
                                  ...(p.business_profession ?? {}),
                                  regular_business_net_profit: v,
                                  regular_business_profit: v,
                                },
                              }))
                            }
                          />
                          {entityType !== 'domestic_company' && entityType !== 'partnership_firm' && (
                            <>
                              <CurrencyInput
                                label="Sec 44AD Digital Business Turnover (6%)"
                                section="Sec 44AD"
                                country={country}
                                value={bp.sec_44ad_digital_turnover ?? 0}
                                hint="UPI/bank/card retail or trading turnover u/s 44AD (6% presumptive profit)."
                                eli5="Digital business receipts up to ₹3 Cr qualify for 6% presumptive taxation u/s 44AD."
                                onChange={(v) =>
                                  onChangePayload((p) => ({
                                    ...p,
                                    business_profession: {
                                      ...(p.business_profession ?? {}),
                                      sec_44ad_digital_turnover: v,
                                    },
                                  }))
                                }
                              />
                              <CurrencyInput
                                label="Sec 44AD Cash / Other Turnover (8%)"
                                section="Sec 44AD"
                                country={country}
                                value={bp.sec_44ad_cash_turnover ?? 0}
                                hint="Non-digital/cash business turnover taxed at 8% presumptive profit."
                                eli5="Cash receipts attract 8% presumptive profit rate u/s 44AD."
                                onChange={(v) =>
                                  onChangePayload((p) => ({
                                    ...p,
                                    business_profession: {
                                      ...(p.business_profession ?? {}),
                                      sec_44ad_cash_turnover: v,
                                    },
                                  }))
                                }
                              />
                            </>
                          )}
                        </>
                      )}
                      <CurrencyInput
                        label="Savings Account Interest"
                        section="Sec 80TTA"
                        country={country}
                        value={oi.savings_interest || asWizardNum(otherSrcRec.savings_interest)}
                        hint="Eligible for ₹10,000 u/s 80TTA (₹50,000 u/s 80TTB for seniors)."
                        eli5="Check your AIS! Even ₹2,000 of bank interest is reported to the tax department by banks."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            other_income: { ...(p.other_income ?? {}), savings_interest: v },
                            other_sources: p.other_sources
                              ? { ...asWizardRec(p.other_sources), savings_interest: v }
                              : undefined,
                          }))
                        }
                      />
                      <CurrencyInput
                        label="Fixed Deposit (FD) & Dividend Income"
                        section="AIS SFT-005"
                        country={country}
                        value={
                          (oi.fd_interest || asWizardNum(otherSrcRec.fd_interest)) +
                          (oi.dividends || asWizardNum(otherSrcRec.dividends))
                        }
                        hint="Accrued FD interest is taxable annually."
                        eli5="Accrued FD interest is taxed every year at your slab rate — check AIS so you don't get a 143(1) mismatch notice."
                        onChange={(v) =>
                          onChangePayload((p) => ({
                            ...p,
                            other_income: { ...(p.other_income ?? {}), fd_interest: v, dividends: 0 },
                            other_sources: p.other_sources
                              ? { ...asWizardRec(p.other_sources), fd_interest: v, dividends: 0 }
                              : undefined,
                          }))
                        }
                      />
                    </div>
                  </div>
                </>
              )}
            </section>
          )}

          {/* STEP 4: SMART DEDUCTIONS & TAXES PAID */}
          {(expertMode || step === 4) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-6">
              <div>
                <span className="text-[11px] font-mono uppercase tracking-widest text-emerald-700 dark:text-emerald-400">
                  Step 04 · Deductions & Taxes Already Paid ({country})
                </span>
                <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                  Unlock Every Legal Tax Shield & Claim Credit for Tax Paid
                </h2>
              </div>

              {country === 'AU' ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  <div className="rounded-2xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <label className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                        WFH Hours Worked (70c/hr Fixed Rate)
                      </label>
                      <Eli5Tooltip
                        term="WFH Fixed Rate (70c/hr)"
                        section="PCG 2023/1"
                        explanation="Each hour worked from home with a contemporaneous diary deducts A$0.70 automatically."
                      />
                    </div>
                    <input
                      type="number"
                      min={0}
                      max={3000}
                      value={ded.wfh_hours ?? 0}
                      onChange={(e) => {
                        const hrs = Math.max(0, Number(e.target.value) || 0);
                        onChangePayload((p) => ({
                          ...p,
                          deductions: {
                            ...(p.deductions ?? {}),
                            wfh_hours: hrs,
                            wfh_deduction: Math.round(hrs * 0.7),
                          },
                        }));
                      }}
                      className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-base font-mono font-semibold"
                    />
                    <p className="text-xs text-stone-500 dark:text-slate-400">
                      {ded.wfh_hours ?? 0} hrs × A$0.70 ={' '}
                      <strong className="font-mono text-emerald-700 dark:text-emerald-400">
                        {formatMoney(Math.round((ded.wfh_hours ?? 0) * 0.7), 'AU')}
                      </strong>
                    </p>
                  </div>

                  <div className="rounded-2xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <label className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                        Work-Related Car Kilometres (88c/km, max 5,000)
                      </label>
                      <Eli5Tooltip
                        term="Cents per km Car Deduction"
                        section="ITAA 1997 s 28-25"
                        explanation="Claim 88 cents per business kilometre up to 5,000 km per car (max A$4,400)."
                      />
                    </div>
                    <input
                      type="number"
                      min={0}
                      max={5000}
                      value={ded.car_km ?? 0}
                      onChange={(e) => {
                        const km = Math.min(5000, Math.max(0, Number(e.target.value) || 0));
                        onChangePayload((p) => ({
                          ...p,
                          deductions: {
                            ...(p.deductions ?? {}),
                            car_km: km,
                            car_deduction: Math.round(km * 0.88),
                          },
                        }));
                      }}
                      className="w-full rounded-xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-3 py-2 text-base font-mono font-semibold"
                    />
                    <p className="text-xs text-stone-500 dark:text-slate-400">
                      {Math.min(5000, ded.car_km ?? 0)} km × A$0.88 ={' '}
                      <strong className="font-mono text-emerald-700 dark:text-emerald-400">
                        {formatMoney(Math.round(Math.min(5000, ded.car_km ?? 0) * 0.88), 'AU')}
                      </strong>
                    </p>
                  </div>

                  <CurrencyInput
                    label="Personal Deductible Super Contribution"
                    section="ITAA 1997 s 290-170"
                    country="AU"
                    maxCap={30000}
                    value={ded.personal_super_contribution ?? ded.personal_super_deductible ?? 0}
                    hint="Requires Notice of Intent (NAT 71121) lodged with your super fund before filing."
                    eli5="Personal after-tax super converted to a deductible contribution within the A$30,000 concessional cap."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        deductions: {
                          ...(p.deductions ?? {}),
                          personal_super_contribution: v,
                          personal_super_deductible: v,
                        },
                      }))
                    }
                  />

                  <CurrencyInput
                    label="DGR Registered Charity Donations"
                    section="Div 30"
                    country="AU"
                    value={ded.dgr_donations ?? 0}
                    hint="Donations >= A$2 to Deductible Gift Recipients."
                    eli5="100% deductible against assessable income when paid to an ACNC/ATO DGR charity."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        deductions: { ...(p.deductions ?? {}), dgr_donations: v },
                      }))
                    }
                  />
                </div>
              ) : country === 'US' ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  <CurrencyInput
                    label="Pre-Tax 401(k) Contribution"
                    section="IRC § 402(g)"
                    country="US"
                    maxCap={payload.assessment_year === '2026' ? 24500 : 23500}
                    value={ded.k401_contribution ?? 0}
                    hint={`Annual elective deferral limit: ${payload.assessment_year === '2026' ? '$24,500' : '$23,500'}.`}
                    eli5="Reduces Box 1 taxable W-2 wages dollar-for-dollar before brackets apply."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        deductions: { ...(p.deductions ?? {}), k401_contribution: v, sec_80c: v },
                      }))
                    }
                  />
                  <CurrencyInput
                    label="Health Savings Account (HSA)"
                    section="IRC § 223"
                    country="US"
                    maxCap={8750}
                    value={ded.hsa_contribution ?? 0}
                    hint="2025: $4,300 self / $8,550 family (2026: $4,400 / $8,750)."
                    eli5="Triple-tax-advantaged above-the-line deduction for HDHP enrollees."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        deductions: { ...(p.deductions ?? {}), hsa_contribution: v },
                      }))
                    }
                  />
                  <CurrencyInput
                    label="Schedule A Itemized Deductions (Total)"
                    section="Schedule A"
                    country="US"
                    value={ded.us_itemized_deductions ?? 0}
                    hint="Compared automatically against Standard Deduction ($15,750 / $31,500 in 2025)."
                    eli5="Enter total Schedule A itemized deductions (SALT up to $40k + mortgage interest + charity)."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        deductions: { ...(p.deductions ?? {}), us_itemized_deductions: v },
                      }))
                    }
                  />
                  <CurrencyInput
                    label="State & Local Taxes (SALT Paid — OBBBA $40k Cap)"
                    section="IRC § 164(b)(6)"
                    country="US"
                    maxCap={payload.assessment_year === '2026' ? 40400 : 40000}
                    value={ded.salt_paid ?? 0}
                    hint="OBBBA $40,000 cap ($40,400 in 2026) subject to $500k MAGI phaseout."
                    eli5="State income tax + property tax eligible for Schedule A up to the OBBBA $40,000 cap."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        deductions: { ...(p.deductions ?? {}), salt_paid: v },
                      }))
                    }
                  />
                </div>
              ) : (
                <>
                  {/* INDIA DEDUCTIONS */}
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
                      to <strong>14% of Basic + DA</strong> ({formatMoney(Math.round(basic * 0.14), country)} for your salary) are
                      100% deductible inside the <strong>New Regime</strong> too!
                    </p>
                    <CurrencyInput
                      label="Employer NPS Contribution u/s 80CCD(2)"
                      section="Sec 80CCD(2)"
                      badge="Works in New Regime!"
                      maxCap={Math.max(50000, Math.round(basic * 0.14))}
                      value={Math.max(sal.employer_nps_80ccd2 ?? 0, ded.sec_80ccd_2 ?? 0)}
                      quickPresets={[
                        { label: '10% Basic', value: Math.round(basic * 0.1) },
                        { label: '14% Max New Regime', value: Math.round(basic * 0.14) },
                      ]}
                      onChange={(v) =>
                        onChangePayload((p) => ({
                          ...p,
                          salary: { ...(p.salary ?? {}), employer_nps_80ccd2: v },
                          deductions: { ...(p.deductions ?? {}), sec_80ccd_2: v },
                        }))
                      }
                    />
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                    <CurrencyInput
                      label="PF, PPF, ELSS, Life Insurance & Tuition"
                      section="Sec 80C"
                      maxCap={150000}
                      value={ded.sec_80c ?? 0}
                      hint="Old Regime cap ₹1,50,000."
                      eli5="Up to ₹1,50,000 deduction in the Old Regime for EPF, PPF, ELSS mutual funds, life insurance, and home loan principal."
                      quickPresets={[{ label: 'Max ₹1.5L', value: 150000 }]}
                      onChange={(v) =>
                        onChangePayload((p) => ({ ...p, deductions: { ...(p.deductions ?? {}), sec_80c: v } }))
                      }
                    />
                    <CurrencyInput
                      label="Voluntary Self NPS Contribution"
                      section="Sec 80CCD(1B)"
                      maxCap={50000}
                      value={ded.sec_80ccd_1b ?? 0}
                      hint="Extra ₹50,000 over 80C in Old Regime."
                      eli5="Extra ₹50,000 deduction over and above ₹1.5L 80C limit in the Old Regime."
                      quickPresets={[{ label: 'Max ₹50k', value: 50000 }]}
                      onChange={(v) =>
                        onChangePayload((p) => ({ ...p, deductions: { ...(p.deductions ?? {}), sec_80ccd_1b: v } }))
                      }
                    />
                    <CurrencyInput
                      label="Health Insurance — Self, Spouse & Kids"
                      section="Sec 80D"
                      maxCap={(prof.age ?? 30) >= 60 ? 50000 : 25000}
                      value={ded.sec_80d_self ?? 0}
                      hint="Includes ₹5,000 preventive checkup."
                      eli5="Up to ₹25,000 (₹50,000 if 60+) including ₹5,000 preventive health checkups."
                      quickPresets={[{ label: '₹25k', value: 25000 }]}
                      onChange={(v) =>
                        onChangePayload((p) => ({ ...p, deductions: { ...(p.deductions ?? {}), sec_80d_self: v } }))
                      }
                    />
                    <div className="space-y-2">
                      <CurrencyInput
                        label="Parents Health Insurance / Medical Spend"
                        section="Sec 80D"
                        maxCap={ded.parents_senior_citizen ? 50000 : 25000}
                        value={ded.sec_80d_parents ?? 0}
                        hint="Up to ₹50,000 if senior citizen parents (60+)."
                        eli5="Up to ₹50,000 if either parent is 60+ (even uninsured senior citizen medical bills paid digitally count!)."
                        quickPresets={[{ label: 'Senior ₹50k', value: 50000 }]}
                        onChange={(v) =>
                          onChangePayload((p) => ({ ...p, deductions: { ...(p.deductions ?? {}), sec_80d_parents: v } }))
                        }
                      />
                      <label className="inline-flex items-center gap-2 text-xs text-stone-600 dark:text-slate-300 px-1 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={Boolean(ded.parents_senior_citizen)}
                          onChange={(e) =>
                            onChangePayload((p) => ({
                              ...p,
                              deductions: { ...(p.deductions ?? {}), parents_senior_citizen: e.target.checked },
                            }))
                          }
                          className="rounded accent-emerald-600"
                        />
                        <span>Parents are Senior Citizens (60+ years) — doubles limit to ₹50,000</span>
                      </label>
                    </div>
                  </div>

                  {/* DEDICATED LOANS & EMIs TAX SHIELD CHECKUP */}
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

                    <CurrencyInput
                      label="Education Loan Interest Paid (Self, Spouse, or Children)"
                      section="Sec 80E"
                      badge="100% Uncapped · 8 Yrs"
                      value={ded.sec_80e ?? 0}
                      hint="Old Regime deduction on interest component only (principal is not deductible u/s 80E)."
                      eli5="Every rupee of interest paid to a bank or notified financial institution for higher education is 100% deductible with NO upper rupee cap for up to 8 consecutive years!"
                      onChange={(v) =>
                        onChangePayload((p) => ({ ...p, deductions: { ...(p.deductions ?? {}), sec_80e: v } }))
                      }
                    />

                    <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-4 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                          Do you have a Car or Two-Wheeler Loan?
                        </span>
                        <Eli5Tooltip
                          term="Car & EV Loan Tax Rules"
                          section="Sec 80EEB / 37"
                          explanation="Personal petrol/diesel car loans have ₹0 tax benefit for salaried employees. Electric Vehicle loans sanctioned between Apr 2019 & Mar 2023 get up to ₹1.5L u/s 80EEB."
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
                                onChangePayload((p) => ({ ...p, deductions: { ...(p.deductions ?? {}), sec_80eeb: 0 } }));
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
                          value={ded.sec_80eeb ?? 0}
                          hint="Applicable in Old Regime for EV loans sanctioned between 1 Apr 2019 and 31 Mar 2023."
                          onChange={(v) =>
                            onChangePayload((p) => ({ ...p, deductions: { ...(p.deductions ?? {}), sec_80eeb: v } }))
                          }
                        />
                      )}
                      {carLoanKind === 'petrol_salaried' && (
                        <div className="rounded-xl bg-amber-50/80 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 p-3 text-xs text-amber-950 dark:text-amber-200">
                          <strong>Myth-Buster — ₹0 Deduction (No ITR Entry Needed):</strong> Personal petrol/diesel car or
                          bike loan EMIs are treated as personal consumption for salaried taxpayers.
                        </div>
                      )}
                      {carLoanKind === 'business_car' && (
                        <div className="rounded-xl bg-emerald-50/80 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 p-3 text-xs text-emerald-950 dark:text-emerald-200">
                          <strong>Freelance / Business Vehicle Rule:</strong> Under regular ITR-3 books, business-use loan
                          interest & 15% depreciation are deductible u/s 36/32 (already covered under 44ADA 50%).
                        </div>
                      )}
                    </div>

                    <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-4 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-800 dark:text-slate-100">
                          Do you have a Personal, Gold, or Top-Up Loan? (End-Use Check)
                        </span>
                        <Eli5Tooltip
                          term="End-Use of Borrowed Funds Rule"
                          section="Sec 24(b)"
                          explanation="Tax law cares about WHERE the loan money was spent, not what the bank called the loan!"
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
                                  house_property: { ...(p.house_property ?? {}), renovation_loan_interest: 0 },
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
                          or gadgets have zero income tax deduction.
                        </div>
                      )}
                      {personalLoanUse === 'home_renovation' && (
                        <CurrencyInput
                          label="Personal / Gold / Top-Up Loan Interest Used for Home Repair / Renovation"
                          section="Sec 24(b)"
                          badge="End-Use Allowed!"
                          maxCap={(hp.type ?? 'self_occupied') === 'self_occupied' ? 30000 : undefined}
                          value={hp.renovation_loan_interest ?? 0}
                          hint="Capped at ₹30,000/yr for Self-Occupied home repair within the overall ₹2,00,000 Sec 24(b) Old Regime cap."
                          onChange={(v) =>
                            onChangePayload((p) => ({
                              ...p,
                              house_property: { ...(p.house_property ?? {}), renovation_loan_interest: v },
                            }))
                          }
                        />
                      )}
                    </div>

                    <details className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 p-4">
                      <summary className="text-xs font-semibold text-slate-800 dark:text-slate-200 cursor-pointer">
                        First-Time Affordable Home Buyer Extra Interest u/s 80EE / 80EEA (Over & Above ₹2L Sec 24b)?
                      </summary>
                      <div className="mt-3">
                        <CurrencyInput
                          label="Additional Home Loan Interest u/s 80EE / 80EEA"
                          section="Sec 80EEA"
                          maxCap={150000}
                          value={ded.sec_80ee_80eea ?? 0}
                          hint="Up to ₹1,50,000 extra Old Regime deduction over ₹2L Sec 24(b) for eligible affordable housing loans."
                          onChange={(v) =>
                            onChangePayload((p) => ({
                              ...p,
                              deductions: { ...(p.deductions ?? {}), sec_80ee_80eea: v },
                            }))
                          }
                        />
                      </div>
                    </details>
                  </div>
                </>
              )}

              {/* Taxes Already Paid */}
              <div className="pt-4 border-t border-stone-200/80 dark:border-slate-800 space-y-3">
                <h3 className="text-sm font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
                  {country === 'AU'
                    ? 'Taxes Already Paid (PAYG Withheld & BAS Instalments)'
                    : country === 'US'
                    ? 'Taxes Already Paid (W-2 Withholding & 1040-ES Estimated)'
                    : 'Taxes Already Deducted (TDS / Form 26AS / Advance Tax)'}
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                  <CurrencyInput
                    label={
                      country === 'AU'
                        ? 'PAYG Withheld (STP Salary)'
                        : country === 'US'
                        ? 'Federal W-2 Withholding'
                        : 'TDS on Salary (Form 16)'
                    }
                    country={country}
                    value={
                      country === 'AU'
                        ? tp.payg_withheld ?? tp.tds_salary ?? 0
                        : country === 'US'
                        ? tp.federal_withheld ?? tp.tds_salary ?? 0
                        : tp.tds_salary ?? 0
                    }
                    hint="Tax already withheld by your employer."
                    eli5="Credited dollar-for-dollar against your final tax bill."
                    onChange={(v) =>
                      onChangePayload((p) => ({
                        ...p,
                        taxes_paid: {
                          ...(p.taxes_paid ?? {}),
                          tds_salary: v,
                          payg_withheld: country === 'AU' ? v : p.taxes_paid?.payg_withheld,
                          federal_withheld: country === 'US' ? v : p.taxes_paid?.federal_withheld,
                        },
                      }))
                    }
                  />
                  {country === 'AU' ? (
                    <CurrencyInput
                      label="BAS PAYG Instalments (5A)"
                      country="AU"
                      value={tp.payg_instalments ?? 0}
                      hint="Quarterly PAYG instalments prepaid on BAS."
                      eli5="Total quarterly 5A PAYG instalments paid for Sole Trader or Company."
                      onChange={(v) =>
                        onChangePayload((p) => ({
                          ...p,
                          taxes_paid: { ...(p.taxes_paid ?? {}), payg_instalments: v },
                        }))
                      }
                    />
                  ) : (
                    <CurrencyInput
                      label={country === 'US' ? '1099 Withholding' : 'Other TDS (Bank FD 194A / Freelance 194J)'}
                      country={country}
                      value={tp.tds_other ?? 0}
                      hint="Check Form 26AS / 1099 boxes."
                      eli5="Withholding deducted on interest, dividends, or freelance invoices."
                      onChange={(v) =>
                        onChangePayload((p) => ({
                          ...p,
                          taxes_paid: { ...(p.taxes_paid ?? {}), tds_other: v },
                        }))
                      }
                    />
                  )}
                  {country !== 'AU' && (
                    <CurrencyInput
                      label={country === 'US' ? 'Form 1040-ES Estimated Tax Paid' : 'Advance Tax & TCS Paid'}
                      country={country}
                      value={(tp.advance_tax ?? 0) + (tp.tcs ?? 0)}
                      hint="Quarterly estimated/advance tax payments."
                      eli5="Quarterly estimated tax payments made during the year."
                      onChange={(v) =>
                        onChangePayload((p) => ({
                          ...p,
                          taxes_paid: { ...(p.taxes_paid ?? {}), advance_tax: v, tcs: 0 },
                        }))
                      }
                    />
                  )}
                </div>
              </div>
            </section>
          )}

          {/* STEP 5: REGIME SHOWDOWN & FINAL FILING PACK */}
          {(expertMode || step === 5) && (
            <section className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-6">
              <div className="rounded-2xl bg-slate-900 dark:bg-emerald-950/70 border border-slate-800 dark:border-emerald-700/60 p-6 text-white">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <div className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 border border-emerald-400/40 px-3 py-0.5 text-xs font-semibold text-emerald-300 mb-2">
                      <Sparkles className="w-3.5 h-3.5" />
                      <span>
                        Optimal Tax Verdict · {country} {calculation.assessment_year}
                      </span>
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

              <div className="overflow-x-auto rounded-2xl border border-stone-200 dark:border-slate-800">
                <table className="w-full text-sm text-left">
                  <thead className="bg-[#F4F2EC] dark:bg-slate-950 text-xs uppercase tracking-wider text-stone-600 dark:text-slate-400">
                    <tr>
                      <th className="py-3.5 px-4">Computation Line Item</th>
                      <th className="py-3.5 px-4 text-right">
                        {country === 'AU'
                          ? entityType === 'company'
                            ? calculation.new_regime.regime === 'standard_company'
                              ? 'Standard Company (30%)'
                              : 'Base Rate Entity (25%)'
                            : `Active AU (${calculation.new_regime.regime})`
                          : country === 'US'
                          ? entityType === 'c_corp'
                            ? 'Form 1120 (21%)'
                            : 'Standard Deduction'
                          : 'New Regime (115BAC)'}
                        <span className="ml-1.5 px-2 py-0.5 rounded-full bg-emerald-600 text-white text-[10px]">
                          ACTIVE
                        </span>
                      </th>
                      <th className="py-3.5 px-4 text-right">
                        {country === 'AU'
                          ? entityType === 'company'
                            ? calculation.old_regime.regime === 'base_rate_entity'
                              ? 'Base Rate Entity (25%)'
                              : 'Standard Company (30%)'
                            : 'Baseline (No Deductions)'
                          : country === 'US'
                          ? 'Schedule A Itemized'
                          : 'Old Regime'}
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
                        Less: Deductions & Exemptions
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -
                        {formatMoney(
                          calculation.new_regime.standard_deduction +
                            calculation.new_regime.exemptions_total +
                            calculation.new_regime.chapter_via_deductions,
                          country
                        )}
                      </td>
                      <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                        -
                        {formatMoney(
                          calculation.old_regime.standard_deduction +
                            calculation.old_regime.exemptions_total +
                            calculation.old_regime.chapter_via_deductions,
                          country
                        )}
                      </td>
                    </tr>
                    <tr className="bg-stone-50/80 dark:bg-slate-900/50 font-semibold">
                      <td className="py-3 px-4 font-sans text-slate-900 dark:text-white">Net Taxable Income</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.new_regime.total_taxable_income, country)}</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.old_regime.total_taxable_income, country)}</td>
                    </tr>
                    <tr>
                      <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">Primary Slab / Bracket Tax</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.new_regime.slab_tax, country)}</td>
                      <td className="py-3 px-4 text-right">{formatMoney(calculation.old_regime.slab_tax, country)}</td>
                    </tr>
                    {country === 'AU' && (
                      <>
                        <tr>
                          <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                            Add: Medicare Levy (2%) & MLS Surcharge
                          </td>
                          <td className="py-3 px-4 text-right">
                            {formatMoney(
                              (calculation.new_regime.medicare_levy ?? calculation.new_regime.cess) +
                                (calculation.new_regime.medicare_levy_surcharge ?? 0),
                              country
                            )}
                          </td>
                          <td className="py-3 px-4 text-right">
                            {formatMoney(
                              (calculation.old_regime.medicare_levy ?? calculation.old_regime.cess) +
                                (calculation.old_regime.medicare_levy_surcharge ?? 0),
                              country
                            )}
                          </td>
                        </tr>
                        {(calculation.new_regime.help_repayment ?? 0) > 0 && (
                          <tr>
                            <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                              Add: Marginal HELP Repayment
                            </td>
                            <td className="py-3 px-4 text-right">
                              {formatMoney(calculation.new_regime.help_repayment ?? 0, country)}
                            </td>
                            <td className="py-3 px-4 text-right">
                              {formatMoney(calculation.old_regime.help_repayment ?? 0, country)}
                            </td>
                          </tr>
                        )}
                      </>
                    )}
                    {country === 'US' && (calculation.new_regime.self_employment_tax ?? 0) > 0 && (
                      <tr>
                        <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                          Add: Schedule SE Self-Employment Tax
                        </td>
                        <td className="py-3 px-4 text-right">
                          {formatMoney(calculation.new_regime.self_employment_tax ?? 0, country)}
                        </td>
                        <td className="py-3 px-4 text-right">
                          {formatMoney(calculation.old_regime.self_employment_tax ?? 0, country)}
                        </td>
                      </tr>
                    )}
                    {country === 'IN' && (
                      <>
                        <tr>
                          <td className="py-3 px-4 font-sans text-emerald-700 dark:text-emerald-400 flex items-center gap-1.5">
                            <span>Less: Sec 87A Rebate & Marginal Relief</span>
                            <Eli5Tooltip
                              term="Sec 87A & Marginal Relief"
                              explanation="Up to ₹60,000 rebate makes normal income up to ₹12L tax-free in AY 2026-27."
                            />
                          </td>
                          <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                            -{formatMoney(calculation.new_regime.rebate_87a + calculation.new_regime.marginal_relief, country)}
                          </td>
                          <td className="py-3 px-4 text-right text-emerald-700 dark:text-emerald-400">
                            -{formatMoney(calculation.old_regime.rebate_87a + calculation.old_regime.marginal_relief, country)}
                          </td>
                        </tr>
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
                      </>
                    )}
                    <tr className="bg-stone-100/90 dark:bg-slate-800/80 font-bold text-slate-900 dark:text-white">
                      <td className="py-3.5 px-4 font-sans">Total Tax Liability</td>
                      <td className="py-3.5 px-4 text-right">{formatMoney(calculation.new_regime.total_tax_liability, country)}</td>
                      <td className="py-3.5 px-4 text-right">{formatMoney(calculation.old_regime.total_tax_liability, country)}</td>
                    </tr>
                    <tr>
                      <td className="py-3 px-4 font-sans text-stone-600 dark:text-slate-400">
                        Less: Total Taxes Paid (Withholding / Instalments)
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

                <div className="rounded-2xl border border-emerald-300/80 dark:border-emerald-800/70 bg-emerald-50/50 dark:bg-emerald-950/30 p-5 flex flex-col justify-between gap-4 no-print">
                  <div>
                    <div className="text-sm font-bold text-slate-900 dark:text-white mb-1">
                      Ready-to-Upload Filing Pack
                    </div>
                    <p className="text-xs text-stone-600 dark:text-slate-300">
                      Export your structured return JSON for{' '}
                      <code className="font-mono">
                        {country === 'AU'
                          ? 'my.gov.au (ATO Online)'
                          : country === 'US'
                          ? 'IRS E-File / Direct Pay'
                          : 'eportal.incometax.gov.in'}
                      </code>
                      :
                    </p>
                    {country !== 'AU' && (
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
                    )}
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
                    Downloaded {country} Return JSON Preview
                  </summary>
                  <pre className="mt-3 max-h-56 overflow-auto text-[11px] font-mono text-slate-300">{jsonPreview}</pre>
                </details>
              )}

              {/* Country-Specific 5-Step Verification Checklists */}
              {payload.country === 'AU' && (
                <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-5">
                  <div className="flex items-center gap-2 mb-3">
                    <FileCheck2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      5-Step ATO myGov / myTax & OSfB Lodgement Checklist
                    </h3>
                  </div>
                  <div className="space-y-2">
                    {[
                      'Confirm Single Touch Payroll (STP) Income Statement is marked "Tax ready" in myGov.',
                      'Verify bank interest, ASX franked dividends & franking credits (Div 207) in ATO Pre-Fill.',
                      'Lodge Notice of Intent (NAT 71121) for any personal deductible super u/s 290-170 BEFORE lodging.',
                      'Log in to my.gov.au -> ATO -> Prepare Return (or Online Services for Business for Company/BAS).',
                      'Submit return and archive your ATO Notice of Assessment (NOA) for the 2-year amendment window.',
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
              )}

              {payload.country === 'US' && (
                <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-5">
                  <div className="flex items-center gap-2 mb-3">
                    <FileCheck2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      5-Step IRS Form 1040 / 1120-S E-File Verification Checklist
                    </h3>
                  </div>
                  <div className="space-y-2">
                    {[
                      'Match all W-2, 1099-NEC, 1099-INT, 1099-DIV, and 1099-B boxes to your IRS Wage & Income Transcript.',
                      'Attach Schedule C, Schedule SE, and Form 8995 (20% QBI § 199A) if self-employed or S-Corp.',
                      'Confirm Standard Deduction vs OBBBA Schedule A Itemized ($40,000 SALT cap).',
                      'E-file Form 1040 by April 15 (or Form 1120-S by March 15) with Direct Deposit routing details.',
                      'Submit any balance due at irs.gov/payments/direct-pay under the primary taxpayer SSN.',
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
              )}

              {payload.country === 'IN' && (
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
              )}
            </section>
          )}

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
                Live {country} Tax Meter
              </span>
              <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-stone-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                {isCalculating ? 'Updating...' : calculation.itr_form.recommended}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div className="rounded-2xl p-3.5 border border-emerald-500 bg-emerald-50/70 dark:bg-emerald-950/40">
                <div className="text-[11px] font-semibold text-stone-600 dark:text-slate-300">
                  {country === 'AU'
                    ? entityType === 'company'
                      ? calculation.new_regime.regime === 'standard_company'
                        ? 'Standard Company (30%) ACTIVE'
                        : 'Base Rate Entity (25%) ACTIVE'
                      : 'Active AU Tax'
                    : country === 'US'
                    ? 'Standard'
                    : 'New Regime'}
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
                  {country === 'AU'
                    ? entityType === 'company'
                      ? calculation.old_regime.regime === 'base_rate_entity'
                        ? 'Base Rate Entity (25%)'
                        : 'Standard Company (30%)'
                      : 'No Deductions'
                    : country === 'US'
                    ? 'Itemized'
                    : 'Old Regime'}
                </div>
                <div className="text-lg font-mono font-bold text-slate-900 dark:text-white mt-1 tabular-nums">
                  {formatMoney(calculation.old_regime.total_tax_liability, country)}
                </div>
                <div className="text-[10px] text-stone-500 dark:text-slate-400 mt-0.5">
                  Eff. {calculation.old_regime.effective_tax_rate_pct}%
                </div>
              </div>
            </div>

            <div className="rounded-2xl bg-emerald-600 dark:bg-emerald-500 text-white dark:text-slate-950 p-4">
              <div className="text-[11px] uppercase tracking-wider font-semibold opacity-90">
                {country === 'AU' ? 'Deduction / Offset Savings' : 'Automatic Regime Savings'}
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

            <div className="space-y-2 pt-2 border-t border-stone-200/80 dark:border-slate-800">
              <div className="text-xs font-semibold text-slate-800 dark:text-slate-200">
                {country === 'AU'
                  ? 'ATO Stage 3 / Corporate Bracket Breakdown'
                  : country === 'US'
                  ? 'Federal Bracket Breakdown'
                  : 'Winning Regime Slab Breakdown'}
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
              Simulate Extra Tax Savings & Residency →
            </button>
          </div>
        </aside>
      </div>
    </div>
  );
};
