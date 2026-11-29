import React from 'react';
import {
  BookOpen,
  Bot,
  Calculator,
  FileSearch,
  FileWarning,
  Globe,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  UserCheck,
} from 'lucide-react';
import type { AssessmentYear, CountryCode, DemoPersona, NavTab } from '../types/tax';
import type { HealthInfo } from '../lib/api';

interface TopNavBarProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  country: CountryCode;
  onChangeCountry: (country: CountryCode) => void;
  assessmentYear: AssessmentYear;
  onChangeAssessmentYear: (ay: AssessmentYear) => void;
  darkMode: boolean;
  onToggleDarkMode: () => void;
  personas: DemoPersona[];
  activePersonaId: string | null;
  onLoadPersona: (persona: DemoPersona) => void;
  health: HealthInfo;
}

const NAV_ITEMS: { id: NavTab; label: string; shortLabel: string; icon: React.FC<{ className?: string }> }[] = [
  { id: 'wizard', label: 'Guided Filing Wizard', shortLabel: 'File Taxes', icon: Calculator },
  { id: 'audit', label: 'Audit Past Taxes', shortLabel: 'Audit ITR', icon: FileSearch },
  { id: 'optimizer', label: 'Tax Optimizer & Simulators', shortLabel: 'Optimizer', icon: Sparkles },
  { id: 'portal-guide', label: 'Portal Document Guide', shortLabel: 'Portal Guide', icon: BookOpen },
  { id: 'notice-decoder', label: 'Notice Decoder', shortLabel: 'Notices', icon: FileWarning },
  { id: 'copilot', label: 'Live Tax Law Copilot', shortLabel: 'AI Copilot', icon: Bot },
];

const AY_OPTIONS_BY_COUNTRY: Record<CountryCode, { value: AssessmentYear; label: string }[]> = {
  AU: [
    { value: '2025-26', label: 'FY 2025-26 (Stage 3 · Marginal HELP · 12% SG)' },
    { value: '2024-25', label: 'FY 2024-25 (Stage 3 · 11.5% SG)' },
  ],
  IN: [
    { value: '2026-27', label: 'AY 2026-27 (FY 2025-26 · ₹12L Zero-Tax)' },
    { value: '2025-26', label: 'AY 2025-26 (FY 2024-25)' },
    { value: '2024-25', label: 'AY 2024-25 (FY 2023-24)' },
    { value: '2027-28', label: 'TY 2026-27 (New Income-Tax Act 2025)' },
  ],
  US: [
    { value: '2025', label: 'TY 2025 (OBBBA · $40k SALT · 100% Bonus)' },
    { value: '2026', label: 'TY 2026 (Rev. Proc. 2025-32 · $24.5k 401k)' },
  ],
};

const PERSONA_SHORT_LABELS: Record<string, string> = {
  riya: 'Riya — Salaried Beginner',
  aarav: 'Aarav — Tech RSUs & Capital Gains',
  priya: 'Priya — Freelancer 44ADA',
  rohan: 'Rohan — Audit Botched Past ITR',
  in_presumptive_44ad_vikram: 'Vikram — Sec 44AD Trader',
  in_company_115baa_nexa: 'Nexa — Pvt Ltd 115BAA',
  au_individual_maya: 'Maya — Individual + Audit',
  au_sole_trader_liam: 'Liam — Sole Trader SBITO/IAWO',
  au_company_acme: 'Acme — Pty Ltd 25% BRE',
  us_individual_alex: 'Alex — Form 1040 + Sch C',
  us_scorp_summit: 'Summit — S-Corp 1120-S',
  us_audit_cp2000_dana: 'Dana — CP2000 Audit',
};

