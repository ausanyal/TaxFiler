import type {
  AssistantAskResponse,
  AuditPayload,
  AuditResponse,
  CalculateResponse,
  DemoPersona,
  DocumentParseResponse,
  NoticeDecodeResponse,
  OptimizeResponse,
  PortalGuide,
  RegimeResult,
  ResidencyCheckPayload,
  ResidencyCheckResponse,
  SlabItem,
  TaxLawUpdate,
  TaxPayload,
  WhatIfSliders,
} from '../types/tax';
import { CII_TABLE } from './format';

export function createDefaultTaxPayload(
  country: 'IN' | 'US' = 'IN',
  assessment_year: TaxPayload['assessment_year'] = '2026-27'
): TaxPayload {
  return {
    country,
    assessment_year,
    taxpayer_profile: {
      name: 'Riya Sharma',
      pan: 'ABCPS4821K',
      age: 27,
      age_category: 'below_60',
      residential_status: 'ROR',
      employer_type: 'private',
      filing_status: 'single',
    },
    salary: {
      gross_salary: 1275000,
      basic_plus_da: 640000,
      hra_received: 256000,
      rent_paid: 240000,
      is_metro: true,
      professional_tax: 2400,
      employer_nps_80ccd2: 0,
      other_exempt_allowances: 0,
    },
    house_property: {
      type: 'self_occupied',
      gross_rent_received: 0,
      municipal_taxes_paid: 0,
      home_loan_interest: 0,
      pre_construction_interest_total: 0,
      renovation_loan_interest: 0,
    },
    business_profession: {
      sec_44ada_gross_receipts: 0,
      sec_44ada_declared_profit_pct: 50,
      sec_44ad_digital_turnover: 0,
      sec_44ad_cash_turnover: 0,
    },
    capital_gains: {
      stcg_111a_pre_jul23: 0,
      stcg_111a_post_jul23: 0,
      ltcg_112a_pre_jul23: 0,
      ltcg_112a_post_jul23: 0,
      property_sale_consideration: 0,
      property_purchase_cost: 0,
      property_purchase_fy: '2018-19',
      property_sale_post_jul23: true,
      debt_mf_gains: 0,
      vda_crypto_gains: 0,
      vda_crypto_losses: 0,
    },
    other_income: {
      savings_interest: 14000,
      fd_interest: 0,
      dividends: 0,
      family_pension: 0,
      other_taxable_income: 0,
      foreign_income_inr: 0,
      foreign_tax_paid_inr: 0,
    },
    deductions: {
      sec_80c: 95000,
      sec_80ccd_1b: 0,
      sec_80ccd_2: 0,
      sec_80d_self: 18000,
      sec_80d_parents: 0,
      parents_senior_citizen: false,
      sec_80e: 0,
      sec_80eeb: 0,
      sec_80ee_80eea: 0,
      sec_80g: 0,
      sec_80tta_ttb: 10000,
      us_itemized_deductions: 0,
    },
    taxes_paid: {
      tds_salary: 18500,
      tds_other: 0,
      tcs: 0,
      advance_tax: 0,
      self_assessment_tax: 0,
    },
  };
}

export const FALLBACK_PERSONAS: DemoPersona[] = [
  {
    id: 'riya',
    name: 'Riya Sharma',
    badge: 'Salaried Beginner · ITR-1',
    tagline: '₹12.75L CTC first-time filer — ₹0 tax in New Regime via Sec 87A rebate + ₹18,500 TDS refund!',
    country: 'IN',
    assessment_year: '2026-27',
    recommended_itr: 'ITR-1',
    mode: 'filing',
    life_situations: ['salary', 'interest', 'rent'],
    tax_input: {
      ...createDefaultTaxPayload('IN', '2026-27'),
      other_income: {
        savings_interest: 0,
        fd_interest: 0,
        dividends: 0,
        family_pension: 0,
        other_taxable_income: 0,
        foreign_income_inr: 0,
        foreign_tax_paid_inr: 0,
      },
      taxes_paid: {
        tds_salary: 18500,
        tds_other: 0,
        tcs: 0,
        advance_tax: 0,
        self_assessment_tax: 0,
      },
    },
  },
  {
    id: 'aarav',
    name: 'Aarav Mehta',
    badge: 'Tech RSUs & Capital Gains · ITR-2',
    tagline: '₹34L tech lead with US RSUs, equity STCG/LTCG, home loan & Employer NPS 80CCD(2).',
    country: 'IN',
    assessment_year: '2026-27',
    recommended_itr: 'ITR-2',
    mode: 'filing',
    life_situations: ['salary', 'stocks', 'foreign', 'homeloan', 'parents'],
    tax_input: {
      country: 'IN',
      assessment_year: '2026-27',
      taxpayer_profile: {
        name: 'Aarav Mehta',
        pan: 'AEXPM9023R',
        age: 33,
        age_category: 'below_60',
        residential_status: 'ROR',
        employer_type: 'private',
        filing_status: 'single',
      },
      salary: {
        gross_salary: 3400000,
        basic_plus_da: 1600000,
        hra_received: 640000,
        rent_paid: 0,
        is_metro: true,
        professional_tax: 2400,
        employer_nps_80ccd2: 192000,
        other_exempt_allowances: 0,
      },
      house_property: {
        type: 'self_occupied',
        gross_rent_received: 0,
        municipal_taxes_paid: 0,
        home_loan_interest: 200000,
      },
      business_profession: {
        sec_44ada_gross_receipts: 0,
        sec_44ada_declared_profit_pct: 50,
        sec_44ad_digital_turnover: 0,
        sec_44ad_cash_turnover: 0,
      },
      capital_gains: {
        stcg_111a_pre_jul23: 0,
        stcg_111a_post_jul23: 85000,
        ltcg_112a_pre_jul23: 0,
        ltcg_112a_post_jul23: 265000,
        property_sale_consideration: 0,
        property_purchase_cost: 0,
        property_purchase_fy: '2018-19',
        property_sale_post_jul23: true,
        debt_mf_gains: 0,
        vda_crypto_gains: 0,
        vda_crypto_losses: 0,
      },
      other_income: {
        savings_interest: 22000,
        fd_interest: 48000,
        dividends: 32000,
        family_pension: 0,
        other_taxable_income: 0,
        foreign_income_inr: 180000,
        foreign_tax_paid_inr: 43200,
      },
      deductions: {
        sec_80c: 150000,
        sec_80ccd_1b: 50000,
        sec_80ccd_2: 192000,
        sec_80d_self: 25000,
        sec_80d_parents: 50000,
        parents_senior_citizen: true,
        sec_80e: 0,
        sec_80g: 0,
        sec_80tta_ttb: 10000,
        us_itemized_deductions: 0,
      },
      taxes_paid: {
        tds_salary: 615000,
        tds_other: 8000,
        tcs: 12000,
        advance_tax: 40000,
        self_assessment_tax: 0,
      },
    },
  },
  {
    id: 'priya',
    name: 'Priya Nair',
    badge: 'Freelancer 44ADA · ITR-4',
    tagline: '₹24L UX design consultant — 50% presumptive profit u/s 44ADA drops taxable income to ₹12L (₹0 slab tax!).',
    country: 'IN',
    assessment_year: '2026-27',
    recommended_itr: 'ITR-4',
    mode: 'filing',
    life_situations: ['freelance', 'interest', 'stocks'],
    tax_input: {
      country: 'IN',
      assessment_year: '2026-27',
      taxpayer_profile: {
        name: 'Priya Nair',
        pan: 'BNKPN7741D',
        age: 29,
        age_category: 'below_60',
        residential_status: 'ROR',
        employer_type: 'private',
        filing_status: 'single',
      },
      salary: {
        gross_salary: 0,
        basic_plus_da: 0,
        hra_received: 0,
        rent_paid: 180000,
        is_metro: true,
        professional_tax: 0,
        employer_nps_80ccd2: 0,
        other_exempt_allowances: 0,
      },
      house_property: {
        type: 'self_occupied',
        gross_rent_received: 0,
        municipal_taxes_paid: 0,
        home_loan_interest: 0,
      },
      business_profession: {
        sec_44ada_gross_receipts: 2360000,
        sec_44ada_declared_profit_pct: 50,
        sec_44ad_digital_turnover: 0,
        sec_44ad_cash_turnover: 0,
      },
      capital_gains: {
        stcg_111a_pre_jul23: 0,
        stcg_111a_post_jul23: 0,
        ltcg_112a_pre_jul23: 0,
        ltcg_112a_post_jul23: 95000,
        property_sale_consideration: 0,
        property_purchase_cost: 0,
        property_purchase_fy: '2018-19',
        property_sale_post_jul23: true,
        debt_mf_gains: 0,
        vda_crypto_gains: 0,
        vda_crypto_losses: 0,
      },
      other_income: {
        savings_interest: 18000,
        fd_interest: 0,
        dividends: 0,
        family_pension: 0,
        other_taxable_income: 0,
        foreign_income_inr: 0,
        foreign_tax_paid_inr: 0,
      },
      deductions: {
        sec_80c: 150000,
        sec_80ccd_1b: 50000,
        sec_80ccd_2: 0,
        sec_80d_self: 22000,
        sec_80d_parents: 0,
        parents_senior_citizen: false,
        sec_80e: 0,
        sec_80g: 0,
        sec_80tta_ttb: 10000,
        us_itemized_deductions: 0,
      },
      taxes_paid: {
        tds_salary: 0,
        tds_other: 236000,
        tcs: 0,
        advance_tax: 0,
        self_assessment_tax: 0,
      },
    },
  },
  {
    id: 'rohan',
    name: 'Rohan Verma',
    badge: 'Audit Botched Past ITR · AY 2025-26',
    tagline: 'Filed wrong regime, missed ₹96k Employer NPS 80CCD(2) & Senior Parent 80D, omitted ₹42k FD interest in AIS!',
    country: 'IN',
    assessment_year: '2025-26',
    recommended_itr: 'ITR-1',
    mode: 'audit',
    life_situations: ['salary', 'interest', 'parents'],
    tax_input: {
      country: 'IN',
      assessment_year: '2025-26',
      taxpayer_profile: {
        name: 'Rohan Verma',
        pan: 'CLMPV3319H',
        age: 35,
        age_category: 'below_60',
        residential_status: 'ROR',
        employer_type: 'private',
        filing_status: 'single',
      },
      salary: {
        gross_salary: 1850000,
        basic_plus_da: 960000,
        hra_received: 384000,
        rent_paid: 360000,
        is_metro: true,
        professional_tax: 2400,
        employer_nps_80ccd2: 96000,
        other_exempt_allowances: 0,
      },
      house_property: {
        type: 'self_occupied',
        gross_rent_received: 0,
        municipal_taxes_paid: 0,
        home_loan_interest: 0,
      },
      business_profession: {
        sec_44ada_gross_receipts: 0,
        sec_44ada_declared_profit_pct: 50,
        sec_44ad_digital_turnover: 0,
        sec_44ad_cash_turnover: 0,
      },
      capital_gains: {
        stcg_111a_pre_jul23: 0,
        stcg_111a_post_jul23: 0,
        ltcg_112a_pre_jul23: 0,
        ltcg_112a_post_jul23: 0,
        property_sale_consideration: 0,
        property_purchase_cost: 0,
        property_purchase_fy: '2018-19',
        property_sale_post_jul23: true,
        debt_mf_gains: 0,
        vda_crypto_gains: 0,
        vda_crypto_losses: 0,
      },
      other_income: {
        savings_interest: 12000,
        fd_interest: 42000,
        dividends: 0,
        family_pension: 0,
        other_taxable_income: 0,
        foreign_income_inr: 0,
        foreign_tax_paid_inr: 0,
      },
      deductions: {
        sec_80c: 150000,
        sec_80ccd_1b: 50000,
        sec_80ccd_2: 96000,
        sec_80d_self: 25000,
        sec_80d_parents: 50000,
        parents_senior_citizen: true,
        sec_80e: 0,
        sec_80g: 0,
        sec_80tta_ttb: 10000,
        us_itemized_deductions: 0,
      },
      taxes_paid: {
        tds_salary: 245000,
        tds_other: 4200,
        tcs: 0,
        advance_tax: 0,
        self_assessment_tax: 0,
      },
    },
    audit_input: {
      country: 'IN',
      assessment_year: '2025-26',
      filing_date: '2025-07-24',
      filed_itr: {
        itr_form: 'ITR-1',
        regime_chosen: 'new',
        reported_gross_salary: 1850000,
        reported_other_income: 12000,
        reported_capital_gains: 0,
        claimed_deductions: {
          sec_80c: 0,
          sec_80d: 0,
          sec_80ccd_1b: 0,
          sec_80ccd_2: 0,
          sec_80tta: 0,
        },
        tax_paid_claimed: 245000,
        tax_liability_filed: 246168,
        refund_claimed: 0,
      },
      actual_truth_or_ais: {
        form16_gross_salary: 1850000,
        basic_plus_da: 960000,
        employer_nps_80ccd2_eligible: 96000,
        eligible_80c: 150000,
        eligible_80d_self: 25000,
        eligible_80d_senior_parents: 50000,
        ais_savings_interest: 12000,
        ais_fd_interest: 42000,
        ais_dividends: 0,
        ais_capital_gains: 0,
        form26as_total_tds: 249200,
      },
    },
  },
];

