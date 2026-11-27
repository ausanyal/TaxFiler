"""Metadata, Health, Countries, Demo Personas & Portal Concierge Routes."""

from __future__ import annotations

import os
from typing import Any, Dict

from backend._compat import APIRouter, HTTPException

from backend import __version__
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
    _, kb_loaded = load_tax_knowledge_base()
    gemini_ready = bool(os.getenv("GEMINI_API_KEY", "").strip())
    web_reachable = await probe_live_web_status(timeout=1.5)

    return {
        "status": "ok",
        "service": "TaxFiler API",
        "version": __version__,
        "supported_countries": [
            {"code": "IN", "name": "India", "status": "full"},
            {"code": "US", "name": "United States", "status": "preview"},
        ],
        "supported_assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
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
    """Supported tax jurisdictions, forms, currencies, and Assessment Year / Tax Year rules."""
    return {
        "countries": [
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
                "supported_forms": ["ITR-1", "ITR-2", "ITR-3", "ITR-4"],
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
                "status": "preview",
                "authority": "Internal Revenue Service (IRS)",
                "portal_url": "https://www.irs.gov",
                "supported_forms": ["Form 1040"],
                "tax_years": ["2025", "2026"],
                "assessment_years": [
                    {
                        "ay": "2026",
                        "fy": "2026",
                        "label": "Tax Year 2026 (Form 1040 Preview)",
                        "is_default": True,
                        "highlights": "Federal Single / MFJ / HoH progressive brackets + Standard vs Itemized comparison",
                    },
                    {
                        "ay": "2025",
                        "fy": "2025",
                        "label": "Tax Year 2025 (Form 1040 Preview)",
                        "is_default": False,
                        "highlights": "2025 Federal income & long-term capital gains brackets",
                    },
                ],
            },
        ]
    }


@router.get("/personas")
async def list_personas() -> Dict[str, Any]:
    """List 1-click demo personas (Riya, Aarav, Priya, Rohan) with hydrated inputs."""
    return {"personas": load_personas(include_raw_docs=False)}


@router.get("/personas/{persona_id}")
async def get_persona(persona_id: str) -> Dict[str, Any]:
    """Get a specific demo persona including full raw sample documents for 1-click testing."""
    persona = get_persona_by_id(persona_id)
    if not persona:
        raise HTTPException(status_code=404, detail=f"Persona '{persona_id}' not found.")
    return {"persona": persona}


@router.get("/portal-guides")
async def get_portal_guides() -> Dict[str, Any]:
    """Beginner-friendly step-by-step eportal.incometax.gov.in document & filing guides."""
    return load_portal_guides()
