import React, { useState } from 'react';
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Copy,
  ExternalLink,
  KeyRound,
  Mail,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import type { CountryCode, KnowHowDocId } from '../types/tax';

export interface DocumentKnowHowDrawerProps {
  country?: CountryCode;
  activeDoc: KnowHowDocId;
  assessmentYear: string;
  onSelectDoc: (doc: KnowHowDocId) => void;
  onClose: () => void;
}

interface DocGuideSpec {
  id: KnowHowDocId;
  shortTab: string;
  title: string;
  sourceBadge: string;
  passwordFormula: string;
  passwordDetail: string;
  steps: {
    title: string;
    path: string;
    detail: string;
  }[];
  proTips: string[];
}

function deriveFyFromAy(rawAy: string): { ay: string; fy: string } {
  const cleaned = rawAy.replace(/^AY\s*/i, '').replace(/^TY\s*/i, '').trim();
  if (cleaned === '2024-25') return { ay: '2024-25', fy: '2023-24' };
  if (cleaned === '2025-26') return { ay: '2025-26', fy: '2024-25' };
  if (cleaned === '2027-28') return { ay: '2027-28', fy: '2026-27' };
  return { ay: '2026-27', fy: '2025-26' };
}

export const DocumentKnowHowDrawer: React.FC<DocumentKnowHowDrawerProps> = ({
  country = 'IN',
  activeDoc,
  assessmentYear,
  onSelectDoc,
  onClose,
}) => {
  const [copiedEmail, setCopiedEmail] = useState<boolean>(false);
  const { ay, fy } = deriveFyFromAy(assessmentYear);

  const hrEmailTemplate = `Subject: Request for TRACES Form 16 (Part A & Part B) — F.Y. ${fy} (A.Y. ${ay}) — Emp ID: [Your Employee ID]

Hi Payroll / HR Team,

Hope you are doing well. Could you please share my digitally signed Form 16 (both TRACES Part A and Salary Annexure Part B) for Financial Year ${fy} (Assessment Year ${ay}) as issued under Section 203 of the Income-tax Act?

Details for verification:
• Full Name: [Your Name]
• Employee ID: [Your Employee ID]
• PAN: ABCDE1234F
• Financial Year(s) Requested: F.Y. ${fy}

Thank you very much for your help!

Warm regards,
[Your Name]`;

  const handleCopyHrEmail = () => {
    if (typeof navigator !== 'undefined' && navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(hrEmailTemplate).catch(() => {});
    }
    setCopiedEmail(true);
    setTimeout(() => setCopiedEmail(false), 3000);
  };

  const AU_TABS: DocGuideSpec[] = [
    {
      id: 'ato_prefill',
      shortTab: '1. ATO Pre-Fill & STP',
      title: `ATO Pre-Fill Report & STP Income Statement — FY ${assessmentYear}`,
      sourceBadge: 'my.gov.au -> Australian Taxation Office',
      passwordFormula: 'No Password (Secured inside myGov + myID)',
      passwordDetail: 'Wait until your employer marks your STP Income Statement as "Tax ready" in mid-to-late July.',
      steps: [
        {
          title: 'Sign in to myGov & open ATO Online',
          path: 'my.gov.au -> Australian Taxation Office -> Employment -> Income statements',
          detail: 'Verify gross salary, PAYG tax withheld, reportable fringe benefits, and employer Super Guarantee (12%).',
        },
        {
          title: 'Check ATO Pre-Fill Bank Interest, ASX Dividends & HELP',
          path: 'ATO -> Tax -> Lodgments -> Income tax -> Pre-fill Summary',
          detail: 'Confirm franked dividend cash, franking credits (Div 207), Private Health Insurance statement, and HELP debt.',
        },
      ],
      proTips: [
        'Lodging before STP shows "Tax ready" often causes pre-fill mismatches and an ATO amendment later.',
      ],
    },
    {
      id: 'ato_noa',
      shortTab: '2. ATO Notice of Assessment',
      title: `ATO Notice of Assessment (NOA) — FY ${assessmentYear}`,
      sourceBadge: 'myGov ATO Inbox · Instant PDF',
      passwordFormula: 'No PDF Password',
      passwordDetail: 'Your NOA shows your final Taxable Income, Medicare Levy / MLS, HELP repayment, and due date.',
      steps: [
        {
          title: 'Open ATO Communication / Inbox',
          path: 'my.gov.au -> ATO -> Communication -> History -> Notice of Assessment',
          detail: 'Download the NOA PDF and note the issue date — you have 2 years (individuals/SBEs) u/s 170 ITAA 1936 to amend.',
        },
      ],
      proTips: ['Always wait until your original NOA issues before lodging an online amendment in myGov!'],
    },
    {
      id: 'ato_bas',
      shortTab: '3. OSfB BAS & ABN',
      title: `Business Activity Statement (BAS) & PAYG Instalments — FY ${assessmentYear}`,
      sourceBadge: 'onlineservices.ato.gov.au/business (myID + RAM)',
      passwordFormula: 'No File Password (myID Authenticated)',
      passwordDetail: 'Export quarterly BAS G1/1A/1B (GST) and 5A (PAYG instalments) CSV/PDF for Sole Traders & Companies.',
      steps: [
        {
          title: 'Export Integrated Client Account & BAS History',
          path: 'Online Services for Business -> Lodgments -> Activity statements -> History',
          detail: 'Sum all 4 quarters of 5A PAYG instalments so you claim 100% of tax already prepaid.',
        },
      ],
      proTips: ['Small businesses < A$10M turnover can claim Instant Asset Write-Off for assets strictly < A$20,000!'],
    },
  ];

  const US_TABS: DocGuideSpec[] = [
    {
      id: 'irs_transcript',
      shortTab: '1. IRS Transcript (ID.me)',
      title: `IRS Wage & Income Transcript — Tax Year ${assessmentYear}`,
      sourceBadge: 'irs.gov/individuals/get-transcript (ID.me)',
      passwordFormula: 'No PDF Password (ID.me 2FA)',
      passwordDetail: 'Shows every W-2, 1099-NEC, 1099-INT, 1099-DIV, and 1099-B reported to the IRS under your SSN.',
      steps: [
        {
          title: 'Sign in to IRS Online Account via ID.me',
          path: 'irs.gov -> Sign in to your account -> Tax Records -> Get Transcript',
          detail: 'Download BOTH "Wage & Income Transcript" and "Account Transcript" (for estimated payments).',
        },
      ],
      proTips: ['Transcripts are the exact dataset the IRS Automated Underreporter uses to generate CP2000 notices!'],
    },
    {
      id: 'form_w2',
      shortTab: '2. Form W-2',
      title: `Employer Form W-2 Wage & Tax Statement — TY ${assessmentYear}`,
      sourceBadge: 'Employer Payroll (ADP / Gusto / Workday / Rippling)',
      passwordFormula: 'Employer-specific (if any)',
      passwordDetail: 'Box 1 = Taxable Wages (after Box 12 Code D 401(k)); Box 2 = Federal Withholding; Box 3/5 = SS & Medicare.',
      steps: [
        {
          title: 'Download W-2 from Payroll Portal',
          path: 'Payroll Portal -> Tax Documents -> Form W-2',
          detail: 'Verify Box 12 Code D (pre-tax 401(k)) and Code W (HSA) match your paystubs.',
        },
      ],
      proTips: ['Employers must furnish Form W-2 by January 31 each year.'],
    },
    {
      id: 'form_1099',
      shortTab: '3. 1099-NEC / INT / B',
      title: `Forms 1099-NEC, 1099-INT, 1099-DIV & 1099-B — TY ${assessmentYear}`,
      sourceBadge: 'Clients / Banks / Brokerages',
      passwordFormula: 'No Password (Brokerage CSV/PDF)',
      passwordDetail: 'Used for Schedule C self-employment income, interest/qualified dividends, and short/long-term capital gains.',
      steps: [
        {
          title: 'Collect Client 1099-NEC & Brokerage Consolidated 1099',
          path: 'Brokerage -> Tax Center -> Consolidated Form 1099 (1099-INT/DIV/B)',
          detail: 'Even if a client paid < $600 and did not issue a 1099-NEC, self-employment income >= $400 must be reported.',
        },
      ],
      proTips: ['Keep Schedule C expense receipts so an IRS CP2000 notice never taxes your gross 1099-NEC at 0% expenses!'],
    },
    {
      id: 'form_1120s',
      shortTab: '4. S-Corp 1120-S & K-1',
      title: `S-Corp Form 1120-S & Schedule K-1 — TY ${assessmentYear}`,
      sourceBadge: 'Corporate Accounting / CPA / TaxFiler',
      passwordFormula: 'No Password',
      passwordDetail: 'Due March 15 (Sept 15 with Form 7004). Box 1 ordinary income & Box 17 Code V QBI flow to personal Form 1040.',
      steps: [
        {
          title: 'Reconcile Reasonable Officer W-2 & K-1 Profit',
          path: 'Form 1120-S -> Schedule K-1 -> Form 1040 Schedule E & Form 8995',
          detail: 'Deduct Officer W-2, employer FICA (7.65%), 50% meals, and post-Jan 19 100% OBBBA Bonus Depreciation.',
        },
      ],
      proTips: ['Late Form 1120-S triggers $245+/month per-shareholder penalties even when $0 corporate tax is due!'],
    },
  ];

  const IN_TABS: DocGuideSpec[] = [
    {
      id: 'past_itr',
      shortTab: '1. Past Filed ITR',
      title: `Past Filed ITR JSON — A.Y. ${ay} (Self-Service on Portal)`,
      sourceBadge: 'eportal.incometax.gov.in · Instant Download',
      passwordFormula: 'No Password (Plaintext Official JSON)',
      passwordDetail:
        'Saves directly as <15-digit-Acknowledgement-No>.json (e.g. 659590000123456.json) and drops straight into TaxFiler.',
      steps: [
        {
          title: 'Log in to the Income Tax e-Filing Portal',
          path: 'eportal.incometax.gov.in → Login (User ID = 10-char PAN)',
          detail: 'Sign in with your PAN and portal password (or NetBanking SSO).',
        },
        {
          title: 'Open View Filed Returns Timeline',
          path: 'Top Menu: e-File → Income Tax Returns → View Filed Returns',
          detail: 'Displays every return you have ever filed, sorted newest Assessment Year first.',
        },
        {
          title: `Locate A.Y. ${ay} and Click "Download JSON"`,
          path: `A.Y. ${ay} Card → Click "Download JSON"`,
          detail:
            'Prefer "Download JSON" over "Download Form" PDF — the official JSON contains 100% exact Schedule S, OS, CG, VIA & TDS numbers!',
        },
      ],
      proTips: [
        'Filed a Revised Return u/s 139(5) or Updated Return u/s 139(8A)? Click "View More" on the Assessment Year card and grab the LATEST filed JSON!',
        'Supports ITR-1, ITR-2, ITR-3, and ITR-4 official portal JSON schemas natively.',
      ],
    },
    {
      id: 'ais',
      shortTab: '2. AIS / TIS (Insight)',
      title: `Annual Information Statement (AIS / TIS) — Pick F.Y. ${fy}`,
      sourceBadge: 'ais.insight.gov.in via Portal SSO',
      passwordFormula: 'lowercase pan + DDMMYYYY (e.g. abcde1234f15081995)',
      passwordDetail:
        'BOTH Option 1 (AIS - PDF) and Option 2 (AIS - JSON for AIS Utility) are encrypted by CBDT — enter lowercase PAN + DDMMYYYY in TaxFiler to unlock automatically!',
      steps: [
        {
          title: 'Launch AIS Compliance Portal via Single Sign-On',
          path: 'eportal.incometax.gov.in → Top Menu "AIS" → Click "Proceed"',
          detail: 'Opens ais.insight.gov.in in a new tab — no separate Insight login required.',
        },
        {
          title: `Select F.Y. ${fy} & Click the AIS Tile`,
          path: `AIS Tab → Select F.Y. ${fy} → Click "Annual Information Statement (AIS)"`,
          detail: `Remember: AIS uses Financial Year (F.Y. ${fy}), which corresponds to Assessment Year A.Y. ${ay}!`,
        },
        {
          title: 'Click "Download" & Pick Option 1 (PDF) or Option 2 (AIS Utility JSON)',
          path: 'Download Modal → Option 2: "AIS - JSON (for AIS Utility)" (Recommended) or Option 1: "AIS - PDF"',
          detail:
            'Why does AIS.json look like gibberish in Notepad/VS Code? Because CBDT AES-256 encrypts it! Drop it into TaxFiler with lowercase PAN + DDMMYYYY and we decrypt every TDS, FD, Dividend & Stock row natively.',
        },
      ],
      proTips: [
        'Skip Option 3 ("AIS Consolidated Feedback - PDF") — it only lists dispute history, not your income entries.',
        'AIS catches forgotten bank FD interest (SFT-016), dividends (SFT-015), mutual fund/stock sales (SFT-17/18), and RSU perquisites (Annexure II).',
      ],
    },
    {
      id: 'form26as',
      shortTab: '3. Form 26AS (TRACES)',
      title: `Form 26AS Annual Tax Credit Statement — Pick A.Y. ${ay}`,
      sourceBadge: 'TRACES via Portal SSO · No Separate TRACES Account Needed!',
      passwordFormula: 'DOB Only: DDMMYYYY (8 digits, e.g. 15081995)',
      passwordDetail:
        'TRACES PDFs use ONLY your 8-digit Date of Birth (no PAN!). Bonus: Even if you typed pan+DDMMYYYY in TaxFiler’s password box, we auto-extract DDMMYYYY and unlock 26AS seamlessly!',
      steps: [
        {
          title: 'Redirect from e-Filing Portal to TRACES (Zero Separate Registration)',
          path: 'eportal.incometax.gov.in → e-File → Income Tax Returns → View Form 26AS → Click "Confirm"',
          detail: 'You do NOT need a separate TRACES login or password — the portal logs you in via SSO automatically!',
        },
        {
          title: 'Accept TRACES Disclaimer & Open Tax Credit Statement',
          path: 'Tick usage checkbox → Click "Proceed" → Click "View Tax Credit (Form 26AS / Annual Tax Statement)"',
          detail: 'Located at the bottom link bar of the TRACES landing screen.',
        },
        {
          title: `Select Assessment Year = ${ay} & View As = "HTML" First!`,
          path: `Assessment Year: ${ay} → View As: HTML → Click "View / Download" → Click "Export as PDF"`,
          detail:
            'CRITICAL TRACES QUIRK: Do not pick PDF directly in the dropdown! First choose "View As: HTML", click "View / Download", and once the table renders, click "Export as PDF".',
        },
      ],
      proTips: [
        'Large Statement (> 1,500 entries)? When a year has >1,500 TDS/TCS rows, TRACES disables HTML/PDF and only enables "Text" (.txt) download — drop that .txt file directly into TaxFiler!',
        `Always double-check you picked Assessment Year ${ay} (1 year ahead of Financial Year ${fy}).`,
      ],
    },
    {
      id: 'form16',
      shortTab: '4. Employer Form 16 (Current & Past)',
      title: `Employer Form 16 (Part A & Part B) — F.Y. ${fy}`,
      sourceBadge: 'Employer / HR / Alumni Portal Only (Never on incometax.gov.in)',
      passwordFormula: 'Varies by Employer (Usually PAN+DOB or first 4 letters + DDMM)',
      passwordDetail:
        'Individuals CANNOT download Form 16 from incometax.gov.in or TRACES — only your employer (deductor) can generate it.',
      steps: [
        {
          title: 'Current Employer: Check HR / Payroll Self-Service Archive',
          path: 'Workday / Darwinbox / GreytHR / Keka / Zoho Payroll / ADP / SAP / Rippling → Tax / Form 16',
          detail:
            'Payroll portals store historical Form 16 PDFs across prior Financial Years. Download BOTH Part A (TRACES TDS certificate) and Part B (Salary, HRA & 80CCD(2) annexure).',
        },
        {
          title: 'Ex-Employer Step 1 & 2: Search May–June Emails & Company Alumni Portal',
          path: 'Gmail Search: subject:"Form 16" OR "TRACES" (May–July) · Or Ex-Employee / Alumni Separation Portal',
          detail:
            'Employers issue Form 16 every year around June 15. Most IT/tech firms also host ex-employee Form 16s & FnF slips on their Alumni portal for 3–8 years after exit.',
        },
        {
          title: 'Ex-Employer Step 3: Email HR / Payroll Desk (Statutory Duty u/s Section 203)',
          path: 'Use the 1-Click HR Email Template below with your Employee ID, PAN & F.Y.',
          detail:
            'Under Section 203 of the Income-tax Act, every employer who deducted salary TDS is legally obligated to furnish your Form 16.',
        },
      ],
      proTips: [
        'Ex-employer shut down or not replying? DO NOT WORRY — you are NOT blocked! Your Past Filed ITR JSON (Schedule S) + AIS (TDS-192 & Annexure II) + Form 26AS from incometax.gov.in already let TaxFiler complete your audit without Form 16!',
      ],
    },
    {
      id: 'broker_cg',
      shortTab: '5. Broker / RSU P&L',
      title: `Stock, Mutual Fund & Foreign RSU Statements — F.Y. ${fy}`,
      sourceBadge: 'Broker Console / CAMS-KFintech / US Brokerage',
      passwordFormula: 'PAN (uppercase/lowercase) for CAMS/KFintech PDFs; CSV/XLSX unencrypted',
      passwordDetail: 'Used to verify STCG (15%/20%), ₹1.25L tax-free LTCG (12.5%), and Schedule FA / Form 67.',
      steps: [
        {
          title: 'Indian Stocks & ETFs (Zerodha / Groww / Upstox / Angel One / ICICI Direct)',
          path: `Broker Console → Reports → Tax P&L → Select F.Y. ${fy} → Download CSV / PDF`,
          detail: 'Includes exact pre- vs post-23-July-2024 STCG/LTCG split and intraday/F&O turnover.',
        },
        {
          title: 'Mutual Funds Across All AMCs (CAMS / KFintech / MFCentral)',
          path: `mfcentral.com or camsonline.com → Statements → Capital Gain / Loss Statement → F.Y. ${fy}`,
          detail: 'Consolidates every mutual fund house linked to your PAN in one file.',
        },
        {
          title: 'Foreign Tech RSUs / ESPP (E*TRADE / Charles Schwab / Fidelity / Morgan Stanley)',
          path: 'Tax & Statements → Custom Date Range (Apr 1 – Mar 31 for Income; Jan 1 – Dec 31 for Schedule FA)',
          detail: 'Needed for ROR taxpayers to disclose peak balance in Schedule FA and claim US tax credit via Form 67.',
        },
      ],
      proTips: [
        'AIS (SFT-17 & SFT-18) already captures depository/RTA sales, while your broker Tax P&L ensures exact grandfathering & purchase cost accuracy.',
      ],
    },
    {
      id: 'intimation_143_1',
      shortTab: '6. 143(1) Intimation',
      title: `CPC Section 143(1) Intimation Order — A.Y. ${ay}`,
      sourceBadge: 'eportal.incometax.gov.in or Email from intimations@cpc.incometax.gov.in',
      passwordFormula: 'lowercase pan + DDMMYYYY (e.g. abcde1234f15081995)',
      passwordDetail: 'Side-by-side comparison of "As Provided by Taxpayer" vs "As Computed u/s 143(1)" by CPC Bengaluru.',
      steps: [
        {
          title: 'Download from View Filed Returns (or Search Email)',
          path: `e-File → Income Tax Returns → View Filed Returns → A.Y. ${ay} → Click "Download Intimation Order"`,
          detail: 'You can also search your email inbox for sender "intimations@cpc.incometax.gov.in".',
        },
        {
          title: 'Drop into TaxFiler Notice Decoder or Past Return Auditor',
          path: 'Enter lowercase PAN + DDMMYYYY so TaxFiler unlocks & decodes Page 2 Demand / Refund',
          detail: 'Green banner = Refund / Accepted; Amber/Red banner = Tax Demand or 26AS TDS mismatch.',
        },
      ],
      proTips: [
        'If CPC missed a valid TDS credit sitting in Form 26AS, file a 2-minute Section 154 "Tax Credit Mismatch" Rectification online!',
      ],
    },
  ];

  const DOC_TABS = country === 'AU' ? AU_TABS : country === 'US' ? US_TABS : IN_TABS;
  const current = DOC_TABS.find((d) => d.id === activeDoc) || DOC_TABS[0];

  const portalHref =
    country === 'AU'
      ? 'https://my.gov.au'
      : country === 'US'
      ? 'https://www.irs.gov/individuals/get-transcript'
      : 'https://eportal.incometax.gov.in';
  const portalLabel =
    country === 'AU' ? 'Open my.gov.au' : country === 'US' ? 'Open irs.gov' : 'Open eportal.incometax.gov.in';

  return (
    <div className="rounded-3xl border-2 border-emerald-500/50 dark:border-emerald-600/60 bg-white dark:bg-slate-900 p-5 sm:p-6 shadow-editorial-lg space-y-5">
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl bg-emerald-600 text-white flex items-center justify-center shrink-0">
            <BookOpen className="w-5 h-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base sm:text-lg font-bold text-slate-900 dark:text-white">
                How to Get Every Tax Document ({country} Guide)
              </h3>
              <span className="rounded-full bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300 px-2.5 py-0.5 text-[11px] font-mono font-semibold">
                {country === 'AU' ? `FY ${assessmentYear}` : country === 'US' ? `TY ${assessmentYear}` : `F.Y. ${fy} ↔ A.Y. ${ay}`}
              </span>
            </div>
            <p className="text-xs text-stone-500 dark:text-slate-400">
              {country === 'AU'
                ? 'Exact myGov ATO Online & Online Services for Business paths for STP, Pre-Fill, BAS & NOA.'
                : country === 'US'
                ? 'Exact IRS ID.me transcript, Form W-2, 1099-NEC/B, and Form 1120-S K-1 acquisition paths.'
                : 'Exact click paths, password formulas, TRACES SSO shortcut, and ex-employer Form 16 recovery playbook.'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close document guide"
          className="rounded-full border border-stone-200 dark:border-slate-700 p-1.5 text-stone-500 hover:text-slate-900 dark:hover:text-white cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {country === 'IN' && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          <div className="rounded-2xl border border-emerald-200 dark:border-emerald-800/70 bg-emerald-50/70 dark:bg-emerald-950/30 p-3.5 space-y-1">
            <div className="font-bold text-emerald-900 dark:text-emerald-300 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 shrink-0" />
              <span>Self-Service on incometax.gov.in</span>
            </div>
            <p className="text-stone-700 dark:text-slate-300 leading-relaxed">
              You download <strong>Past ITR JSON</strong>, <strong>AIS / TIS</strong>, <strong>Form 26AS</strong> (via SSO
              — <strong>no separate TRACES login!</strong>), and <strong>143(1)</strong> yourself.
            </p>
          </div>

          <div className="rounded-2xl border border-amber-200 dark:border-amber-800/70 bg-amber-50/70 dark:bg-amber-950/30 p-3.5 space-y-1">
            <div className="font-bold text-amber-900 dark:text-amber-300 flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>Form 16 = Employer Only</span>
            </div>
            <p className="text-stone-700 dark:text-slate-300 leading-relaxed">
              Individuals <strong>cannot</strong> download Form 16 from TRACES or the tax portal. Get it from HR/Alumni —
              or audit with Slots 1–3 if missing!
            </p>
          </div>

          <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/70 p-3.5 space-y-1">
            <div className="font-bold text-slate-900 dark:text-white flex items-center gap-1.5">
              <Sparkles className="w-4 h-4 text-emerald-600 shrink-0" />
              <span>Exact Year Dropdown Matcher</span>
            </div>
            <p className="text-stone-700 dark:text-slate-300 leading-relaxed">
              • Pick <strong className="font-mono text-emerald-700 dark:text-emerald-400">F.Y. {fy}</strong> in AIS & Form 16
              <br />• Pick <strong className="font-mono text-emerald-700 dark:text-emerald-400">A.Y. {ay}</strong> in Form
              26AS & Filed ITR
            </p>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-1.5 border-b border-stone-200 dark:border-slate-800 pb-3">
        {DOC_TABS.map((tab: DocGuideSpec) => {
          const active = tab.id === current.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => onSelectDoc(tab.id)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all cursor-pointer border ${
                active
                  ? 'border-slate-900 bg-slate-900 text-white dark:border-emerald-400 dark:bg-emerald-500 dark:text-slate-950 shadow-sm'
                  : 'border-stone-200 dark:border-slate-700 bg-[#FAF9F6] dark:bg-slate-800/80 text-stone-700 dark:text-slate-300 hover:border-emerald-500'
              }`}
            >
              {tab.shortTab}
            </button>
          );
        })}
      </div>

      <div className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <span className="text-[11px] font-mono uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
              {current.sourceBadge}
            </span>
            <h4 className="text-base sm:text-lg font-bold text-slate-900 dark:text-white mt-0.5">{current.title}</h4>
          </div>
          {current.id !== 'form16' && current.id !== 'broker_cg' && (
            <a
              href={portalHref}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 px-4 py-1.5 text-xs font-bold hover:opacity-90"
            >
              <span>{portalLabel}</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
          )}
        </div>

        <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/60 p-3.5 flex items-start gap-3">
          <KeyRound className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
          <div className="text-xs space-y-0.5">
            <div className="font-bold text-slate-900 dark:text-white">
              Unlock / Access Formula:{' '}
              <code className="font-mono text-emerald-700 dark:text-emerald-400">{current.passwordFormula}</code>
            </div>
            <p className="text-stone-600 dark:text-slate-400 leading-relaxed">{current.passwordDetail}</p>
          </div>
        </div>

        <div className="space-y-2.5">
          {current.steps.map((s, idx: number) => (
            <div
              key={idx}
              className="rounded-2xl border border-stone-200/90 dark:border-slate-800 bg-[#FAF9F6] dark:bg-slate-950/40 p-3.5 flex items-start gap-3.5"
            >
              <span className="w-6 h-6 rounded-lg bg-slate-900 dark:bg-emerald-500 text-white dark:text-slate-950 font-mono text-xs font-bold flex items-center justify-center shrink-0 mt-0.5">
                {idx + 1}
              </span>
              <div className="space-y-1 flex-1 min-w-0">
                <div className="text-xs sm:text-sm font-bold text-slate-900 dark:text-white">{s.title}</div>
                <div className="inline-block rounded-lg bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 px-2.5 py-1 text-[11px] font-mono text-emerald-700 dark:text-emerald-400">
                  {s.path}
                </div>
                <p className="text-xs text-stone-600 dark:text-slate-300 leading-relaxed">{s.detail}</p>
              </div>
            </div>
          ))}
        </div>

        {country === 'IN' && current.id === 'form16' && (
          <div className="rounded-2xl border border-emerald-300 dark:border-emerald-800/80 bg-emerald-50/60 dark:bg-emerald-950/30 p-4 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-bold text-emerald-900 dark:text-emerald-300">
                <Mail className="w-4 h-4 shrink-0" />
                <span>Left a Previous Job? 1-Click HR / Payroll Form 16 Request Email (Sec 203)</span>
              </div>
              <button
                type="button"
                onClick={handleCopyHrEmail}
                className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 hover:bg-emerald-700 text-white px-3.5 py-1.5 text-xs font-bold shadow-sm cursor-pointer"
              >
                {copiedEmail ? <CheckCircle2 className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedEmail ? 'Copied HR Email Template!' : 'Copy HR Request Email Template'}</span>
              </button>
            </div>
            <pre className="rounded-xl bg-white dark:bg-slate-900 border border-stone-200 dark:border-slate-800 p-3 text-[11px] font-mono text-slate-700 dark:text-slate-300 overflow-x-auto whitespace-pre-line">
              {hrEmailTemplate}
            </pre>
          </div>
        )}

        <div className="rounded-2xl border border-stone-200 dark:border-slate-800 bg-white dark:bg-slate-900/60 p-3.5 space-y-1.5">
          {current.proTips.map((tip: string, idx: number) => (
            <div key={idx} className="flex items-start gap-2 text-xs text-stone-700 dark:text-slate-300">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
              <span>{tip}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