function computeProgressiveSlabs(
  income: number,
  brackets: { upTo: number; rate: number; label: string }[]
): { tax: number; breakdown: SlabItem[] } {
  let prev = 0;
  let total = 0;
  const breakdown: SlabItem[] = [];
  for (const b of brackets) {
    const slice = Math.max(0, Math.min(income, b.upTo) - prev);
    const tax = Math.round((slice * b.rate) / 100);
    breakdown.push({
      range: b.label,
      rate_pct: b.rate,
      taxable_amount: slice,
      tax,
    });
    total += tax;
    prev = b.upTo;
    if (income <= b.upTo) break;
  }
  return { tax: total, breakdown };
}

export function fallbackCalculateTaxes(payload: TaxPayload): CalculateResponse {
  if (payload.country === 'US') {
    const grossSalary = payload.salary.gross_salary || 0;
    const otherInc =
      (payload.other_income.savings_interest || 0) +
      (payload.other_income.fd_interest || 0) +
      (payload.other_income.dividends || 0) +
      (payload.other_income.other_taxable_income || 0);
    const stcg =
      (payload.capital_gains.stcg_111a_post_jul23 || 0) +
      (payload.capital_gains.stcg_111a_pre_jul23 || 0);
    const ltcg =
      (payload.capital_gains.ltcg_112a_post_jul23 || 0) +
      (payload.capital_gains.ltcg_112a_pre_jul23 || 0);
    const gti = grossSalary + otherInc + stcg + ltcg;
    const status = payload.taxpayer_profile.filing_status || 'single';
    const isMfj = status === 'mfj' || status === 'married_filing_jointly';
    const isHoh = status === 'hoh' || status === 'head_of_household';
    const stdDed = isMfj ? 30000 : isHoh ? 22500 : 15000;
    const itemizedDed = Math.max(
      payload.deductions.us_itemized_deductions || 0,
      (payload.house_property.home_loan_interest || 0) + (payload.deductions.sec_80g || 0)
    );

    const usBrackets = isMfj
        ? [
            { upTo: 23850, rate: 10, label: '$0 – $23,850' },
            { upTo: 96950, rate: 12, label: '$23,850 – $96,950' },
            { upTo: 206700, rate: 22, label: '$96,950 – $206,700' },
            { upTo: 394600, rate: 24, label: '$206,700 – $394,600' },
            { upTo: 501050, rate: 32, label: '$394,600 – $501,050' },
            { upTo: 751600, rate: 35, label: '$501,050 – $751,600' },
            { upTo: Infinity, rate: 37, label: 'Above $751,600' },
          ]
        : [
            { upTo: 11925, rate: 10, label: '$0 – $11,925' },
            { upTo: 48475, rate: 12, label: '$11,925 – $48,475' },
            { upTo: 103350, rate: 22, label: '$48,475 – $103,350' },
            { upTo: 197300, rate: 24, label: '$103,350 – $197,300' },
            { upTo: 250525, rate: 32, label: '$197,300 – $250,525' },
            { upTo: 626350, rate: 35, label: '$250,525 – $626,350' },
            { upTo: Infinity, rate: 37, label: 'Above $626,350' },
          ];

    const taxesPaid =
      (payload.taxes_paid.tds_salary || 0) +
      (payload.taxes_paid.tds_other || 0) +
      (payload.taxes_paid.advance_tax || 0);

    const buildUsRegime = (name: string, ded: number): RegimeResult => {
      const normalTaxable = Math.max(0, grossSalary + otherInc + stcg - ded);
      const { tax: slabTax, breakdown } = computeProgressiveSlabs(normalTaxable, usBrackets);
      const ltcgTax = Math.round(Math.max(0, ltcg) * 0.15);
      const totalTax = slabTax + ltcgTax;
      return {
        regime: name,
        gross_total_income: gti,
        exemptions_total: 0,
        standard_deduction: name === 'standard' ? ded : 0,
        chapter_via_deductions: name === 'itemized' ? ded : 0,
        normal_taxable_income: normalTaxable,
        special_rate_income: ltcg,
        total_taxable_income: normalTaxable + ltcg,
        slab_tax: slabTax,
        special_rate_tax: ltcgTax,
        rebate_87a: 0,
        marginal_relief: 0,
        tax_after_rebate: totalTax,
        surcharge: 0,
        surcharge_marginal_relief: 0,
        cess: 0,
        total_tax_liability: totalTax,
        interest_and_fees: { sec_234a: 0, sec_234b: 0, sec_234c: 0, sec_234f: 0, total: 0 },
        taxes_paid_total: taxesPaid,
        net_tax_payable: Math.max(0, totalTax - taxesPaid),
        refund_due: Math.max(0, taxesPaid - totalTax),
        effective_tax_rate_pct: gti > 0 ? Number(((totalTax / gti) * 100).toFixed(2)) : 0,
        slab_breakdown: breakdown,
      };
    };

    const stdRes = buildUsRegime('standard', stdDed);
    const itemRes = buildUsRegime('itemized', itemizedDed);
    const rec = stdRes.total_tax_liability <= itemRes.total_tax_liability ? 'standard' : 'itemized';
    const diff = Math.abs(stdRes.total_tax_liability - itemRes.total_tax_liability);

    return {
      country: 'US',
      assessment_year: payload.assessment_year,
      recommended_regime: rec,
      net_savings: diff,
      recommendation_summary: `US Federal Form 1040 Preview: ${rec === 'standard' ? 'Standard Deduction' : 'Schedule A Itemized'} saves $${diff.toLocaleString('en-US')}.`,
      itr_form: {
        recommended: 'Form 1040',
        title: 'U.S. Individual Income Tax Return (Federal Preview)',
        reasons: ['Covers W-2 wages, 1099 interest/dividends, and Schedule D capital gains'],
        disqualifiers_triggered: [],
      },
      new_regime: stdRes,
      old_regime: itemRes,
      line_item_explanations: [
        {
          id: 'std_ded',
          label: 'Standard vs Itemized Deduction',
          eli5: 'Most US filers take the flat Standard Deduction unless mortgage interest, SALT, and charity exceed it.',
          amount_new: stdDed,
          amount_old: itemizedDed,
        },
      ],
    };
  }

  // INDIA DETERMINISTIC CALCULATION
  const ay = payload.assessment_year || '2026-27';
  const grossSalary = payload.salary.gross_salary || 0;
  const basic = payload.salary.basic_plus_da || Math.round(grossSalary * 0.5);
  const hraReceived = payload.salary.hra_received || 0;
  const rentPaid = payload.salary.rent_paid || 0;
  const hraExemptOld =
    grossSalary > 0 && hraReceived > 0 && rentPaid > 0
      ? Math.max(
          0,
          Math.min(
            hraReceived,
            rentPaid - Math.round(basic * 0.1),
            Math.round(basic * (payload.salary.is_metro ? 0.5 : 0.4))
          )
        )
      : 0;
  const profTax = grossSalary > 0 ? Math.min(2500, payload.salary.professional_tax || 0) : 0;
  const otherExemptOld = payload.salary.other_exempt_allowances || 0;

  const stdDedNew = grossSalary > 0 ? (ay === '2024-25' ? Math.min(50000, grossSalary) : Math.min(75000, grossSalary)) : 0;
  const stdDedOld = grossSalary > 0 ? Math.min(50000, Math.max(0, grossSalary - hraExemptOld - otherExemptOld)) : 0;

  // House Property (supports pre-construction 1/5th = 20% + renovation ₹30k sub-cap u/s 24b)
  const preConstAnnual = Math.round((payload.house_property.pre_construction_interest_total || 0) * 0.2);
  const renoRaw = payload.house_property.renovation_loan_interest || 0;
  let hpNew = 0;
  let hpOld = 0;
  if (payload.house_property.type === 'let_out') {
    const nav = Math.max(
      0,
      (payload.house_property.gross_rent_received || 0) - (payload.house_property.municipal_taxes_paid || 0)
    );
    const totalLetOutInt = (payload.house_property.home_loan_interest || 0) + preConstAnnual + renoRaw;
    const netRent = Math.round(nav * 0.7) - totalLetOutInt;
    hpNew = Math.max(0, netRent); // Let-out interest reduces rental income in New Regime up to ₹0 loss!
    hpOld = Math.max(-200000, netRent);
  } else {
    hpNew = 0;
    const totalSelfInt =
      (payload.house_property.home_loan_interest || 0) + preConstAnnual + Math.min(30000, renoRaw);
    hpOld = -Math.min(200000, totalSelfInt);
  }

  // Presumptive Business
  const prof44ada = Math.round(
    ((payload.business_profession.sec_44ada_gross_receipts || 0) *
      Math.max(50, payload.business_profession.sec_44ada_declared_profit_pct || 50)) /
      100
  );
  const bus44ad =
    Math.round((payload.business_profession.sec_44ad_digital_turnover || 0) * 0.06) +
    Math.round((payload.business_profession.sec_44ad_cash_turnover || 0) * 0.08);
  const businessIncome = prof44ada + bus44ad;

  // Other Income
  const familyPension = payload.other_income.family_pension || 0;
  const famPensionDedNew = familyPension > 0 ? Math.min(25000, Math.round(familyPension / 3)) : 0;
  const famPensionDedOld = familyPension > 0 ? Math.min(15000, Math.round(familyPension / 3)) : 0;
  const otherNormal =
    (payload.other_income.savings_interest || 0) +
    (payload.other_income.fd_interest || 0) +
    (payload.other_income.dividends || 0) +
    (payload.other_income.other_taxable_income || 0) +
    (payload.other_income.foreign_income_inr || 0);
  const debtMfGains = payload.capital_gains.debt_mf_gains || 0;

  // Capital Gains (Special Rates)
  const stcgPre = Math.max(0, payload.capital_gains.stcg_111a_pre_jul23 || 0);
  const stcgPost = Math.max(0, payload.capital_gains.stcg_111a_post_jul23 || 0);
  const ltcgPre = Math.max(0, payload.capital_gains.ltcg_112a_pre_jul23 || 0);
  const ltcgPost = Math.max(0, payload.capital_gains.ltcg_112a_post_jul23 || 0);
  const totalLtcg112A = ltcgPre + ltcgPost;
  const ltcgExemption = ay === '2024-25' ? 100000 : 125000;
  let remExempt = ltcgExemption;
  const taxableLtcgPre = Math.max(0, ltcgPre - remExempt);
  remExempt = Math.max(0, remExempt - ltcgPre);
  const taxableLtcgPost = Math.max(0, ltcgPost - remExempt);

  // Property LTCG with grandfathering comparison
  let propGain = 0;
  let propSpecialTax = 0;
  if ((payload.capital_gains.property_sale_consideration || 0) > (payload.capital_gains.property_purchase_cost || 0)) {
    const sale = payload.capital_gains.property_sale_consideration;
    const cost = payload.capital_gains.property_purchase_cost;
    propGain = sale - cost;
    const taxUnindexed = Math.round(propGain * 0.125);
    const buyCii = CII_TABLE[payload.capital_gains.property_purchase_fy] || 280;
    const saleCii = CII_TABLE['2025-26'] || 376;
    const indexedCost = Math.round((cost * saleCii) / buyCii);
    const indexedGain = Math.max(0, sale - indexedCost);
    const taxIndexed = Math.round(indexedGain * 0.2);
    propSpecialTax = Math.min(taxUnindexed, taxIndexed);
  }

  const vdaGains = Math.max(0, payload.capital_gains.vda_crypto_gains || 0); // losses ignored per 115BBH!
  const specialRateIncome = stcgPre + stcgPost + totalLtcg112A + propGain + vdaGains;
  const specialRateTax =
    Math.round(stcgPre * 0.15) +
    Math.round(stcgPost * 0.2) +
    Math.round(taxableLtcgPre * 0.1) +
    Math.round(taxableLtcgPost * 0.125) +
    propSpecialTax +
    Math.round(vdaGains * 0.3);

  // Deductions
  const rawEmployerNps =
    Math.max(payload.salary.employer_nps_80ccd2 || 0, payload.deductions.sec_80ccd_2 || 0);
  const cap80ccd2New = Math.round(basic * 0.14);
  const cap80ccd2Old = Math.round(
    basic * (payload.taxpayer_profile.employer_type === 'private' ? 0.1 : 0.14)
  );
  const ded80ccd2New = Math.min(rawEmployerNps, cap80ccd2New);
  const ded80ccd2Old = Math.min(rawEmployerNps, cap80ccd2Old);

  const isSenior = payload.taxpayer_profile.age >= 60 || payload.taxpayer_profile.age_category !== 'below_60';
  const sec80c = Math.min(150000, payload.deductions.sec_80c || 0);
  const sec80ccd1b = Math.min(50000, payload.deductions.sec_80ccd_1b || 0);
  const sec80dSelf = Math.min(isSenior ? 50000 : 25000, payload.deductions.sec_80d_self || 0);
  const sec80dParents = Math.min(
    payload.deductions.parents_senior_citizen ? 50000 : 25000,
    payload.deductions.sec_80d_parents || 0
  );
  const sec80ttaCap = isSenior ? 50000 : 10000;
  const eligibleInterestForTta = isSenior
    ? (payload.other_income.savings_interest || 0) + (payload.other_income.fd_interest || 0)
    : payload.other_income.savings_interest || 0;
  const sec80tta = Math.min(
    sec80ttaCap,
    Math.max(payload.deductions.sec_80tta_ttb || 0, eligibleInterestForTta)
  );
  const sec80eeb = Math.min(150000, payload.deductions.sec_80eeb || 0);
  const sec80ee80eea = Math.min(150000, payload.deductions.sec_80ee_80eea || 0);
  const baseOldVia =
    sec80c +
    sec80ccd1b +
    ded80ccd2Old +
    sec80dSelf +
    sec80dParents +
    (payload.deductions.sec_80e || 0) +
    sec80eeb +
    sec80ee80eea +
    (payload.deductions.sec_80g || 0) +
    sec80tta;

  // Normal GTI & Taxable Income
  const normalGtiNew = Math.max(
    0,
    Math.max(0, grossSalary - stdDedNew) +
      hpNew +
      businessIncome +
      otherNormal +
      Math.max(0, familyPension - famPensionDedNew) +
      debtMfGains
  );
  const normalTaxableNew = Math.max(0, normalGtiNew - ded80ccd2New);

  const normalGtiOld = Math.max(
    0,
    Math.max(0, grossSalary - hraExemptOld - otherExemptOld - stdDedOld - profTax) +
      hpOld +
      businessIncome +
      otherNormal +
      Math.max(0, familyPension - famPensionDedOld) +
      debtMfGains
  );
  const hasSelfOccupiedLoan =
    payload.house_property.type === 'self_occupied' &&
    ((payload.house_property.home_loan_interest || 0) > 0 || preConstAnnual > 0 || renoRaw > 0);
  const atiBefore80gg = Math.max(0, normalGtiOld - baseOldVia);
  const autoSec80gg =
    rentPaid > 0 && hraReceived === 0 && !hasSelfOccupiedLoan
      ? Math.max(0, Math.min(60000, rentPaid - Math.round(atiBefore80gg * 0.1), Math.round(atiBefore80gg * 0.25)))
      : 0;
  const totalOldVia = baseOldVia + autoSec80gg;
  const normalTaxableOld = Math.max(0, normalGtiOld - totalOldVia);

  const rawGti =
    grossSalary +
    Math.max(0, hpNew) +
    businessIncome +
    otherNormal +
    familyPension +
    debtMfGains +
    specialRateIncome;

  // New Regime Slabs by AY
  const newSlabs =
    ay === '2026-27' || ay === '2027-28'
      ? [
          { upTo: 400000, rate: 0, label: '₹0 – ₹4,00,000' },
          { upTo: 800000, rate: 5, label: '₹4,00,001 – ₹8,00,000' },
          { upTo: 1200000, rate: 10, label: '₹8,00,001 – ₹12,00,000' },
          { upTo: 1600000, rate: 15, label: '₹12,00,001 – ₹16,00,000' },
          { upTo: 2000000, rate: 20, label: '₹16,00,001 – ₹20,00,000' },
          { upTo: 2400000, rate: 25, label: '₹20,00,001 – ₹24,00,000' },
          { upTo: Infinity, rate: 30, label: 'Above ₹24,00,000' },
        ]
      : ay === '2025-26'
      ? [
          { upTo: 300000, rate: 0, label: '₹0 – ₹3,00,000' },
          { upTo: 700000, rate: 5, label: '₹3,00,001 – ₹7,00,000' },
          { upTo: 1000000, rate: 10, label: '₹7,00,001 – ₹10,00,000' },
          { upTo: 1200000, rate: 15, label: '₹10,00,001 – ₹12,00,000' },
          { upTo: 1500000, rate: 20, label: '₹12,00,001 – ₹15,00,000' },
          { upTo: Infinity, rate: 30, label: 'Above ₹15,00,000' },
        ]
      : [
          { upTo: 300000, rate: 0, label: '₹0 – ₹3,00,000' },
          { upTo: 600000, rate: 5, label: '₹3,00,001 – ₹6,00,000' },
          { upTo: 900000, rate: 10, label: '₹6,00,001 – ₹9,00,000' },
          { upTo: 1200000, rate: 15, label: '₹9,00,001 – ₹12,00,000' },
          { upTo: 1500000, rate: 20, label: '₹12,00,001 – ₹15,00,000' },
          { upTo: Infinity, rate: 30, label: 'Above ₹15,00,000' },
        ];

  const oldBasicLimit =
    payload.taxpayer_profile.age >= 80 || payload.taxpayer_profile.age_category === 'super_senior_80_plus'
      ? 500000
      : isSenior
      ? 300000
      : 250000;

  const oldSlabs =
    oldBasicLimit === 500000
      ? [
          { upTo: 500000, rate: 0, label: '₹0 – ₹5,00,000' },
          { upTo: 1000000, rate: 20, label: '₹5,00,001 – ₹10,00,000' },
          { upTo: Infinity, rate: 30, label: 'Above ₹10,00,000' },
        ]
      : [
          { upTo: oldBasicLimit, rate: 0, label: `₹0 – ₹${oldBasicLimit.toLocaleString('en-IN')}` },
          { upTo: 500000, rate: 5, label: `₹${(oldBasicLimit + 1).toLocaleString('en-IN')} – ₹5,00,000` },
          { upTo: 1000000, rate: 20, label: '₹5,00,001 – ₹10,00,000' },
          { upTo: Infinity, rate: 30, label: 'Above ₹10,00,000' },
        ];

  const { tax: slabTaxNew, breakdown: breakdownNew } = computeProgressiveSlabs(normalTaxableNew, newSlabs);
  const { tax: slabTaxOld, breakdown: breakdownOld } = computeProgressiveSlabs(normalTaxableOld, oldSlabs);

  // Sec 87A + Marginal Relief (ONLY on slabTaxNew, NEVER on specialRateTax!)
  const newThreshold = ay === '2026-27' || ay === '2027-28' ? 1200000 : 700000;
  const newMaxRebate = ay === '2026-27' || ay === '2027-28' ? 60000 : 25000;
  let rebateNew = 0;
  let marginalReliefNew = 0;
  if (payload.taxpayer_profile.residential_status !== 'NRI') {
    if (normalTaxableNew <= newThreshold) {
      rebateNew = Math.min(slabTaxNew, newMaxRebate);
    } else {
      const excessOverLimit = normalTaxableNew - newThreshold;
      if (slabTaxNew > excessOverLimit) {
        marginalReliefNew = slabTaxNew - excessOverLimit;
      }
    }
  }

  let rebateOld = 0;
  if (payload.taxpayer_profile.residential_status !== 'NRI' && normalTaxableOld <= 500000) {
    rebateOld = Math.min(slabTaxOld, 12500);
  }

  const taxesPaidTotal =
    (payload.taxes_paid.tds_salary || 0) +
    (payload.taxes_paid.tds_other || 0) +
    (payload.taxes_paid.tcs || 0) +
    (payload.taxes_paid.advance_tax || 0) +
    (payload.taxes_paid.self_assessment_tax || 0) +
    Math.min(payload.other_income.foreign_tax_paid_inr || 0, Math.round((payload.other_income.foreign_income_inr || 0) * 0.3));

  const finalizeRegime = (
    regime: 'new' | 'old',
    stdDed: number,
    exemptions: number,
    viaDed: number,
    normalTaxable: number,
    slabTax: number,
    rebate: number,
    margRelief: number,
    slabBreakdown: SlabItem[]
  ): RegimeResult => {
    const normalAfterRebate = Math.max(0, slabTax - rebate - margRelief);
    const taxAfterRebate = normalAfterRebate + specialRateTax;
    const totalTaxable = normalTaxable + specialRateIncome;
    let surchargeRate = 0;
    if (totalTaxable > 50000000) surchargeRate = regime === 'new' ? 0.25 : 0.37;
    else if (totalTaxable > 20000000) surchargeRate = 0.25;
    else if (totalTaxable > 10000000) surchargeRate = 0.15;
    else if (totalTaxable > 5000000) surchargeRate = 0.1;

    const surcharge = Math.round(taxAfterRebate * surchargeRate);
    const cess = Math.round((taxAfterRebate + surcharge) * 0.04);
    const totalLiability = Math.round((taxAfterRebate + surcharge + cess) / 10) * 10;

    return {
      regime,
      gross_total_income: rawGti,
      exemptions_total: exemptions,
      standard_deduction: stdDed,
      chapter_via_deductions: viaDed,
      normal_taxable_income: normalTaxable,
      special_rate_income: specialRateIncome,
      total_taxable_income: totalTaxable,
      slab_tax: slabTax,
      special_rate_tax: specialRateTax,
      rebate_87a: rebate,
      marginal_relief: margRelief,
      tax_after_rebate: taxAfterRebate,
      surcharge,
      surcharge_marginal_relief: 0,
      cess,
      total_tax_liability: totalLiability,
      interest_and_fees: { sec_234a: 0, sec_234b: 0, sec_234c: 0, sec_234f: 0, total: 0 },
      taxes_paid_total: taxesPaidTotal,
      net_tax_payable: Math.max(0, totalLiability - taxesPaidTotal),
      refund_due: Math.max(0, taxesPaidTotal - totalLiability),
      effective_tax_rate_pct: rawGti > 0 ? Number(((totalLiability / rawGti) * 100).toFixed(2)) : 0,
      slab_breakdown: slabBreakdown,
    };
  };

  const newRes = finalizeRegime(
    'new',
    stdDedNew,
    famPensionDedNew,
    ded80ccd2New,
    normalTaxableNew,
    slabTaxNew,
    rebateNew,
    marginalReliefNew,
    breakdownNew
  );
  const oldRes = finalizeRegime(
    'old',
    stdDedOld,
    hraExemptOld + otherExemptOld + profTax + Math.abs(Math.min(0, hpOld)) + famPensionDedOld,
    totalOldVia,
    normalTaxableOld,
    slabTaxOld,
    rebateOld,
    0,
    breakdownOld
  );

  const rec = newRes.total_tax_liability <= oldRes.total_tax_liability ? 'new' : 'old';
  const netSavings = Math.abs(newRes.total_tax_liability - oldRes.total_tax_liability);

  // Auto-select ITR Form
  let itrRecommended = 'ITR-1';
  let itrTitle = 'ITR-1 (Sahaj) — Salaried, One House Property & Interest up to ₹50L';
  const reasons: string[] = [];
  const disqualifiers: string[] = [];

  if (businessIncome > 0 && specialRateIncome > 0) {
    itrRecommended = 'ITR-3';
    itrTitle = 'ITR-3 — Business/Profession with Capital Gains or Foreign Assets';
    reasons.push('Combines professional/business income with capital gains or special-rate schedules.');
    disqualifiers.push('ITR-1 & ITR-4 cannot report non-112A capital gains or VDA crypto.');
  } else if (businessIncome > 0) {
    itrRecommended = 'ITR-4';
    itrTitle = 'ITR-4 (Sugam) — Presumptive Freelance / Business (Sec 44ADA / 44AD)';
    reasons.push('Presumptive taxation u/s 44ADA / 44AD declared without audit books.');
    disqualifiers.push('ITR-1 does not support business or freelance receipts.');
  } else if (
    stcgPre + stcgPost > 0 ||
    totalLtcg112A > 125000 ||
    propGain > 0 ||
    vdaGains > 0 ||
    (payload.other_income.foreign_income_inr || 0) > 0 ||
    rawGti > 5000000 ||
    payload.taxpayer_profile.residential_status !== 'ROR'
  ) {
    itrRecommended = 'ITR-2';
    itrTitle = 'ITR-2 — Capital Gains, Crypto VDA, Foreign Assets (Schedule FA) or >₹50L Income';
    reasons.push('Includes capital gains, foreign RSU/dividend schedules, or income exceeding ₹50L.');
    disqualifiers.push('ITR-1 (Sahaj) is disqualified for STCG, VDA Crypto, Foreign Assets, or >₹50L income.');
  } else {
    reasons.push('Resident individual with salary/pension, single house property, and interest income within ₹50L.');
  }

  return {
    country: 'IN',
    assessment_year: ay,
    recommended_regime: rec,
    net_savings: netSavings,
    recommendation_summary:
      netSavings === 0
        ? 'Both Old and New Regime result in the exact same tax liability.'
        : `${rec === 'new' ? 'New Regime (u/s 115BAC)' : 'Old Regime'} saves you ₹${netSavings.toLocaleString('en-IN')} for AY ${ay}.`,
    itr_form: {
      recommended: itrRecommended,
      title: itrTitle,
      reasons,
      disqualifiers_triggered: disqualifiers,
    },
    new_regime: newRes,
    old_regime: oldRes,
    line_item_explanations: [
      {
        id: 'std_ded',
        label: 'Standard Deduction u/s 16(ia)',
        eli5: 'Flat deduction automatically subtracted from your salary — zero bills or proofs required!',
        amount_new: stdDedNew,
        amount_old: stdDedOld,
      },
      {
        id: 'nps_80ccd2',
        label: 'Employer NPS u/s 80CCD(2)',
        eli5: 'The golden deduction allowed in BOTH regimes — up to 14% of Basic+DA in the New Regime!',
        amount_new: ded80ccd2New,
        amount_old: ded80ccd2Old,
      },
      {
        id: 'rebate_87a',
        label: 'Sec 87A Tax Rebate & Marginal Relief',
        eli5: 'Wipes out 100% of normal slab tax up to ₹12L taxable income in AY 2026-27 (special-rate CG/Crypto excluded).',
        amount_new: rebateNew + marginalReliefNew,
        amount_old: rebateOld,
      },
    ],
  };
}

