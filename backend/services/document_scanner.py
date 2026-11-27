"""Deterministic + Multimodal Gemini AI Tax Document Scanner & Parser.

Supports:
- PDF files via pypdf (Form 16 Part A & B, Form 26AS, AIS/TIS PDF, 143(1) Intimation, Broker CG, Notices)
- JSON files/objects (Official Income Tax Portal ITR-1..4 JSON & AIS Utility JSON)
- CSV files/text (Broker Tax P&L / Capital Gains / VDA Crypto statements with July 23, 2024 split)
- TXT paste & PNG/JPG images (via optional google-genai gemini-2.5-flash multimodal extraction)
"""

from __future__ import annotations

import base64
import csv
import io
import json
import os
import re
from typing import Any, Dict, List, Optional, Tuple


DOC_TYPE_LABELS: Dict[str, str] = {
    "form16": "Form 16 (Salary TDS Certificate — Part A & B)",
    "ais": "AIS / TIS (Annual Information Statement)",
    "form26as": "Form 26AS (TRACES Annual Tax Credit Statement)",
    "itr_json": "Official Income Tax Return (ITR JSON)",
    "intimation_143_1": "CPC Intimation Order u/s 143(1)",
    "capital_gains": "Broker Capital Gains & VDA Tax P&L Statement",
    "notice": "Income Tax Department Notice / Communication",
}


def parse_indian_number(val: Any) -> float:
    """Parse rupee strings like 'Rs. 12,75,000.00', '₹ 42,000', '(15,000)' into float."""
    if val is None:
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s:
        return 0.0
    negative = s.startswith("(") and s.endswith(")")
    cleaned = re.sub(r"(?i)(rs\.?|inr|₹|,|\s)", "", s.strip("()"))
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return 0.0
    num = float(match.group(0))
    return -abs(num) if negative else num


def _extract_pdf_streams_stdlib(file_bytes: bytes) -> Tuple[str, List[str]]:
    """Pure-Python stdlib PDF stream & text operator extractor (supports uncompressed & FlateDecode)."""
    import zlib

    warnings: List[str] = []
    if b"/Encrypt" in file_bytes[:4096] or b"/Encrypt" in file_bytes[-4096:]:
        warnings.append(
            "PDF is password-protected. Provide password (usually lowercase PAN + DDMMYYYY, e.g. abcde1234f15081995)."
        )
        return "", warnings

    extracted_chunks: List[str] = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", file_bytes, flags=re.DOTALL):
        raw_stream = m.group(1)
        decoded_stream = raw_stream
        for wbits in (zlib.MAX_WBITS, -zlib.MAX_WBITS):
            try:
                decoded_stream = zlib.decompress(raw_stream, wbits)
                break
            except Exception:
                continue
        text_latin = decoded_stream.decode("latin-1", errors="ignore")
        # Extract PDF string literals inside (...) before Tj / TJ
        for lit in re.finditer(r"\((?:\\.|[^\\)])*\)", text_latin):
            s = lit.group(0)[1:-1]
            s = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
            if s.strip():
                extracted_chunks.append(s)

    if extracted_chunks:
        return "\n".join(extracted_chunks), warnings
    return file_bytes.decode("utf-8", errors="ignore"), warnings


def extract_pdf_text(file_bytes: bytes, password: Optional[str] = None) -> Tuple[str, List[str]]:
    """Extract text and AcroForm fields from PDF bytes using pypdf (with stdlib stream fallback)."""
    warnings: List[str] = []
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return _extract_pdf_streams_stdlib(file_bytes)

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        if reader.is_encrypted:
            unlocked = False
            for candidate in ([password] if password else []) + [""]:
                try:
                    if reader.decrypt(candidate) > 0:
                        unlocked = True
                        break
                except Exception:
                    continue
            if not unlocked:
                warnings.append(
                    "PDF is password-protected. Provide password (usually lowercase PAN + DDMMYYYY, e.g. abcde1234f15081995)."
                )
                return "", warnings

        pages_text: List[str] = []
        for page in reader.pages:
            try:
                txt = page.extract_text() or ""
                if txt.strip():
                    pages_text.append(txt)
            except Exception:
                continue

        try:
            form_fields = reader.get_form_text_fields()
            if form_fields:
                pages_text.append(
                    "\n".join(f"{k}: {v}" for k, v in form_fields.items() if v is not None)
                )
        except Exception:
            pass

        return "\n".join(pages_text), warnings
    except Exception as exc:
        warnings.append(f"PDF text extraction encountered an issue ({exc}); attempted plain-text fallback.")
        return file_bytes.decode("utf-8", errors="ignore"), warnings


