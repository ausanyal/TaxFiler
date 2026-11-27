import React, { useState } from 'react';
import { HelpCircle, Sparkles, X } from 'lucide-react';

interface Eli5TooltipProps {
  term: string;
  explanation: string;
  section?: string;
}

export const Eli5Tooltip: React.FC<Eli5TooltipProps> = ({ term, explanation, section }) => {
  const [open, setOpen] = useState(false);

  return (
    <span className="relative inline-flex items-center align-middle">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={`Explain ${term} simply`}
        className="inline-flex items-center gap-1 rounded-full border border-stone-200/90 dark:border-slate-700 bg-stone-100/80 dark:bg-slate-800/80 px-2 py-0.5 text-[11px] font-medium text-stone-600 dark:text-slate-300 hover:border-emerald-500/50 hover:text-emerald-700 dark:hover:text-emerald-300 transition-colors cursor-pointer"
      >
        <HelpCircle className="w-3 h-3 text-emerald-600 dark:text-emerald-400" />
        <span>ELI5</span>
      </button>

      {open && (
        <span
          role="region"
          aria-label={`Plain English explanation for ${term}`}
          className="z-40 mt-2 block sm:absolute sm:left-0 sm:top-full sm:w-80 rounded-2xl border border-emerald-200/80 dark:border-emerald-800/60 bg-white dark:bg-slate-900 p-3.5 shadow-editorial-lg text-left"
        >
          <span className="flex items-start justify-between gap-2 mb-1.5">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-800 dark:text-emerald-300">
              <Sparkles className="w-3.5 h-3.5 shrink-0" />
              <span>{term}</span>
              {section && (
                <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/70 border border-emerald-200/60 dark:border-emerald-800/60">
                  {section}
                </span>
              )}
            </span>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="text-stone-400 hover:text-stone-700 dark:hover:text-slate-200 p-0.5"
              aria-label="Close explanation"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </span>
          <span className="block text-xs leading-relaxed text-stone-600 dark:text-slate-300 font-normal">
            {explanation}
          </span>
        </span>
      )}
    </span>
  );
};
