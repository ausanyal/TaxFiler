"""United States (`US`) Federal Income Tax Calculator Preview Adapter (`calculator.py`).

Proves multi-country architecture of `tax_engine` with deterministic US Federal tax
computation for Tax Years 2025 and 2026 (IRS Rev. Proc. brackets & OBBBA/TCJA rules):
- Filing statuses: `single`, `mfj` (Married Filing Jointly), `hoh` (Head of Household)
- Standard Deduction vs Itemized Deductions comparison
- W-2 wages, 1099-NEC self-employment income (with 15.3% SE tax & 50% SE tax deduction),
  401(k)/Traditional IRA pre-tax adjustments, Short-Term vs Long-Term Capital Gains (0%/15%/20%)
- Substantial Presence Test (`check_us_residency`) and US Optimizer preview (`optimize_us_preview`).
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from ...schemas import _non_neg, _num, to_plain_dict

# Progressive US Federal Ordinary Income Brackets: (lower, upper, rate)
US_BRACKETS: dict[str, dict[str, list[tuple[float, float | None, float]]]] = {
    "2025": {
        "single": [
            (0.0, 11_925.0, 0.10),
            (11_925.0, 48_475.0, 0.12),
            (48_475.0, 103_350.0, 0.22),
            (103_350.0, 197_300.0, 0.24),
            (197_300.0, 250_525.0, 0.32),
            (250_525.0, 626_350.0, 0.35),
            (626_350.0, None, 0.37),
        ],
        "mfj": [
            (0.0, 23_850.0, 0.10),
            (23_850.0, 96_950.0, 0.12),
            (96_950.0, 206_700.0, 0.22),
            (206_700.0, 394_600.0, 0.24),
            (394_600.0, 501_050.0, 0.32),
            (501_050.0, 751_600.0, 0.35),
            (751_600.0, None, 0.37),
        ],
        "hoh": [
            (0.0, 17_000.0, 0.10),
            (17_000.0, 64_850.0, 0.12),
            (64_850.0, 103_350.0, 0.22),
            (103_350.0, 197_300.0, 0.24),
            (197_300.0, 250_500.0, 0.32),
            (250_500.0, 626_350.0, 0.35),
            (626_350.0, None, 0.37),
        ],
    },
    "2026": {
        "single": [
            (0.0, 12_400.0, 0.10),
            (12_400.0, 50_400.0, 0.12),
            (50_400.0, 105_700.0, 0.22),
            (105_700.0, 201_775.0, 0.24),
            (201_775.0, 256_225.0, 0.32),
            (256_225.0, 640_600.0, 0.35),
            (640_600.0, None, 0.37),
        ],
        "mfj": [
            (0.0, 24_800.0, 0.10),
            (24_800.0, 100_800.0, 0.12),
            (100_800.0, 211_400.0, 0.22),
            (211_400.0, 403_550.0, 0.24),
            (403_550.0, 512_450.0, 0.32),
            (512_450.0, 768_700.0, 0.35),
            (768_700.0, None, 0.37),
        ],
        "hoh": [
            (0.0, 17_700.0, 0.10),
            (17_700.0, 67_450.0, 0.12),
            (67_450.0, 105_700.0, 0.22),
            (105_700.0, 201_750.0, 0.24),
            (201_750.0, 256_200.0, 0.32),
            (256_200.0, 640_600.0, 0.35),
            (640_600.0, None, 0.37),
        ],
    },
}

US_STANDARD_DEDUCTION: dict[str, dict[str, float]] = {
    "2025": {"single": 15_750.0, "mfj": 31_500.0, "hoh": 23_625.0},
    "2026": {"single": 16_100.0, "mfj": 32_200.0, "hoh": 24_150.0},
}

US_LTCG_THRESHOLDS: dict[str, dict[str, tuple[float, float]]] = {
    "2025": {
        "single": (48_350.0, 533_400.0),
        "mfj": (96_700.0, 600_050.0),
        "hoh": (64_750.0, 566_700.0),
    },
    "2026": {
        "single": (49_450.0, 545_500.0),
        "mfj": (98_900.0, 613_700.0),
        "hoh": (66_200.0, 579_600.0),
    },
}


def _round_usd(val: float) -> int:
    return int(Decimal(str(max(0.0, val))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _normalize_filing_status(raw_fs: Any) -> str:
    s = str(raw_fs or "single").strip().lower().replace(" ", "_")
    if s in ("mfj", "married_filing_jointly", "married", "joint"):
        return "mfj"
    if s in ("hoh", "head_of_household"):
        return "hoh"
    return "single"


def _compute_us_brackets(
    ordinary_taxable: float,
    brackets: list[tuple[float, float | None, float]],
) -> tuple[float, list[dict[str, Any]]]:
    inc = max(0.0, ordinary_taxable)
    total = 0.0
    rows: list[dict[str, Any]] = []
    for low, high, rate in brackets:
        amt = max(0.0, (inc - low) if high is None else (min(inc, high) - low))
        t = amt * rate
        total += t
        rows.append(
            {
                "range": f"${int(low):,}+" if high is None else f"${int(low):,} – ${int(high):,}",
                "min": int(low),
                "max": int(high) if high is not None else None,
                "rate_pct": round(rate * 100, 2),
                "taxable_amount": _round_usd(amt),
                "tax": _round_usd(t),
            }
        )
    return total, rows


def _compute_us_ltcg_tax(
    ordinary_taxable: float,
    ltcg: float,
    zero_cap: float,
    fifteen_cap: float,
) -> float:
    """Stack LTCG on top of ordinary taxable income across 0% / 15% / 20% brackets."""
    if ltcg <= 0.0:
        return 0.0
    start = max(0.0, ordinary_taxable)
    end = start + ltcg
    in_zero = max(0.0, min(end, zero_cap) - start)
    in_fifteen = max(0.0, min(end, fifteen_cap) - max(start, zero_cap))
    in_twenty = max(0.0, end - max(start, fifteen_cap))
    return in_zero * 0.0 + in_fifteen * 0.15 + in_twenty * 0.20


def calculate(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Compute US Federal Income Tax comparing Standard Deduction vs Itemized Deductions."""
    raw = to_plain_dict(payload)
    prof = to_plain_dict(raw.get("taxpayer_profile") or {})
    sal = to_plain_dict(raw.get("salary") or {}) if isinstance(raw.get("salary"), dict) else {}
    bp = to_plain_dict(raw.get("business_profession") or {})
    cg = to_plain_dict(raw.get("capital_gains") or {})
    os_in = to_plain_dict(raw.get("other_sources") or raw.get("other_income") or {})
    ded = to_plain_dict(raw.get("deductions") or {})
    tp = to_plain_dict(raw.get("taxes_paid") or {})

    yr_raw = str(raw.get("tax_year") or raw.get("assessment_year") or "2026")
    tax_year = "2025" if "2025" in yr_raw and "2026" not in yr_raw else "2026"
    filing_status = _normalize_filing_status(
        raw.get("filing_status") or prof.get("filing_status") or "single"
    )

    w2_wages = _non_neg(
        raw.get("w2_wages", sal.get("gross_salary", raw.get("gross_salary", 0.0)))
    )
    nec_1099 = _non_neg(
        raw.get("nec_1099_income", bp.get("sec_44ada_gross_receipts", bp.get("regular_business_profit", 0.0)))
    )
    int_div = _non_neg(
        raw.get(
            "interest_dividends",
            _non_neg(os_in.get("savings_interest", 0.0))
            + _non_neg(os_in.get("fd_interest", 0.0))
            + _non_neg(os_in.get("dividends", 0.0))
            + _non_neg(os_in.get("other_taxable_income", 0.0)),
        )
    )
    stcg = _non_neg(
        raw.get("short_term_cg", cg.get("stcg_111a", cg.get("stcg_111a_post_jul23", 0.0)))
    )
    ltcg = _non_neg(
        raw.get("long_term_cg", cg.get("ltcg_112a", cg.get("ltcg_112a_post_jul23", 0.0)))
    )
    k401 = min(
        23_500.0 if tax_year == "2025" else 24_500.0,
        _non_neg(raw.get("k401_contribution", ded.get("sec_80c", 0.0))),
    )
    itemized_ded = _non_neg(
        raw.get(
            "itemized_deductions",
            ded.get("us_itemized_deductions", ded.get("other_deductions", 0.0)),
        )
    )
    withheld = _non_neg(
        raw.get("federal_withheld", tp.get("tds_salary", 0.0) + tp.get("advance_tax", 0.0))
    )

    # Self-employment tax (Schedule SE): 92.35% net earnings; 12.4% OASDI up to wage base + 2.9% Medicare
    se_net = nec_1099 * 0.9235
    ss_cap = 176_100.0 if tax_year == "2025" else 181_800.0
    rem_ss_cap = max(0.0, ss_cap - w2_wages)
    se_tax = min(se_net, rem_ss_cap) * 0.124 + se_net * 0.029
    half_se_ded = se_tax * 0.50

    gross_income = w2_wages + nec_1099 + int_div + stcg + ltcg
    agi = max(0.0, gross_income - k401 - half_se_ded)
    ordinary_agi = max(0.0, agi - ltcg)

    std_ded = US_STANDARD_DEDUCTION[tax_year][filing_status]
    brackets = US_BRACKETS[tax_year][filing_status]
    ltcg_zero, ltcg_15 = US_LTCG_THRESHOLDS[tax_year][filing_status]

    def _run_deduction_mode(mode: str, ded_amt: float) -> dict[str, Any]:
        ord_taxable = max(0.0, ordinary_agi - ded_amt)
        rem_ded_for_ltcg = max(0.0, ded_amt - ordinary_agi)
        eff_ltcg = max(0.0, ltcg - rem_ded_for_ltcg)
        total_taxable = ord_taxable + eff_ltcg

        ord_tax, slab_rows = _compute_us_brackets(ord_taxable, brackets)
        cg_tax = _compute_us_ltcg_tax(ord_taxable, eff_ltcg, ltcg_zero, ltcg_15)

        # 3.8% Net Investment Income Tax (NIIT) above $200k Single / $250k MFJ
        niit_thresh = 250_000.0 if filing_status == "mfj" else 200_000.0
        nii = int_div + stcg + ltcg
        niit = min(nii, max(0.0, agi - niit_thresh)) * 0.038

        total_liab = _round_usd(ord_tax + cg_tax + se_tax + niit)
        net_pay = _round_usd(max(0.0, total_liab - withheld))
        refund = _round_usd(max(0.0, withheld - total_liab))
        eff_rate = round((total_liab / gross_income) * 100.0, 2) if gross_income > 0 else 0.0

        return {
            "regime": mode,
            "gross_total_income": _round_usd(gross_income),
            "adjusted_gross_income": _round_usd(agi),
            "exemptions_total": _round_usd(k401 + half_se_ded),
            "standard_deduction": _round_usd(ded_amt if mode == "standard" else 0.0),
            "chapter_via_deductions": _round_usd(ded_amt if mode == "itemized" else 0.0),
            "normal_taxable_income": _round_usd(ord_taxable),
            "special_rate_taxable_income": _round_usd(eff_ltcg),
            "special_rate_income": _round_usd(eff_ltcg),
            "total_taxable_income": _round_usd(total_taxable),
            "slab_breakdown": slab_rows,
            "tax_on_normal_income": _round_usd(ord_tax),
            "slab_tax": _round_usd(ord_tax),
            "tax_on_special_income": _round_usd(cg_tax),
            "special_rate_tax": _round_usd(cg_tax),
            "self_employment_tax": _round_usd(se_tax),
            "niit_tax": _round_usd(niit),
            "gross_tax_before_rebate": total_liab,
            "rebate_87a": 0,
            "marginal_relief_87a": 0,
            "marginal_relief": 0,
            "tax_after_rebate": total_liab,
            "surcharge": 0,
            "surcharge_marginal_relief": 0,
            "surcharge_rate_applied_pct": 0.0,
            "health_and_education_cess": 0,
            "cess": 0,
            "total_tax_liability": total_liab,
            "interest_and_fees": {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total_interest_and_fees": 0, "total": 0},
            "foreign_tax_credit": 0,
            "taxes_paid_total": _round_usd(withheld),
            "net_tax_payable": net_pay,
            "refund_due": refund,
            "effective_tax_rate_pct": eff_rate,
            "deductions_breakdown": {
                "k401_pretax": _round_usd(k401),
                "half_se_tax_deduction": _round_usd(half_se_ded),
                "deduction_applied": _round_usd(ded_amt),
                "total_deductions": _round_usd(ded_amt),
            },
            "deduction_breakdown": {
                "k401_pretax": _round_usd(k401),
                "half_se_tax_deduction": _round_usd(half_se_ded),
                "deduction_applied": _round_usd(ded_amt),
                "total_deductions": _round_usd(ded_amt),
            },
        }

    std_res = _run_deduction_mode("standard", std_ded)
    itm_res = _run_deduction_mode("itemized", itemized_ded)

    if std_res["total_tax_liability"] <= itm_res["total_tax_liability"]:
        recommended = "standard"
        best_res = std_res
        savings = itm_res["total_tax_liability"] - std_res["total_tax_liability"]
    else:
        recommended = "itemized"
        best_res = itm_res
        savings = std_res["total_tax_liability"] - itm_res["total_tax_liability"]

    summary = (
        f"US Federal Tax Year {tax_year} ({filing_status.upper()}): "
        f"{recommended.capitalize()} Deduction saves ${savings:,} "
        f"(${std_res['total_tax_liability']:,} Standard vs ${itm_res['total_tax_liability']:,} Itemized)."
    )

    itr_form = {
        "form": "Form 1040",
        "recommended": "Form 1040",
        "title": "IRS Form 1040 (U.S. Individual Income Tax Return — Preview)",
        "reasons": [
            f"Filing status: {filing_status.upper()} for Tax Year {tax_year}.",
            "Includes Schedule D (Capital Gains) and Schedule SE (1099-NEC)" if (ltcg > 0 or nec_1099 > 0) else "Standard W-2 & investment income calculation.",
        ],
        "disqualifiers_triggered": [],
        "disqualified_forms": {},
    }

    return {
        "country": "US",
        "currency": "USD",
        "currency_symbol": "$",
        "assessment_year": tax_year,
        "tax_year": int(tax_year),
        "filing_status": filing_status,
        "recommended_regime": recommended,
        "tax_savings_by_switching": int(savings),
        "net_savings": int(savings),
        "regime_comparison_summary": summary,
        "recommendation_summary": summary,
        "standard_deduction_regime": std_res,
        "itemized_deduction_regime": itm_res,
        # Also expose `new_regime` (Standard) and `old_regime` (Itemized) aliases so shared multi-country UI components render cleanly!
        "new_regime": std_res,
        "old_regime": itm_res,
        "selected_regime_result": best_res,
        "itr_form_recommendation": itr_form,
        "itr_form": itr_form,
        "advance_tax_schedule": [],
        "schedules": {},
        "explanations": [
            {
                "id": "us_std_deduction",
                "section": "IRC § 63",
                "label": f"US {tax_year} Standard Deduction ({filing_status.upper()})",
                "amount_new": _round_usd(std_ded),
                "amount_old": _round_usd(itemized_ded),
                "eli5": f"Automatic ${int(std_ded):,} deduction for {filing_status.upper()} filers vs ${_round_usd(itemized_ded):,} Schedule A itemized deductions.",
                "plain_english": summary,
            }
        ],
        "line_item_explanations": [],
    }


def optimize_us_preview(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Preview optimizer for US Federal filers (401(k) headroom & HSA/Tax-Loss Harvesting)."""
    raw = to_plain_dict(payload)
    base = calculate(raw)
    best_tax = base["selected_regime_result"]["total_tax_liability"]
    max_401k = 24_500.0 if base["assessment_year"] == "2026" else 23_500.0
    cur_401k = float(base["selected_regime_result"]["deductions_breakdown"]["k401_pretax"])
    recs: list[dict[str, Any]] = []
    opt_tax = best_tax
    if max_401k - cur_401k >= 500:
        probe = dict(raw)
        probe["k401_contribution"] = max_401k
        opt_tax = calculate(probe)["selected_regime_result"]["total_tax_liability"]
        saved = max(0, best_tax - opt_tax)
        recs.append(
            {
                "id": "us_max_401k",
                "title": f"Max Out Pre-Tax 401(k) up to ${int(max_401k):,}",
                "section": "IRC § 401(k)",
                "applicable_regime": "both",
                "regime_applicable": "both",
                "additional_investment_needed": _round_usd(max_401k - cur_401k),
                "annual_tax_saved": saved,
                "priority": "high",
                "plain_english": f"Contributing remaining ${_round_usd(max_401k - cur_401k):,} to Traditional 401(k) lowers federal tax by ${saved:,}.",
                "action_steps": ["Adjust payroll 401(k) deferral % before Dec 31."],
            }
        )
    return {
        "country": "US",
        "assessment_year": base["assessment_year"],
        "baseline_best_tax": best_tax,
        "optimized_best_tax": opt_tax,
        "max_potential_savings": max(0, best_tax - opt_tax),
        "breakeven_deductions_for_old_regime": base["standard_deduction_regime"]["standard_deduction"],
        "recommendations": recs,
        "capital_gains_harvesting": {"ltcg_exemption_limit": 0, "remaining_tax_free_ltcg_headroom": 0, "annual_tax_saved_via_gain_harvesting": 0, "tax_saved_via_loss_harvesting": 0, "action_plan": ["IRS § 1211 allows up to $3,000 net capital loss offset against ordinary income (watch 30-day § 1091 wash-sale rule!)."]},
        "what_if_result": {"scenario_tax_new": best_tax, "scenario_tax_old": best_tax, "best_scenario_tax": best_tax, "delta_saved": 0},
    }


def check_us_residency(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """IRS Substantial Presence Test (IRC § 7701(b)) preview."""
    raw = to_plain_dict(payload)
    d_cur = _non_neg(raw.get("days_current_year", raw.get("days_in_india_current_fy", 0)))
    d_p1 = _non_neg(raw.get("days_prev_year_1", 0))
    d_p2 = _non_neg(raw.get("days_prev_year_2", 0))
    has_green_card = bool(raw.get("has_green_card", False))
    weighted = d_cur + (d_p1 / 3.0) + (d_p2 / 6.0)
    is_ra = has_green_card or (d_cur >= 31 and weighted >= 183.0)
    status = "RESIDENT_ALIEN" if is_ra else "NONRESIDENT_ALIEN"
    return {
        "country": "US",
        "status": status,
        "status_full": "U.S. Tax Resident (Form 1040)" if is_ra else "Nonresident Alien (Form 1040-NR)",
        "section": "IRC § 7701(b) Substantial Presence Test",
        "weighted_days": round(weighted, 2),
        "rule_triggered": "Green Card Test" if has_green_card else f"Current year {int(d_cur)}d (>=31) & weighted {weighted:.1f}d (>=183)",
        "plain_english": f"Weighted SPT days = {weighted:.1f}. Status: {status}.",
        "checklist": ["File Form 1040 reporting worldwide income (+ FBAR FinCEN 114 if foreign accounts > $10,000)." if is_ra else "File Form 1040-NR reporting U.S.-effectively connected income only."],
    }
