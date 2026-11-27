"""Country-specific tax engine adapters loaded dynamically by ISO country code."""

from __future__ import annotations

import importlib
from types import ModuleType


def load_country_module(country: str, module_name: str) -> ModuleType:
    """Load `tax_engine.countries.<cc>.<module_name>` safely (supports `in` keyword folder)."""
    cc = (country or "IN").strip().lower()
    if cc not in ("in", "us"):
        raise ValueError(f"Unsupported country code '{country}'. Supported: ['IN', 'US']")
    return importlib.import_module(f"tax_engine.countries.{cc}.{module_name}")
