"""Australian Taxation Office (ATO) deterministic tax engine (`tax_engine/countries/au`).

Covers FY 2024-25 and FY 2025-26:
- Individual Tax Return (Resident Stage 3, Foreign Resident, Working Holiday Maker 417/462)
- Medicare Levy + Shade-In, MLS Tiers 0-3, LITO, SAPTO, HELP (Whole-of-Income vs Marginal), Div 293
- CGT 50% Discount (after loss set-off) & Refundable Franked Dividend Imputation
- Sole Trader Business Schedule (SBITO, <$20k IAWO, GST, SG, PSI, PAYG Instalments)
- Pty Ltd Company Return (25% Base Rate Entity vs 30% Standard, BREPI 80% cliff, Div 7A)
"""

from __future__ import annotations

from .auditor import audit
from .calculator import calculate, export_return_json
from .optimizer import evaluate_residential_status, optimize

__all__ = [
    "calculate",
    "audit",
    "optimize",
    "evaluate_residential_status",
    "export_return_json",
]