export function fallbackOptimizeTaxes(
  payload: TaxPayload,
  whatIf?: Partial<WhatIfSliders>
): OptimizeResponse {
  const baseCalc = fallbackCalculateTaxes(payload);
  const baselineBest = Math.min(baseCalc.new_regime.total_tax_liability, baseCalc.old_regime.total_tax_liability);

  const extra80c = whatIf?.extra_80c || 0;
  const extra80d = whatIf?.extra_80d || 0;
  const extraNps1b = whatIf?.extra_nps_80ccd1b || 0;
  const extraEmployerNps = whatIf?.employer_nps_80ccd2 || 0;
  const harvestLtcg = whatIf?.unrealized_ltcg_equity || 0;
  const harvestLoss = whatIf?.unrealized_stcg_loss || 0;

  const simPayload: TaxPayload = {
    ...payload,
    salary: {
      ...payload.salary,
      employer_nps_80ccd2: (payload.salary.employer_nps_80ccd2 || 0) + extraEmployerNps,
    },
    capital_gains: {
      ...payload.capital_gains,
      stcg_111a_post_jul23: Math.max(0, (payload.capital_gains.stcg_111a_post_jul23 || 0) - harvestLoss),
    },
    deductions: {
      ...payload.deductions,
      sec_80c: Math.min(150000, (payload.deductions.sec_80c || 0) + extra80c),
      sec_80d_self: Math.min(50000, (payload.deductions.sec_80d_self || 0) + extra80d),
      sec_80ccd_1b: Math.min(50000, (payload.deductions.sec_80ccd_1b || 0) + extraNps1b),
    },
  };
  const simCalc = fallbackCalculateTaxes(simPayload);
  const bestScenario = Math.min(simCalc.new_regime.total_tax_liability, simCalc.old_regime.total_tax_liability);

  const basic = payload.salary.basic_plus_da || Math.round((payload.salary.gross_salary || 0) * 0.5);
  const max80ccd2 = Math.round(basic * 0.14);
  const unused80ccd2 = Math.max(0, max80ccd2 - (payload.salary.employer_nps_80ccd2 || 0));
  const npsTaxSaved = Math.round(unused80ccd2 * 0.312);

  const usedLtcg = (payload.capital_gains.ltcg_112a_pre_jul23 || 0) + (payload.capital_gains.ltcg_112a_post_jul23 || 0);
  const headroom = Math.max(0, 125000 - usedLtcg);
  const effectiveHarvest = Math.min(headroom, harvestLtcg > 0 ? harvestLtcg : headroom);
  const ltcgHarvestTaxSaved = Math.round(effectiveHarvest * 0.125 * 1.04);
  const lossOffsetSaved = Math.round(
    Math.min(harvestLoss, payload.capital_gains.stcg_111a_post_jul23 || harvestLoss) * 0.2 * 1.04
  );

  const recs: OptimizeResponse['recommendations'] = [];
  if (unused80ccd2 > 0 && payload.salary.gross_salary > 1275000) {
    recs.push({
      id: 'nps_80ccd2',
      title: 'Activate Corporate NPS u/s 80CCD(2) via HR',
      section: 'Section 80CCD(2)',
      regime_applicable: 'Both New & Old Regime',
      additional_investment_needed: unused80ccd2,
      annual_tax_saved: npsTaxSaved,
      priority: 'high',
      plain_english:
        'Restructure up to 14% of Basic + DA into Employer NPS. Unlike 80C, this works inside the New Regime too!',
      action_steps: [
        'Open a Tier-I PRAN account on eNPS if you do not have one.',
        'Ask Payroll/HR to route up to 14% of Basic salary into Corporate NPS u/s 80CCD(2).',
        'Verify reflection in Form 16 Part B before filing.',
      ],
    });
  }
  if (headroom > 0) {
    recs.push({
      id: 'ltcg_harvest',
      title: 'Harvest ₹1.25L Tax-Free Equity LTCG Before March 31',
      section: 'Section 112A',
      regime_applicable: 'Both Regimes',
      additional_investment_needed: 0,
      annual_tax_saved: ltcgHarvestTaxSaved,
      priority: 'high',
      plain_english: `You still have ₹${headroom.toLocaleString('en-IN')} of unused annual tax-free LTCG quota. Selling and repurchasing resets your cost basis legally!`,
      action_steps: [
        'Check holdings held >12 months with unrealized gains in your broker console.',
        `Sell units realizing up to ₹${headroom.toLocaleString('en-IN')} gain before March 31 and buy back next trading day.`,
      ],
    });
  }
  if ((payload.deductions.sec_80d_parents || 0) < 50000) {
    recs.push({
      id: 'parents_80d',
      title: 'Claim Parents Health Insurance / Medical Spend u/s 80D',
      section: 'Section 80D',
      regime_applicable: 'Old Regime',
      additional_investment_needed: 50000 - (payload.deductions.sec_80d_parents || 0),
      annual_tax_saved: 15600,
      priority: 'medium',
      plain_english:
        'Even if senior citizen parents (60+) have no insurance policy, preventive checkups + cashless/digital medical bills qualify up to ₹50,000 in Old Regime.',
      action_steps: [
        'Pay parents health insurance or medical bills via UPI/Bank/Card (never cash, except preventive checkup up to ₹5,000).',
      ],
    });
  }

  const maxPotential = recs.reduce((acc, r) => acc + r.annual_tax_saved, 0);

  return {
    baseline_best_tax: baselineBest,
    optimized_best_tax: Math.max(0, baselineBest - Math.min(baselineBest, npsTaxSaved)),
    max_potential_savings: maxPotential,
    breakeven_deductions_for_old_regime: 425000,
    recommendations: recs,
    what_if_result: {
      scenario_tax_new: simCalc.new_regime.total_tax_liability,
      scenario_tax_old: simCalc.old_regime.total_tax_liability,
      best_scenario_tax: bestScenario,
      delta_saved: Math.max(0, baselineBest - bestScenario) + lossOffsetSaved,
    },
    capital_gains_harvesting: {
      ltcg_exemption_limit: 125000,
      ltcg_used: usedLtcg,
      remaining_tax_free_ltcg_headroom: headroom,
      tax_saved_by_harvesting_ltcg: ltcgHarvestTaxSaved,
      loss_harvesting_offset_tax_saved: lossOffsetSaved,
      explanation:
        'Under Section 112A, the first ₹1,25,000 of long-term equity & equity mutual fund gains every financial year is 0% tax. Unused quota cannot carry forward to next year!',
    },
  };
}

