"""United States (`US`) IRS Federal Income Tax Calculator (`tax_engine/countries/us/calculator.py`).

Grounded dynamically in `tax_data/us/tax_knowledge_base.json` for Tax Years 2025 and 2026.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from ...schemas import _is_mapping_or_model, _non_neg, _num, coerce_plain_dict, pick_bool_flag, to_plain_dict
from .. import load_country_tax_kb

BUILTIN_US_KB: dict[str, Any] = {
    "country": "US",
    "currency": "USD",
    "currency_symbol": "$",
    "tax_years": {
        "2025": {
            "standard_deduction": {
                "single": 15750,
                "mfj": 31500,
                "mfs": 15750,
                "hoh": 23625,
                "additional_65_or_blind_unmarried": 2000,
                "additional_65_or_blind_married": 1600,
                "obbba_senior_bonus": {"amount": 6000, "magi_phaseout_single": 75000, "magi_phaseout_mfj": 150000, "phaseout_rate": 0.06, "mfs_eligible": False},
            },
            "ordinary_brackets": {
                "single": [
                    {"min": 0, "max": 11925, "rate": 0.10},
                    {"min": 11925, "max": 48475, "rate": 0.12},
                    {"min": 48475, "max": 103350, "rate": 0.22},
                    {"min": 103350, "max": 197300, "rate": 0.24},
                    {"min": 197300, "max": 250525, "rate": 0.32},
                    {"min": 250525, "max": 626350, "rate": 0.35},
                    {"min": 626350, "max": None, "rate": 0.37},
                ],
                "mfj": [
                    {"min": 0, "max": 23850, "rate": 0.10},
                    {"min": 23850, "max": 96950, "rate": 0.12},
                    {"min": 96950, "max": 206700, "rate": 0.22},
                    {"min": 206700, "max": 394600, "rate": 0.24},
                    {"min": 394600, "max": 501050, "rate": 0.32},
                    {"min": 501050, "max": 751600, "rate": 0.35},
                    {"min": 751600, "max": None, "rate": 0.37},
                ],
                "mfs": [
                    {"min": 0, "max": 11925, "rate": 0.10},
                    {"min": 11925, "max": 48475, "rate": 0.12},
                    {"min": 48475, "max": 103350, "rate": 0.22},
                    {"min": 103350, "max": 197300, "rate": 0.24},
                    {"min": 197300, "max": 250525, "rate": 0.32},
                    {"min": 250525, "max": 375800, "rate": 0.35},
                    {"min": 375800, "max": None, "rate": 0.37},
                ],
                "hoh": [
                    {"min": 0, "max": 17000, "rate": 0.10},
                    {"min": 17000, "max": 64850, "rate": 0.12},
                    {"min": 64850, "max": 103350, "rate": 0.22},
                    {"min": 103350, "max": 197300, "rate": 0.24},
                    {"min": 197300, "max": 250500, "rate": 0.32},
                    {"min": 250500, "max": 626350, "rate": 0.35},
                    {"min": 626350, "max": None, "rate": 0.37},
                ],
            },
            "ltcg_thresholds": {
                "single": {"zero_pct_max": 48350, "fifteen_pct_max": 533400},
                "mfj": {"zero_pct_max": 96700, "fifteen_pct_max": 600050},
                "mfs": {"zero_pct_max": 48350, "fifteen_pct_max": 300000},
                "hoh": {"zero_pct_max": 64750, "fifteen_pct_max": 566700},
            },
            "capital_gains_and_niit": {
                "capital_loss_limit": 3000,
                "capital_loss_limit_mfs": 1500,
                "niit_rate": 0.038,
                "niit_thresholds": {"single": 200000, "hoh": 200000, "mfj": 250000, "mfs": 125000},
            },
            "schedule_a": {
                "salt_cap": 40000,
                "salt_cap_mfs": 20000,
                "salt_phaseout_magi": 500000,
                "salt_phaseout_magi_mfs": 250000,
                "salt_phaseout_rate": 0.30,
                "salt_floor": 10000,
                "salt_floor_mfs": 5000,
                "mortgage_debt_limit": 750000,
                "medical_agi_floor": 0.075,
                "cash_charity_agi_cap": 0.60,
                "itemizer_charity_agi_floor": 0.0,
            },
            "fica_and_se": {
                "se_net_earnings_factor": 0.9235,
                "oasdi_rate": 0.124,
                "oasdi_wage_base": 176100,
                "medicare_rate": 0.029,
                "additional_medicare_rate": 0.009,
                "additional_medicare_thresholds": {"single": 200000, "hoh": 200000, "mfj": 250000, "mfs": 125000},
            },
            "qbi_199a": {
                "rate": 0.20,
                "thresholds": {"single": 197300, "hoh": 197300, "mfs": 197300, "mfj": 394600},
                "phaseout_range": {"single": 50000, "hoh": 50000, "mfs": 50000, "mfj": 100000},
            },
            "credits_and_retirement": {
                "ctc_per_child": 2200,
                "actc_refundable_max": 1700,
                "ctc_phaseout_start": {"single": 200000, "hoh": 200000, "mfs": 200000, "mfj": 400000},
                "aotc_max": 2500,
                "aotc": {
                    "max_credit": 2500,
                    "refundable_pct": 0.40,
                    "phaseout_start": {"single": 80000, "hoh": 80000, "mfj": 160000},
                    "phaseout_end": {"single": 90000, "hoh": 90000, "mfj": 180000},
                    "mfs_eligible": False,
                },
                "eitc_max": {"0": 649, "1": 4328, "2": 7152, "3_plus": 8046},
                "eitc_investment_income_limit": 11950,
                "k401_limit": 23500,
                "k401_catchup_50_plus": 7500,
                "k401_super_catchup_60_to_63": 11250,
                "ira_limit": 7000,
                "ira_catchup_50_plus": 1000,
                "hsa_self": 4300,
                "hsa_family": 8550,
                "savers_credit": {
                    "max_eligible_contribution_per_person": 2000,
                    "max_eligible_contribution_mfj": 4000,
                    "tiers": {
                        "mfj": {"rate_50_max_agi": 47500, "rate_20_max_agi": 51000, "rate_10_max_agi": 79000},
                        "hoh": {"rate_50_max_agi": 35625, "rate_20_max_agi": 38250, "rate_10_max_agi": 59250},
                        "single": {"rate_50_max_agi": 23750, "rate_20_max_agi": 25500, "rate_10_max_agi": 39500},
                        "mfs": {"rate_50_max_agi": 23750, "rate_20_max_agi": 25500, "rate_10_max_agi": 39500},
                    },
                },
            },
            "business": {
                "c_corp_flat_rate": 0.21,
                "sec_179_limit": 2500000,
                "sec_179_phaseout": 4000000,
                "bonus_depreciation_pre_jan20_2025": 0.40,
                "bonus_depreciation_post_jan19_2025": 1.00,
                "meals_deductible_pct": 0.50,
                "simplified_home_office_per_sqft": 5,
                "simplified_home_office_max_sqft": 300,
            },
        },
        "2026": {
            "standard_deduction": {
                "single": 16100,
                "mfj": 32200,
                "mfs": 16100,
                "hoh": 24150,
                "additional_65_or_blind_unmarried": 2050,
                "additional_65_or_blind_married": 1650,
                "obbba_senior_bonus": {"amount": 6000, "magi_phaseout_single": 75000, "magi_phaseout_mfj": 150000, "phaseout_rate": 0.06, "mfs_eligible": False},
            },
            "ordinary_brackets": {
                "single": [
                    {"min": 0, "max": 12400, "rate": 0.10},
                    {"min": 12400, "max": 50400, "rate": 0.12},
                    {"min": 50400, "max": 105700, "rate": 0.22},
                    {"min": 105700, "max": 201775, "rate": 0.24},
                    {"min": 201775, "max": 256225, "rate": 0.32},
                    {"min": 256225, "max": 640600, "rate": 0.35},
                    {"min": 640600, "max": None, "rate": 0.37},
                ],
                "mfj": [
                    {"min": 0, "max": 24800, "rate": 0.10},
                    {"min": 24800, "max": 100800, "rate": 0.12},
                    {"min": 100800, "max": 211400, "rate": 0.22},
                    {"min": 211400, "max": 403550, "rate": 0.24},
                    {"min": 403550, "max": 512450, "rate": 0.32},
                    {"min": 512450, "max": 768700, "rate": 0.35},
                    {"min": 768700, "max": None, "rate": 0.37},
                ],
                "mfs": [
                    {"min": 0, "max": 12400, "rate": 0.10},
                    {"min": 12400, "max": 50400, "rate": 0.12},
                    {"min": 50400, "max": 105700, "rate": 0.22},
                    {"min": 105700, "max": 201775, "rate": 0.24},
                    {"min": 201775, "max": 256225, "rate": 0.32},
                    {"min": 256225, "max": 384350, "rate": 0.35},
                    {"min": 384350, "max": None, "rate": 0.37},
                ],
                "hoh": [
                    {"min": 0, "max": 17700, "rate": 0.10},
                    {"min": 17700, "max": 67450, "rate": 0.12},
                    {"min": 67450, "max": 105700, "rate": 0.22},
                    {"min": 105700, "max": 201750, "rate": 0.24},
                    {"min": 201750, "max": 256200, "rate": 0.32},
                    {"min": 256200, "max": 640600, "rate": 0.35},
                    {"min": 640600, "max": None, "rate": 0.37},
                ],
            },
            "ltcg_thresholds": {
                "single": {"zero_pct_max": 49450, "fifteen_pct_max": 545500},
                "mfj": {"zero_pct_max": 98900, "fifteen_pct_max": 613700},
                "mfs": {"zero_pct_max": 49450, "fifteen_pct_max": 306850},
                "hoh": {"zero_pct_max": 66200, "fifteen_pct_max": 579600},
            },
            "capital_gains_and_niit": {
                "capital_loss_limit": 3000,
                "capital_loss_limit_mfs": 1500,
                "niit_rate": 0.038,
                "niit_thresholds": {"single": 200000, "hoh": 200000, "mfj": 250000, "mfs": 125000},
            },
            "schedule_a": {
                "salt_cap": 40400,
                "salt_cap_mfs": 20200,
                "salt_phaseout_magi": 505000,
                "salt_phaseout_magi_mfs": 252500,
                "salt_phaseout_rate": 0.30,
                "salt_floor": 10000,
                "salt_floor_mfs": 5000,
                "mortgage_debt_limit": 750000,
                "medical_agi_floor": 0.075,
                "cash_charity_agi_cap": 0.60,
                "itemizer_charity_agi_floor": 0.005,
            },
            "fica_and_se": {
                "se_net_earnings_factor": 0.9235,
                "oasdi_rate": 0.124,
                "oasdi_wage_base": 184500,
                "medicare_rate": 0.029,
                "additional_medicare_rate": 0.009,
                "additional_medicare_thresholds": {"single": 200000, "hoh": 200000, "mfj": 250000, "mfs": 125000},
            },
            "qbi_199a": {
                "rate": 0.20,
                "thresholds": {"single": 201750, "hoh": 201750, "mfs": 201775, "mfj": 403500},
                "phaseout_range": {"single": 75000, "hoh": 75000, "mfs": 75000, "mfj": 150000},
                "min_active_qbi_deduction": 400,
            },
            "credits_and_retirement": {
                "ctc_per_child": 2200,
                "actc_refundable_max": 1700,
                "ctc_phaseout_start": {"single": 200000, "hoh": 200000, "mfs": 200000, "mfj": 400000},
                "aotc_max": 2500,
                "aotc": {
                    "max_credit": 2500,
                    "refundable_pct": 0.40,
                    "phaseout_start": {"single": 80000, "hoh": 80000, "mfj": 160000},
                    "phaseout_end": {"single": 90000, "hoh": 90000, "mfj": 180000},
                    "mfs_eligible": False,
                },
                "eitc_max": {"0": 664, "1": 4427, "2": 7316, "3_plus": 8231},
                "eitc_investment_income_limit": 12200,
                "k401_limit": 24500,
                "k401_catchup_50_plus": 8000,
                "k401_super_catchup_60_to_63": 11250,
                "ira_limit": 7500,
                "ira_catchup_50_plus": 1100,
                "hsa_self": 4400,
                "hsa_family": 8750,
                "savers_credit": {
                    "max_eligible_contribution_per_person": 2000,
                    "max_eligible_contribution_mfj": 4000,
                    "tiers": {
                        "mfj": {"rate_50_max_agi": 48500, "rate_20_max_agi": 52500, "rate_10_max_agi": 80500},
                        "hoh": {"rate_50_max_agi": 36375, "rate_20_max_agi": 39375, "rate_10_max_agi": 60375},
                        "single": {"rate_50_max_agi": 24250, "rate_20_max_agi": 26250, "rate_10_max_agi": 40250},
                        "mfs": {"rate_50_max_agi": 24250, "rate_20_max_agi": 26250, "rate_10_max_agi": 40250},
                    },
                },
            },
            "business": {
                "c_corp_flat_rate": 0.21,
                "sec_179_limit": 2560000,
                "sec_179_phaseout": 4090000,
                "bonus_depreciation": 1.00,
                "meals_deductible_pct": 0.50,
                "simplified_home_office_per_sqft": 5,
                "simplified_home_office_max_sqft": 300,
            },
        },
    },
}

EITC_SCHEDULE: dict[str, dict[int, dict[str, float]]] = {
    "2025": {
        0: {"credit_rate": 0.0765, "max_credit": 649.0, "phaseout_single": 10620.0, "phaseout_mfj": 17730.0, "phaseout_rate": 0.0765},
        1: {"credit_rate": 0.34, "max_credit": 4328.0, "phaseout_single": 23350.0, "phaseout_mfj": 30470.0, "phaseout_rate": 0.1598},
        2: {"credit_rate": 0.40, "max_credit": 7152.0, "phaseout_single": 23350.0, "phaseout_mfj": 30470.0, "phaseout_rate": 0.2106},
        3: {"credit_rate": 0.45, "max_credit": 8046.0, "phaseout_single": 23350.0, "phaseout_mfj": 30470.0, "phaseout_rate": 0.2106},
    },
    "2026": {
        0: {"credit_rate": 0.0765, "max_credit": 664.0, "phaseout_single": 10860.0, "phaseout_mfj": 18140.0, "phaseout_rate": 0.0765},
        1: {"credit_rate": 0.34, "max_credit": 4427.0, "phaseout_single": 23890.0, "phaseout_mfj": 31160.0, "phaseout_rate": 0.1598},
        2: {"credit_rate": 0.40, "max_credit": 7316.0, "phaseout_single": 23890.0, "phaseout_mfj": 31160.0, "phaseout_rate": 0.2106},
        3: {"credit_rate": 0.45, "max_credit": 8231.0, "phaseout_single": 23890.0, "phaseout_mfj": 31160.0, "phaseout_rate": 0.2106},
    },
}


def _round_cents(val: float | Decimal) -> float:
    d = val if isinstance(val, Decimal) else Decimal(str(val))
    if d < Decimal("0"):
        d = Decimal("0")
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _pick_nz(*vals: Any, default: float = 0.0) -> float:
    """Return the first numeric value that is non-None and != 0.0 (preserves negative losses)."""
    for v in vals:
        if v is None or isinstance(v, (bool, dict, list)):
            continue
        num = _num(v, 0.0)
        if num != 0.0:
            return num
    return default


def _get_ty_table(tax_year: str) -> dict[str, Any]:
    kb = load_country_tax_kb("US", fallback=BUILTIN_US_KB)
    tys = kb.get("tax_years") or BUILTIN_US_KB["tax_years"]
    return tys.get(tax_year) or tys.get("2026") or BUILTIN_US_KB["tax_years"]["2026"]


def _normalize_filing_status(raw_fs: Any) -> str:
    s = str(raw_fs or "single").strip().lower().replace("-", "_").replace(" ", "_")
    if s in ("mfj", "married_filing_jointly", "married", "joint", "qualifying_surviving_spouse"):
        return "mfj"
    if s in ("mfs", "married_filing_separately", "married_separately", "separate"):
        return "mfs"
    if s in ("hoh", "head_of_household"):
        return "hoh"
    return "single"


def _normalize_entity_type(raw: dict[str, Any], prof: dict[str, Any], bp: dict[str, Any]) -> str:
    ent = str(
        bp.get("entity_type") or prof.get("entity_type") or raw.get("entity_type") or "individual"
    ).strip().lower().replace("-", "_").replace(" ", "_")
    if ent in ("s_corp", "scorp", "1120s", "1120_s"):
        return "s_corp"
    if ent in ("c_corp", "ccorp", "1120", "corporation"):
        return "c_corp"
    if ent in ("partnership", "1065", "llc_partnership", "multi_member_llc"):
        return "partnership"
    if ent in ("sole_proprietor", "sole_prop", "schedule_c", "freelancer"):
        return "sole_proprietor"
    return "individual"


def _compute_us_brackets(
    ordinary_taxable: float,
    brackets: list[dict[str, Any]],
) -> tuple[float, list[dict[str, Any]]]:
    inc = max(0.0, ordinary_taxable)
    total = Decimal("0")
    rows: list[dict[str, Any]] = []
    for b in brackets:
        low = float(b.get("min", 0.0))
        high_raw = b.get("max")
        high = float(high_raw) if high_raw is not None else None
        rate = float(b.get("rate", 0.0))
        amt = max(0.0, (inc - low) if high is None else (min(inc, high) - low))
        t_dec = (Decimal(str(amt)) * Decimal(str(rate))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total += t_dec
        rows.append(
            {
                "range": f"${int(low):,}+" if high is None else f"${int(low):,} – ${int(high):,}",
                "min": int(low),
                "max": int(high) if high is not None else None,
                "rate_pct": round(rate * 100, 2),
                "taxable_amount": _round_cents(amt),
                "tax": float(t_dec),
            }
        )
    return float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)), rows


def _compute_us_ltcg_tax(
    ordinary_taxable: float,
    ltcg: float,
    zero_cap: float,
    fifteen_cap: float,
) -> float:
    if ltcg <= 0.0:
        return 0.0
    start = max(0.0, ordinary_taxable)
    end = start + ltcg
    in_fifteen = max(0.0, min(end, fifteen_cap) - max(start, zero_cap))
    in_twenty = max(0.0, end - max(start, fifteen_cap))
    return _round_cents(in_fifteen * 0.15 + in_twenty * 0.20)


def _compute_eitc(
    tax_year: str,
    filing_status: str,
    age: int,
    earned_income: float,
    agi: float,
    investment_income: float,
    qualifying_children: int,
    ty_tbl: dict[str, Any],
) -> float:
    if filing_status == "mfs" or earned_income <= 0.0:
        return 0.0
    cred_cfg = ty_tbl.get("credits_and_retirement") or {}
    inv_limit = float(cred_cfg.get("eitc_investment_income_limit", 11950 if tax_year == "2025" else 12200))
    if investment_income > inv_limit:
        return 0.0
    children_key = min(3, max(0, qualifying_children))
    if children_key == 0 and not (25 <= age <= 64):
        return 0.0

    sched = EITC_SCHEDULE[tax_year][children_key]
    phase_in = min(sched["max_credit"], earned_income * sched["credit_rate"])
    p_start = sched["phaseout_mfj"] if filing_status == "mfj" else sched["phaseout_single"]
    test_inc = max(earned_income, agi)
    if test_inc <= p_start:
        return _round_cents(phase_in)
    phased = sched["max_credit"] - (test_inc - p_start) * sched["phaseout_rate"]
    return _round_cents(max(0.0, min(phase_in, phased)))


def calculate(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Compute US Federal Income Tax (Form 1040, Sched C/SE, 1065, 1120-S, 1120)."""
    raw = to_plain_dict(payload)
    prof = coerce_plain_dict(raw.get("taxpayer_profile"))
    raw_sal = raw.get("salary")
    scalar_sal = 0.0 if _is_mapping_or_model(raw_sal) else _non_neg(raw_sal)
    sal = coerce_plain_dict(raw_sal)
    bp = coerce_plain_dict(raw.get("business_profession")) or coerce_plain_dict(raw.get("business"))
    cg = coerce_plain_dict(raw.get("capital_gains"))
    raw_oi = raw.get("other_income")
    is_oi_obj = _is_mapping_or_model(raw_oi)
    oi_dict = coerce_plain_dict(raw_oi)
    os_in = {**oi_dict, **coerce_plain_dict(raw.get("other_sources"))}
    scalar_other_inc = 0.0 if is_oi_obj else _non_neg(raw_oi)
    ded = coerce_plain_dict(raw.get("deductions"))
    tp = coerce_plain_dict(raw.get("taxes_paid"))

    yr_raw = str(raw.get("tax_year") or raw.get("assessment_year") or "2026")
    tax_year = "2025" if "2025" in yr_raw and "2026" not in yr_raw else "2026"
    ty_tbl = _get_ty_table(tax_year)
    filing_status = _normalize_filing_status(
        raw.get("filing_status") or prof.get("filing_status") or "single"
    )
    entity_type = _normalize_entity_type(raw, prof, bp)
    age = int(_num(prof.get("age", raw.get("age", 32)), 32))
    is_blind = pick_bool_flag(prof.get("is_blind"), raw.get("is_blind"), default=False)
    spouse_age = int(_num(prof.get("spouse_age", raw.get("spouse_age", age)), age))
    spouse_blind = pick_bool_flag(prof.get("spouse_blind"), raw.get("spouse_blind"), default=False)
    spouse_itemizes = pick_bool_flag(prof.get("spouse_itemizes"), raw.get("spouse_itemizes"), default=False)

    biz_cfg = ty_tbl.get("business") or {}
    cred_cfg = ty_tbl.get("credits_and_retirement") or {}
    fica_cfg = ty_tbl.get("fica_and_se") or {}
    sch_a_cfg = ty_tbl.get("schedule_a") or {}
    qbi_cfg = ty_tbl.get("qbi_199a") or {}
    std_cfg = ty_tbl.get("standard_deduction") or {}

    # ------------------------------------------------------------------
    # C-Corp (Form 1120 — Flat 21% IRC § 11)
    # ------------------------------------------------------------------
    if entity_type == "c_corp":
        gross_rev = _non_neg(bp.get("gross_revenue", bp.get("turnover", raw.get("gross_revenue", 0.0))))
        op_exp = _non_neg(bp.get("operating_expenses", raw.get("operating_expenses", 0.0)))
        meals_gross = _non_neg(bp.get("meals_expense", 0.0))
        meals_ded = _round_cents(meals_gross * float(biz_cfg.get("meals_deductible_pct", 0.50)))
        sec179_req = _non_neg(bp.get("sec_179_expense", 0.0))
        sec179_cap = float(biz_cfg.get("sec_179_limit", 2500000))
        sec179_phase = float(biz_cfg.get("sec_179_phaseout", 4000000))
        sec179_allowed = min(sec179_req, max(0.0, sec179_cap - max(0.0, sec179_req - sec179_phase)))
        bonus_amt = _non_neg(bp.get("bonus_depreciation", 0.0))
        is_post_jan19_corp = pick_bool_flag(
            bp.get("post_jan19_bonus_depreciation"),
            raw.get("post_jan19_bonus_depreciation"),
            default=True,
        )
        bonus_rate = float(biz_cfg.get("bonus_depreciation_post_jan19_2025", 1.0)) if (tax_year == "2026" or is_post_jan19_corp) else float(biz_cfg.get("bonus_depreciation_pre_jan20_2025", 0.40))
        bonus_allowed = _round_cents(bonus_amt * bonus_rate)
        home_sqft = min(float(biz_cfg.get("simplified_home_office_max_sqft", 300)), _non_neg(bp.get("home_office_sqft", 0.0)))
        home_office_ded = _round_cents(home_sqft * float(biz_cfg.get("simplified_home_office_per_sqft", 5)))

        if gross_rev > 0:
            corp_ti = _round_cents(max(0.0, gross_rev - op_exp - meals_ded - sec179_allowed - bonus_allowed - home_office_ded))
        else:
            corp_ti = _round_cents(max(0.0, _num(bp.get("regular_business_profit", bp.get("taxable_profit", 0.0)), 0.0)))
        c_rate = float(biz_cfg.get("c_corp_flat_rate", 0.21))
        corp_tax = _round_cents(corp_ti * c_rate)
        paid = _round_cents(
            _non_neg(
                _pick_nz(
                    raw.get("federal_withheld"),
                    tp.get("federal_withheld"),
                    _non_neg(tp.get("advance_tax", 0.0)) + _non_neg(tp.get("tds_other", 0.0)) + _non_neg(tp.get("tds_salary", 0.0)),
                )
            )
        )
        net_due = _round_cents(max(0.0, corp_tax - paid))
        refund = _round_cents(max(0.0, paid - corp_tax))

        reg_obj = {
            "regime": "c_corp_1120",
            "entity_type": "c_corp",
            "gross_total_income": _round_cents(gross_rev if gross_rev > 0 else corp_ti),
            "adjusted_gross_income": corp_ti,
            "exemptions_total": 0.0,
            "standard_deduction": 0.0,
            "chapter_via_deductions": _round_cents(op_exp + meals_ded + sec179_allowed + bonus_allowed + home_office_ded),
            "itemized_deductions_allowed": 0.0,
            "normal_taxable_income": corp_ti,
            "special_rate_income": 0.0,
            "special_rate_taxable_income": 0.0,
            "total_taxable_income": corp_ti,
            "slab_tax": corp_tax,
            "tax_on_normal_income": corp_tax,
            "income_tax": corp_tax,
            "special_rate_tax": 0.0,
            "tax_on_special_income": 0.0,
            "corporate_tax": corp_tax,
            "self_employment_tax": 0.0,
            "niit_tax": 0.0,
            "additional_medicare_tax": 0.0,
            "qbi_deduction": 0.0,
            "qbi_199a_deduction": 0.0,
            "k1_ordinary_income": 0.0,
            "k1_income": 0.0,
            "pass_through_income": 0.0,
            "employee_fica_tax": 0.0,
            "employer_fica_tax": 0.0,
            "total_fica_tax": 0.0,
            "total_combined_tax": corp_tax,
            "ctc_credit": 0.0,
            "eitc_credit": 0.0,
            "aotc_credit": 0.0,
            "savers_credit": 0.0,
            "rebate_87a": 0.0,
            "marginal_relief": 0.0,
            "tax_after_rebate": corp_tax,
            "surcharge": 0.0,
            "surcharge_marginal_relief": 0.0,
            "cess": 0.0,
            "total_tax_liability": corp_tax,
            "interest_and_fees": {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total": 0},
            "taxes_paid_total": paid,
            "net_tax_payable": net_due,
            "refund_due": refund,
            "effective_tax_rate_pct": 21.0 if corp_ti > 0 else 0.0,
            "slab_breakdown": [{"range": "Flat 21% Corporate Rate (IRC § 11)", "min": 0, "max": None, "rate_pct": 21.0, "taxable_amount": corp_ti, "tax": corp_tax}],
            "deductions_breakdown": {"operating_expenses": _round_cents(op_exp), "meals_50pct": meals_ded, "sec_179": sec179_allowed, "bonus_depreciation": bonus_allowed},
            "deduction_breakdown": {"operating_expenses": _round_cents(op_exp), "meals_50pct": meals_ded, "sec_179": sec179_allowed, "bonus_depreciation": bonus_allowed},
        }
        itr_form = {
            "form": "Form 1120",
            "recommended": "Form 1120",
            "title": "IRS Form 1120 (U.S. Corporation Income Tax Return)",
            "reasons": ["C-Corporation taxed at flat 21% under IRC § 11."],
            "disqualifiers_triggered": [],
        }
        exps = [
            {"id": "us_ccorp_21pct", "label": "C-Corporation Flat 21% Rate (IRC § 11)", "eli5": f"Taxable corporate income of ${corp_ti:,.2f} is taxed at a flat 21% = ${corp_tax:,.2f}.", "amount_new": corp_tax, "amount_old": corp_tax},
            {"id": "us_ccorp_meals_dep", "label": "50% Meals (§ 274) & Sec 179/Bonus Depreciation", "eli5": f"Deducted 50% of meals (${meals_ded:,.2f}), Sec 179 (${sec179_allowed:,.2f}), and Bonus Depreciation (${bonus_allowed:,.2f}).", "amount_new": meals_ded + sec179_allowed + bonus_allowed, "amount_old": 0.0},
            {"id": "us_ccorp_double_tax", "label": "Dividend Distribution Note", "eli5": "Shareholder dividends from a C-Corp face second-level tax (0%/15%/20% + 3.8% NIIT) on personal Form 1040.", "amount_new": 0.0, "amount_old": 0.0},
        ]
        return {
            "country": "US",
            "currency": "USD",
            "currency_symbol": "$",
            "assessment_year": tax_year,
            "tax_year": int(tax_year),
            "entity_type": "c_corp",
            "filing_status": "corporate",
            "recommended_regime": "c_corp_1120",
            "net_savings": 0.0,
            "tax_savings_by_switching": 0.0,
            "recommendation_summary": f"US C-Corp Form 1120 ({tax_year}): ${corp_ti:,.2f} taxable income @ 21% = ${corp_tax:,.2f}.",
            "regime_comparison_summary": f"US C-Corp Form 1120 ({tax_year}): ${corp_ti:,.2f} taxable income @ 21% = ${corp_tax:,.2f}.",
            "standard_deduction_regime": reg_obj,
            "itemized_deduction_regime": reg_obj,
            "new_regime": reg_obj,
            "old_regime": reg_obj,
            "selected_regime_result": reg_obj,
            "corporate_tax": corp_tax,
            "audit_warnings": [],
            "schedules": {"c_corp": reg_obj},
            "itr_form": itr_form,
            "itr_form_recommendation": itr_form,
            "explanations": exps,
            "line_item_explanations": exps,
        }

    # ------------------------------------------------------------------
    # Individual, Sole Proprietor (Sch C), Partnership (1065), S-Corp (1120-S)
    # ------------------------------------------------------------------
    w2_wages = _non_neg(raw.get("w2_wages", sal.get("gross_salary", raw.get("gross_salary", scalar_sal))))

    # Business deductions shared across Sch C / Partnership / S-Corp
    sec179_req = _non_neg(bp.get("sec_179_expense", 0.0))
    sec179_cap = float(biz_cfg.get("sec_179_limit", 2500000))
    sec179_phase = float(biz_cfg.get("sec_179_phaseout", 4000000))
    sec179_allowed = min(sec179_req, max(0.0, sec179_cap - max(0.0, sec179_req - sec179_phase)))

    bonus_raw = _non_neg(bp.get("bonus_depreciation", raw.get("scorp_bonus_depreciation_post_jan19", 0.0)))
    is_post_jan19 = pick_bool_flag(
        bp.get("post_jan19_bonus_depreciation"),
        raw.get("post_jan19_bonus_depreciation"),
        default=True,
    ) or raw.get("scorp_bonus_depreciation_post_jan19") is not None
    bonus_rate = float(biz_cfg.get("bonus_depreciation_post_jan19_2025", 1.0)) if (tax_year == "2026" or is_post_jan19) else float(biz_cfg.get("bonus_depreciation_pre_jan20_2025", 0.40))
    bonus_allowed = _round_cents(bonus_raw * bonus_rate)

    meals_gross = _non_neg(bp.get("meals_expense", raw.get("scorp_meals_gross", 0.0)))
    meals_ded = _round_cents(meals_gross * float(biz_cfg.get("meals_deductible_pct", 0.50)))
    home_sqft = min(float(biz_cfg.get("simplified_home_office_max_sqft", 300)), _non_neg(bp.get("home_office_sqft", 0.0)))
    home_office_ded = _round_cents(home_sqft * float(biz_cfg.get("simplified_home_office_per_sqft", 5)))

    scorp_warning: str | None = None
    k1_ordinary_income = 0.0
    guaranteed_707c = 0.0
    employee_fica = 0.0
    employer_fica = 0.0
    total_fica_tax = 0.0
    nec_1099 = 0.0

    oasdi_cap = float(fica_cfg.get("oasdi_wage_base", 176100 if tax_year == "2025" else 184500))

    if entity_type == "s_corp":
        officer_w2 = _non_neg(bp.get("officer_w2_salary", raw.get("scorp_officer_w2", w2_wages)))
        w2_wages = max(w2_wages, officer_w2)
        scorp_rev = _non_neg(bp.get("gross_revenue", raw.get("scorp_revenue", 0.0)))
        scorp_exp = _non_neg(bp.get("operating_expenses", raw.get("scorp_operating_expenses", 0.0)))
        explicit_emp_fica = bp.get("employer_fica", raw.get("scorp_employer_fica"))
        if explicit_emp_fica is not None:
            employer_fica = _round_cents(_non_neg(explicit_emp_fica))
        else:
            employer_fica = _round_cents(min(officer_w2, oasdi_cap) * 0.062 + officer_w2 * 0.0145)
        employee_fica = _round_cents(min(officer_w2, oasdi_cap) * 0.062 + officer_w2 * 0.0145)
        total_fica_tax = _round_cents(employee_fica + employer_fica)

        explicit_k1 = raw.get("k1_ordinary_income", bp.get("k1_ordinary_income"))
        if explicit_k1 is not None:
            k1_ordinary_income = _round_cents(max(0.0, _num(explicit_k1)))
        else:
            k1_ordinary_income = _round_cents(
                max(0.0, scorp_rev - scorp_exp - sec179_allowed - bonus_allowed - meals_ded - home_office_ded - officer_w2 - employer_fica)
            )
        if k1_ordinary_income > 0 and officer_w2 <= 0:
            scorp_warning = (
                "IRS Audit Trigger (Rev. Rul. 74-44): S-Corp shows positive K-1 profit with $0 Officer W-2 reasonable compensation. "
                "The IRS can reclassify K-1 distributions as wages subject to 15.3% FICA + penalties."
            )
    elif entity_type == "partnership":
        p_rev = _non_neg(bp.get("gross_revenue", 0.0))
        p_exp = _non_neg(bp.get("operating_expenses", 0.0))
        guaranteed_707c = _non_neg(bp.get("guaranteed_payments_707c", raw.get("guaranteed_payments_707c", 0.0)))
        explicit_k1 = raw.get("k1_ordinary_income", bp.get("k1_ordinary_income"))
        if explicit_k1 is not None:
            k1_ordinary_income = _round_cents(max(0.0, _num(explicit_k1)))
        elif p_rev > 0:
            k1_ordinary_income = _round_cents(
                max(0.0, p_rev - p_exp - sec179_allowed - bonus_allowed - meals_ded - home_office_ded - guaranteed_707c)
            )
        else:
            k1_ordinary_income = _round_cents(max(0.0, _num(bp.get("regular_business_profit", 0.0))))
    else:
        raw_nec = _non_neg(
            _pick_nz(
                raw.get("nec_1099_income"),
                bp.get("nec_1099_income"),
                bp.get("sec_44ada_gross_receipts"),
                bp.get("regular_business_profit"),
                bp.get("regular_business_net_profit"),
                raw.get("regular_business_profit"),
            )
        )
        sch_c_rev = _non_neg(bp.get("gross_revenue", 0.0))
        sch_c_exp = _non_neg(bp.get("operating_expenses", 0.0))
        if raw_nec > 0:
            nec_1099 = max(0.0, raw_nec - sch_c_exp - sec179_allowed - bonus_allowed - meals_ded - home_office_ded)
        elif sch_c_rev > 0:
            nec_1099 = max(0.0, sch_c_rev - sch_c_exp - sec179_allowed - bonus_allowed - meals_ded - home_office_ded)

    qual_div = _non_neg(os_in.get("qualified_dividends", raw.get("qualified_dividends", 0.0)))
    div_total = max(_non_neg(os_in.get("dividends", 0.0)), qual_div)
    if raw.get("interest_dividends") is not None:
        int_div = max(_non_neg(raw.get("interest_dividends")), qual_div)
    else:
        int_div = (
            _non_neg(os_in.get("savings_interest", 0.0))
            + _non_neg(os_in.get("fd_interest", 0.0))
            + div_total
            + _non_neg(os_in.get("other_taxable_income", os_in.get("other_income", scalar_other_inc)))
        )
    stcg_raw = _num(raw.get("short_term_cg", cg.get("us_short_term_gains", cg.get("stcg_111a", cg.get("stcg_111a_post_jul23", 0.0)))))
    ltcg_raw = _num(raw.get("long_term_cg", cg.get("us_long_term_gains", cg.get("ltcg_112a", cg.get("ltcg_112a_post_jul23", 0.0)))))

    # Net capital gains / $3,000 ($1,500 MFS) ordinary loss offset
    cg_niit_cfg = ty_tbl.get("capital_gains_and_niit") or {}
    cap_loss_limit = float(cg_niit_cfg.get("capital_loss_limit_mfs", 1500) if filing_status == "mfs" else cg_niit_cfg.get("capital_loss_limit", 3000))
    net_cg = stcg_raw + ltcg_raw
    cap_loss_ord_offset = 0.0
    if net_cg < 0.0:
        cap_loss_ord_offset = min(abs(net_cg), cap_loss_limit)
        stcg = 0.0
        ltcg = 0.0
    else:
        stcg = max(0.0, stcg_raw + min(0.0, ltcg_raw))
        ltcg = max(0.0, ltcg_raw + min(0.0, stcg_raw))
    pref_cg_and_qual_div = ltcg + qual_div

    # Retirement & HSA limits
    base_401k = float(cred_cfg.get("k401_limit", 23500 if tax_year == "2025" else 24500))
    if 60 <= age <= 63:
        catchup_401k = float(cred_cfg.get("k401_super_catchup_60_to_63", 11250))
    elif age >= 50:
        catchup_401k = float(cred_cfg.get("k401_catchup_50_plus", 7500 if tax_year == "2025" else 8000))
    else:
        catchup_401k = 0.0
    k401_cap = base_401k + catchup_401k
    k401_req = _non_neg(raw.get("k401_contribution", ded.get("k401_contribution", ded.get("sec_80c", 0.0))))
    k401 = min(k401_cap, k401_req)

    ira_cap = float(cred_cfg.get("ira_limit", 7000 if tax_year == "2025" else 7500)) + (float(cred_cfg.get("ira_catchup_50_plus", 1000 if tax_year == "2025" else 1100)) if age >= 50 else 0.0)
    ira_ded = min(ira_cap, _non_neg(raw.get("ira_contribution", ded.get("ira_contribution", 0.0))))

    hsa_cap = float(cred_cfg.get("hsa_family", 8550 if tax_year == "2025" else 8750) if raw.get("hsa_coverage", ded.get("hsa_coverage", "self")) == "family" else cred_cfg.get("hsa_self", 4300 if tax_year == "2025" else 4400)) + (1000.0 if age >= 55 else 0.0)
    hsa_ded = min(hsa_cap, _non_neg(raw.get("hsa_contribution", ded.get("hsa_contribution", 0.0))))

    # Self-employment tax (Schedule SE): Sch C net + Partnership K-1 / 707(c) (never S-Corp K-1!)
    se_gross_income = nec_1099 + (k1_ordinary_income + guaranteed_707c if entity_type == "partnership" else 0.0)
    se_factor = float(fica_cfg.get("se_net_earnings_factor", 0.9235))
    oasdi_rate = float(fica_cfg.get("oasdi_rate", 0.124))
    medicare_rate = float(fica_cfg.get("medicare_rate", 0.029))
    se_net = se_gross_income * se_factor
    rem_ss_cap = max(0.0, oasdi_cap - w2_wages)
    se_tax_raw = min(se_net, rem_ss_cap) * oasdi_rate + se_net * medicare_rate
    se_tax = _round_cents(se_tax_raw)
    apply_half_se = pick_bool_flag(
        raw.get("apply_half_se_deduction"), bp.get("apply_half_se_deduction"), default=True
    )
    half_se_ded = _round_cents(se_tax_raw * 0.50) if apply_half_se else 0.0

    # 0.9% Additional Medicare Tax (Form 8959)
    addl_med_rate = float(fica_cfg.get("additional_medicare_rate", 0.009))
    addl_med_thresh = float((fica_cfg.get("additional_medicare_thresholds") or {}).get(filing_status, 200000))
    addl_med_base = max(0.0, (w2_wages + se_net) - addl_med_thresh)
    additional_medicare_tax = _round_cents(addl_med_base * addl_med_rate)

    gross_income = _round_cents(
        w2_wages + nec_1099 + k1_ordinary_income + guaranteed_707c + int_div + stcg + ltcg
    )
    agi = _round_cents(
        max(0.0, gross_income - k401 - ira_ded - hsa_ded - half_se_ded - cap_loss_ord_offset)
    )
    ordinary_agi = max(0.0, agi - pref_cg_and_qual_div)

    # Standard Deduction + Age 65+/Blind + OBBBA $6,000 Senior Bonus
    if filing_status == "mfs" and spouse_itemizes:
        std_ded = 0.0
    else:
        base_std = float(std_cfg.get(filing_status, 15750 if tax_year == "2025" else 16100))
        addl_unit = float(
            std_cfg.get("additional_65_or_blind_married", 1600 if tax_year == "2025" else 1650)
            if filing_status in ("mfj", "mfs")
            else std_cfg.get("additional_65_or_blind_unmarried", 2000 if tax_year == "2025" else 2050)
        )
        addl_count = (1 if age >= 65 else 0) + (1 if is_blind else 0)
        if filing_status == "mfj":
            addl_count += (1 if spouse_age >= 65 else 0) + (1 if spouse_blind else 0)
        senior_bonus = 0.0
        sb_cfg = std_cfg.get("obbba_senior_bonus") or {}
        if filing_status != "mfs" or sb_cfg.get("mfs_eligible", False):
            sb_count = (1 if age >= 65 else 0) + (1 if (filing_status == "mfj" and spouse_age >= 65) else 0)
            if sb_count > 0:
                sb_thresh = float(sb_cfg.get("magi_phaseout_mfj", 150000) if filing_status == "mfj" else sb_cfg.get("magi_phaseout_single", 75000))
                sb_rate = float(sb_cfg.get("phaseout_rate", 0.06))
                sb_amt = float(sb_cfg.get("amount", 6000)) * sb_count
                senior_bonus = max(0.0, sb_amt - max(0.0, agi - sb_thresh) * sb_rate)
        std_ded = _round_cents(base_std + addl_count * addl_unit + senior_bonus)

    # Schedule A Itemized Deductions
    has_itemized_components = any(
        k in ded or k in raw
        for k in ("salt_paid", "mortgage_interest", "medical_expenses", "charitable_donations")
    )
    raw_itemized_total = _non_neg(
        raw.get("itemized_deductions")
        or ded.get("us_itemized_deductions")
        or ded.get("other_deductions")
        or 0.0
    )
    if has_itemized_components:
        salt_paid = _non_neg(ded.get("salt_paid", raw.get("salt_paid", 0.0)))
        salt_cap_base = float(sch_a_cfg.get("salt_cap_mfs", 20000) if filing_status == "mfs" else sch_a_cfg.get("salt_cap", 40000))
        salt_phase_magi = float(sch_a_cfg.get("salt_phaseout_magi_mfs", 250000) if filing_status == "mfs" else sch_a_cfg.get("salt_phaseout_magi", 500000))
        salt_floor = float(sch_a_cfg.get("salt_floor_mfs", 5000) if filing_status == "mfs" else sch_a_cfg.get("salt_floor", 10000))
        salt_rate = float(sch_a_cfg.get("salt_phaseout_rate", 0.30))
        eff_salt_cap = max(salt_floor, salt_cap_base - max(0.0, agi - salt_phase_magi) * salt_rate)
        salt_allowed = min(salt_paid, eff_salt_cap)

        mort_int_raw = _non_neg(ded.get("mortgage_interest", raw.get("mortgage_interest", 0.0)))
        mort_int = mort_int_raw
        mort_princ = _non_neg(ded.get("mortgage_principal", raw.get("mortgage_principal", 0.0)))
        mort_limit = float(sch_a_cfg.get("mortgage_debt_limit", 750000))
        if mort_princ > mort_limit:
            mort_int = mort_int * (mort_limit / mort_princ)

        med_exp = _non_neg(ded.get("medical_expenses", raw.get("medical_expenses", 0.0)))
        med_allowed = max(0.0, med_exp - agi * float(sch_a_cfg.get("medical_agi_floor", 0.075)))

        charity = _non_neg(ded.get("charitable_donations", raw.get("charitable_donations", 0.0)))
        charity_floor = agi * float(sch_a_cfg.get("itemizer_charity_agi_floor", 0.0))
        charity_cap = agi * float(sch_a_cfg.get("cash_charity_agi_cap", 0.60))
        charity_allowed = min(charity_cap, max(0.0, charity - charity_floor))

        raw_components_total = salt_paid + mort_int_raw + med_exp + charity
        non_component_balance = max(0.0, raw_itemized_total - raw_components_total)
        itemized_ded = _round_cents(salt_allowed + mort_int + med_allowed + charity_allowed + non_component_balance)
    else:
        itemized_ded = _round_cents(raw_itemized_total)

    # Qualified Business Income (QBI § 199A)
    qbi_eligible = pick_bool_flag(bp.get("qbi_eligible"), raw.get("qbi_eligible"), default=True)
    is_sstb = pick_bool_flag(bp.get("is_sstb"), raw.get("is_sstb"), default=False)
    w2_paid_by_biz = _non_neg(bp.get("biz_w2_wages_paid", bp.get("officer_w2_salary", raw.get("scorp_officer_w2", 0.0))))
    ubia = _non_neg(bp.get("ubia_qualified_property", 0.0))

    if entity_type == "s_corp":
        raw_qbi = k1_ordinary_income if qbi_eligible else 0.0
    elif entity_type == "partnership":
        raw_qbi = k1_ordinary_income if qbi_eligible else 0.0  # § 707(c) guaranteed payments excluded!
    else:
        raw_qbi = max(0.0, nec_1099 - half_se_ded) if qbi_eligible else 0.0

    def _compute_qbi(ti_before_qbi: float) -> float:
        if raw_qbi <= 0.0 or ti_before_qbi <= 0.0:
            return 0.0
        qbi_rate = float(qbi_cfg.get("rate", 0.20))
        thresh = float((qbi_cfg.get("thresholds") or {}).get(filing_status, 197300))
        phase_range = float((qbi_cfg.get("phaseout_range") or {}).get(filing_status, 50000))
        ti_net_cg = max(0.0, ti_before_qbi - pref_cg_and_qual_div)
        ti_cap_20 = ti_net_cg * qbi_rate
        tentative = raw_qbi * qbi_rate

        if ti_before_qbi <= thresh:
            qbi_val = min(tentative, ti_cap_20)
        elif ti_before_qbi >= thresh + phase_range:
            if is_sstb:
                qbi_val = 0.0
            else:
                wage_cap = max(0.50 * w2_paid_by_biz, 0.25 * w2_paid_by_biz + 0.025 * ubia) if (w2_paid_by_biz > 0 or ubia > 0) else tentative
                qbi_val = min(tentative, wage_cap, ti_cap_20)
        else:
            frac = (ti_before_qbi - thresh) / phase_range
            if is_sstb:
                qbi_val = min(tentative * (1.0 - frac), ti_cap_20)
            else:
                wage_cap = max(0.50 * w2_paid_by_biz, 0.25 * w2_paid_by_biz + 0.025 * ubia) if (w2_paid_by_biz > 0 or ubia > 0) else tentative
                eff_qbi = tentative - frac * max(0.0, tentative - wage_cap)
                qbi_val = min(eff_qbi, ti_cap_20)

        min_active = float(qbi_cfg.get("min_active_qbi_deduction", 0.0))
        if tax_year == "2026" and min_active > 0.0 and raw_qbi >= 1000.0 and not is_sstb:
            qbi_val = max(qbi_val, min(min_active, ti_net_cg))
        return _round_cents(max(0.0, qbi_val))

    brackets = (ty_tbl.get("ordinary_brackets") or {}).get(filing_status) or []
    ltcg_node = (ty_tbl.get("ltcg_thresholds") or {}).get(filing_status) or {}
    ltcg_zero = float(ltcg_node.get("zero_pct_max", 48350))
    ltcg_15 = float(ltcg_node.get("fifteen_pct_max", 533400))

    niit_rate = float(cg_niit_cfg.get("niit_rate", 0.038))
    niit_thresh = float((cg_niit_cfg.get("niit_thresholds") or {}).get(filing_status, 200000))
    nii = int_div + stcg + ltcg
    niit = _round_cents(min(nii, max(0.0, agi - niit_thresh)) * niit_rate)

    withheld = _round_cents(
        _non_neg(
            _pick_nz(
                raw.get("federal_withheld"),
                tp.get("federal_withheld"),
                _non_neg(tp.get("tds_salary", 0.0)) + _non_neg(tp.get("tds_other", 0.0)) + _non_neg(tp.get("advance_tax", 0.0)),
            )
        )
    )

    # Credits
    qual_children_u17 = max(0, int(_num(prof.get("qualifying_children_under_17", raw.get("qualifying_children_under_17", 0)), 0)))
    qual_children_eitc = max(qual_children_u17, int(_num(prof.get("qualifying_children_eitc", raw.get("qualifying_children_eitc", 0)), 0)))
    aotc_exp = _non_neg(ded.get("aotc_education_expenses", raw.get("aotc_education_expenses", 0.0)))
    saver_contrib = _non_neg(ded.get("savers_credit_contribution", raw.get("savers_credit_contribution", k401 + ira_ded)))
    is_full_time_student = pick_bool_flag(
        prof.get("is_full_time_student"), raw.get("is_full_time_student"), default=False
    )
    is_dependent = pick_bool_flag(prof.get("is_dependent"), raw.get("is_dependent"), default=False)
    savers_eligible = (age >= 18) and (not is_full_time_student) and (not is_dependent)
    earned_income_for_credits = w2_wages + max(
        0.0,
        (nec_1099 + (k1_ordinary_income + guaranteed_707c if entity_type == "partnership" else 0.0)) - half_se_ded,
    )

    def _run_deduction_mode(mode: str, ded_amt: float) -> dict[str, Any]:
        ti_before_qbi = max(0.0, agi - ded_amt)
        qbi_ded = _compute_qbi(ti_before_qbi)

        ord_taxable = _round_cents(max(0.0, ordinary_agi - ded_amt - qbi_ded))
        rem_ded_for_ltcg = max(0.0, (ded_amt + qbi_ded) - ordinary_agi)
        eff_ltcg = _round_cents(max(0.0, pref_cg_and_qual_div - rem_ded_for_ltcg))
        total_taxable = _round_cents(ord_taxable + eff_ltcg)

        ord_tax, slab_rows = _compute_us_brackets(ord_taxable, brackets)
        cg_tax = _compute_us_ltcg_tax(ord_taxable, eff_ltcg, ltcg_zero, ltcg_15)
        regular_tax_before_credits = _round_cents(ord_tax + cg_tax)
        schedule_2_other_taxes = _round_cents(niit + additional_medicare_tax)

        # AOTC (IRC § 25A) — MFS ineligible, MAGI phaseout $80k-$90k ($160k-$180k MFJ)
        aotc_cfg = cred_cfg.get("aotc") or {
            "max_credit": float(cred_cfg.get("aotc_max", 2500)),
            "refundable_pct": 0.40,
            "phaseout_start": {"single": 80000, "hoh": 80000, "mfj": 160000},
            "phaseout_end": {"single": 90000, "hoh": 90000, "mfj": 180000},
            "mfs_eligible": False,
        }
        if (filing_status == "mfs" and not aotc_cfg.get("mfs_eligible", False)) or aotc_exp <= 0.0:
            aotc_eligible = 0.0
        else:
            aotc_raw = min(
                float(aotc_cfg.get("max_credit", 2500.0)),
                min(2000.0, aotc_exp) + 0.25 * max(0.0, min(4000.0, aotc_exp) - 2000.0),
            )
            p_start = float((aotc_cfg.get("phaseout_start") or {}).get(filing_status, 80000))
            p_end = float((aotc_cfg.get("phaseout_end") or {}).get(filing_status, 90000))
            if agi <= p_start:
                aotc_eligible = aotc_raw
            elif agi >= p_end:
                aotc_eligible = 0.0
            else:
                aotc_eligible = _round_cents(aotc_raw * ((p_end - agi) / (p_end - p_start)))
        aotc_ref_pct = float(aotc_cfg.get("refundable_pct", 0.40))
        aotc_ref = _round_cents(aotc_eligible * aotc_ref_pct)
        aotc_nonref_cap = _round_cents(aotc_eligible - aotc_ref)
        aotc_nonref = min(regular_tax_before_credits, aotc_nonref_cap)

        # Saver's Credit (IRC § 25B) — age >= 18, not full-time student, not dependent
        savers_cfg = (cred_cfg.get("savers_credit") or {}).get("tiers", {}).get(filing_status, {})
        savers_rate = 0.0
        if savers_eligible:
            if agi <= float(savers_cfg.get("rate_50_max_agi", 0)):
                savers_rate = 0.50
            elif agi <= float(savers_cfg.get("rate_20_max_agi", 0)):
                savers_rate = 0.20
            elif agi <= float(savers_cfg.get("rate_10_max_agi", 0)):
                savers_rate = 0.10
        savers_cap = 4000.0 if filing_status == "mfj" else 2000.0
        savers_raw = _round_cents(min(saver_contrib, savers_cap) * savers_rate) if savers_eligible else 0.0
        savers_credit = min(max(0.0, regular_tax_before_credits - aotc_nonref), savers_raw)

        # Child Tax Credit (CTC non-refundable + ACTC refundable)
        ctc_max = qual_children_u17 * float(cred_cfg.get("ctc_per_child", 2200))
        ctc_phase_start = float((cred_cfg.get("ctc_phaseout_start") or {}).get(filing_status, 200000))
        ctc_reduction = (max(0.0, agi - ctc_phase_start) // 1000.0 + (1.0 if max(0.0, agi - ctc_phase_start) % 1000.0 > 0 else 0.0)) * 50.0 if agi > ctc_phase_start else 0.0
        ctc_eligible = max(0.0, ctc_max - ctc_reduction)
        ctc_nonref = min(max(0.0, regular_tax_before_credits - aotc_nonref - savers_credit), ctc_eligible)
        actc_refundable = min(
            qual_children_u17 * float(cred_cfg.get("actc_refundable_max", 1700)),
            max(0.0, ctc_eligible - ctc_nonref),
            max(0.0, (earned_income_for_credits - 2500.0) * 0.15),
        )

        # EITC
        eitc = _compute_eitc(
            tax_year,
            filing_status,
            age,
            earned_income_for_credits,
            agi,
            int_div + stcg + ltcg,
            qual_children_eitc,
            ty_tbl,
        )

        regular_tax_after_credits = _round_cents(max(0.0, regular_tax_before_credits - aotc_nonref - savers_credit - ctc_nonref))
        income_tax_after_credits = _round_cents(regular_tax_after_credits + schedule_2_other_taxes)
        refundable_credits = _round_cents(actc_refundable + aotc_ref + eitc)

        total_liab = _round_cents(max(0.0, income_tax_after_credits + se_tax - refundable_credits))
        excess_ref_credits = _round_cents(max(0.0, refundable_credits - (income_tax_after_credits + se_tax)))
        net_pay = _round_cents(max(0.0, total_liab - withheld))
        refund = _round_cents(max(0.0, (withheld + excess_ref_credits) - total_liab))
        eff_rate = round((total_liab / gross_income) * 100.0, 2) if gross_income > 0 else 0.0
        combined_with_fica = _round_cents(total_liab + total_fica_tax)

        ded_bd = {
            "k401_pretax": _round_cents(k401),
            "ira_deduction": _round_cents(ira_ded),
            "hsa_deduction": _round_cents(hsa_ded),
            "half_se_tax_deduction": half_se_ded,
            "qbi_199a_deduction": qbi_ded,
            "deduction_applied": _round_cents(ded_amt),
            "total_deductions": _round_cents(ded_amt + qbi_ded),
        }

        return {
            "regime": mode,
            "entity_type": entity_type,
            "gross_total_income": gross_income,
            "adjusted_gross_income": agi,
            "exemptions_total": _round_cents(k401 + ira_ded + hsa_ded + half_se_ded),
            "standard_deduction": _round_cents(ded_amt if mode == "standard" else 0.0),
            "chapter_via_deductions": _round_cents(ded_amt if mode == "itemized" else 0.0),
            "itemized_deductions_allowed": _round_cents(ded_amt if mode == "itemized" else 0.0),
            "normal_taxable_income": ord_taxable,
            "special_rate_taxable_income": eff_ltcg,
            "special_rate_income": eff_ltcg,
            "total_taxable_income": total_taxable,
            "slab_breakdown": slab_rows,
            "tax_on_normal_income": ord_tax,
            "slab_tax": ord_tax,
            "income_tax": income_tax_after_credits,
            "tax_on_special_income": cg_tax,
            "special_rate_tax": cg_tax,
            "self_employment_tax": se_tax,
            "niit_tax": niit,
            "additional_medicare_tax": additional_medicare_tax,
            "qbi_deduction": qbi_ded,
            "qbi_199a_deduction": qbi_ded,
            "k1_ordinary_income": k1_ordinary_income,
            "k1_income": k1_ordinary_income,
            "pass_through_income": k1_ordinary_income,
            "corporate_tax": 0.0,
            "employee_fica_tax": employee_fica,
            "employer_fica_tax": employer_fica,
            "total_fica_tax": total_fica_tax,
            "total_combined_tax": combined_with_fica,
            "ctc_credit": _round_cents(ctc_nonref + actc_refundable),
            "eitc_credit": eitc,
            "earned_income_credit": eitc,
            "aotc_credit": _round_cents(aotc_nonref + aotc_ref),
            "savers_credit": _round_cents(savers_credit),
            "gross_tax_before_rebate": _round_cents(ord_tax + cg_tax + se_tax + niit + additional_medicare_tax),
            "rebate_87a": _round_cents(ctc_nonref + aotc_nonref + savers_credit),
            "marginal_relief_87a": 0.0,
            "marginal_relief": 0.0,
            "tax_after_rebate": total_liab,
            "surcharge": _round_cents(niit + additional_medicare_tax),
            "surcharge_marginal_relief": 0.0,
            "surcharge_rate_applied_pct": 0.0,
            "health_and_education_cess": 0.0,
            "cess": 0.0,
            "total_tax_liability": total_liab,
            "interest_and_fees": {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total": 0},
            "foreign_tax_credit": 0.0,
            "taxes_paid_total": withheld,
            "net_tax_payable": net_pay,
            "refund_due": refund,
            "effective_tax_rate_pct": eff_rate,
            "deductions_breakdown": ded_bd,
            "deduction_breakdown": ded_bd,
        }

    std_res = _run_deduction_mode("standard", std_ded)
    itm_res = _run_deduction_mode("itemized", itemized_ded)

    if std_res["total_tax_liability"] <= itm_res["total_tax_liability"]:
        recommended = "standard"
        best_res = std_res
        savings = _round_cents(itm_res["total_tax_liability"] - std_res["total_tax_liability"])
    else:
        recommended = "itemized"
        best_res = itm_res
        savings = _round_cents(std_res["total_tax_liability"] - itm_res["total_tax_liability"])

    form_map = {
        "s_corp": ("Form 1120-S + Form 1040", "IRS Form 1120-S (S-Corp) + Personal Form 1040"),
        "partnership": ("Form 1065 + Form 1040", "IRS Form 1065 (Partnership K-1) + Form 1040"),
        "sole_proprietor": ("Form 1040 + Schedule C", "IRS Form 1040 + Schedule C + Schedule SE"),
    }
    rec_form, rec_title = form_map.get(entity_type, ("Form 1040", "IRS Form 1040 (U.S. Individual Income Tax Return)"))
    itr_form = {
        "form": rec_form,
        "recommended": rec_form,
        "title": rec_title,
        "reasons": [
            f"Filing status: {filing_status.upper()} for Tax Year {tax_year}.",
            scorp_warning or (
                f"Includes Schedule SE (${se_tax:,.2f} SE tax) and Form 8995 QBI § 199A (${best_res['qbi_deduction']:,.2f})."
                if (se_tax > 0 or best_res["qbi_deduction"] > 0)
                else "Standard federal W-2 & investment income calculation."
            ),
        ],
        "disqualifiers_triggered": [scorp_warning] if scorp_warning else [],
        "disqualified_forms": {},
    }

    safe_harbor = {
        "current_year_90_pct": _round_cents(best_res["total_tax_liability"] * 0.90),
        "prior_year_100_pct_or_110_pct": "110% of prior-year tax if prior AGI > $150,000 ($75,000 MFS), else 100% (Form 2210).",
        "quarterly_due_dates": ["April 15", "June 15", "September 15", "January 15"],
    }

    explanations: list[dict[str, Any]] = [
        {
            "id": "us_std_vs_itemized",
            "section": "IRC § 63 & § 164 (OBBBA)",
            "label": f"US {tax_year} Standard vs Schedule A Itemized Deduction ({filing_status.upper()})",
            "amount_new": std_ded,
            "amount_old": itemized_ded,
            "eli5": (
                f"Standard deduction is ${std_ded:,.2f} (MFS spouse-itemizes rule enforced if applicable) vs "
                f"${itemized_ded:,.2f} Schedule A itemized deductions."
            ),
            "plain_english": f"{recommended.capitalize()} deduction wins by ${savings:,.2f}.",
        },
        {
            "id": "us_se_fica_and_qbi",
            "section": "IRC §§ 1401, 164(f) & 199A",
            "label": "Self-Employment / FICA & 20% QBI § 199A Deduction",
            "amount_new": best_res["qbi_deduction"],
            "amount_old": se_tax if se_tax > 0 else total_fica_tax,
            "eli5": (
                scorp_warning
                or f"SE tax is ${se_tax:,.2f} (50% above-the-line deduction ${half_se_ded:,.2f}); "
                f"QBI § 199A deduction is ${best_res['qbi_deduction']:,.2f}; FICA on W-2 is ${total_fica_tax:,.2f}."
            ),
            "plain_english": scorp_warning or f"QBI § 199A deduction: ${best_res['qbi_deduction']:,.2f}.",
        },
        {
            "id": "us_cg_niit_credits",
            "section": "IRC §§ 1(h), 1411 & 3101(b)(2)",
            "label": "Capital Gains (0%/15%/20%), NIIT (3.8%), Add'l Medicare (0.9%) & Credits",
            "amount_new": _round_cents(best_res["special_rate_tax"] + niit + additional_medicare_tax),
            "amount_old": _round_cents(best_res["ctc_credit"] + best_res["eitc_credit"] + best_res["aotc_credit"] + best_res["savers_credit"]),
            "eli5": (
                f"LTCG/Qual Div tax: ${best_res['special_rate_tax']:,.2f}; 3.8% NIIT: ${niit:,.2f}; "
                f"0.9% Additional Medicare Tax: ${additional_medicare_tax:,.2f}; Credits (CTC/EITC/AOTC/Saver's): "
                f"${best_res['ctc_credit'] + best_res['eitc_credit'] + best_res['aotc_credit'] + best_res['savers_credit']:,.2f}."
            ),
            "plain_english": f"LTCG tax ${best_res['special_rate_tax']:,.2f}, NIIT ${niit:,.2f}, Add'l Medicare ${additional_medicare_tax:,.2f}.",
        },
    ]

    summary = (
        f"US Federal Tax Year {tax_year} ({filing_status.upper()}): "
        f"{recommended.capitalize()} Deduction saves ${savings:,.2f} "
        f"(${std_res['total_tax_liability']:,.2f} Standard vs ${itm_res['total_tax_liability']:,.2f} Itemized)."
    )

    return {
        "country": "US",
        "currency": "USD",
        "currency_symbol": "$",
        "assessment_year": tax_year,
        "tax_year": int(tax_year),
        "entity_type": entity_type,
        "filing_status": filing_status,
        "recommended_regime": recommended,
        "tax_savings_by_switching": savings,
        "net_savings": savings,
        "regime_comparison_summary": summary,
        "recommendation_summary": summary,
        "standard_deduction_regime": std_res,
        "itemized_deduction_regime": itm_res,
        "new_regime": std_res,
        "old_regime": itm_res,
        "selected_regime_result": best_res,
        "itr_form_recommendation": itr_form,
        "itr_form": itr_form,
        "corporate_tax": 0.0,
        "audit_warnings": [scorp_warning] if scorp_warning else [],
        "advance_tax_schedule": safe_harbor["quarterly_due_dates"],
        "schedules": {"safe_harbor": safe_harbor},
        "explanations": explanations,
        "line_item_explanations": explanations,
    }


def export_return_json(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Export structured US IRS Form 1040 / 1120-S / 1120 summary JSON."""
    calc = calculate(payload)
    reg = calc["selected_regime_result"]
    return {
        "country": "US",
        "form_type": calc["itr_form"]["recommended"],
        "tax_year": calc["assessment_year"],
        "filename": f"IRS_{calc['entity_type'].upper()}_{calc['assessment_year']}.json",
        "return_json": {
            "IRS_Return": {
                "TaxYear": calc["assessment_year"],
                "EntityType": calc["entity_type"],
                "FilingStatus": calc["filing_status"],
                "Form": calc["itr_form"]["recommended"],
                "GrossIncome": reg["gross_total_income"],
                "AdjustedGrossIncome": reg["adjusted_gross_income"],
                "DeductionApplied": max(reg["standard_deduction"], reg["itemized_deductions_allowed"]),
                "QBIDeduction199A": reg["qbi_deduction"],
                "TaxableIncome": reg["total_taxable_income"],
                "IncomeTax": reg["income_tax"],
                "SelfEmploymentTax": reg["self_employment_tax"],
                "NIIT": reg["niit_tax"],
                "AdditionalMedicareTax": reg["additional_medicare_tax"],
                "TotalTaxLiability": reg["total_tax_liability"],
                "FederalWithheld": reg["taxes_paid_total"],
                "NetBalanceDue": reg["net_tax_payable"],
                "RefundDue": reg["refund_due"],
            }
        },
        "summary": {
            "total_taxable_income": reg["total_taxable_income"],
            "total_tax_liability": reg["total_tax_liability"],
            "net_tax_payable": reg["net_tax_payable"],
            "refund_due": reg["refund_due"],
        },
    }


def optimize_us_preview(payload: dict[str, Any] | Any) -> dict[str, Any]:
    from .optimizer import optimize
    return optimize(payload)


def check_us_residency(payload: dict[str, Any] | Any) -> dict[str, Any]:
    from .optimizer import evaluate_residential_status
    return evaluate_residential_status(payload)
