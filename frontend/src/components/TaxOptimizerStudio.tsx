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
  CountryCode,
  OptimizeResponse,
  ResidencyCheckPayload,
  ResidencyCheckResponse,
  TaxPayload,
  WhatIfSliders,
} from '../types/tax';
import { checkResidencyApi, optimizeTaxesApi } from '../lib/api';
import { fallbackOptimizeTaxes, fallbackResidencyCheck } from '../lib/fallbacks';
import { currencySymbol, formatMoney } from '../lib/format';
import { Eli5Tooltip } from './Eli5Tooltip';

interface TaxOptimizerStudioProps {
  payload: TaxPayload;
}

function createInitialSliders(country: CountryCode, hasHospitalCover: boolean): WhatIfSliders {
  if (country === 'AU') {
    return {
      extra_80c: 0,
      extra_80d: 0,
      extra_nps_80ccd1b: 0,
      employer_nps_80ccd2: 0,
      unrealized_ltcg_equity: 0,
      unrealized_stcg_loss: 0,
      extra_personal_super: 5000,
      extra_wfh_hours: 150,
      extra_dgr_donations: 500,
      extra_iawo: 0,
      has_private_hospital_cover: hasHospitalCover,
      extra_401k: 0,
      extra_hsa: 0,
      extra_ira: 0,
      extra_itemized_deductions: 0,
    };
  }
  if (country === 'US') {
    return {
      extra_80c: 0,
      extra_80d: 0,
      extra_nps_80ccd1b: 0,
      employer_nps_80ccd2: 0,
      unrealized_ltcg_equity: 0,
      unrealized_stcg_loss: 0,
      extra_personal_super: 0,
      extra_wfh_hours: 0,
      extra_dgr_donations: 0,
      extra_iawo: 0,
      has_private_hospital_cover: false,
      extra_401k: 5000,
      extra_hsa: 4300,
      extra_ira: 0,
      extra_itemized_deductions: 0,
    };
  }
  return {
    extra_80c: 55000,
    extra_80d: 25000,
    extra_nps_80ccd1b: 50000,
    employer_nps_80ccd2: 80000,
    unrealized_ltcg_equity: 125000,
    unrealized_stcg_loss: 25000,
    extra_personal_super: 0,
    extra_wfh_hours: 0,
    extra_dgr_donations: 0,
    extra_iawo: 0,
    has_private_hospital_cover: false,
    extra_401k: 0,
    extra_hsa: 0,
    extra_ira: 0,
    extra_itemized_deductions: 0,
  };
}

function buildCountryWhatIf(country: CountryCode, s: WhatIfSliders): WhatIfSliders {
  if (country === 'AU') {
    return {
      extra_80c: 0,
      extra_80d: 0,
      extra_nps_80ccd1b: 0,
      employer_nps_80ccd2: 0,
      unrealized_ltcg_equity: 0,
      unrealized_stcg_loss: s.unrealized_stcg_loss,
      extra_personal_super: s.extra_personal_super,
      extra_wfh_hours: s.extra_wfh_hours,
      extra_dgr_donations: s.extra_dgr_donations,
      extra_iawo: s.extra_iawo,
      has_private_hospital_cover: s.has_private_hospital_cover,
      extra_401k: 0,
      extra_hsa: 0,
      extra_ira: 0,
      extra_itemized_deductions: 0,
    };
  }
  if (country === 'US') {
    return {
      extra_80c: 0,
      extra_80d: 0,
      extra_nps_80ccd1b: 0,
      employer_nps_80ccd2: 0,
      unrealized_ltcg_equity: 0,
      unrealized_stcg_loss: s.unrealized_stcg_loss,
      extra_personal_super: 0,
      extra_wfh_hours: 0,
      extra_dgr_donations: 0,
      extra_iawo: 0,
      has_private_hospital_cover: false,
      extra_401k: s.extra_401k,
      extra_hsa: s.extra_hsa,
      extra_ira: s.extra_ira,
      extra_itemized_deductions: s.extra_itemized_deductions,
    };
  }
  return {
    extra_80c: s.extra_80c,
    extra_80d: s.extra_80d,
    extra_nps_80ccd1b: s.extra_nps_80ccd1b,
    employer_nps_80ccd2: s.employer_nps_80ccd2,
    unrealized_ltcg_equity: s.unrealized_ltcg_equity,
    unrealized_stcg_loss: s.unrealized_stcg_loss,
    extra_personal_super: 0,
    extra_wfh_hours: 0,
    extra_dgr_donations: 0,
    extra_iawo: 0,
    has_private_hospital_cover: false,
    extra_401k: 0,
    extra_hsa: 0,
    extra_ira: 0,
    extra_itemized_deductions: 0,
  };
}

