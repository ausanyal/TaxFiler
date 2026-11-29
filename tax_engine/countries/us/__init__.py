"""United States (`US`) IRS Federal Tax Engine (`tax_engine/countries/us`).

Covers Tax Years 2025 and 2026 (IRS Rev. Proc. 2024-40, Rev. Proc. 2025-32, OBBBA P.L. 119-21):
- Form 1040 (Single, MFJ, MFS, HOH), Standard + Age 65+/Blind + OBBBA $6k Senior Bonus, Schedule A
- Schedule C / Schedule SE (OASDI $176.1k/$184.5k + 0.9% Add'l Medicare + 50% SE Deduction)
- Form 8995 / 8995-A QBI § 199A, Schedule D + 3.8% NIIT, CTC/ACTC/EITC/AOTC/Saver's § 25B
- Business Entities: Sole Prop (Sch C), Partnership (Form 1065 + § 707(c)), S-Corp (1120-S), C-Corp (1120 21%)
- Past-return IRS Transcript / CP2000 Auditor & Proactive Tax Optimizer + SPT Residency (IRC § 7701(b))
"""

from __future__ import annotations

from .auditor import audit
from .calculator import calculate, check_us_residency, export_return_json, optimize_us_preview
from .optimizer import evaluate_residential_status, optimize

__all__ = [
    "calculate",
    "audit",
    "optimize",
    "evaluate_residential_status",
    "export_return_json",
    "optimize_us_preview",
    "check_us_residency",
]