export const TopNavBar: React.FC<TopNavBarProps> = ({
  activeTab,
  onSelectTab,
  country,
  onChangeCountry,
  assessmentYear,
  onChangeAssessmentYear,
  darkMode,
  onToggleDarkMode,
  personas,
  activePersonaId,
  onLoadPersona,
  health,
}) => {
  const ayOptions = AY_OPTIONS_BY_COUNTRY[country] || AY_OPTIONS_BY_COUNTRY.IN;
  const filteredPersonas = personas.filter((p) => p.country === country);
  const visiblePersonas = filteredPersonas.length > 0 ? filteredPersonas : personas;

  const subtitle =
    country === 'AU'
      ? 'ATO-accurate myTax, Sole Trader & Company Tax + Pre-Fill Auditor'
      : country === 'US'
      ? 'IRS-accurate Form 1040, S-Corp 1120-S & CP2000 Transcript Auditor'
      : 'Rupee-accurate ITR Filing, AIS Return Auditor & Statutory Tax Copilot';

  return (
    <header className="sticky top-0 z-30 border-b border-stone-200/90 dark:border-slate-800/90 bg-[#FAF9F6]/95 dark:bg-[#0B0F17]/95 backdrop-blur-md no-print">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Top Row: Brand + Jurisdiction + AY + Theme */}
        <div className="flex flex-wrap items-center justify-between gap-3 py-3">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => onSelectTab('wizard')}
              className="flex items-center gap-2.5 text-left group cursor-pointer"
            >
              <div className="w-9 h-9 rounded-xl bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 flex items-center justify-center shadow-sm group-hover:scale-105 transition-transform">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-serif text-2xl tracking-tight leading-none text-slate-900 dark:text-white">
                    TaxFiler
                  </span>
                  <span className="text-[10px] font-mono uppercase tracking-widest px-2 py-0.5 rounded-full bg-emerald-100/90 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 border border-emerald-300/60 dark:border-emerald-800">
                    100% Deterministic
                  </span>
                </div>
                <p className="text-[11px] text-stone-500 dark:text-slate-400 hidden sm:block">{subtitle}</p>
              </div>
            </button>
          </div>

          {/* Controls: Country, Assessment Year, Status, Dark Mode */}
          <div className="flex flex-wrap items-center gap-2">
            {/* 1-Click Country Switcher */}
            <div
              role="group"
              aria-label="Jurisdiction selector"
              className="inline-flex rounded-full border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-0.5"
            >
              <button
                type="button"
                aria-pressed={country === 'AU'}
                onClick={() => onChangeCountry('AU')}
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
                  country === 'AU'
                    ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950 shadow-sm'
                    : 'text-stone-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                {country === 'AU' && <Globe className="w-3.5 h-3.5" />}
                <span>AU · Australia</span>
              </button>
              <button
                type="button"
                aria-pressed={country === 'IN'}
                onClick={() => onChangeCountry('IN')}
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
                  country === 'IN'
                    ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950 shadow-sm'
                    : 'text-stone-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                {country === 'IN' && <Globe className="w-3.5 h-3.5" />}
                <span>IN · India</span>
              </button>
              <button
                type="button"
                aria-pressed={country === 'US'}
                onClick={() => onChangeCountry('US')}
                className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer ${
                  country === 'US'
                    ? 'bg-slate-900 text-white dark:bg-emerald-500 dark:text-slate-950 shadow-sm'
                    : 'text-stone-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                {country === 'US' && <Globe className="w-3.5 h-3.5" />}
                <span>US · USA</span>
              </button>
            </div>

            {/* Assessment / Financial / Tax Year Selector */}
            <select
              aria-label="Tax Year"
              value={assessmentYear}
              onChange={(e) => onChangeAssessmentYear(e.target.value as AssessmentYear)}
              className="rounded-full border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-slate-800 dark:text-slate-200 focus:outline-none focus:border-emerald-500 cursor-pointer"
            >
              {ayOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            {/* Engine Connection Pill */}
            <span
              title={
                health.backend_connected
                  ? 'Connected to Python FastAPI + Deterministic Tax Engine'
                  : 'Running with client-side deterministic engine fallback'
              }
              className="hidden md:inline-flex items-center gap-1.5 rounded-full border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-stone-600 dark:text-slate-300"
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  health.backend_connected ? 'bg-emerald-500' : 'bg-amber-500'
                }`}
              />
              <span>{health.backend_connected ? 'Tax Engine Live' : 'Local Engine Ready'}</span>
            </span>

            {/* Dark Mode Toggle */}
            <button
              type="button"
              onClick={onToggleDarkMode}
              aria-label={darkMode ? 'Switch to Warm Paper Light Mode' : 'Switch to Dark Mode'}
              className="rounded-full border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-2 text-stone-700 dark:text-slate-200 hover:border-emerald-500/60 transition-colors cursor-pointer"
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav aria-label="Main modules" className="flex items-center gap-1 overflow-x-auto pb-2.5 pt-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={`inline-flex items-center gap-2 whitespace-nowrap rounded-full px-3.5 py-2 text-xs sm:text-sm font-medium transition-all cursor-pointer ${
                  active
                    ? 'bg-slate-900 text-white dark:bg-white dark:text-slate-950 shadow-sm'
                    : 'text-stone-600 dark:text-slate-300 hover:bg-stone-200/60 dark:hover:bg-slate-800/80 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="hidden lg:inline">{item.label}</span>
                <span className="lg:hidden">{item.shortLabel}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* 1-Click Demo Personas Bar */}
      <div className="border-t border-stone-200/70 dark:border-slate-800/80 bg-[#F4F2EC]/80 dark:bg-slate-900/60">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2 flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-wider text-stone-500 dark:text-slate-400 mr-1">
            <UserCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
            <span>1-Click {country} Demo Personas:</span>
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {visiblePersonas.map((p) => {
              const isSelected = activePersonaId === p.id;
              const label = PERSONA_SHORT_LABELS[p.id] || `${p.name} — ${p.badge}`;
              return (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => onLoadPersona(p)}
                  title={p.tagline}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium transition-all cursor-pointer border ${
                    isSelected
                      ? 'border-emerald-600 bg-emerald-600 text-white dark:bg-emerald-500 dark:text-slate-950 dark:border-emerald-400 shadow-sm'
                      : p.mode === 'audit'
                      ? 'border-amber-300/80 dark:border-amber-800/70 bg-amber-50/80 dark:bg-amber-950/40 text-amber-900 dark:text-amber-200 hover:border-amber-500'
                      : 'border-stone-200 dark:border-slate-700 bg-white dark:bg-slate-800/90 text-slate-700 dark:text-slate-200 hover:border-emerald-500/60'
                  }`}
                >
                  <span>{label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </header>
  );
};
