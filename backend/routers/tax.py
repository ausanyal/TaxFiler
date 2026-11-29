"""Core Tax Calculation, Optimization, Past Return Audit, ITR JSON Export & Sec 6 Residency Routes."""

from __future__ import annotations

from typing import Any, Dict

from backend._compat import APIRouter, HTTPException

from backend.schemas import AuditRequest, ResidencyCheckRequest, TaxPayload
from backend.services.engine_adapter import (
    run_audit,
    run_calculate,
    run_export_itr_json,
    run_optimize,
    run_residency_check,
)

router = APIRouter(prefix="/api", tags=["Tax Computation & Auditing"])


@router.post("/calculate")
async def calculate_endpoint(payload: TaxPayload) -> Dict[str, Any]:
    """Deterministic Old vs New Regime (or US Federal) calculation, schedules, and ITR selector."""
    try:
        return run_calculate(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/optimize")
async def optimize_endpoint(payload: TaxPayload) -> Dict[str, Any]:
    """Proactive tax optimizer + What-If delta scenarios + Capital Gains harvesting."""
    try:
        return run_optimize(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/audit")
async def audit_endpoint(payload: AuditRequest) -> Dict[str, Any]:
    """Audit a past filed tax return against Form 16, AIS/TIS, and Form 26AS."""
    try:
        return run_audit(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/itr/export-json")
async def export_itr_json_endpoint(payload: TaxPayload) -> Dict[str, Any]:
    """Generate downloadable Income Tax Portal-compatible ITR JSON + filing checklist."""
    try:
        return run_export_itr_json(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/residency/check")
async def residency_check_endpoint(payload: ResidencyCheckRequest) -> Dict[str, Any]:
    """Evaluate Section 6 ROR / RNOR / NRI residential status & Schedule FA / Form 67 scope."""
    try:
        return run_residency_check(payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
