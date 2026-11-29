"""Multi-AY Deterministic Indian Income Tax Calculator (`tax_engine/countries/in/calculator.py`).

Supports Assessment Years:
- AY 2024-25 (FY 2023-24 — Finance Act 2023)
- AY 2025-26 (FY 2024-25 — Finance (No. 2) Act 2024, incl. July 23, 2024 Capital Gains split)
- AY 2026-27 (FY 2025-26 — Finance Act 2025: 0-4-8-12-16-20-24L slabs, ₹60k 87A rebate up to ₹12L + marginal relief)
- AY 2027-28 (Tax Year 2026-27 — Income-tax Act, 2025)

100% deterministic math — zero LLM approximations.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from ...schemas import (
    AY_TO_FY,
    IndiaTaxCalculationInput,
    normalize_india_tax_input,
    parse_bool_flag,
    to_plain_dict,
)
from .. import load_country_tax_kb

BUILTIN_IN_BIZ_KB: dict[str, Any] = {
    "business_regimes": {
        "domestic_company": {
            "sec_115baa": {"base_rate": 0.22, "surcharge": 0.10, "cess": 0.04, "effective_rate": 0.25168, "mat_applicable": False, "form": "Form 10-IC"},
            "sec_115bab": {"base_rate": 0.15, "surcharge": 0.10, "cess": 0.04, "effective_rate": 0.1716, "mat_applicable": False, "form": "Form 10-ID"},
            "normal": {"turnover_threshold_inr": 4000000000, "rate_below_threshold": 0.25, "rate_above_threshold": 0.30, "surcharge_1cr_to_10cr": 0.07, "surcharge_above_10cr": 0.12, "cess": 0.04, "mat_rate_115jb": 0.15},
        },
        "partnership_llp": {
            "flat_rate": 0.30,
            "surcharge_above_1cr": 0.12,
            "cess": 0.04,
            "sec_40b_remuneration": {"first_slab_book_profit": 600000, "first_slab_rate": 0.90, "first_slab_min": 300000, "balance_rate": 0.60, "partner_interest_cap": 0.12},
            "sec_194t_tds": {"rate": 0.10, "threshold": 20000},
        },
        "presumptive": {
            "sec_44ad": {"limit": 20000000, "enhanced_limit_cash_le_5pct": 30000000, "digital_rate": 0.06, "cash_rate": 0.08},
            "sec_44ada": {"limit": 5000000, "enhanced_limit_cash_le_5pct": 7500000, "deemed_profit_rate": 0.50},
            "sec_44ae": {"max_vehicles": 10, "heavy_goods_per_ton_per_month": 1000, "other_per_vehicle_per_month": 7500},
        },
        "tax_audit_44ab": {"business_limit": 10000000, "business_enhanced_limit_cash_le_5pct": 100000000, "profession_limit": 5000000},
        "cbic_gst": {"goods_threshold": 4000000, "services_threshold": 2000000, "special_category_threshold": 1000000},
    }
}


def _get_in_biz_kb() -> dict[str, Any]:
    kb = load_country_tax_kb("IN", fallback=BUILTIN_IN_BIZ_KB)
    return kb.get("business_regimes") or BUILTIN_IN_BIZ_KB["business_regimes"]


def _evaluate_44ab_and_gst(bp: Any, is_llp: bool = False) -> tuple[bool, bool, float, float]:
    biz_kb = _get_in_biz_kb()
    audit_cfg = biz_kb.get("tax_audit_44ab") or {}
    gst_cfg = biz_kb.get("cbic_gst") or {}

    ad_total = bp.sec_44ad_digital_turnover + bp.sec_44ad_cash_turnover
    presumptive_turnover = ad_total + bp.sec_44ada_gross_receipts
    effective_turnover = max(bp.turnover, presumptive_turnover)

    receipts_le_5pct = (bp.digital_receipts_pct >= 95.0) or (bp.cash_receipts_pct <= 5.0)
    cash_le_5pct = bp.turnover > 0.0 and receipts_le_5pct and bp.cash_payments_pct <= 5.0

    tax_audit_44ab = False
    if bp.turnover > 0.0:
        biz_limit = float(
            audit_cfg.get("business_enhanced_limit_cash_le_5pct", 100_000_000)
            if cash_le_5pct
            else audit_cfg.get("business_limit", 10_000_000)
        )
        tax_audit_44ab = bp.turnover > biz_limit
    elif bp.sec_44ada_gross_receipts > 0.0:
        ada_lim = 7_500_000.0 if bp.sec_44ada_cash_pct <= 5.0 else 5_000_000.0
        tax_audit_44ab = is_llp or (bp.sec_44ada_gross_receipts > ada_lim)
    elif ad_total > 0.0:
        ad_cash_pct = (bp.sec_44ad_cash_turnover / ad_total * 100.0) if ad_total > 0 else 0.0
        ad_lim = 30_000_000.0 if ad_cash_pct <= 5.0 else 20_000_000.0
        tax_audit_44ab = is_llp or (ad_total > ad_lim)

    if bp.special_category_state:
        gst_thresh = float(gst_cfg.get("special_category_threshold", 1_000_000))
    elif bp.gst_supply_type == "goods":
        gst_thresh = float(gst_cfg.get("goods_threshold", 4_000_000))
    else:
        gst_thresh = float(gst_cfg.get("services_threshold", 2_000_000))
    gst_reg_req = effective_turnover > gst_thresh

    addbacks = bp.msme_overdue_43bh + (0.30 * bp.tds_default_40aia) + bp.cash_disallowed_40a3
    return tax_audit_44ab, gst_reg_req, effective_turnover, addbacks

# Official CBDT Cost Inflation Index (CII) table (Base year 2001-02 = 100)
CII_TABLE: dict[str, int] = {
    "2001-02": 100,
    "2002-03": 105,
    "2003-04": 109,
    "2004-05": 113,
    "2005-06": 117,
    "2006-07": 122,
    "2007-08": 129,
    "2008-09": 137,
    "2009-10": 148,
    "2010-11": 167,
    "2011-12": 184,
    "2012-13": 200,
    "2013-14": 220,
    "2014-15": 240,
    "2015-16": 254,
    "2016-17": 264,
    "2017-18": 272,
    "2018-19": 280,
    "2019-20": 289,
    "2020-21": 301,
    "2021-22": 317,
    "2022-23": 331,
    "2023-24": 348,
    "2024-25": 363,
    "2025-26": 376,
    "2026-27": 384,
}

NEW_REGIME_SLABS: dict[str, list[tuple[float, float | None, float]]] = {
    "2024-25": [
        (0.0, 300_000.0, 0.00),
        (300_000.0, 600_000.0, 0.05),
        (600_000.0, 900_000.0, 0.10),
        (900_000.0, 1_200_000.0, 0.15),
        (1_200_000.0, 1_500_000.0, 0.20),
        (1_500_000.0, None, 0.30),
    ],
    "2025-26": [
        (0.0, 300_000.0, 0.00),
        (300_000.0, 700_000.0, 0.05),
        (700_000.0, 1_000_000.0, 0.10),
        (1_000_000.0, 1_200_000.0, 0.15),
        (1_200_000.0, 1_500_000.0, 0.20),
        (1_500_000.0, None, 0.30),
    ],
    "2026-27": [
        (0.0, 400_000.0, 0.00),
        (400_000.0, 800_000.0, 0.05),
        (800_000.0, 1_200_000.0, 0.10),
        (1_200_000.0, 1_600_000.0, 0.15),
        (1_600_000.0, 2_000_000.0, 0.20),
        (2_000_000.0, 2_400_000.0, 0.25),
        (2_400_000.0, None, 0.30),
    ],
    "2027-28": [
        (0.0, 400_000.0, 0.00),
        (400_000.0, 800_000.0, 0.05),
        (800_000.0, 1_200_000.0, 0.10),
        (1_200_000.0, 1_600_000.0, 0.15),
        (1_600_000.0, 2_000_000.0, 0.20),
        (2_000_000.0, 2_400_000.0, 0.25),
        (2_400_000.0, None, 0.30),
    ],
}


def round_rupee(amount: float) -> int:
    """Round to nearest rupee using half-up arithmetic."""
    return int(Decimal(str(max(0.0, amount))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_288(amount: float) -> int:
    """Section 288A / 288B rounding to nearest multiple of ₹10 (5 rounds up to 10)."""
    if amount <= 0.0:
        return 0
    d = (Decimal(str(amount)) / Decimal("10")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(d * 10)


def _format_inr_range(low: float, high: float | None) -> str:
    def _fmt(v: float) -> str:
        iv = int(round(v))
        s = str(iv)
        if len(s) <= 3:
            return f"₹{s}"
        last3 = s[-3:]
        rest = s[:-3]
        groups: list[str] = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        return f"₹{','.join(reversed(groups))},{last3}"

    if high is None:
        return f"Above {_fmt(low)}"
    return f"{_fmt(low)} – {_fmt(high)}"


def get_old_regime_slabs(age: int, is_resident: bool) -> list[tuple[float, float | None, float]]:
    """Return Old Regime income tax slabs based on age and residential status."""
    if is_resident and age >= 80:
        return [
            (0.0, 500_000.0, 0.00),
            (500_000.0, 1_000_000.0, 0.20),
            (1_000_000.0, None, 0.30),
        ]
    if is_resident and age >= 60:
        return [
            (0.0, 300_000.0, 0.00),
            (300_000.0, 500_000.0, 0.05),
            (500_000.0, 1_000_000.0, 0.20),
            (1_000_000.0, None, 0.30),
        ]
    return [
        (0.0, 250_000.0, 0.00),
        (250_000.0, 500_000.0, 0.05),
        (500_000.0, 1_000_000.0, 0.20),
        (1_000_000.0, None, 0.30),
    ]


def compute_slab_tax(
    taxable_income: float,
    slabs: list[tuple[float, float | None, float]],
) -> tuple[float, list[dict[str, Any]]]:
    """Compute progressive slab tax and return per-slab breakdown."""
    inc = max(0.0, taxable_income)
    total_tax = 0.0
    breakdown: list[dict[str, Any]] = []
    for low, high, rate in slabs:
        if high is None:
            slab_amt = max(0.0, inc - low)
        else:
            slab_amt = max(0.0, min(inc, high) - low)
        slab_tax = slab_amt * rate
        total_tax += slab_tax
        breakdown.append(
            {
                "range": _format_inr_range(low, high),
                "min": int(low),
                "max": int(high) if high is not None else None,
                "rate_pct": round(rate * 100, 2),
                "taxable_amount": round_rupee(slab_amt),
                "tax": round_rupee(slab_tax),
            }
        )
    return total_tax, breakdown


def _lookup_cii(fy: str) -> int:
    cleaned = (fy or "2015-16").strip().replace("FY", "").strip()
    if cleaned in CII_TABLE:
        return CII_TABLE[cleaned]
    # Before 2001-02 base is 100
    if cleaned[:4].isdigit() and int(cleaned[:4]) <= 2001:
        return 100
    return CII_TABLE["2025-26"]


def _compute_agricultural_partial_integration(
    normal_income: float,
    agri_income: float,
    slabs: list[tuple[float, float | None, float]],
) -> float:
    """Partial integration of agricultural income when agri > ₹5,000 and normal > basic exemption."""
    basic_exemption = slabs[0][1] or 250_000.0
    if agri_income <= 5_000.0 or normal_income <= basic_exemption:
        tax, _ = compute_slab_tax(normal_income, slabs)
        return tax
    tax_combined, _ = compute_slab_tax(normal_income + agri_income, slabs)
    tax_agri_plus_basic, _ = compute_slab_tax(basic_exemption + agri_income, slabs)
    return max(0.0, tax_combined - tax_agri_plus_basic)


def _compute_raw_surcharge(
    total_income: float,
    tax_after_rebate: float,
    capped_15_income: float,
    capped_15_tax: float,
    regime: str,
) -> tuple[float, float]:
    """Compute raw surcharge before surcharge marginal relief, respecting 15% CG/dividend cap and 25% New Regime cap."""
    if total_income <= 5_000_000.0 or tax_after_rebate <= 0.0:
        return 0.0, 0.0

    other_income = max(0.0, total_income - capped_15_income)
    other_tax = max(0.0, tax_after_rebate - capped_15_tax)
    eff_capped_tax = min(tax_after_rebate, capped_15_tax)

    if total_income <= 10_000_000.0:
        return tax_after_rebate * 0.10, 10.0
    if total_income <= 20_000_000.0:
        return tax_after_rebate * 0.15, 15.0

    # Total income > ₹2 Cr: 25% / 37% rates apply ONLY if `other_income` > ₹2 Cr / ₹5 Cr!
    if other_income <= 20_000_000.0:
        return tax_after_rebate * 0.15, 15.0

    if other_income <= 50_000_000.0 or regime == "new":
        other_rate = 0.25
    else:
        other_rate = 0.37

    surcharge = other_tax * other_rate + eff_capped_tax * 0.15
    blended_pct = round((surcharge / tax_after_rebate) * 100.0, 2) if tax_after_rebate > 0 else 0.0
    return surcharge, blended_pct


def _compute_surcharge_with_marginal_relief(
    normal_income: float,
    special_income: float,
    tax_after_rebate: float,
    capped_15_income: float,
    capped_15_tax: float,
    slabs: list[tuple[float, float | None, float]],
    regime: str,
) -> tuple[float, float, float]:
    """Compute final surcharge, marginal relief on surcharge, and effective surcharge rate %."""
    total_income = normal_income + special_income
    raw_surcharge, rate_pct = _compute_raw_surcharge(
        total_income=total_income,
        tax_after_rebate=tax_after_rebate,
        capped_15_income=capped_15_income,
        capped_15_tax=capped_15_tax,
        regime=regime,
    )
    if raw_surcharge <= 0.0:
        return 0.0, 0.0, 0.0

    thresholds = [5_000_000.0, 10_000_000.0, 20_000_000.0, 50_000_000.0]
    applicable_m = max(m for m in thresholds if total_income > m)
    excess_over_m = total_income - applicable_m

    # Approximate tax + surcharge if total income were capped at threshold M:
    # Reduce normal_income first, then special_income proportionally if needed.
    if special_income <= applicable_m:
        norm_at_m = applicable_m - special_income
        norm_tax_at_m, _ = compute_slab_tax(norm_at_m, slabs)
        spec_tax_at_m = max(0.0, tax_after_rebate - compute_slab_tax(normal_income, slabs)[0])
        capped_inc_at_m = capped_15_income
        capped_tax_at_m = capped_15_tax
    else:
        norm_tax_at_m = 0.0
        ratio = applicable_m / special_income if special_income > 0 else 0.0
        spec_tax_only = max(0.0, tax_after_rebate - compute_slab_tax(normal_income, slabs)[0])
        spec_tax_at_m = spec_tax_only * ratio
        capped_inc_at_m = capped_15_income * ratio
        capped_tax_at_m = capped_15_tax * ratio

    tax_at_m = norm_tax_at_m + spec_tax_at_m
    surcharge_at_m, _ = _compute_raw_surcharge(
        total_income=applicable_m,
        tax_after_rebate=tax_at_m,
        capped_15_income=capped_inc_at_m,
        capped_15_tax=capped_tax_at_m,
        regime=regime,
    )
    max_tax_plus_surcharge = (tax_at_m + surcharge_at_m) + excess_over_m
    actual_tax_plus_surcharge = tax_after_rebate + raw_surcharge

    if actual_tax_plus_surcharge > max_tax_plus_surcharge:
        relief = actual_tax_plus_surcharge - max_tax_plus_surcharge
        final_surcharge = max(0.0, raw_surcharge - relief)
        return final_surcharge, relief, rate_pct

    return raw_surcharge, 0.0, rate_pct


def _months_after(due: date, filed: date) -> int:
    """Count months or part of a month after `due` date u/s 234A."""
    if filed <= due:
        return 0
    days_diff = (filed - due).days
    if days_diff <= 0:
        return 0
    months = (filed.year - due.year) * 12 + (filed.month - due.month)
    if filed.day > due.day:
        months += 1
    return max(1, months)


def _parse_iso_date(val: str | None) -> date | None:
    if not val or not isinstance(val, str):
        return None
    cleaned = val.strip()[:10]
    parts = cleaned.split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        try:
            return date(int(parts[0]), int(parts[1]), int(parts[2]))
        except ValueError:
            return None
    return None


def _compute_interest_and_late_fees(
    ay: str,
    total_tax_liability: float,
    total_taxable_income: float,
    basic_exemption: float,
    inp: IndiaTaxCalculationInput,
    has_presumptive_only: bool,
    force_interest: bool = False,
) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """Compute Sec 234A, 234B, 234C interest, Sec 234F late fee, and Advance Tax schedule."""
    tp = inp.taxes_paid
    tds_tcs_ftc = tp.tds_salary + tp.tds_other + tp.tcs + tp.foreign_tax_credit_67
    assessed_tax = max(0.0, total_tax_liability - tds_tcs_ftc)

    q_sum = tp.advance_tax_q1 + tp.advance_tax_q2 + tp.advance_tax_q3 + tp.advance_tax_q4
    adv_paid_total = max(tp.advance_tax_paid, q_sum)

    is_resident = inp.taxpayer_profile.residential_status in ("ROR", "RNOR")
    has_business = (
        inp.business_profession.sec_44ada_gross_receipts > 0
        or inp.business_profession.sec_44ad_digital_turnover > 0
        or inp.business_profession.sec_44ad_cash_turnover > 0
        or inp.business_profession.regular_business_profit > 0
    )
    senior_exempt_207 = is_resident and inp.taxpayer_profile.age >= 60 and not has_business
    adv_tax_applicable = assessed_tax >= 10_000.0 and not senior_exempt_207

    # Advance tax installment schedule
    if has_presumptive_only:
        milestones = [
            ("Q1 (By 15 Jun)", 0, 0.0),
            ("Q2 (By 15 Sep)", 0, 0.0),
            ("Q3 (By 15 Dec)", 0, 0.0),
            ("Q4 (By 15 Mar — 44AD/44ADA Single Installment)", 100, 1.00),
        ]
    else:
        milestones = [
            ("Q1 (By 15 Jun)", 15, 0.15),
            ("Q2 (By 15 Sep)", 45, 0.45),
            ("Q3 (By 15 Dec)", 75, 0.75),
            ("Q4 (By 15 Mar)", 100, 1.00),
        ]

    q_cum_paid = [
        tp.advance_tax_q1,
        tp.advance_tax_q1 + tp.advance_tax_q2,
        tp.advance_tax_q1 + tp.advance_tax_q2 + tp.advance_tax_q3,
        max(adv_paid_total, q_sum),
    ]
    if q_sum == 0.0 and adv_paid_total > 0.0:
        # Assume paid in Q4 unless quarterly split provided
        q_cum_paid = [0.0, 0.0, 0.0, adv_paid_total]

    schedule: list[dict[str, Any]] = []
    for idx, (label, pct, frac) in enumerate(milestones):
        req_amt = round_rupee(assessed_tax * frac) if adv_tax_applicable else 0
        paid_amt = round_rupee(q_cum_paid[idx])
        schedule.append(
            {
                "installment": label,
                "cumulative_pct": pct,
                "cumulative_required": req_amt,
                "cumulative_paid": paid_amt,
                "shortfall": max(0, req_amt - paid_amt),
            }
        )

    ay_start_year = int(ay[:4])
    default_due = date(ay_start_year, 7, 31)
    due_dt = _parse_iso_date(tp.due_date) or default_due
    filing_dt = _parse_iso_date(tp.filing_date)

    should_eval_interest = force_interest or (filing_dt is not None) or (q_sum > 0.0)
    if not should_eval_interest:
        return (
            {
                "sec_234a": 0,
                "sec_234b": 0,
                "sec_234c": 0,
                "sec_234f": 0,
                "total_interest_and_fees": 0,
                "total": 0,
            },
            schedule,
        )

    eff_filing_dt = filing_dt or default_due
    unpaid_after_adv = max(0.0, assessed_tax - adv_paid_total - tp.self_assessment_tax_paid)

    # Sec 234A: 1% per month for delay after due date on unpaid tax (ignoring self-assessment paid after due date)
    months_234a = _months_after(due_dt, eff_filing_dt)
    base_234a = max(0.0, assessed_tax - adv_paid_total)
    sec_234a = int(base_234a // 100 * 100) * 0.01 * months_234a if months_234a > 0 else 0.0

    # Sec 234B: 1% per month from April 1 of AY if advance tax paid < 90% of assessed tax
    sec_234b = 0.0
    if adv_tax_applicable and adv_paid_total < 0.90 * assessed_tax:
        apr1 = date(ay_start_year, 4, 1)
        months_234b = max(1, (eff_filing_dt.year - apr1.year) * 12 + (eff_filing_dt.month - apr1.month) + 1)
        base_234b = max(0.0, assessed_tax - adv_paid_total)
        sec_234b = int(base_234b // 100 * 100) * 0.01 * months_234b

    # Sec 234C: Deferment of advance tax installments
    sec_234c = 0.0
    if adv_tax_applicable:
        if has_presumptive_only:
            shortfall_q4 = max(0.0, assessed_tax - q_cum_paid[3])
            sec_234c = int(shortfall_q4 // 100 * 100) * 0.01 * 1
        else:
            # Q1 (15%, safe harbor 12%): 3 months @ 1%
            if q_cum_paid[0] < 0.12 * assessed_tax:
                sf1 = max(0.0, 0.15 * assessed_tax - q_cum_paid[0])
                sec_234c += int(sf1 // 100 * 100) * 0.03
            # Q2 (45%, safe harbor 36%): 3 months @ 1%
            if q_cum_paid[1] < 0.36 * assessed_tax:
                sf2 = max(0.0, 0.45 * assessed_tax - q_cum_paid[1])
                sec_234c += int(sf2 // 100 * 100) * 0.03
            # Q3 (75%): 3 months @ 1%
            if q_cum_paid[2] < 0.75 * assessed_tax:
                sf3 = max(0.0, 0.75 * assessed_tax - q_cum_paid[2])
                sec_234c += int(sf3 // 100 * 100) * 0.03
            # Q4 (100%): 1 month @ 1%
            if q_cum_paid[3] < assessed_tax:
                sf4 = max(0.0, assessed_tax - q_cum_paid[3])
                sec_234c += int(sf4 // 100 * 100) * 0.01

    # Sec 234F: Late filing fee when filed after due date
    sec_234f = 0
    if months_234a > 0 and total_taxable_income > basic_exemption:
        sec_234f = 5_000 if total_taxable_income > 500_000.0 else 1_000

    i_a = round_rupee(sec_234a)
    i_b = round_rupee(sec_234b)
    i_c = round_rupee(sec_234c)
    total_if = i_a + i_b + i_c + sec_234f
    return (
        {
            "sec_234a": i_a,
            "sec_234b": i_b,
            "sec_234c": i_c,
            "sec_234f": sec_234f,
            "total_interest_and_fees": total_if,
            "total": total_if,
            "unpaid_tax_base": round_rupee(unpaid_after_adv),
        },
        schedule,
    )


def _compute_single_regime(
    inp: IndiaTaxCalculationInput,
    regime: str,
    force_interest: bool = False,
) -> dict[str, Any]:
    """Compute complete tax breakdown for either `'new'` or `'old'` regime."""
    ay = inp.assessment_year
    fy = AY_TO_FY[ay]
    prof = inp.taxpayer_profile
    is_resident = prof.residential_status in ("ROR", "RNOR")
    is_ror = prof.residential_status == "ROR"

    slabs = (
        NEW_REGIME_SLABS[ay]
        if regime == "new"
        else get_old_regime_slabs(prof.age, is_resident=is_resident)
    )
    basic_exemption = slabs[0][1] or 250_000.0

    # 1. Income from Salary
    sal = inp.salary
    gross_sal = sal.gross_salary
    if regime == "new":
        std_ded_cap = 50_000.0 if ay == "2024-25" else 75_000.0
        hra_exempt = 0.0
        prof_tax_ded = 0.0
        other_sal_exempt = 0.0
    else:
        std_ded_cap = 50_000.0
        # HRA u/s 10(13A) Rule 2A
        if sal.hra_received > 0.0 and sal.rent_paid > 0.0:
            hra_base_sal = sal.basic_salary + sal.dearness_allowance
            if hra_base_sal <= 0.0 and gross_sal > 0.0:
                hra_base_sal = gross_sal * 0.50
            metro_factor = 0.50 if sal.is_metro else 0.40
            hra_exempt = max(
                0.0,
                min(
                    sal.hra_received,
                    sal.rent_paid - 0.10 * hra_base_sal,
                    metro_factor * hra_base_sal,
                ),
            )
        else:
            hra_exempt = 0.0
        prof_tax_ded = min(sal.professional_tax, 2_500.0)
        other_sal_exempt = sal.other_exempt_allowances_old

    salary_after_exemptions = max(0.0, gross_sal - hra_exempt - other_sal_exempt)
    std_ded = min(salary_after_exemptions, std_ded_cap)
    prof_tax_allowed = min(max(0.0, salary_after_exemptions - std_ded), prof_tax_ded)
    net_salary = max(0.0, salary_after_exemptions - std_ded - prof_tax_allowed)

    # 2. Income from House Property (Sec 22-24 & Sec 71(3A))
    hp = inp.house_property
    is_let_out = hp.property_type == "let_out" or hp.annual_rent_received > 0.0
    pre_const_annual_slice = hp.pre_construction_interest + (0.20 * hp.pre_construction_interest_total)

    let_out_nav = max(0.0, hp.annual_rent_received - hp.municipal_taxes_paid)
    let_out_std_30 = let_out_nav * 0.30 if hp.annual_rent_received > 0.0 else 0.0
    let_out_before_int = let_out_nav - let_out_std_30

    if is_let_out and hp.self_occupied_interest == 0.0:
        total_let_out_int = hp.let_out_interest + pre_const_annual_slice + hp.renovation_loan_interest
        self_occ_purchase_and_pre = 0.0
        self_occ_renov_capped = 0.0
    else:
        total_let_out_int = hp.let_out_interest + (pre_const_annual_slice if hp.annual_rent_received > 0 else 0.0)
        self_occ_purchase_and_pre = hp.self_occupied_interest + (
            pre_const_annual_slice if hp.annual_rent_received == 0 else 0.0
        )
        # First proviso to Sec 24(b): self-occupied repair/renovation loan interest capped at ₹30,000
        self_occ_renov_capped = min(hp.renovation_loan_interest, 30_000.0)

    self_occ_raw_eligible = self_occ_purchase_and_pre + self_occ_renov_capped

    if regime == "new":
        # u/s 115BAC(2): Self-occupied 24(b) interest NOT allowed;
        # Let-out interest IS allowed up to Net Annual Value after 30% deduction,
        # but net HP loss CANNOT be set off against other heads!
        self_occ_allowed = 0.0
        renov_allowed = 0.0
        let_out_int_allowed = min(let_out_before_int, total_let_out_int)
        net_hp_income = max(0.0, let_out_before_int - let_out_int_allowed)
        unabsorbed_hp_loss = max(0.0, total_let_out_int - let_out_before_int)
    else:
        self_occ_allowed = min(self_occ_raw_eligible, 200_000.0)
        renov_allowed = (
            min(hp.renovation_loan_interest, total_let_out_int)
            if (is_let_out and hp.self_occupied_interest == 0.0)
            else min(self_occ_renov_capped, max(0.0, 200_000.0 - min(200_000.0, self_occ_purchase_and_pre)))
        )
        let_out_int_allowed = total_let_out_int
        raw_hp_net = (let_out_before_int - let_out_int_allowed) - self_occ_allowed
        # Sec 71(3A): Inter-head HP loss set-off capped at ₹2,00,000; excess carried forward 8 AYs
        if raw_hp_net < -200_000.0:
            net_hp_income = -200_000.0
            unabsorbed_hp_loss = abs(raw_hp_net) - 200_000.0
        else:
            net_hp_income = raw_hp_net
            unabsorbed_hp_loss = 0.0

    # 3. Business / Profession (Presumptive 44ADA, 44AD, 44AE & Regular + 43B(h)/40(a)(ia)/40A(3) Add-backs)
    bp = inp.business_profession
    biz_kb = _get_in_biz_kb()
    pres_cfg = biz_kb.get("presumptive") or {}
    deemed_44ada = 0.0
    if bp.sec_44ada_gross_receipts > 0.0:
        min_44ada = bp.sec_44ada_gross_receipts * float((pres_cfg.get("sec_44ada") or {}).get("deemed_profit_rate", 0.50))
        deemed_44ada = (
            max(min_44ada, bp.sec_44ada_declared_profit)
            if bp.sec_44ada_declared_profit is not None
            else min_44ada
        )
    deemed_44ad = 0.0
    if bp.sec_44ad_digital_turnover > 0.0 or bp.sec_44ad_cash_turnover > 0.0:
        ad_cfg = pres_cfg.get("sec_44ad") or {}
        min_44ad = (
            bp.sec_44ad_digital_turnover * float(ad_cfg.get("digital_rate", 0.06))
            + bp.sec_44ad_cash_turnover * float(ad_cfg.get("cash_rate", 0.08))
        )
        deemed_44ad = (
            max(min_44ad, bp.sec_44ad_declared_profit)
            if bp.sec_44ad_declared_profit is not None
            else min_44ad
        )
    ae_cfg = pres_cfg.get("sec_44ae") or {}
    deemed_44ae = (
        bp.sec_44ae_heavy_vehicles * bp.sec_44ae_heavy_tonnage * float(ae_cfg.get("heavy_goods_per_ton_per_month", 1000)) * bp.sec_44ae_months
        + bp.sec_44ae_other_vehicles * float(ae_cfg.get("other_per_vehicle_per_month", 7500)) * bp.sec_44ae_months
    )
    tax_audit_44ab, gst_reg_req, _, business_addbacks = _evaluate_44ab_and_gst(bp, is_llp=False)
    net_business_income = max(0.0, deemed_44ada + deemed_44ad + deemed_44ae + bp.regular_business_profit + business_addbacks)

    # 4. Income from Other Sources
    os_in = inp.other_sources
    fam_pen_cap = (
        25_000.0 if (regime == "new" and ay in ("2025-26", "2026-27", "2027-28")) else 15_000.0
    )
    fam_pen_ded = min(os_in.family_pension / 3.0, fam_pen_cap) if os_in.family_pension > 0 else 0.0
    net_family_pension = max(0.0, os_in.family_pension - fam_pen_ded)
    # Foreign income is taxable in India if ROR (u/s 5(1)(c))
    taxable_foreign_inc = inp.flags.foreign_income if is_ror else 0.0
    normal_other_sources = (
        os_in.savings_interest
        + os_in.fd_interest
        + os_in.dividends
        + net_family_pension
        + os_in.other_income
        + taxable_foreign_inc
    )

    # 5. Capital Gains (Slab vs Special Rates + Loss Set-off + Sec 112 Real Estate Grandfathering + 115BBH VDA)
    cg = inp.capital_gains
    slab_cg_raw = cg.stcg_other + cg.debt_mf_50aa

    # Resolve pre/post July 23, 2024 buckets without double-counting if both summary & split fields are populated
    split_stcg = cg.stcg_111a_pre_23_jul_2024 + cg.stcg_111a_post_23_jul_2024
    extra_unsplit_stcg = max(0.0, cg.stcg_111a - split_stcg) if split_stcg > 0 else cg.stcg_111a

    split_ltcg = cg.ltcg_112a_pre_23_jul_2024 + cg.ltcg_112a_post_23_jul_2024
    extra_unsplit_ltcg = max(0.0, cg.ltcg_112a - split_ltcg) if split_ltcg > 0 else cg.ltcg_112a

    if ay == "2024-25":
        stcg_111a_15 = max(0.0, split_stcg + extra_unsplit_stcg)
        stcg_111a_20 = 0.0
        ltcg_112a_10 = max(0.0, split_ltcg + extra_unsplit_ltcg)
        ltcg_112a_125 = 0.0
        ltcg_112a_exempt_cap = 100_000.0
    elif ay == "2025-26":
        stcg_111a_15 = cg.stcg_111a_pre_23_jul_2024
        stcg_111a_20 = cg.stcg_111a_post_23_jul_2024 + extra_unsplit_stcg
        ltcg_112a_10 = cg.ltcg_112a_pre_23_jul_2024
        ltcg_112a_125 = cg.ltcg_112a_post_23_jul_2024 + extra_unsplit_ltcg
        ltcg_112a_exempt_cap = 125_000.0
    else:
        stcg_111a_15 = 0.0
        stcg_111a_20 = split_stcg + extra_unsplit_stcg
        ltcg_112a_10 = 0.0
        ltcg_112a_125 = split_ltcg + extra_unsplit_ltcg
        ltcg_112a_exempt_cap = 125_000.0

    # Real Estate LTCG u/s 112 (with CII indexation & July 23, 2024 resident grandfathering check)
    re = cg.real_estate_ltcg
    re_details: dict[str, Any] | None = None
    re_taxable_gain = 0.0
    re_effective_tax = 0.0
    if re.sale_price > 0.0:
        net_consideration = max(0.0, re.sale_price - re.transfer_expenses)
        sale_fy_str = re.sale_fy or fy
        cii_buy = _lookup_cii(re.purchase_fy)
        cii_sell = _lookup_cii(sale_fy_str)
        cii_imp = _lookup_cii(re.improvement_fy or re.purchase_fy)
        indexed_cost = re.purchase_cost * (cii_sell / cii_buy) if cii_buy > 0 else re.purchase_cost
        indexed_imp = re.improvement_cost * (cii_sell / cii_imp) if cii_imp > 0 else re.improvement_cost
        unindexed_gain = max(0.0, net_consideration - re.purchase_cost - re.improvement_cost)
        indexed_gain = max(0.0, net_consideration - indexed_cost - indexed_imp)

        if ay == "2024-25" or not re.sold_on_or_after_23_jul_2024:
            re_taxable_gain = indexed_gain
            re_effective_tax = indexed_gain * 0.20
            chosen_method = "20%_with_indexation"
            tax_125 = round_rupee(unindexed_gain * 0.125)
            tax_20_idx = round_rupee(indexed_gain * 0.20)
        elif is_resident and re.acquired_before_23_jul_2024:
            # Sec 112(1)(a) second proviso: Resident gets lower of 12.5% unindexed vs 20% indexed!
            tax_125_f = unindexed_gain * 0.125
            tax_20_idx_f = indexed_gain * 0.20
            tax_125 = round_rupee(tax_125_f)
            tax_20_idx = round_rupee(tax_20_idx_f)
            if tax_20_idx_f < tax_125_f:
                re_effective_tax = tax_20_idx_f
                re_taxable_gain = unindexed_gain  # statutory TI uses unindexed gain, tax Relief caps at 20% indexed!
                chosen_method = "20%_with_indexation_grandfathering"
            else:
                re_effective_tax = tax_125_f
                re_taxable_gain = unindexed_gain
                chosen_method = "12.5%_without_indexation"
        else:
            re_taxable_gain = unindexed_gain
            re_effective_tax = unindexed_gain * 0.125
            chosen_method = "12.5%_without_indexation"
            tax_125 = round_rupee(re_effective_tax)
            tax_20_idx = round_rupee(indexed_gain * 0.20)

        re_details = {
            "net_sale_consideration": round_rupee(net_consideration),
            "unindexed_cost": round_rupee(re.purchase_cost + re.improvement_cost),
            "indexed_cost": round_rupee(indexed_cost + indexed_imp),
            "purchase_cii": cii_buy,
            "sale_cii": cii_sell,
            "unindexed_gain": round_rupee(unindexed_gain),
            "indexed_gain": round_rupee(indexed_gain),
            "tax_at_12_5_pct_unindexed": tax_125,
            "tax_at_20_pct_indexed": tax_20_idx,
            "chosen_method": chosen_method,
            "selected_tax": round_rupee(re_effective_tax),
        }

    ltcg_112_20 = cg.ltcg_112_pre_23_jul_2024 + (cg.ltcg_112_other if ay == "2024-25" else 0.0)
    ltcg_112_125 = cg.ltcg_112_other if ay != "2024-25" else 0.0

    # Capital Loss Set-Off Rules (Sec 70 & 74):
    # - STCL can offset STCG (highest tax rate first: slab -> 20% -> 15%) AND LTCG (20% -> 12.5% -> 10%)
    # - LTCL can offset ONLY LTCG (never STCG!)
    # - VDA losses (115BBH) can NEVER offset anything, and nothing can offset VDA gains!
    rem_stcl = cg.stcl_setoff_or_bf + (abs(slab_cg_raw) if slab_cg_raw < 0 else 0.0)
    slab_cg_pos = max(0.0, slab_cg_raw)

    def _offset(gain: float, loss_pool: float) -> tuple[float, float]:
        used = min(gain, loss_pool)
        return gain - used, loss_pool - used

    slab_cg_pos, rem_stcl = _offset(slab_cg_pos, rem_stcl)
    stcg_111a_20, rem_stcl = _offset(stcg_111a_20, rem_stcl)
    stcg_111a_15, rem_stcl = _offset(stcg_111a_15, rem_stcl)

    rem_ltcl = cg.ltcl_setoff_or_bf
    for loss_kind in ("ltcl", "stcl"):
        pool = rem_ltcl if loss_kind == "ltcl" else rem_stcl
        ltcg_112_20, pool = _offset(ltcg_112_20, pool)
        ltcg_112_125, pool = _offset(ltcg_112_125, pool)
        if re_taxable_gain > 0 and pool > 0:
            used_re = min(re_taxable_gain, pool)
            ratio_left = (re_taxable_gain - used_re) / re_taxable_gain
            re_taxable_gain -= used_re
            re_effective_tax *= ratio_left
            pool -= used_re
        ltcg_112a_125, pool = _offset(ltcg_112a_125, pool)
        ltcg_112a_10, pool = _offset(ltcg_112a_10, pool)
        if loss_kind == "ltcl":
            rem_ltcl = pool
        else:
            rem_stcl = pool

    gross_normal_income = max(
        0.0,
        net_salary + net_hp_income + net_business_income + normal_other_sources + slab_cg_pos,
    )

    # 6. Chapter VI-A Deductions (cannot exceed gross_normal_income; never allowed against 111A/112A/112/115BBH!)
    ded = inp.deductions
    nps_sal_base = sal.basic_salary + sal.dearness_allowance
    if nps_sal_base <= 0.0 and gross_sal > 0.0:
        nps_sal_base = gross_sal

    is_govt = prof.employer_type in ("central_govt", "state_govt", "govt")
    if regime == "new":
        # New Regime allows Sec 80CCD(2) Employer NPS:
        # 14% for all employees in AY 2025-26+; 10% private / 14% govt in AY 2024-25
        nps_pct_cap = 0.14 if (ay != "2024-25" or is_govt) else 0.10
        d_80ccd_2 = min(ded.sec_80ccd_2, nps_sal_base * nps_pct_cap)
        d_80c = 0.0
        d_80ccd_1b = 0.0
        d_80d = 0.0
        d_80e = 0.0
        d_80eeb = 0.0
        d_80ee_80eea = 0.0
        d_80gg = 0.0
        d_80g = 0.0
        d_80tta = 0.0
        d_80ttb = 0.0
        d_other = 0.0
    else:
        nps_pct_cap = 0.14 if is_govt else 0.10
        d_80ccd_2 = min(ded.sec_80ccd_2, nps_sal_base * nps_pct_cap)
        d_80c = min(ded.sec_80c, 150_000.0)
        d_80ccd_1b = min(ded.sec_80ccd_1b, 50_000.0)
        self_80d_cap = 50_000.0 if prof.age >= 60 else 25_000.0
        parents_80d_cap = 50_000.0 if ded.parents_senior else 25_000.0
        d_80d = min(ded.sec_80d_self + ded.preventive_health_checkup, self_80d_cap) + min(
            ded.sec_80d_parents, parents_80d_cap
        )
        d_80e = ded.sec_80e
        d_80eeb = min(ded.sec_80eeb, 150_000.0)
        d_80ee_80eea = min(ded.sec_80ee_80eea, 150_000.0)
        d_80g = ded.sec_80g
        if is_resident and prof.age >= 60:
            eligible_int_ttb = os_in.savings_interest + os_in.fd_interest
            raw_ttb = ded.sec_80ttb if ded.sec_80ttb is not None else eligible_int_ttb
            d_80ttb = min(raw_ttb, eligible_int_ttb if eligible_int_ttb > 0 else raw_ttb, 50_000.0)
            d_80tta = 0.0
        else:
            raw_tta = ded.sec_80tta if ded.sec_80tta is not None else os_in.savings_interest
            cap_by_sav = os_in.savings_interest if os_in.savings_interest > 0 else raw_tta
            d_80tta = min(raw_tta, cap_by_sav, 10_000.0)
            d_80ttb = 0.0
        d_other = ded.sec_80dd_80u + ded.other_deductions

        # Automatic Section 80GG (Rent Paid when no HRA received and no self-occupied home property claim)
        ded_before_80gg = (
            d_80c + d_80ccd_1b + d_80ccd_2 + d_80d + d_80e + d_80eeb + d_80ee_80eea + d_80g + d_80tta + d_80ttb + d_other
        )
        adj_ti_80gg = max(0.0, gross_normal_income - min(gross_normal_income, ded_before_80gg))
        has_self_occ_property_claim = self_occ_raw_eligible > 0.0
        if sal.hra_received == 0.0 and not has_self_occ_property_claim:
            if sal.rent_paid > 0.0:
                computed_80gg = max(
                    0.0,
                    min(60_000.0, sal.rent_paid - 0.10 * adj_ti_80gg, 0.25 * adj_ti_80gg),
                )
                d_80gg = min(ded.sec_80gg, computed_80gg) if ded.sec_80gg is not None else computed_80gg
            elif ded.sec_80gg is not None and ded.sec_80gg > 0.0:
                d_80gg = min(ded.sec_80gg, 60_000.0, 0.25 * adj_ti_80gg)
            else:
                d_80gg = 0.0
        else:
            d_80gg = 0.0

    raw_total_deductions = (
        d_80c
        + d_80ccd_1b
        + d_80ccd_2
        + d_80d
        + d_80e
        + d_80eeb
        + d_80ee_80eea
        + d_80gg
        + d_80g
        + d_80tta
        + d_80ttb
        + d_other
    )
    allowed_deductions = min(gross_normal_income, raw_total_deductions)
    normal_taxable_unrounded = max(0.0, gross_normal_income - allowed_deductions)

    # 7. Resident Unexhausted Basic Exemption Shifting (Provisos to Sec 112, 112A, 111A — NEVER 115BBH/115BB!)
    unexhausted_basic = max(0.0, basic_exemption - normal_taxable_unrounded) if is_resident else 0.0

    adj_stcg_20 = stcg_111a_20
    adj_stcg_15 = stcg_111a_15
    adj_ltcg_112_20 = ltcg_112_20
    adj_ltcg_112_125 = ltcg_112_125
    adj_re_gain = re_taxable_gain
    adj_re_tax = re_effective_tax
    adj_ltcg_112a_125 = ltcg_112a_125
    adj_ltcg_112a_10 = ltcg_112a_10

    if unexhausted_basic > 0.0:
        # Shift against highest special-rate gains eligible for basic exemption shifting first
        adj_ltcg_112_20, unexhausted_basic = _offset(adj_ltcg_112_20, unexhausted_basic)
        adj_stcg_20, unexhausted_basic = _offset(adj_stcg_20, unexhausted_basic)
        if adj_re_gain > 0 and unexhausted_basic > 0:
            used_b = min(adj_re_gain, unexhausted_basic)
            ratio_b = (adj_re_gain - used_b) / adj_re_gain
            adj_re_gain -= used_b
            adj_re_tax *= ratio_b
            unexhausted_basic -= used_b
        adj_stcg_15, unexhausted_basic = _offset(adj_stcg_15, unexhausted_basic)
        adj_ltcg_112_125, unexhausted_basic = _offset(adj_ltcg_112_125, unexhausted_basic)
        adj_ltcg_112a_125, unexhausted_basic = _offset(adj_ltcg_112a_125, unexhausted_basic)
        adj_ltcg_112a_10, unexhausted_basic = _offset(adj_ltcg_112a_10, unexhausted_basic)

    # Apply ₹1.25L (or ₹1L in AY 24-25) Sec 112A exemption (against 12.5% bucket first, then 10%)
    rem_112a_exempt = ltcg_112a_exempt_cap
    taxable_112a_125, rem_112a_exempt = _offset(adj_ltcg_112a_125, rem_112a_exempt)
    taxable_112a_10, rem_112a_exempt = _offset(adj_ltcg_112a_10, rem_112a_exempt)
    used_112a_exemption = ltcg_112a_exempt_cap - rem_112a_exempt

    # VDA / Crypto u/s 115BBH: flat 30%, ZERO deductions, ZERO basic exemption, ZERO loss set-off!
    vda_gain = cg.vda_crypto_gains
    vda_tax = vda_gain * 0.30
    lottery_gain = os_in.lottery_winnings_115bb
    lottery_tax = lottery_gain * 0.30

    tax_stcg_111a = adj_stcg_20 * 0.20 + adj_stcg_15 * 0.15
    tax_ltcg_112a = taxable_112a_125 * 0.125 + taxable_112a_10 * 0.10
    tax_ltcg_112 = adj_ltcg_112_20 * 0.20 + adj_ltcg_112_125 * 0.125 + adj_re_tax

    special_rate_income_total = (
        stcg_111a_20
        + stcg_111a_15
        + ltcg_112a_125
        + ltcg_112a_10
        + ltcg_112_20
        + ltcg_112_125
        + re_taxable_gain
        + vda_gain
        + lottery_gain
    )
    special_rate_taxable_after_112a_exempt = max(0.0, special_rate_income_total - used_112a_exemption)
    tax_on_special_income = tax_stcg_111a + tax_ltcg_112a + tax_ltcg_112 + vda_tax + lottery_tax

    normal_taxable_income = float(round_288(normal_taxable_unrounded))
    total_taxable_income = float(round_288(normal_taxable_unrounded + special_rate_taxable_after_112a_exempt))

    # 8. Normal Slab Tax (with Agricultural Partial Integration if applicable)
    _, slab_breakdown = compute_slab_tax(normal_taxable_income, slabs)
    tax_on_normal_income = _compute_agricultural_partial_integration(
        normal_taxable_income,
        os_in.agricultural_income,
        slabs,
    )

    gross_tax_before_rebate = tax_on_normal_income + tax_on_special_income

    # 9. Section 87A Rebate & Exact Marginal Relief
    # CRUCIAL: Resident individuals ONLY; NEVER applies to special-rate incomes (111A, 112A, 112, 115BBH, 115BB)!
    rebate_87a = 0.0
    marginal_relief_87a = 0.0
    if is_resident:
        if regime == "new":
            if ay in ("2026-27", "2027-28"):
                rebate_limit_inc = 1_200_000.0
                rebate_max = 60_000.0
            else:
                rebate_limit_inc = 700_000.0
                rebate_max = 25_000.0

            if normal_taxable_income <= rebate_limit_inc:
                rebate_87a = min(tax_on_normal_income, rebate_max)
            else:
                excess_normal = normal_taxable_income - rebate_limit_inc
                if tax_on_normal_income > excess_normal:
                    marginal_relief_87a = tax_on_normal_income - excess_normal
        else:
            # Old Regime: total taxable income <= ₹5,00,000, max rebate ₹12,500 on normal tax, no marginal relief
            if total_taxable_income <= 500_000.0:
                rebate_87a = min(tax_on_normal_income, 12_500.0)

    normal_tax_after_rebate = max(0.0, tax_on_normal_income - rebate_87a - marginal_relief_87a)
    tax_after_rebate = normal_tax_after_rebate + tax_on_special_income

    # 10. Surcharge & Surcharge Marginal Relief (15% cap on 111A, 112A, 112, and dividends)
    dividend_share_of_normal_tax = (
        normal_tax_after_rebate * min(1.0, os_in.dividends / normal_taxable_income)
        if normal_taxable_income > 0.0 and os_in.dividends > 0.0
        else 0.0
    )
    capped_15_income = (
        adj_stcg_20
        + adj_stcg_15
        + taxable_112a_125
        + taxable_112a_10
        + adj_ltcg_112_20
        + adj_ltcg_112_125
        + adj_re_gain
        + os_in.dividends
    )
    capped_15_tax = tax_stcg_111a + tax_ltcg_112a + tax_ltcg_112 + dividend_share_of_normal_tax

    surcharge, surcharge_mr, surcharge_rate_pct = _compute_surcharge_with_marginal_relief(
        normal_income=normal_taxable_income,
        special_income=special_rate_taxable_after_112a_exempt,
        tax_after_rebate=tax_after_rebate,
        capped_15_income=capped_15_income,
        capped_15_tax=capped_15_tax,
        slabs=slabs,
        regime=regime,
    )

    # 11. 4% Health & Education Cess + Sec 288B Rounding
    cess = (tax_after_rebate + surcharge) * 0.04
    total_tax_liability = float(round_288(tax_after_rebate + surcharge + cess))

    # 12. Interest (234A/B/C), Late Fee (234F), Advance Tax Schedule & Net Payable / Refund
    has_presumptive_only = (
        (deemed_44ada > 0 or deemed_44ad > 0)
        and bp.regular_business_profit <= 0
        and net_salary == 0
        and special_rate_income_total == 0
    )
    interest_and_fees, adv_schedule = _compute_interest_and_late_fees(
        ay=ay,
        total_tax_liability=total_tax_liability,
        total_taxable_income=total_taxable_income,
        basic_exemption=basic_exemption,
        inp=inp,
        has_presumptive_only=has_presumptive_only,
        force_interest=force_interest,
    )

    tp = inp.taxes_paid
    q_sum = tp.advance_tax_q1 + tp.advance_tax_q2 + tp.advance_tax_q3 + tp.advance_tax_q4
    adv_paid = max(tp.advance_tax_paid, q_sum)
    taxes_paid_excl_ftc = tp.tds_salary + tp.tds_other + tp.tcs + adv_paid + tp.self_assessment_tax_paid
    ftc_allowed = min(total_tax_liability, tp.foreign_tax_credit_67) if is_ror else 0.0

    gross_obligation = total_tax_liability + interest_and_fees["total_interest_and_fees"]
    total_credits = taxes_paid_excl_ftc + ftc_allowed

    net_payable = round_288(max(0.0, gross_obligation - total_credits))
    # FTC cannot generate cash refund beyond taxes actually paid in India
    refundable_excess = max(0.0, taxes_paid_excl_ftc - max(0.0, gross_obligation - ftc_allowed))
    refund_due = round_288(refundable_excess)

    gross_total_income = gross_normal_income + special_rate_income_total
    exemptions_total = hra_exempt + other_sal_exempt + prof_tax_allowed + fam_pen_ded + used_112a_exemption
    eff_rate = (
        round((total_tax_liability / (gross_total_income + std_ded + exemptions_total)) * 100.0, 2)
        if (gross_total_income + std_ded + exemptions_total) > 0
        else 0.0
    )

    deductions_breakdown = {
        "sec_80c": round_rupee(d_80c),
        "sec_80ccd_1b": round_rupee(d_80ccd_1b),
        "sec_80ccd_2": round_rupee(d_80ccd_2),
        "sec_80d": round_rupee(d_80d),
        "sec_80e": round_rupee(d_80e),
        "sec_80eeb": round_rupee(d_80eeb),
        "sec_80ee_80eea": round_rupee(d_80ee_80eea),
        "sec_80gg": round_rupee(d_80gg),
        "sec_80g": round_rupee(d_80g),
        "sec_80tta": round_rupee(d_80tta),
        "sec_80ttb": round_rupee(d_80ttb),
        "other": round_rupee(d_other),
        "total_deductions": round_rupee(allowed_deductions),
    }

    return {
        "regime": regime,
        "gross_total_income": round_rupee(gross_total_income),
        "exemptions_total": round_rupee(exemptions_total),
        "standard_deduction": round_rupee(std_ded),
        "chapter_via_deductions": round_rupee(allowed_deductions),
        "income_heads": {
            "salary": round_rupee(net_salary),
            "house_property": int(round(net_hp_income)),
            "business_profession": round_rupee(net_business_income),
            "capital_gains_normal": round_rupee(slab_cg_pos),
            "capital_gains_special": round_rupee(special_rate_taxable_after_112a_exempt),
            "other_sources": round_rupee(normal_other_sources),
        },
        "salary_breakdown": {
            "gross_salary": round_rupee(gross_sal),
            "standard_deduction": round_rupee(std_ded),
            "hra_exemption": round_rupee(hra_exempt),
            "professional_tax": round_rupee(prof_tax_allowed),
            "other_exemptions": round_rupee(other_sal_exempt),
            "net_salary": round_rupee(net_salary),
        },
        "house_property_breakdown": {
            "self_occupied_interest_allowed": round_rupee(self_occ_allowed),
            "pre_construction_annual_slice": round_rupee(pre_const_annual_slice),
            "renovation_interest_allowed": round_rupee(renov_allowed),
            "let_out_nav": round_rupee(let_out_nav),
            "standard_deduction_30pct": round_rupee(let_out_std_30),
            "let_out_interest_allowed": round_rupee(let_out_int_allowed),
            "net_hp_income": int(round(net_hp_income)),
            "unabsorbed_hp_loss_carried_forward": round_rupee(unabsorbed_hp_loss),
        },
        "business_breakdown": {
            "sec_44ada_deemed_profit": round_rupee(deemed_44ada),
            "sec_44ad_deemed_profit": round_rupee(deemed_44ad),
            "sec_44ae_deemed_profit": round_rupee(deemed_44ae),
            "business_addbacks_43bh_40a": round_rupee(business_addbacks),
            "regular_business_profit": int(round(bp.regular_business_profit)),
            "net_business_income": round_rupee(net_business_income),
        },
        "tax_audit_required_44ab": tax_audit_44ab,
        "gst_registration_required": gst_reg_req,
        "capital_gains_breakdown": {
            "stcg_111a_taxable": round_rupee(adj_stcg_15 + adj_stcg_20),
            "stcg_111a_tax": round_rupee(tax_stcg_111a),
            "ltcg_112a_gross": round_rupee(ltcg_112a_10 + ltcg_112a_125),
            "ltcg_112a_exemption": round_rupee(used_112a_exemption),
            "ltcg_112a_taxable": round_rupee(taxable_112a_10 + taxable_112a_125),
            "ltcg_112a_tax": round_rupee(tax_ltcg_112a),
            "ltcg_112_other_taxable": round_rupee(adj_ltcg_112_125 + adj_ltcg_112_20),
            "real_estate_ltcg": re_details,
            "ltcg_112_total_tax": round_rupee(tax_ltcg_112),
            "slab_rate_cg_50aa_and_other": round_rupee(slab_cg_pos),
            "vda_115bbh_gains": round_rupee(vda_gain),
            "vda_115bbh_disallowed_losses": round_rupee(cg.vda_crypto_losses),
            "vda_115bbh_tax": round_rupee(vda_tax),
            "unabsorbed_stcl_cf": round_rupee(rem_stcl),
            "unabsorbed_ltcl_cf": round_rupee(rem_ltcl),
        },
        "deductions_breakdown": deductions_breakdown,
        "deduction_breakdown": deductions_breakdown,
        "normal_taxable_income": int(normal_taxable_income),
        "special_rate_taxable_income": round_rupee(special_rate_taxable_after_112a_exempt),
        "special_rate_income": round_rupee(special_rate_taxable_after_112a_exempt),
        "total_taxable_income": int(total_taxable_income),
        "slab_breakdown": slab_breakdown,
        "tax_on_normal_income": round_rupee(tax_on_normal_income),
        "slab_tax": round_rupee(tax_on_normal_income),
        "tax_on_special_income": round_rupee(tax_on_special_income),
        "special_rate_tax": round_rupee(tax_on_special_income),
        "gross_tax_before_rebate": round_rupee(gross_tax_before_rebate),
        "rebate_87a": round_rupee(rebate_87a),
        "marginal_relief_87a": round_rupee(marginal_relief_87a),
        "marginal_relief": round_rupee(marginal_relief_87a),
        "tax_after_rebate": round_rupee(tax_after_rebate),
        "surcharge": round_rupee(surcharge),
        "surcharge_marginal_relief": round_rupee(surcharge_mr),
        "surcharge_rate_applied_pct": surcharge_rate_pct,
        "health_and_education_cess": round_rupee(cess),
        "cess": round_rupee(cess),
        "total_tax_liability": int(total_tax_liability),
        "interest_and_fees": interest_and_fees,
        "foreign_tax_credit": round_rupee(ftc_allowed),
        "taxes_paid_total": round_rupee(taxes_paid_excl_ftc),
        "net_tax_payable": int(net_payable),
        "refund_due": int(refund_due),
        "effective_tax_rate_pct": eff_rate,
        "_advance_schedule": adv_schedule,
    }


def select_itr_form(inp: IndiaTaxCalculationInput, best_res: dict[str, Any]) -> dict[str, Any]:
    """Deterministically recommend exact ITR form (`ITR-1`, `ITR-2`, `ITR-3`, `ITR-4`) with reasons."""
    bp = inp.business_profession
    cg = inp.capital_gains
    hp = inp.house_property
    flags = inp.flags
    prof = inp.taxpayer_profile
    total_ti = best_res["total_taxable_income"]
    ent_norm = (bp.entity_type or prof.entity_type or "individual").strip().lower()

    if ent_norm in ("company", "domestic_company"):
        return {
            "form": "ITR-6",
            "recommended": "ITR-6",
            "title": "ITR-6 (Domestic Company Income Tax Return)",
            "reasons": ["Domestic company entities file ITR-6 (Form 10-IC required for Sec 115BAA / Form 10-ID for Sec 115BAB)."],
            "disqualifiers_triggered": [],
            "disqualified_forms": {},
        }
    if ent_norm in ("partnership_firm", "partnership", "firm_llp", "llp"):
        return {
            "form": "ITR-5",
            "recommended": "ITR-5",
            "title": "ITR-5 (Partnership Firm & LLP Income Tax Return)",
            "reasons": ["Partnership Firms and LLPs file ITR-5 (LLPs are prohibited from presumptive Sec 44AD/44ADA ITR-4)."],
            "disqualifiers_triggered": [],
            "disqualified_forms": {},
        }

    has_presumptive = (
        bp.sec_44ada_gross_receipts > 0.0
        or bp.sec_44ad_digital_turnover > 0.0
        or bp.sec_44ad_cash_turnover > 0.0
        or bp.sec_44ae_heavy_vehicles > 0
        or bp.sec_44ae_other_vehicles > 0
    )
    has_regular_biz = (
        bp.regular_business_profit != 0.0 or bp.has_intraday_or_fno or bp.is_partner_in_firm or bp.turnover > 0.0
    )
    split_ltcg_total = cg.ltcg_112a_pre_23_jul_2024 + cg.ltcg_112a_post_23_jul_2024
    total_112a = max(cg.ltcg_112a, split_ltcg_total)
    has_non_exempt_cg = (
        cg.stcg_111a > 0
        or cg.stcg_111a_pre_23_jul_2024 > 0
        or cg.stcg_111a_post_23_jul_2024 > 0
        or cg.stcg_other != 0
        or cg.debt_mf_50aa != 0
        or cg.ltcg_112_other > 0
        or cg.ltcg_112_pre_23_jul_2024 > 0
        or cg.real_estate_ltcg.sale_price > 0
        or cg.vda_crypto_gains > 0
        or cg.stcl_setoff_or_bf > 0
        or cg.ltcl_setoff_or_bf > 0
        or (inp.assessment_year == "2024-25" and total_112a > 0)
        or (inp.assessment_year != "2024-25" and total_112a > 125_000.0)
    )
    has_any_cg = has_non_exempt_cg
    multi_hp = hp.property_count > 1 or (
        hp.self_occupied_interest > 0 and hp.annual_rent_received > 0
    )
    ada_limit = 7_500_000.0 if bp.sec_44ada_cash_pct <= 5.0 else 5_000_000.0
    ad_total = bp.sec_44ad_digital_turnover + bp.sec_44ad_cash_turnover
    ad_cash_pct = (bp.sec_44ad_cash_turnover / ad_total) if ad_total > 0.0 else 0.0
    ad_limit = 30_000_000.0 if ad_cash_pct <= 0.05 else 20_000_000.0

    disq_itr1: list[str] = []
    disq_itr4: list[str] = []

    if prof.residential_status != "ROR":
        msg = f"Taxpayer residential status is {prof.residential_status} (only ROR can file ITR-1/ITR-4)."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if total_ti > 5_000_000:
        msg = "Total taxable income exceeds ₹50,00,000."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if has_any_cg:
        msg = "Has Capital Gains / Losses / VDA (Crypto) income."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if flags.has_foreign_assets or flags.foreign_income > 0:
        msg = "Holds foreign assets (e.g., US RSUs/foreign bank account) or foreign-source income requiring Schedule FA/FSI."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if multi_hp:
        msg = "Income/loss from more than one house property."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if flags.is_director or flags.holds_unlisted_equity:
        msg = "Director in a company or holds unlisted equity shares."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if inp.other_sources.agricultural_income > 5_000:
        msg = "Agricultural income exceeds ₹5,000."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if inp.other_sources.lottery_winnings_115bb > 0:
        msg = "Has lottery/horse-race winnings u/s 115BB."
        disq_itr1.append(msg)
        disq_itr4.append(msg)
    if has_presumptive or has_regular_biz:
        disq_itr1.append("Has business or professional income.")
    if bp.sec_44ada_gross_receipts > ada_limit:
        disq_itr4.append("Professional gross receipts exceed Section 44ADA presumptive limit.")
    if ad_total > ad_limit:
        disq_itr4.append(
            f"Business turnover ₹{ad_total:,.0f} exceeds Section 44AD presumptive limit "
            f"(₹{ad_limit / 10_000_000:.0f} Cr; cash receipts {ad_cash_pct * 100:.1f}%)."
        )

    reasons: list[str] = []
    if has_regular_biz or (has_presumptive and len(disq_itr4) > 0):
        form = "ITR-3"
        title = "ITR-3 (Individuals & HUFs having Income from Profits and Gains of Business or Profession)"
        if bp.has_intraday_or_fno:
            reasons.append("Intraday equity / Futures & Options (F&O) trading requires ITR-3.")
        if bp.is_partner_in_firm:
            reasons.append("Partner in a partnership firm/LLP requires ITR-3.")
        if bp.regular_business_profit != 0:
            reasons.append("Regular non-presumptive business/profession income requires ITR-3.")
        if has_presumptive and disq_itr4:
            reasons.extend(disq_itr4)
    elif has_presumptive:
        form = "ITR-4"
        title = "ITR-4 Sugam (Presumptive Business/Profession u/s 44ADA / 44AD up to ₹50L Total Income)"
        if bp.sec_44ada_gross_receipts > 0:
            reasons.append("Eligible professional income u/s 44ADA (50% presumptive taxation).")
        if ad_total > 0:
            reasons.append("Eligible small business turnover u/s 44AD (6% digital / 8% cash presumptive taxation).")
        reasons.append("ROR resident with total income within ₹50,00,000 and no ITR-4 disqualifiers.")
    elif len(disq_itr1) > 0:
        form = "ITR-2"
        title = "ITR-2 (Individuals & HUFs with Capital Gains, Foreign Assets, NRI/RNOR, or Income > ₹50L)"
        reasons.extend(disq_itr1)
    else:
        form = "ITR-1"
        title = "ITR-1 Sahaj (Resident ROR Individuals with Salary, 1 House Property & Other Sources up to ₹50L)"
        reasons.append("Resident (ROR) individual with total taxable income up to ₹50,00,000.")
        reasons.append("No Capital Gains, Business/Profession income, or Foreign Assets.")

    return {
        "form": form,
        "recommended": form,
        "title": title,
        "reasons": reasons,
        "disqualifiers_triggered": disq_itr1 if form != "ITR-1" else [],
        "disqualified_forms": {
            k: v
            for k, v in [("ITR-1", disq_itr1), ("ITR-4", disq_itr4)]
            if v and k != form
        },
    }


def _build_explanations(
    inp: IndiaTaxCalculationInput,
    new_res: dict[str, Any],
    old_res: dict[str, Any],
) -> list[dict[str, Any]]:
    """Build beginner-friendly ELI5 line-item explanations across New & Old Regimes."""
    items: list[dict[str, Any]] = []
    ay = inp.assessment_year

    if inp.salary.gross_salary > 0:
        items.append(
            {
                "id": "standard_deduction",
                "head": "Salary",
                "section": "Section 16(ia)",
                "label": "Standard Deduction on Salary",
                "amount_new": new_res["standard_deduction"],
                "amount_old": old_res["standard_deduction"],
                "eli5": (
                    f"Automatic flat deduction from salary requiring zero receipts: "
                    f"₹{new_res['standard_deduction']:,} in New Regime vs ₹{old_res['standard_deduction']:,} in Old Regime ({ay})."
                ),
                "plain_english": (
                    f"Flat deduction from gross salary: ₹{new_res['standard_deduction']:,} (New) vs ₹{old_res['standard_deduction']:,} (Old)."
                ),
            }
        )
    if old_res["salary_breakdown"]["hra_exemption"] > 0:
        items.append(
            {
                "id": "hra_10_13a",
                "head": "Salary",
                "section": "Section 10(13A)",
                "label": "House Rent Allowance (HRA) Exemption",
                "amount_new": 0,
                "amount_old": old_res["salary_breakdown"]["hra_exemption"],
                "eli5": "Exempts the lowest of actual HRA, rent minus 10% of Basic+DA, or 50% (metro)/40% (non-metro) of Basic+DA in Old Regime only.",
                "plain_english": f"HRA exemption saves tax on ₹{old_res['salary_breakdown']['hra_exemption']:,} in Old Regime (₹0 in New Regime).",
            }
        )
    old_hp = old_res["house_property_breakdown"]
    new_hp = new_res["house_property_breakdown"]
    if old_res["salary_breakdown"]["hra_exemption"] > 0 and (
        old_hp["self_occupied_interest_allowed"] > 0 or old_hp["let_out_interest_allowed"] > 0
    ):
        items.append(
            {
                "id": "hra_plus_homeloan_stack",
                "head": "Salary + House Property",
                "section": "Section 10(13A) + Section 24(b)",
                "label": "Simultaneous Rent (HRA) + Home Loan Interest Stack",
                "amount_new": new_hp["let_out_interest_allowed"],
                "amount_old": old_res["salary_breakdown"]["hra_exemption"]
                + old_hp["self_occupied_interest_allowed"]
                + old_hp["let_out_interest_allowed"],
                "eli5": "100% legally permitted! There is no restriction against claiming HRA u/s 10(13A) for a rented home near work while also claiming Sec 24(b) Home Loan interest (+ 80C principal) on a property in another city, let-out flat, or family-occupied home.",
                "plain_english": "Both HRA rent exemption and Section 24(b) home loan interest are stacked together in Old Regime (and Let-Out interest reduces rental income in New Regime too).",
            }
        )
    if old_res["deductions_breakdown"]["sec_80gg"] > 0:
        items.append(
            {
                "id": "sec_80gg_rent",
                "head": "Deductions",
                "section": "Section 80GG",
                "label": "Rent Deduction Without HRA (Section 80GG)",
                "amount_new": 0,
                "amount_old": old_res["deductions_breakdown"]["sec_80gg"],
                "eli5": "Automatically unlocked when paying rent without receiving HRA from an employer (and owning no self-occupied house): lowest of ₹5,000/month (₹60,000/yr), rent minus 10% of adjusted total income, or 25% of adjusted total income (Form 10BA required).",
                "plain_english": f"Auto Section 80GG rent deduction of ₹{old_res['deductions_breakdown']['sec_80gg']:,} applied in Old Regime.",
            }
        )
    old_ded_b = old_res["deductions_breakdown"]
    if (
        old_ded_b["sec_80e"] > 0
        or old_ded_b["sec_80eeb"] > 0
        or old_ded_b["sec_80ee_80eea"] > 0
        or old_hp["renovation_interest_allowed"] > 0
        or old_hp["pre_construction_annual_slice"] > 0
    ):
        loan_total_old = (
            old_ded_b["sec_80e"]
            + old_ded_b["sec_80eeb"]
            + old_ded_b["sec_80ee_80eea"]
            + old_hp["renovation_interest_allowed"]
        )
        items.append(
            {
                "id": "loans_and_emis_shield",
                "head": "Loans & House Property",
                "section": "Sec 80E / 80EEB / 80EEA / 24(b)",
                "label": "Education, EV, Affordable Housing & Renovation Loan Deductions",
                "amount_new": 0,
                "amount_old": loan_total_old,
                "eli5": "Education loan interest u/s 80E is 100% uncapped for 8 years; EV loan u/s 80EEB & first-time buyer u/s 80EEA each allow up to ₹1.5L; personal/top-up loans used for home repair qualify up to ₹30,000 u/s 24(b); pre-construction interest is allowed at 1/5th (20%) per year.",
                "plain_english": f"Additional loan interest deductions in Old Regime: 80E ₹{old_ded_b['sec_80e']:,}, 80EEB EV ₹{old_ded_b['sec_80eeb']:,}, 80EE/80EEA ₹{old_ded_b['sec_80ee_80eea']:,}, Renovation 24(b) ₹{old_hp['renovation_interest_allowed']:,}.",
            }
        )
    if new_res["deductions_breakdown"]["sec_80ccd_2"] > 0 or old_res["deductions_breakdown"]["sec_80ccd_2"] > 0:
        items.append(
            {
                "id": "employer_nps_80ccd2",
                "head": "Deductions",
                "section": "Section 80CCD(2)",
                "label": "Employer NPS Contribution (Allowed in BOTH Regimes!)",
                "amount_new": new_res["deductions_breakdown"]["sec_80ccd_2"],
                "amount_old": old_res["deductions_breakdown"]["sec_80ccd_2"],
                "eli5": "Hidden gem of the New Regime: Employer contribution up to 14% of Basic+DA is deductible even under Section 115BAC!",
                "plain_english": f"Deductible Employer NPS: ₹{new_res['deductions_breakdown']['sec_80ccd_2']:,} (New, 14% cap) vs ₹{old_res['deductions_breakdown']['sec_80ccd_2']:,} (Old).",
            }
        )
    if new_res["rebate_87a"] > 0 or old_res["rebate_87a"] > 0 or new_res["marginal_relief_87a"] > 0:
        items.append(
            {
                "id": "rebate_87a",
                "head": "Tax Rebate",
                "section": "Section 87A",
                "label": "Section 87A Tax Rebate & Marginal Relief",
                "amount_new": new_res["rebate_87a"] + new_res["marginal_relief_87a"],
                "amount_old": old_res["rebate_87a"],
                "eli5": "Wipes out normal slab tax up to the rebate threshold (₹12L in AY 2026-27+ New Regime) and caps extra tax just above ₹12L via Marginal Relief. Special-rate Capital Gains & Crypto never get 87A rebate.",
                "plain_english": f"Rebate + Marginal Relief reduces New Regime tax by ₹{new_res['rebate_87a'] + new_res['marginal_relief_87a']:,}.",
            }
        )
    cg_b = new_res["capital_gains_breakdown"]
    if cg_b["vda_115bbh_gains"] > 0 or cg_b["vda_115bbh_disallowed_losses"] > 0:
        items.append(
            {
                "id": "vda_115bbh",
                "head": "Capital Gains / VDA",
                "section": "Section 115BBH",
                "label": "Crypto / Virtual Digital Assets (Flat 30%)",
                "amount_new": cg_b["vda_115bbh_tax"],
                "amount_old": cg_b["vda_115bbh_tax"],
                "eli5": "Crypto profits are taxed at a flat 30% + 4% cess. Crypto losses cannot offset crypto gains or salary, and Section 87A rebate does not apply.",
                "plain_english": f"VDA tax ₹{cg_b['vda_115bbh_tax']:,} on ₹{cg_b['vda_115bbh_gains']:,} gain (disallowed VDA losses: ₹{cg_b['vda_115bbh_disallowed_losses']:,}).",
            }
        )
    if cg_b["real_estate_ltcg"] is not None:
        re_d = cg_b["real_estate_ltcg"]
        items.append(
            {
                "id": "property_112_grandfathering",
                "head": "Capital Gains",
                "section": "Section 112",
                "label": "Real Estate LTCG Indexation Grandfathering Check",
                "amount_new": re_d["selected_tax"],
                "amount_old": re_d["selected_tax"],
                "eli5": f"Compared 12.5% without indexation (₹{re_d['tax_at_12_5_pct_unindexed']:,}) vs 20% with CII indexation (₹{re_d['tax_at_20_pct_indexed']:,}) and picked {re_d['chosen_method']}!",
                "plain_english": f"Property LTCG tax ₹{re_d['selected_tax']:,} via {re_d['chosen_method']}.",
            }
        )
    if len(items) < 3:
        if new_res["business_breakdown"]["net_business_income"] > 0 or inp.business_profession.turnover > 0:
            bp_b = new_res["business_breakdown"]
            items.append(
                {
                    "id": "in_business_presumptive_44ad_44ada",
                    "head": "Business & Profession",
                    "section": "Sections 44AD / 44ADA / 44AE / 44AB",
                    "label": "Business Income, Presumptive Rates & 44AB Audit Check",
                    "amount_new": bp_b["net_business_income"],
                    "amount_old": bp_b["net_business_income"],
                    "eli5": (
                        f"Net business income is ₹{bp_b['net_business_income']:,} "
                        f"(44ADA: ₹{bp_b['sec_44ada_deemed_profit']:,}, 44AD: ₹{bp_b['sec_44ad_deemed_profit']:,}, "
                        f"44AE: ₹{bp_b['sec_44ae_deemed_profit']:,}, add-backs: ₹{bp_b['business_addbacks_43bh_40a']:,}). "
                        f"Sec 44AB Tax Audit required: {'Yes' if new_res.get('tax_audit_required_44ab') else 'No'}."
                    ),
                    "plain_english": f"Business taxable profit ₹{bp_b['net_business_income']:,}; Tax Audit 44AB: {new_res.get('tax_audit_required_44ab')}.",
                }
            )
        items.append(
            {
                "id": "in_slab_and_cess_summary",
                "head": "Tax Computation",
                "section": "Section 115BAC / Finance Act",
                "label": "Slab Tax, Surcharge & 4% Health & Education Cess",
                "amount_new": new_res["total_tax_liability"],
                "amount_old": old_res["total_tax_liability"],
                "eli5": (
                    f"New Regime tax on ₹{new_res['total_taxable_income']:,} is ₹{new_res['total_tax_liability']:,} "
                    f"(slab tax ₹{new_res['slab_tax']:,} + special ₹{new_res['special_rate_tax']:,} + cess ₹{new_res['cess']:,}) "
                    f"vs ₹{old_res['total_tax_liability']:,} in Old Regime."
                ),
                "plain_english": f"Total tax: ₹{new_res['total_tax_liability']:,} (New) vs ₹{old_res['total_tax_liability']:,} (Old).",
            }
        )
        if len(items) < 3:
            items.append(
                {
                    "id": "in_advance_tax_208",
                    "head": "Compliance",
                    "section": "Sections 208 & 234B/C",
                    "label": "Advance Tax & TDS Reconciliation",
                    "amount_new": new_res["taxes_paid_total"],
                    "amount_old": new_res["net_tax_payable"],
                    "eli5": (
                        f"Total taxes paid/TDS credited: ₹{new_res['taxes_paid_total']:,}. "
                        f"Net payable: ₹{new_res['net_tax_payable']:,} | Refund due: ₹{new_res['refund_due']:,}."
                    ),
                    "plain_english": f"Taxes paid ₹{new_res['taxes_paid_total']:,}, balance payable ₹{new_res['net_tax_payable']:,}.",
                }
            )
    return items


def _compute_corporate_surcharge(base_tax: float, profit: float, r_1_to_10: float = 0.07, r_gt_10: float = 0.12) -> tuple[float, float, float]:
    if profit <= 10_000_000.0 or base_tax <= 0.0:
        return 0.0, 0.0, 0.0
    rate = r_1_to_10 if profit <= 100_000_000.0 else r_gt_10
    raw_sur = base_tax * rate
    thresh = 10_000_000.0 if profit <= 100_000_000.0 else 100_000_000.0
    excess = profit - thresh
    tax_at_t = base_tax * (thresh / profit) if profit > 0 else 0.0
    sur_at_t = tax_at_t * (r_1_to_10 if thresh == 100_000_000.0 else 0.0)
    max_total = tax_at_t + sur_at_t + excess
    if base_tax + raw_sur > max_total:
        relief = (base_tax + raw_sur) - max_total
        return max(0.0, raw_sur - relief), relief, round(rate * 100, 2)
    return raw_sur, 0.0, round(rate * 100, 2)


def _calculate_domestic_company(inp: IndiaTaxCalculationInput) -> dict[str, Any]:
    bp = inp.business_profession
    biz_kb = _get_in_biz_kb()
    co_cfg = biz_kb.get("domestic_company") or {}
    tax_audit_44ab, gst_reg_req, _, business_addbacks = _evaluate_44ab_and_gst(bp, is_llp=False)
    profit = max(0.0, bp.regular_business_profit + business_addbacks)
    book_profit = max(0.0, bp.book_profit if bp.book_profit is not None else profit)

    tp = inp.taxes_paid
    q_sum = tp.advance_tax_q1 + tp.advance_tax_q2 + tp.advance_tax_q3 + tp.advance_tax_q4
    adv_paid = max(tp.advance_tax_paid, q_sum)
    taxes_paid = round_rupee(tp.tds_salary + tp.tds_other + tp.tcs + adv_paid + tp.self_assessment_tax_paid)

    def _build_corp_res(regime_name: str, rate: float, fixed_surcharge_rate: float | None, use_mat: bool) -> dict[str, Any]:
        base_tax = profit * rate
        if fixed_surcharge_rate is not None:
            sur = base_tax * fixed_surcharge_rate
            sur_mr = 0.0
            sur_pct = round(fixed_surcharge_rate * 100.0, 2)
        else:
            norm_cfg = co_cfg.get("normal") or {}
            sur, sur_mr, sur_pct = _compute_corporate_surcharge(
                base_tax,
                profit,
                float(norm_cfg.get("surcharge_1cr_to_10cr", 0.07)),
                float(norm_cfg.get("surcharge_above_10cr", 0.12)),
            )
        reg_cess = (base_tax + sur) * 0.04
        reg_total = float(round_288(base_tax + sur + reg_cess))

        mat_applied = False
        mat_tax = 0.0
        final_base = base_tax
        final_sur = sur
        final_cess = reg_cess
        final_total = reg_total
        if use_mat and book_profit > 0.0:
            mat_rate = float((co_cfg.get("normal") or {}).get("mat_rate_115jb", 0.15))
            mat_base = book_profit * mat_rate
            mat_sur, _, _ = _compute_corporate_surcharge(mat_base, book_profit)
            mat_cess = (mat_base + mat_sur) * 0.04
            mat_total = float(round_288(mat_base + mat_sur + mat_cess))
            mat_tax = mat_total
            if mat_total > reg_total:
                mat_applied = True
                final_base = mat_base
                final_sur = mat_sur
                final_cess = mat_cess
                final_total = mat_total

        net_pay = round_288(max(0.0, final_total - taxes_paid))
        ref_due = round_288(max(0.0, taxes_paid - final_total))
        eff_rate = round((final_total / profit) * 100.0, 3) if profit > 0 else round(rate * (1.0 + (fixed_surcharge_rate or 0.0)) * 1.04 * 100.0, 3)
        return {
            "regime": regime_name,
            "entity_type": "domestic_company",
            "gross_total_income": round_rupee(profit),
            "exemptions_total": 0,
            "standard_deduction": 0,
            "chapter_via_deductions": 0,
            "normal_taxable_income": round_rupee(profit),
            "special_rate_income": 0,
            "special_rate_taxable_income": 0,
            "total_taxable_income": round_rupee(profit),
            "slab_tax": round_rupee(final_base),
            "base_tax": round_rupee(final_base),
            "corporate_tax": round_rupee(final_base),
            "tax_on_normal_income": round_rupee(final_base),
            "special_rate_tax": 0,
            "tax_on_special_income": 0,
            "gross_tax_before_rebate": round_rupee(final_base),
            "rebate_87a": 0,
            "marginal_relief": 0,
            "marginal_relief_87a": 0,
            "tax_after_rebate": round_rupee(final_base),
            "surcharge": round_rupee(final_sur),
            "surcharge_marginal_relief": round_rupee(sur_mr),
            "surcharge_rate_applied_pct": sur_pct,
            "health_and_education_cess": round_rupee(final_cess),
            "cess": round_rupee(final_cess),
            "mat_115jb_applicable": mat_applied,
            "mat_115jb_tax": round_rupee(mat_tax),
            "tax_audit_required_44ab": tax_audit_44ab,
            "gst_registration_required": gst_reg_req,
            "total_tax_liability": int(final_total),
            "interest_and_fees": {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total_interest_and_fees": 0, "total": 0},
            "taxes_paid_total": taxes_paid,
            "net_tax_payable": int(net_pay),
            "refund_due": int(ref_due),
            "effective_tax_rate_pct": eff_rate,
            "slab_breakdown": [{"range": f"Domestic Company ({regime_name.upper()})", "min": 0, "max": None, "rate_pct": round(rate * 100, 2), "taxable_amount": round_rupee(profit), "tax": round_rupee(final_base)}],
            "deductions_breakdown": {"total_deductions": 0},
            "deduction_breakdown": {"total_deductions": 0},
            "business_breakdown": {"regular_business_profit": round_rupee(bp.regular_business_profit), "business_addbacks_43bh_40a": round_rupee(business_addbacks), "net_business_income": round_rupee(profit)},
            "capital_gains_breakdown": {"stcg_111a_taxable": 0, "ltcg_112a_gross": 0, "ltcg_112a_exemption": 0, "ltcg_112a_taxable": 0, "vda_115bbh_gains": 0, "vda_115bbh_tax": 0},
        }

    baa_cfg = co_cfg.get("sec_115baa") or {}
    bab_cfg = co_cfg.get("sec_115bab") or {}
    norm_cfg = co_cfg.get("normal") or {}

    res_115baa = _build_corp_res("115baa", float(baa_cfg.get("base_rate", 0.22)), float(baa_cfg.get("surcharge", 0.10)), use_mat=False)
    res_115bab = _build_corp_res("115bab", float(bab_cfg.get("base_rate", 0.15)), float(bab_cfg.get("surcharge", 0.10)), use_mat=False)
    norm_rate = float(norm_cfg.get("rate_below_threshold", 0.25)) if (bp.turnover == 0.0 or bp.turnover <= float(norm_cfg.get("turnover_threshold_inr", 4_000_000_000))) else float(norm_cfg.get("rate_above_threshold", 0.30))
    res_normal = _build_corp_res("normal", norm_rate, None, use_mat=True)

    if bp.corporate_regime == "115bab":
        selected_res = res_115bab
        new_res = res_115bab
    elif bp.corporate_regime == "normal":
        selected_res = res_normal
        new_res = res_115baa
    elif bp.sec_115baa_opted or bp.corporate_regime == "115baa":
        selected_res = res_115baa
        new_res = res_115baa
    else:
        selected_res = res_115baa if res_115baa["total_tax_liability"] <= res_normal["total_tax_liability"] else res_normal
        new_res = res_115baa

    recommended = "new" if new_res["total_tax_liability"] <= res_normal["total_tax_liability"] else "old"
    savings = abs(res_normal["total_tax_liability"] - new_res["total_tax_liability"])
    itr_rec = select_itr_form(inp, selected_res)
    summary_msg = (
        f"Domestic Company ({selected_res['regime'].upper()}): Taxable profit ₹{round_rupee(profit):,} -> "
        f"Total Tax ₹{selected_res['total_tax_liability']:,} (MAT 115JB {'applicable' if selected_res['mat_115jb_applicable'] else 'exempt'})."
    )
    explanations = [
        {
            "id": "in_corp_115baa_vs_normal",
            "label": "Corporate Tax Regime (Sec 115BAA 22% vs Normal + 15% MAT)",
            "eli5": f"Sec 115BAA levies 22% + 10% mandatory surcharge + 4% cess (25.168% effective) with zero MAT u/s 115JB.",
            "amount_new": new_res["total_tax_liability"],
            "amount_old": res_normal["total_tax_liability"],
        },
        {
            "id": "in_corp_form_10ic",
            "label": "Form 10-IC / 10-ID & Sec 44AB Audit Compliance",
            "eli5": f"File Form 10-IC before 139(1) due date for 115BAA. Tax Audit u/s 44AB: {'Required' if tax_audit_44ab else 'Not triggered'}.",
            "amount_new": selected_res["surcharge"],
            "amount_old": selected_res["cess"],
        },
        {
            "id": "in_corp_43bh_addbacks",
            "label": "Sec 43B(h) MSME & 40(a)(ia)/40A(3) Disallowances",
            "eli5": f"Business add-backs applied: ₹{round_rupee(business_addbacks):,} (overdue Micro/Small Udyam dues >15/45 days, 30% TDS default, >₹10k cash).",
            "amount_new": round_rupee(business_addbacks),
            "amount_old": 0,
        },
    ]
    return {
        "country": "IN",
        "currency": "INR",
        "currency_symbol": "₹",
        "assessment_year": inp.assessment_year,
        "financial_year": AY_TO_FY[inp.assessment_year],
        "entity_type": "domestic_company",
        "recommended_regime": recommended,
        "tax_savings_by_switching": int(savings),
        "net_savings": int(savings),
        "regime_comparison_summary": summary_msg,
        "recommendation_summary": summary_msg,
        "new_regime": new_res,
        "old_regime": res_normal,
        "selected_regime_result": selected_res,
        "itr_form_recommendation": itr_rec,
        "itr_form": itr_rec,
        "tax_audit_required_44ab": tax_audit_44ab,
        "gst_registration_required": gst_reg_req,
        "advance_tax_schedule": [],
        "schedules": {"corporate": selected_res},
        "explanations": explanations,
        "line_item_explanations": explanations,
    }


def _calculate_partnership_firm(inp: IndiaTaxCalculationInput) -> dict[str, Any]:
    bp = inp.business_profession
    biz_kb = _get_in_biz_kb()
    firm_cfg = biz_kb.get("partnership_llp") or {}
    rem_cfg = firm_cfg.get("sec_40b_remuneration") or {}
    is_llp = (bp.entity_type or inp.taxpayer_profile.entity_type).lower() == "llp"
    tax_audit_44ab, gst_reg_req, _, business_addbacks = _evaluate_44ab_and_gst(bp, is_llp=is_llp)

    book_p = bp.book_profit if bp.book_profit is not None else bp.regular_business_profit
    first_slab_cap = float(rem_cfg.get("first_slab_book_profit", 600_000))
    first_min = float(rem_cfg.get("first_slab_min", 300_000))
    first_rate = float(rem_cfg.get("first_slab_rate", 0.90))
    bal_rate = float(rem_cfg.get("balance_rate", 0.60))

    pos_bp = max(0.0, book_p)
    first_slab = max(first_min, first_rate * min(pos_bp, first_slab_cap))
    bal_slab = bal_rate * max(0.0, pos_bp - first_slab_cap)
    cap_40b = first_slab + bal_slab
    partner_rem_allowed = min(bp.partner_remuneration, cap_40b)
    disallowed_rem = max(0.0, bp.partner_remuneration - partner_rem_allowed)

    int_cap_pct = float(rem_cfg.get("partner_interest_cap", 0.12)) * 100.0
    if bp.partner_interest > 0.0 and bp.partner_interest_rate_pct > int_cap_pct:
        allowed_int = bp.partner_interest * (int_cap_pct / bp.partner_interest_rate_pct)
        disallowed_int = max(0.0, bp.partner_interest - allowed_int)
    else:
        allowed_int = bp.partner_interest
        disallowed_int = 0.0

    # Handle both conventions: `regular_business_profit == book_profit` (pre-remuneration) vs post-remuneration
    if bp.regular_business_profit_is_post_remuneration is True:
        use_branch_a = False
    elif bp.regular_business_profit_is_post_remuneration is False:
        use_branch_a = True
    else:
        use_branch_a = bp.book_profit is not None and (
            abs(bp.regular_business_profit - bp.book_profit) < 1.0
            or bp.regular_business_profit == 0.0
        )

    if use_branch_a:
        taxable_profit = max(0.0, book_p + business_addbacks - partner_rem_allowed + disallowed_int)
    else:
        taxable_profit = max(0.0, bp.regular_business_profit + business_addbacks + disallowed_rem + disallowed_int)

    flat_rate = float(firm_cfg.get("flat_rate", 0.30))
    base_tax = taxable_profit * flat_rate
    sur_rate = float(firm_cfg.get("surcharge_above_1cr", 0.12))
    if taxable_profit > 10_000_000.0:
        raw_sur = base_tax * sur_rate
        excess = taxable_profit - 10_000_000.0
        tax_at_1cr = 10_000_000.0 * flat_rate
        if base_tax + raw_sur > tax_at_1cr + excess:
            sur_mr = (base_tax + raw_sur) - (tax_at_1cr + excess)
            sur = max(0.0, raw_sur - sur_mr)
        else:
            sur = raw_sur
            sur_mr = 0.0
        sur_pct = round(sur_rate * 100.0, 2)
    else:
        sur = 0.0
        sur_mr = 0.0
        sur_pct = 0.0

    cess = (base_tax + sur) * float(firm_cfg.get("cess", 0.04))
    total_tax = int(round_288(base_tax + sur + cess))

    tp = inp.taxes_paid
    q_sum = tp.advance_tax_q1 + tp.advance_tax_q2 + tp.advance_tax_q3 + tp.advance_tax_q4
    adv_paid = max(tp.advance_tax_paid, q_sum)
    taxes_paid = round_rupee(tp.tds_salary + tp.tds_other + tp.tcs + adv_paid + tp.self_assessment_tax_paid)
    net_pay = round_288(max(0.0, total_tax - taxes_paid))
    ref_due = round_288(max(0.0, taxes_paid - total_tax))

    tds_194t_thresh = float((firm_cfg.get("sec_194t_tds") or {}).get("threshold", 20_000))
    sec_194t_applicable = (bp.partner_remuneration + bp.partner_interest) > tds_194t_thresh

    reg_res = {
        "regime": "partnership_llp",
        "entity_type": "llp" if is_llp else "partnership_firm",
        "gross_total_income": round_rupee(taxable_profit),
        "exemptions_total": 0,
        "standard_deduction": 0,
        "chapter_via_deductions": 0,
        "normal_taxable_income": round_rupee(taxable_profit),
        "special_rate_income": 0,
        "special_rate_taxable_income": 0,
        "total_taxable_income": round_rupee(taxable_profit),
        "slab_tax": round_rupee(base_tax),
        "base_tax": round_rupee(base_tax),
        "tax_on_normal_income": round_rupee(base_tax),
        "special_rate_tax": 0,
        "tax_on_special_income": 0,
        "gross_tax_before_rebate": round_rupee(base_tax),
        "rebate_87a": 0,
        "marginal_relief": 0,
        "marginal_relief_87a": 0,
        "tax_after_rebate": round_rupee(base_tax),
        "surcharge": round_rupee(sur),
        "surcharge_marginal_relief": round_rupee(sur_mr),
        "surcharge_rate_applied_pct": sur_pct,
        "health_and_education_cess": round_rupee(cess),
        "cess": round_rupee(cess),
        "partner_remuneration_allowed": round_rupee(partner_rem_allowed),
        "sec_40b_allowed": round_rupee(partner_rem_allowed),
        "sec_40b_cap": round_rupee(cap_40b),
        "partner_interest_allowed": round_rupee(allowed_int),
        "sec_194t_tds_applicable": sec_194t_applicable,
        "tax_audit_required_44ab": tax_audit_44ab,
        "gst_registration_required": gst_reg_req,
        "total_tax_liability": total_tax,
        "interest_and_fees": {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total_interest_and_fees": 0, "total": 0},
        "taxes_paid_total": taxes_paid,
        "net_tax_payable": int(net_pay),
        "refund_due": int(ref_due),
        "effective_tax_rate_pct": round((total_tax / taxable_profit) * 100.0, 2) if taxable_profit > 0 else 0.0,
        "slab_breakdown": [{"range": "Partnership Firm / LLP Flat 30%", "min": 0, "max": None, "rate_pct": 30.0, "taxable_amount": round_rupee(taxable_profit), "tax": round_rupee(base_tax)}],
        "deductions_breakdown": {"sec_40b_remuneration": round_rupee(partner_rem_allowed), "total_deductions": round_rupee(partner_rem_allowed)},
        "deduction_breakdown": {"sec_40b_remuneration": round_rupee(partner_rem_allowed), "total_deductions": round_rupee(partner_rem_allowed)},
        "business_breakdown": {"book_profit": round_rupee(book_p), "partner_remuneration_allowed": round_rupee(partner_rem_allowed), "net_business_income": round_rupee(taxable_profit)},
        "capital_gains_breakdown": {"stcg_111a_taxable": 0, "ltcg_112a_gross": 0, "ltcg_112a_exemption": 0, "ltcg_112a_taxable": 0, "vda_115bbh_gains": 0, "vda_115bbh_tax": 0},
    }
    itr_rec = select_itr_form(inp, reg_res)
    summary_msg = f"Partnership Firm / LLP (ITR-5): Taxable income ₹{round_rupee(taxable_profit):,} @ 30% + cess = ₹{total_tax:,} (Sec 40(b) allowed ₹{round_rupee(partner_rem_allowed):,})."
    explanations = [
        {"id": "in_firm_40b", "label": "Section 40(b) Partner Remuneration Cap", "eli5": f"Cap is 90% of first ₹6L book profit (min ₹3L) + 60% of balance = ₹{round_rupee(cap_40b):,}. Allowed: ₹{round_rupee(partner_rem_allowed):,}.", "amount_new": round_rupee(partner_rem_allowed), "amount_old": round_rupee(cap_40b)},
        {"id": "in_firm_30pct", "label": "Flat 30% Tax + 12% Surcharge (>₹1Cr) + 4% Cess", "eli5": f"Taxable income ₹{round_rupee(taxable_profit):,} taxed at 30% = ₹{round_rupee(base_tax):,} + cess ₹{round_rupee(cess):,} = ₹{total_tax:,}.", "amount_new": total_tax, "amount_old": total_tax},
        {"id": "in_firm_194t", "label": "Section 194T 10% TDS on Partner Payments", "eli5": f"10% TDS u/s 194T applies when aggregate partner remuneration/interest exceeds ₹20,000/yr (applicable: {sec_194t_applicable}).", "amount_new": round_rupee(bp.partner_remuneration + bp.partner_interest), "amount_old": 20000},
    ]
    return {
        "country": "IN",
        "currency": "INR",
        "currency_symbol": "₹",
        "assessment_year": inp.assessment_year,
        "financial_year": AY_TO_FY[inp.assessment_year],
        "entity_type": reg_res["entity_type"],
        "recommended_regime": "partnership_llp",
        "tax_savings_by_switching": 0,
        "net_savings": 0,
        "regime_comparison_summary": summary_msg,
        "recommendation_summary": summary_msg,
        "new_regime": reg_res,
        "old_regime": reg_res,
        "selected_regime_result": reg_res,
        "itr_form_recommendation": itr_rec,
        "itr_form": itr_rec,
        "tax_audit_required_44ab": tax_audit_44ab,
        "gst_registration_required": gst_reg_req,
        "advance_tax_schedule": [],
        "schedules": {"partnership": reg_res},
        "explanations": explanations,
        "line_item_explanations": explanations,
    }


def calculate(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Entrypoint for India (`IN`) deterministic tax calculation across Individuals, Firms/LLPs & Companies."""
    raw = to_plain_dict(payload)
    force_interest = parse_bool_flag(raw.get("compute_interest"), default=False)
    inp = normalize_india_tax_input(raw)

    ent_norm = (inp.business_profession.entity_type or inp.taxpayer_profile.entity_type or "individual").strip().lower()
    if ent_norm in ("company", "domestic_company"):
        return _calculate_domestic_company(inp)
    if ent_norm in ("partnership_firm", "partnership", "firm_llp", "llp"):
        return _calculate_partnership_firm(inp)

    new_res = _compute_single_regime(inp, regime="new", force_interest=force_interest)
    old_res = _compute_single_regime(inp, regime="old", force_interest=force_interest)

    adv_schedule_new = new_res.pop("_advance_schedule")
    adv_schedule_old = old_res.pop("_advance_schedule")

    if new_res["total_tax_liability"] <= old_res["total_tax_liability"]:
        recommended = "new"
        savings = old_res["total_tax_liability"] - new_res["total_tax_liability"]
    else:
        recommended = "old"
        savings = new_res["total_tax_liability"] - old_res["total_tax_liability"]

    pref = inp.taxpayer_profile.preferred_regime
    if pref in ("new", "old"):
        selected_res = new_res if pref == "new" else old_res
        adv_schedule = adv_schedule_new if pref == "new" else adv_schedule_old
    else:
        selected_res = new_res if recommended == "new" else old_res
        adv_schedule = adv_schedule_new if recommended == "new" else adv_schedule_old

    itr_rec = select_itr_form(inp, selected_res)
    explanations = _build_explanations(inp, new_res, old_res)

    if savings == 0:
        summary_msg = (
            f"Both New Regime (115BAC) and Old Regime result in the exact same tax of "
            f"₹{new_res['total_tax_liability']:,} for AY {inp.assessment_year}. New Regime is recommended for simpler paperwork."
        )
    else:
        winner_label = "New Regime (115BAC)" if recommended == "new" else "Old Regime"
        summary_msg = (
            f"{winner_label} saves you ₹{savings:,} for AY {inp.assessment_year} "
            f"(₹{new_res['total_tax_liability']:,} in New vs ₹{old_res['total_tax_liability']:,} in Old)."
        )

    return {
        "country": "IN",
        "currency": "INR",
        "currency_symbol": "₹",
        "assessment_year": inp.assessment_year,
        "financial_year": AY_TO_FY[inp.assessment_year],
        "recommended_regime": recommended,
        "tax_savings_by_switching": int(savings),
        "net_savings": int(savings),
        "regime_comparison_summary": summary_msg,
        "recommendation_summary": summary_msg,
        "new_regime": new_res,
        "old_regime": old_res,
        "selected_regime_result": selected_res,
        "itr_form_recommendation": itr_rec,
        "itr_form": itr_rec,
        "tax_audit_required_44ab": selected_res.get("tax_audit_required_44ab", False),
        "gst_registration_required": selected_res.get("gst_registration_required", False),
        "advance_tax_schedule": adv_schedule,
        "schedules": {
            "advance_tax": adv_schedule,
            "capital_gains": selected_res["capital_gains_breakdown"],
            "deductions_new": new_res["deductions_breakdown"],
            "deductions_old": old_res["deductions_breakdown"],
        },
        "explanations": explanations,
        "line_item_explanations": explanations,
    }
