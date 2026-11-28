"""Document Scanner, Income Tax Notice Decoder & Live Internet-Grounded Tax Law Copilot Routes."""

from __future__ import annotations

import json
from typing import Any, Dict

from backend._compat import APIRouter, HTTPException, Request

from backend.schemas import AssistantAskRequest
from backend.services.document_scanner import extract_pdf_text, parse_tax_document
from backend.services.live_tax_law import ask_tax_assistant, get_live_tax_law_updates
from backend.services.notice_decoder import decode_tax_notice

router = APIRouter(prefix="/api", tags=["Document Scanner, Notices & Live Copilot"])


@router.post(
    "/documents/parse",
    openapi_extra={
        "requestBody": {
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "file": {"type": "string", "format": "binary"},
                            "doc_type_hint": {"type": "string"},
                            "password": {"type": "string"},
                            "pan_hint": {"type": "string"},
                        },
                    }
                },
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "raw_text": {"type": "string"},
                            "raw_json": {"type": "object"},
                            "filename": {"type": "string"},
                            "doc_type_hint": {"type": "string"},
                            "password": {"type": "string"},
                            "pan_hint": {"type": "string"},
                        },
                    }
                },
            }
        }
    },
)
async def parse_document_endpoint(request: Request) -> Dict[str, Any]:
    """Scan/parse tax documents via multipart file upload (.pdf/.json/.csv/.txt/.png/.jpg) OR raw JSON/text paste."""
    ctype = (request.headers.get("content-type") or "").lower()

    if "multipart/form-data" in ctype or "application/x-www-form-urlencoded" in ctype:
        form = await request.form()
        upload = form.get("file")
        hint = str(form.get("doc_type_hint") or "").strip() or None
        password = str(form.get("password") or "").strip() or None
        pan_hint = str(form.get("pan_hint") or "").strip() or None
        raw_text_field = str(form.get("raw_text") or "").strip() or None

        if upload is not None and hasattr(upload, "read"):
            file_bytes = await upload.read()  # type: ignore[misc]
            filename = getattr(upload, "filename", "") or "uploaded_document"
            upload_ctype = getattr(upload, "content_type", "") or ""
            return parse_tax_document(
                file_bytes=file_bytes,
                filename=filename,
                content_type=upload_ctype,
                raw_text=raw_text_field,
                doc_type_hint=hint,
                password=password,
                pan_hint=pan_hint,
            )
        if raw_text_field:
            return parse_tax_document(
                raw_text=raw_text_field,
                doc_type_hint=hint,
                password=password,
                pan_hint=pan_hint,
            )
        raise HTTPException(status_code=400, detail="Multipart request must include a 'file' upload or 'raw_text' field.")

    if "application/json" in ctype:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid JSON payload: {exc}") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="JSON body must be an object.")

        # Support direct official ITR/AIS JSON pasted at top level OR wrapped {raw_text, raw_json}
        if any(
            k in body
            for k in (
                "ITR",
                "ITR1",
                "ITR2",
                "ITR3",
                "ITR4",
                "PartA_GEN1",
                "PartB-TI",
                "PartB_TTI",
                "aisHeader",
                "tdsTcsInformation",
                "partA",
                "jsonVersion",
            )
        ):
            return parse_tax_document(raw_json=body, filename="direct_portal.json")

        raw_text = body.get("raw_text")
        raw_json = body.get("raw_json")
        if raw_text is None and raw_json is None:
            raise HTTPException(status_code=400, detail="Provide 'raw_text' or 'raw_json' in JSON body.")

        return parse_tax_document(
            raw_text=str(raw_text) if raw_text is not None else None,
            raw_json=raw_json if isinstance(raw_json, dict) else None,
            filename=str(body.get("filename") or ""),
            doc_type_hint=body.get("doc_type_hint"),
            password=body.get("password"),
            pan_hint=body.get("pan_hint"),
        )

    # Plain-text body fallback
    raw_bytes = await request.body()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Empty document request body.")
    text_str = raw_bytes.decode("utf-8", errors="replace")
    try:
        maybe_json = json.loads(text_str)
        if isinstance(maybe_json, dict):
            return parse_tax_document(raw_json=maybe_json)
    except Exception:
        pass
    return parse_tax_document(raw_text=text_str)


@router.post(
    "/notices/decode",
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "notice_text": {"type": "string"},
                            "section_hint": {"type": "string"},
                            "assessment_year": {"type": "string"},
                        },
                    }
                },
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "properties": {
                            "file": {"type": "string", "format": "binary"},
                            "section_hint": {"type": "string"},
                            "password": {"type": "string"},
                        },
                    }
                },
            }
        }
    },
)
async def decode_notice_endpoint(request: Request) -> Dict[str, Any]:
    """Decode Income Tax Notices (143(1), 139(9), 133(6), 148, 245) from uploaded PDF/txt or JSON text."""
    ctype = (request.headers.get("content-type") or "").lower()

    if "multipart/form-data" in ctype or "application/x-www-form-urlencoded" in ctype:
        form = await request.form()
        upload = form.get("file")
        hint = str(form.get("section_hint") or "").strip() or None
        ay = str(form.get("assessment_year") or "").strip() or None
        password = str(form.get("password") or "").strip() or None
        notice_text = str(form.get("notice_text") or "").strip()

        if upload is not None and hasattr(upload, "read"):
            fbytes = await upload.read()  # type: ignore[misc]
            fname = (getattr(upload, "filename", "") or "").lower()
            if fname.endswith(".pdf") or fbytes[:4] == b"%PDF":
                pdf_txt, _ = extract_pdf_text(fbytes, password=password)
                notice_text = pdf_txt or notice_text
            else:
                notice_text = fbytes.decode("utf-8", errors="replace")

        if not notice_text and not hint:
            raise HTTPException(status_code=400, detail="Provide a notice file or 'notice_text'.")
        return decode_tax_notice(notice_text=notice_text, section_hint=hint, assessment_year=ay)

    try:
        body = await request.json()
    except Exception:
        raw_b = await request.body()
        txt = raw_b.decode("utf-8", errors="replace").strip()
        if not txt:
            raise HTTPException(status_code=400, detail="Provide 'notice_text' or upload a notice PDF.")
        return decode_tax_notice(notice_text=txt)

    notice_text = str(body.get("notice_text") or "").strip()
    section_hint = body.get("section_hint")
    if not notice_text and not section_hint:
        raise HTTPException(status_code=400, detail="Provide 'notice_text' or 'section_hint'.")
    return decode_tax_notice(
        notice_text=notice_text,
        section_hint=section_hint,
        assessment_year=body.get("assessment_year"),
    )


@router.post("/assistant/ask")
async def assistant_ask_endpoint(payload: AssistantAskRequest) -> Dict[str, Any]:
    """Answer Indian/US tax questions with statutory citations + live web / Google Search grounding."""
    return await ask_tax_assistant(
        question=payload.question,
        assessment_year=payload.assessment_year,
        country=payload.country,
        include_live_web=payload.include_live_web,
    )


@router.get("/tax-laws/live-updates")
async def live_tax_law_updates_endpoint() -> Dict[str, Any]:
    """Fetch live PIB/CBDT notifications + verified statutory updates across Assessment Years."""
    return await get_live_tax_law_updates()
