"""Metadata, Health, Countries, Demo Personas & Portal Concierge Routes."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

from backend._compat import APIRouter, HTTPException

from backend import __version__
from backend.schemas import _normalize_country
from backend.services.data_loader import (
    get_persona_by_id,
    load_personas,
    load_portal_guides,
    load_tax_knowledge_base,
)
from backend.services.live_tax_law import probe_live_web_status

router = APIRouter(prefix="/api", tags=["System & Concierge"])


@router.get("/health")
async def get_health() -> Dict[str, Any]:
    """System health, multi-country & AY matrix, Gemini AI status, and live web connectivity."""
    _, au_kb = load_tax_knowledge_base("AU")
    _, in_kb = load_tax_knowledge_base("IN")
    _, us_kb = load_tax_knowledge_base("US")
    kb_loaded = au_kb and in_kb and us_kb
    gemini_ready = bool(os.getenv("GEMINI_API_KEY", "").strip())
    web_reachable = await probe_live_web_status(timeout=1.5)

    return {
        "status": "ok",
        "service": "TaxFiler API",
        "version": __version__,
        "supported_countries": [
            {"code": "AU", "name": "Australia", "status": "active"},
            {"code": "IN", "name": "India", "status": "active"},
            {"code": "US", "name": "United States", "status": "active"},
        ],
        "supported_assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
        "supported_years_by_country": {
            "AU": ["2024-25", "2025-26"],
            "IN": ["2024-25", "2025-26", "2026-27", "2027-28"],
            "US": ["2025", "2026"],
        },
        "default_assessment_year": "2026-27",
        "ai_capabilities": {
            "gemini_available": gemini_ready,
            "model": "gemini-2.5-flash",
            "deterministic_scanner": True,
        },
        "live_web_access": {
            "enabled": True,
            "reachable": web_reachable,
            "fallback_kb_loaded": kb_loaded,
        },
    }


@router.get("/countries")
async def get_countries() -> Dict[str, Any]:
    """Supported tax jurisdictions, forms, entities, currencies, and Assessment / Financial / Tax Years."""
    return {
        "countries": [
            {
                "code": "AU",
                "name": "Australia",
                "flag": "🇦🇺",
                "currency": "AUD",
                "currency_symbol": "A$",
                "locale": "en-AU",
                "status": "active",
                "authority": "Australian Taxation Office (ATO)",
                "portal_url": "https://www.ato.gov.au",
                "supported_forms": [
                    "Individual Tax Return (myTax)",
                    "Business Schedule",
                    "Company Tax Return (NAT 0656)",
                    "Partnership / Trust Tax Return",
                ],
                "entity_types": ["individual", "sole_trader", "company", "partnership_trust"],
                "tax_years": ["2024-25", "2025-26"],
                "assessment_years": [
                    {
                        "ay": "2025-26",
                        "fy": "2025-26",
                        "label": "FY 2025-26 (1 Jul 2025 – 30 Jun 2026)",
                        "is_default": True,
                        "highlights": "Stage 3 (0/16/30/37/45%), Marginal HELP ($67k+), 12% SG, <$20k IAWO, $1,000 SBITO & 25% BRE",
                    },
                    {
                        "ay": "2024-25",
                        "fy": "2024-25",
                        "label": "FY 2024-25 (1 Jul 2024 – 30 Jun 2025)",
                        "is_default": False,
                        "highlights": "Stage 3 tax cuts, Whole-of-income HELP ($54,435+), 11.5% SG & $97k MLS threshold",
                    },
                ],
            },
            {
                "code": "IN",
                "name": "India",
                "flag": "🇮🇳",
                "currency": "INR",
                "currency_symbol": "₹",
                "locale": "en-IN",
                "status": "active",
                "authority": "Income Tax Department, Government of India",
                "portal_url": "https://eportal.incometax.gov.in",
                "supported_forms": ["ITR-1", "ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6"],
                "entity_types": ["individual", "sole_proprietor_presumptive", "partnership_firm", "domestic_company"],
                "tax_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
                "assessment_years": [
                    {
                        "ay": "2026-27",
                        "fy": "2025-26",
                        "label": "AY 2026-27 (FY 2025-26)",
                        "is_default": True,
                        "highlights": "₹12L zero-tax u/s 87A (₹12.75L salaried), 0-4-8-12-16-20-24L slabs + marginal relief",
                    },
                    {
                        "ay": "2025-26",
                        "fy": "2024-25",
                        "label": "AY 2025-26 (FY 2024-25)",
                        "is_default": False,
                        "highlights": "July 23, 2024 CG split (20% STCG / 12.5% LTCG > ₹1.25L), ₹75k Std Deduction, ₹7L 87A",
                    },
                    {
                        "ay": "2024-25",
                        "fy": "2023-24",
                        "label": "AY 2024-25 (FY 2023-24)",
                        "is_default": False,
                        "highlights": "₹7L New Regime 87A limit, ₹50k Standard Deduction in both regimes",
                    },
                    {
                        "ay": "2027-28",
                        "fy": "2026-27",
                        "label": "TY 2026-27 (AY 2027-28)",
                        "is_default": False,
                        "highlights": "New Income-tax Act, 2025 — unified 'Tax Year 2026-27' with ₹12L zero-tax slabs",
                    },
                ],
            },
            {
                "code": "US",
                "name": "United States",
                "flag": "🇺🇸",
                "currency": "USD",
                "currency_symbol": "$",
                "locale": "en-US",
                "status": "active",
                "authority": "Internal Revenue Service (IRS)",
                "portal_url": "https://www.irs.gov",
                "supported_forms": ["Form 1040", "Schedule C", "Form 1065", "Form 1120-S", "Form 1120"],
                "entity_types": ["individual", "sole_proprietor", "partnership", "s_corp", "c_corp"],
                "tax_years": ["2025", "2026"],
                "assessment_years": [
                    {
                        "ay": "2025",
                        "fy": "2025",
                        "label": "Tax Year 2025 (OBBBA + Rev. Proc. 2024-40)",
                        "is_default": True,
                        "highlights": "$15,750/$31,500 Std Ded, $40k SALT cap, $176.1k OASDI, 20% QBI § 199A & 100% Bonus Dep",
                    },
                    {
                        "ay": "2026",
                        "fy": "2026",
                        "label": "Tax Year 2026 (Rev. Proc. 2025-32)",
                        "is_default": False,
                        "highlights": "$16,100/$32,200 Std Ded, $40.4k SALT cap, $184.5k OASDI & $24,500 401(k) limit",
                    },
                ],
            },
        ]
    }


@router.get("/personas")
async def list_personas(country: Optional[str] = None) -> Dict[str, Any]:
    """List 1-click demo personas across AU, IN, and US (optionally filtered by `?country=`)."""
    try:
        normalized_cc = _normalize_country(country) if (country is not None and str(country).strip()) else None
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"personas": load_personas(include_raw_docs=False, country=normalized_cc)}


@router.get("/personas/{persona_id}")
async def get_persona(persona_id: str) -> Dict[str, Any]:
    """Get a specific demo persona including full raw sample documents for 1-click testing."""
    persona = get_persona_by_id(persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail=f"Persona '{persona_id}' not found.")
    return {"persona": persona}


@router.get("/portal-guides")
async def get_portal_guides(country: str = "IN") -> Dict[str, Any]:
    """Country-aware step-by-step official tax portal document & filing guides (AU, IN, US)."""
    try:
        cc = _normalize_country(country, default="IN")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return load_portal_guides(country=cc)
