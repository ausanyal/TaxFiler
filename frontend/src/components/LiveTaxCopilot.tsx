import React, { useEffect, useState } from 'react';
import {
  BookMarked,
  Bot,
  ExternalLink,
  Globe,
  RefreshCw,
  Send,
  Sparkles,
} from 'lucide-react';
import type { AssistantAskResponse, AssessmentYear, CountryCode, TaxLawUpdate } from '../types/tax';
import { askAssistantApi, fetchLiveUpdatesApi } from '../lib/api';
import { FALLBACK_LIVE_UPDATES, fallbackAskCopilot } from '../lib/fallbacks';

interface LiveTaxCopilotProps {
  assessmentYear: AssessmentYear;
  country: CountryCode;
}

const SUGGESTED_QUESTIONS = [
  'Why does ₹12.75L salary pay ₹0 tax in AY 2026-27, and what if I also have ₹50,000 stock STCG?',
  'How does Employer NPS u/s 80CCD(2) reduce tax inside the New Regime?',
  'How are Crypto VDA gains and losses taxed under Section 115BBH & 194S?',
  'How do I report US RSUs in Schedule FA and claim Form 67 Foreign Tax Credit?',
  'I forgot to report ₹42,000 FD interest in last year’s ITR — should I file 139(5) Revised or ITR-U?',
];

