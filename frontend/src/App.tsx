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
  FALLBACK_PERSONAS,
  fallbackCalculateTaxes,
  normalizeTaxPayload,
} from './lib/fallbacks';
import { TopNavBar } from './components/TopNavBar';
import { GuidedWizard } from './components/GuidedWizard';
import { PastTaxAuditor } from './components/PastTaxAuditor';
import { TaxOptimizerStudio } from './components/TaxOptimizerStudio';
import { PortalConcierge } from './components/PortalConcierge';
import { NoticeDecoder } from './components/NoticeDecoder';
import { LiveTaxCopilot } from './components/LiveTaxCopilot';

const DEFAULT_SITUATIONS_BY_COUNTRY: Record<CountryCode, string[]> = {
  AU: ['salary', 'dividends', 'stocks', 'wfh', 'super'],
  IN: ['salary', 'interest', 'rent'],
  US: ['salary', 'freelance', 'stocks', 'retirement'],
};

const DEFAULT_AY_BY_COUNTRY: Record<CountryCode, AssessmentYear> = {
  AU: '2025-26',
  IN: '2026-27',
  US: '2025',
};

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
    return normalizeTaxPayload(riya?.tax_input, 'IN', '2026-27', riya?.entity_type);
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
    const defaultAy = DEFAULT_AY_BY_COUNTRY[country];
    setSelectedSituations(DEFAULT_SITUATIONS_BY_COUNTRY[country]);

    if (country === 'AU') {
      const maya =
        personas.find((p) => p.id === 'au_individual_maya') ||
        FALLBACK_PERSONAS.find((p) => p.id === 'au_individual_maya');
      const ay = (maya?.financial_year || maya?.assessment_year || defaultAy) as AssessmentYear;
      setTaxPayload(normalizeTaxPayload(maya?.tax_input, 'AU', ay, maya?.entity_type));
      setActivePersonaId(maya ? maya.id : null);
      if (maya?.audit_input) setAuditPayload(maya.audit_input);
    } else if (country === 'US') {
      const alex =
        personas.find((p) => p.id === 'us_individual_alex') ||
        FALLBACK_PERSONAS.find((p) => p.id === 'us_individual_alex');
      const dana =
        personas.find((p) => p.id === 'us_audit_cp2000_dana') ||
        FALLBACK_PERSONAS.find((p) => p.id === 'us_audit_cp2000_dana');
      const ay = (alex?.tax_year || alex?.assessment_year || defaultAy) as AssessmentYear;
      setTaxPayload(normalizeTaxPayload(alex?.tax_input, 'US', ay, alex?.entity_type));
      setActivePersonaId(alex ? alex.id : null);
      if (dana?.audit_input) setAuditPayload(dana.audit_input);
    } else {
      const riya = personas.find((p) => p.id === 'riya') || FALLBACK_PERSONAS[0];
      const rohan =
        personas.find((p) => p.id === 'rohan') || FALLBACK_PERSONAS.find((p) => p.id === 'rohan');
      const ay = (riya?.assessment_year || defaultAy) as AssessmentYear;
      setTaxPayload(normalizeTaxPayload(riya?.tax_input, 'IN', ay, riya?.entity_type));
      setActivePersonaId(riya ? riya.id : null);
      if (rohan?.audit_input) setAuditPayload(rohan.audit_input);
    }
  };

  const handleChangeAssessmentYear = (ay: AssessmentYear) => {
    setTaxPayload((prev) => ({
      ...prev,
      assessment_year: ay,
      financial_year: prev.country === 'AU' ? ay : prev.financial_year,
      tax_year: prev.country === 'US' ? ay : prev.tax_year,
    }));
  };

  const handleLoadPersona = async (personaSummary: DemoPersona) => {
    setActivePersonaId(personaSummary.id);
    const full = (await fetchPersonaById(personaSummary.id)) || personaSummary;
    const country = full.country || 'IN';
    const fallbackAy = DEFAULT_AY_BY_COUNTRY[country];
    const ay = (full.assessment_year || full.financial_year || full.tax_year || fallbackAy) as AssessmentYear;
    const mergedTax = normalizeTaxPayload(full.tax_input, country, ay, full.entity_type);
    setTaxPayload(mergedTax);

    if (Array.isArray(full.life_situations) && full.life_situations.length > 0) {
      const normalized = full.life_situations.map((s: string) => {
        if (s === 'bank_interest') return 'interest';
        if (s === 'stocks_mf' || s === 'capital_gains' || s === 'ltcg_stocks') return 'stocks';
        if (s === 'home_loan') return 'homeloan';
        if (s === 'foreign_rsu') return 'foreign';
        if (s === 'senior_parents') return 'parents';
        if (s === 'franked_dividends') return 'dividends';
        if (s === 'wfh_deductions') return 'wfh';
        if (s === 'superannuation' || s === 'help_loan') return 'super';
        if (s === 'freelance_1099nec') return 'freelance';
        if (s === '401k_max' || s === 'qbi_199a') return 'retirement';
        return s;
      });
      setSelectedSituations(Array.from(new Set(normalized)));
    }
    if (full.audit_input) {
      setAuditPayload(full.audit_input);
    }
    if (full.mode === 'audit' || full.id.includes('rohan') || full.id.includes('audit')) {
      setActiveTab('audit');
    } else {
      setActiveTab('wizard');
    }
  };

  const handleToggleSituation = (id: string) => {
    setSelectedSituations((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const footerPortal =
    taxPayload.country === 'AU'
      ? { url: 'https://my.gov.au', label: 'my.gov.au (ATO Online)' }
      : taxPayload.country === 'US'
      ? { url: 'https://www.irs.gov', label: 'irs.gov' }
      : { url: 'https://eportal.incometax.gov.in', label: 'eportal.incometax.gov.in' };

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

        {activeTab === 'audit' && (
          <PastTaxAuditor country={taxPayload.country} initialAuditPayload={auditPayload} />
        )}

        {activeTab === 'optimizer' && <TaxOptimizerStudio payload={taxPayload} />}

        {activeTab === 'portal-guide' && (
          <PortalConcierge
            country={taxPayload.country}
            assessmentYear={taxPayload.assessment_year}
            onNavigateTab={setActiveTab}
          />
        )}

        {activeTab === 'notice-decoder' && (
          <NoticeDecoder country={taxPayload.country} assessmentYear={taxPayload.assessment_year} />
        )}

        {activeTab === 'copilot' && (
          <LiveTaxCopilot assessmentYear={taxPayload.assessment_year} country={taxPayload.country} />
        )}
      </main>

      <footer className="border-t border-stone-200/80 dark:border-slate-800/80 py-6 mt-12 no-print">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-stone-500 dark:text-slate-400">
          <div>
            <strong className="text-slate-800 dark:text-slate-200">TaxFiler</strong> · Multi-Country Deterministic Tax
            Engine — Australia (FY 2024-25–2025-26), India (AY 2024-25–TY 2026-27) & US Form 1040 (TY 2025–2026)
          </div>
          <div>
            100% deterministic statutory math · Verify official filings on{' '}
            <a href={footerPortal.url} target="_blank" rel="noreferrer" className="underline hover:text-emerald-600">
              {footerPortal.label}
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
};

export default App;
