import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Globe2,
  Sliders,
  Sparkles,
  Sprout,
  TrendingUp,
} from 'lucide-react';
import type {
  OptimizeResponse,
  ResidencyCheckPayload,
  ResidencyCheckResponse,
  TaxPayload,
  WhatIfSliders,
} from '../types/tax';
import { checkResidencyApi, optimizeTaxesApi } from '../lib/api';
import { fallbackOptimizeTaxes, fallbackResidencyCheck } from '../lib/fallbacks';
import { formatMoney } from '../lib/format';
import { Eli5Tooltip } from './Eli5Tooltip';

interface TaxOptimizerStudioProps {
  payload: TaxPayload;
}

export const TaxOptimizerStudio: React.FC<TaxOptimizerStudioProps> = ({ payload }) => {
  const [sliders, setSliders] = useState<WhatIfSliders>({
    extra_80c: 55000,
    extra_80d: 25000,
    extra_nps_80ccd1b: 50000,
    employer_nps_80ccd2: 80000,
    unrealized_ltcg_equity: 125000,
    unrealized_stcg_loss: 25000,
  });

  const [optData, setOptData] = useState<OptimizeResponse>(() => fallbackOptimizeTaxes(payload, sliders));
  const [residencyInput, setResidencyInput] = useState<ResidencyCheckPayload>({
    country: 'IN',
    assessment_year: payload.assessment_year,
    days_in_india_current_fy: 145,
    days_in_india_preceding_4_fys: 410,
    days_in_india_preceding_7_fys: 680,
    resident_in_2_of_10_preceding_fys: false,
    is_indian_citizen_or_pio: true,
    left_india_for_employment_or_crew: false,
    visiting_india_from_abroad: true,
    india_sourced_income_exceeds_15l: false,
    tax_liable_in_any_other_country: true,
  });
  const [residencyResult, setResidencyResult] = useState<ResidencyCheckResponse>(() =>
    fallbackResidencyCheck(residencyInput)
  );

  useEffect(() => {
    let cancelled = false;
    optimizeTaxesApi(payload, sliders).then((res) => {
      if (!cancelled) setOptData(res);
    });
    return () => {
      cancelled = true;
    };
  }, [payload, sliders]);

  useEffect(() => {
    let cancelled = false;
    checkResidencyApi(residencyInput).then((res) => {
      if (!cancelled) setResidencyResult(res);
    });
    return () => {
      cancelled = true;
    };
  }, [residencyInput]);

  const country = payload.country;
  const cg = optData.capital_gains_harvesting;
  const ltcgProgressPct = Math.min(100, Math.round((cg.ltcg_used / Math.max(1, cg.ltcg_exemption_limit)) * 100));

  return (
    <div className="space-y-6">
      {/* Studio Hero */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800/60 px-3 py-1 text-xs font-semibold text-emerald-800 dark:text-emerald-300 mb-3">
              <Sparkles className="w-3.5 h-3.5" />
              <span>Proactive Tax Optimizer, LTCG Harvester & NRI Sec 6 Studio</span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
              Simulate moves before March 31 —{' '}
              <span className="italic text-emerald-700 dark:text-emerald-400">watch your tax drop live.</span>
            </h1>
            <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">
              Drag the What-If sliders to test Corporate NPS restructuring, Chapter VI-A shields, annual ₹1.25L tax-free
              equity harvesting, and Section 6 ROR/RNOR/NRI status rules.
            </p>
          </div>

          <div className="rounded-2xl bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 p-5 shrink-0 min-w-[230px]">
            <div className="text-[11px] font-mono uppercase tracking-wider opacity-80">
              Live What-If Scenario Savings
            </div>
            <div className="text-3xl font-mono font-bold tabular-nums mt-1">
              {formatMoney(optData.what_if_result.delta_saved, country)}
            </div>
            <div className="text-xs opacity-90 mt-1">
              Baseline: {formatMoney(optData.baseline_best_tax, country)} → Sim:{' '}
              {formatMoney(optData.what_if_result.best_scenario_tax, country)}
            </div>
          </div>
        </div>
      </div>

      {/* SECTION 1: INTERACTIVE WHAT-IF SLIDERS + RANKED RECOMMENDATIONS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Sliders */}
        <div className="lg:col-span-6 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sliders className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">Interactive What-If Tax Sliders</h2>
            </div>
            <span className="text-xs font-mono text-stone-500">Live ₹ Delta</span>
          </div>

          {[
            {
              key: 'employer_nps_80ccd2' as const,
              label: 'Extra Employer NPS u/s 80CCD(2) (Works in New Regime!)',
              max: 250000,
              step: 5000,
            },
            {
              key: 'extra_80c' as const,
              label: 'Additional ELSS / PPF u/s 80C (Old Regime)',
              max: 150000,
              step: 5000,
            },
            {
              key: 'extra_nps_80ccd1b' as const,
              label: 'Voluntary Self NPS u/s 80CCD(1B) (Max ₹50k)',
              max: 50000,
              step: 5000,
            },
            {
              key: 'extra_80d' as const,
              label: 'Additional Health Insurance / Senior Parents u/s 80D',
              max: 75000,
              step: 5000,
            },
          ].map((s) => (
            <div key={s.key} className="space-y-1.5">
              <div className="flex justify-between text-xs">
                <span className="font-medium text-slate-700 dark:text-slate-200">{s.label}</span>
                <span className="font-mono font-bold text-emerald-700 dark:text-emerald-400 tabular-nums">
                  +{formatMoney(sliders[s.key], country)}
                </span>
              </div>
              <input
                type="range"
                min={0}
                max={s.max}
                step={s.step}
                value={sliders[s.key]}
                onChange={(e) => setSliders((prev) => ({ ...prev, [s.key]: Number(e.target.value) }))}
                className="w-full accent-emerald-600 cursor-pointer"
              />
            </div>
          ))}

          <div className="rounded-2xl bg-[#FAF9F6] dark:bg-slate-950/70 border border-stone-200 dark:border-slate-800 p-4 grid grid-cols-2 gap-3 text-xs">
            <div>
              <div className="text-stone-500 dark:text-slate-400">Simulated New Regime Tax</div>
              <div className="text-base font-mono font-bold text-slate-900 dark:text-white mt-0.5 tabular-nums">
                {formatMoney(optData.what_if_result.scenario_tax_new, country)}
              </div>
            </div>
            <div>
              <div className="text-stone-500 dark:text-slate-400">Simulated Old Regime Tax</div>
              <div className="text-base font-mono font-bold text-slate-900 dark:text-white mt-0.5 tabular-nums">
                {formatMoney(optData.what_if_result.scenario_tax_old, country)}
              </div>
            </div>
          </div>
        </div>

        {/* Ranked Personalized Savings Cards */}
        <div className="lg:col-span-6 space-y-3.5">
          <div className="flex items-center justify-between px-1">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">Ranked Personalized Action Cards</h2>
            <span className="text-xs text-stone-500 dark:text-slate-400">
              Old Regime Break-even: ~{formatMoney(optData.breakeven_deductions_for_old_regime, country)} deductions
            </span>
          </div>

          {optData.recommendations.map((rec) => (
            <div
              key={rec.id}
              className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-5 shadow-editorial space-y-2.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11px] px-2.5 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 font-semibold">
                    {rec.section}
                  </span>
                  <span className="text-[11px] text-stone-500 dark:text-slate-400">{rec.regime_applicable}</span>
                </div>
                <span className="font-mono text-sm font-bold text-emerald-700 dark:text-emerald-400 tabular-nums">
                  Save {formatMoney(rec.annual_tax_saved, country)} / yr
                </span>
              </div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">{rec.title}</h3>
              <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">{rec.plain_english}</p>
              {rec.action_steps?.length > 0 && (
                <ul className="space-y-1 pt-1 text-xs text-stone-600 dark:text-slate-400">
                  {rec.action_steps.map((st, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                      <span>{st}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* SECTION 2: CAPITAL GAINS ₹1.25L LTCG HARVESTING + TAX-LOSS HARVESTING */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-400 flex items-center justify-center">
              <Sprout className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <span>₹1.25 Lakh LTCG Tax-Gain & STCL Tax-Loss Harvesting Calculator</span>
                <Eli5Tooltip
                  term="Tax-Gain Harvesting"
                  section="Sec 112A"
                  explanation="India has NO wash-sale rule on profit harvesting! Selling long-term shares/MFs up to ₹1.25L gain and buying them back the next day locks in ₹0 tax and steps up your purchase price forever."
                />
              </h2>
              <p className="text-xs text-stone-500 dark:text-slate-400">{cg.explanation}</p>
            </div>
          </div>
          <div className="font-mono text-sm font-bold text-emerald-700 dark:text-emerald-400">
            Harvesting Benefit:{' '}
            {formatMoney(cg.tax_saved_by_harvesting_ltcg + cg.loss_harvesting_offset_tax_saved, country)}
          </div>
        </div>

        {/* Quota Progress Bar */}
        <div className="space-y-1.5">
          <div className="flex justify-between text-xs">
            <span className="font-medium text-stone-600 dark:text-slate-300">
              Realized LTCG Used: <strong className="font-mono">{formatMoney(cg.ltcg_used)}</strong> / ₹1,25,000 Annual
              Tax-Free Quota
            </span>
            <span className="font-mono font-bold text-emerald-700 dark:text-emerald-400">
              Remaining Free Headroom: {formatMoney(cg.remaining_tax_free_ltcg_headroom)}
            </span>
          </div>
          <div className="h-3 w-full rounded-full bg-stone-100 dark:bg-slate-800 overflow-hidden">
            <div className="h-full bg-emerald-500 transition-all" style={{ width: `${ltcgProgressPct}%` }} />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-4 space-y-2">
            <div className="flex justify-between text-xs font-semibold">
              <span>Unrealized Equity LTCG Available to Harvest</span>
              <span className="font-mono text-emerald-700 dark:text-emerald-400">
                {formatMoney(sliders.unrealized_ltcg_equity)}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={250000}
              step={5000}
              value={sliders.unrealized_ltcg_equity}
              onChange={(e) => setSliders((p) => ({ ...p, unrealized_ltcg_equity: Number(e.target.value) }))}
              className="w-full accent-emerald-600 cursor-pointer"
            />
            <div className="text-xs text-stone-600 dark:text-slate-400 flex items-center gap-1.5">
              <TrendingUp className="w-3.5 h-3.5 text-emerald-600" />
              <span>
                Future 12.5% + Cess Tax Permanently Erased:{' '}
                <strong className="font-mono text-slate-900 dark:text-white">
                  {formatMoney(cg.tax_saved_by_harvesting_ltcg)}
                </strong>
              </span>
            </div>
          </div>

          <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-4 space-y-2">
            <div className="flex justify-between text-xs font-semibold">
              <span>Unrealized Short-Term Loss (STCL) to Book</span>
              <span className="font-mono text-amber-700 dark:text-amber-400">
                {formatMoney(sliders.unrealized_stcg_loss)}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={200000}
              step={5000}
              value={sliders.unrealized_stcg_loss}
              onChange={(e) => setSliders((p) => ({ ...p, unrealized_stcg_loss: Number(e.target.value) }))}
              className="w-full accent-amber-600 cursor-pointer"
            />
            <div className="text-xs text-stone-600 dark:text-slate-400">
              STCL offsets BOTH 20% STCG and 12.5% LTCG (unabsorbed loss carries forward 8 years if filed on time):{' '}
              <strong className="font-mono text-slate-900 dark:text-white">
                Saves {formatMoney(cg.loss_harvesting_offset_tax_saved)}
              </strong>
            </div>
          </div>
        </div>
      </div>

      {/* SECTION 3: NRI / RNOR RESIDENTIAL STATUS CALCULATOR (SEC 6) + US RSU / SCHEDULE FA GUIDE */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 flex items-center justify-center">
              <Globe2 className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                NRI / RNOR Residential Status Calculator (Section 6) & US RSU / Schedule FA Guide
              </h2>
              <p className="text-xs text-stone-500 dark:text-slate-400">
                Check whether foreign RSUs, dividends, and overseas bank accounts are taxable or shielded in India.
              </p>
            </div>
          </div>
          <span className="rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-4 py-1 text-xs font-mono font-bold">
            Status: {residencyResult.status} ({residencyResult.section})
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-6 space-y-4">
            <div>
              <div className="flex justify-between text-xs font-medium mb-1">
                <span>Physical Days in India (Current FY)</span>
                <span className="font-mono font-bold">{residencyInput.days_in_india_current_fy} days</span>
              </div>
              <input
                type="range"
                min={0}
                max={365}
                value={residencyInput.days_in_india_current_fy}
                onChange={(e) =>
                  setResidencyInput((p) => ({ ...p, days_in_india_current_fy: Number(e.target.value) }))
                }
                className="w-full accent-emerald-600 cursor-pointer"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium mb-1">
                <span>Total Days in India (Preceding 4 FYs)</span>
                <span className="font-mono font-bold">{residencyInput.days_in_india_preceding_4_fys} days</span>
              </div>
              <input
                type="range"
                min={0}
                max={1460}
                step={10}
                value={residencyInput.days_in_india_preceding_4_fys}
                onChange={(e) =>
                  setResidencyInput((p) => ({ ...p, days_in_india_preceding_4_fys: Number(e.target.value) }))
                }
                className="w-full accent-emerald-600 cursor-pointer"
              />
            </div>

            <div>
              <div className="flex justify-between text-xs font-medium mb-1">
                <span>Total Days in India (Preceding 7 FYs — ≤729 grants RNOR!)</span>
                <span className="font-mono font-bold">{residencyInput.days_in_india_preceding_7_fys} days</span>
              </div>
              <input
                type="range"
                min={0}
                max={2555}
                step={15}
                value={residencyInput.days_in_india_preceding_7_fys}
                onChange={(e) =>
                  setResidencyInput((p) => ({ ...p, days_in_india_preceding_7_fys: Number(e.target.value) }))
                }
                className="w-full accent-emerald-600 cursor-pointer"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1 text-xs">
              <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={residencyInput.visiting_india_from_abroad}
                  onChange={(e) =>
                    setResidencyInput((p) => ({ ...p, visiting_india_from_abroad: e.target.checked }))
                  }
                  className="accent-emerald-600"
                />
                <span>Indian Citizen / PIO visiting from abroad</span>
              </label>
              <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={residencyInput.india_sourced_income_exceeds_15l}
                  onChange={(e) =>
                    setResidencyInput((p) => ({ ...p, india_sourced_income_exceeds_15l: e.target.checked }))
                  }
                  className="accent-emerald-600"
                />
                <span>India-sourced income exceeds ₹15 Lakh</span>
              </label>
            </div>
          </div>

          <div className="lg:col-span-6 rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-5 space-y-3">
            <div className="text-base font-bold text-slate-900 dark:text-white">{residencyResult.status_full}</div>
            <div className="text-xs font-mono text-emerald-700 dark:text-emerald-400">
              {residencyResult.rule_triggered}
            </div>
            <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">
              {residencyResult.plain_english}
            </p>
            <div className="grid grid-cols-2 gap-2.5 text-xs pt-1">
              <div className="rounded-xl bg-white dark:bg-slate-900 p-3 border border-stone-200/80 dark:border-slate-800">
                <div className="text-stone-400">Schedule FA Required?</div>
                <div className="font-bold mt-0.5 text-slate-900 dark:text-white">
                  {residencyResult.taxable_scope.schedule_fa_required
                    ? 'YES — Mandatory (ITR-2/3)'
                    : 'NO — Exempt'}
                </div>
              </div>
              <div className="rounded-xl bg-white dark:bg-slate-900 p-3 border border-stone-200/80 dark:border-slate-800">
                <div className="text-stone-400">Form 67 Foreign Tax Credit</div>
                <div className="font-bold mt-0.5 text-slate-900 dark:text-white">
                  {residencyResult.taxable_scope.form_67_dtaa_applicable
                    ? 'File Form 67 for DTAA Credit'
                    : 'Not Required'}
                </div>
              </div>
            </div>
            <ul className="space-y-1 text-xs text-stone-600 dark:text-slate-300 pt-1">
              {residencyResult.checklist.map((c, idx) => (
                <li key={idx} className="flex items-start gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                  <span>{c}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};
