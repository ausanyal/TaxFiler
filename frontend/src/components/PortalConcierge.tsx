import React, { useEffect, useState } from 'react';
import {
  BookOpen,
  Clock,
  ExternalLink,
  FileJson,
  KeyRound,
  MousePointerClick,
  ShieldCheck,
} from 'lucide-react';
import type { CountryCode, KnowHowDocId, NavTab, PortalGuide } from '../types/tax';
import { fetchPortalGuidesApi } from '../lib/api';
import { getFallbackPortalGuides } from '../lib/fallbacks';
import { DocumentKnowHowDrawer } from './DocumentKnowHowDrawer';

interface PortalConciergeProps {
  country?: CountryCode;
  assessmentYear?: string;
  onNavigateTab: (tab: NavTab) => void;
}

export const PortalConcierge: React.FC<PortalConciergeProps> = ({
  country = 'IN',
  assessmentYear,
  onNavigateTab,
}) => {
  const [guides, setGuides] = useState<PortalGuide[]>(() => getFallbackPortalGuides(country));
  const [activeId, setActiveId] = useState<string>(() => getFallbackPortalGuides(country)[0]?.id || 'ais_tis');
  const [showHelper, setShowHelper] = useState<boolean>(false);
  const [helperDoc, setHelperDoc] = useState<KnowHowDocId>(
    country === 'AU' ? 'ato_prefill' : country === 'US' ? 'irs_transcript' : 'form26as'
  );

  useEffect(() => {
    let cancelled = false;
    const localDefault = getFallbackPortalGuides(country);
    setGuides(localDefault);
    setActiveId(localDefault[0]?.id || '');
    setHelperDoc(country === 'AU' ? 'ato_prefill' : country === 'US' ? 'irs_transcript' : 'form26as');
    fetchPortalGuidesApi(country).then((res) => {
      if (!cancelled && res.length > 0) {
        setGuides(res);
        setActiveId(res[0].id);
      }
    });
    return () => {
      cancelled = true;
    };
  }, [country]);

  const selected = guides.find((g) => g.id === activeId) || guides[0];

  const portalLabel =
    country === 'AU'
      ? 'Beginner Concierge for my.gov.au & ATO Online Services'
      : country === 'US'
      ? 'Beginner Concierge for IRS.gov, ID.me & EFTPS'
      : 'Beginner Concierge for eportal.incometax.gov.in';

  const portalUrl =
    country === 'AU'
      ? 'https://my.gov.au'
      : country === 'US'
      ? 'https://www.irs.gov/payments/your-online-account'
      : 'https://eportal.incometax.gov.in';

  const portalBtnText =
    country === 'AU'
      ? 'Open myGov / ATO Online'
      : country === 'US'
      ? 'Open IRS Online Account'
      : 'Open Official e-Filing Portal';

  const defaultAy = assessmentYear || (country === 'AU' ? '2025-26' : country === 'US' ? '2025' : '2026-27');

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800/60 px-3 py-1 text-xs font-semibold text-emerald-800 dark:text-emerald-300 mb-3">
              <BookOpen className="w-3.5 h-3.5" />
              <span>{portalLabel}</span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
              Never get lost on the government tax portal{' '}
              <span className="italic text-emerald-700 dark:text-emerald-400">again.</span>
            </h1>
            <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">
              {country === 'AU'
                ? 'Exact myGov, ATO Pre-Fill, Single Touch Payroll (STP), Online Services for Business BAS, and 2-year Amendment instructions.'
                : country === 'US'
                ? 'Exact IRS ID.me Transcript, Direct Pay vs EFTPS, Form 1040-X, and S-Corp Form 1120-S step-by-step instructions.'
                : 'Exact menu paths, PDF password formulas, and click-by-click instructions to grab your AIS, Form 26AS, Past ITR JSON, and upload your finished return in 90 seconds.'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setShowHelper((v) => !v)}
              className="inline-flex items-center gap-2 rounded-full border border-emerald-500/60 bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 px-4 py-2.5 text-xs font-bold cursor-pointer"
            >
              <span>{showHelper ? 'Hide Quick Acquisition Matrix' : `? ${country} Document Quick Helper`}</span>
            </button>
            <a
              href={portalUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-5 py-2.5 text-xs font-bold shadow-sm hover:opacity-90 transition-opacity"
            >
              <span>{portalBtnText}</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          </div>
        </div>
      </div>

      {showHelper && (
        <DocumentKnowHowDrawer
          country={country}
          activeDoc={helperDoc}
          assessmentYear={defaultAy}
          onSelectDoc={setHelperDoc}
          onClose={() => setShowHelper(false)}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-4 space-y-2.5">
          {guides.map((g) => {
            const isSelected = selected?.id === g.id;
            return (
              <button
                key={g.id}
                type="button"
                onClick={() => setActiveId(g.id)}
                className={`w-full text-left rounded-2xl p-4 border transition-all cursor-pointer ${
                  isSelected
                    ? 'border-emerald-600 dark:border-emerald-500 bg-emerald-50/80 dark:bg-emerald-950/40 shadow-sm'
                    : 'border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 hover:border-stone-300 dark:hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between text-[11px] font-mono text-stone-500 dark:text-slate-400 mb-1">
                  <span>{g.category}</span>
                  <span className="inline-flex items-center gap-1">
                    <Clock className="w-3 h-3" /> {g.estimated_minutes} min
                  </span>
                </div>
                <div className="text-sm font-bold text-slate-900 dark:text-white">{g.title}</div>
              </button>
            );
          })}

          <div className="rounded-2xl border border-amber-200 dark:border-amber-800/60 bg-amber-50/70 dark:bg-amber-950/30 p-4 space-y-2 mt-4">
            <div className="flex items-center gap-2 text-xs font-bold text-amber-900 dark:text-amber-200">
              <KeyRound className="w-4 h-4 text-amber-600" />
              <span>
                {country === 'AU'
                  ? 'ATO / myGov Quick Reference'
                  : country === 'US'
                  ? 'IRS Portal & Payment Cheat-Sheet'
                  : 'Official Tax PDF Password Cheat-Sheet'}
              </span>
            </div>
            {country === 'AU' ? (
              <ul className="space-y-1.5 text-xs text-stone-700 dark:text-slate-300">
                <li>
                  • <strong>STP "Tax Ready":</strong> Employers finalize STP by July 14 — wait for Pre-Fill to populate bank interest & dividends!
                </li>
                <li>
                  • <strong>Business Entities:</strong> Use <strong>myID + RAM</strong> on <code className="font-mono">onlineservices.ato.gov.au/business</code> for BAS & PAYG instalments.
                </li>
                <li>
                  • <strong>Free ABN:</strong> Apply directly on <code className="font-mono">abr.gov.au</code> at zero cost.
                </li>
              </ul>
            ) : country === 'US' ? (
              <ul className="space-y-1.5 text-xs text-stone-700 dark:text-slate-300">
                <li>
                  • <strong>ID.me Login:</strong> Needed for IRS Online Account & Wage & Income Transcripts (complete late May).
                </li>
                <li>
                  • <strong>MFJ Direct Pay Tip:</strong> Always pay Form 1040-ES estimates under the <strong>PRIMARY taxpayer SSN</strong>!
                </li>
                <li>
                  • <strong>Businesses:</strong> Use <code className="font-mono">eftps.gov</code> for Form 941 payroll & 1120 deposits.
                </li>
              </ul>
            ) : (
              <ul className="space-y-1.5 text-xs text-stone-700 dark:text-slate-300">
                <li>
                  • <strong>AIS / TIS PDF, AIS JSON (for AIS Utility) & 143(1) Intimation:</strong>{' '}
                  <code className="font-mono bg-white/80 dark:bg-slate-900 px-1.5 py-0.5 rounded">
                    pan(lowercase) + DDMMYYYY
                  </code>{' '}
                  (TaxFiler decrypts CBDT’s AES-256 AIS JSON automatically!)
                </li>
                <li>
                  • <strong>TRACES Form 26AS PDF:</strong>{' '}
                  <code className="font-mono bg-white/80 dark:bg-slate-900 px-1.5 py-0.5 rounded">DDMMYYYY</code>
                </li>
                <li>
                  • <strong>CAMS / KFintech MF Statement:</strong> Usually PAN or email-chosen passcode
                </li>
              </ul>
            )}
          </div>
        </div>

        {selected && (
          <div className="lg:col-span-8 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <span className="text-xs font-mono uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                  {selected.category}
                </span>
                <h2 className="text-2xl font-bold text-slate-900 dark:text-white mt-1">{selected.title}</h2>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {selected.file_formats.map((fmt, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center gap-1 rounded-full bg-stone-100 dark:bg-slate-800 px-3 py-1 text-xs font-mono text-stone-700 dark:text-slate-300"
                  >
                    <FileJson className="w-3.5 h-3.5 text-emerald-600" />
                    {fmt}
                  </span>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-2xl bg-[#FAF9F6] dark:bg-slate-950/60 border border-stone-200 dark:border-slate-800 p-4">
                <div className="text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400 mb-1">
                  What Is This Document?
                </div>
                <p className="text-xs sm:text-sm text-slate-700 dark:text-slate-200 leading-relaxed">
                  {selected.what_it_is}
                </p>
              </div>
              <div className="rounded-2xl bg-emerald-50/60 dark:bg-emerald-950/30 border border-emerald-200/80 dark:border-emerald-800/60 p-4">
                <div className="text-xs font-bold uppercase tracking-wider text-emerald-800 dark:text-emerald-300 mb-1">
                  Why It Protects You
                </div>
                <p className="text-xs sm:text-sm text-slate-700 dark:text-slate-200 leading-relaxed">
                  {selected.why_needed}
                </p>
              </div>
            </div>

            <div className="space-y-3">
              <div className="text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400 flex items-center gap-1.5">
                <MousePointerClick className="w-4 h-4 text-emerald-600" />
                <span>Exact Click-by-Click Path on Portal</span>
              </div>

              {selected.steps.map((s) => (
                <div
                  key={s.step}
                  className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/50 p-4 flex items-start gap-4"
                >
                  <div className="w-8 h-8 rounded-xl bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 font-mono font-bold text-sm flex items-center justify-center shrink-0">
                    {s.step}
                  </div>
                  <div className="space-y-1 flex-1">
                    <div className="text-sm font-bold text-slate-900 dark:text-white">{s.action}</div>
                    <div className="inline-block rounded-lg bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 px-2.5 py-1 text-xs font-mono text-emerald-700 dark:text-emerald-400">
                      {s.portal_path}
                    </div>
                    {s.tip && <p className="text-xs text-stone-600 dark:text-slate-400 pt-0.5">Pro Tip: {s.tip}</p>}
                  </div>
                </div>
              ))}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-stone-200/80 dark:border-slate-800">
              <div className="flex items-center gap-2 text-xs text-stone-600 dark:text-slate-300">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                <span>
                  <strong>Unlock / Access Hint:</strong> {selected.password_hint}
                </span>
              </div>
              <button
                type="button"
                onClick={() => onNavigateTab('wizard')}
                className="rounded-full bg-emerald-600 hover:bg-emerald-700 text-white px-4 py-2 text-xs font-bold cursor-pointer"
              >
                Downloaded it? Drop into Filing Wizard →
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
