"""Country-specific tax engine adapters loaded dynamically by ISO country code."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from types import ModuleType
from typing import Any

_KB_CACHE: dict[str, tuple[int, dict[str, Any]]] = {}


def load_country_module(country: str, module_name: str) -> ModuleType:
    """Load `tax_engine.countries.<cc>.<module_name>` safely (supports `in` keyword folder)."""
    cc = (country or "IN").strip().lower()
    if cc not in ("au", "in", "us"):
        raise ValueError(f"Unsupported country code '{country}'. Supported: ['AU', 'IN', 'US']")
    return importlib.import_module(f"tax_engine.countries.{cc}.{module_name}")


def load_country_tax_kb(
    country: str,
    fallback: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load `tax_data/<cc>/tax_knowledge_base.json` with mtime caching and safe fallback."""
    cc = (country or "IN").strip().lower()
    if cc not in ("au", "in", "us"):
        raise ValueError(f"Unsupported country code '{country}'. Supported: ['AU', 'IN', 'US']")

    kb_path = Path(__file__).resolve().parents[2] / "tax_data" / cc / "tax_knowledge_base.json"
    try:
        mtime_ns = kb_path.stat().st_mtime_ns
        cached = _KB_CACHE.get(cc)
        if cached is not None and cached[0] == mtime_ns:
            return cached[1]
        data = json.loads(kb_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            _KB_CACHE[cc] = (mtime_ns, data)
            return data
    except (OSError, ValueError, TypeError):
        pass
    return dict(fallback) if fallback is not None else {}