export const LiveTaxCopilot: React.FC<LiveTaxCopilotProps> = ({ assessmentYear, country }) => {
  const [question, setQuestion] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [history, setHistory] = useState<AssistantAskResponse[]>(() => [
    fallbackAskCopilot(SUGGESTED_QUESTIONS[0], `AY ${assessmentYear}`),
  ]);
  const [updates, setUpdates] = useState<TaxLawUpdate[]>(FALLBACK_LIVE_UPDATES);
  const [liveWebActive, setLiveWebActive] = useState<boolean>(false);

  useEffect(() => {
    let cancelled = false;
    fetchLiveUpdatesApi().then((res) => {
      if (!cancelled) {
        setUpdates(res.updates);
        setLiveWebActive(res.live_web_fetched);
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleAsk = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setQuestion('');
    try {
      const ans = await askAssistantApi(trimmed, assessmentYear, country);
      setHistory((prev) => [ans, ...prev]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800/60 px-3 py-1 text-xs font-semibold text-emerald-800 dark:text-emerald-300 mb-3">
              <Bot className="w-3.5 h-3.5" />
              <span>Statutory & Live-Grounded Tax Law Copilot · AY {assessmentYear}</span>
            </div>
            <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
              Ask any tax question —{' '}
              <span className="italic text-emerald-700 dark:text-emerald-400">cited by Section, Rule & AY.</span>
            </h1>
            <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">
              Every answer combines our verified statutory corpus (`Income-tax Act 1961`, `Finance Act 2025`, & `New
              Income-tax Act 2025`) with live CBDT/portal sources — always accompanied by an ELI5 summary.
            </p>
          </div>

          <div className="inline-flex items-center gap-2 rounded-full border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950 px-4 py-2 text-xs font-medium text-stone-600 dark:text-slate-300 shrink-0">
            <Globe className="w-4 h-4 text-emerald-600" />
            <span>{liveWebActive ? 'Live Web Grounding Connected' : 'Statutory Corpus + Grounded Citations Ready'}</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Q&A Column */}
        <div className="lg:col-span-8 space-y-5">
          {/* Ask Box */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleAsk(question);
            }}
            className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-4 shadow-editorial space-y-3"
          >
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask e.g. 'Can I claim HRA and Home Loan interest together?' or 'Do I get 87A rebate on STCG?'"
                className="flex-1 rounded-2xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 px-4 py-3 text-sm text-slate-900 dark:text-white focus:outline-none focus:border-emerald-500"
              />
              <button
                type="submit"
                disabled={loading || !question.trim()}
                className="inline-flex items-center gap-2 rounded-2xl bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-5 py-3 text-xs font-bold shadow-sm disabled:opacity-40 cursor-pointer"
              >
                {loading ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                <span>{loading ? 'Researching...' : 'Ask Copilot'}</span>
              </button>
            </div>

            {/* Suggested Beginner Chips */}
            <div className="flex flex-wrap gap-1.5">
              {SUGGESTED_QUESTIONS.map((sq, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => handleAsk(sq)}
                  className="text-left rounded-full border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 px-3 py-1 text-[11px] text-stone-600 dark:text-slate-300 hover:border-emerald-500 hover:text-emerald-700 dark:hover:text-emerald-300 transition-colors cursor-pointer"
                >
                  {sq}
                </button>
              ))}
            </div>
          </form>

          {/* Answer Cards */}
          {history.map((item, idx) => (
            <article
              key={idx}
              className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-stone-200/80 dark:border-slate-800">
                <h2 className="text-base font-bold text-slate-900 dark:text-white">Q: {item.question}</h2>
                <span className="font-mono text-[11px] px-2.5 py-0.5 rounded-full bg-stone-100 dark:bg-slate-800 text-stone-600 dark:text-slate-300">
                  {item.assessment_year} · {item.retrieval_mode}
                </span>
              </div>

              {/* ELI5 Takeaway */}
              {item.eli5_summary && (
                <div className="rounded-2xl bg-emerald-50/70 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 p-4">
                  <div className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-800 dark:text-emerald-300 mb-1">
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>Explain Like I’m 5 Takeaway</span>
                  </div>
                  <p className="text-xs sm:text-sm font-medium text-slate-800 dark:text-slate-100 leading-relaxed">
                    {item.eli5_summary}
                  </p>
                </div>
              )}

              {/* Detailed Statutory Breakdown */}
              <div className="space-y-2 text-sm text-slate-700 dark:text-slate-200 leading-relaxed whitespace-pre-line">
                {item.answer_markdown.replace(/\*\*/g, '')}
              </div>

              {/* Statutory Section Badges */}
              {item.citations.length > 0 && (
                <div className="space-y-2 pt-2">
                  <div className="text-[11px] font-mono uppercase tracking-wider text-stone-500 dark:text-slate-400 flex items-center gap-1.5">
                    <BookMarked className="w-3.5 h-3.5 text-emerald-600" />
                    <span>Statutory Citations</span>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {item.citations.map((c, cIdx) => (
                      <div
                        key={cIdx}
                        className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-xs font-bold text-emerald-700 dark:text-emerald-400">
                            {c.section}
                          </span>
                          <span className="text-[10px] font-mono text-stone-500">{c.ay_applicability}</span>
                        </div>
                        <p className="text-xs text-stone-600 dark:text-slate-300 mt-1">{c.summary}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Official Sources & Follow-ups */}
              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-stone-200/80 dark:border-slate-800">
                <div className="flex flex-wrap gap-2">
                  {item.sources.map((src, sIdx) => (
                    <a
                      key={sIdx}
                      href={src.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-full bg-stone-100 dark:bg-slate-800 px-3 py-1 text-[11px] font-medium text-slate-700 dark:text-slate-300 hover:text-emerald-600"
                    >
                      <span>{src.title}</span>
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  ))}
                </div>
              </div>
            </article>
          ))}
        </div>

        {/* Right Live Statutory Feed */}
        <aside className="lg:col-span-4 space-y-3">
          <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-5 shadow-editorial space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                CBDT & Finance Act Key Updates
              </h3>
              <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300">
                Verified
              </span>
            </div>

            <div className="space-y-3">
              {updates.map((u) => (
                <div
                  key={u.id}
                  className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-3.5 space-y-1.5"
                >
                  <div className="flex items-center justify-between text-[10px] font-mono text-stone-500">
                    <span>{u.assessment_year}</span>
                    <span>{u.date}</span>
                  </div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white leading-snug">{u.title}</div>
                  <p className="text-xs text-stone-600 dark:text-slate-400 leading-relaxed">{u.summary}</p>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <div className="flex flex-wrap gap-1">
                      {u.sections.map((sec, i) => (
                        <span
                          key={i}
                          className="font-mono text-[10px] px-2 py-0.5 rounded bg-emerald-100/80 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300"
                        >
                          {sec}
                        </span>
                      ))}
                    </div>
                    <a
                      href={u.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700 dark:text-emerald-400 hover:underline"
                    >
                      <span>Source</span>
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};
