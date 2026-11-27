"""TaxFiler Core Deterministic Tax Engine (`tax_engine`).

Provides 100% deterministic, rupee/cent-accurate multi-country tax calculation,
past-return auditing, proactive optimization, residential status determination,
and Income Tax Portal ITR/AIS JSON parsing & generation.
"""

from __future__ import annotations

import json
from typing import Any

from .countries import load_country_module
from .schemas import (
    AY_TO_FY,
    SUPPORTED_ASSESSMENT_YEARS,
    SUPPORTED_COUNTRIES,
    IndiaTaxCalculationInput,
    normalize_assessment_year,
    normalize_india_tax_input,
    to_plain_dict,
)

__all__ = [
    "SUPPORTED_ASSESSMENT_YEARS",
    "SUPPORTED_COUNTRIES",
    "AY_TO_FY",
    "IndiaTaxCalculationInput",
    "normalize_assessment_year",
    "normalize_india_tax_input",
    "get_supported_countries",
    "calculate_taxes",
    "audit_past_return",
    "optimize_taxes",
    "export_itr_json",
    "parse_itr_or_ais_json",
    "check_residential_status",
]


def get_supported_countries() -> list[dict[str, Any]]:
    """Return metadata for all countries supported by the tax engine."""
    return [dict(item) for item in SUPPORTED_COUNTRIES]


def calculate_taxes(payload: dict[str, Any] | Any, country: str = "IN") -> dict[str, Any]:
    """Compute full deterministic tax liability and regime comparison for `country`."""
    data = to_plain_dict(payload)
    resolved_country = str(data.get("country") or country or "IN").strip().upper()
    mod = load_country_module(resolved_country, "calculator")
    return mod.calculate(data)


def audit_past_return(payload: dict[str, Any] | Any, country: str = "IN") -> dict[str, Any]:
    """Audit a past filed tax return against Form 16, AIS/TIS, Form 26AS, and eligible deductions."""
    data = to_plain_dict(payload)
    resolved_country = str(data.get("country") or country or "IN").strip().upper()
    if resolved_country != "IN":
        raise ValueError("Past return auditing is currently implemented for country='IN'.")
    mod = load_country_module("IN", "auditor")
    return mod.audit(data)


def optimize_taxes(payload: dict[str, Any] | Any, country: str = "IN") -> dict[str, Any]:
    """Generate ranked tax-saving recommendations, break-even thresholds, and harvesting plans."""
    data = to_plain_dict(payload)
    resolved_country = str(data.get("country") or country or "IN").strip().upper()
    if resolved_country == "US":
        calc_mod = load_country_module("US", "calculator")
        return calc_mod.optimize_us_preview(data)
    mod = load_country_module("IN", "optimizer")
    return mod.optimize(data)


def export_itr_json(payload: dict[str, Any] | Any, country: str = "IN") -> dict[str, Any]:
    """Export official e-Filing portal-compatible ITR JSON (ITR-1, ITR-2, ITR-4)."""
    data = to_plain_dict(payload)
    resolved_country = str(data.get("country") or country or "IN").strip().upper()
    if resolved_country != "IN":
        raise ValueError("ITR JSON export is only applicable to country='IN'.")
    mod = load_country_module("IN", "itr_json")
    return mod.export_itr(data)


def parse_itr_or_ais_json(raw_json: dict[str, Any] | str | Any) -> dict[str, Any]:
    """Parse an uploaded official Income Tax Portal ITR JSON or AIS/TIS JSON file."""
    if isinstance(raw_json, (bytes, bytearray)):
        parsed = json.loads(raw_json.decode("utf-8"))
    elif isinstance(raw_json, str):
        parsed = json.loads(raw_json)
    else:
        parsed = to_plain_dict(raw_json)
    mod = load_country_module("IN", "itr_json")
    return mod.parse_portal_json(parsed)


def check_residential_status(payload: dict[str, Any] | Any, country: str = "IN") -> dict[str, Any]:
    """Determine residential status (India Sec 6 ROR/RNOR/NRI or US Substantial Presence Test)."""
    data = to_plain_dict(payload)
    resolved_country = str(data.get("country") or country or "IN").strip().upper()
    if resolved_country == "US":
        calc_mod = load_country_module("US", "calculator")
        return calc_mod.check_us_residency(data)
    mod = load_country_module("IN", "optimizer")
    return mod.evaluate_residential_status(data)