export function fallbackAuditPastReturn(payload: AuditPayload): AuditResponse {
  const truth = payload.actual_truth_or_ais;
  const filed = payload.filed_itr;

  const optimalPayload: TaxPayload = {
    ...createDefaultTaxPayload('IN', (payload.assessment_year as TaxPayload['assessment_year']) || '2025-26'),
    salary: {
      gross_salary: truth.form16_gross_salary,
      basic_plus_da: truth.basic_plus_da,
      hra_received: Math.round(truth.basic_plus_da * 0.4),
      rent_paid: Math.round(truth.basic_plus_da * 0.375),
      is_metro: true,
      professional_tax: 2400,
      employer_nps_80ccd2: truth.employer_nps_80ccd2_eligible,
      other_exempt_allowances: 0,
    },
    other_income: {
      savings_interest: truth.ais_savings_interest,
      fd_interest: truth.ais_fd_interest,
      dividends: truth.ais_dividends,
      family_pension: 0,
      other_taxable_income: 0,
      foreign_income_inr: 0,
      foreign_tax_paid_inr: 0,
    },
    capital_gains: {
      ...createDefaultTaxPayload().capital_gains,
      ltcg_112a_post_jul23: truth.ais_capital_gains,
    },
    deductions: {
      sec_80c: truth.eligible_80c,
      sec_80ccd_1b: 50000,
      sec_80ccd_2: truth.employer_nps_80ccd2_eligible,
      sec_80d_self: truth.eligible_80d_self,
      sec_80d_parents: truth.eligible_80d_senior_parents,
      parents_senior_citizen: truth.eligible_80d_senior_parents > 25000,
      sec_80e: 0,
      sec_80g: 0,
      sec_80tta_ttb: Math.min(10000, truth.ais_savings_interest),
      us_itemized_deductions: 0,
    },
    taxes_paid: {
      tds_salary: truth.form26as_total_tds,
      tds_other: 0,
      tcs: 0,
      advance_tax: 0,
      self_assessment_tax: 0,
    },
  };

  const recalc = fallbackCalculateTaxes(optimalPayload);
  const bestTax = Math.min(recalc.new_regime.total_tax_liability, recalc.old_regime.total_tax_liability);
  const bestRegime = recalc.recommended_regime;

  const actualOtherIncome = truth.ais_savings_interest + truth.ais_fd_interest + truth.ais_dividends;
  const omittedIncome = Math.max(0, actualOtherIncome - (filed.reported_other_income || 0));
  const unclaimedTds = Math.max(0, truth.form26as_total_tds - (filed.tax_paid_claimed || 0));
  const netOverpaid = Math.max(0, truth.form26as_total_tds - bestTax);

  const discrepancies: AuditResponse['discrepancies'] = [];
  if (omittedIncome > 0) {
    discrepancies.push({
      id: 'ais_fd_omission',
      category: 'AIS Income Mismatch',
      severity: 'high',
      item: 'Bank FD Interest Reported in AIS (SFT-005) Omitted in ITR',
      filed_amount: filed.reported_other_income,
      ais_or_26as_amount: actualOtherIncome,
      difference: omittedIncome,
      tax_impact_inr: Math.round(omittedIncome * 0.312),
      explanation:
        'Banks report accrued FD interest directly to AIS even when not withdrawn. Omitting it triggers automated CPC 143(1)(a) mismatch intimation!',
    });
  }
  if (truth.employer_nps_80ccd2_eligible > (filed.claimed_deductions?.sec_80ccd_2 || 0)) {
    const diff = truth.employer_nps_80ccd2_eligible - (filed.claimed_deductions?.sec_80ccd_2 || 0);
    discrepancies.push({
      id: 'missed_80ccd2',
      category: 'Missed Deduction',
      severity: 'high',
      item: 'Employer NPS u/s 80CCD(2) Unclaimed (Allowed in BOTH Regimes!)',
      filed_amount: filed.claimed_deductions?.sec_80ccd_2 || 0,
      ais_or_26as_amount: truth.employer_nps_80ccd2_eligible,
      difference: diff,
      tax_impact_inr: -Math.round(diff * 0.208),
      explanation:
        'Section 80CCD(2) employer NPS contribution is deductible even under the New Regime, directly lowering taxable salary.',
    });
  }
  if (bestRegime !== filed.regime_chosen) {
    discrepancies.push({
      id: 'wrong_regime',
      category: 'Suboptimal Regime Selection',
      severity: 'medium',
      item: `Filed under ${filed.regime_chosen.toUpperCase()} Regime instead of optimal ${bestRegime.toUpperCase()} Regime`,
      filed_amount: filed.tax_liability_filed,
      ais_or_26as_amount: bestTax,
      difference: Math.abs(filed.tax_liability_filed - bestTax),
      tax_impact_inr: -(filed.tax_liability_filed - bestTax),
      explanation:
        'With HRA, 80C, Senior Citizen Parent 80D (₹50k), and Employer NPS, switching regimes before the Revised Return deadline unlocks a substantial refund.',
    });
  }
  if (unclaimedTds > 0) {
    discrepancies.push({
      id: 'unclaimed_tds',
      category: 'Unclaimed TDS Credit',
      severity: 'medium',
      item: 'Bank 194A TDS in Form 26AS Not Claimed in Schedule TDS2',
      filed_amount: filed.tax_paid_claimed,
      ais_or_26as_amount: truth.form26as_total_tds,
      difference: unclaimedTds,
      tax_impact_inr: -unclaimedTds,
      explanation:
        'Your bank deducted 10% TDS on FD interest (visible in Form 26AS), which gives direct ₹-for-₹ credit against tax liability.',
    });
  }

  const score = Math.max(32, 100 - discrepancies.length * 16);

  return {
    assessment_year: payload.assessment_year,
    health_score: score,
    status: discrepancies.length >= 2 ? 'action_required' : discrepancies.length === 1 ? 'needs_review' : 'healthy',
    notice_risk: omittedIncome > 10000 ? 'high' : discrepancies.length > 0 ? 'medium' : 'low',
    summary:
      discrepancies.length > 0
        ? `Found ${discrepancies.length} critical discrepancies across AIS, Form 26AS, and regime math — fixing them recovers ₹${netOverpaid.toLocaleString('en-IN')} net refund while eliminating AIS notice risk!`
        : 'Your filed ITR reconciles cleanly with Form 16, AIS, and Form 26AS.',
    financial_impact: {
      tax_as_filed: filed.tax_liability_filed,
      correct_optimal_tax: bestTax,
      optimal_regime: bestRegime,
      net_overpaid_or_refundable: netOverpaid,
      additional_tax_due: Math.max(0, bestTax - truth.form26as_total_tds),
      unclaimed_tds: unclaimedTds,
      underreported_income_total: omittedIncome,
    },
    discrepancies,
    reconciliation_matrix: [
      {
        head: 'Gross Salary (Sec 17)',
        filed: filed.reported_gross_salary,
        form16: truth.form16_gross_salary,
        ais: truth.form16_gross_salary,
        form26as: truth.form16_gross_salary,
        status: filed.reported_gross_salary === truth.form16_gross_salary ? 'match' : 'mismatch',
      },
      {
        head: 'Savings + FD Interest (Other Sources)',
        filed: filed.reported_other_income,
        form16: null,
        ais: actualOtherIncome,
        form26as: truth.ais_fd_interest,
        status: omittedIncome > 0 ? 'omitted' : 'match',
      },
      {
        head: 'Employer NPS u/s 80CCD(2)',
        filed: filed.claimed_deductions?.sec_80ccd_2 || 0,
        form16: truth.employer_nps_80ccd2_eligible,
        ais: null,
        form26as: null,
        status:
          truth.employer_nps_80ccd2_eligible > (filed.claimed_deductions?.sec_80ccd_2 || 0) ? 'unclaimed' : 'match',
      },
      {
        head: 'Total TDS Credit (Salary + 194A)',
        filed: filed.tax_paid_claimed,
        form16: filed.tax_paid_claimed,
        ais: truth.form26as_total_tds,
        form26as: truth.form26as_total_tds,
        status: unclaimedTds > 0 ? 'unclaimed' : 'match',
      },
    ],
    remediation: {
      recommended_section: omittedIncome > 0 && netOverpaid === 0 ? '139(8A)' : '139(5)',
      form_type: 'Revised Return u/s 139(5) (or ITR-U u/s 139(8A) if past Dec 31)',
      deadline: '31 December of the relevant Assessment Year for 139(5) Revised Return (48 months for ITR-U)',
      additional_tax_pct: 0,
      can_claim_refund: true,
      steps: [
        'Log in to eportal.incometax.gov.in -> e-File -> Income Tax Returns -> File Income Tax Return.',
        'Select Assessment Year and Filing Type = "139(5) - Revised Return" (quote original 15-digit Ack Number & filing date).',
        'Include full ₹42,000 AIS FD interest under Schedule OS AND claim ₹4,200 Bank TDS from Form 26AS in Schedule TDS2.',
        'Claim Employer NPS u/s 80CCD(2) + eligible Chapter VI-A deductions in optimal regime and e-Verify via Aadhaar OTP.',
      ],
    },
  };
}

