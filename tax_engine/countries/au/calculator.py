"""Australian (`AU`) ATO Deterministic Tax Calculator (`tax_engine/countries/au/calculator.py`).

Grounded dynamically in `tax_data/au/tax_knowledge_base.json` for FY 2024-25 and FY 2025-26.
Supports Individual (Resident Stage 3, Foreign Resident, WHM 417/462), Sole Trader
(SBITO + <$20k IAWO + GST/SG), and Pty Ltd Company (25% BRE vs 30% Standard).
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from ...schemas import (
    _is_mapping_or_model,
    _non_neg,
    _num,
    coerce_plain_dict,
    normalize_au_financial_year,
    parse_optional_bool,
    pick_bool_flag,
    pick_optional_bool,
    to_plain_dict,
)
from .. import load_country_tax_kb

BUILTIN_AU_KB: dict[str, Any] = {
    "country": "AU",
    "currency": "AUD",
    "currency_symbol": "A$",
    "financial_years": {
        "2024-25": {
            "cgt_discount_rate": 0.50,
            "resident_brackets": [
                {"min": 0, "max": 18200, "base_tax": 0, "rate": 0.0},
                {"min": 18200, "max": 45000, "base_tax": 0, "rate": 0.16},
                {"min": 45000, "max": 135000, "base_tax": 4288, "rate": 0.30},
                {"min": 135000, "max": 190000, "base_tax": 31288, "rate": 0.37},
                {"min": 190000, "max": None, "base_tax": 51638, "rate": 0.45},
            ],
            "foreign_resident_brackets": [
                {"min": 0, "max": 135000, "base_tax": 0, "rate": 0.30},
                {"min": 135000, "max": 190000, "base_tax": 40500, "rate": 0.37},
                {"min": 190000, "max": None, "base_tax": 60850, "rate": 0.45},
            ],
            "working_holiday_maker_brackets": [
                {"min": 0, "max": 45000, "base_tax": 0, "rate": 0.15},
                {"min": 45000, "max": 135000, "base_tax": 6750, "rate": 0.30},
                {"min": 135000, "max": 190000, "base_tax": 33750, "rate": 0.37},
                {"min": 190000, "max": None, "base_tax": 54100, "rate": 0.45},
            ],
            "lito": {
                "max_offset": 700,
                "full_threshold": 37500,
                "taper_1_rate": 0.05,
                "taper_1_threshold": 45000,
                "offset_at_45000": 325,
                "taper_2_rate": 0.015,
                "cutoff_threshold": 66667,
            },
            "sapto": {
                "single": {"max_offset": 2230, "shade_out_threshold": 34919, "cutoff_threshold": 52759, "taper_rate": 0.125},
                "couple_each": {"max_offset": 1602, "shade_out_threshold": 30994, "cutoff_threshold": 43810, "taper_rate": 0.125},
                "illness_separated_each": {"max_offset": 2040, "shade_out_threshold": 33732, "cutoff_threshold": 50052, "taper_rate": 0.125},
            },
            "medicare_levy": {
                "rate": 0.02,
                "shade_in_rate": 0.10,
                "single": {"lower": 27222, "upper": 34027},
                "sapto_single": {"lower": 43020, "upper": 53775},
                "family": {"lower": 45907, "upper": 57383, "child_lower_increment": 4216, "child_upper_increment": 5270},
                "family_sapto": {"lower": 59886, "upper": 74857, "child_lower_increment": 4216, "child_upper_increment": 5270},
            },
            "medicare_levy_surcharge": {
                "single_thresholds": {"tier0_max": 97000, "tier1_max": 113000, "tier2_max": 151000},
                "family_base_multiplier": 2,
                "family_child_increment_after_first": 1500,
                "rates": {"tier0": 0.0, "tier1": 0.01, "tier2": 0.0125, "tier3": 0.015},
            },
            "help_repayment": {
                "method": "whole_of_income",
                "brackets": [
                    {"min": 0, "max": 54434, "rate": 0.0},
                    {"min": 54434, "max": 62850, "rate": 0.01},
                    {"min": 62850, "max": 66620, "rate": 0.02},
                    {"min": 66620, "max": 70618, "rate": 0.025},
                    {"min": 70618, "max": 74855, "rate": 0.03},
                    {"min": 74855, "max": 79346, "rate": 0.035},
                    {"min": 79346, "max": 84107, "rate": 0.04},
                    {"min": 84107, "max": 89154, "rate": 0.045},
                    {"min": 89154, "max": 94503, "rate": 0.05},
                    {"min": 94503, "max": 100174, "rate": 0.055},
                    {"min": 100174, "max": 106185, "rate": 0.06},
                    {"min": 106185, "max": 112556, "rate": 0.065},
                    {"min": 112556, "max": 119309, "rate": 0.07},
                    {"min": 119309, "max": 126467, "rate": 0.075},
                    {"min": 126467, "max": 134056, "rate": 0.08},
                    {"min": 134056, "max": 142100, "rate": 0.085},
                    {"min": 142100, "max": 150626, "rate": 0.09},
                    {"min": 150626, "max": 159663, "rate": 0.095},
                    {"min": 159663, "max": None, "rate": 0.10},
                ],
            },
            "deductions_and_super": {
                "wfh_fixed_rate_per_hour": 0.70,
                "car_cents_per_km": 0.88,
                "car_km_cap": 5000,
                "concessional_cap": 30000,
                "carry_forward_tsb_limit": 500000,
                "div_293_threshold": 250000,
                "div_293_rate": 0.15,
                "super_guarantee_rate": 0.115,
                "sg_max_contrib_base_quarterly": 65070,
            },
            "business": {
                "sbe_turnover_threshold": 10000000,
                "iawo_asset_threshold": 20000,
                "sbito_rate": 0.16,
                "sbito_max_offset": 1000,
                "sbito_turnover_threshold": 5000000,
                "company_bre_rate": 0.25,
                "company_standard_rate": 0.30,
                "company_bre_turnover_threshold": 50000000,
                "company_bre_passive_income_max_pct": 80,
                "gst_threshold": 75000,
                "gst_nfp_threshold": 150000,
                "gst_taxi_rideshare_threshold": 0,
                "div_7a_benchmark_interest_rate": 0.0877,
            },
        },
        "2025-26": {
            "cgt_discount_rate": 0.50,
            "resident_brackets": [
                {"min": 0, "max": 18200, "base_tax": 0, "rate": 0.0},
                {"min": 18200, "max": 45000, "base_tax": 0, "rate": 0.16},
                {"min": 45000, "max": 135000, "base_tax": 4288, "rate": 0.30},
                {"min": 135000, "max": 190000, "base_tax": 31288, "rate": 0.37},
                {"min": 190000, "max": None, "base_tax": 51638, "rate": 0.45},
            ],
            "foreign_resident_brackets": [
                {"min": 0, "max": 135000, "base_tax": 0, "rate": 0.30},
                {"min": 135000, "max": 190000, "base_tax": 40500, "rate": 0.37},
                {"min": 190000, "max": None, "base_tax": 60850, "rate": 0.45},
            ],
            "working_holiday_maker_brackets": [
                {"min": 0, "max": 45000, "base_tax": 0, "rate": 0.15},
                {"min": 45000, "max": 135000, "base_tax": 6750, "rate": 0.30},
                {"min": 135000, "max": 190000, "base_tax": 33750, "rate": 0.37},
                {"min": 190000, "max": None, "base_tax": 54100, "rate": 0.45},
            ],
            "lito": {
                "max_offset": 700,
                "full_threshold": 37500,
                "taper_1_rate": 0.05,
                "taper_1_threshold": 45000,
                "offset_at_45000": 325,
                "taper_2_rate": 0.015,
                "cutoff_threshold": 66667,
            },
            "sapto": {
                "single": {"max_offset": 2230, "shade_out_threshold": 34919, "cutoff_threshold": 52759, "taper_rate": 0.125},
                "couple_each": {"max_offset": 1602, "shade_out_threshold": 30994, "cutoff_threshold": 43810, "taper_rate": 0.125},
                "illness_separated_each": {"max_offset": 2040, "shade_out_threshold": 33732, "cutoff_threshold": 50052, "taper_rate": 0.125},
            },
            "medicare_levy": {
                "rate": 0.02,
                "shade_in_rate": 0.10,
                "single": {"lower": 28011, "upper": 35013},
                "sapto_single": {"lower": 44268, "upper": 55335},
                "family": {"lower": 47238, "upper": 59047, "child_lower_increment": 4338, "child_upper_increment": 5423},
                "family_sapto": {"lower": 61623, "upper": 77028, "child_lower_increment": 4338, "child_upper_increment": 5423},
            },
            "medicare_levy_surcharge": {
                "single_thresholds": {"tier0_max": 101000, "tier1_max": 118000, "tier2_max": 158000},
                "family_base_multiplier": 2,
                "family_child_increment_after_first": 1500,
                "rates": {"tier0": 0.0, "tier1": 0.01, "tier2": 0.0125, "tier3": 0.015},
            },
            "help_repayment": {
                "method": "marginal_plus_top_whole",
                "brackets": [
                    {"min": 0, "max": 67000, "type": "nil", "base": 0, "rate": 0.0},
                    {"min": 67000, "max": 125000, "type": "marginal_over_67000", "base": 0, "rate": 0.15, "over": 67000},
                    {"min": 125000, "max": 179285, "type": "marginal_over_125000", "base": 8700, "rate": 0.17, "over": 125000},
                    {"min": 179285, "max": None, "type": "whole_of_repayment_income", "base": 0, "rate": 0.10},
                ],
            },
            "deductions_and_super": {
                "wfh_fixed_rate_per_hour": 0.70,
                "car_cents_per_km": 0.88,
                "car_km_cap": 5000,
                "concessional_cap": 30000,
                "carry_forward_tsb_limit": 500000,
                "div_293_threshold": 250000,
                "div_293_rate": 0.15,
                "super_guarantee_rate": 0.12,
                "sg_max_contrib_base_quarterly": 62500,
            },
            "business": {
                "sbe_turnover_threshold": 10000000,
                "iawo_asset_threshold": 20000,
                "sbito_rate": 0.16,
                "sbito_max_offset": 1000,
                "sbito_turnover_threshold": 5000000,
                "company_bre_rate": 0.25,
                "company_standard_rate": 0.30,
                "company_bre_turnover_threshold": 50000000,
                "company_bre_passive_income_max_pct": 80,
                "gst_threshold": 75000,
                "gst_nfp_threshold": 150000,
                "gst_taxi_rideshare_threshold": 0,
                "div_7a_benchmark_interest_rate": 0.0837,
            },
        },
    },
}


def _round_aud(val: float | Decimal) -> float:
    d = val if isinstance(val, Decimal) else Decimal(str(val))
    if d < Decimal("0"):
        d = Decimal("0")
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def _pick_nz(*vals: Any, default: float = 0.0) -> float:
    """Return first numeric value that is non-None and != 0.0 (preserves negative losses)."""
    for v in vals:
        if v is None or isinstance(v, (bool, dict, list)):
            continue
        num = _num(v, 0.0)
        if num != 0.0:
            return num
    return default


def _merge_nz(primary: dict[str, Any], secondary: dict[str, Any]) -> dict[str, Any]:
    out = dict(primary)
    for k, v in secondary.items():
        if v is None or v == "":
            continue
        cur = out.get(k)
        if cur is None or cur == "" or (isinstance(cur, (int, float)) and not isinstance(cur, bool) and cur == 0.0):
            out[k] = v
    return out


def _get_fy_table(fy: str) -> dict[str, Any]:
    kb = load_country_tax_kb("AU", fallback=BUILTIN_AU_KB)
    fys = kb.get("financial_years") or BUILTIN_AU_KB["financial_years"]
    return fys.get(fy) or fys.get("2025-26") or BUILTIN_AU_KB["financial_years"]["2025-26"]


def _normalize_residency(raw_res: Any) -> str:
    s = str(raw_res or "resident").strip().lower().replace("-", "_").replace(" ", "_")
    if "whm" in s or "working_holiday" in s or "417" in s or "462" in s:
        return "whm"
    if "foreign" in s or "non_resident" in s or "nonresident" in s or s == "nri":
        return "foreign_resident"
    if "temp" in s:
        return "temporary_resident"
    return "resident"


def _normalize_entity(raw: dict[str, Any], prof: dict[str, Any], bp: dict[str, Any], ci: dict[str, Any]) -> str:
    ent = str(
        bp.get("entity_type")
        or prof.get("entity_type")
        or raw.get("entity_type")
        or ("company" if ci else "individual")
    ).strip().lower().replace("-", "_").replace(" ", "_")
    if ent in ("company", "pty_ltd", "domestic_company", "corporate"):
        return "company"
    if ent in ("sole_trader", "sole_proprietor", "abn", "abn_business"):
        return "sole_trader"
    if ent in ("partnership_trust", "partnership", "trust", "discretionary_trust", "unit_trust"):
        return "partnership_trust"
    return "individual"


def _compute_bracket_tax(taxable_income: float, brackets: list[dict[str, Any]]) -> tuple[float, list[dict[str, Any]]]:
    inc = max(0.0, taxable_income)
    total = 0.0
    rows: list[dict[str, Any]] = []
    for b in brackets:
        low = float(b.get("min", 0.0))
        high_raw = b.get("max")
        high = float(high_raw) if high_raw is not None else None
        rate = float(b.get("rate", 0.0))
        amt = max(0.0, (inc - low) if high is None else (min(inc, high) - low))
        t = amt * rate
        total += t
        rows.append(
            {
                "range": f"A${int(low):,}+" if high is None else f"A${int(low):,} – A${int(high):,}",
                "min": int(low),
                "max": int(high) if high is not None else None,
                "rate_pct": round(rate * 100, 2),
                "taxable_amount": _round_aud(amt),
                "tax": _round_aud(t),
            }
        )
    return _round_aud(total), rows


def _compute_lito(ti: float, lito_cfg: dict[str, Any]) -> float:
    if ti <= 0.0:
        return 0.0
    full_t = float(lito_cfg.get("full_threshold", 37500))
    t1_t = float(lito_cfg.get("taper_1_threshold", 45000))
    cut_t = float(lito_cfg.get("cutoff_threshold", 66667))
    max_off = float(lito_cfg.get("max_offset", 700))
    off_45 = float(lito_cfg.get("offset_at_45000", 325))
    r1 = float(lito_cfg.get("taper_1_rate", 0.05))
    r2 = float(lito_cfg.get("taper_2_rate", 0.015))
    if ti <= full_t:
        return max_off
    if ti <= t1_t:
        return _round_aud(max(0.0, max_off - (ti - full_t) * r1))
    if ti < cut_t:
        return _round_aud(max(0.0, off_45 - (ti - t1_t) * r2))
    return 0.0


def _compute_sapto(ti: float, sapto_cfg: dict[str, Any], family_status: str) -> float:
    if ti <= 0.0:
        return 0.0
    key = "single"
    if "illness" in family_status:
        key = "illness_separated_each"
    elif "couple" in family_status or "family" in family_status or "married" in family_status:
        key = "couple_each"
    tier = sapto_cfg.get(key) or sapto_cfg.get("single") or {}
    max_off = float(tier.get("max_offset", 2230))
    shade = float(tier.get("shade_out_threshold", 34919))
    cutoff = tier.get("cutoff_threshold")
    if cutoff is not None and ti >= float(cutoff):
        return 0.0
    taper = float(tier.get("taper_rate", 0.125))
    if ti <= shade:
        return max_off
    return _round_aud(max(0.0, max_off - (ti - shade) * taper))


def _compute_medicare_levy(
    ti: float,
    ml_cfg: dict[str, Any],
    family_status: str,
    children: int,
    sapto_eligible: bool,
) -> float:
    if ti <= 0.0:
        return 0.0
    rate = float(ml_cfg.get("rate", 0.02))
    shade_rate = float(ml_cfg.get("shade_in_rate", 0.10))
    is_family = (
        "family" in family_status
        or "couple" in family_status
        or "married" in family_status
        or "illness" in family_status
        or children > 0
    )
    if is_family:
        node = ml_cfg.get("family_sapto" if sapto_eligible else "family") or {}
        lower = float(node.get("lower", 47238)) + children * float(node.get("child_lower_increment", 4338))
        upper = float(node.get("upper", 59047)) + children * float(node.get("child_upper_increment", 5423))
    else:
        node = ml_cfg.get("sapto_single" if sapto_eligible else "single") or {}
        lower = float(node.get("lower", 28011))
        upper = float(node.get("upper", 35013))

    if ti <= lower:
        return 0.0
    if ti < upper:
        return _round_aud(min(ti * rate, (ti - lower) * shade_rate))
    return _round_aud(ti * rate)


def _compute_mls(
    mls_income: float,
    mls_cfg: dict[str, Any],
    has_cover: bool,
    family_status: str,
    children: int,
    days_without_cover: int | None,
) -> tuple[float, int, float]:
    if mls_income <= 0.0:
        return 0.0, 0, 0.0
    if has_cover and (days_without_cover is None or days_without_cover <= 0):
        return 0.0, 0, 0.0

    s_thresh = mls_cfg.get("single_thresholds") or {}
    t0 = float(s_thresh.get("tier0_max", 101000))
    t1 = float(s_thresh.get("tier1_max", 118000))
    t2 = float(s_thresh.get("tier2_max", 158000))

    is_family = (
        "family" in family_status
        or "couple" in family_status
        or "married" in family_status
        or "illness" in family_status
        or children > 0
    )
    if is_family:
        mult = float(mls_cfg.get("family_base_multiplier", 2))
        extra = max(0, children - 1) * float(mls_cfg.get("family_child_increment_after_first", 1500))
        t0 = t0 * mult + extra
        t1 = t1 * mult + extra
        t2 = t2 * mult + extra

    rates = mls_cfg.get("rates") or {}
    if mls_income <= t0:
        return 0.0, 0, 0.0
    if mls_income <= t1:
        tier, rate = 1, float(rates.get("tier1", 0.01))
    elif mls_income <= t2:
        tier, rate = 2, float(rates.get("tier2", 0.0125))
    else:
        tier, rate = 3, float(rates.get("tier3", 0.015))

    prorate = 1.0
    if days_without_cover is not None and days_without_cover > 0:
        prorate = min(1.0, days_without_cover / 365.0)
    return _round_aud(mls_income * rate * prorate), tier, rate


def _compute_help_repayment(
    ri: float,
    help_cfg: dict[str, Any],
    has_help_debt: bool,
    help_debt_balance: float | None,
) -> float:
    if not has_help_debt or ri <= 0.0:
        return 0.0
    method = str(help_cfg.get("method", "marginal_plus_top_whole"))
    brackets = help_cfg.get("brackets") or []
    sorted_brackets = sorted(
        brackets,
        key=lambda b: float("inf") if b.get("max") is None else float(b["max"]),
    )
    raw_rep = 0.0
    prev_max = 0.0
    for b in sorted_brackets:
        high = b.get("max")
        if high is None or ri <= float(high):
            if method == "whole_of_income":
                raw_rep = ri * float(b.get("rate", 0.0))
            else:
                btype = str(b.get("type", "nil"))
                if btype == "nil":
                    raw_rep = 0.0
                elif btype == "whole_of_repayment_income":
                    raw_rep = ri * float(b.get("rate", 0.10))
                else:
                    base = float(b.get("base", 0.0))
                    over = float(b["over"]) if b.get("over") is not None else prev_max
                    rate = float(b.get("rate", 0.0))
                    raw_rep = base + max(0.0, ri - over) * rate
            break
        prev_max = float(high)

    rep = _round_aud(raw_rep)
    if help_debt_balance is not None and help_debt_balance > 0.0:
        rep = min(rep, _round_aud(help_debt_balance))
    return rep


def _normalize_au_input(raw: dict[str, Any]) -> dict[str, Any]:
    prof = coerce_plain_dict(raw.get("taxpayer_profile")) or coerce_plain_dict(raw.get("profile"))
    sal = coerce_plain_dict(raw.get("salary"))
    inc = coerce_plain_dict(raw.get("income"))
    hp = coerce_plain_dict(raw.get("house_property"))
    bp = _merge_nz(coerce_plain_dict(raw.get("business_profession")), coerce_plain_dict(raw.get("business")))
    ci = coerce_plain_dict(raw.get("company_income"))
    cg = coerce_plain_dict(raw.get("capital_gains"))
    raw_oi = raw.get("other_income")
    is_oi_obj = _is_mapping_or_model(raw_oi)
    oi = _merge_nz(coerce_plain_dict(raw_oi), coerce_plain_dict(raw.get("other_sources")))
    ded = coerce_plain_dict(raw.get("deductions"))
    tp = coerce_plain_dict(raw.get("taxes_paid"))

    fy = normalize_au_financial_year(
        raw.get("financial_year") or raw.get("tax_year") or raw.get("assessment_year"),
        default="2025-26",
    )
    residency = _normalize_residency(
        prof.get("residential_status")
        or prof.get("residency_status")
        or raw.get("residential_status")
        or raw.get("residency_status")
        or "resident"
    )
    entity_type = _normalize_entity(raw, prof, bp, ci)
    age = int(_num(prof.get("age", raw.get("age", 30)), 30))

    has_cover = pick_bool_flag(
        prof.get("has_private_hospital_cover"),
        raw.get("has_private_hospital_cover"),
        default=False,
    )
    days_without_cover_raw = prof.get(
        "days_without_private_hospital_cover",
        raw.get("days_without_private_hospital_cover"),
    )
    days_without_cover = int(_non_neg(days_without_cover_raw)) if days_without_cover_raw is not None else None
    family_status = str(
        prof.get("family_status", raw.get("family_status", "single")) or "single"
    ).strip().lower()
    dependent_children = max(
        0,
        int(_num(prof.get("dependent_children", raw.get("dependent_children", 0)), 0)),
    )
    explicit_sapto = pick_optional_bool(prof.get("sapto_eligible"), raw.get("sapto_eligible"))
    sapto_eligible = explicit_sapto if explicit_sapto is not None else (age >= 67)
    help_balance_raw = prof.get("help_debt_balance", raw.get("help_debt_balance"))
    help_debt_balance = _non_neg(help_balance_raw) if help_balance_raw is not None else None
    has_help_debt = pick_bool_flag(
        prof.get("has_help_debt"), raw.get("has_help_debt"), default=False
    ) or (help_debt_balance is not None and help_debt_balance > 0.0)

    raw_sal = raw.get("salary")
    scalar_sal = 0.0 if _is_mapping_or_model(raw_sal) else _non_neg(raw_sal)
    gross_salary = _non_neg(
        _pick_nz(sal.get("gross_salary"), inc.get("salary_wages"), raw.get("gross_salary"), raw.get("salary_wages"), scalar_sal)
    )
    franked_div_cash = _non_neg(
        _pick_nz(oi.get("franked_dividends"), inc.get("franked_dividend_cash"), raw.get("franked_dividends"))
    )
    franking_credits = _non_neg(
        _pick_nz(oi.get("franking_credits"), inc.get("franking_credits"), raw.get("franking_credits"))
    )
    unfranked_div = _non_neg(
        _pick_nz(oi.get("unfranked_dividends"), oi.get("dividends"), inc.get("unfranked_dividends"), raw.get("unfranked_dividends"))
    )
    bank_interest = _non_neg(
        _pick_nz(oi.get("bank_interest"), oi.get("savings_interest"), inc.get("bank_interest"), raw.get("bank_interest"))
    ) + _non_neg(_pick_nz(oi.get("fd_interest"), raw.get("fd_interest")))
    raw_other_inc = 0.0 if is_oi_obj else raw_oi
    other_income = _non_neg(
        _pick_nz(oi.get("other_taxable_income"), oi.get("other_income"), inc.get("other_income"), raw_other_inc)
    )
    rental_net_income = _pick_nz(
        oi.get("net_rental_income"), inc.get("net_rental_income"), hp.get("net_rental_income"), raw.get("net_rental_income")
    )

    au_ltcg_gross = _non_neg(
        _pick_nz(cg.get("au_ltcg_gross"), cg.get("ltcg_gross"), inc.get("gross_long_term_capital_gains"), raw.get("au_ltcg_gross"), raw.get("ltcg_gross"))
    )
    au_stcg_gross = _non_neg(
        _pick_nz(cg.get("au_stcg_gross"), cg.get("stcg_gross"), inc.get("short_term_capital_gains"), raw.get("au_stcg_gross"), raw.get("stcg_gross"))
    )
    capital_losses = _non_neg(
        _pick_nz(cg.get("capital_losses"), inc.get("capital_losses"), raw.get("capital_losses"))
    )
    held_over_12_months = pick_bool_flag(
        cg.get("held_over_12_months"), raw.get("held_over_12_months"), default=True
    )

    # Deductions
    wfh_hours = _non_neg(_pick_nz(ded.get("wfh_hours"), raw.get("wfh_hours")))
    wfh_ded_explicit = _non_neg(_pick_nz(ded.get("wfh_deduction"), raw.get("wfh_deduction")))
    car_km = _non_neg(_pick_nz(ded.get("car_km"), raw.get("car_km")))
    car_ded_explicit = _non_neg(_pick_nz(ded.get("car_deduction"), raw.get("car_deduction")))
    self_ed = _non_neg(
        _pick_nz(ded.get("self_education"), ded.get("self_education_expenses"), raw.get("self_education"), raw.get("self_education_expenses"))
    )
    dgr_donations = _non_neg(_pick_nz(ded.get("dgr_donations"), raw.get("dgr_donations")))
    personal_super = _non_neg(
        _pick_nz(ded.get("personal_super_contribution"), ded.get("personal_super_deductible"), raw.get("personal_super_contribution"))
    )
    concessional_super_input = _non_neg(
        _pick_nz(ded.get("concessional_super"), raw.get("concessional_super"))
    )
    employer_sg_super = _non_neg(
        _pick_nz(ded.get("employer_sg_super"), sal.get("employer_sg_super"), raw.get("employer_sg_super"))
    )
    prior_tsb = ded.get("prior_30_june_tsb", raw.get("prior_30_june_tsb"))
    unused_cf = _non_neg(_pick_nz(ded.get("unused_concessional_cap_carry_forward"), raw.get("unused_concessional_cap_carry_forward")))
    other_deductions = _non_neg(
        _pick_nz(ded.get("other_deductions"), ded.get("work_related_deductions"), raw.get("other_deductions"), raw.get("work_related_deductions"))
    )

    reportable_fb = _non_neg(
        _pick_nz(sal.get("reportable_fringe_benefits"), raw.get("reportable_fringe_benefits"))
    )
    net_inv_loss = _non_neg(
        _pick_nz(raw.get("net_investment_loss"), oi.get("net_investment_loss"), abs(min(0.0, rental_net_income)))
    )
    exempt_foreign = _non_neg(raw.get("exempt_foreign_employment_income", 0.0))

    # Business (Sole Trader, Partnership/Trust or Company)
    biz_turnover = _non_neg(
        _pick_nz(
            bp.get("turnover"),
            bp.get("abn_turnover"),
            bp.get("gross_revenue"),
            ci.get("trading_revenue"),
            prof.get("aggregated_turnover"),
            raw.get("turnover"),
            raw.get("abn_turnover"),
            raw.get("trading_revenue"),
        )
    )
    biz_expenses = _non_neg(
        _pick_nz(bp.get("operating_expenses"), ci.get("deductible_expenses"), raw.get("operating_expenses"), raw.get("deductible_expenses"))
    )
    asset_cost = _non_neg(
        _pick_nz(bp.get("asset_cost"), bp.get("instant_asset_write_off"), raw.get("asset_cost"), raw.get("instant_asset_write_off"))
    )
    regular_business_profit = _non_neg(
        _pick_nz(bp.get("regular_business_profit"), bp.get("regular_business_net_profit"), raw.get("regular_business_profit"))
    )
    undistributed_trust_income = _non_neg(
        _pick_nz(bp.get("undistributed_trust_income"), raw.get("undistributed_trust_income"))
    )
    psi_passed = pick_optional_bool(
        bp.get("psi_results_test_passed"),
        bp.get("psi_passed"),
        raw.get("psi_results_test_passed"),
        raw.get("psi_passed"),
    )
    is_nfp = pick_bool_flag(bp.get("is_nfp"), prof.get("is_nfp"), raw.get("is_nfp"), default=False)
    is_rideshare = pick_bool_flag(
        bp.get("is_taxi_or_rideshare"),
        bp.get("is_rideshare"),
        raw.get("is_taxi_or_rideshare"),
        raw.get("is_rideshare"),
        default=False,
    )
    employee_ote = _non_neg(
        _pick_nz(bp.get("employee_ote_wages"), bp.get("employee_ote"), ci.get("employee_ote_wages"), raw.get("employee_ote_wages"), raw.get("employee_ote"))
    )
    sg_paid = _non_neg(_pick_nz(bp.get("sg_paid"), ci.get("sg_paid"), raw.get("sg_paid")))

    # Company specific
    trading_income = _non_neg(
        _pick_nz(ci.get("trading_revenue"), bp.get("trading_income"), bp.get("turnover"), raw.get("trading_revenue"), raw.get("trading_income"), raw.get("turnover"))
    )
    passive_income = _non_neg(
        _pick_nz(ci.get("passive_interest_income"), bp.get("passive_income"), raw.get("passive_interest_income"), raw.get("passive_income"))
    )
    company_expenses = _non_neg(
        _pick_nz(ci.get("deductible_expenses"), bp.get("operating_expenses"), raw.get("deductible_expenses"), raw.get("operating_expenses"))
    )
    explicit_bre = pick_optional_bool(
        bp.get("is_base_rate_entity"),
        prof.get("is_base_rate_entity"),
        raw.get("is_base_rate_entity"),
    )
    aggregated_turnover = _non_neg(
        prof.get("aggregated_turnover")
        if prof.get("aggregated_turnover") is not None
        else (
            bp.get("aggregated_turnover")
            if bp.get("aggregated_turnover") is not None
            else raw.get("aggregated_turnover", trading_income + passive_income)
        )
    )

    payg_withheld = _non_neg(
        _pick_nz(tp.get("payg_withheld"), tp.get("tds_salary"), raw.get("payg_withheld"))
    )
    payg_instalments = _non_neg(
        _pick_nz(tp.get("payg_instalments"), tp.get("advance_tax"), raw.get("payg_instalments"))
    )
    other_credits = _non_neg(tp.get("tds_other", 0.0)) + _non_neg(tp.get("self_assessment_tax", 0.0))

    return {
        "fy": fy,
        "name": str(prof.get("name", raw.get("name", "")) or ""),
        "age": age,
        "residency": residency,
        "entity_type": entity_type,
        "has_private_hospital_cover": has_cover,
        "days_without_cover": days_without_cover,
        "family_status": family_status,
        "dependent_children": dependent_children,
        "sapto_eligible": sapto_eligible,
        "has_help_debt": has_help_debt,
        "help_debt_balance": help_debt_balance,
        "gross_salary": gross_salary,
        "franked_div_cash": franked_div_cash,
        "franking_credits": franking_credits,
        "unfranked_div": unfranked_div,
        "bank_interest": bank_interest,
        "other_income": other_income,
        "rental_net_income": rental_net_income,
        "au_ltcg_gross": au_ltcg_gross,
        "au_stcg_gross": au_stcg_gross,
        "capital_losses": capital_losses,
        "held_over_12_months": held_over_12_months,
        "wfh_hours": wfh_hours,
        "wfh_ded_explicit": wfh_ded_explicit,
        "car_km": car_km,
        "car_ded_explicit": car_ded_explicit,
        "self_ed": self_ed,
        "dgr_donations": dgr_donations,
        "personal_super": personal_super,
        "concessional_super_input": concessional_super_input,
        "employer_sg_super": employer_sg_super,
        "prior_tsb": float(prior_tsb) if prior_tsb is not None else None,
        "unused_cf": unused_cf,
        "other_deductions": other_deductions,
        "reportable_fb": reportable_fb,
        "net_inv_loss": net_inv_loss,
        "exempt_foreign": exempt_foreign,
        "biz_turnover": biz_turnover,
        "biz_expenses": biz_expenses,
        "asset_cost": asset_cost,
        "regular_business_profit": regular_business_profit,
        "undistributed_trust_income": undistributed_trust_income,
        "psi_passed": psi_passed,
        "is_nfp": is_nfp,
        "is_rideshare": is_rideshare,
        "employee_ote": employee_ote,
        "sg_paid": sg_paid,
        "trading_income": trading_income,
        "passive_income": passive_income,
        "company_expenses": company_expenses,
        "explicit_bre": explicit_bre,
        "aggregated_turnover": aggregated_turnover,
        "payg_withheld": payg_withheld,
        "payg_instalments": payg_instalments,
        "other_credits": other_credits,
    }


def _compute_company(norm: dict[str, Any], fy_tbl: dict[str, Any]) -> dict[str, Any]:
    fy = norm["fy"]
    biz_cfg = fy_tbl.get("business") or {}
    ded_cfg = fy_tbl.get("deductions_and_super") or {}

    trading = norm["trading_income"]
    passive = norm["passive_income"]
    total_assessable = trading + passive
    expenses = norm["company_expenses"]
    ti = _round_aud(max(0.0, total_assessable - expenses))

    brepi_pct = round((passive / total_assessable) * 100.0, 2) if total_assessable > 0 else 0.0
    bre_turnover_limit = float(biz_cfg.get("company_bre_turnover_threshold", 50_000_000))
    bre_passive_cap = float(biz_cfg.get("company_bre_passive_income_max_pct", 80))

    if norm["explicit_bre"] is False:
        is_bre = False
    elif norm["explicit_bre"] is True:
        is_bre = True
    else:
        is_bre = (norm["aggregated_turnover"] < bre_turnover_limit) and (brepi_pct <= bre_passive_cap)

    bre_rate = float(biz_cfg.get("company_bre_rate", 0.25))
    std_rate = float(biz_cfg.get("company_standard_rate", 0.30))

    sg_rate = float(ded_cfg.get("super_guarantee_rate", 0.12))
    expected_sg = _round_aud(norm["employee_ote"] * sg_rate)
    sg_shortfall = _round_aud(max(0.0, expected_sg - norm["sg_paid"])) if norm["employee_ote"] > 0 else 0.0

    gst_thresh = float(biz_cfg.get("gst_nfp_threshold", 150000) if norm["is_nfp"] else biz_cfg.get("gst_threshold", 75000))
    gst_required = (norm["aggregated_turnover"] > 0 and norm["is_rideshare"]) or (norm["aggregated_turnover"] >= gst_thresh)

    taxes_paid = _round_aud(norm["payg_withheld"] + norm["payg_instalments"] + norm["other_credits"])

    def _build_co_regime(name: str, rate: float) -> dict[str, Any]:
        tax = _round_aud(ti * rate)
        net_pay = _round_aud(max(0.0, tax - taxes_paid))
        ref_due = _round_aud(max(0.0, taxes_paid - tax))
        eff = round((tax / ti) * 100.0, 2) if ti > 0 else round(rate * 100.0, 2)
        return {
            "regime": name,
            "entity_type": "company",
            "assessable_income": _round_aud(total_assessable),
            "gross_total_income": _round_aud(total_assessable),
            "exemptions_total": 0.0,
            "standard_deduction": 0.0,
            "chapter_via_deductions": _round_aud(expenses),
            "total_deductions": _round_aud(expenses),
            "normal_taxable_income": ti,
            "special_rate_income": 0.0,
            "special_rate_taxable_income": 0.0,
            "total_taxable_income": ti,
            "basic_tax": tax,
            "slab_tax": tax,
            "tax_on_normal_income": tax,
            "special_rate_tax": 0.0,
            "tax_on_special_income": 0.0,
            "rebate_87a": 0.0,
            "marginal_relief": 0.0,
            "tax_after_rebate": tax,
            "surcharge": 0.0,
            "surcharge_marginal_relief": 0.0,
            "cess": 0.0,
            "lito_offset": 0.0,
            "sapto_offset": 0.0,
            "sbito_offset": 0.0,
            "small_business_tax_offset": 0.0,
            "medicare_levy": 0.0,
            "medicare_levy_surcharge": 0.0,
            "mls": 0.0,
            "help_repayment": 0.0,
            "hecs_help_repayment": 0.0,
            "franking_credit_offset": 0.0,
            "franking_offset": 0.0,
            "division_293_tax": 0.0,
            "corporate_tax_rate_pct": round(rate * 100.0, 2),
            "max_franking_rate_pct": round(rate * 100.0, 2),
            "franking_credits_generated": tax,
            "is_base_rate_entity": rate == bre_rate,
            "brepi_pct": brepi_pct,
            "gst_registration_required": gst_required,
            "sg_rate_pct": round(sg_rate * 100.0, 2),
            "sg_shortfall": sg_shortfall,
            "total_tax_liability": tax,
            "interest_and_fees": {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total": 0},
            "taxes_paid_total": taxes_paid,
            "net_tax_payable": net_pay,
            "refund_due": ref_due,
            "effective_tax_rate_pct": eff,
            "slab_breakdown": [
                {
                    "range": f"Flat {int(round(rate * 100))}% Company Rate ({'BRE' if rate == bre_rate else 'Standard'})",
                    "min": 0,
                    "max": None,
                    "rate_pct": round(rate * 100.0, 2),
                    "taxable_amount": ti,
                    "tax": tax,
                }
            ],
            "deductions_breakdown": {"deductible_expenses": _round_aud(expenses), "total_deductions": _round_aud(expenses)},
            "deduction_breakdown": {"deductible_expenses": _round_aud(expenses), "total_deductions": _round_aud(expenses)},
        }

    selected_rate = bre_rate if is_bre else std_rate
    selected_res = _build_co_regime("base_rate_entity" if is_bre else "standard_company", selected_rate)
    bre_res = _build_co_regime("base_rate_entity", bre_rate)
    std_res = _build_co_regime("standard_company", std_rate)
    savings = _round_aud(max(0.0, std_res["total_tax_liability"] - selected_res["total_tax_liability"]))

    summary = (
        f"FY {fy} Company Tax Return: {'25% Base Rate Entity' if is_bre else '30% Standard Corporate Rate'} "
        f"(BREPI {brepi_pct}% {'<=' if brepi_pct <= bre_passive_cap else '>'} 80% threshold). "
        f"Tax payable: A${selected_res['total_tax_liability']:,.2f}."
    )
    itr_form = {
        "form": "Company Tax Return",
        "recommended": "Company Tax Return (NAT 0656)",
        "title": "ATO Company Tax Return (NAT 0656)",
        "reasons": [
            f"Aggregated turnover A${norm['aggregated_turnover']:,.2f} (< A$50M) and BREPI {brepi_pct}%."
            if is_bre
            else f"Standard 30% rate applies (BREPI {brepi_pct}% > 80% or explicit non-BRE).",
            f"Div 7A benchmark interest rate for FY {fy}: {float(biz_cfg.get('div_7a_benchmark_interest_rate', 0.0837))*100:.2f}%.",
        ],
        "disqualifiers_triggered": [],
    }
    explanations = [
        {
            "id": "au_bre_eligibility",
            "label": "Base Rate Entity (25% vs 30%) Test",
            "eli5": f"BREPI is {brepi_pct}% (<= 80% cap) and aggregated turnover is A${norm['aggregated_turnover']:,.0f} (< A$50M), qualifying for {int(selected_rate*100)}% tax.",
            "amount_new": selected_res["total_tax_liability"],
            "amount_old": std_res["total_tax_liability"],
        },
        {
            "id": "au_franking_account",
            "label": "Franking Account Credits Generated",
            "eli5": f"Paying A${selected_res['total_tax_liability']:,.2f} corporate tax credits your franking account (max franking rate {int(selected_rate*100)}%).",
            "amount_new": selected_res["franking_credits_generated"],
            "amount_old": std_res["franking_credits_generated"],
        },
        {
            "id": "au_div7a_sg",
            "label": "Super Guarantee (SG) & Division 7A Compliance",
            "eli5": f"FY {fy} SG rate is {sg_rate*100:.1f}% and Div 7A shareholder loan benchmark rate is {float(biz_cfg.get('div_7a_benchmark_interest_rate', 0.0837))*100:.2f}%.",
            "amount_new": sg_shortfall,
            "amount_old": 0.0,
        },
    ]
    return {
        "country": "AU",
        "currency": "AUD",
        "currency_symbol": "A$",
        "assessment_year": fy,
        "financial_year": fy,
        "entity_type": "company",
        "recommended_regime": "base_rate_entity" if is_bre else "standard_company",
        "net_savings": savings,
        "tax_savings_by_switching": savings,
        "recommendation_summary": summary,
        "regime_comparison_summary": summary,
        "itr_form": itr_form,
        "itr_form_recommendation": itr_form,
        "new_regime": selected_res,
        "old_regime": std_res if is_bre else bre_res,
        "selected_regime_result": selected_res,
        "gst_registration_required": gst_required,
        "sg_shortfall": sg_shortfall,
        "schedules": {"company": selected_res},
        "explanations": explanations,
        "line_item_explanations": explanations,
    }


def calculate(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Compute Australian (ATO) deterministic tax for FY 2024-25 or FY 2025-26."""
    raw = to_plain_dict(payload)
    norm = _normalize_au_input(raw)
    fy = norm["fy"]
    fy_tbl = _get_fy_table(fy)

    if norm["entity_type"] == "company":
        return _compute_company(norm, fy_tbl)

    ded_cfg = fy_tbl.get("deductions_and_super") or {}
    biz_cfg = fy_tbl.get("business") or {}
    residency = norm["residency"]
    is_resident = residency in ("resident", "temporary_resident")
    is_full_resident = residency == "resident"
    is_whm = residency == "whm"

    # 1. Business (Sole Trader) net income + IAWO (<$20k immediate vs 15% SBE general pool >=$20k)
    sbe_limit = float(biz_cfg.get("sbe_turnover_threshold", 10_000_000))
    iawo_thresh = float(biz_cfg.get("iawo_asset_threshold", 20_000))
    asset_cost = norm["asset_cost"]
    iawo_claimed = 0.0
    sbe_pool_dep = 0.0
    if asset_cost > 0.0:
        if norm["biz_turnover"] < sbe_limit and asset_cost < iawo_thresh:
            iawo_claimed = asset_cost
        else:
            sbe_pool_dep = _round_aud(asset_cost * 0.15)
    net_sb_income = max(0.0, norm["biz_turnover"] - norm["biz_expenses"] - iawo_claimed - sbe_pool_dep)
    if norm["entity_type"] == "partnership_trust" and norm["biz_turnover"] == 0.0 and norm.get("regular_business_profit", 0.0) > 0.0:
        net_sb_income = norm["regular_business_profit"]

    gst_thresh = float(biz_cfg.get("gst_nfp_threshold", 150000) if norm["is_nfp"] else biz_cfg.get("gst_threshold", 75000))
    gst_required = (norm["biz_turnover"] > 0 and norm["is_rideshare"]) or (norm["biz_turnover"] >= gst_thresh)
    sg_rate = float(ded_cfg.get("super_guarantee_rate", 0.12))
    expected_sg = _round_aud(norm["employee_ote"] * sg_rate)
    sg_shortfall = _round_aud(max(0.0, expected_sg - norm["sg_paid"])) if norm["employee_ote"] > 0 else 0.0

    # 2. CGT (offset losses against undiscounted/short-term gains first, then 50% discount for residents)
    rem_loss = norm["capital_losses"]
    net_stcg = max(0.0, norm["au_stcg_gross"] - rem_loss)
    rem_loss = max(0.0, rem_loss - norm["au_stcg_gross"])
    net_ltcg_before_disc = max(0.0, norm["au_ltcg_gross"] - rem_loss)
    cgt_disc_rate = float(fy_tbl.get("cgt_discount_rate", 0.50))
    if is_full_resident and norm["held_over_12_months"] and not is_whm:
        net_ltcg = _round_aud(net_ltcg_before_disc * (1.0 - cgt_disc_rate))
    else:
        net_ltcg = _round_aud(net_ltcg_before_disc)
    net_cgt = _round_aud(net_stcg + net_ltcg)

    # 3. Dividends & Other Income
    franking_credits = norm["franking_credits"] if is_full_resident else 0.0
    grossed_up_div = norm["franked_div_cash"] + franking_credits
    assessable_income = _round_aud(
        norm["gross_salary"]
        + net_sb_income
        + grossed_up_div
        + norm["unfranked_div"]
        + norm["bank_interest"]
        + norm["other_income"]
        + norm["rental_net_income"]
        + net_cgt
    )

    # 4. Deductions
    wfh_rate = float(ded_cfg.get("wfh_fixed_rate_per_hour", 0.70))
    wfh_ded = _round_aud(norm["wfh_hours"] * wfh_rate) if norm["wfh_hours"] > 0 else _round_aud(norm["wfh_ded_explicit"])

    car_rate = float(ded_cfg.get("car_cents_per_km", 0.88))
    car_cap = float(ded_cfg.get("car_km_cap", 5000))
    car_ded = _round_aud(min(norm["car_km"], car_cap) * car_rate) if norm["car_km"] > 0 else _round_aud(norm["car_ded_explicit"])

    dgr_ded = _round_aud(norm["dgr_donations"]) if norm["dgr_donations"] >= 2.0 else 0.0
    self_ed_ded = _round_aud(norm["self_ed"])

    concessional_cap = float(ded_cfg.get("concessional_cap", 30_000))
    tsb_limit = float(ded_cfg.get("carry_forward_tsb_limit", 500_000))
    cf_avail = norm["unused_cf"] if (norm["prior_tsb"] is None or norm["prior_tsb"] < tsb_limit) else 0.0
    effective_super_cap = concessional_cap + cf_avail
    other_concessional = norm["employer_sg_super"]
    super_room = max(0.0, effective_super_cap - other_concessional)
    personal_super_ded = _round_aud(min(norm["personal_super"], super_room))

    total_deductions = _round_aud(wfh_ded + car_ded + self_ed_ded + dgr_ded + personal_super_ded + norm["other_deductions"])
    undistributed_trust = (
        min(max(0.0, assessable_income - total_deductions), norm.get("undistributed_trust_income", 0.0))
        if norm["entity_type"] == "partnership_trust"
        else 0.0
    )
    s99a_trustee_tax = _round_aud(undistributed_trust * 0.47) if undistributed_trust > 0.0 else 0.0
    taxable_income = _round_aud(max(0.0, assessable_income - total_deductions - undistributed_trust))

    # 5. Brackets
    if residency == "foreign_resident":
        brackets = fy_tbl.get("foreign_resident_brackets") or []
    elif is_whm:
        brackets = fy_tbl.get("working_holiday_maker_brackets") or []
    else:
        brackets = fy_tbl.get("resident_brackets") or []

    basic_tax, slab_rows = _compute_bracket_tax(taxable_income, brackets)

    # 6. Non-refundable Offsets (LITO, SAPTO, SBITO)
    rebate_income = _round_aud(taxable_income + personal_super_ded + norm["reportable_fb"] + norm["net_inv_loss"])
    lito = _compute_lito(taxable_income, fy_tbl.get("lito") or {}) if (is_resident and not is_whm) else 0.0
    sapto = _compute_sapto(rebate_income, fy_tbl.get("sapto") or {}, norm["family_status"]) if (is_resident and not is_whm and norm["sapto_eligible"]) else 0.0
    sbito = 0.0
    sbito_limit = float(biz_cfg.get("sbito_turnover_threshold", 5_000_000))
    if is_resident and not is_whm and norm["entity_type"] == "sole_trader" and norm["biz_turnover"] < sbito_limit and norm["psi_passed"] is not False and net_sb_income > 0 and taxable_income > 0:
        sbito_rate = float(biz_cfg.get("sbito_rate", 0.16))
        sbito_cap = float(biz_cfg.get("sbito_max_offset", 1000))
        sb_share = min(1.0, net_sb_income / taxable_income)
        sbito = _round_aud(min(sbito_cap, basic_tax * sb_share * sbito_rate))

    non_refundable_total = lito + sapto + sbito
    basic_after_offsets = _round_aud(max(0.0, basic_tax - non_refundable_total))

    # 7. Medicare Levy, MLS, HELP, Div 293
    medicare_levy = (
        _compute_medicare_levy(
            taxable_income,
            fy_tbl.get("medicare_levy") or {},
            norm["family_status"],
            norm["dependent_children"],
            sapto > 0.0 or norm["sapto_eligible"],
        )
        if (is_resident and not is_whm)
        else 0.0
    )

    reportable_super = personal_super_ded
    mls_and_repayment_income = _round_aud(
        taxable_income
        + reportable_super
        + norm["reportable_fb"]
        + norm["net_inv_loss"]
        + norm["exempt_foreign"]
    )
    mls, mls_tier, _ = (
        _compute_mls(
            mls_and_repayment_income,
            fy_tbl.get("medicare_levy_surcharge") or {},
            norm["has_private_hospital_cover"],
            norm["family_status"],
            norm["dependent_children"],
            norm["days_without_cover"],
        )
        if (is_resident and not is_whm)
        else (0.0, 0, 0.0)
    )

    help_repayment = _compute_help_repayment(
        mls_and_repayment_income,
        fy_tbl.get("help_repayment") or {},
        norm["has_help_debt"],
        norm["help_debt_balance"],
    )

    total_concessional_for_div293 = max(norm["concessional_super_input"], personal_super_ded + norm["employer_sg_super"])
    div293_thresh = float(ded_cfg.get("div_293_threshold", 250_000))
    div293_rate = float(ded_cfg.get("div_293_rate", 0.15))
    # Div 293 income = taxable income + reportable fb + net inv loss + concessional super
    div293_income = taxable_income + norm["reportable_fb"] + norm["net_inv_loss"] + total_concessional_for_div293
    div293_tax = _round_aud(min(total_concessional_for_div293, max(0.0, div293_income - div293_thresh)) * div293_rate)

    # 8. Refundable Franking Credit Offset (+ optional s 99A trustee tax on undistributed trust income)
    raw_tax_before_franking = basic_after_offsets + medicare_levy + mls + help_repayment + div293_tax + s99a_trustee_tax
    total_tax_liability = _round_aud(max(0.0, raw_tax_before_franking - franking_credits))
    excess_franking_refund = _round_aud(max(0.0, franking_credits - raw_tax_before_franking))

    taxes_paid = _round_aud(norm["payg_withheld"] + norm["payg_instalments"] + norm["other_credits"])
    net_tax_payable = _round_aud(max(0.0, total_tax_liability - taxes_paid))
    refund_due = _round_aud(max(0.0, (taxes_paid + excess_franking_refund) - total_tax_liability))
    eff_rate = round((total_tax_liability / assessable_income) * 100.0, 2) if assessable_income > 0 else 0.0

    ded_breakdown = {
        "wfh_deduction": wfh_ded,
        "car_deduction": car_ded,
        "self_education": self_ed_ded,
        "dgr_donations": dgr_ded,
        "personal_super_contribution": personal_super_ded,
        "other_deductions": _round_aud(norm["other_deductions"]),
        "total_deductions": total_deductions,
    }

    primary_reg = {
        "regime": "resident_stage3" if is_resident and not is_whm else residency,
        "entity_type": norm["entity_type"],
        "residency_status": residency,
        "assessable_income": assessable_income,
        "gross_total_income": assessable_income,
        "exemptions_total": _round_aud(norm["au_ltcg_gross"] - net_ltcg) if is_full_resident and norm["held_over_12_months"] else 0.0,
        "standard_deduction": 0.0,
        "chapter_via_deductions": total_deductions,
        "total_deductions": total_deductions,
        "deductions_total": total_deductions,
        "normal_taxable_income": taxable_income,
        "special_rate_income": net_cgt,
        "special_rate_taxable_income": net_cgt,
        "total_taxable_income": taxable_income,
        "mls_and_repayment_income": mls_and_repayment_income,
        "basic_tax": basic_tax,
        "slab_tax": basic_tax,
        "tax_on_normal_income": basic_tax,
        "special_rate_tax": 0.0,
        "tax_on_special_income": 0.0,
        "rebate_87a": round(lito + sapto + sbito, 2),
        "marginal_relief": 0.0,
        "tax_after_rebate": basic_after_offsets,
        "surcharge": round(mls + div293_tax, 2),
        "surcharge_marginal_relief": 0.0,
        "cess": medicare_levy,
        "lito_offset": lito,
        "sapto_offset": sapto,
        "sbito_offset": sbito,
        "small_business_tax_offset": sbito,
        "medicare_levy": medicare_levy,
        "medicare_levy_surcharge": mls,
        "mls": mls,
        "mls_tier": mls_tier,
        "help_repayment": help_repayment,
        "hecs_help_repayment": help_repayment,
        "franking_credit_offset": franking_credits,
        "franking_offset": franking_credits,
        "division_293_tax": div293_tax,
        "s99a_trustee_tax": s99a_trustee_tax,
        "iawo_deduction": _round_aud(iawo_claimed),
        "sbe_pool_depreciation": sbe_pool_dep,
        "net_small_business_income": _round_aud(net_sb_income),
        "gst_registration_required": gst_required,
        "sg_rate_pct": round(sg_rate * 100.0, 2),
        "sg_shortfall": sg_shortfall,
        "payg_instalment_quarterly": _round_aud(total_tax_liability / 4.0) if norm["entity_type"] == "sole_trader" else 0.0,
        "total_tax_liability": total_tax_liability,
        "interest_and_fees": {"sec_234a": 0, "sec_234b": 0, "sec_234c": 0, "sec_234f": 0, "total": 0},
        "taxes_paid_total": taxes_paid,
        "net_tax_payable": net_tax_payable,
        "refund_due": refund_due,
        "effective_tax_rate_pct": eff_rate,
        "slab_breakdown": slab_rows,
        "deductions_breakdown": ded_breakdown,
        "deduction_breakdown": ded_breakdown,
    }

    # Comparative baseline without personal super / deductions for dual-card alignment
    comparative_tax_no_ded = _compute_bracket_tax(assessable_income, brackets)[0]
    comparative_reg = {
        **primary_reg,
        "regime": "without_deductions",
        "total_deductions": 0.0,
        "chapter_via_deductions": 0.0,
        "normal_taxable_income": assessable_income,
        "total_taxable_income": assessable_income,
        "basic_tax": comparative_tax_no_ded,
        "slab_tax": comparative_tax_no_ded,
    }

    form_name = (
        "Partnership / Trust Tax Return"
        if norm["entity_type"] == "partnership_trust"
        else (
            "Individual Tax Return + Business Schedule"
            if norm["entity_type"] == "sole_trader"
            else "Individual Tax Return (myTax)"
        )
    )
    itr_form = {
        "form": form_name,
        "recommended": form_name,
        "title": f"ATO {form_name} (FY {fy})",
        "reasons": [
            f"Residency status: {residency.replace('_', ' ').title()} under ITAA 1936 s 6(1).",
            (
                "Flow-through partnership/trust distribution taxed at partner/beneficiary marginal rates (47% s 99A on undistributed trust income)."
                if norm["entity_type"] == "partnership_trust"
                else (
                    "Includes Business and Professional Items Schedule (SBITO + IAWO)."
                    if norm["entity_type"] == "sole_trader"
                    else "Individual income, deductions, Medicare Levy, and offsets."
                )
            ),
        ],
        "disqualifiers_triggered": [],
    }
    summary = (
        f"AU FY {fy} ({residency.replace('_', ' ').title()}): Taxable income A${taxable_income:,.2f}, "
        f"Total tax payable A${total_tax_liability:,.2f} (PAYG credited A${taxes_paid:,.2f}; "
        f"{'Refund A$' + f'{refund_due:,.2f}' if refund_due > 0 else 'Net payable A$' + f'{net_tax_payable:,.2f}'})."
    )
    explanations = [
        {
            "id": "au_brackets_stage3",
            "label": f"ATO Income Tax Brackets (FY {fy} — {residency.replace('_', ' ').title()})",
            "eli5": f"Basic tax on A${taxable_income:,.2f} taxable income is A${basic_tax:,.2f} before offsets, Medicare Levy, and HELP.",
            "amount_new": basic_tax,
            "amount_old": comparative_tax_no_ded,
        },
        {
            "id": "au_medicare_and_mls",
            "label": "Medicare Levy (2%) & Medicare Levy Surcharge (MLS)",
            "eli5": (
                f"2% Medicare Levy is A${medicare_levy:,.2f}. "
                + (
                    f"Without private hospital cover, MLS Tier {mls_tier} adds A${mls:,.2f} on MLS income of A${mls_and_repayment_income:,.2f}."
                    if mls > 0
                    else "Private hospital cover or income threshold yields A$0.00 MLS."
                )
            ),
            "amount_new": _round_aud(medicare_levy + mls),
            "amount_old": medicare_levy,
        },
        {
            "id": "au_offsets_and_help",
            "label": "Tax Offsets (LITO/SAPTO/SBITO/Franking) & HELP Repayment",
            "eli5": (
                f"Non-refundable offsets: LITO A${lito:,.2f}, SAPTO A${sapto:,.2f}, SBITO A${sbito:,.2f}; "
                f"Refundable franking credit offset: A${franking_credits:,.2f}; HELP repayment: A${help_repayment:,.2f}."
            ),
            "amount_new": _round_aud(lito + sapto + sbito + franking_credits),
            "amount_old": help_repayment,
        },
    ]

    return {
        "country": "AU",
        "currency": "AUD",
        "currency_symbol": "A$",
        "assessment_year": fy,
        "financial_year": fy,
        "entity_type": norm["entity_type"],
        "recommended_regime": primary_reg["regime"],
        "net_savings": _round_aud(max(0.0, comparative_tax_no_ded - basic_after_offsets)),
        "tax_savings_by_switching": _round_aud(max(0.0, comparative_tax_no_ded - basic_after_offsets)),
        "recommendation_summary": summary,
        "regime_comparison_summary": summary,
        "itr_form": itr_form,
        "itr_form_recommendation": itr_form,
        "new_regime": primary_reg,
        "old_regime": comparative_reg,
        "selected_regime_result": primary_reg,
        "gst_registration_required": gst_required,
        "sg_shortfall": sg_shortfall,
        "schedules": {"au_summary": primary_reg},
        "explanations": explanations,
        "line_item_explanations": explanations,
    }


