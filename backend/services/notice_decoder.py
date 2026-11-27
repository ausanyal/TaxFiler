"""Plain-English Indian Income Tax Notice Decoder (143(1), 139(9), 133(6), 148, 245, 154)."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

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


def _detect_notice_section(text: str, section_hint: Optional[str] = None) -> str:
    combined = f"{section_hint or ''} {text}".upper()
    if "139(9)" in combined or "DEFECTIVE" in combined:
        return "139(9)"
    if "148" in combined or "ESCAPING ASSESSMENT" in combined:
        return "148"
    if "133(6)" in combined:
        return "133(6)"
    if "SECTION 245" in combined or "U/S 245" in combined or "OUTSTANDING DEMAND" in combined and "REFUND" in combined:
        return "245"
    return "143(1)"


def decode_tax_notice(
    notice_text: str,
    section_hint: Optional[str] = None,
    assessment_year: Optional[str] = None,
) -> Dict[str, Any]:
    """Decode an Indian Income Tax Notice into plain English with actionable portal steps."""
    sec = _detect_notice_section(notice_text, section_hint=section_hint)
    profile = NOTICE_PROFILES.get(sec, NOTICE_PROFILES["143(1)"])

    demand_m = re.search(
        r"(?:Net\s*Amount\s*Payable|Demand\s*Raised|Outstanding\s*Demand|Amount\s*Payable)[^\d\n]{0,50}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        notice_text,
        re.IGNORECASE,
    )
    refund_m = re.search(
        r"(?:Refund\s*(?:Due|Determined|Issued|Amount))[^\d\n]{0,50}((?:Rs\.?|₹|INR)?\s*[\d,]+(?:\.\d+)?)",
        notice_text,
        re.IGNORECASE,
    )
    demand_amt = parse_indian_number(demand_m.group(1)) if demand_m else 0.0
    refund_amt = parse_indian_number(refund_m.group(1)) if refund_m else 0.0

    ay_m = re.search(r"Assessment\s*Year\s*[:\-]?\s*(20\d{2}\s*-\s*\d{2,4})", notice_text, re.IGNORECASE)
    detected_ay = assessment_year or (ay_m.group(1).replace(" ", "") if ay_m else "2025-26")

    din_m = re.search(r"(?:DIN|Communication\s*Reference\s*No\.?)[^\w\n]{0,15}([A-Z0-9/\-]{8,35})", notice_text, re.IGNORECASE)
    din = din_m.group(1) if din_m else None

    severity = profile["default_severity"]
    validity = "verify_against_ais_and_26as"
    why_extra = ""

    if sec == "143(1)":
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

    return {
        "detected_section": sec,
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
    }