export const FALLBACK_PORTAL_GUIDES: PortalGuide[] = [
  {
    id: 'ais_tis',
    title: 'Annual Information Statement (AIS) & TIS',
    category: 'Must-Have Before Filing',
    estimated_minutes: 2,
    what_it_is:
      'Every rupee reported to the govt by your employer, banks (FD/Savings interest), mutual fund RTAs, stock brokers, and foreign remittance dealers.',
    why_needed:
      '90% of automated Income Tax Notices happen because filers forget a forgotten bank FD or dividend sitting inside AIS!',
    file_formats: ['AIS - JSON (for AIS Utility · AES-256 Encrypted)', 'AIS - PDF (Password Protected)'],
    password_hint: 'Both AIS PDF & AIS JSON unlock with: lowercase PAN + Date of Birth DDMMYYYY (e.g., abcde1234f15081995)',
    steps: [
      {
        step: 1,
        action: 'Log in with PAN / Aadhaar',
        portal_path: 'eportal.incometax.gov.in → Login',
        tip: 'Your User ID is your 10-character PAN in uppercase.',
      },
      {
        step: 2,
        action: 'Open Compliance Portal (ais.insight.gov.in)',
        portal_path: 'Top Menu → AIS → Click "Proceed"',
        tip: 'Redirects securely to the official Compliance Portal (ais.insight.gov.in).',
      },
      {
        step: 3,
        action: 'Select F.Y. 2025-26 → Click AIS Tile → Download PDF or AIS Utility JSON',
        portal_path: 'AIS Tab → F.Y. 2025-26 → Annual Information Statement (AIS) → Download',
        tip: 'Option 1 (AIS - PDF) and Option 2 (AIS - JSON for AIS Utility) are BOTH encrypted by CBDT — enter lowercase PAN + DDMMYYYY in TaxFiler and we decrypt & scan either file automatically! (Skip Option 3 ACF PDF.)',
      },
    ],
  },
  {
    id: 'form_26as',
    title: 'Form 26AS (Annual Tax Credit Statement via TRACES SSO)',
    category: 'Must-Have Before Filing',
    estimated_minutes: 2,
    what_it_is:
      'Official TRACES passbook of every TDS, TCS, Advance Tax, and Self-Assessment Tax credited against your PAN — accessed directly via SSO from incometax.gov.in (NO separate TRACES login needed!).',
    why_needed: 'Confirms your employer/bank/client actually deposited the TDS they deducted from your pay.',
    file_formats: ['PDF (View As HTML → Export as PDF)', 'Text (.txt if >1,500 entries)'],
    password_hint: 'Date of Birth ONLY in DDMMYYYY format (e.g. 15081995 — TaxFiler also auto-extracts DDMMYYYY from pan+DOB!)',
    steps: [
      {
        step: 1,
        action: 'Redirect via SSO (No Separate TRACES Account Required)',
        portal_path: 'eportal.incometax.gov.in → e-File → Income Tax Returns → View Form 26AS → Click "Confirm"',
        tip: 'Tick the usage checkbox on TRACES, click "Proceed", then click "View Tax Credit (Form 26AS / Annual Tax Statement)".',
      },
      {
        step: 2,
        action: 'Select Assessment Year → View As HTML → Export as PDF',
        portal_path: 'Assessment Year (1 yr ahead of FY) → View As: HTML → View / Download → Click "Export as PDF"',
        tip: 'PDF password is 8-digit DDMMYYYY! If your statement has >1,500 rows, TRACES only allows a Text (.txt) download — which TaxFiler parses directly!',
      },
    ],
  },
  {
    id: 'form_16',
    title: 'Employer Form 16 (Part A & Part B — Current & Ex-Employers)',
    category: 'Salaried Employees',
    estimated_minutes: 2,
    what_it_is:
      'Your employer’s salary TDS certificate (Part A) & breakup annexure (Part B). Note: Individuals CANNOT download Form 16 from incometax.gov.in or TRACES — only employers issue it.',
    why_needed: 'Gives exact Section 17(1) Gross Salary, HRA exemption, Standard Deduction, and 80CCD(2) Employer NPS.',
    file_formats: ['PDF (Part A + Part B)'],
    password_hint: 'Varies by employer (often PAN+DOB or first 4 letters of name + DDMM)',
    steps: [
      {
        step: 1,
        action: 'Current Employer: Download from HR / Payroll Portal',
        portal_path: 'Workday / Darwinbox / GreytHR / Keka / Zoho / ADP / SAP → Tax / Form 16 Archive',
        tip: 'Ensure your download includes BOTH Part A (TRACES logo) and Part B (Salary & 80CCD(2) breakup).',
      },
      {
        step: 2,
        action: 'Former Employer (Past Years): 3-Step Recovery Playbook',
        portal_path: '1. Search May–June emails ("Form 16") → 2. Check Alumni Portal → 3. Email HR/Payroll u/s Sec 203',
        tip: 'Ex-employer unresponsive? You are NOT blocked — Past ITR JSON + AIS + Form 26AS from incometax.gov.in let TaxFiler complete your audit without Form 16!',
      },
    ],
  },
  {
    id: 'past_itr',
    title: 'Past Filed ITR JSON & 143(1) Intimation Order',
    category: 'Audit Past Taxes',
    estimated_minutes: 2,
    what_it_is: 'Your exact previously filed return (<15-digit-ack>.json) and CPC Bengaluru’s processing order u/s 143(1).',
    why_needed: 'Lets TaxFiler audit your past filing against AIS/26AS to uncover missed refunds or hidden tax demands.',
    file_formats: ['JSON (No password · e.g. 659590000123456.json)', '143(1) PDF (pan + DDMMYYYY)'],
    password_hint: 'Past ITR JSON has NO password; 143(1) PDF password: lowercase pan + DDMMYYYY',
    steps: [
      {
        step: 1,
        action: 'Open View Filed Returns',
        portal_path: 'e-File → Income Tax Returns → View Filed Returns',
        tip: 'Click "View More" if you filed a Revised (139(5)) or Updated (139(8A)) return to get the latest JSON.',
      },
      {
        step: 2,
        action: 'Download JSON & Intimation Order',
        portal_path: 'Click "Download JSON" + "Download Intimation Order" on the AY card',
        tip: 'Drop both files straight into TaxFiler’s "Audit Past Taxes" tab!',
      },
    ],
  },
  {
    id: 'upload_itr_json',
    title: 'How to Upload TaxFiler JSON & e-Verify in 90 Seconds',
    category: 'Final Filing Step',
    estimated_minutes: 2,
    what_it_is: 'Upload your ready-made TaxFiler ITR JSON directly to the official govt portal with zero manual typing.',
    why_needed: 'Completes your legal filing and triggers fast direct-to-bank refund processing.',
    file_formats: ['TaxFiler .json export'],
    password_hint: 'Keep Aadhaar-linked mobile nearby for 6-digit OTP',
    steps: [
      {
        step: 1,
        action: 'Choose Offline Mode Upload on Portal',
        portal_path: 'e-File → Income Tax Returns → File Income Tax Return → AY 2026-27 → Mode: Offline',
        tip: 'Pick Offline mode — that is the official mode for uploading pre-filled JSON returns!',
      },
      {
        step: 2,
        action: 'Attach TaxFiler JSON & Run Portal Validation',
        portal_path: 'Select ITR Form → Attach File → Proceed to Verification',
        tip: 'Ensure your bank account has "Validated & EVC Enabled" green tick for refund credit.',
      },
      {
        step: 3,
        action: 'e-Verify Instantly via Aadhaar OTP',
        portal_path: 'e-Verify Now → OTP on mobile registered with Aadhaar → Submit',
        tip: 'CRITICAL: An unverified return becomes invalid after 30 days! Download ITR-V receipt once verified.',
      },
    ],
  },
];

