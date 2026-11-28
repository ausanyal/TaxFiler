"""Deterministic + Multimodal Gemini AI Tax Document Scanner & Parser.

Supports:
- Native AES-256-CBC + PBKDF2-HMAC-SHA256 decryption of official CBDT encrypted `AIS.json`
  (`Annual Information Statement (AIS) - JSON (for AIS Utility)` v15.0.0+)
- Real CBDT AIS v15.0.0 schema (`header`, `partA`, `partB.sections` across `tdsTcs`, `sft`,
  `other-info` Annexure II Salary/RSU perquisites, `paymentOfTaxes`, `demandAndRefund`)
- PDF files via pypdf (Form 16 Part A & B, Form 26AS, AIS/TIS PDF, 143(1) Intimation, Broker CG, Notices)
- JSON files/objects (Official Income Tax Portal ITR-1..4 JSON & AIS Utility JSON)
- CSV files/text (Broker Tax P&L / Capital Gains / VDA Crypto statements with July 23, 2024 split)
- TXT paste & PNG/JPG images (via optional google-genai gemini-2.5-flash multimodal extraction)
"""

from __future__ import annotations

import base64
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import subprocess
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

_ENCRYPTED_AIS_RE = re.compile(r"^[0-9a-fA-F]{64}[A-Za-z0-9+/=\s]{32,}$")


def parse_indian_number(val: Any) -> float:
    """Parse rupee strings like 'Rs. 12,75,000.00', '3,38,17,047', '₹ 42,000', '(15,000)' into float."""
    if val is None or isinstance(val, bool):
        return 0.0
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s or s.upper() in ("NA", "N/A", "NIL", "-", "--", "NULL", "NONE"):
        return 0.0
    negative = (s.startswith("(") and s.endswith(")")) or s.startswith("-")
    cleaned = re.sub(r"(?i)(rs\.?|inr|₹|,|\s)", "", s.strip("()"))
    match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return 0.0
    num = float(match.group(0))
    return -abs(num) if negative else num


def is_encrypted_cbdt_ais_payload(raw_str: str) -> bool:
    """Detect CBDT AES-256-CBC encrypted AIS Utility JSON (32 hex IV + 32 hex Salt + Base64 ciphertext)."""
    if not raw_str:
        return False
    s = raw_str.lstrip("\ufeff").strip()
    if len(s) < 96 or s.startswith(("{", "[", "%PDF")):
        return False
    if not _ENCRYPTED_AIS_RE.match(s):
        return False
    b64_clean = re.sub(r"\s+", "", s[64:])
    if len(b64_clean) < 24 or (len(b64_clean) % 4) != 0:
        return False
    try:
        ct = base64.b64decode(b64_clean, validate=True)
        return len(ct) >= 16 and (len(ct) % 16) == 0
    except Exception:
        return False


