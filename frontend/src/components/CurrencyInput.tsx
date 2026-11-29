import React from 'react';
import type { CountryCode } from '../types/tax';
import { currencySymbol, formatCompact, formatMoney } from '../lib/format';
import { Eli5Tooltip } from './Eli5Tooltip';

interface CurrencyInputProps {
  label: string;
  value: number;
  onChange: (next: number) => void;
  country?: CountryCode;
  hint?: string;
  eli5?: string;
  section?: string;
  maxCap?: number;
  quickPresets?: { label: string; value: number }[];
  badge?: string;
  allowNegative?: boolean;
}

export const CurrencyInput: React.FC<CurrencyInputProps> = ({
  label,
  value,
  onChange,
  country = 'IN',
  hint,
  eli5,
  section,
  maxCap,
  quickPresets,
  badge,
  allowNegative = false,
}) => {
  const sym = currencySymbol(country);
  const pctUsed = maxCap && maxCap > 0 ? Math.min(100, Math.round((value / maxCap) * 100)) : null;

  return (
    <div className="rounded-2xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4 transition-colors focus-within:border-emerald-500/70">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-sm font-semibold text-slate-800 dark:text-slate-100">{label}</label>
          {section && (
            <span className="font-mono text-[11px] px-2 py-0.5 rounded-full bg-stone-100 dark:bg-slate-800 text-stone-600 dark:text-slate-300">
              {section}
            </span>
          )}
          {badge && (
            <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200/70 dark:border-emerald-800/60">
              {badge}
            </span>
          )}
          {eli5 && <Eli5Tooltip term={label} explanation={eli5} section={section} />}
        </div>
        {value !== 0 && (
          <span
            className={`font-mono text-xs font-medium tabular-nums ${
              value < 0 ? 'text-amber-700 dark:text-amber-400' : 'text-emerald-700 dark:text-emerald-400'
            }`}
          >
            {value < 0 ? `-${formatMoney(Math.abs(value), country)}` : `${formatMoney(value, country)} (${formatCompact(value, country)})`}
          </span>
        )}
      </div>

      <div className="relative flex items-center">
        <span className="absolute left-3.5 text-base font-semibold text-stone-400 dark:text-slate-500 select-none">
          {sym}
        </span>
        <input
          type="number"
          min={allowNegative ? undefined : 0}
          step={1000}
          value={value === 0 ? '' : value}
          placeholder="0"
          onChange={(e) => {
            const raw = e.target.value;
            if (raw === '' || raw === '-') {
              onChange(0);
              return;
            }
            const parsed = Number(raw);
            if (!Number.isFinite(parsed)) {
              onChange(0);
              return;
            }
            onChange(allowNegative ? Math.round(parsed) : parsed >= 0 ? Math.round(parsed) : 0);
          }}
          className="w-full rounded-xl border border-stone-200 dark:border-slate-700/80 bg-[#FAF9F6] dark:bg-slate-950/70 pl-9 pr-4 py-2.5 text-base font-mono font-semibold text-slate-900 dark:text-slate-100 placeholder:text-stone-400 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 focus:border-emerald-500 tabular-nums"
        />
      </div>

      {(hint || quickPresets || pctUsed !== null) && (
        <div className="mt-2.5 space-y-2">
          {pctUsed !== null && maxCap && (
            <div className="space-y-1">
              <div className="flex justify-between text-[11px] text-stone-500 dark:text-slate-400">
                <span>Statutory Limit Utilization</span>
                <span className="font-mono tabular-nums">
                  {formatMoney(Math.min(value, maxCap), country)} / {formatMoney(maxCap, country)} ({pctUsed}%)
                </span>
              </div>
              <div className="h-1.5 w-full rounded-full bg-stone-100 dark:bg-slate-800 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all ${
                    value > maxCap ? 'bg-amber-500' : 'bg-emerald-500'
                  }`}
                  style={{ width: `${pctUsed}%` }}
                />
              </div>
              {value > maxCap && (
                <p className="text-[11px] text-amber-700 dark:text-amber-400">
                  Capped automatically at {formatMoney(maxCap, country)} per statutory rules.
                </p>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            {hint && <p className="text-xs text-stone-500 dark:text-slate-400">{hint}</p>}
            {quickPresets && quickPresets.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {quickPresets.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => onChange(preset.value)}
                    className="rounded-full border border-stone-200 dark:border-slate-700 bg-stone-50 dark:bg-slate-800/80 px-2.5 py-0.5 text-[11px] font-medium text-stone-600 dark:text-slate-300 hover:border-emerald-500/60 hover:text-emerald-700 dark:hover:text-emerald-300 transition-colors cursor-pointer"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