export function fallbackDecodeNotice(noticeText: string): NoticeDecodeResponse {
  const lower = noticeText.toLowerCase();
  if (lower.includes('139(9)') || lower.includes('defective')) {
    return {
      detected_section: 'Section 139(9)',
      notice_title: 'Defective Return Notice u/s 139(9)',
      severity: 'high',
      urgency_deadline: 'Within 15 days of receipt (extendable on portal)',
      demand_amount_detected: 0,
      refund_amount_detected: 0,
      is_demand_likely_valid: 'Technical defect — no penalty if corrected within 15 days',
      plain_english_why:
        'You claimed TDS credit in your ITR, or reported AIS receipts under the wrong ITR form (e.g. ITR-1 instead of ITR-2/ITR-4), leaving income vs TDS unmatched.',
      what_to_check: [
        'Compare gross receipts in Form 26AS / AIS against gross income reported in your ITR.',
        'Check if broker STCG/LTCG or 194J professional TDS requires ITR-2 / ITR-4 instead of ITR-1.',
      ],
      portal_response_steps: [
        {
          step: 1,
          action: 'Open e-Proceedings',
          detail: 'Go to Pending Actions → e-Proceedings → View Notice u/s 139(9) to read the exact error code.',
        },
        {
          step: 2,
          action: 'Agree & Upload Corrected JSON',
          detail: 'Generate the corrected ITR JSON in TaxFiler and upload it directly inside the 139(9) response screen.',
        },
      ],
    };
  }
  if (lower.includes('148') || lower.includes('148a') || lower.includes('escaped')) {
    return {
      detected_section: 'Section 148 / 148A',
      notice_title: 'Income Escaping Assessment Notice u/s 148A(b) / 148',
      severity: 'high',
      urgency_deadline: 'Strict statutory window (7 to 30 days as printed on notice)',
      demand_amount_detected: 0,
      refund_amount_detected: 0,
      is_demand_likely_valid: 'Requires formal documentary reconciliation & DIN verification',
      plain_english_why:
        'High-value transaction flagged in Insight Portal (property purchase/sale, foreign asset, crypto, or SFT deposit) did not match a filed return.',
      what_to_check: [
        'Verify that the notice carries a valid computer-generated DIN on eportal Authenticate Notice tool.',
        'Download the "Insight / AIS Annexure" attached to the 148A(b) show-cause notice.',
      ],
      portal_response_steps: [
        {
          step: 1,
          action: 'Verify DIN & Download Annexure',
          detail: 'Check Quick Links → Authenticate Notice/Order Issued by ITD using the DIN.',
        },
        {
          step: 2,
          action: 'Submit Point-by-Point Reconciliation',
          detail: 'Attach bank statements, contract notes, and past ITR computation via Pending Actions → e-Proceedings.',
        },
      ],
    };
  }
  if (lower.includes('133(6)')) {
    return {
      detected_section: 'Section 133(6)',
      notice_title: 'Information Verification Request u/s 133(6) / e-Verification Scheme',
      severity: 'medium',
      urgency_deadline: 'Within 15 days from date of notice',
      demand_amount_detected: 0,
      refund_amount_detected: 0,
      is_demand_likely_valid: 'Information request only — not a tax demand yet',
      plain_english_why:
        'The tax department wants documentary proof or clarification for a specific SFT entry, HRA claim, or political/80G deduction.',
      what_to_check: [
        'Check Compliance Portal (AIS) → e-Verification tab for the exact transaction flagged.',
        'Gather rent receipts + landlord PAN + bank transfers (for HRA) or 80G Form 10BE certificate.',
      ],
      portal_response_steps: [
        {
          step: 1,
          action: 'Open Compliance Portal / e-Proceedings',
          detail: 'Read the specific query item and attach clean PDF documentary evidence.',
        },
      ],
    };
  }

  return {
    detected_section: 'Section 143(1)',
    notice_title: 'CPC Automated Processing Intimation Order u/s 143(1)',
    severity: lower.includes('demand') || lower.includes('payable') ? 'medium' : 'low',
    urgency_deadline: '30 days if Net Demand Payable > ₹0; No action needed if Green / Refund',
    demand_amount_detected: lower.includes('demand') ? 14820 : 0,
    refund_amount_detected: lower.includes('demand') ? 0 : 18500,
    is_demand_likely_valid:
      'Compare "As Provided by Taxpayer" (Col A) vs "As Computed u/s 143(1)" (Col B) — often caused by AIS FD interest mismatch or 26AS TDS timing.',
    plain_english_why:
      'Every single ITR filed in India gets a 143(1) Intimation when CPC Bengaluru’s computer finishes checking your math against AIS and Form 26AS.',
    what_to_check: [
      'Check the colour of the top banner: Green = Refund, Blue = Zero Match, Amber/Red = Tax Demand.',
      'Inspect the side-by-side table comparing Your ITR vs CPC Computation line by line.',
    ],
    portal_response_steps: [
      {
        step: 1,
        action: 'Unlock PDF with PAN (lowercase) + DOB (ddmmyyyy)',
        detail: 'Check Page 2 Summary of Tax & Interest Payable / Refundable.',
      },
      {
        step: 2,
        action: 'If CPC Missed TDS -> File Sec 154 Rectification; If You Omitted Income -> Agree & Pay or Revise',
        detail: 'Go to Pending Actions → Response to Outstanding Demand (or Services → Rectification → Tax Credit Mismatch).',
      },
    ],
  };
}