def detect_document_type(
    text: str = "",
    raw_json: Optional[Dict[str, Any]] = None,
    filename: str = "",
    hint: Optional[str] = None,
) -> str:
    """Deterministically classify tax document into one of the 7 canonical types."""
    if hint:
        norm_hint = hint.strip().lower().replace("-", "_")
        if norm_hint in DOC_TYPE_LABELS:
            return norm_hint
        if "16" in norm_hint:
            return "form16"
        if "26as" in norm_hint:
            return "form26as"
        if "ais" in norm_hint or "tis" in norm_hint:
            return "ais"
        if "itr" in norm_hint:
            return "itr_json"
        if "143" in norm_hint:
            return "intimation_143_1"
        if "cg" in norm_hint or "capital" in norm_hint or "broker" in norm_hint:
            return "capital_gains"
        if "notice" in norm_hint:
            return "notice"

    if isinstance(raw_json, dict) and raw_json:
        keys_upper = {str(k).upper() for k in raw_json.keys()}
        if "ITR" in keys_upper or any(k in keys_upper for k in ("ITR1", "ITR2", "ITR3", "ITR4", "FORM_ITR1", "PERSONALINFO")):
            return "itr_json"
        if str(raw_json.get("formType") or "").upper() == "AIS" or any(
            k in raw_json
            for k in ("aisHeader", "tdsTcsInformation", "sftInformation", "ais_data", "tisSummary", "partB", "assesseeDetails")
        ):
            return "ais"

    fname = (filename or "").lower()
    upper = (text or "").upper()

    if "INTIMATION UNDER SECTION 143(1)" in upper or ("143(1)" in upper and ("CENTRALIZED PROCESSING" in upper or "CPC" in upper or "COMPUTED UNDER SECTION 143" in upper)):
        return "intimation_143_1"
    if any(sec in upper for sec in ("SECTION 139(9)", "SECTION 148", "SECTION 133(6)", "SECTION 245", "DEFECTIVE RETURN")):
        return "notice"
    if "FORM NO. 16" in upper or "FORM 16" in upper or ("SECTION 17(1)" in upper and "SECTION 203" in upper):
        return "form16"
    if "FORM 26AS" in upper or "SECTION 203AA" in upper or ("TRACES" in upper and ("PART A" in upper or "PART I" in upper)):
        return "form26as"
    if "ANNUAL INFORMATION STATEMENT" in upper or "TAXPAYER INFORMATION SUMMARY" in upper or "SFT-005" in upper or "TDS-194A" in upper:
        return "ais"
    if (
        fname.endswith(".csv")
        or "REALIZED_PNL" in upper
        or "REALIZED_GAIN" in upper
        or "HOLDING_PERIOD" in upper
        or ("STCG" in upper and "LTCG" in upper)
        or "111A" in upper
        or "112A" in upper
    ):
        return "capital_gains"
    if "143(1)" in upper:
        return "intimation_143_1"
    if "NOTICE" in upper:
        return "notice"
    if "form16" in fname or "form_16" in fname:
        return "form16"
    if "26as" in fname:
        return "form26as"
    if "ais" in fname or "tis" in fname:
        return "ais"
    return "form16"


def _regex_amount(text: str, patterns: List[str]) -> Tuple[Optional[float], str]:
    """Search text across multiple regex patterns and return (amount, matched_snippet)."""
    for pat in patterns:
        m = re.search(pat, text, flags=re.IGNORECASE | re.MULTILINE)
        if m:
            raw_amt = m.group(1)
            amt = parse_indian_number(raw_amt)
            snippet = m.group(0).strip().replace("\n", " ")[:160]
            return amt, snippet
    return None, ""


def _extract_ay(text: str, default_ay: str = "2026-27") -> str:
    m = re.search(r"Assessment\s*Year\s*[:\-]?\s*(20\d{2}\s*-\s*\d{2,4})", text, re.IGNORECASE)
    if m:
        raw = re.sub(r"\s+", "", m.group(1))
        parts = raw.split("-")
        if len(parts) == 2 and len(parts[1]) == 4:
            return f"{parts[0]}-{parts[1][2:]}"
        return raw
    fy = re.search(r"Financial\s*Year\s*[:\-]?\s*(20\d{2})\s*-\s*(\d{2,4})", text, re.IGNORECASE)
    if fy:
        start_yr = int(fy.group(1)) + 1
        return f"{start_yr}-{str(start_yr + 1)[2:]}"
    return default_ay


