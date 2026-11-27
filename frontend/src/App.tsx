import React, { useEffect, useState } from 'react';
import type {
  AssessmentYear,
  AuditPayload,
  CalculateResponse,
  CountryCode,
  DemoPersona,
  NavTab,
  TaxPayload,
} from './types/tax';
import {
  calculateTaxesApi,
  checkBackendHealth,
  fetchPersonaById,
  fetchPersonas,
  type HealthInfo,
} from './lib/api';
import {
  createDefaultTaxPayload,
  FALLBACK_PERSONAS,
  fallbackCalculateTaxes,
} from './lib/fallbacks';
import { TopNavBar } from './components/TopNavBar';
import { GuidedWizard } from './components/GuidedWizard';
import { PastTaxAuditor } from './components/PastTaxAuditor';
import { TaxOptimizerStudio } from './components/TaxOptimizerStudio';
import { PortalConcierge } from './components/PortalConcierge';
import { NoticeDecoder } from './components/NoticeDecoder';
import { LiveTaxCopilot } from './components/LiveTaxCopilot';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<NavTab>('wizard');
  const [darkMode, setDarkMode] = useState<boolean>(() => {
    if (typeof window !== 'undefined') {
      return window.localStorage.getItem('taxfiler_theme') === 'dark';
    }
    return false;
  });

  const [personas, setPersonas] = useState<DemoPersona[]>(FALLBACK_PERSONAS);
  const [activePersonaId, setActivePersonaId] = useState<string | null>('riya');
  const [selectedSituations, setSelectedSituations] = useState<string[]>(['salary', 'interest', 'rent']);

  const [taxPayload, setTaxPayload] = useState<TaxPayload>(() => {
    const riya = FALLBACK_PERSONAS[0];
    return riya ? riya.tax_input : createDefaultTaxPayload('IN', '2026-27');
  });
  const [auditPayload, setAuditPayload] = useState<AuditPayload | undefined>(
    FALLBACK_PERSONAS.find((p) => p.id === 'rohan')?.audit_input
  );

  const [calculation, setCalculation] = useState<CalculateResponse>(() => fallbackCalculateTaxes(taxPayload));
  const [isCalculating, setIsCalculating] = useState<boolean>(false);
  const [health, setHealth] = useState<HealthInfo>({
    status: 'checking',
    ai_available: false,
    live_web_enabled: true,
    backend_connected: false,
  });

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) {
      root.classList.add('dark');
      window.localStorage.setItem('taxfiler_theme', 'dark');
    } else {
      root.classList.remove('dark');
      window.localStorage.setItem('taxfiler_theme', 'light');
    }
  }, [darkMode]);

  useEffect(() => {
    checkBackendHealth().then(setHealth);
    fetchPersonas().then((list) => {
      if (list.length > 0) setPersonas(list);
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    setIsCalculating(true);
    calculateTaxesApi(taxPayload)
      .then((res) => {
        if (!cancelled) setCalculation(res);
      })
      .finally(() => {
        if (!cancelled) setIsCalculating(false);
      });
    return () => {
      cancelled = true;
    };
  }, [taxPayload]);

  const handleChangeCountry = (country: CountryCode) => {
    setActivePersonaId(null);
    if (country === 'US') {
      setTaxPayload((prev) => ({
        ...prev,
        country: 'US',
        taxpayer_profile: { ...prev.taxpayer_profile, name: 'Alex Morgan', pan: '901-23-4567', filing_status: 'single' },
        salary: { ...prev.salary, gross_salary: 145000 },
        capital_gains: { ...prev.capital_gains, stcg_111a_post_jul23: 5000, ltcg_112a_post_jul23: 18000 },
        other_income: { ...prev.other_income, savings_interest: 3200, fd_interest: 0, dividends: 1800 },
        deductions: { ...prev.deductions, us_itemized_deductions: 19500 },
        taxes_paid: { ...prev.taxes_paid, tds_salary: 24500, tds_other: 0, advance_tax: 0 },
      }));
      setActiveTab('wizard');
    } else {
      const riya = personas[0] || FALLBACK_PERSONAS[0];
      setTaxPayload(riya.tax_input);
      setActivePersonaId(riya.id);
    }
  };

  const handleChangeAssessmentYear = (ay: AssessmentYear) => {
    setTaxPayload((prev) => ({ ...prev, assessment_year: ay }));
  };

  const handleLoadPersona = async (personaSummary: DemoPersona) => {
    setActivePersonaId(personaSummary.id);
    const full = (await fetchPersonaById(personaSummary.id)) || personaSummary;
    const baseDefault = createDefaultTaxPayload(full.country || 'IN', full.assessment_year || '2026-27');
    const mergedTax: TaxPayload = {
      ...baseDefault,
      ...(full.tax_input || {}),
      country: full.country || 'IN',
      assessment_year: (full.assessment_year || '2026-27') as AssessmentYear,
      taxpayer_profile: { ...baseDefault.taxpayer_profile, ...(full.tax_input?.taxpayer_profile || {}) },
      salary: { ...baseDefault.salary, ...(full.tax_input?.salary || {}) },
      house_property: { ...baseDefault.house_property, ...(full.tax_input?.house_property || {}) },
      business_profession: { ...baseDefault.business_profession, ...(full.tax_input?.business_profession || {}) },
      capital_gains: { ...baseDefault.capital_gains, ...(full.tax_input?.capital_gains || {}) },
      other_income: { ...baseDefault.other_income, ...(full.tax_input?.other_income || {}) },
      deductions: { ...baseDefault.deductions, ...(full.tax_input?.deductions || {}) },
      taxes_paid: { ...baseDefault.taxes_paid, ...(full.tax_input?.taxes_paid || {}) },
    };
    setTaxPayload(mergedTax);
    if (Array.isArray(full.life_situations) && full.life_situations.length > 0) {
      const normalized = full.life_situations.map((s) => {
        if (s === 'bank_interest') return 'interest';
        if (s === 'stocks_mf') return 'stocks';
        if (s === 'home_loan' || s === 'rent') return 'homeloan';
        if (s === 'foreign_rsu') return 'foreign';
        if (s === 'senior_parents') return 'parents';
        return s;
      });
      setSelectedSituations(Array.from(new Set(normalized)));
    }
    if (full.audit_input) {
      setAuditPayload(full.audit_input);
    }
    if (full.mode === 'audit' || full.id.includes('rohan')) {
      setActiveTab('audit');
    } else {
      setActiveTab('wizard');
    }
  };

  const handleToggleSituation = (id: string) => {
    setSelectedSituations((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#FAF9F6] dark:bg-[#0B0F17] text-slate-900 dark:text-slate-100 transition-colors">
      <TopNavBar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        country={taxPayload.country}
        onChangeCountry={handleChangeCountry}
        assessmentYear={taxPayload.assessment_year}
        onChangeAssessmentYear={handleChangeAssessmentYear}
        darkMode={darkMode}
        onToggleDarkMode={() => setDarkMode((v) => !v)}
        personas={personas}
        activePersonaId={activePersonaId}
        onLoadPersona={handleLoadPersona}
        health={health}
      />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
        {activeTab === 'wizard' && (
          <GuidedWizard
            payload={taxPayload}
            onChangePayload={(updater) => {
              setActivePersonaId(null);
              setTaxPayload(updater);
            }}
            calculation={calculation}
            isCalculating={isCalculating}
            selectedSituations={selectedSituations}
            onToggleSituation={handleToggleSituation}
            onNavigateTab={setActiveTab}
          />
        )}

        {activeTab === 'audit' && <PastTaxAuditor initialAuditPayload={auditPayload} />}

        {activeTab === 'optimizer' && <TaxOptimizerStudio payload={taxPayload} />}

        {activeTab === 'portal-guide' && <PortalConcierge onNavigateTab={setActiveTab} />}

        {activeTab === 'notice-decoder' && <NoticeDecoder />}

        {activeTab === 'copilot' && (
          <LiveTaxCopilot assessmentYear={taxPayload.assessment_year} country={taxPayload.country} />
        )}
      </main>

      <footer className="border-t border-stone-200/80 dark:border-slate-800/80 py-6 mt-12 no-print">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-stone-500 dark:text-slate-400">
          <div>
            <strong className="text-slate-800 dark:text-slate-200">TaxFiler</strong> · Deterministic Indian Income-Tax
            Engine (AY 2024-25 to TY 2026-27) & US Form 1040 Multi-Country Architecture
          </div>
          <div>
            100% deterministic statutory math · Always verify final AIS & Form 26AS on{' '}
            <a
              href="https://eportal.incometax.gov.in"
              target="_blank"
              rel="noreferrer"
              className="underline hover:text-emerald-600"
            >
              eportal.incometax.gov.in
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default App;