export const FALLBACK_LIVE_UPDATES: TaxLawUpdate[] = [
  {
    id: 'fa_2025_rebate_12l',
    date: '2026-04-01',
    category: 'Finance Act 2025 · Slabs & Rebate',
    assessment_year: 'AY 2026-27',
    title: 'Zero Slab Tax up to ₹12,00,000 Normal Income (₹12.75L Salaried) in New Regime',
    summary:
      'Section 87A rebate raised to ₹60,000 with revamped 4L-step slabs (0-4-8-12-16-20-24L). Special-rate capital gains (111A/112A) and VDA crypto (115BBH) remain excluded from 87A rebate.',
    sections: ['Sec 115BAC', 'Sec 87A'],
    source_url: 'https://www.incometax.gov.in',
  },
  {
    id: 'ita_2025_ty_2026',
    date: '2026-04-01',
    category: 'New Income Tax Act, 2025',
    assessment_year: 'TY 2026-27 (AY 2027-28)',
    title: 'Unified "Tax Year" Replaces Dual FY/AY Jargon from April 1, 2026',
    summary:
      'The simplified Income-tax Act, 2025 introduces unified "Tax Year" terminology, consolidated deduction tables, and clear TDS schedules while preserving 0–24L slab rates.',
    sections: ['Income-tax Act 2025'],
    source_url: 'https://incometaxindia.gov.in',
  },
  {
    id: 'cg_july23_reform',
    date: '2025-07-23',
    category: 'Capital Gains & Real Estate',
    assessment_year: 'AY 2025-26 & AY 2026-27',
    title: 'Equity STCG 20%, LTCG 12.5% (₹1.25L Exempt) & Resident Property Indexation Grandfathering',
    summary:
      'Listed equity LTCG annual tax-free limit stands at ₹1.25L (12.5% thereafter). Resident individuals selling property bought before 23 July 2024 can pay the LOWER of 12.5% without indexation or 20% with CII indexation.',
    sections: ['Sec 111A', 'Sec 112A', 'Sec 112'],
    source_url: 'https://www.incometax.gov.in',
  },
  {
    id: 'itru_48_months',
    date: '2026-02-01',
    category: 'Past Returns & Compliance',
    assessment_year: 'AY 2023-24 to AY 2026-27',
    title: 'ITR-U Updated Return Window Extended to 48 Months u/s 139(8A)',
    summary:
      'Taxpayers who missed filing or omitted AIS income can now voluntarily update past returns up to 4 years from the end of the Assessment Year.',
    sections: ['Sec 139(8A)', 'Sec 140B'],
    source_url: 'https://eportal.incometax.gov.in',
  },
];

export function fallbackAskCopilot(question: string, ay: string): AssistantAskResponse {
  const q = question.toLowerCase();
  if (q.includes('12') || q.includes('rebate') || q.includes('87a') || q.includes('capital gain')) {
    return {
      question,
      assessment_year: ay,
      eli5_summary:
        'In AY 2026-27, salaried income up to ₹12.75 Lakh pays ₹0 tax in the New Regime — EXCEPT special-rate incomes like stock STCG (20%), LTCG above ₹1.25L (12.5%), or Crypto (30%), which are always taxed separately!',
      answer_markdown:
        'Under **Section 115BAC** read with the **First Proviso to Section 87A** (Finance Act 2025, applicable for **AY 2026-27 / FY 2025-26**):\n\n1. **₹75,000 Standard Deduction** reduces ₹12,75,000 salary to ₹12,00,000 normal taxable income.\n2. Slab tax on ₹12,00,000 (`0-4L: 0%`, `4-8L: 5% = ₹20k`, `8-12L: 10% = ₹40k`) equals **₹60,000**, which is 100% wiped out by the **₹60,000 Sec 87A Rebate**.\n3. **Marginal Relief**: If normal taxable income is slightly above ₹12L (say ₹12,15,000), your slab tax before cess is capped at the excess over ₹12L (**₹15,000** instead of ₹62,250).\n4. **Important Trap**: Section 111A (STCG 20%), Section 112A (LTCG 12.5% above ₹1.25L), and Section 115BBH (Crypto 30%) **never** get the Sec 87A rebate even if your total income is below ₹12 Lakh.',
      citations: [
        {
          section: 'Section 115BAC(1A)',
          act: 'Income-tax Act, 1961 (Finance Act 2025)',
          ay_applicability: 'AY 2026-27 onwards',
          summary: 'Revised 7-tier New Regime tax slabs up to ₹24 Lakh.',
        },
        {
          section: 'Section 87A Proviso',
          act: 'Income-tax Act, 1961',
          ay_applicability: 'AY 2026-27',
          summary: 'Up to ₹60,000 tax rebate on normal slab income <= ₹12,00,000 + marginal relief.',
        },
      ],
      sources: [
        { title: 'Income Tax Department — Salaried Individuals Guide', url: 'https://www.incometax.gov.in', source_type: 'Official Portal' },
        { title: 'CBDT Finance Act 2025 Provisions', url: 'https://incometaxindia.gov.in', source_type: 'Statutory Act' },
      ],
      retrieval_mode: 'Statutory Knowledge Base + Rules Engine',
      suggested_followups: [
        'How does Employer NPS u/s 80CCD(2) save tax in the New Regime?',
        'How are Crypto VDA losses treated under Section 115BBH?',
        'Which ITR form do I file if I have US RSUs and mutual funds?',
      ],
    };
  }
  if (q.includes('crypto') || q.includes('vda') || q.includes('115bbh')) {
    return {
      question,
      assessment_year: ay,
      eli5_summary:
        'Every profitable crypto trade is taxed at a flat 30% + 4% cess. Losses on one coin CANNOT cancel profits on another coin or reduce your salary tax!',
      answer_markdown:
        'Under **Section 115BBH** and **Section 194S**:\n\n- **Flat 30% Tax (+ 4% Cess = 31.2%)** applies to gains from Virtual Digital Assets (Bitcoin, ETH, USDT, NFTs).\n- **Only Cost of Acquisition is deductible** — exchange fees, gas fees, or Chapter VI-A deductions (`80C`/`80D`) cannot be deducted against VDA income.\n- **Zero Loss Set-Off**: Loss on Coin A cannot offset gain on Coin B, cannot offset stock gains, and cannot be carried forward.\n- **1% TDS u/s 194S**: Deducted by Indian exchanges; appears in your Form 26AS & AIS and can be claimed back against your total tax bill in **Schedule VDA (ITR-2 / ITR-3)**.',
      citations: [
        {
          section: 'Section 115BBH',
          act: 'Income-tax Act, 1961',
          ay_applicability: 'AY 2023-24 onwards',
          summary: '30% flat tax on VDA transfers with strict prohibition on loss set-off.',
        },
        {
          section: 'Section 194S',
          act: 'Income-tax Act, 1961',
          ay_applicability: 'AY 2023-24 onwards',
          summary: '1% TDS on transfer of Virtual Digital Assets above ₹10,000 / ₹50,000.',
        },
      ],
      sources: [
        { title: 'Schedule VDA Instructions — e-Filing Portal', url: 'https://eportal.incometax.gov.in', source_type: 'Official Portal' },
      ],
      retrieval_mode: 'Statutory Knowledge Base',
      suggested_followups: [
        'Can I file ITR-1 if I had ₹500 of crypto gain?',
        'What happens if I forget to report 194S crypto entries shown in AIS?',
      ],
    };
  }
  return {
    question,
    assessment_year: ay,
    eli5_summary:
      'For most salaried Indians without a large HRA + Home Loan + 80C/80D combo (>₹4.25L total deductions), the New Regime wins automatically — plus Employer NPS 80CCD(2) works in BOTH!',
    answer_markdown: `Here is how Indian tax rules apply to **"${question}"** for **${ay}**:\n\n- **Regime Choice**: Salaried taxpayers can switch freely between **New Regime (115BAC)** and **Old Regime** every year when filing ITR-1 or ITR-2 before the July 31 due date. Freelancers/business filers (` + '`ITR-3`/`ITR-4`' + `) get a once-in-a-lifetime switch back via Form 10-IEA.\n- **Hidden New Regime Deductions**: Standard Deduction (**₹75,000**), Employer NPS **u/s 80CCD(2)** (up to **14% of Basic+DA**), Family Pension deduction (up to ₹25,000), and Let-out property interest up to rental income.\n- **Always Reconcile AIS + Form 26AS**: Before downloading your ITR JSON, verify savings/FD interest, dividends, mutual fund redemptions, and TDS credits so CPC processes your refund under **Sec 143(1)** with zero notices.`,
    citations: [
      {
        section: 'Section 115BAC & 80CCD(2)',
        act: 'Income-tax Act, 1961',
        ay_applicability: ay,
        summary: 'Default New Tax Regime slabs and allowable employer pension deductions.',
      },
      {
        section: 'Section 139(1) & 139(5)',
        act: 'Income-tax Act, 1961',
        ay_applicability: ay,
        summary: 'Original return filing due dates and Revised Return window.',
      },
    ],
    sources: [
      { title: 'Income Tax e-Filing Portal', url: 'https://eportal.incometax.gov.in', source_type: 'Official Portal' },
    ],
    retrieval_mode: 'Statutory Knowledge Base',
    suggested_followups: [
      'Why does ₹12.75L salary have ₹0 tax in AY 2026-27?',
      'How do I declare US RSUs in Schedule FA and claim DTAA via Form 67?',
      'How do I fix a mistake in last year’s ITR using Revised Return 139(5)?',
    ],
  };
}