def _extract_pan(text: str) -> Optional[str]:
    m = re.search(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b", text.upper())
    return m.group(1) if m else None


def _parse_form16_text(text: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    ay = _extract_ay(text, "2026-27")
    fields: List[Dict[str, Any]] = []
    salary: Dict[str, Any] = {}
    deductions: Dict[str, Any] = {}
    taxes_paid: Dict[str, Any] = {}
    profile: Dict[str, Any] = {}

    pan = _extract_pan(text)
    if pan:
        profile["pan"] = pan
        fields.append({
            "field_key": "taxpayer_profile.pan",
            "label": "Employee PAN",
            "value": pan,
            "confidence": 0.99,
            "source_snippet": f"PAN: {pan}",
        })

    tan_m = re.search(r"\b([A-Z]{4}[0-9]{5}[A-Z])\b", text.upper())
    if tan_m:
        fields.append({
            "field_key": "employer_tan",
            "label": "Employer TAN",
            "value": tan_m.group(1),
            "confidence": 0.97,
            "source_snippet": f"TAN: {tan_m.group(1)}",
        })

    gross, snip = _regex_amount(text, [
        r"section\s*17\(1\)[^\d\n]{0,50}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        r"Gross\s*Salary[^\d\n]{0,50}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if gross is not None:
        salary["gross_salary"] = gross
        fields.append({"field_key": "salary.gross_salary", "label": "Gross Salary u/s 17(1)", "value": gross, "confidence": 0.98, "source_snippet": snip})

    basic, snip = _regex_amount(text, [
        r"Basic\s*(?:\+\s*DA)?\s*[:\-]?\s*((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if basic is not None:
        salary["basic_plus_da"] = basic
        fields.append({"field_key": "salary.basic_plus_da", "label": "Basic + DA", "value": basic, "confidence": 0.94, "source_snippet": snip})

    hra, snip = _regex_amount(text, [
        r"HRA\s*(?:Received|Allowance)?\s*[:\-]?\s*((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        r"House\s*Rent\s*Allowance[^\d\n]{0,40}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if hra is not None:
        salary["hra_received"] = hra
        fields.append({"field_key": "salary.hra_received", "label": "HRA Received / Allowance", "value": hra, "confidence": 0.93, "source_snippet": snip})

    pt, snip = _regex_amount(text, [
        r"16\(iii\)[^\d\n]{0,45}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        r"Professional\s*Tax[^\d\n]{0,40}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if pt is not None:
        salary["professional_tax"] = pt
        fields.append({"field_key": "salary.professional_tax", "label": "Professional Tax u/s 16(iii)", "value": pt, "confidence": 0.96, "source_snippet": snip})

    sec80c, snip = _regex_amount(text, [
        r"Section\s*80C\b[^\d\n]{0,45}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        r"80C,\s*80CCC[^\d\n]{0,45}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if sec80c is not None:
        deductions["sec_80c"] = sec80c
        fields.append({"field_key": "deductions.sec_80c", "label": "Section 80C Investments", "value": sec80c, "confidence": 0.96, "source_snippet": snip})

    sec80ccd1b, snip = _regex_amount(text, [
        r"80CCD\s*\(1B\)[^\d\n]{0,45}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if sec80ccd1b is not None:
        deductions["sec_80ccd_1b"] = sec80ccd1b
        fields.append({"field_key": "deductions.sec_80ccd_1b", "label": "Self NPS u/s 80CCD(1B)", "value": sec80ccd1b, "confidence": 0.96, "source_snippet": snip})

    sec80ccd2, snip = _regex_amount(text, [
        r"80CCD\s*\(2\)[^\d\n]{0,45}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if sec80ccd2 is not None:
        deductions["sec_80ccd_2"] = sec80ccd2
        salary["employer_nps_80ccd2"] = sec80ccd2
        fields.append({"field_key": "deductions.sec_80ccd_2", "label": "Employer NPS u/s 80CCD(2)", "value": sec80ccd2, "confidence": 0.97, "source_snippet": snip})

    sec80d, snip = _regex_amount(text, [
        r"Section\s*80D\b[^\d\n]{0,45}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if sec80d is not None:
        deductions["sec_80d_self"] = sec80d
        fields.append({"field_key": "deductions.sec_80d_self", "label": "Health Insurance u/s 80D", "value": sec80d, "confidence": 0.95, "source_snippet": snip})

    tds, snip = _regex_amount(text, [
        r"Total\s*TDS\s*(?:Deposited|Deducted)[^\d\n]{0,40}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        r"Summary\s*of\s*tax\s*deducted\s*at\s*source[^\d\n]{0,40}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        r"Net\s*Tax\s*Deducted[^\d\n]{0,40}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if tds is not None:
        taxes_paid["tds_salary"] = tds
        fields.append({"field_key": "taxes_paid.tds_salary", "label": "Salary TDS Deducted", "value": tds, "confidence": 0.98, "source_snippet": snip})

    mapped: Dict[str, Any] = {"country": "IN", "assessment_year": ay}
    if profile:
        mapped["taxpayer_profile"] = profile
    if salary:
        mapped["salary"] = salary
    if deductions:
        mapped["deductions"] = deductions
    if taxes_paid:
        mapped["taxes_paid"] = taxes_paid
    return fields, mapped, ay


def _parse_ais_json_or_text(
    text: str = "", raw_json: Optional[Dict[str, Any]] = None
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    fields: List[Dict[str, Any]] = []
    ay = _extract_ay(text, "2026-27")
    salary_amt = 0.0
    tds_sal = 0.0
    tds_other = 0.0
    fd_int = 0.0
    sav_int = 0.0
    dividends = 0.0
    prof_receipts = 0.0
    stcg = 0.0
    ltcg = 0.0
    pan = _extract_pan(text)

    emp_nps_80ccd2 = 0.0

    if isinstance(raw_json, dict) and raw_json:
        header = raw_json.get("aisHeader") or raw_json.get("assesseeDetails") or raw_json.get("header") or {}
        ay_val = raw_json.get("assessmentYear") or header.get("assessmentYear")
        fy_val = raw_json.get("financialYear") or header.get("financialYear")
        if ay_val:
            ay = str(ay_val)
        elif fy_val:
            fy_m = re.match(r"(20\d{2})", str(fy_val))
            if fy_m:
                yr = int(fy_m.group(1)) + 1
                ay = f"{yr}-{str(yr + 1)[2:]}"
        if header.get("pan"):
            pan = str(header["pan"]).upper()

        part_b = raw_json.get("partB") if isinstance(raw_json.get("partB"), dict) else {}
        tds_rows = (
            raw_json.get("tdsTcsInformation")
            or part_b.get("tdsTcsInformation")
            or raw_json.get("tds_items")
            or []
        )
        for row in tds_rows:
            if not isinstance(row, dict):
                continue
            code = str(row.get("informationCode") or row.get("infoCode") or row.get("section") or "").upper()
            desc = str(row.get("description") or "").upper()
            amt = parse_indian_number(
                row.get("amountCredited") or row.get("amountPaidOrCredited") or row.get("amount") or 0
            )
            tds = parse_indian_number(row.get("taxDeducted") or row.get("tds") or 0)
            if "192" in code or "SALARY" in desc:
                salary_amt += amt
                tds_sal += tds
            elif "194A" in code or "FIXED DEPOSIT" in desc or "TERM DEPOSIT" in desc:
                fd_int += amt
                tds_other += tds
            elif "194J" in code or "PROFESSION" in desc:
                prof_receipts += amt
                tds_other += tds
            elif "194" in code and "DIVIDEND" in desc:
                dividends += amt
                tds_other += tds
            else:
                tds_other += tds

        sft_rows = (
            raw_json.get("sftInformation")
            or part_b.get("sftInformation")
            or raw_json.get("sft_items")
            or []
        )
        for sft in sft_rows:
            if not isinstance(sft, dict):
                continue
            code = str(sft.get("informationCode") or sft.get("infoCode") or "").upper()
            desc = str(sft.get("description") or "").upper()
            amt = parse_indian_number(
                sft.get("derivedAmount") or sft.get("reportedAmount") or sft.get("amount") or sft.get("aggregateValue") or 0
            )
            if "SAVINGS" in desc or "SFT-016" in code:
                sav_int += amt
            elif ("FIXED DEPOSIT" in desc or "TIME DEPOSIT" in desc) and fd_int == 0:
                fd_int += amt
            elif "SFT-005" in code and "FIXED" not in desc and "TIME" not in desc and sav_int == 0:
                sav_int += amt
            elif "80CCD" in code or "NPS" in desc:
                emp_nps_80ccd2 = max(emp_nps_80ccd2, amt)
            elif "DIVIDEND" in desc:
                dividends = max(dividends, amt)
            elif "SHORT TERM" in desc or "STCG" in desc or "111A" in code:
                stcg += amt
            elif "LONG TERM" in desc or "LTCG" in desc or "112A" in code:
                ltcg += amt

        tis = raw_json.get("tisSummary") if isinstance(raw_json.get("tisSummary"), dict) else {}
        if tis:
            salary_amt = salary_amt or parse_indian_number(tis.get("salary"))
            sav_int = sav_int or parse_indian_number(tis.get("savingsInterest"))
            fd_int = fd_int or parse_indian_number(tis.get("fdInterest"))
            dividends = dividends or parse_indian_number(tis.get("dividends"))
            stcg = stcg or parse_indian_number(tis.get("stcg111A"))
            ltcg = ltcg or parse_indian_number(tis.get("ltcg112A"))
            emp_nps_80ccd2 = emp_nps_80ccd2 or parse_indian_number(tis.get("employerNps80CCD2"))

        # Also attempt tax_engine.parse_itr_or_ais_json enrichment if present
        try:
            from tax_engine import parse_itr_or_ais_json  # type: ignore

            eng_parsed = parse_itr_or_ais_json(raw_json)
            if isinstance(eng_parsed, dict):
                sav_int = sav_int or parse_indian_number(eng_parsed.get("savings_interest"))
                fd_int = fd_int or parse_indian_number(eng_parsed.get("fd_interest"))
        except Exception:
            pass
    else:
        g_sal, _ = _regex_amount(text, [r"(?:TDS-192|Salary)[^\d\n]{0,50}((?:Rs\.?|₹)?\s*[\d,]+)"])
        if g_sal:
            salary_amt = g_sal
        s_int, _ = _regex_amount(text, [r"(?:SFT-005|Savings\s*Bank\s*Interest)[^\d\n]{0,50}((?:Rs\.?|₹)?\s*[\d,]+)"])
        if s_int:
            sav_int = s_int
        f_int, _ = _regex_amount(text, [r"(?:TDS-194A|FD\s*Interest|Term\s*Deposit\s*Interest)[^\d\n]{0,50}((?:Rs\.?|₹)?\s*[\d,]+)"])
        if f_int:
            fd_int = f_int
        div_amt, _ = _regex_amount(text, [r"(?:TDS-194\b|Dividend)[^\d\n]{0,50}((?:Rs\.?|₹)?\s*[\d,]+)"])
        if div_amt:
            dividends = div_amt

    mapped: Dict[str, Any] = {"country": "IN", "assessment_year": ay}
    if pan:
        mapped["taxpayer_profile"] = {"pan": pan}
        fields.append({"field_key": "taxpayer_profile.pan", "label": "PAN", "value": pan, "confidence": 0.99, "source_snippet": f"PAN: {pan}"})
    if salary_amt > 0:
        sal_dict: Dict[str, Any] = {"gross_salary": salary_amt}
        if emp_nps_80ccd2 > 0:
            sal_dict["employer_nps_80ccd2"] = emp_nps_80ccd2
            mapped["deductions"] = {"sec_80ccd_2": emp_nps_80ccd2}
            fields.append({"field_key": "deductions.sec_80ccd_2", "label": "Employer NPS u/s 80CCD(2) in AIS", "value": emp_nps_80ccd2, "confidence": 0.98, "source_snippet": f"NPS 80CCD(2): ₹{emp_nps_80ccd2:,.0f}"})
        mapped["salary"] = sal_dict
        fields.append({"field_key": "salary.gross_salary", "label": "AIS Salary (TDS-192)", "value": salary_amt, "confidence": 0.98, "source_snippet": f"TDS-192 Salary Credited: ₹{salary_amt:,.0f}"})
    if prof_receipts > 0:
        mapped["business_profession"] = {"sec_44ada_gross_receipts": prof_receipts}
        fields.append({"field_key": "business_profession.sec_44ada_gross_receipts", "label": "Professional Receipts (TDS-194J)", "value": prof_receipts, "confidence": 0.97, "source_snippet": f"TDS-194J Receipts: ₹{prof_receipts:,.0f}"})

    other_inc: Dict[str, Any] = {}
    if sav_int > 0:
        other_inc["savings_interest"] = sav_int
        fields.append({"field_key": "other_income.savings_interest", "label": "Savings Bank Interest (SFT-005)", "value": sav_int, "confidence": 0.98, "source_snippet": f"SFT-005 Savings Interest: ₹{sav_int:,.0f}"})
    if fd_int > 0:
        other_inc["fd_interest"] = fd_int
        fields.append({"field_key": "other_income.fd_interest", "label": "Fixed Deposit Interest (TDS-194A)", "value": fd_int, "confidence": 0.99, "source_snippet": f"TDS-194A FD Interest: ₹{fd_int:,.0f}"})
    if dividends > 0:
        other_inc["dividends"] = dividends
        fields.append({"field_key": "other_income.dividends", "label": "Dividends Reported in AIS", "value": dividends, "confidence": 0.97, "source_snippet": f"Dividends: ₹{dividends:,.0f}"})
    if other_inc:
        mapped["other_income"] = other_inc

    if stcg > 0 or ltcg > 0:
        mapped["capital_gains"] = {"stcg_111a_post_jul23": stcg, "ltcg_112a_post_jul23": ltcg}
        if stcg > 0:
            fields.append({"field_key": "capital_gains.stcg_111a_post_jul23", "label": "AIS Short-Term Capital Gains", "value": stcg, "confidence": 0.92, "source_snippet": f"SFT STCG: ₹{stcg:,.0f}"})
        if ltcg > 0:
            fields.append({"field_key": "capital_gains.ltcg_112a_post_jul23", "label": "AIS Long-Term Capital Gains", "value": ltcg, "confidence": 0.92, "source_snippet": f"SFT LTCG: ₹{ltcg:,.0f}"})

    taxes_paid: Dict[str, Any] = {}
    if tds_sal > 0:
        taxes_paid["tds_salary"] = tds_sal
        fields.append({"field_key": "taxes_paid.tds_salary", "label": "Salary TDS in AIS", "value": tds_sal, "confidence": 0.99, "source_snippet": f"Salary TDS: ₹{tds_sal:,.0f}"})
    if tds_other > 0:
        taxes_paid["tds_other"] = tds_other
        fields.append({"field_key": "taxes_paid.tds_other", "label": "Non-Salary TDS (194A/194J/194)", "value": tds_other, "confidence": 0.99, "source_snippet": f"Other TDS: ₹{tds_other:,.0f}"})
    if taxes_paid:
        mapped["taxes_paid"] = taxes_paid

    return fields, mapped, ay


def _parse_form26as_text(text: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    ay = _extract_ay(text, "2026-27")
    fields: List[Dict[str, Any]] = []
    pan = _extract_pan(text)

    sal_gross = 0.0
    sal_tds = 0.0
    prof_gross = 0.0
    fd_gross = 0.0
    other_tds = 0.0

    for line in text.splitlines():
        u = line.upper()
        if "TOTAL TDS" in u or "[RECONCILIATION" in u or "RECONCILIATION NOTE" in u:
            break
        if "192" in u or "194J" in u or "194A" in u or "194" in u:
            amts = [
                parse_indian_number(m.group(1))
                for m in re.finditer(r"(?:Rs\.?|₹|INR)\s*([\d,]+(?:\.\d+)?)", line, re.IGNORECASE)
            ]
            if not amts:
                amts = [
                    parse_indian_number(m.group(1))
                    for m in re.finditer(r"\b(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?)\b", line)
                ]
            if len(amts) >= 2:
                gross_val, tds_val = max(amts[0], amts[1]), min(amts[0], amts[1])
                if "192" in u:
                    sal_gross += gross_val
                    sal_tds += tds_val
                elif "194J" in u:
                    prof_gross += gross_val
                    other_tds += tds_val
                elif "194A" in u:
                    fd_gross += gross_val
                    other_tds += tds_val
                else:
                    other_tds += tds_val

    tot_tds, snip = _regex_amount(text, [
        r"Total\s*TDS\s*(?:Credited|Deposited)[^\d\n]{0,45}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    if tot_tds is not None and (sal_tds + other_tds) == 0:
        other_tds = tot_tds

    adv_tax, adv_snip = _regex_amount(text, [
        r"Advance\s*Tax[^\d\n]{0,40}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])

    mapped: Dict[str, Any] = {"country": "IN", "assessment_year": ay}
    if pan:
        mapped["taxpayer_profile"] = {"pan": pan}
        fields.append({"field_key": "taxpayer_profile.pan", "label": "PAN", "value": pan, "confidence": 0.99, "source_snippet": f"PAN: {pan}"})
    if sal_gross > 0:
        mapped["salary"] = {"gross_salary": sal_gross}
        fields.append({"field_key": "salary.gross_salary", "label": "Salary Credited (Sec 192)", "value": sal_gross, "confidence": 0.96, "source_snippet": f"Sec 192 Gross Paid: ₹{sal_gross:,.0f}"})
    if prof_gross > 0:
        mapped["business_profession"] = {"sec_44ada_gross_receipts": prof_gross}
        fields.append({"field_key": "business_profession.sec_44ada_gross_receipts", "label": "Freelance/Professional Receipts (Sec 194J)", "value": prof_gross, "confidence": 0.98, "source_snippet": f"Sec 194J Gross Paid: ₹{prof_gross:,.0f}"})
    if fd_gross > 0:
        mapped["other_income"] = {"fd_interest": fd_gross}
        fields.append({"field_key": "other_income.fd_interest", "label": "Interest Credited (Sec 194A)", "value": fd_gross, "confidence": 0.97, "source_snippet": f"Sec 194A Credited: ₹{fd_gross:,.0f}"})

    taxes_paid: Dict[str, Any] = {}
    if sal_tds > 0:
        taxes_paid["tds_salary"] = sal_tds
        fields.append({"field_key": "taxes_paid.tds_salary", "label": "Salary TDS (Form 26AS)", "value": sal_tds, "confidence": 0.99, "source_snippet": f"Sec 192 TDS: ₹{sal_tds:,.0f}"})
    if other_tds > 0:
        taxes_paid["tds_other"] = other_tds
        fields.append({"field_key": "taxes_paid.tds_other", "label": "Non-Salary TDS (Form 26AS)", "value": other_tds, "confidence": 0.99, "source_snippet": snip or f"Non-Salary TDS: ₹{other_tds:,.0f}"})
    if adv_tax:
        taxes_paid["advance_tax"] = adv_tax
        fields.append({"field_key": "taxes_paid.advance_tax", "label": "Advance Tax Challans", "value": adv_tax, "confidence": 0.97, "source_snippet": adv_snip})
    if taxes_paid:
        mapped["taxes_paid"] = taxes_paid

    return fields, mapped, ay


def _parse_itr_json(raw_json: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    fields: List[Dict[str, Any]] = []
    root = raw_json.get("ITR", raw_json)
    form_key = next((k for k in ("ITR1", "ITR2", "ITR3", "ITR4") if k in root), None)
    body = root.get(form_key, root) if form_key else root
    itr_name = form_key.replace("ITR", "ITR-") if form_key else str(body.get("itr_form", "ITR-1"))

    form_meta = (
        body.get(f"Form_{form_key}")
        or body.get("Form_ITR1")
        or body.get("Form_ITR2")
        or body.get("Form_ITR4")
        or {}
    )
    ay_raw = str(
        form_meta.get("AssessmentYearDisplay")
        or form_meta.get("AssessmentYear")
        or body.get("assessment_year")
        or "2025-26"
    )
    if re.fullmatch(r"20\d{2}", ay_raw):
        yr = int(ay_raw)
        ay = f"{yr}-{str(yr + 1)[2:]}"
    elif re.fullmatch(r"20\d{4}", ay_raw):
        ay = f"{ay_raw[:4]}-{ay_raw[4:]}"
    else:
        ay = ay_raw

    personal = body.get("PersonalInfo") or {}
    pan = str(personal.get("PAN") or body.get("pan") or "ABCDE1234F")
    filing_status = body.get("FilingStatus") or {}
    opt_out = str(
        filing_status.get("OptOutNewTaxRegime")
        or filing_status.get("OptOutNewTaxRegime_115BAC")
        or ("N" if str(filing_status.get("NewTaxRegime", "")).upper() == "Y" else "N")
    ).upper()
    regime = "old" if opt_out in ("Y", "YES", "OLD") else "new"

    inc_ded = (
        body.get("ITR1_IncomeDeductions")
        or body.get("PartB-TI")
        or body.get("ITR4_IncomeDeductions")
        or body.get("income_deductions")
        or {}
    )
    gross_sal = parse_indian_number(
        inc_ded.get("GrossSalary")
        or (body.get("ScheduleS") or {}).get("TotalGrossSalary")
        or inc_ded.get("IncomeFromSal")
        or 0
    )
    oth_src = parse_indian_number(inc_ded.get("IncomeOthSrc") or 0)
    via = inc_ded.get("UsrDeductUndChapVIA") or inc_ded.get("DeductUndChapVIA") or {}
    sec80c = parse_indian_number(via.get("Section80C") or 0)
    sec80d = parse_indian_number(via.get("Section80D") or 0)
    sec80ccd2 = parse_indian_number(via.get("Section80CCD2") or via.get("Section80CCD_2") or 0)
    sec80tta = parse_indian_number(via.get("Section80TTA") or via.get("Section80TTB") or 0)

    tax_comp = body.get("ITR1_TaxComputation") or body.get("PartB_TTI") or {}
    tax_liab = parse_indian_number(
        tax_comp.get("GrossTaxLiabilityRounded")
        or tax_comp.get("NetTaxLiability")
        or tax_comp.get("GrossTaxLiability")
        or tax_comp.get("TotalTaxPayable")
        or 0
    )
    taxes_paid_obj = (body.get("TaxPaid") or {}).get("TaxesPaid") or {}
    tds_claimed = parse_indian_number(taxes_paid_obj.get("TDS") or taxes_paid_obj.get("TotalTaxesPaid") or 0)
    refund_claimed = parse_indian_number((body.get("Refund") or {}).get("RefundDue") or 0)

    fields.extend([
        {"field_key": "itr_form", "label": "Filed ITR Form", "value": itr_name, "confidence": 1.0, "source_snippet": f"Form: {itr_name}"},
        {"field_key": "regime_chosen", "label": "Regime Selected in Return", "value": regime, "confidence": 1.0, "source_snippet": f"OptOutNewTaxRegime: {opt_out} -> {regime.upper()}"},
        {"field_key": "salary.gross_salary", "label": "Reported Gross Salary", "value": gross_sal, "confidence": 1.0, "source_snippet": f"GrossSalary: ₹{gross_sal:,.0f}"},
        {"field_key": "other_income.savings_interest", "label": "Reported Other Sources Income", "value": oth_src, "confidence": 1.0, "source_snippet": f"IncomeOthSrc: ₹{oth_src:,.0f}"},
        {"field_key": "deductions.sec_80c", "label": "Claimed Section 80C", "value": sec80c, "confidence": 1.0, "source_snippet": f"Section80C: ₹{sec80c:,.0f}"},
        {"field_key": "deductions.sec_80d_self", "label": "Claimed Section 80D", "value": sec80d, "confidence": 1.0, "source_snippet": f"Section80D: ₹{sec80d:,.0f}"},
        {"field_key": "taxes_paid.tds_salary", "label": "Total Taxes / TDS Claimed", "value": tds_claimed, "confidence": 1.0, "source_snippet": f"TotalTaxesPaid: ₹{tds_claimed:,.0f}"},
        {"field_key": "tax_liability_filed", "label": "Gross Tax Liability Filed", "value": tax_liab, "confidence": 1.0, "source_snippet": f"GrossTaxLiability: ₹{tax_liab:,.0f}"},
    ])

    mapped = {
        "country": "IN",
        "assessment_year": ay,
        "chosen_regime": regime,
        "taxpayer_profile": {"pan": pan},
        "salary": {"gross_salary": gross_sal, "employer_nps_80ccd2": sec80ccd2},
        "other_income": {"savings_interest": oth_src},
        "deductions": {
            "sec_80c": sec80c,
            "sec_80d_self": sec80d,
            "sec_80ccd_2": sec80ccd2,
            "sec_80tta_ttb": sec80tta,
        },
        "taxes_paid": {"tds_salary": tds_claimed},
        "filed_itr": {
            "itr_form": itr_name,
            "regime_chosen": regime,
            "reported_gross_salary": gross_sal,
            "reported_other_income": oth_src,
            "claimed_deductions": {
                "sec_80c": sec80c,
                "sec_80d_self": sec80d,
                "sec_80ccd_2": sec80ccd2,
                "sec_80tta_ttb": sec80tta,
            },
            "tax_paid_claimed": tds_claimed,
            "tax_liability_filed": tax_liab,
            "refund_claimed": refund_claimed,
        },
    }
    return fields, mapped, ay


def _parse_capital_gains_csv_or_text(text: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    ay = _extract_ay(text, "2026-27")
    fields: List[Dict[str, Any]] = []
    stcg_pre = 0.0
    stcg_post = 0.0
    ltcg_pre = 0.0
    ltcg_post = 0.0
    debt_gains = 0.0
    vda_gains = 0.0
    vda_losses = 0.0

    # Try CSV parsing if comma-separated header exists
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    parsed_csv_rows = 0
    if len(lines) >= 2 and "," in lines[0]:
        try:
            reader = csv.DictReader(io.StringIO("\n".join(lines)))
            for row in reader:
                norm = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
                pnl = parse_indian_number(
                    norm.get("realized_pnl")
                    or norm.get("realized_gain_inr")
                    or norm.get("realized_gain")
                    or norm.get("pnl")
                    or norm.get("profit")
                    or norm.get("gain")
                    or norm.get("net_gain")
                    or 0
                )
                sell_v = norm.get("sell_value") or norm.get("sell_value_inr")
                buy_v = norm.get("buy_value") or norm.get("buy_value_inr")
                if pnl == 0 and sell_v and buy_v:
                    pnl = parse_indian_number(sell_v) - parse_indian_number(buy_v)

                asset = (
                    norm.get("section")
                    + " "
                    + (norm.get("asset_type") or norm.get("category") or norm.get("symbol") or "")
                ).upper() if norm.get("section") else (norm.get("asset_type") or norm.get("category") or norm.get("symbol") or "").upper()
                term = (norm.get("holding_period") or norm.get("term") or asset).upper()
                sell_date = norm.get("sell_date") or norm.get("transfer_date") or "2025-12-01"
                is_pre_jul23 = bool(sell_date and sell_date < "2024-07-23")

                parsed_csv_rows += 1
                if "VDA" in asset or "CRYPTO" in asset or "BTC" in asset or "ETH" in asset or "VDA" in term:
                    if pnl >= 0:
                        vda_gains += pnl
                    else:
                        vda_losses += abs(pnl)
                elif "DEBT" in asset:
                    debt_gains += pnl
                elif "LONG" in term or "LTCG" in term or "112A" in asset:
                    if is_pre_jul23:
                        ltcg_pre += pnl
                    else:
                        ltcg_post += pnl
                else:
                    if is_pre_jul23:
                        stcg_pre += pnl
                    else:
                        stcg_post += pnl
        except Exception:
            parsed_csv_rows = 0

    if parsed_csv_rows == 0:
        s_val, _ = _regex_amount(text, [r"(?:STCG|Short[\s\-]*Term\s*Capital\s*Gain|111A)[^\d\n]{0,45}((?:Rs\.?|₹)?\s*[\d,]+)"])
        if s_val:
            stcg_post = s_val
        l_val, _ = _regex_amount(text, [r"(?:LTCG|Long[\s\-]*Term\s*Capital\s*Gain|112A)[^\d\n]{0,45}((?:Rs\.?|₹)?\s*[\d,]+)"])
        if l_val:
            ltcg_post = l_val
        v_val, _ = _regex_amount(text, [r"(?:VDA|Crypto|115BBH)[^\d\n]{0,45}((?:Rs\.?|₹)?\s*[\d,]+)"])
        if v_val:
            vda_gains = v_val

    cg_map: Dict[str, Any] = {
        "stcg_111a_pre_jul23": stcg_pre,
        "stcg_111a_post_jul23": stcg_post,
        "ltcg_112a_pre_jul23": ltcg_pre,
        "ltcg_112a_post_jul23": ltcg_post,
        "debt_mf_gains": debt_gains,
        "vda_crypto_gains": vda_gains,
        "vda_crypto_losses": vda_losses,
    }
    for key, label in [
        ("stcg_111a_pre_jul23", "Equity STCG u/s 111A (Pre-23 Jul 2024 @ 15%)"),
        ("stcg_111a_post_jul23", "Equity STCG u/s 111A (On/After 23 Jul 2024 @ 20%)"),
        ("ltcg_112a_pre_jul23", "Equity LTCG u/s 112A (Pre-23 Jul 2024 @ 10%)"),
        ("ltcg_112a_post_jul23", "Equity LTCG u/s 112A (On/After 23 Jul 2024 @ 12.5%)"),
        ("debt_mf_gains", "Specified Debt MF Gains u/s 50AA (Slab Rate)"),
        ("vda_crypto_gains", "Crypto / VDA Positive Gains u/s 115BBH (Flat 30%)"),
        ("vda_crypto_losses", "Crypto / VDA Losses (Non-Offsettable u/s 115BBH)"),
    ]:
        if cg_map[key] != 0:
            fields.append({
                "field_key": f"capital_gains.{key}",
                "label": label,
                "value": cg_map[key],
                "confidence": 0.97,
                "source_snippet": f"{label}: ₹{cg_map[key]:,.0f}",
            })

    mapped = {"country": "IN", "assessment_year": ay, "capital_gains": cg_map}
    return fields, mapped, ay


def _parse_intimation_or_notice(text: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    ay = _extract_ay(text, "2025-26")
    fields: List[Dict[str, Any]] = []
    pan = _extract_pan(text)
    if pan:
        fields.append({"field_key": "taxpayer_profile.pan", "label": "PAN", "value": pan, "confidence": 0.99, "source_snippet": f"PAN: {pan}"})

    din_m = re.search(r"(?:DIN|Communication\s*Reference\s*No\.?)[^\w\n]{0,15}([A-Z0-9/\-]{8,35})", text, re.IGNORECASE)
    if din_m:
        fields.append({"field_key": "din_reference", "label": "DIN / Reference No.", "value": din_m.group(1), "confidence": 0.98, "source_snippet": din_m.group(0)[:120]})

    tp_inc, snip1 = _regex_amount(text, [
        r"provided\s*by\s*Taxpayer[^\d\n]{0,50}((?:Rs\.?|₹|INR)?\s*[\d,]+)",
    ])
    if tp_inc is not None:
        fields.append({"field_key": "income_reported_by_taxpayer", "label": "Income Reported by Taxpayer", "value": tp_inc, "confidence": 0.97, "source_snippet": snip1})

    cpc_inc, snip2 = _regex_amount(text, [
        r"computed\s*under\s*section\s*143\(1\)[^\d\n]{0,60}((?:Rs\.?|₹|INR)?\s*[\d,]+)",
    ])
    if cpc_inc is not None:
        fields.append({"field_key": "income_computed_143_1", "label": "Income Computed u/s 143(1)", "value": cpc_inc, "confidence": 0.97, "source_snippet": snip2})

    demand, snip3 = _regex_amount(text, [
        r"(?:Net\s*Amount\s*Payable|Demand\s*Raised|Tax\s*Payable)[^\d\n]{0,50}((?:Rs\.?|₹|INR)?\s*[\d,]+)",
    ])
    if demand is not None:
        fields.append({"field_key": "demand_payable", "label": "Net Demand Payable", "value": demand, "confidence": 0.98, "source_snippet": snip3})

    refund, snip4 = _regex_amount(text, [
        r"(?:Refund\s*(?:Due|Determined|Issued))[^\d\n]{0,50}((?:Rs\.?|₹|INR)?\s*[\d,]+)",
    ])
    if refund is not None:
        fields.append({"field_key": "refund_determined", "label": "Refund Determined", "value": refund, "confidence": 0.98, "source_snippet": snip4})

    return fields, {"country": "IN", "assessment_year": ay}, ay


def _try_gemini_multimodal_extract(
    file_bytes: Optional[bytes],
    mime_type: str,
    text_context: str,
) -> Optional[Dict[str, Any]]:
    """Optional Gemini 2.5 Flash multimodal extraction when GEMINI_API_KEY is configured."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    prompt = (
        "Extract Indian tax document fields as strict JSON with keys: "
        "detected_doc_type (one of form16, ais, form26as, itr_json, intimation_143_1, capital_gains, notice), "
        "assessment_year (e.g. '2026-27'), "
        "extracted_fields (list of {field_key, label, value, confidence, source_snippet}), "
        "mapped_tax_payload (partial TaxFiler calculate payload)."
    )

    # 1) Try official google-genai SDK first
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        contents: List[Any] = [prompt]
        if file_bytes and mime_type.startswith(("image/", "application/pdf")):
            contents.append(types.Part.from_bytes(data=file_bytes, mime_type=mime_type))
        elif text_context:
            contents.append(text_context[:25000])

        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        if resp and resp.text:
            return json.loads(resp.text)
    except Exception:
        pass

    # 2) Clean httpx REST fallback for Python 3.9 or environments without google-genai wheel
    try:
        import httpx

        parts: List[Dict[str, Any]] = [{"text": prompt}]
        if file_bytes and mime_type.startswith(("image/", "application/pdf")):
            parts.append({
                "inline_data": {
                    "mime_type": mime_type,
                    "data": base64.b64encode(file_bytes).decode("ascii"),
                }
            })
        elif text_context:
            parts.append({"text": text_context[:25000]})

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        with httpx.Client(timeout=8.0) as client:
            r = client.post(
                url,
                json={
                    "contents": [{"parts": parts}],
                    "generationConfig": {"responseMimeType": "application/json"},
                },
            )
            if r.status_code == 200:
                cand_text = (
                    r.json()
                    .get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                if cand_text:
                    return json.loads(cand_text)
    except Exception:
        pass

    return None


def parse_tax_document(
    file_bytes: Optional[bytes] = None,
    filename: str = "",
    content_type: str = "",
    raw_text: Optional[str] = None,
    raw_json: Optional[Dict[str, Any]] = None,
    doc_type_hint: Optional[str] = None,
    password: Optional[str] = None,
) -> Dict[str, Any]:
    """Unified deterministic + optional Gemini multimodal tax document scanner."""
    warnings: List[str] = []
    parser_used = "deterministic_text"
    text = raw_text or ""
    fname_lower = (filename or "").lower()
    mime = (content_type or "").lower()

    if file_bytes is not None:
        if fname_lower.endswith(".json") or "json" in mime:
            parser_used = "deterministic_json"
            try:
                decoded = json.loads(file_bytes.decode("utf-8", errors="replace"))
                if isinstance(decoded, dict):
                    raw_json = decoded
                else:
                    text = json.dumps(decoded)
            except Exception as exc:
                warnings.append(f"Invalid JSON syntax ({exc}); falling back to text parser.")
                text = file_bytes.decode("utf-8", errors="replace")
        elif fname_lower.endswith(".pdf") or "pdf" in mime or file_bytes[:4] == b"%PDF":
            parser_used = "deterministic_pdf"
            pdf_text, pdf_warns = extract_pdf_text(file_bytes, password=password)
            text = pdf_text
            warnings.extend(pdf_warns)
        elif fname_lower.endswith(".csv") or "csv" in mime:
            parser_used = "deterministic_csv"
            text = file_bytes.decode("utf-8", errors="replace")
        elif fname_lower.endswith((".png", ".jpg", ".jpeg", ".webp")) or mime.startswith("image/"):
            parser_used = "multimodal_image"
            if not mime:
                mime = "image/png" if fname_lower.endswith(".png") else "image/jpeg"
        else:
            parser_used = "deterministic_text"
            text = file_bytes.decode("utf-8", errors="replace")
    elif raw_json is not None:
        parser_used = "deterministic_json"
    elif text.strip().startswith("{"):
        try:
            maybe_json = json.loads(text)
            if isinstance(maybe_json, dict):
                raw_json = maybe_json
                parser_used = "deterministic_json"
        except Exception:
            pass

    detected_type = detect_document_type(
        text=text, raw_json=raw_json, filename=filename, hint=doc_type_hint
    )

    if detected_type == "itr_json" and isinstance(raw_json, dict):
        fields, mapped, ay = _parse_itr_json(raw_json)
    elif detected_type == "ais":
        fields, mapped, ay = _parse_ais_json_or_text(text=text, raw_json=raw_json)
    elif detected_type == "form26as":
        fields, mapped, ay = _parse_form26as_text(text)
    elif detected_type == "capital_gains":
        fields, mapped, ay = _parse_capital_gains_csv_or_text(text)
    elif detected_type in ("intimation_143_1", "notice"):
        fields, mapped, ay = _parse_intimation_or_notice(text)
    else:
        fields, mapped, ay = _parse_form16_text(text)

    ai_enhanced = False
    should_try_ai = bool(os.getenv("GEMINI_API_KEY", "").strip()) and (
        parser_used == "multimodal_image" or len(fields) == 0
    )
    if should_try_ai:
        ai_res = _try_gemini_multimodal_extract(
            file_bytes=file_bytes,
            mime_type=mime or "application/octet-stream",
            text_context=text,
        )
        if isinstance(ai_res, dict) and ai_res.get("extracted_fields"):
            ai_enhanced = True
            parser_used = f"{parser_used}+gemini_2_5_flash"
            detected_type = str(ai_res.get("detected_doc_type") or detected_type)
            ay = str(ai_res.get("assessment_year") or ay)
            fields = ai_res["extracted_fields"]
            if isinstance(ai_res.get("mapped_tax_payload"), dict):
                mapped = {**mapped, **ai_res["mapped_tax_payload"]}
    elif parser_used == "multimodal_image" and not os.getenv("GEMINI_API_KEY", "").strip():
        warnings.append(
            "Image uploaded without GEMINI_API_KEY set. Set GEMINI_API_KEY for vision OCR, or upload PDF/JSON/CSV/TXT for 100% deterministic offline parsing."
        )

    overall_conf = (
        round(sum(float(f.get("confidence", 0.9)) for f in fields) / len(fields), 2)
        if fields
        else 0.5
    )

    return {
        "detected_doc_type": detected_type,
        "doc_type_label": DOC_TYPE_LABELS.get(detected_type, "Tax Document"),
        "parser_used": parser_used,
        "ai_enhanced": ai_enhanced,
        "overall_confidence": overall_conf,
        "assessment_year": ay,
        "extracted_fields": fields,
        "mapped_tax_payload": mapped,
        "warnings": warnings,
    }
