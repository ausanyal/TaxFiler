import React, { useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileWarning,
  KeyRound,
  ShieldCheck,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import type { NoticeDecodeResponse } from '../types/tax';
import { decodeNoticeApi } from '../lib/api';
import { fallbackDecodeNotice } from '../lib/fallbacks';
import { formatMoney } from '../lib/format';

const SAMPLE_NOTICES = [
  {
    id: '143_1',
    label: 'Sec 143(1) Intimation Demand',
    text: 'INTIMATION U/S 143(1) OF THE INCOME TAX ACT 1961. CPC Bengaluru computation shows Income from Other Sources mismatch with AIS SFT-005 FD interest. Net Tax Demand Payable: Rs. 14,820.',
  },
  {
    id: '139_9',
    label: 'Sec 139(9) Defective Return',
    text: 'NOTICE UNDER SECTION 139(9) DEFECTIVE RETURN. Error Code 85: Gross receipts shown in Form 26AS u/s 194J exceed receipts declared in ITR-1. Respond within 15 days.',
  },
  {
    id: '133_6',
    label: 'Sec 133(6) Verification Query',
    text: 'NOTICE UNDER SECTION 133(6) E-VERIFICATION SCHEME. Kindly furnish documentary evidence for HRA exemption u/s 10(13A) and Section 80G deduction claimed for AY 2025-26.',
  },
  {
    id: '148',
    label: 'Sec 148 / 148A Escaped Income',
    text: 'SHOW CAUSE NOTICE UNDER SECTION 148A(b) — Income Escaping Assessment. High-value SFT equity/crypto/property transaction flagged on Insight Portal.',
  },
];

export const NoticeDecoder: React.FC = () => {
  const [noticeText, setNoticeText] = useState<string>(SAMPLE_NOTICES[0].text);
  const [decoded, setDecoded] = useState<NoticeDecodeResponse>(() => fallbackDecodeNotice(SAMPLE_NOTICES[0].text));
  const [loading, setLoading] = useState<boolean>(false);
  const [noticePassword, setNoticePassword] = useState<string>('');

  const runDecode = async (text: string, file?: File, sectionHint?: string) => {
    setLoading(true);
    try {
      const res = await decodeNoticeApi(text, file, sectionHint, noticePassword);
      setDecoded(res);
    } finally {
      setLoading(false);
    }
  };

  const sevStyle =
    decoded.severity === 'high'
      ? 'bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300 border-rose-300 dark:border-rose-800'
      : decoded.severity === 'medium'
      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 border-amber-300 dark:border-amber-800'
      : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-full bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800/60 px-3 py-1 text-xs font-semibold text-amber-800 dark:text-amber-300 mb-3">
            <FileWarning className="w-3.5 h-3.5" />
            <span>Calm Income Tax Notice Decoder · Zero Panic</span>
          </div>
          <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
            Got an email from the Income Tax Department?{' '}
            <span className="italic text-emerald-700 dark:text-emerald-400">Let’s translate it into plain English.</span>
          </h1>
          <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">
            Paste or upload any notice (`143(1)`, `139(9)`, `133(6)`, `148`, `245`) to see how urgent it really is,
            whether the tax demand is valid, and the exact buttons to click on `eportal.incometax.gov.in`.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Input Card */}
        <div className="lg:col-span-5 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
          <div className="text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
            1-Click Sample Notices
          </div>
          <div className="flex flex-wrap gap-1.5">
            {SAMPLE_NOTICES.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  setNoticeText(s.text);
                  runDecode(s.text, undefined, s.id);
                }}
                className="rounded-full border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-800 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
              >
                {s.label}
              </button>
            ))}
          </div>

          <textarea
            rows={5}
            value={noticeText}
            onChange={(e) => setNoticeText(e.target.value)}
            placeholder="Paste text from your Income Tax Notice email or PDF..."
            className="w-full rounded-2xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 p-3.5 text-xs font-mono text-slate-800 dark:text-slate-200 focus:outline-none focus:border-emerald-500"
          />

          <div className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 px-3 py-2">
            <KeyRound className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
            <input
              type="text"
              value={noticePassword}
              onChange={(e) => setNoticePassword(e.target.value)}
              placeholder="143(1) PDF password (optional): pan + DDMMYYYY"
              className="w-full text-xs font-mono text-slate-800 dark:text-slate-200 focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <label
              htmlFor="notice-pdf-upload"
              className="inline-flex items-center gap-2 rounded-full border border-stone-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-700 dark:text-slate-200 hover:border-emerald-500 cursor-pointer"
            >
              <UploadCloud className="w-4 h-4 text-emerald-600" />
              <span>Upload Notice PDF</span>
              <input
                id="notice-pdf-upload"
                type="file"
                accept=".pdf,.txt,.png,.jpg"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.currentTarget.value = '';
                  if (f) runDecode(noticeText, f);
                }}
              />
            </label>

            <button
              type="button"
              disabled={loading || !noticeText.trim()}
              onClick={() => runDecode(noticeText)}
              className="inline-flex items-center gap-2 rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-5 py-2 text-xs font-bold shadow-sm cursor-pointer disabled:opacity-40"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{loading ? 'Decoding...' : 'Decode Notice Now'}</span>
            </button>
          </div>
        </div>

        {/* Right Decoded Result */}
        <div className="lg:col-span-7 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-7 shadow-editorial space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <span className="font-mono text-xs font-bold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                {decoded.detected_section}
              </span>
              <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-0.5">{decoded.notice_title}</h2>
            </div>
            <span className={`text-xs font-bold uppercase px-3 py-1 rounded-full border ${sevStyle}`}>
              {decoded.severity} Urgency
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="rounded-2xl bg-[#FAF9F6] dark:bg-slate-950/60 border border-stone-200 dark:border-slate-800 p-3.5">
              <div className="text-[11px] font-mono uppercase text-stone-500 flex items-center gap-1">
                <Clock className="w-3.5 h-3.5 text-amber-600" /> Response Deadline
              </div>
              <div className="text-xs font-bold text-slate-900 dark:text-white mt-1">{decoded.urgency_deadline}</div>
            </div>
            <div className="rounded-2xl bg-[#FAF9F6] dark:bg-slate-950/60 border border-stone-200 dark:border-slate-800 p-3.5">
              <div className="text-[11px] font-mono uppercase text-stone-500 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" /> Demand / Refund Detected
              </div>
              <div className="text-xs font-mono font-bold text-slate-900 dark:text-white mt-1">
                {decoded.demand_amount_detected > 0
                  ? `Demand: ${formatMoney(decoded.demand_amount_detected)}`
                  : decoded.refund_amount_detected > 0
                  ? `Refund: +${formatMoney(decoded.refund_amount_detected)}`
                  : 'No immediate monetary demand'}
              </div>
            </div>
          </div>

          <div className="rounded-2xl bg-emerald-50/60 dark:bg-emerald-950/30 border border-emerald-200/80 dark:border-emerald-800/60 p-4 space-y-1.5">
            <div className="text-xs font-bold uppercase tracking-wider text-emerald-800 dark:text-emerald-300">
              In Plain English — Why You Got This
            </div>
            <p className="text-xs sm:text-sm text-slate-800 dark:text-slate-200 leading-relaxed">
              {decoded.plain_english_why}
            </p>
            <p className="text-xs text-stone-600 dark:text-slate-300 pt-1">
              <strong>Validity Check:</strong> {decoded.is_demand_likely_valid}
            </p>
          </div>

          {/* What to Check */}
          <div className="space-y-2">
            <div className="text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400 flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
              <span>What to Verify Before Clicking Agree/Disagree</span>
            </div>
            <ul className="space-y-1.5 text-xs text-stone-700 dark:text-slate-300">
              {decoded.what_to_check.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>

          {/* Exact Portal Response Steps */}
          <div className="space-y-2.5 pt-2 border-t border-stone-200/80 dark:border-slate-800">
            <div className="text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
              Exact Portal Response Steps
            </div>
            {decoded.portal_response_steps.map((s) => (
              <div
                key={s.step}
                className="rounded-xl bg-[#FAF9F6] dark:bg-slate-950/50 border border-stone-200 dark:border-slate-800 p-3.5 flex items-start gap-3"
              >
                <span className="w-6 h-6 rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 text-xs font-mono font-bold flex items-center justify-center shrink-0">
                  {s.step}
                </span>
                <div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white">{s.action}</div>
                  <div className="text-xs text-stone-600 dark:text-slate-400 mt-0.5">{s.detail}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