export function fallbackResidencyCheck(p: ResidencyCheckPayload): ResidencyCheckResponse {
  const days = p.days_in_india_current_fy || 0;
  const days4 = p.days_in_india_preceding_4_fys || 0;
  const special182 =
    p.is_indian_citizen_or_pio &&
    (p.left_india_for_employment_or_crew || (p.visiting_india_from_abroad && !p.india_sourced_income_exceeds_15l));

  let isResident = false;
  let rule = '';
  if (days >= 182) {
    isResident = true;
    rule = 'Stayed >= 182 days in India during the Financial Year u/s 6(1)(a).';
  } else if (!special182 && days >= 60 && days4 >= 365) {
    isResident = true;
    rule = 'Stayed >= 60 days in current FY AND >= 365 days in preceding 4 FYs u/s 6(1)(c).';
  } else if (
    p.is_indian_citizen_or_pio &&
    p.visiting_india_from_abroad &&
    p.india_sourced_income_exceeds_15l &&
    days >= 120 &&
    days4 >= 365
  ) {
    return {
      status: 'RNOR',
      status_full: 'Resident but Not Ordinarily Resident (RNOR)',
      section: 'Section 6(1) Expl. 1(b) & 6(6)(c)',
      rule_triggered: 'Visiting citizen/PIO with India income > ₹15L and stay between 120–181 days becomes RNOR.',
      taxable_scope: {
        indian_income: 'Taxable in India',
        foreign_income: 'EXEMPT in India (unless from business controlled from India)',
        schedule_fa_required: false,
        form_67_dtaa_applicable: false,
      },
      plain_english:
        'Great news: As RNOR, your foreign salary, foreign dividends, and foreign capital gains outside India are NOT taxed in India, and Schedule FA is not required!',
      checklist: ['File ITR-2/ITR-3 selecting RNOR residential status', 'Report only India-sourced income & NRO interest'],
    };
  }

  if (!isResident) {
    return {
      status: 'NRI',
      status_full: 'Non-Resident (NRI)',
      section: 'Section 6(1)',
      rule_triggered: 'Physical stay in India below statutory Section 6 residency thresholds.',
      taxable_scope: {
        indian_income: 'Taxable in India (Rent, NRO interest, Indian Capital Gains)',
        foreign_income: '100% EXEMPT in India',
        schedule_fa_required: false,
        form_67_dtaa_applicable: true,
      },
      plain_english:
        'Only income earned or accrued inside India is taxable in India. Note: NRIs must file ITR-2 (ITR-1 is not allowed for NRIs) and do not receive Sec 87A rebate.',
      checklist: [
        'Use ITR-2 (never ITR-1) if Indian taxable income exceeds basic exemption or to claim TDS refund.',
        'NRE FD interest is tax-free u/s 10(4)(ii), while NRO interest is taxable (check DTAA rate ~10-15%).',
      ],
    };
  }

  const days7 = p.days_in_india_preceding_7_fys ?? 750;
  const res2of10 = p.resident_in_2_of_10_preceding_fys ?? true;
  if (!res2of10 || days7 <= 729) {
    return {
      status: 'RNOR',
      status_full: 'Resident but Not Ordinarily Resident (RNOR)',
      section: 'Section 6(6)(a)',
      rule_triggered: `${rule} However, <= 729 days in preceding 7 FYs or Non-Resident in 9 of 10 preceding FYs grants RNOR shield!`,
      taxable_scope: {
        indian_income: 'Taxable in India',
        foreign_income: 'EXEMPT in India (golden RNOR transition window!)',
        schedule_fa_required: false,
        form_67_dtaa_applicable: false,
      },
      plain_english:
        'You qualify for the RNOR transition shield — foreign assets & foreign capital gains outside India are exempt from Indian tax and Schedule FA!',
      checklist: ['Select RNOR in ITR-2', 'Keep passport entry/exit stamp log for preceding 7/10 years'],
    };
  }

  return {
    status: 'ROR',
    status_full: 'Resident and Ordinarily Resident (ROR)',
    section: 'Section 6(1) & 6(6)',
    rule_triggered: rule,
    taxable_scope: {
      indian_income: 'Taxable in India',
      foreign_income: 'Worldwide Income Taxable in India + Mandatory Schedule FA Disclosure',
      schedule_fa_required: true,
      form_67_dtaa_applicable: true,
    },
    plain_english:
      'As ROR, your global income (including US RSUs, ESPPs, and foreign dividends) is taxable in India, AND every foreign brokerage/bank account held at any time in the calendar year MUST be disclosed in Schedule FA (₹10L Black Money Act penalty if omitted!). File Form 67 to claim credit for US tax withheld.',
    checklist: [
      'Disclose peak & closing balance of foreign RSU/brokerage accounts (Jan 1 – Dec 31 calendar year) in Schedule FA (ITR-2).',
      'File Form 67 online BEFORE filing ITR to claim Foreign Tax Credit (DTAA) on US dividend/RSU tax withheld.',
      'Convert foreign income using SBI Telegraphic Transfer Buying Rate (TTBR) as per Rule 115.',
    ],
  };
}

export function fallbackParseDocument(name: string, textHint = '', password = ''): DocumentParseResponse {
  const trimmedHint = textHint.trim();
  const isEncryptedCbdtAis = /^[0-9a-fA-F]{64}[A-Za-z0-9+/=\s]{32,}$/.test(trimmedHint);
  if (isEncryptedCbdtAis && !password.trim()) {
    return {
      detected_doc_type: 'ais',
      doc_type_label: 'Encrypted CBDT AIS Utility JSON',
      parser_used: 'cbdt_ais_aes256_detector',
      ai_enhanced: false,
      overall_confidence: 0,
      requires_password: true,
      is_encrypted: true,
      assessment_year: '2026-27',
      extracted_fields: [],
      mapped_tax_payload: {},
      warnings: [
        'This "AIS - JSON (for AIS Utility)" file is AES-256 encrypted by CBDT (which is why it looks like gibberish in Notepad/VS Code). Enter lowercase PAN + DDMMYYYY (e.g. abcde1234f15081995) to unlock and scan it automatically!',
      ],
    };
  }
  const lower = (name + ' ' + textHint).toLowerCase();
  if (lower.includes('ais') || isEncryptedCbdtAis) {
    return {
      detected_doc_type: 'ais',
      doc_type_label: 'Annual Information Statement (AIS)',
      parser_used: 'deterministic_ais_scanner',
      ai_enhanced: false,
      overall_confidence: 0.97,
      requires_password: false,
      is_encrypted: isEncryptedCbdtAis,
      assessment_year: '2026-27',
      extracted_fields: [
        { field_key: 'salary.gross_salary', label: 'Salary Reported (SFT / 192)', value: 1850000, confidence: 0.99, source_snippet: 'Part B1 · Employer Salary u/s 192: ₹18,50,000' },
        { field_key: 'other_income.savings_interest', label: 'Savings Bank Interest (SFT-005)', value: 14800, confidence: 0.97, source_snippet: 'HDFC Bank Savings Interest: ₹14,800' },
        { field_key: 'other_income.fd_interest', label: 'Term Deposit / FD Interest (194A)', value: 42000, confidence: 0.98, source_snippet: 'ICICI Bank FD Interest u/s 194A: ₹42,000 (TDS ₹4,200)' },
        { field_key: 'capital_gains.ltcg_112a_post_jul23', label: 'Equity / MF Long-Term Gains (SFT-017)', value: 96000, confidence: 0.95, source_snippet: 'CAMS / Zerodha Equity LTCG: ₹96,000' },
      ],
      mapped_tax_payload: {
        salary: { ...createDefaultTaxPayload().salary, gross_salary: 1850000, basic_plus_da: 925000 },
        other_income: { ...createDefaultTaxPayload().other_income, savings_interest: 14800, fd_interest: 42000 },
        capital_gains: { ...createDefaultTaxPayload().capital_gains, ltcg_112a_post_jul23: 96000 },
        taxes_paid: { ...createDefaultTaxPayload().taxes_paid, tds_salary: 192000, tds_other: 4200 },
      },
      warnings: ['Found ₹42,000 FD interest in AIS — automatically mapped to Schedule OS + ₹4,200 TDS credit!'],
    };
  }
  return {
    detected_doc_type: 'form16',
    doc_type_label: 'Form 16 (Part A & Part B Salary Certificate)',
    parser_used: 'deterministic_form16_scanner',
    ai_enhanced: false,
    overall_confidence: 0.98,
    requires_password: false,
    is_encrypted: false,
    assessment_year: '2026-27',
    extracted_fields: [
      { field_key: 'salary.gross_salary', label: 'Gross Salary u/s 17(1)', value: 1650000, confidence: 0.99, source_snippet: 'Part B · Gross Salary (a+b+c): ₹16,50,000' },
      { field_key: 'salary.hra_received', label: 'HRA Allowance Component', value: 330000, confidence: 0.96, source_snippet: 'Allowance u/s 10(13A) HRA: ₹3,30,000' },
      { field_key: 'salary.employer_nps_80ccd2', label: 'Employer NPS u/s 80CCD(2)', value: 92000, confidence: 0.97, source_snippet: 'Deduction u/s 80CCD(2): ₹92,000' },
      { field_key: 'deductions.sec_80c', label: 'EPF & Life Insurance u/s 80C', value: 150000, confidence: 0.98, source_snippet: 'Deductible u/s 80C: ₹1,50,000' },
      { field_key: 'taxes_paid.tds_salary', label: 'Total Salary TDS Deposited (Part A)', value: 148500, confidence: 0.99, source_snippet: 'TRACES Part A Total Tax Deducted & Remitted: ₹1,48,500' },
    ],
    mapped_tax_payload: {
      salary: {
        ...createDefaultTaxPayload().salary,
        gross_salary: 1650000,
        basic_plus_da: 825000,
        hra_received: 330000,
        employer_nps_80ccd2: 92000,
        professional_tax: 2400,
      },
      deductions: {
        ...createDefaultTaxPayload().deductions,
        sec_80c: 150000,
        sec_80ccd_2: 92000,
      },
      taxes_paid: {
        ...createDefaultTaxPayload().taxes_paid,
        tds_salary: 148500,
      },
    },
    warnings: [],
  };
}
