import React, { useEffect, useState } from 'react';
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
import type { CountryCode, NoticeDecodeResponse } from '../types/tax';
import { decodeNoticeApi } from '../lib/api';
import { fallbackDecodeNotice } from '../lib/fallbacks';
import { formatMoney } from '../lib/format';

interface NoticeDecoderProps {
  country?: CountryCode;
  assessmentYear?: string;
}

const SAMPLE_NOTICES_BY_COUNTRY: Record<CountryCode, { id: string; label: string; text: string }[]> = {
  AU: [
    {
      id: 'ATO_NOA',
      label: 'ATO Notice of Assessment (NOA)',
      text: 'AUSTRALIAN TAXATION OFFICE — NOTICE OF ASSESSMENT FY 2025-26. Taxable Income: A$117,164. Medicare Levy + MLS Tier 2 (no private hospital cover) + Marginal HELP Repayment applied. Net Amount Payable: A$8,582.',
    },
    {
      id: 'ATO_BAS_REVIEW',
      label: 'ATO BAS / GST Review',
      text: 'ATO ACTIVITY STATEMENT (BAS) REVIEW. Variance detected between G1 Total Sales / 1B GST Credits and annual ledger. Proposed adjustment: A$2,450.',
    },
    {
      id: 'ATO_DIV7A_SG_AUDIT',
      label: 'ATO Div 7A / SG Audit',
      text: 'ATO REVIEW — DIVISION 7A SHAREHOLDER LOAN & SUPERANNUATION GUARANTEE CHARGE (SGAA 1992). Verify complying s 109N loan agreement (8.37% benchmark) and quarterly 12% SG payments. Potential liability: A$6,800.',
    },
    {
      id: 'ATO_PAYG_DEBT',
      label: 'ATO PAYG Instalment Notice',
      text: 'ATO PAYG INSTALMENT VARIATION & TAX DEBT REMINDER. Quarterly 5A instalment payable for FY 2025-26.',
    },
  ],
  IN: [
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
  ],
  US: [
    {
      id: 'IRS_CP2000',
      label: 'IRS CP2000 Underreporter',
      text: 'INTERNAL REVENUE SERVICE — NOTICE CP2000 (TAX YEAR 2025). Proposed changes to Form 1040 based on unreported Form 1099-NEC ($12,400) and Form 1099-INT ($1,850). Proposed increase in tax: $4,887. Respond within 30 days.',
    },
    {
      id: 'IRS_CP14',
      label: 'IRS CP14 Balance Due',
      text: 'IRS NOTICE CP14 — UNPAID BALANCE DUE ON FORM 1040. Amount due: $2,400. Check whether Form 1040-ES estimated payments were credited under spouse SSN.',
    },
    {
      id: 'IRS_CP504',
      label: 'IRS CP504 Intent to Levy',
      text: 'IRS NOTICE CP504 — URGENT NOTICE OF INTENT TO LEVY STATE TAX REFUND. Unpaid balance due: $4,200.',
    },
    {
      id: 'IRS_LETTER_525',
      label: 'IRS Letter 525 Audit Report',
      text: 'IRS LETTER 525 — 30-DAY EXAMINATION REPORT (FORM 4549). Substantiate Schedule C deductions within 30 days.',
    },
  ],
};

export const NoticeDecoder: React.FC<NoticeDecoderProps> = ({
  country = 'IN',
  assessmentYear,
}) => {
  const sampleList = SAMPLE_NOTICES_BY_COUNTRY[country] || SAMPLE_NOTICES_BY_COUNTRY.IN;
  const [noticeText, setNoticeText] = useState<string>(sampleList[0].text);
  const [decoded, setDecoded] = useState<NoticeDecodeResponse>(() =>
    fallbackDecodeNotice(sampleList[0].text, country)
  );
  const [loading, setLoading] = useState<boolean>(false);
  const [noticePassword, setNoticePassword] = useState<string>('');

  useEffect(() => {
    const nextSamples = SAMPLE_NOTICES_BY_COUNTRY[country] || SAMPLE_NOTICES_BY_COUNTRY.IN;
    setNoticeText(nextSamples[0].text);
    setDecoded(fallbackDecodeNotice(nextSamples[0].text, country));
  }, [country]);

  const runDecode = async (text: string, file?: File, sectionHint?: string) => {
    setLoading(true);
    try {
      const res = await decodeNoticeApi(text, file, sectionHint, noticePassword, country, assessmentYear);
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

  const headerPrompt =
    country === 'AU'
      ? 'Got a notice or review letter from the ATO?'
      : country === 'US'
      ? 'Got a CP2000, CP14, or Letter 525 from the IRS?'
      : 'Got an email from the Income Tax Department?';

  const subPrompt =
    country === 'AU'
      ? 'Paste or upload any ATO letter (Notice of Assessment, BAS Review, Div 7A / SG Audit, PAYG Debt) to see statutory deadlines and myGov / OSfB steps.'
      : country === 'US'
      ? 'Paste or upload any IRS notice (CP2000, CP14, CP504, Letter 525) to verify whether the proposed tax is accurate and get exact IRS rebuttal steps.'
      : 'Paste or upload any notice (143(1), 139(9), 133(6), 148, 245) to see how urgent it really is, whether the tax demand is valid, and the exact buttons to click on eportal.incometax.gov.in.';

  return (
    <div className="space-y-6">
      <div className="rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 sm:p-8 shadow-editorial">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-full bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800/60 px-3 py-1 text-xs font-semibold text-amber-800 dark:text-amber-300 mb-3">
            <FileWarning className="w-3.5 h-3.5" />
            <span>Calm {country} Tax Notice Decoder · Zero Panic</span>
          </div>
          <h1 className="font-serif text-3xl sm:text-4xl text-slate-900 dark:text-white leading-tight">
            {headerPrompt}{' '}
            <span className="italic text-emerald-700 dark:text-emerald-400">Let’s translate it into plain English.</span>
          </h1>
          <p className="mt-2 text-sm text-stone-600 dark:text-slate-300">{subPrompt}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-5 rounded-3xl border border-stone-200/90 dark:border-slate-800 bg-white dark:bg-slate-900/80 p-6 shadow-editorial space-y-4">
          <div className="text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400">
            1-Click {country} Sample Notices
          </div>
          <div className="flex flex-wrap gap-1.5">
            {sampleList.map((s) => (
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
            placeholder={`Paste text from your ${country === 'AU' ? 'ATO' : country === 'US' ? 'IRS' : 'Income Tax'} notice...`}
            className="w-full rounded-2xl border border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-950 p-3.5 text-xs font-mono text-slate-800 dark:text-slate-200 focus:outline-none focus:border-emerald-500"
          />

          <div className="flex items-center gap-2 rounded-xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 px-3 py-2">
            <KeyRound className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
            <input
              type="text"
              value={noticePassword}
              onChange={(e) => setNoticePassword(e.target.value)}
              placeholder={
                country === 'IN'
                  ? '143(1) PDF password (optional): pan + DDMMYYYY'
                  : 'PDF password (if encrypted, optional)'
              }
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
                  ? `Demand: ${formatMoney(decoded.demand_amount_detected, country)}`
                  : decoded.refund_amount_detected > 0
                  ? `Refund: +${formatMoney(decoded.refund_amount_detected, country)}`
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

          <div className="space-y-2">
            <div className="text-xs font-bold uppercase tracking-wider text-stone-500 dark:text-slate-400 flex items-center gap-1.5">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
              <span>What to Verify Before Responding</span>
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