export const TaxOptimizerStudio: React.FC<TaxOptimizerStudioProps> = ({ payload }) => {
  const country = payload.country;
  const profileHospitalCover = Boolean(payload.taxpayer_profile?.has_private_hospital_cover);
  const [sliderState, setSliderState] = useState<{ country: CountryCode; values: WhatIfSliders }>(() => ({
    country,
    values: createInitialSliders(country, profileHospitalCover),
  }));
  const sliders =
    sliderState.country === country
      ? sliderState.values
      : createInitialSliders(country, profileHospitalCover);
  const setSliders = (updater: WhatIfSliders | ((prev: WhatIfSliders) => WhatIfSliders)) => {
    setSliderState((prev) => {
      const baseValues =
        prev.country === country ? prev.values : createInitialSliders(country, profileHospitalCover);
      const nextValues = typeof updater === 'function' ? updater(baseValues) : updater;
      return { country, values: nextValues };
    });
  };

  const [optData, setOptData] = useState<OptimizeResponse>(() =>
    fallbackOptimizeTaxes(payload, buildCountryWhatIf(country, sliders))
  );
  const [residencyInput, setResidencyInput] = useState<ResidencyCheckPayload>({
    country: payload.country,
    assessment_year: payload.assessment_year,
    financial_year: payload.country === 'AU' ? payload.assessment_year : undefined,
    tax_year: payload.country === 'US' ? payload.assessment_year : undefined,
    days_in_india_current_fy: 145,
    days_in_india_preceding_4_fys: 410,
    days_in_india_preceding_7_fys: 680,
    resident_in_2_of_10_preceding_fys: false,
    is_indian_citizen_or_pio: true,
    left_india_for_employment_or_crew: false,
    visiting_india_from_abroad: true,
    india_sourced_income_exceeds_15l: false,
    tax_liable_in_any_other_country: true,
    days_in_australia_current_fy: 210,
    resides_in_australia: true,
    australian_domicile: true,
    permanent_place_of_abode_abroad: false,
    working_holiday_maker_visa: false,
    temporary_resident_visa: false,
    days_in_us_current_year: 200,
    days_prev_year_1: 60,
    days_prev_year_2: 30,
    is_us_citizen: false,
    has_green_card: false,
    closer_connection_exception: false,
  });
  const [residencyResult, setResidencyResult] = useState<ResidencyCheckResponse>(() =>
    fallbackResidencyCheck(residencyInput)
  );

  useEffect(() => {
    setSliderState({
      country: payload.country,
      values: createInitialSliders(payload.country, profileHospitalCover),
    });
  }, [payload.country]);

  useEffect(() => {
    setSliders((prev) => ({
      ...prev,
      has_private_hospital_cover: profileHospitalCover,
    }));
  }, [profileHospitalCover]);

  useEffect(() => {
    setResidencyInput((prev) => ({
      ...prev,
      country: payload.country,
      assessment_year: payload.assessment_year,
      financial_year: payload.country === 'AU' ? payload.assessment_year : prev.financial_year,
      tax_year: payload.country === 'US' ? payload.assessment_year : prev.tax_year,
    }));
  }, [payload.country, payload.assessment_year]);

  useEffect(() => {
    if (sliderState.country !== payload.country) {
      return;
    }
    let cancelled = false;
    const countrySliders = buildCountryWhatIf(payload.country, sliderState.values);
    optimizeTaxesApi(payload, countrySliders).then((res) => {
      if (!cancelled) setOptData(res);
    });
    return () => {
      cancelled = true;
    };
  }, [payload, sliderState]);

  useEffect(() => {
    if (residencyInput.country !== payload.country) {
      return;
    }
    let cancelled = false;
    checkResidencyApi(residencyInput).then((res) => {
      if (!cancelled) setResidencyResult(res);
    });
    return () => {
      cancelled = true;
    };
  }, [residencyInput, payload.country]);

  const cg = optData.capital_gains_harvesting;
  const ltcgProgressPct = Math.min(100, Math.round((cg.ltcg_used / Math.max(1, cg.ltcg_exemption_limit)) * 100));
  const sym = currencySymbol(country);

  const sliderConfigs =
    country === 'AU'
      ? [
          {
            key: 'extra_personal_super' as const,
            label: 'Extra Personal Deductible Super (ITAA 1997 s 290-170)',
            max: 30000,
            step: 1000,
            isHours: false,
          },
          {
            key: 'extra_wfh_hours' as const,
            label: 'Extra Work-From-Home Hours (70c/hr PCG 2023/1)',
            max: 1000,
            step: 25,
            isHours: true,
          },
          {
            key: 'extra_dgr_donations' as const,
            label: 'Extra DGR Registered Charity Donations (Div 30)',
            max: 20000,
            step: 250,
            isHours: false,
          },
          {
            key: 'extra_iawo' as const,
            label: 'Sole Trader Instant Asset Write-Off (< A$20k u/s 328-180)',
            max: 19999,
            step: 500,
            isHours: false,
          },
        ]
      : country === 'US'
      ? [
          {
            key: 'extra_401k' as const,
            label: 'Extra Pre-Tax 401(k) Deferral (IRC § 402(g))',
            max: payload.assessment_year === '2026' ? 24500 : 23500,
            step: 500,
            isHours: false,
          },
          {
            key: 'extra_hsa' as const,
            label: 'Extra Health Savings Account (HSA § 223)',
            max: 8750,
            step: 250,
            isHours: false,
          },
          {
            key: 'extra_ira' as const,
            label: 'Traditional IRA Contribution (§ 219)',
            max: 8000,
            step: 250,
            isHours: false,
          },
          {
            key: 'extra_itemized_deductions' as const,
            label: 'Extra Schedule A Itemized (OBBBA SALT / Mortgage / Charity)',
            max: 25000,
            step: 500,
            isHours: false,
          },
        ]
      : [
          {
            key: 'employer_nps_80ccd2' as const,
            label: 'Extra Employer NPS u/s 80CCD(2) (Works in New Regime!)',
            max: 250000,
            step: 5000,
            isHours: false,
          },
          {
            key: 'extra_80c' as const,
            label: 'Additional ELSS / PPF u/s 80C (Old Regime)',
            max: 150000,
            step: 5000,
            isHours: false,
          },
          {
            key: 'extra_nps_80ccd1b' as const,
            label: 'Voluntary Self NPS u/s 80CCD(1B) (Max ₹50k)',
            max: 50000,
            step: 5000,
            isHours: false,
          },
          {
            key: 'extra_80d' as const,
            label: 'Additional Health Insurance / Senior Parents u/s 80D',
            max: 75000,
            step: 5000,
            isHours: false,
          },
        ];

  return (
    <div className="space-y-6">
      {/* Studio Hero */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800/60 px-3 py-1 text-xs font-semibold text-emerald-800 dark:text-emerald-300 mb-3">
              <Sparkles className="w-3.5 h-3.5" />
              <span>
                {country === 'AU'
                  ? 'Proactive AU Tax Optimizer, Div 115 CGT & ITAA 1936 s 6(1) Studio'
                  : country === 'US'
                  ? 'Proactive US Tax Optimizer, Loss Harvester & § 7701(b) Residency Studio'
                  : 'Proactive Tax Optimizer, LTCG Harvester & NRI Sec 6 Studio'}
              </span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
              {country === 'AU'
                ? 'Simulate moves before June 30 — '
                : country === 'US'
                ? 'Simulate moves before year-end — '
                : 'Simulate moves before March 31 — '}
              <span className="italic text-emerald-700 dark:text-emerald-400">watch your tax drop live.</span>
            </h1>
            <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">
              {country === 'AU'
                ? 'Drag the What-If sliders to test s 290-170 Super, WFH 70c/hr, Private Hospital Cover MLS avoidance, < A$20k IAWO, and ITAA 1936 s 6(1) residency.'
                : country === 'US'
                ? 'Drag the What-If sliders to test 401(k)/HSA/IRA shields, OBBBA $40k SALT itemizing, § 1211(b) capital loss harvesting, and § 7701(b) Substantial Presence.'
                : 'Drag the What-If sliders to test Corporate NPS restructuring, Chapter VI-A shields, annual ₹1.25L tax-free equity harvesting, and Section 6 ROR/RNOR/NRI status rules.'}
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
        <div className="lg:col-span-6 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Sliders className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">Interactive What-If Tax Sliders</h2>
            </div>
            <span className="text-xs font-mono text-stone-500">Live {sym} Delta</span>
          </div>

          {sliderConfigs.map((s) => {
            const val = Number(sliders[s.key] ?? 0);
            return (
              <div key={s.key} className="space-y-1.5">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-slate-700 dark:text-slate-200">{s.label}</span>
                  <span className="font-mono font-bold text-emerald-700 dark:text-emerald-400 tabular-nums">
                    {s.isHours ? `+${val} hrs` : `+${formatMoney(val, country)}`}
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={s.max}
                  step={s.step}
                  value={val}
                  onChange={(e) => setSliders((prev) => ({ ...prev, [s.key]: Number(e.target.value) }))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
            );
          })}

          {country === 'AU' && (
            <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-3 text-xs cursor-pointer">
              <input
                type="checkbox"
                checked={Boolean(sliders.has_private_hospital_cover)}
                onChange={(e) =>
                  setSliders((prev) => ({ ...prev, has_private_hospital_cover: e.target.checked }))
                }
                className="accent-emerald-600"
              />
              <span>Hold Eligible Private Hospital Cover (Waives 1.0%–1.5% Medicare Levy Surcharge)</span>
            </label>
          )}

          <div className="rounded-2xl bg-[#FAF9F6] dark:bg-slate-950/70 border border-stone-200 dark:border-slate-800 p-4 grid grid-cols-2 gap-3 text-xs">
            <div>
              <div className="text-stone-500 dark:text-slate-400">
                {country === 'AU'
                  ? 'Simulated Active AU Tax'
                  : country === 'US'
                  ? 'Simulated Standard Deduction'
                  : 'Simulated New Regime Tax'}
              </div>
              <div className="text-base font-mono font-bold text-slate-900 dark:text-white mt-0.5 tabular-nums">
                {formatMoney(optData.what_if_result.scenario_tax_new, country)}
              </div>
            </div>
            <div>
              <div className="text-stone-500 dark:text-slate-400">
                {country === 'AU'
                  ? 'Simulated Without Deductions'
                  : country === 'US'
                  ? 'Simulated Schedule A Itemized'
                  : 'Simulated Old Regime Tax'}
              </div>
              <div className="text-base font-mono font-bold text-slate-900 dark:text-white mt-0.5 tabular-nums">
                {formatMoney(optData.what_if_result.scenario_tax_old, country)}
              </div>
            </div>
          </div>
        </div>

        {/* Ranked Personalized Savings Cards */}
        <div className="lg:col-span-6 space-y-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2 px-1">
            <h2 className="text-lg font-bold text-slate-900 dark:text-white">Ranked Personalized Action Cards</h2>
            {country !== 'AU' && (
              <span className="text-xs text-stone-500 dark:text-slate-400">
                {country === 'US' ? 'Standard Ded Threshold:' : 'Old Regime Break-even:'} ~
                {formatMoney(optData.breakeven_deductions_for_old_regime, country)}
              </span>
            )}
          </div>

          {optData.recommendations.map((rec) => (
            <div
              key={rec.id}
              className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-5 shadow-editorial space-y-2.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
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

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-mono text-slate-700 dark:text-slate-300">
                <span>
                  {rec.additional_investment_needed > 0
                    ? `Action / Contribution Needed: ${formatMoney(rec.additional_investment_needed, country)}`
                    : `Action / Contribution Needed: ${formatMoney(0, country)} (No extra cash outlay)`}
                </span>
                {rec.source_ref && <span className="text-[11px] text-stone-500">{rec.source_ref}</span>}
              </div>

              <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">{rec.plain_english}</p>

              {rec.eligibility_conditions && rec.eligibility_conditions.length > 0 && (
                <div className="rounded-xl bg-[#FAF9F6] dark:bg-slate-950/60 border border-stone-200/80 dark:border-slate-800 p-2.5 space-y-1">
                  <div className="text-[10px] font-mono uppercase tracking-wider text-stone-500 dark:text-slate-400">
                    Eligibility Conditions
                  </div>
                  <ul className="space-y-0.5 text-[11px] text-stone-600 dark:text-slate-300">
                    {rec.eligibility_conditions.map((cond: string, cIdx: number) => (
                      <li key={cIdx}>• {cond}</li>
                    ))}
                  </ul>
                </div>
              )}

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

      {/* SECTION 2: CAPITAL GAINS HARVESTING */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-400 flex items-center justify-center">
              <Sprout className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <span>
                  {country === 'AU'
                    ? 'Div 115 50% CGT Discount & Capital Loss Offset Simulator'
                    : country === 'US'
                    ? 'IRC § 1211(b) $3,000 Loss Offset & Wash-Sale (§ 1091) Simulator'
                    : '₹1.25 Lakh LTCG Tax-Gain & STCL Tax-Loss Harvesting Calculator'}
                </span>
                <Eli5Tooltip
                  term="Capital Gains Harvesting"
                  section={country === 'AU' ? 'Div 115' : country === 'US' ? 'IRC § 1211(b)' : 'Sec 112A'}
                  explanation={cg.explanation}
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

        {country === 'IN' && (
          <div className="space-y-1.5">
            <div className="flex justify-between text-xs">
              <span className="font-medium text-stone-600 dark:text-slate-300">
                Realized LTCG Used: <strong className="font-mono">{formatMoney(cg.ltcg_used, country)}</strong> /{' '}
                {formatMoney(cg.ltcg_exemption_limit, country)} Annual Tax-Free Quota
              </span>
              <span className="font-mono font-bold text-emerald-700 dark:text-emerald-400">
                Remaining Free Headroom: {formatMoney(cg.remaining_tax_free_ltcg_headroom, country)}
              </span>
            </div>
            <div className="h-3 w-full rounded-full bg-stone-100 dark:bg-slate-800 overflow-hidden">
              <div className="h-full bg-emerald-500 transition-all" style={{ width: `${ltcgProgressPct}%` }} />
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {country === 'IN' && (
            <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-4 space-y-2">
              <div className="flex justify-between text-xs font-semibold">
                <span>Unrealized Equity LTCG Available to Harvest</span>
                <span className="font-mono text-emerald-700 dark:text-emerald-400">
                  {formatMoney(sliders.unrealized_ltcg_equity, country)}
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
                    {formatMoney(cg.tax_saved_by_harvesting_ltcg, country)}
                  </strong>
                </span>
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-4 space-y-2">
            <div className="flex justify-between text-xs font-semibold">
              <span>
                {country === 'AU'
                  ? 'Capital Losses to Realize (Before 50% Discount)'
                  : country === 'US'
                  ? 'Capital Losses to Harvest (Up to $3,000 Ordinary Offset)'
                  : 'Unrealized Short-Term Loss (STCL) to Book'}
              </span>
              <span className="font-mono text-amber-700 dark:text-amber-400">
                {formatMoney(sliders.unrealized_stcg_loss, country)}
              </span>
            </div>
            <input
              type="range"
              min={0}
              max={country === 'IN' ? 200000 : 25000}
              step={country === 'IN' ? 5000 : 500}
              value={sliders.unrealized_stcg_loss}
              onChange={(e) => setSliders((p) => ({ ...p, unrealized_stcg_loss: Number(e.target.value) }))}
              className="w-full accent-amber-600 cursor-pointer"
            />
            <div className="text-xs text-stone-600 dark:text-slate-400">
              {country === 'AU'
                ? 'Capital losses offset gross gains before applying the 50% Div 115 discount: '
                : country === 'US'
                ? 'Offsets capital gains dollar-for-dollar plus up to $3,000 of W-2 income (watch 30-day § 1091 wash-sale rule): '
                : 'STCL offsets BOTH 20% STCG and 12.5% LTCG (unabsorbed loss carries forward 8 years if filed on time): '}
              <strong className="font-mono text-slate-900 dark:text-white">
                Saves {formatMoney(cg.loss_harvesting_offset_tax_saved, country)}
              </strong>
            </div>
          </div>
        </div>
      </div>

      {/* SECTION 3: COUNTRY-SPECIFIC RESIDENCY STATUS CALCULATOR */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 flex items-center justify-center">
              <Globe2 className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                {country === 'AU'
                  ? 'Australian Tax Residency Calculator (ITAA 1936 s 6(1))'
                  : country === 'US'
                  ? 'US Tax Residency & Substantial Presence Calculator (IRC § 7701(b))'
                  : 'NRI / RNOR Residential Status Calculator (Section 6) & US RSU / Schedule FA Guide'}
              </h2>
              <p className="text-xs text-stone-500 dark:text-slate-400">
                {country === 'AU'
                  ? 'Determine Resident (Stage 3 A$18,200 threshold), Foreign Resident (30% from A$1), WHM (15%), or Temporary Resident status.'
                  : country === 'US'
                  ? 'Calculate the 183-day weighted Substantial Presence Test across 3 years and FinCEN 114 FBAR applicability.'
                  : 'Check whether foreign RSUs, dividends, and overseas bank accounts are taxable or shielded in India.'}
              </p>
            </div>
          </div>
          <span className="rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-4 py-1 text-xs font-mono font-bold">
            Status: {residencyResult.status} ({residencyResult.section})
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {country === 'AU' ? (
            <div className="lg:col-span-6 space-y-4">
              <div>
                <div className="flex justify-between text-xs font-medium mb-1">
                  <span>Physical Days in Australia (Current FY)</span>
                  <span className="font-mono font-bold">{residencyInput.days_in_australia_current_fy ?? 0} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={365}
                  value={residencyInput.days_in_australia_current_fy ?? 0}
                  onChange={(e) =>
                    setResidencyInput((p) => ({ ...p, days_in_australia_current_fy: Number(e.target.value) }))
                  }
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1 text-xs">
                <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(residencyInput.resides_in_australia)}
                    onChange={(e) => setResidencyInput((p) => ({ ...p, resides_in_australia: e.target.checked }))}
                    className="accent-emerald-600"
                  />
                  <span>Resides in Australia (Ordinary Concepts)</span>
                </label>
                <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(residencyInput.australian_domicile)}
                    onChange={(e) => setResidencyInput((p) => ({ ...p, australian_domicile: e.target.checked }))}
                    className="accent-emerald-600"
                  />
                  <span>Australian Domicile</span>
                </label>
                <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(residencyInput.working_holiday_maker_visa)}
                    onChange={(e) =>
                      setResidencyInput((p) => ({ ...p, working_holiday_maker_visa: e.target.checked }))
                    }
                    className="accent-emerald-600"
                  />
                  <span>Working Holiday Maker (417/462 Visa)</span>
                </label>
                <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(residencyInput.temporary_resident_visa)}
                    onChange={(e) =>
                      setResidencyInput((p) => ({ ...p, temporary_resident_visa: e.target.checked }))
                    }
                    className="accent-emerald-600"
                  />
                  <span>Temporary Resident Visa (Subdiv 768-R)</span>
                </label>
              </div>
            </div>
          ) : country === 'US' ? (
            <div className="lg:col-span-6 space-y-4">
              <div>
                <div className="flex justify-between text-xs font-medium mb-1">
                  <span>Days in US (Current Tax Year — Min 31 for SPT)</span>
                  <span className="font-mono font-bold">{residencyInput.days_in_us_current_year ?? 0} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={365}
                  value={residencyInput.days_in_us_current_year ?? 0}
                  onChange={(e) =>
                    setResidencyInput((p) => ({ ...p, days_in_us_current_year: Number(e.target.value) }))
                  }
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs font-medium mb-1">
                  <span>Days in US (Prior Year 1 — Weighted 1/3)</span>
                  <span className="font-mono font-bold">{residencyInput.days_prev_year_1 ?? 0} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={365}
                  value={residencyInput.days_prev_year_1 ?? 0}
                  onChange={(e) => setResidencyInput((p) => ({ ...p, days_prev_year_1: Number(e.target.value) }))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs font-medium mb-1">
                  <span>Days in US (Prior Year 2 — Weighted 1/6)</span>
                  <span className="font-mono font-bold">{residencyInput.days_prev_year_2 ?? 0} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={365}
                  value={residencyInput.days_prev_year_2 ?? 0}
                  onChange={(e) => setResidencyInput((p) => ({ ...p, days_prev_year_2: Number(e.target.value) }))}
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1 text-xs">
                <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(residencyInput.has_green_card)}
                    onChange={(e) => setResidencyInput((p) => ({ ...p, has_green_card: e.target.checked }))}
                    className="accent-emerald-600"
                  />
                  <span>US Green Card Holder</span>
                </label>
                <label className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={Boolean(residencyInput.closer_connection_exception)}
                    onChange={(e) =>
                      setResidencyInput((p) => ({ ...p, closer_connection_exception: e.target.checked }))
                    }
                    className="accent-emerald-600"
                  />
                  <span>Closer Connection (Form 8840)</span>
                </label>
              </div>
            </div>
          ) : (
            <div className="lg:col-span-6 space-y-4">
              <div>
                <div className="flex justify-between text-xs font-medium mb-1">
                  <span>Physical Days in India (Current FY)</span>
                  <span className="font-mono font-bold">{residencyInput.days_in_india_current_fy ?? 0} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={365}
                  value={residencyInput.days_in_india_current_fy ?? 0}
                  onChange={(e) =>
                    setResidencyInput((p) => ({ ...p, days_in_india_current_fy: Number(e.target.value) }))
                  }
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs font-medium mb-1">
                  <span>Total Days in India (Preceding 4 FYs)</span>
                  <span className="font-mono font-bold">{residencyInput.days_in_india_preceding_4_fys ?? 0} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={1460}
                  step={10}
                  value={residencyInput.days_in_india_preceding_4_fys ?? 0}
                  onChange={(e) =>
                    setResidencyInput((p) => ({ ...p, days_in_india_preceding_4_fys: Number(e.target.value) }))
                  }
                  className="w-full accent-emerald-600 cursor-pointer"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs font-medium mb-1">
                  <span>Total Days in India (Preceding 7 FYs — ≤729 grants RNOR!)</span>
                  <span className="font-mono font-bold">{residencyInput.days_in_india_preceding_7_fys ?? 0} days</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={2555}
                  step={15}
                  value={residencyInput.days_in_india_preceding_7_fys ?? 0}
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
                    checked={Boolean(residencyInput.visiting_india_from_abroad)}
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
                    checked={Boolean(residencyInput.india_sourced_income_exceeds_15l)}
                    onChange={(e) =>
                      setResidencyInput((p) => ({ ...p, india_sourced_income_exceeds_15l: e.target.checked }))
                    }
                    className="accent-emerald-600"
                  />
                  <span>India-sourced income exceeds ₹15 Lakh</span>
                </label>
              </div>
            </div>
          )}

          <div className="lg:col-span-6 rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-5 space-y-3">
            <div className="text-base font-bold text-slate-900 dark:text-white">{residencyResult.status_full}</div>
            <div className="text-xs font-mono text-emerald-700 dark:text-emerald-400">
              {residencyResult.rule_triggered}
            </div>
            <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">
              {residencyResult.plain_english}
            </p>
            <div className="grid grid-cols-2 gap-2.5 text-xs pt-1">
              {country === 'AU' ? (
                <>
                  <div className="rounded-xl bg-white dark:bg-slate-900 p-3 border border-stone-200/80 dark:border-slate-800">
                    <div className="text-stone-400">50% CGT Discount (Div 115)</div>
                    <div className="font-bold mt-0.5 text-slate-900 dark:text-white">
                      {residencyResult.taxable_scope.cgt_50_discount ? 'YES — Eligible' : 'NO — Not Eligible'}
                    </div>
                  </div>
                  <div className="rounded-xl bg-white dark:bg-slate-900 p-3 border border-stone-200/80 dark:border-slate-800">
                    <div className="text-stone-400">Medicare Levy Scope</div>
                    <div className="font-bold mt-0.5 text-slate-900 dark:text-white">
                      {residencyResult.taxable_scope.medicare_levy || '2% Resident Levy'}
                    </div>
                  </div>
                </>
              ) : country === 'US' ? (
                <>
                  <div className="rounded-xl bg-white dark:bg-slate-900 p-3 border border-stone-200/80 dark:border-slate-800">
                    <div className="text-stone-400">Foreign Income Scope</div>
                    <div className="font-bold mt-0.5 text-slate-900 dark:text-white">
                      {residencyResult.taxable_scope.foreign_income}
                    </div>
                  </div>
                  <div className="rounded-xl bg-white dark:bg-slate-900 p-3 border border-stone-200/80 dark:border-slate-800">
                    <div className="text-stone-400">FinCEN 114 FBAR Required?</div>
                    <div className="font-bold mt-0.5 text-slate-900 dark:text-white">
                      {residencyResult.taxable_scope.fbar_fincen_114_required
                        ? 'YES (if foreign accts > $10k)'
                        : 'NO — Exempt'}
                    </div>
                  </div>
                </>
              ) : (
                <>
                  <div className="rounded-xl bg-white dark:bg-slate-900 p-3 border border-stone-200/80 dark:border-slate-800">
                    <div className="text-stone-400">Schedule FA Required?</div>
                    <div className="font-bold mt-0.5 text-slate-900 dark:text-white">
                      {residencyResult.taxable_scope.schedule_fa_required ? 'YES — Mandatory (ITR-2/3)' : 'NO — Exempt'}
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
                </>
              )}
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