def export_return_json(payload: dict[str, Any] | Any) -> dict[str, Any]:
    """Generate structured ATO myTax / Business / Company return summary JSON."""
    calc = calculate(payload)
    reg = calc["selected_regime_result"]
    return {
        "country": "AU",
        "form_type": calc["itr_form"]["recommended"],
        "financial_year": calc["financial_year"],
        "filename": f"ATO_{calc['entity_type'].upper()}_{calc['financial_year']}.json",
        "return_json": {
            "ATO_Return": {
                "FinancialYear": calc["financial_year"],
                "EntityType": calc["entity_type"],
                "Form": calc["itr_form"]["recommended"],
                "AssessableIncome": reg["assessable_income"],
                "TotalDeductions": reg["total_deductions"],
                "TaxableIncome": reg["total_taxable_income"],
                "BasicTax": reg["basic_tax"],
                "MedicareLevy": reg["medicare_levy"],
                "MedicareLevySurcharge": reg["medicare_levy_surcharge"],
                "HELPRepayment": reg["help_repayment"],
                "Offsets": {
                    "LITO": reg["lito_offset"],
                    "SAPTO": reg["sapto_offset"],
                    "SBITO": reg["sbito_offset"],
                    "FrankingCredit": reg["franking_credit_offset"],
                },
                "TotalTaxLiability": reg["total_tax_liability"],
                "TaxesPaid": reg["taxes_paid_total"],
                "NetPayable": reg["net_tax_payable"],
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
