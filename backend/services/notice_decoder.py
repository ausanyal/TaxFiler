"""Plain-English Multi-Country Tax Notice Decoder (India ITD, Australia ATO, US IRS)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from backend.services.data_loader import load_notice_profiles
from backend.services.document_scanner import parse_indian_number


NOTICE_PROFILES: Dict[str, Dict[str, Any]] = {
    "143(1)": {
        "notice_title": "Intimation u/s 143(1) — Automated CPC Return Processing Summary",
        "default_severity": "medium",
        "urgency_deadline": "30 days from receipt (if Demand Payable or 143(1)(a) Proposed Adjustment is raised; NO action needed if Nil demand / Refund issued)",
        "plain_english_why": (
            "Every filed ITR goes through CPC Bengaluru's automated computer check u/s 143(1). "
            "It compares your return column ('As Provided by Taxpayer') side-by-side against AIS, Form 26AS, and arithmetic rules ('As Computed u/s 143(1)')."
        ),
        "what_to_check": [
            "Compare the two columns on Page 2: 'As Provided by Taxpayer' vs 'As Computed u/s 143(1)'.",
            "Check Schedule TDS/TCS: Did CPC disallow TDS credit because an employer/bank delayed filing their TDS return?",
            "Check Other Sources / 194A: Did CPC add unreported FD/Savings interest or Dividend visible in AIS?",
            "Check Regime Flag: Did CPC compute under New Regime because Form 10-IEA wasn't filed on time (for business income)?",
        ],
        "portal_response_steps": [
            {"step": 1, "action": "Verify DIN & Open Worklist on Portal", "detail": "Log in to eportal.incometax.gov.in -> Pending Actions -> Worklist / e-Proceedings."},
            {"step": 2, "action": "If CPC Calculation is Correct (True Omission)", "detail": "Choose 'Agree with Demand' and pay via e-Pay Tax -> Minor Head 400 (Tax on Regular Assessment), or let CPC adjust against refund."},
            {"step": 3, "action": "If CPC Disallowed Valid TDS or Made a Record Error", "detail": "Do NOT pay blindly! File 'Rectification u/s 154' -> 'Tax Credit Mismatch Correction' once TDS reflects in Form 26AS."},
            {"step": 4, "action": "If You Missed Deductions or Picked the Wrong Regime", "detail": "File a Revised Return u/s 139(5) before December 31 of the Assessment Year."},
        ],
    },
    "139(9)": {
        "notice_title": "Defective Return Notice u/s 139(9)",
        "default_severity": "high",
        "urgency_deadline": "15 days from date of notice (extendable upon online request — ignoring invalidates your ITR as never filed!)",
        "plain_english_why": (
            "Your return has a structural defect or missing schedule — most commonly: claiming TDS credit in 26AS without declaring the corresponding gross income, "
            "filing ITR-1 despite having Capital Gains/Crypto in AIS, or missing mandatory Balance Sheet/P&L fields."
        ),
        "what_to_check": [
            "Read the exact 'Error Code' & Defect Description inside e-Proceedings.",
            "Check if client/bank deducted TDS (e.g. u/s 194J or 194A) in Form 26AS while you declared ₹0 under that income head.",
            "Check if AIS shows equity/mutual fund sales requiring ITR-2 instead of ITR-1.",
        ],
        "portal_response_steps": [
            {"step": 1, "action": "Open Defective Notice in e-Proceedings", "detail": "Log in to eportal.incometax.gov.in -> Pending Actions -> e-Proceedings -> View Notice u/s 139(9)."},
            {"step": 2, "action": "Generate Corrected ITR JSON in TaxFiler", "detail": "Select the right ITR form (e.g. ITR-2/ITR-4) and include the missing AIS/26AS income."},
            {"step": 3, "action": "Submit Response u/s 139(9) (NOT a fresh 139(1) return!)", "detail": "Click 'Submit Response' -> 'Agree' -> Upload the corrected JSON directly against the 139(9) notice reference and e-Verify."},
        ],
    },
    "133(6)": {
        "notice_title": "Inquiry / Verification Notice u/s 133(6) — High-Value Transaction or AIS Mismatch",
        "default_severity": "high",
        "urgency_deadline": "Within the exact due date printed on the notice (typically 7 to 15 days)",
        "plain_english_why": (
            "The Verification Unit or Assessing Officer spotted high-value SFT transactions (property purchase/sale, credit card spend, mutual fund/stock trades, foreign remittance) "
            "that don't match your filed income — or no ITR was filed for that year."
        ),
        "what_to_check": [
            "Authenticate the Document Identification Number (DIN) on eportal.incometax.gov.in -> 'Authenticate Notice/Order Issued by ITD' (any notice without a valid DIN is legally invalid!).",
            "Reconcile the exact SFT transaction listed in the Compliance Portal / AIS.",
            "Gather supporting bank statements, contract notes, or property deeds.",
        ],
        "portal_response_steps": [
            {"step": 1, "action": "Authenticate DIN & Review Annexure", "detail": "Check eportal.incometax.gov.in -> Pending Actions -> e-Proceedings / Compliance Portal."},
            {"step": 2, "action": "Upload Point-by-Point Explanation & Proofs", "detail": "Submit a concise PDF reconciliation with bank/broker statements explaining source of funds or tax already offered."},
            {"step": 3, "action": "File Revised / Updated Return (ITR-U u/s 139(8A)) if Income Was Omitted", "detail": "If taxable income was genuinely missed, compute exact tax in TaxFiler, file 139(5) or 139(8A), and attach the acknowledgement."},
        ],
    },
    "148": {
        "notice_title": "Reassessment Notice u/s 148 / Show-Cause u/s 148A — Income Escaping Assessment",
        "default_severity": "high",
        "urgency_deadline": "Strict statutory deadline on notice (typically 7–30 days for 148A(b) reply; 30–90 days to file return u/s 148)",
        "plain_english_why": (
            "The department has specific flagged information (Risk Management Strategy / Insight Portal) suggesting taxable income escaped assessment in a prior year."
        ),
        "what_to_check": [
            "Check whether this is a preliminary Show-Cause Notice u/s 148A(b) (giving you a right to object BEFORE reassessment opens) or a final Notice u/s 148.",
            "Verify statutory limitation time-bars and mandatory Specified Authority sanction u/s 151.",
            "Verify DIN presence on the face of the notice.",
        ],
        "portal_response_steps": [
            {"step": 1, "action": "Download Complete 'Information Relied Upon' Packet", "detail": "eportal.incometax.gov.in -> Pending Actions -> e-Proceedings -> For Your Action."},
            {"step": 2, "action": "For 148A(b): File Detailed Factual + Legal Reply", "detail": "Demonstrate with AIS/26AS/ITR proof if the income was already declared or exempt so proceedings are dropped u/s 148A(d)."},
            {"step": 3, "action": "For 148: File Return in Response to Sec 148 & Consult a CA", "detail": "File the return under the '148' filing section on the portal and request reasons/orders if needed."},
        ],
    },
    "245": {
        "notice_title": "Intimation u/s 245 — Proposed Adjustment of Current Refund Against Past Tax Demand",
        "default_severity": "medium",
        "urgency_deadline": "21 to 30 days from receipt (if no reply is filed, CPC automatically deducts the old demand from your current year's refund!)",
        "plain_english_why": (
            "You have a tax refund due this year, PLUS an unpaid (often old or disputed) tax demand sitting in CPC's ledger from an earlier Assessment Year."
        ),
        "what_to_check": [
            "Check 'Response to Outstanding Demand' on the portal to see WHICH old Assessment Year the demand belongs to.",
            "Verify whether that old year's tax was already paid via challan or had a TDS mismatch.",
        ],
        "portal_response_steps": [
            {"step": 1, "action": "Open Response to Outstanding Demand", "detail": "eportal.incometax.gov.in -> Pending Actions -> Response to Outstanding Demand."},
            {"step": 2, "action": "Disagree with Proof (If Demand is Wrong / Already Paid)", "detail": "Select 'Disagree with Demand' -> Choose reason ('Demand paid and Challan has CIN' or 'Rectification filed') and upload proof."},
            {"step": 3, "action": "Agree (If Old Demand is Genuinely Owed)", "detail": "Select 'Agree with Demand' — CPC will cleanly net it off and credit the remaining refund to your bank account."},
        ],
    },
}


def _normalize_severity(raw_sev: Any, default: str = "medium") -> str:
    txt = str(raw_sev or default).strip().lower()
    if "high" in txt:
        return "high"
    if "low" in txt and "medium" not in txt:
        return "low"
    if "medium" in txt:
        return "medium"
    return default


def _detect_notice_country(
    text: str,
    section_hint: Optional[str] = None,
    country_hint: Optional[str] = None,
) -> str:
    if country_hint:
        cc = str(country_hint).strip().upper()
        if cc in ("AU", "IN", "US"):
            return cc
        raise ValueError(f"Unsupported country '{country_hint}'. Supported values: AU, IN, US.")

    combined = f"{section_hint or ''} {text}".upper()
    au_markers = (
        "AUSTRALIAN TAXATION OFFICE",
        "ATO",
        "NOTICE OF ASSESSMENT",
        "ATO_NOA",
        "ATO_BAS",
        "ATO_DIV7A",
        "ATO_PAYG",
        "BAS REVIEW",
        "DIVISION 7A",
        "DIV 7A",
        "SUPERANNUATION GUARANTEE",
        "SUPER GUARANTEE",
        "MYGOV",
        "TFN",
        "ABN",
        "PAYG",
        "MEDICARE LEVY",
        "FRANKING CREDIT",
        "A$",
        "AUD",
    )
    us_markers = (
        "INTERNAL REVENUE SERVICE",
        "IRS",
        "CP2000",
        "CP14",
        "CP504",
        "LETTER 525",
        "IRS_CP2000",
        "IRS_CP14",
        "IRS_CP504",
        "IRS_LETTER_525",
        "FORM 1040",
        "1040-X",
        "1099-NEC",
        "1099-B",
        "W-2",
        "IRC §",
        "IRC ",
        "UNDERREPORTER",
        "AUR",
        "USD",
    )
    au_score = sum(1 for m in au_markers if m in combined)
    us_score = sum(1 for m in us_markers if m in combined)
    in_markers = ("143(1)", "139(9)", "133(6)", "148A", "U/S 148", "U/S 245", "CPC BENGALURU", "INCOME TAX DEPARTMENT", "EPORTAL.INCOMETAX.GOV.IN", "₹", "INR", "PAN")
    in_score = sum(1 for m in in_markers if m in combined)

    if au_score > max(us_score, in_score):
        return "AU"
    if us_score > max(au_score, in_score):
        return "US"
    return "IN"


def _detect_notice_section(country: str, text: str, section_hint: Optional[str] = None) -> str:
    combined = f"{section_hint or ''} {text}".upper()
    if country == "AU":
        if "DIV 7A" in combined or "DIVISION 7A" in combined or "SUPERANNUATION GUARANTEE" in combined or "SGC" in combined or "ATO_DIV7A" in combined:
            return "ATO_DIV7A_SG_AUDIT"
        if "BAS" in combined or "GST" in combined or "ATO_BAS" in combined:
            return "ATO_BAS_REVIEW"
        if "PAYG" in combined and ("DEBT" in combined or "OVERDUE" in combined or "INSTALMENT" in combined or "ATO_PAYG" in combined):
            return "ATO_PAYG_DEBT"
        return "ATO_NOA"

    if country == "US":
        if "CP504" in combined or "INTENT TO LEVY" in combined:
            return "IRS_CP504"
        if "CP14" in combined or ("BALANCE DUE" in combined and "CP2000" not in combined and "525" not in combined):
            return "IRS_CP14"
        if "525" in combined or "EXAMINATION REPORT" in combined or "30-DAY LETTER" in combined:
            return "IRS_LETTER_525"
        return "IRS_CP2000"

    if "139(9)" in combined or "DEFECTIVE" in combined:
        return "139(9)"
    if "148" in combined or "ESCAPING ASSESSMENT" in combined:
        return "148"
    if "133(6)" in combined:
        return "133(6)"
    if "SECTION 245" in combined or "U/S 245" in combined or ("OUTSTANDING DEMAND" in combined and "REFUND" in combined):
        return "245"
    return "143(1)"


def _build_kb_notice_profile(kb_entry: Dict[str, Any], country: str, code: str) -> Dict[str, Any]:
    steps_raw = kb_entry.get("what_to_do") or []
    portal_path = str(kb_entry.get("portal_path") or ("myGov -> ATO" if country == "AU" else "irs.gov/account"))
    portal_steps: List[Dict[str, Any]] = []
    for idx, item in enumerate(steps_raw, start=1):
        portal_steps.append({
            "step": idx,
            "action": f"Step {idx} ({kb_entry.get('section') or code})",
            "detail": str(item),
        })
    if portal_path:
        portal_steps.append({
            "step": len(portal_steps) + 1,
            "action": "Official Portal Path",
            "detail": portal_path,
        })

    return {
        "notice_title": str(kb_entry.get("title") or code),
        "default_severity": _normalize_severity(kb_entry.get("severity_default"), "medium"),
        "urgency_deadline": str(kb_entry.get("response_deadline") or "Review notice date and statutory response deadline."),
        "plain_english_why": str(kb_entry.get("why_you_got_it") or ""),
        "what_to_check": list(steps_raw) + ([f"Statutory reference: {kb_entry.get('section')}"] if kb_entry.get("section") else []),
        "portal_response_steps": portal_steps,
        "official_url": kb_entry.get("official_url"),
        "section": kb_entry.get("section") or code,
    }


def decode_tax_notice(
    notice_text: str,
    section_hint: Optional[str] = None,
    assessment_year: Optional[str] = None,
    country: Optional[str] = None,
) -> Dict[str, Any]:
    """Decode a tax notice (IN ITD, AU ATO, or US IRS) into plain English with actionable steps."""
    cc = _detect_notice_country(notice_text, section_hint=section_hint, country_hint=country)
    sec = _detect_notice_section(cc, notice_text, section_hint=section_hint)

    kb_notices = load_notice_profiles(cc)
    kb_by_code = {
        str(n.get("code")).strip().upper(): n
        for n in kb_notices
        if isinstance(n, dict) and n.get("code")
    }
    if cc in ("AU", "US"):
        kb_entry = kb_by_code.get(sec.upper()) or (kb_notices[0] if kb_notices else None)
        profile = _build_kb_notice_profile(kb_entry or {}, cc, sec)
    else:
        base_prof = dict(NOTICE_PROFILES.get(sec, NOTICE_PROFILES["143(1)"]))
        kb_entry = kb_by_code.get(sec.upper())
        if kb_entry:
            if kb_entry.get("official_url"):
                base_prof.setdefault("official_url", kb_entry.get("official_url"))
            base_prof.setdefault("section", kb_entry.get("section") or f"Section {sec}")
        else:
            base_prof.setdefault("section", f"Section {sec}")
        profile = base_prof

    demand_labels = (
        r"(?:Net\s*Tax\s*Demand(?:\s*Payable)?|Tax\s*Demand(?:\s*Payable)?|Demand\s*Payable|"
        r"Net\s*Amount\s*Payable|Amount\s*Payable|Balance\s*Payable|Demand\s*Raised|"
        r"Outstanding\s*Demand|Proposed\s*(?:increase\s*in\s*tax|tax\s*increase|Amount\s*Due|Balance\s*Due|Adjustment|Deficiency)|"
        r"Potential\s*liability|Unpaid\s*balance(?:\s*due)?|Balance\s*Due|Amount\s*Due|Total\s*Payable)"
    )
    cur_req = r"(?:A\$|\$|AUD|USD|Rs\.?|₹|INR)"
    cur_pat = r"(?:A\$|\$|AUD|USD|Rs\.?|₹|INR)?"
    demand_m = re.search(
        rf"{demand_labels}[^\n]{{0,60}}?({cur_req}\s*-?\s*[\d,]+(?:\.\d+)?|-?\s*{cur_req}\s*[\d,]+(?:\.\d+)?)",
        notice_text,
        re.IGNORECASE,
    )
    if not demand_m:
        demand_m = re.search(
            rf"{demand_labels}(?:\s*\([^)\n]{{0,45}}\))?[^\d\-\n]{{0,50}}(-?\s*{cur_pat}\s*[\d,]+(?:\.\d+)?)",
            notice_text,
            re.IGNORECASE,
        )
    refund_search_text = re.sub(
        r"(?i)\b(?:intent\s+to\s+)?levy\b[^.\n]{0,50}\brefund\b",
        "",
        notice_text,
    )
    refund_m = re.search(
        rf"(?:Refund\s*(?:Due|Determined|Issued|Amount)?|Estimated\s*Refund|Outcome\s*of\s*notice[^\n]{{0,30}}Refund|Credit\s*Balance)(?:\s*\([^)\n]{{0,45}}\))?[^.\n\d\-]{{0,50}}?(-?\s*{cur_pat}\s*[\d,]+(?:\.\d+)?)",
        refund_search_text,
        re.IGNORECASE,
    )
    demand_amt = abs(parse_indian_number(demand_m.group(1))) if demand_m else 0.0
    refund_amt = abs(parse_indian_number(refund_m.group(1))) if refund_m else 0.0

    # Handle ATO NOA lines like "Outcome of notice: -$1,420.00 CR (Refund)" or "Amount payable: $0.00"
    if refund_amt == 0.0:
        cr_m = re.search(rf"(-?\s*{cur_pat}\s*[\d,]+(?:\.\d+)?)\s*(?:CR\b|\(?\s*Refund\s*\)?)", refund_search_text, re.IGNORECASE)
        if cr_m:
            refund_amt = abs(parse_indian_number(cr_m.group(1)))

    if cc == "AU":
        fy_m = re.search(r"(?:Financial\s*Year|Income\s*Year|FY)\s*[:\-]?\s*(20\d{2}\s*-\s*\d{2,4})", notice_text, re.IGNORECASE)
        detected_ay = assessment_year or (fy_m.group(1).replace(" ", "") if fy_m else "2025-26")
    elif cc == "US":
        ty_m = re.search(r"(?:Tax\s*Year|TY)\s*[:\-]?\s*(20\d{2})", notice_text, re.IGNORECASE)
        detected_ay = assessment_year or (ty_m.group(1) if ty_m else "2025")
    else:
        ay_m = re.search(r"Assessment\s*Year\s*[:\-]?\s*(20\d{2}\s*-\s*\d{2,4})", notice_text, re.IGNORECASE)
        detected_ay = assessment_year or (ay_m.group(1).replace(" ", "") if ay_m else "2025-26")

    din_m = re.search(
        r"(?:DIN|Communication\s*Reference\s*No\.?|Notice\s*Reference|Reference\s*Number|Control\s*Number)[^\w\n]{0,15}([A-Z0-9/\-]{6,35})",
        notice_text,
        re.IGNORECASE,
    )
    din = din_m.group(1) if din_m else None

    severity = _normalize_severity(profile.get("default_severity"), "medium")
    validity = "verify_against_ais_and_26as" if cc == "IN" else ("verify_against_ato_prefill" if cc == "AU" else "verify_against_irs_transcript")
    why_extra = ""

    if cc == "IN" and sec == "143(1)":
        if demand_amt == 0 and refund_amt > 0:
            severity = "low"
            validity = "no_demand_refund_approved"
            why_extra = f" Good news: ₹{refund_amt:,.0f} refund has been determined with ZERO tax demand!"
        elif demand_amt == 0 and "NO DEMAND" in notice_text.upper():
            severity = "low"
            validity = "accepted_as_filed"
            why_extra = " Good news: Your return was accepted with zero demand and zero refund."
        elif demand_amt > 0:
            severity = "high" if demand_amt >= 10000 else "medium"
            if "194A" in notice_text.upper() or "INTEREST" in notice_text.upper():
                validity = "likely_valid_ais_interest_mismatch_verify_regime_and_tds"
                why_extra = f" CPC detected an interest/AIS mismatch and raised a demand of ₹{demand_amt:,.0f}. Check if unclaimed 194A TDS or switching regimes u/s 139(5) offsets this!"
            elif "TDS" in notice_text.upper():
                validity = "often_invalid_tds_credit_mismatch_file_154"
                why_extra = f" Demand of ₹{demand_amt:,.0f} appears linked to TDS mismatch — verify Form 26AS and file Sec 154 Rectification instead of paying twice."
    elif cc == "AU":
        if sec == "ATO_NOA" and demand_amt == 0 and refund_amt > 0:
            severity = "low"
            validity = "no_demand_refund_approved"
            why_extra = f" Detected refund outcome of A${refund_amt:,.2f} with no tax payable. Verify all pre-fill bank interest, franked dividends, and HELP repayments."
        elif demand_amt > 0:
            severity = "high" if demand_amt >= 2000 or sec in ("ATO_DIV7A_SG_AUDIT", "ATO_PAYG_DEBT") else "medium"
            validity = "verify_ato_prefill_and_offsets"
            why_extra = f" Detected amount payable of A${demand_amt:,.2f}. Reconcile against myGov ATO pre-fill and lodge an amendment or objection if records differ."
    elif cc == "US":
        if sec == "IRS_CP2000":
            severity = "high" if demand_amt >= 1000 else "medium"
            validity = "verify_against_wage_and_income_transcript_and_offsetting_deductions"
            if demand_amt > 0:
                why_extra = f" Proposed balance due detected: ${demand_amt:,.2f}. Do NOT blindly pay or file 1040-X unless instructed; check missing Schedule C expenses, 8949 basis, or 20% QBI."
        elif sec in ("IRS_CP504", "IRS_LETTER_525"):
            severity = "high"
            validity = "urgent_statutory_response_required"

    display_sec = sec
    if cc == "US" and sec.startswith("IRS_"):
        display_sec = sec.replace("IRS_", "").replace("LETTER_525", "Letter 525")

    statutory_sec = str(profile.get("section") or display_sec)
    return {
        "country": cc,
        "detected_section": display_sec,
        "notice_code": sec,
        "statutory_section": statutory_sec,
        "cited_rules": [statutory_sec],
        "assessment_year": detected_ay,
        "din_reference": din,
        "notice_title": profile["notice_title"],
        "severity": severity,
        "urgency_deadline": profile["urgency_deadline"],
        "demand_amount_detected": demand_amt,
        "refund_amount_detected": refund_amt,
        "is_demand_likely_valid": validity,
        "plain_english_why": profile["plain_english_why"] + why_extra,
        "what_to_check": profile["what_to_check"],
        "portal_response_steps": profile["portal_response_steps"],
        "official_url": profile.get("official_url"),
    }