def _aes256_cbc_decrypt_pkcs7(ciphertext: bytes, key: bytes, iv: bytes) -> Optional[bytes]:
    """Decrypt AES-256-CBC + PKCS#7 ciphertext via `cryptography` (primary) or `openssl` CLI (macOS fallback)."""
    try:
        from cryptography.hazmat.primitives import padding as sym_padding  # type: ignore
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # type: ignore

        cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
        decryptor = cipher.decryptor()
        padded = decryptor.update(ciphertext) + decryptor.finalize()
        unpadder = sym_padding.PKCS7(128).unpadder()
        return unpadder.update(padded) + unpadder.finalize()
    except ImportError:
        pass
    except Exception:
        return None

    try:
        proc = subprocess.run(
            ["openssl", "enc", "-d", "-aes-256-cbc", "-K", key.hex(), "-iv", iv.hex()],
            input=ciphertext,
            capture_output=True,
            timeout=5.0,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout:
            return proc.stdout
    except Exception:
        return None
    return None


def decrypt_cbdt_ais_json(
    encrypted_str: str,
    password: Optional[str] = None,
    pan_hint: Optional[str] = None,
) -> Tuple[Optional[Dict[str, Any]], str]:
    """Decrypt official CBDT AES-256-CBC encrypted AIS Utility JSON using PAN + DDMMYYYY."""
    s = encrypted_str.lstrip("\ufeff").strip()
    if not is_encrypted_cbdt_ais_payload(s):
        return None, "Payload is not a valid CBDT encrypted AIS JSON string."

    if not password or not password.strip():
        return (
            None,
            (
                "This official CBDT 'AIS - JSON (for AIS Utility)' file is AES-256 encrypted by the Income Tax Portal "
                "(that's why it looks like encrypted gibberish in a text editor!). Enter your unlock password as "
                "lowercase PAN + Date of Birth in DDMMYYYY format (e.g. abcde1234f15081995) to decrypt and scan it automatically."
            ),
        )

    iv = bytes.fromhex(s[:32])
    salt = bytes.fromhex(s[32:64])
    ct = base64.b64decode(re.sub(r"\s+", "", s[64:]))

    pw_raw = password.strip()
    pw_norm = re.sub(r"[\s/\-\.]", "", pw_raw)

    candidates: List[str] = []

    def _add(cand: str) -> None:
        if cand and cand not in candidates:
            candidates.append(cand)

    m_pan_dob = re.fullmatch(r"([A-Za-z]{5}[0-9]{4}[A-Za-z])(\d{8})", pw_norm)
    if m_pan_dob:
        pan_l = m_pan_dob.group(1).lower()
        dob = m_pan_dob.group(2)
        _add(f"{pan_l}GQ39%*g{dob}")
        _add(f"{pan_l}{dob}")
        _add(f"{pan_l}gq39%*g{dob}")
        _add(f"{pan_l.upper()}GQ39%*g{dob}")

    if pan_hint:
        ph_clean = pan_hint.strip()
        if re.fullmatch(r"[A-Za-z]{5}[0-9]{4}[A-Za-z]", ph_clean) and re.fullmatch(r"\d{8}", pw_norm):
            ph_l = ph_clean.lower()
            _add(f"{ph_l}GQ39%*g{pw_norm}")
            _add(f"{ph_l}{pw_norm}")
            _add(f"{ph_l.upper()}GQ39%*g{pw_norm}")

    _add(pw_raw)
    _add(pw_norm)

    for cand in candidates:
        key = hashlib.pbkdf2_hmac("sha256", cand.encode("utf-8"), salt, 1000, 32)
        plain_bytes = _aes256_cbc_decrypt_pkcs7(ct, key, iv)
        if not plain_bytes:
            continue
        try:
            plain_str = plain_bytes.decode("utf-8").lstrip("\ufeff").strip()
            if plain_str.startswith("{"):
                parsed = json.loads(plain_str)
                if isinstance(parsed, dict):
                    return parsed, ""
        except Exception:
            continue

    return (
        None,
        (
            "Incorrect unlock password for encrypted CBDT AIS JSON. Please enter your 10-character PAN in lowercase "
            "immediately followed by your Date of Birth in DDMMYYYY format without spaces (e.g. abcde1234f15081995)."
        ),
    )


def _extract_pdf_streams_stdlib(file_bytes: bytes) -> Tuple[str, List[str], bool, bool]:
    """Pure-Python stdlib PDF stream & text operator extractor (supports uncompressed & FlateDecode)."""
    import zlib

    warnings: List[str] = []
    if b"/Encrypt" in file_bytes[:4096] or b"/Encrypt" in file_bytes[-4096:]:
        warnings.append(
            "This PDF is password-protected. Enter your unlock password (usually lowercase PAN + DDMMYYYY, e.g. abcde1234f15081995)."
        )
        return "", warnings, True, True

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
        for lit in re.finditer(r"\((?:\\.|[^\\)])*\)", text_latin):
            s = lit.group(0)[1:-1]
            s = s.replace(r"\(", "(").replace(r"\)", ")").replace(r"\\", "\\")
            if s.strip():
                extracted_chunks.append(s)

    if extracted_chunks:
        return "\n".join(extracted_chunks), warnings, False, False
    return file_bytes.decode("utf-8", errors="ignore"), warnings, False, False


def _build_pdf_password_candidates(
    password: Optional[str] = None, pan_hint: Optional[str] = None
) -> List[str]:
    """Build candidate passwords so ONE `pan+DDMMYYYY` entry unlocks AIS, 143(1), 26AS (`DDMMYYYY`), and Form 16 PDFs."""
    cands: List[str] = []

    def _add(val: str) -> None:
        if val not in cands:
            cands.append(val)

    if password:
        raw = password
        stripped = password.strip()
        norm = re.sub(r"[\s/\-\.]", "", stripped)
        for p in (raw, stripped, stripped.lower(), stripped.upper()):
            if p:
                _add(p)

        m = re.fullmatch(r"([A-Za-z]{5}[0-9]{4}[A-Za-z])(\d{8})", norm)
        if m:
            pan10, dob8 = m.group(1), m.group(2)
            pan_lower, pan_upper = pan10.lower(), pan10.upper()
            for p in (
                dob8,
                pan_upper,
                pan_lower,
                f"{pan_lower}{dob8}",
                f"{pan_upper}{dob8}",
            ):
                _add(p)
        elif re.fullmatch(r"\d{8}", norm):
            _add(norm)
            if pan_hint and re.fullmatch(r"[A-Za-z]{5}[0-9]{4}[A-Za-z]", pan_hint.strip()):
                ph_l = pan_hint.strip().lower()
                ph_u = pan_hint.strip().upper()
                _add(f"{ph_l}{norm}")
                _add(f"{ph_u}{norm}")
                _add(ph_u)
                _add(ph_l)

    _add("")
    return cands


def _extract_pdf_text_ex(
    file_bytes: bytes, password: Optional[str] = None, pan_hint: Optional[str] = None
) -> Tuple[str, List[str], bool, bool]:
    """Extract text from PDF bytes, returning (text, warnings, is_encrypted, is_locked_pdf)."""
    warnings: List[str] = []
    try:
        from pypdf import PdfReader  # type: ignore
    except ImportError:
        return _extract_pdf_streams_stdlib(file_bytes)

    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        is_enc = bool(reader.is_encrypted)
        if is_enc:
            unlocked = False
            pw_cands = _build_pdf_password_candidates(password=password, pan_hint=pan_hint)
            for candidate in pw_cands:
                try:
                    if reader.decrypt(candidate) > 0:
                        unlocked = True
                        break
                except Exception:
                    continue
            if not unlocked:
                warnings.append(
                    "PDF is password-protected. Enter lowercase PAN + DDMMYYYY (e.g. abcde1234f15081995) — TaxFiler automatically tries DDMMYYYY for Form 26AS and PAN/DOB combos for Form 16!"
                )
                return "", warnings, True, True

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

        return "\n".join(pages_text), warnings, is_enc, False
    except Exception as exc:
        warnings.append(f"PDF text extraction encountered an issue ({exc}); attempted plain-text fallback.")
        return file_bytes.decode("utf-8", errors="ignore"), warnings, False, False


def extract_pdf_text(file_bytes: bytes, password: Optional[str] = None) -> Tuple[str, List[str]]:
    """Extract text and AcroForm fields from PDF bytes using pypdf (backward-compatible tuple)."""
    txt, warns, _, _ = _extract_pdf_text_ex(file_bytes, password=password)
    return txt, warns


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
        if "ITR" in keys_upper or any(
            k in keys_upper
            for k in (
                "ITR1",
                "ITR2",
                "ITR3",
                "ITR4",
                "FORM_ITR1",
                "FORM_ITR2",
                "FORM_ITR3",
                "FORM_ITR4",
                "PERSONALINFO",
                "PARTA_GEN1",
                "PARTB-TI",
                "PARTB_TI",
                "PARTB_TTI",
            )
        ):
            return "itr_json"
        if str(raw_json.get("formType") or "").upper() == "AIS" or any(
            k in raw_json
            for k in (
                "aisHeader",
                "tdsTcsInformation",
                "sftInformation",
                "ais_data",
                "tisSummary",
                "partA",
                "partB",
                "jsonVersion",
                "assesseeDetails",
            )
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
    if (
        "FORM 26AS" in upper
        or "SECTION 203AA" in upper
        or "ANNUAL TAX STATEMENT" in upper
        or "TDS-CPC" in upper
        or ("TRACES" in upper and ("PART A" in upper or "PART-A" in upper or "PART I" in upper))
        or any(tok in upper for tok in ("^192^", "^194A^", "^194J^", "^194^", "^PART A", "^PART-A"))
    ):
        return "form26as"
    if any(
        tok in upper
        for tok in (
            "ANNUAL INFORMATION STATEMENT",
            "TAXPAYER INFORMATION SUMMARY",
            "SFT-005",
            "SFT-015",
            "SFT-016",
            "SFT-17",
            "SFT-18",
            "TDS-194A",
            "SALARY RECEIVED (SECTION 192)",
            "DIVIDEND RECEIVED (SECTION 194)",
        )
    ):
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


def _fy_to_ay(fy_str: str, default_ay: str = "2026-27") -> str:
    m = re.search(r"(20\d{2})", str(fy_str or ""))
    if m:
        yr = int(m.group(1)) + 1
        return f"{yr}-{str(yr + 1)[2:]}"
    return default_ay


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


def _parse_flexible_date(dt_str: Any) -> Optional[dt.date]:
    if not dt_str:
        return None
    s = str(dt_str).strip()[:10]
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _is_before_jul23_2024(dt_str: Any) -> bool:
    parsed = _parse_flexible_date(dt_str)
    if parsed is None:
        return False
    return parsed < dt.date(2024, 7, 23)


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


def _zip_label_row(labels: List[Any], row: List[Any]) -> Dict[str, Any]:
    """Map CBDT AIS columnLabel (strings or {field, name, infoCode} dicts) to a row's values."""
    out: Dict[str, Any] = {}
    for idx, col in enumerate(labels):
        val = row[idx] if idx < len(row) else None
        if isinstance(col, dict):
            f_key = str(col.get("field") or col.get("key") or "").strip()
            n_key = str(col.get("name") or col.get("label") or "").strip()
            if f_key:
                out[f_key] = val
                out[f_key.lower()] = val
            if n_key:
                out[n_key] = val
                out[n_key.lower()] = val
        else:
            s_key = str(col).strip()
            if s_key:
                out[s_key] = val
                out[s_key.lower()] = val
    return out


def _normalize_table_rows(column_data: Any) -> List[List[Any]]:
    if not isinstance(column_data, list) or not column_data:
        return []
    if isinstance(column_data[0], list):
        return [r for r in column_data if isinstance(r, list)]
    return [column_data]


def _iter_cbdt_section_elements(sec: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Yield {l2, l1} element dicts inside a CBDT AIS v15.0.0 `partB.sections[]` entry."""
    elements: List[Dict[str, Any]] = []
    for k in ("data", "items", "elements", "information", "rows", "subSections", "categories"):
        val = sec.get(k)
        if isinstance(val, list) and val and all(isinstance(x, dict) for x in val):
            elements.extend(val)
    if not elements:
        for k, val in sec.items():
            if k == "columnLabel" or k == "columnData":
                continue
            if isinstance(val, list) and val and all(isinstance(x, dict) and ("l2" in x or "l1" in x or "columnData" in x) for x in val):
                elements.extend(val)
    if "l2" in sec or "l1" in sec or "columnData" in sec:
        elements.append(sec)
    return elements


def _is_inactive_ais_row(row_map: Dict[str, Any]) -> bool:
    status_val = str(
        row_map.get("status")
        or row_map.get("information status")
        or row_map.get("rowstatus")
        or ""
    ).strip().lower()
    return status_val in ("inactive", "duplicate", "rejected", "deleted", "cancelled")


def _parse_cbdt_ais_v15(raw_json: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    """Parse real CBDT AIS Utility v15.0.0 JSON (`header`, `partA`, `partB.sections`)."""
    fields: List[Dict[str, Any]] = []
    ay = "2026-27"

    # 1. Header -> Financial Year -> Assessment Year
    hdr = raw_json.get("header")
    if isinstance(hdr, dict) and "columnLabel" in hdr:
        hdr_rows = _normalize_table_rows(hdr.get("columnData"))
        if hdr_rows:
            hdr_map = _zip_label_row(hdr.get("columnLabel") or [], hdr_rows[0])
            fy_val = hdr_map.get("financial year") or hdr_map.get("fy")
            ay_val = hdr_map.get("assessment year") or hdr_map.get("ay")
            if ay_val:
                ay = _extract_ay(f"Assessment Year: {ay_val}", "2026-27")
            elif fy_val:
                ay = _fy_to_ay(str(fy_val), "2026-27")

    # 2. Part A -> PAN, Name, Date of Birth -> Age & Age Category
    profile: Dict[str, Any] = {}
    part_a = raw_json.get("partA")
    if isinstance(part_a, dict) and "columnLabel" in part_a:
        pa_rows = _normalize_table_rows(part_a.get("columnData"))
        if pa_rows:
            pa_map = _zip_label_row(part_a.get("columnLabel") or [], pa_rows[0])
            for k_low, v in pa_map.items():
                if not v:
                    continue
                if "pan" in k_low or "permanent account number" in k_low:
                    pan_s = str(v).strip().upper()
                    if re.fullmatch(r"[A-Z]{5}[0-9]{4}[A-Z]", pan_s):
                        profile["pan"] = pan_s
                elif "name of assessee" in k_low or k_low == "name":
                    profile["name"] = str(v).strip()
                elif "date of birth" in k_low or k_low == "dob":
                    dob_dt = _parse_flexible_date(v)
                    if dob_dt:
                        fy_end_yr = int(ay[:4])
                        ref_dt = dt.date(fy_end_yr, 3, 31)
                        age = ref_dt.year - dob_dt.year - ((ref_dt.month, ref_dt.day) < (dob_dt.month, dob_dt.day))
                        age = max(0, min(120, age))
                        profile["age"] = age
                        profile["age_category"] = (
                            "super_senior_80_plus"
                            if age >= 80
                            else ("senior_60_79" if age >= 60 else "below_60")
                        )

    if profile.get("pan"):
        fields.append({
            "field_key": "taxpayer_profile.pan",
            "label": "Assessee PAN (AIS Part A)",
            "value": profile["pan"],
            "confidence": 1.0,
            "source_snippet": f"PAN: {profile['pan']}",
        })
    if profile.get("name"):
        fields.append({
            "field_key": "taxpayer_profile.name",
            "label": "Name of Assessee (AIS Part A)",
            "value": profile["name"],
            "confidence": 1.0,
            "source_snippet": f"Assessee: {profile['name']}",
        })

    # 3. Part B Sections
    tds192_sal = 0.0
    ann2_gross_salary = 0.0
    rsu_perquisites_172 = 0.0
    tds194_div = 0.0
    sft015_div = 0.0
    tds194a_fd = 0.0
    sft_td_amt = 0.0
    sav_int = 0.0
    prof_receipts = 0.0
    other_taxable_inc = 0.0
    emp_nps_80ccd2 = 0.0

    tds_sal = 0.0
    tds_other = 0.0
    tcs_total = 0.0
    adv_tax = 0.0
    sat_tax = 0.0

    stcg_pre = 0.0
    stcg_post = 0.0
    ltcg_pre = 0.0
    ltcg_post = 0.0
    debt_mf_gains = 0.0

    part_b = raw_json.get("partB") if isinstance(raw_json.get("partB"), dict) else {}
    sections = part_b.get("sections") if isinstance(part_b.get("sections"), list) else []

    for sec in sections:
        if not isinstance(sec, dict):
            continue
        sec_key = str(sec.get("sectionKey") or sec.get("key") or sec.get("type") or "").strip()
        sec_key_low = sec_key.lower()

        for elem in _iter_cbdt_section_elements(sec):
            l2 = elem.get("l2") if isinstance(elem.get("l2"), dict) else {}
            l2_labels = l2.get("columnLabel") or []
            l2_rows = _normalize_table_rows(l2.get("columnData"))
            l2_map = _zip_label_row(l2_labels, l2_rows[0]) if l2_rows else {}

            l1 = elem.get("l1") if isinstance(elem.get("l1"), dict) else (elem if "columnData" in elem and "l2" not in elem else {})
            l1_labels = l1.get("columnLabel") or []
            l1_raw_rows = l1.get("columnData") or []

            info_code = str(
                l2_map.get("information code")
                or elem.get("infoCode")
                or elem.get("informationCode")
                or ""
            ).strip()
            if not info_code and l1_labels:
                for col_item in l1_labels:
                    if isinstance(col_item, dict) and col_item.get("infoCode"):
                        info_code = str(col_item["infoCode"]).strip()
                        break

            cat_code = str(l2_map.get("information category code") or elem.get("categoryCode") or "").strip().upper()
            info_desc = str(
                l2_map.get("information description")
                or l2_map.get("information category")
                or elem.get("description")
                or ""
            ).strip()

            derived_raw = l2_map.get("derived amount")
            l2_amt = (
                parse_indian_number(derived_raw)
                if (derived_raw is not None and str(derived_raw).strip() != "")
                else parse_indian_number(l2_map.get("amount"))
            )

            active_l1: List[Dict[str, Any]] = []
            if isinstance(l1_raw_rows, list) and l1_raw_rows:
                if isinstance(l1_raw_rows[0], dict):
                    for rd in l1_raw_rows:
                        low_rd = {**rd, **{str(k).lower(): v for k, v in rd.items()}}
                        if not _is_inactive_ais_row(low_rd):
                            active_l1.append(low_rd)
                else:
                    for row_vals in _normalize_table_rows(l1_raw_rows):
                        rmap = _zip_label_row(l1_labels, row_vals)
                        if not _is_inactive_ais_row(rmap):
                            active_l1.append(rmap)

            code_up = info_code.upper()
            desc_up = info_desc.upper()

            if sec_key_low == "tdstcs" or (not sec_key_low and (code_up.startswith("TDS") or code_up.startswith("TCS"))):
                paid_sum = 0.0
                ded_sum = 0.0
                if active_l1:
                    for r in active_l1:
                        paid_sum += parse_indian_number(
                            r.get("amtpaid")
                            or r.get("amountpaid")
                            or r.get("amountcredited")
                            or r.get("amountpaidorcredited")
                            or r.get("amount paid/credited")
                            or r.get("amount")
                            or 0
                        )
                        ded_sum += parse_indian_number(
                            r.get("amountdeducted")
                            or r.get("taxdeducted")
                            or r.get("tdsamount")
                            or r.get("tcsamount")
                            or r.get("tax deducted/collected")
                            or r.get("tds")
                            or 0
                        )
                elif not l1_raw_rows:
                    paid_sum = l2_amt

                if code_up.startswith("TCS") or "206C" in code_up or "TAX COLLECTED" in desc_up:
                    tcs_total += ded_sum
                elif "192" in code_up or cat_code == "SAL" or "SALARY" in desc_up:
                    tds192_sal += paid_sum
                    tds_sal += ded_sum
                elif "194A" in code_up or cat_code == "IND" or "DEPOSIT" in desc_up:
                    tds194a_fd += paid_sum
                    tds_other += ded_sum
                elif "194J" in code_up or "PROFESSION" in desc_up or "TECHNICAL" in desc_up:
                    prof_receipts += paid_sum
                    tds_other += ded_sum
                elif "194LBB" in code_up or cat_code == "IDI" or "INVESTMENT FUND" in desc_up:
                    other_taxable_inc += paid_sum
                    tds_other += ded_sum
                elif code_up in ("TDS-194", "194", "TDS-194K") or cat_code == "DIV" or "DIVIDEND" in desc_up:
                    tds194_div += paid_sum
                    tds_other += ded_sum
                else:
                    tds_other += ded_sum

            elif sec_key_low in ("other-info", "otherinfo", "other_info") or "ANN.II" in code_up or "ANN-II" in code_up:
                if "SAL" in code_up or "ANN.II" in code_up or "SALARY" in desc_up:
                    if active_l1:
                        for r in active_l1:
                            g_tot = parse_indian_number(r.get("grosssalary") or r.get("totalgrosssalary") or 0)
                            g_171 = parse_indian_number(r.get("grosssalary171") or r.get("salary171") or 0)
                            p_172 = parse_indian_number(r.get("valueofperquisites172") or r.get("perquisites172") or 0)
                            p_173 = parse_indian_number(r.get("profitsinlieuofsalary173") or r.get("profitsinlieu173") or 0)
                            ann2_gross_salary += g_tot if g_tot > 0 else (g_171 + p_172 + p_173)
                            rsu_perquisites_172 += p_172
                    elif not l1_raw_rows:
                        ann2_gross_salary += l2_amt

            elif sec_key_low == "sft" or code_up.startswith("SFT"):
                if (
                    (any(tok in code_up for tok in ("SFT-17", "SFT-18", "SFT-017", "SFT-018")) or cat_code == "SOS")
                    and "(PUR)" not in code_up
                    and cat_code != "PMF"
                ):
                    for r in active_l1:
                        sale_v = parse_indian_number(
                            r.get("salesconsideration")
                            or r.get("saleconsideration")
                            or r.get("salevalue")
                            or r.get("sales consideration")
                            or 0
                        )
                        cost_raw = parse_indian_number(
                            r.get("costofacquisition")
                            or r.get("costvalue")
                            or r.get("purchasecost")
                            or r.get("cost of acquisition")
                            or 0
                        )
                        fmv_v = parse_indian_number(
                            r.get("fmvvalue") or r.get("fairmarketvalue") or r.get("fmv") or 0
                        )
                        if sale_v == 0 and cost_raw == 0:
                            continue
                        asset_type = str(
                            r.get("assettype") or r.get("holdingperiod") or r.get("asset type") or ""
                        ).strip().lower()
                        sec_class = str(
                            r.get("securityclass") or r.get("assetclass") or r.get("security class") or ""
                        ).strip().lower()
                        tx_date = (
                            r.get("transferdate")
                            or r.get("dateoftransfer")
                            or r.get("selldate")
                            or r.get("transfer date")
                        )

                        is_lt = "long" in asset_type or "ltcg" in asset_type or ("sft-18" in code_up.lower() and "short" not in asset_type)
                        eff_cost = max(cost_raw, fmv_v) if (is_lt and fmv_v > 0) else cost_raw
                        gain = sale_v - eff_cost
                        pre_jul23 = _is_before_jul23_2024(tx_date)

                        if "other" in sec_class or "debt" in sec_class:
                            debt_mf_gains += gain
                        elif is_lt:
                            if pre_jul23:
                                ltcg_pre += gain
                            else:
                                ltcg_post += gain
                        else:
                            if pre_jul23:
                                stcg_pre += gain
                            else:
                                stcg_post += gain
                else:
                    row_amt_sum = 0.0
                    has_amt_key = False
                    if active_l1:
                        amt_keys = (
                            "amtpaid",
                            "amountpaid",
                            "amount paid/credited",
                            "derivedamount",
                            "amount",
                            "interestamount",
                            "dividendamount",
                            "reportedamount",
                        )
                        for r in active_l1:
                            if any(k in r for k in amt_keys):
                                has_amt_key = True
                            row_amt_sum += parse_indian_number(
                                r.get("amtpaid")
                                or r.get("amountpaid")
                                or r.get("amount paid/credited")
                                or r.get("derivedamount")
                                or r.get("amount")
                                or r.get("interestamount")
                                or r.get("dividendamount")
                                or r.get("reportedamount")
                                or 0
                            )
                        if row_amt_sum == 0 and l2_amt > 0 and not has_amt_key:
                            row_amt_sum = l2_amt
                    elif not l1_raw_rows:
                        row_amt_sum = l2_amt

                    if "SFT-015" in code_up or cat_code == "DIV" or "DIVIDEND" in desc_up:
                        sft015_div += row_amt_sum
                    elif "(TD)" in code_up or "TERM DEPOSIT" in desc_up or "FIXED DEPOSIT" in desc_up or "TIME DEPOSIT" in desc_up:
                        sft_td_amt += row_amt_sum
                    elif "SFT-016" in code_up or "(SB)" in code_up or cat_code == "INS" or "SAVINGS" in desc_up:
                        sav_int += row_amt_sum
                    elif "80CCD" in code_up or "NPS" in desc_up:
                        emp_nps_80ccd2 = max(emp_nps_80ccd2, row_amt_sum)

            elif sec_key_low in ("paymentoftaxes", "payment_of_taxes"):
                for r in active_l1:
                    row_blob = " ".join(str(v) for v in r.values() if v is not None).upper()
                    amt = parse_indian_number(
                        r.get("totalamount")
                        or r.get("amount")
                        or r.get("taxpaid")
                        or r.get("total tax")
                        or 0
                    )
                    if "ADVANCE" in row_blob or "(100)" in row_blob or " 100 " in f" {row_blob} ":
                        adv_tax += amt
                    elif "SELF" in row_blob or "(300)" in row_blob or " 300 " in f" {row_blob} ":
                        sat_tax += amt

    salary_amt = max(tds192_sal, ann2_gross_salary)
    fd_int = max(tds194a_fd, sft_td_amt)
    dividends = max(tds194_div, sft015_div)

    mapped: Dict[str, Any] = {"country": "IN", "assessment_year": ay}
    if profile:
        mapped["taxpayer_profile"] = profile

    if salary_amt > 0 or rsu_perquisites_172 > 0:
        sal_dict: Dict[str, Any] = {"gross_salary": salary_amt}
        if rsu_perquisites_172 > 0:
            sal_dict["perquisites"] = rsu_perquisites_172
        if emp_nps_80ccd2 > 0:
            sal_dict["employer_nps_80ccd2"] = emp_nps_80ccd2
            mapped["deductions"] = {"sec_80ccd_2": emp_nps_80ccd2}
        mapped["salary"] = sal_dict
        if salary_amt > 0:
            fields.append({
                "field_key": "salary.gross_salary",
                "label": "Gross Salary (AIS Sec 192 / Annexure II)",
                "value": salary_amt,
                "confidence": 0.99,
                "source_snippet": f"AIS Verified Gross Salary: ₹{salary_amt:,.0f}",
            })
        if rsu_perquisites_172 > 0:
            fields.append({
                "field_key": "salary.perquisites",
                "label": "Perquisites / RSUs u/s 17(2) (AIS Annexure II)",
                "value": rsu_perquisites_172,
                "confidence": 0.98,
                "source_snippet": f"Annexure II Sec 17(2) Perquisites/RSUs: ₹{rsu_perquisites_172:,.0f} (included in Gross Salary)",
            })

    if prof_receipts > 0:
        mapped["business_profession"] = {"sec_44ada_gross_receipts": prof_receipts}
        fields.append({
            "field_key": "business_profession.sec_44ada_gross_receipts",
            "label": "Professional / Technical Receipts (TDS-194J)",
            "value": prof_receipts,
            "confidence": 0.98,
            "source_snippet": f"TDS-194J Receipts: ₹{prof_receipts:,.0f}",
        })

    other_inc: Dict[str, Any] = {}
    if sav_int > 0:
        other_inc["savings_interest"] = sav_int
        fields.append({
            "field_key": "other_income.savings_interest",
            "label": "Savings Bank Interest (SFT-016 SB)",
            "value": sav_int,
            "confidence": 0.99,
            "source_snippet": f"SFT-016(SB) Savings Interest: ₹{sav_int:,.0f}",
        })
    if fd_int > 0:
        other_inc["fd_interest"] = fd_int
        fields.append({
            "field_key": "other_income.fd_interest",
            "label": "Fixed / Term Deposit Interest (TDS-194A / SFT-016 TD)",
            "value": fd_int,
            "confidence": 0.99,
            "source_snippet": f"Deduplicated FD/Term Deposit Interest: ₹{fd_int:,.0f}",
        })
    if dividends > 0:
        other_inc["dividends"] = dividends
        fields.append({
            "field_key": "other_income.dividends",
            "label": "Dividends Received (Deduplicated TDS-194 & SFT-015)",
            "value": dividends,
            "confidence": 0.99,
            "source_snippet": f"Deduplicated Dividends: ₹{dividends:,.0f}",
        })
    if other_taxable_inc > 0:
        other_inc["other_taxable_income"] = other_taxable_inc
        fields.append({
            "field_key": "other_income.other_taxable_income",
            "label": "Investment Fund / Other Taxable Income (TDS-194LBB)",
            "value": other_taxable_inc,
            "confidence": 0.97,
            "source_snippet": f"TDS-194LBB Income: ₹{other_taxable_inc:,.0f}",
        })
    if other_inc:
        mapped["other_income"] = other_inc

    cg_dict: Dict[str, Any] = {}
    for cg_k, cg_val, cg_lbl in [
        ("stcg_111a_pre_jul23", stcg_pre, "AIS Equity/MF STCG (Pre-23 Jul 2024)"),
        ("stcg_111a_post_jul23", stcg_post, "AIS Equity/MF STCG u/s 111A (On/After 23 Jul 2024)"),
        ("ltcg_112a_pre_jul23", ltcg_pre, "AIS Equity/MF LTCG (Pre-23 Jul 2024)"),
        ("ltcg_112a_post_jul23", ltcg_post, "AIS Equity/MF LTCG u/s 112A (On/After 23 Jul 2024)"),
        ("debt_mf_gains", debt_mf_gains, "AIS Debt / Other Security Gains"),
    ]:
        if round(cg_val, 2) != 0:
            cg_dict[cg_k] = round(cg_val, 2)
            fields.append({
                "field_key": f"capital_gains.{cg_k}",
                "label": cg_lbl,
                "value": round(cg_val, 2),
                "confidence": 0.96,
                "source_snippet": f"{cg_lbl}: ₹{cg_val:,.0f}",
            })
    if cg_dict:
        mapped["capital_gains"] = cg_dict

    taxes_paid: Dict[str, Any] = {}
    if tds_sal > 0:
        taxes_paid["tds_salary"] = tds_sal
        fields.append({
            "field_key": "taxes_paid.tds_salary",
            "label": "Salary TDS Deducted (Sec 192)",
            "value": tds_sal,
            "confidence": 0.99,
            "source_snippet": f"TDS-192 Tax Deducted: ₹{tds_sal:,.0f}",
        })
    if tds_other > 0:
        taxes_paid["tds_other"] = tds_other
        fields.append({
            "field_key": "taxes_paid.tds_other",
            "label": "Non-Salary TDS Deducted (194 / 194A / 194J / 194LBB / 195)",
            "value": tds_other,
            "confidence": 0.99,
            "source_snippet": f"Non-Salary TDS: ₹{tds_other:,.0f}",
        })
    if tcs_total > 0:
        taxes_paid["tcs"] = tcs_total
        fields.append({
            "field_key": "taxes_paid.tcs",
            "label": "Tax Collected at Source (TCS u/s 206C)",
            "value": tcs_total,
            "confidence": 0.99,
            "source_snippet": f"TCS Collected: ₹{tcs_total:,.0f}",
        })
    if adv_tax > 0:
        taxes_paid["advance_tax"] = adv_tax
        fields.append({
            "field_key": "taxes_paid.advance_tax",
            "label": "Advance Tax Paid (AIS Part B)",
            "value": adv_tax,
            "confidence": 0.99,
            "source_snippet": f"Advance Tax Challans: ₹{adv_tax:,.0f}",
        })
    if sat_tax > 0:
        taxes_paid["self_assessment_tax"] = sat_tax
        fields.append({
            "field_key": "taxes_paid.self_assessment_tax",
            "label": "Self-Assessment Tax Paid (AIS Part B)",
            "value": sat_tax,
            "confidence": 0.99,
            "source_snippet": f"Self-Assessment Tax: ₹{sat_tax:,.0f}",
        })
    if taxes_paid:
        mapped["taxes_paid"] = taxes_paid

    return fields, mapped, ay


def _parse_ais_json_or_text(
    text: str = "", raw_json: Optional[Dict[str, Any]] = None
) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    # Route real CBDT AIS v15.0.0 schema directly to dedicated structural parser
    if isinstance(raw_json, dict) and raw_json:
        part_b_check = raw_json.get("partB")
        if (isinstance(part_b_check, dict) and isinstance(part_b_check.get("sections"), list)) or (
            isinstance(raw_json.get("partA"), dict) and "columnLabel" in raw_json["partA"]
        ):
            return _parse_cbdt_ais_v15(raw_json)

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
            ay = _fy_to_ay(str(fy_val), ay)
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

        try:
            from tax_engine import parse_itr_or_ais_json  # type: ignore

            eng_parsed = parse_itr_or_ais_json(raw_json)
            if isinstance(eng_parsed, dict):
                sav_int = sav_int or parse_indian_number(eng_parsed.get("savings_interest"))
                fd_int = fd_int or parse_indian_number(eng_parsed.get("fd_interest"))
        except Exception:
            pass
    else:
        # Enhanced unlocked AIS PDF / TIS PDF text parser (handles Indian comma amounts like 3,38,17,047)
        g_sal, _ = _regex_amount(text, [
            r"Salary\s*received\s*\(Section\s*192\)[^\d\n]{0,60}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
            r"(?:TDS-192|Section\s*192\b|Salary)[^\d\n]{0,60}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        ])
        if g_sal:
            salary_amt = g_sal

        s_int, _ = _regex_amount(text, [
            r"SFT-016\s*\(SB\)[^\d\n]{0,60}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
            r"(?:SFT-016|SFT-005|Savings\s*Bank\s*Interest|Interest\s*from\s*savings\s*bank)[^\d\n]{0,60}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        ])
        if s_int:
            sav_int = s_int

        f_int, _ = _regex_amount(text, [
            r"(?:Interest\s*(?:other\s*than\s*securities|from\s*deposit)\s*\(Section\s*194A\)|SFT-016\s*\(TD\)|TDS-194A|Section\s*194A|FD\s*Interest|Term\s*Deposit\s*Interest)[^\d\n]{0,65}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        ])
        if f_int:
            fd_int = f_int

        div_amt, _ = _regex_amount(text, [
            r"(?:Dividend\s*received\s*\(Section\s*194\)|SFT-015|TDS-194\b|Section\s*194\b|Dividend)[^\d\n]{0,60}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        ])
        if div_amt:
            dividends = div_amt

    mapped: Dict[str, Any] = {"country": "IN", "assessment_year": ay}
    if pan:
        mapped["taxpayer_profile"] = {"pan": pan}
        fields.append({"field_key": "taxpayer_profile.pan", "label": "PAN", "value": pan, "confidence": 0.99, "source_snippet": f"PAN: {pan}"})
    if salary_amt > 0:
        sal_dict = {"gross_salary": salary_amt}
        if emp_nps_80ccd2 > 0:
            sal_dict["employer_nps_80ccd2"] = emp_nps_80ccd2
            mapped["deductions"] = {"sec_80ccd_2": emp_nps_80ccd2}
            fields.append({"field_key": "deductions.sec_80ccd_2", "label": "Employer NPS u/s 80CCD(2) in AIS", "value": emp_nps_80ccd2, "confidence": 0.98, "source_snippet": f"NPS 80CCD(2): ₹{emp_nps_80ccd2:,.0f}"})
        mapped["salary"] = sal_dict
        fields.append({"field_key": "salary.gross_salary", "label": "AIS Salary (TDS-192)", "value": salary_amt, "confidence": 0.98, "source_snippet": f"TDS-192 Salary Credited: ₹{salary_amt:,.0f}"})
    if prof_receipts > 0:
        mapped["business_profession"] = {"sec_44ada_gross_receipts": prof_receipts}
        fields.append({"field_key": "business_profession.sec_44ada_gross_receipts", "label": "Professional Receipts (TDS-194J)", "value": prof_receipts, "confidence": 0.97, "source_snippet": f"TDS-194J Receipts: ₹{prof_receipts:,.0f}"})

    other_inc_legacy: Dict[str, Any] = {}
    if sav_int > 0:
        other_inc_legacy["savings_interest"] = sav_int
        fields.append({"field_key": "other_income.savings_interest", "label": "Savings Bank Interest", "value": sav_int, "confidence": 0.98, "source_snippet": f"Savings Interest: ₹{sav_int:,.0f}"})
    if fd_int > 0:
        other_inc_legacy["fd_interest"] = fd_int
        fields.append({"field_key": "other_income.fd_interest", "label": "Fixed Deposit Interest (194A)", "value": fd_int, "confidence": 0.99, "source_snippet": f"FD Interest: ₹{fd_int:,.0f}"})
    if dividends > 0:
        other_inc_legacy["dividends"] = dividends
        fields.append({"field_key": "other_income.dividends", "label": "Dividends Reported in AIS", "value": dividends, "confidence": 0.97, "source_snippet": f"Dividends: ₹{dividends:,.0f}"})
    if other_inc_legacy:
        mapped["other_income"] = other_inc_legacy

    if stcg > 0 or ltcg > 0:
        mapped["capital_gains"] = {"stcg_111a_post_jul23": stcg, "ltcg_112a_post_jul23": ltcg}
        if stcg > 0:
            fields.append({"field_key": "capital_gains.stcg_111a_post_jul23", "label": "AIS Short-Term Capital Gains", "value": stcg, "confidence": 0.92, "source_snippet": f"SFT STCG: ₹{stcg:,.0f}"})
        if ltcg > 0:
            fields.append({"field_key": "capital_gains.ltcg_112a_post_jul23", "label": "AIS Long-Term Capital Gains", "value": ltcg, "confidence": 0.92, "source_snippet": f"SFT LTCG: ₹{ltcg:,.0f}"})

    taxes_paid_legacy: Dict[str, Any] = {}
    if tds_sal > 0:
        taxes_paid_legacy["tds_salary"] = tds_sal
        fields.append({"field_key": "taxes_paid.tds_salary", "label": "Salary TDS in AIS", "value": tds_sal, "confidence": 0.99, "source_snippet": f"Salary TDS: ₹{tds_sal:,.0f}"})
    if tds_other > 0:
        taxes_paid_legacy["tds_other"] = tds_other
        fields.append({"field_key": "taxes_paid.tds_other", "label": "Non-Salary TDS (194A/194J/194)", "value": tds_other, "confidence": 0.99, "source_snippet": f"Other TDS: ₹{tds_other:,.0f}"})
    if taxes_paid_legacy:
        mapped["taxes_paid"] = taxes_paid_legacy

    return fields, mapped, ay


def _parse_form26as_text(text: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    ay = _extract_ay(text, "2026-27")
    fields: List[Dict[str, Any]] = []
    pan = _extract_pan(text)

    sal_gross = 0.0
    sal_tds = 0.0
    prof_gross = 0.0
    fd_gross = 0.0
    div_gross = 0.0
    other_tds = 0.0
    tcs_total = 0.0
    delimited_adv_tax = 0.0
    delimited_sat_tax = 0.0
    parsed_delimited_rows = 0

    known_tds_secs = {
        "192", "192A", "192B", "194", "194A", "194B", "194BB", "194C",
        "194D", "194DA", "194H", "194I", "194IA", "194IB", "194J",
        "194JA", "194JB", "194K", "194LA", "194LBB", "194N", "194O",
        "194Q", "194R", "194S", "195", "206C", "206CA", "206CCA", "206CQ",
    }

    # 1) Support TRACES `.txt` (`^`, `\t`, or `|` delimited exports for > 1,500 entries)
    for raw_line in text.splitlines():
        line_s = raw_line.strip()
        if not line_s:
            continue
        delim = "^" if "^" in line_s else ("\t" if "\t" in line_s else ("|" if line_s.count("|") >= 3 else None))
        if not delim:
            continue
        cells = [c.strip() for c in line_s.split(delim)]
        upper_line = line_s.upper()

        # Check Challan / Part C rows (`100` Advance Tax, `300` Self-Assessment Tax)
        if any(c in ("100", "300") or "ADVANCE TAX" in c.upper() or "SELF ASSESSMENT" in c.upper() for c in cells):
            num_cells = [
                parse_indian_number(c)
                for c in cells
                if re.fullmatch(r"[\d,]+(?:\.\d{1,2})", c) or (re.fullmatch(r"\d{4,}", c) and c not in ("100", "300"))
            ]
            if num_cells:
                challan_amt = num_cells[-1]
                if "100" in cells or "ADVANCE" in upper_line:
                    delimited_adv_tax += challan_amt
                    parsed_delimited_rows += 1
                elif "300" in cells or "SELF" in upper_line:
                    delimited_sat_tax += challan_amt
                    parsed_delimited_rows += 1
            continue

        sec_idx = -1
        sec_code = ""
        for idx, c in enumerate(cells):
            norm_sec = re.sub(r"(?i)^(?:TDS[\-\s]*|TCS[\-\s]*|SEC(?:TION)?[\.\s]*)", "", c).strip().upper()
            if norm_sec in known_tds_secs:
                sec_idx = idx
                sec_code = norm_sec
                break

        if sec_idx >= 0:
            tail_nums: List[float] = []
            for c in cells[sec_idx + 1 :]:
                if not c or re.search(r"[A-Za-z]", c) or re.fullmatch(r"\d{2}[\-/]\d{2}[\-/]\d{4}", c):
                    continue
                if re.fullmatch(r"-?(?:\d+|\d{1,3}(?:,\d{2,3})+)(?:\.\d+)?", c):
                    tail_nums.append(parse_indian_number(c))
            if len(tail_nums) >= 2:
                gross_val = tail_nums[0]
                tds_val = tail_nums[-1]
                parsed_delimited_rows += 1
                if sec_code.startswith("206C"):
                    tcs_total += tds_val
                elif sec_code.startswith("192"):
                    sal_gross += gross_val
                    sal_tds += tds_val
                elif sec_code.startswith("194J"):
                    prof_gross += gross_val
                    other_tds += tds_val
                elif sec_code == "194A":
                    fd_gross += gross_val
                    other_tds += tds_val
                elif sec_code in ("194", "194K"):
                    div_gross += gross_val
                    other_tds += tds_val
                else:
                    other_tds += tds_val

    # 2) Human-readable HTML / PDF table rows fallback
    if parsed_delimited_rows == 0:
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

    adv_tax_rx, adv_snip = _regex_amount(text, [
        r"Advance\s*Tax[^\d\n]{0,40}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
    ])
    adv_tax = delimited_adv_tax if delimited_adv_tax > 0 else adv_tax_rx

    mapped: Dict[str, Any] = {"country": "IN", "assessment_year": ay}
    if pan:
        mapped["taxpayer_profile"] = {"pan": pan}
        fields.append({"field_key": "taxpayer_profile.pan", "label": "PAN", "value": pan, "confidence": 0.99, "source_snippet": f"PAN: {pan}"})
    if sal_gross > 0:
        mapped["salary"] = {"gross_salary": sal_gross}
        fields.append({"field_key": "salary.gross_salary", "label": "Salary Credited (Sec 192)", "value": sal_gross, "confidence": 0.98, "source_snippet": f"Sec 192 Gross Paid: ₹{sal_gross:,.0f}"})
    if prof_gross > 0:
        mapped["business_profession"] = {"sec_44ada_gross_receipts": prof_gross}
        fields.append({"field_key": "business_profession.sec_44ada_gross_receipts", "label": "Freelance/Professional Receipts (Sec 194J)", "value": prof_gross, "confidence": 0.98, "source_snippet": f"Sec 194J Gross Paid: ₹{prof_gross:,.0f}"})

    other_26as: Dict[str, Any] = {}
    if fd_gross > 0:
        other_26as["fd_interest"] = fd_gross
        fields.append({"field_key": "other_income.fd_interest", "label": "Interest Credited (Sec 194A)", "value": fd_gross, "confidence": 0.98, "source_snippet": f"Sec 194A Credited: ₹{fd_gross:,.0f}"})
    if div_gross > 0:
        other_26as["dividends"] = div_gross
        fields.append({"field_key": "other_income.dividends", "label": "Dividends Credited (Sec 194)", "value": div_gross, "confidence": 0.98, "source_snippet": f"Sec 194 Dividends: ₹{div_gross:,.0f}"})
    if other_26as:
        mapped["other_income"] = other_26as

    taxes_paid: Dict[str, Any] = {}
    if sal_tds > 0:
        taxes_paid["tds_salary"] = sal_tds
        fields.append({"field_key": "taxes_paid.tds_salary", "label": "Salary TDS (Form 26AS)", "value": sal_tds, "confidence": 0.99, "source_snippet": f"Sec 192 TDS: ₹{sal_tds:,.0f}"})
    if other_tds > 0:
        taxes_paid["tds_other"] = other_tds
        fields.append({"field_key": "taxes_paid.tds_other", "label": "Non-Salary TDS (Form 26AS)", "value": other_tds, "confidence": 0.99, "source_snippet": snip or f"Non-Salary TDS: ₹{other_tds:,.0f}"})
    if tcs_total > 0:
        taxes_paid["tcs"] = tcs_total
        fields.append({"field_key": "taxes_paid.tcs", "label": "TCS Credited (Form 26AS)", "value": tcs_total, "confidence": 0.99, "source_snippet": f"Sec 206C TCS: ₹{tcs_total:,.0f}"})
    if adv_tax:
        taxes_paid["advance_tax"] = adv_tax
        fields.append({"field_key": "taxes_paid.advance_tax", "label": "Advance Tax Challans (Form 26AS)", "value": adv_tax, "confidence": 0.98, "source_snippet": adv_snip or f"Advance Tax: ₹{adv_tax:,.0f}"})
    if delimited_sat_tax > 0:
        taxes_paid["self_assessment_tax"] = delimited_sat_tax
        fields.append({"field_key": "taxes_paid.self_assessment_tax", "label": "Self-Assessment Tax (Form 26AS)", "value": delimited_sat_tax, "confidence": 0.98, "source_snippet": f"Self-Assessment Tax: ₹{delimited_sat_tax:,.0f}"})
    if taxes_paid:
        mapped["taxes_paid"] = taxes_paid

    return fields, mapped, ay


def _first_nonzero(candidates: List[Any]) -> float:
    for val in candidates:
        if val is not None:
            num = parse_indian_number(val)
            if num != 0:
                return num
    return 0.0


def _parse_itr_json(raw_json: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, Any], str]:
    """Parse official Income Tax Portal ITR-1, ITR-2, ITR-3, and ITR-4 JSON (`<15-digit-ack>.json`)."""
    fields: List[Dict[str, Any]] = []
    root = raw_json.get("ITR", raw_json)
    form_key = next((k for k in ("ITR1", "ITR2", "ITR3", "ITR4") if k in root), None)
    body = root.get(form_key, root) if form_key else root

    form_meta = (
        (body.get(f"Form_{form_key}") if form_key else None)
        or body.get("Form_ITR1")
        or body.get("Form_ITR2")
        or body.get("Form_ITR3")
        or body.get("Form_ITR4")
        or body.get("Form_ITR")
        or {}
    )
    raw_form_name = str(form_meta.get("FormName") or "").strip().upper()
    if form_key:
        itr_name = form_key.replace("ITR", "ITR-")
    elif raw_form_name in ("ITR1", "ITR2", "ITR3", "ITR4"):
        itr_name = raw_form_name.replace("ITR", "ITR-")
    elif raw_form_name.startswith("ITR-"):
        itr_name = raw_form_name
    elif "PartA_GEN1" in body or "PartB-TI" in body or "PartB_TI" in body:
        itr_name = "ITR-2"
    else:
        itr_name = str(body.get("itr_form", "ITR-1"))

    part_a_gen1 = body.get("PartA_GEN1") if isinstance(body.get("PartA_GEN1"), dict) else {}
    personal = body.get("PersonalInfo") or part_a_gen1.get("PersonalInfo") or {}
    filing_status = body.get("FilingStatus") or part_a_gen1.get("FilingStatus") or {}

    ay_raw = str(
        form_meta.get("AssessmentYearDisplay")
        or form_meta.get("AssessmentYear")
        or filing_status.get("AssessmentYear")
        or body.get("assessment_year")
        or "2025-26"
    ).strip()
    if re.fullmatch(r"20\d{2}", ay_raw):
        yr = int(ay_raw)
        ay = f"{yr}-{str(yr + 1)[2:]}"
    elif re.fullmatch(r"20\d{4}", ay_raw):
        ay = f"{ay_raw[:4]}-{ay_raw[4:]}"
    else:
        ay = _extract_ay(f"Assessment Year: {ay_raw}", "2025-26")

    pan = str(personal.get("PAN") or body.get("pan") or "ABCDE1234F").strip().upper()
    assessee_name_obj = personal.get("AssesseeName") if isinstance(personal.get("AssesseeName"), dict) else {}
    full_name = " ".join(
        str(assessee_name_obj.get(k) or "").strip()
        for k in ("FirstName", "MiddleName", "SurNameOrOrgName")
        if assessee_name_obj.get(k)
    ).strip()

    opt_out_raw = (
        filing_status.get("OptOutNewTaxRegime")
        if filing_status.get("OptOutNewTaxRegime") is not None
        else (
            filing_status.get("OptOutNewTaxRegime_115BAC")
            if filing_status.get("OptOutNewTaxRegime_115BAC") is not None
            else filing_status.get("OptOutNewTaxRegimeUs115BAC")
        )
    )
    new_reg_raw = filing_status.get("NewTaxRegime") or filing_status.get("OptNewTaxRegime")
    if opt_out_raw is not None:
        opt_out = str(opt_out_raw).strip().upper()
        regime = "old" if opt_out in ("Y", "YES", "OLD", "1", "TRUE") else "new"
    elif new_reg_raw is not None:
        nr_s = str(new_reg_raw).strip().upper()
        regime = "new" if nr_s in ("Y", "YES", "NEW", "1", "TRUE") else "old"
        opt_out = "N" if regime == "new" else "Y"
    else:
        opt_out = "N"
        regime = "new"

    inc_ded = (
        body.get("ITR1_IncomeDeductions")
        or body.get("PartB-TI")
        or body.get("PartB_TI")
        or body.get("ITR4_IncomeDeductions")
        or body.get("IncomeDeductions")
        or body.get("income_deductions")
        or {}
    )
    sched_s = body.get("ScheduleS") if isinstance(body.get("ScheduleS"), dict) else {}
    sched_os = body.get("ScheduleOS") if isinstance(body.get("ScheduleOS"), dict) else {}
    sched_cg = (
        body.get("ScheduleCGFor23")
        if isinstance(body.get("ScheduleCGFor23"), dict)
        else (body.get("ScheduleCG") if isinstance(body.get("ScheduleCG"), dict) else {})
    )
    sched_via = body.get("ScheduleVIA") if isinstance(body.get("ScheduleVIA"), dict) else {}

    gross_sal = _first_nonzero([
        inc_ded.get("GrossSalary"),
        sched_s.get("TotalGrossSalary"),
        sched_s.get("TotIncUnderHeadSalaries"),
        inc_ded.get("Salaries"),
        inc_ded.get("IncomeFromSal"),
    ])

    inc_from_os = inc_ded.get("IncFromOS") if isinstance(inc_ded.get("IncFromOS"), dict) else {}
    oth_src = _first_nonzero([
        inc_ded.get("IncomeOthSrc"),
        inc_from_os.get("TotOthSrcNoRaceHorse"),
        inc_from_os.get("IncOfOthSrc"),
        sched_os.get("TotOthSrcNoRaceHorse"),
        sched_os.get("IncChargeable"),
    ])

    cg_in_ti = inc_ded.get("CapGain") if isinstance(inc_ded.get("CapGain"), dict) else {}
    cap_gains = _first_nonzero([
        inc_ded.get("TotalCapGains"),
        cg_in_ti.get("TotalCapGains"),
        sched_cg.get("TotScheduleCGFor23"),
        sched_cg.get("TotScheduleCG"),
        sched_cg.get("SumOfCGIncm"),
    ])

    via_sources: List[Dict[str, Any]] = [
        d
        for d in (
            inc_ded.get("DeductUndChapVIA"),
            inc_ded.get("UsrDeductUndChapVIA"),
            sched_via.get("DeductUndChapVIA"),
            sched_via.get("UsrDeductUndChapVIA"),
        )
        if isinstance(d, dict)
    ]

    def _via_pick(*keys: str) -> float:
        for src in via_sources:
            for k in keys:
                if src.get(k) is not None:
                    v = parse_indian_number(src.get(k))
                    if v > 0:
                        return v
        return 0.0

    sec80c = _via_pick("Section80C")
    sec80d = _via_pick("Section80D")
    sec80ccd1b = _via_pick("Section80CCD1B", "Section80CCD_1B")
    sec80ccd2 = _via_pick("Section80CCDEmployer", "Section80CCD2", "Section80CCD_2")
    sec80tta = _via_pick("Section80TTA", "Section80TTB")
    sec80e = _via_pick("Section80E")

    tax_comp_outer = (
        body.get("ITR1_TaxComputation")
        or body.get("ITR4_TaxComputation")
        or body.get("PartB_TTI")
        or body.get("PartB-TTI")
        or body.get("TaxComputation")
        or {}
    )
    comp_liab = (
        tax_comp_outer.get("ComputationOfTaxLiability")
        if isinstance(tax_comp_outer.get("ComputationOfTaxLiability"), dict)
        else tax_comp_outer
    )
    tax_on_ti_obj = (
        comp_liab.get("TaxPayableOnTI")
        if isinstance(comp_liab.get("TaxPayableOnTI"), dict)
        else {}
    )
    tax_liab = _first_nonzero([
        comp_liab.get("GrossTaxLiabilityRounded"),
        comp_liab.get("AggregateTaxInterestLiability"),
        comp_liab.get("NetTaxLiability"),
        comp_liab.get("GrossTaxLiability"),
        tax_on_ti_obj.get("TaxPayableOnTotInc"),
        comp_liab.get("TotalTaxPayable"),
    ])

    tp_container = (
        body.get("TaxPaid")
        if isinstance(body.get("TaxPaid"), dict)
        else (tax_comp_outer.get("TaxPaid") if isinstance(tax_comp_outer.get("TaxPaid"), dict) else {})
    )
    taxes_paid_obj = (
        tp_container.get("TaxesPaid")
        if isinstance(tp_container.get("TaxesPaid"), dict)
        else tp_container
    )
    tds_only = parse_indian_number(taxes_paid_obj.get("TDS") or 0)
    tcs_only = parse_indian_number(taxes_paid_obj.get("TCS") or 0)
    adv_only = parse_indian_number(taxes_paid_obj.get("AdvanceTax") or 0)
    sat_only = parse_indian_number(taxes_paid_obj.get("SelfAssessmentTax") or 0)
    component_tax_paid = tds_only + tcs_only + adv_only + sat_only
    tot_taxes_paid = parse_indian_number(taxes_paid_obj.get("TotalTaxesPaid") or 0) or component_tax_paid

    ref_container = (
        body.get("Refund")
        if isinstance(body.get("Refund"), dict)
        else (tax_comp_outer.get("Refund") if isinstance(tax_comp_outer.get("Refund"), dict) else {})
    )
    refund_claimed = parse_indian_number(
        ref_container.get("RefundDue") or ref_container.get("RefundClaimed") or 0
    )

    fields.extend([
        {"field_key": "itr_form", "label": "Filed ITR Form", "value": itr_name, "confidence": 1.0, "source_snippet": f"Form: {itr_name}"},
        {"field_key": "regime_chosen", "label": "Regime Selected in Return", "value": regime, "confidence": 1.0, "source_snippet": f"OptOutNewTaxRegime: {opt_out} -> {regime.upper()}"},
        {"field_key": "salary.gross_salary", "label": "Reported Gross Salary", "value": gross_sal, "confidence": 1.0, "source_snippet": f"GrossSalary: ₹{gross_sal:,.0f}"},
        {"field_key": "other_income.savings_interest", "label": "Reported Other Sources Income", "value": oth_src, "confidence": 1.0, "source_snippet": f"OtherSources: ₹{oth_src:,.0f}"},
    ])
    if cap_gains > 0:
        fields.append({
            "field_key": "reported_capital_gains",
            "label": "Reported Capital Gains (Schedule CG / PartB-TI)",
            "value": cap_gains,
            "confidence": 1.0,
            "source_snippet": f"TotalCapGains: ₹{cap_gains:,.0f}",
        })
    fields.extend([
        {"field_key": "deductions.sec_80c", "label": "Claimed Section 80C", "value": sec80c, "confidence": 1.0, "source_snippet": f"Section80C: ₹{sec80c:,.0f}"},
        {"field_key": "deductions.sec_80d_self", "label": "Claimed Section 80D", "value": sec80d, "confidence": 1.0, "source_snippet": f"Section80D: ₹{sec80d:,.0f}"},
        {"field_key": "taxes_paid.tds_salary", "label": "Total Taxes / TDS Claimed", "value": tot_taxes_paid, "confidence": 1.0, "source_snippet": f"TotalTaxesPaid: ₹{tot_taxes_paid:,.0f}"},
        {"field_key": "tax_liability_filed", "label": "Gross Tax Liability Filed", "value": tax_liab, "confidence": 1.0, "source_snippet": f"GrossTaxLiability: ₹{tax_liab:,.0f}"},
    ])
    if refund_claimed > 0:
        fields.append({
            "field_key": "refund_claimed",
            "label": "Refund Claimed in Filed ITR",
            "value": refund_claimed,
            "confidence": 1.0,
            "source_snippet": f"RefundDue: ₹{refund_claimed:,.0f}",
        })

    prof_out: Dict[str, Any] = {"pan": pan}
    if full_name:
        prof_out["name"] = full_name

    mapped: Dict[str, Any] = {
        "country": "IN",
        "assessment_year": ay,
        "chosen_regime": regime,
        "taxpayer_profile": prof_out,
        "salary": {"gross_salary": gross_sal, "employer_nps_80ccd2": sec80ccd2},
        "other_income": {"savings_interest": oth_src},
        "deductions": {
            "sec_80c": sec80c,
            "sec_80d_self": sec80d,
            "sec_80ccd_1b": sec80ccd1b,
            "sec_80ccd_2": sec80ccd2,
            "sec_80tta_ttb": sec80tta,
            "sec_80e": sec80e,
        },
        "taxes_paid": {
            "tds_salary": tds_only or tot_taxes_paid,
            "tcs": tcs_only,
            "advance_tax": adv_only,
            "self_assessment_tax": sat_only,
        },
        "filed_itr": {
            "itr_form": itr_name,
            "regime_chosen": regime,
            "reported_gross_salary": gross_sal,
            "reported_other_income": oth_src,
            "reported_capital_gains": cap_gains,
            "claimed_deductions": {
                "sec_80c": sec80c,
                "sec_80d_self": sec80d,
                "sec_80d": sec80d,
                "sec_80ccd_1b": sec80ccd1b,
                "sec_80ccd_2": sec80ccd2,
                "sec_80tta_ttb": sec80tta,
                "sec_80tta": sec80tta,
                "sec_80e": sec80e,
            },
            "tax_paid_claimed": tot_taxes_paid,
            "tds_claimed": tds_only or tot_taxes_paid,
            "self_assessment_tax_paid": sat_only,
            "tax_liability_filed": tax_liab,
            "refund_claimed": refund_claimed,
        },
    }
    if cap_gains > 0:
        mapped["capital_gains"] = {"ltcg_112a_post_jul23": cap_gains}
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
                    norm["section"] + " " + (norm.get("asset_type") or norm.get("category") or norm.get("symbol") or "")
                ).upper() if norm.get("section") else (norm.get("asset_type") or norm.get("category") or norm.get("symbol") or "").upper()
                term = (norm.get("holding_period") or norm.get("term") or asset).upper()
                sell_date = norm.get("sell_date") or norm.get("transfer_date") or "2025-12-01"
                is_pre_jul23 = _is_before_jul23_2024(sell_date)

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
    pan_hint: Optional[str] = None,
) -> Dict[str, Any]:
    """Unified deterministic + encrypted CBDT AIS + optional Gemini multimodal tax document scanner."""
    warnings: List[str] = []
    parser_used = "deterministic_text"
    text = raw_text or ""
    fname_lower = (filename or "").lower()
    mime = (content_type or "").lower()
    is_encrypted = False

    if file_bytes is not None:
        if fname_lower.endswith(".pdf") or "pdf" in mime or file_bytes[:4] == b"%PDF":
            parser_used = "deterministic_pdf"
            pdf_text, pdf_warns, pdf_enc, pdf_locked = _extract_pdf_text_ex(
                file_bytes, password=password, pan_hint=pan_hint
            )
            text = pdf_text
            is_encrypted = pdf_enc
            warnings.extend(pdf_warns)
            if pdf_locked:
                locked_type = detect_document_type(text="", filename=filename, hint=doc_type_hint)
                return {
                    "detected_doc_type": locked_type,
                    "doc_type_label": DOC_TYPE_LABELS.get(locked_type, "Tax Document"),
                    "parser_used": "deterministic_pdf_locked",
                    "ai_enhanced": False,
                    "is_encrypted": True,
                    "requires_password": True,
                    "overall_confidence": 0.0,
                    "assessment_year": "2026-27",
                    "extracted_fields": [],
                    "mapped_tax_payload": {"country": "IN", "assessment_year": "2026-27"},
                    "warnings": warnings,
                }
        elif fname_lower.endswith((".png", ".jpg", ".jpeg", ".webp")) or mime.startswith("image/"):
            parser_used = "multimodal_image"
            if not mime:
                mime = "image/png" if fname_lower.endswith(".png") else "image/jpeg"
        else:
            decoded_str = file_bytes.decode("utf-8", errors="replace")
            if is_encrypted_cbdt_ais_payload(decoded_str):
                is_encrypted = True
                decrypted_obj, err_warn = decrypt_cbdt_ais_json(
                    decoded_str, password=password, pan_hint=pan_hint
                )
                if decrypted_obj is None:
                    return {
                        "detected_doc_type": "ais",
                        "doc_type_label": DOC_TYPE_LABELS["ais"],
                        "parser_used": "cbdt_ais_aes256_locked",
                        "ai_enhanced": False,
                        "is_encrypted": True,
                        "requires_password": True,
                        "overall_confidence": 0.0,
                        "assessment_year": "2026-27",
                        "extracted_fields": [],
                        "mapped_tax_payload": {"country": "IN", "assessment_year": "2026-27"},
                        "warnings": [err_warn],
                    }
                raw_json = decrypted_obj
                parser_used = "deterministic_cbdt_ais_aes256"
            elif fname_lower.endswith(".json") or "json" in mime:
                parser_used = "deterministic_json"
                try:
                    decoded = json.loads(decoded_str.lstrip("\ufeff"))
                    if isinstance(decoded, dict):
                        raw_json = decoded
                    else:
                        text = json.dumps(decoded)
                except Exception as exc:
                    warnings.append(f"Invalid JSON syntax ({exc}); falling back to text parser.")
                    text = decoded_str
            elif fname_lower.endswith(".csv") or "csv" in mime:
                parser_used = "deterministic_csv"
                text = decoded_str
            else:
                parser_used = "deterministic_text"
                text = decoded_str
    elif raw_json is not None:
        parser_used = "deterministic_json"
    elif is_encrypted_cbdt_ais_payload(text):
        is_encrypted = True
        decrypted_obj, err_warn = decrypt_cbdt_ais_json(
            text, password=password, pan_hint=pan_hint
        )
        if decrypted_obj is None:
            return {
                "detected_doc_type": "ais",
                "doc_type_label": DOC_TYPE_LABELS["ais"],
                "parser_used": "cbdt_ais_aes256_locked",
                "ai_enhanced": False,
                "is_encrypted": True,
                "requires_password": True,
                "overall_confidence": 0.0,
                "assessment_year": "2026-27",
                "extracted_fields": [],
                "mapped_tax_payload": {"country": "IN", "assessment_year": "2026-27"},
                "warnings": [err_warn],
            }
        raw_json = decrypted_obj
        parser_used = "deterministic_cbdt_ais_aes256"
    elif text.lstrip("\ufeff").strip().startswith("{"):
        try:
            maybe_json = json.loads(text.lstrip("\ufeff"))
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
        "is_encrypted": is_encrypted,
        "requires_password": False,
        "overall_confidence": overall_conf,
        "assessment_year": ay,
        "extracted_fields": fields,
        "mapped_tax_payload": mapped,
        "warnings": warnings,
    }
