"""Dynamic multi-country loader for tax_data/{au,in,us}/* with built-in fallback datasets."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from backend.schemas import _normalize_country

PROJECT_ROOT = Path(__file__).resolve().parents[2]
TAX_DATA_DIR = PROJECT_ROOT / "tax_data"
TAX_DATA_IN_DIR = TAX_DATA_DIR / "in"
COUNTRY_DIRS: Dict[str, Path] = {
    "AU": TAX_DATA_DIR / "au",
    "IN": TAX_DATA_DIR / "in",
    "US": TAX_DATA_DIR / "us",
}

_FILE_CACHE: Dict[str, Tuple[float, Any]] = {}


def _read_json_cached(path: Path) -> Optional[Any]:
    """Read JSON from disk with mtime caching so hot updates from researcher take effect immediately."""
    if not path.exists() or not path.is_file():
        return None
    try:
        mtime = path.stat().st_mtime
        key = str(path)
        cached = _FILE_CACHE.get(key)
        if cached and cached[0] == mtime:
            return cached[1]
        data = json.loads(path.read_text(encoding="utf-8"))
        _FILE_CACHE[key] = (mtime, data)
        return data
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Built-in fallback personas (guaranteed canonical contract)
# ---------------------------------------------------------------------------
BUILTIN_PERSONAS: List[Dict[str, Any]] = [
    {
        "id": "riya",
        "slug": "riya-sharma",
        "name": "Riya Sharma",
        "badge": "Salaried Beginner • ITR-1",
        "tagline": "First-time salaried filer (₹12.75L CTC) — pays ₹0 tax under AY 2026-27 New Regime & claims full ₹28,500 TDS refund!",
        "country": "IN",
        "assessment_year": "2026-27",
        "recommended_itr": "ITR-1",
        "mode": "filing",
        "life_situations": ["salary", "bank_interest"],
        "tax_input": {
            "country": "IN",
            "assessment_year": "2026-27",
            "taxpayer_profile": {
                "name": "Riya Sharma",
                "pan": "BCPRS4102K",
                "age": 25,
                "age_category": "below_60",
                "residential_status": "ROR",
                "employer_type": "private",
            },
            "salary": {
                "gross_salary": 1275000,
                "basic_plus_da": 650000,
                "hra_received": 260000,
                "rent_paid": 180000,
                "is_metro": True,
                "professional_tax": 2400,
                "employer_nps_80ccd2": 0,
                "other_exempt_allowances": 0,
            },
            "house_property": {
                "type": "self_occupied",
                "gross_rent_received": 0,
                "municipal_taxes_paid": 0,
                "home_loan_interest": 0,
            },
            "business_profession": {
                "sec_44ada_gross_receipts": 0,
                "sec_44ada_declared_profit_pct": 50,
                "sec_44ad_digital_turnover": 0,
                "sec_44ad_cash_turnover": 0,
            },
            "capital_gains": {
                "stcg_111a_pre_jul23": 0,
                "stcg_111a_post_jul23": 0,
                "ltcg_112a_pre_jul23": 0,
                "ltcg_112a_post_jul23": 0,
                "debt_mf_gains": 0,
                "vda_crypto_gains": 0,
                "vda_crypto_losses": 0,
            },
            "other_income": {
                "savings_interest": 0,
                "fd_interest": 0,
                "dividends": 0,
            },
            "deductions": {
                "sec_80c": 65000,
                "sec_80ccd_1b": 0,
                "sec_80ccd_2": 0,
                "sec_80d_self": 12000,
                "sec_80d_parents": 0,
                "parents_senior_citizen": False,
                "sec_80tta_ttb": 0,
            },
            "taxes_paid": {
                "tds_salary": 28500,
                "tds_other": 0,
                "tcs": 0,
                "advance_tax": 0,
                "self_assessment_tax": 0,
            },
        },
        "sample_documents": [
            {
                "id": "riya_form16",
                "filename": "riya_form16_ay2026_27.txt",
                "doc_type": "form16",
                "title": "Form 16 (Part A & B) — Riya Sharma",
                "raw_content": (
                    "FORM NO. 16 [See rule 31(1)(a)]\n"
                    "Certificate under section 203 of the Income-tax Act, 1961 for Tax Deducted at Source on Salary\n"
                    "Name and address of the Employer: NEXTGEN CLOUD LABS PVT LTD, Bengaluru\n"
                    "TAN of the Deductor: BLRN12845E | PAN of the Employee: BCPRS4102K\n"
                    "Assessment Year: 2026-27 | Period: 01-Apr-2025 to 31-Mar-2026\n"
                    "PART A: Summary of tax deducted at source: Rs. 28,500.00\n"
                    "PART B (Annexure):\n"
                    "1. Gross Salary (a) Salary as per provisions contained in section 17(1): Rs. 12,75,000\n"
                    "   Basic + DA: Rs. 6,50,000 | HRA Received: Rs. 2,60,000\n"
                    "4. Less: Deductions under section 16:\n"
                    "   (a) Standard deduction under section 16(ia): Rs. 75,000\n"
                    "   (c) Tax on employment under section 16(iii): Rs. 2,400\n"
                    "10. Deductions under Chapter VI-A:\n"
                    "   (a) Section 80C (EPF): Rs. 65,000\n"
                    "   (d) Section 80D (Health Insurance): Rs. 12,000\n"
                    "Total TDS Deposited: Rs. 28,500"
                ),
            }
        ],
    },
    {
        "id": "aarav",
        "slug": "aarav-mehta",
        "name": "Aarav Mehta",
        "badge": "Tech Lead • RSUs & Capital Gains • ITR-2",
        "tagline": "₹36L salary + US RSUs + Equity STCG/LTCG + Home Loan + ₹1.25L LTCG Tax-Gain Harvesting opportunity",
        "country": "IN",
        "assessment_year": "2026-27",
        "recommended_itr": "ITR-2",
        "mode": "filing",
        "life_situations": ["salary", "stocks_mf", "foreign_rsu", "home_loan", "senior_parents"],
        "tax_input": {
            "country": "IN",
            "assessment_year": "2026-27",
            "taxpayer_profile": {
                "name": "Aarav Mehta",
                "pan": "AHKPM8821D",
                "age": 34,
                "age_category": "below_60",
                "residential_status": "ROR",
                "employer_type": "private",
            },
            "salary": {
                "gross_salary": 3600000,
                "basic_plus_da": 1800000,
                "hra_received": 720000,
                "rent_paid": 0,
                "is_metro": True,
                "professional_tax": 2400,
                "employer_nps_80ccd2": 180000,
                "other_exempt_allowances": 0,
            },
            "house_property": {
                "type": "self_occupied",
                "gross_rent_received": 0,
                "municipal_taxes_paid": 0,
                "home_loan_interest": 200000,
            },
            "business_profession": {
                "sec_44ada_gross_receipts": 0,
                "sec_44ada_declared_profit_pct": 50,
            },
            "capital_gains": {
                "stcg_111a_pre_jul23": 0,
                "stcg_111a_post_jul23": 140000,
                "ltcg_112a_pre_jul23": 0,
                "ltcg_112a_post_jul23": 75000,
                "debt_mf_gains": 0,
                "vda_crypto_gains": 25000,
                "vda_crypto_losses": 8000,
            },
            "other_income": {
                "savings_interest": 22000,
                "fd_interest": 48000,
                "dividends": 65000,
                "foreign_income_inr": 65000,
                "foreign_tax_paid_inr": 16250,
            },
            "deductions": {
                "sec_80c": 150000,
                "sec_80ccd_1b": 50000,
                "sec_80ccd_2": 180000,
                "sec_80d_self": 25000,
                "sec_80d_parents": 50000,
                "parents_senior_citizen": True,
                "sec_80tta_ttb": 10000,
            },
            "taxes_paid": {
                "tds_salary": 645000,
                "tds_other": 11300,
                "tcs": 0,
                "advance_tax": 40000,
                "self_assessment_tax": 0,
            },
        },
        "sample_documents": [
            {
                "id": "aarav_cg_csv",
                "filename": "aarav_broker_capital_gains.csv",
                "doc_type": "capital_gains",
                "title": "Zerodha / Broker Tax P&L Statement — Aarav Mehta",
                "raw_content": (
                    "symbol,asset_type,buy_date,sell_date,buy_value,sell_value,realized_pnl,holding_period\n"
                    "NIFTYBEES,EQUITY_111A,2025-05-10,2025-12-15,310000,450000,140000,SHORT_TERM\n"
                    "INFY,EQUITY_112A,2023-02-14,2025-11-20,225000,300000,75000,LONG_TERM\n"
                    "BTC-INR,VDA_CRYPTO,2025-06-01,2025-10-12,100000,125000,25000,VDA\n"
                ),
            }
        ],
    },
    {
        "id": "priya",
        "slug": "priya-nair",
        "name": "Priya Nair",
        "badge": "Freelance UX Designer • Sec 44ADA • ITR-4",
        "tagline": "₹22L consulting receipts -> ₹11L presumptive profit u/s 44ADA -> ₹0 tax & full ₹2,20,000 client TDS refund!",
        "country": "IN",
        "assessment_year": "2026-27",
        "recommended_itr": "ITR-4",
        "mode": "filing",
        "life_situations": ["freelance_44ada", "bank_interest"],
        "tax_input": {
            "country": "IN",
            "assessment_year": "2026-27",
            "taxpayer_profile": {
                "name": "Priya Nair",
                "pan": "CNPPN7391R",
                "age": 29,
                "age_category": "below_60",
                "residential_status": "ROR",
                "employer_type": "private",
            },
            "salary": {
                "gross_salary": 0,
                "basic_plus_da": 0,
            },
            "house_property": {
                "type": "self_occupied",
                "home_loan_interest": 0,
            },
            "business_profession": {
                "sec_44ada_gross_receipts": 2200000,
                "sec_44ada_declared_profit_pct": 50,
                "sec_44ad_digital_turnover": 0,
                "sec_44ad_cash_turnover": 0,
            },
            "capital_gains": {},
            "other_income": {
                "savings_interest": 18000,
                "fd_interest": 24000,
                "dividends": 0,
            },
            "deductions": {
                "sec_80c": 100000,
                "sec_80ccd_1b": 50000,
                "sec_80d_self": 18000,
                "sec_80tta_ttb": 10000,
            },
            "taxes_paid": {
                "tds_salary": 0,
                "tds_other": 222400,
                "tcs": 0,
                "advance_tax": 0,
                "self_assessment_tax": 0,
            },
        },
        "sample_documents": [
            {
                "id": "priya_26as",
                "filename": "priya_form26as_ay2026_27.txt",
                "doc_type": "form26as",
                "title": "Form 26AS (TRACES) — Priya Nair (194J Freelance TDS)",
                "raw_content": (
                    "FORM 26AS — ANNUAL TAX STATEMENT UNDER SECTION 203AA\n"
                    "PAN: CNPPN7391R | Assessment Year: 2026-27 | Name: PRIYA NAIR\n"
                    "PART A - Details of Tax Deducted at Source:\n"
                    "1. FINTECH STRIPE INDIA PVT LTD | Section: 194J | Gross Paid: Rs. 14,00,000 | TDS Deposited: Rs. 1,40,000\n"
                    "2. PIXELCRAFT STUDIO LLP | Section: 194J | Gross Paid: Rs. 8,00,000 | TDS Deposited: Rs. 80,000\n"
                    "3. HDFC BANK LTD | Section: 194A | Amount Credited: Rs. 24,000 | TDS Deposited: Rs. 2,400\n"
                    "Total TDS Credited in Form 26AS: Rs. 2,22,400"
                ),
            }
        ],
    },
    {
        "id": "rohan",
        "slug": "rohan-verma",
        "name": "Rohan Verma",
        "badge": "Audit Past ITR • Botched AY 2025-26 Filing",
        "tagline": "Filed wrong regime, missed ₹80k Employer NPS 80CCD(2) & ₹50k Senior Parents 80D, and omitted ₹42,000 AIS FD interest!",
        "country": "IN",
        "assessment_year": "2025-26",
        "recommended_itr": "ITR-1",
        "mode": "audit",
        "life_situations": ["salary", "bank_interest", "senior_parents", "past_audit"],
        "tax_input": {
            "country": "IN",
            "assessment_year": "2025-26",
            "taxpayer_profile": {
                "name": "Rohan Verma",
                "pan": "DVPPV6190M",
                "age": 33,
                "age_category": "below_60",
                "residential_status": "ROR",
                "employer_type": "private",
            },
            "salary": {
                "gross_salary": 1650000,
                "basic_plus_da": 800000,
                "hra_received": 320000,
                "rent_paid": 0,
                "is_metro": True,
                "professional_tax": 2400,
                "employer_nps_80ccd2": 80000,
            },
            "other_income": {
                "savings_interest": 12000,
                "fd_interest": 42000,
            },
            "deductions": {
                "sec_80c": 150000,
                "sec_80ccd_2": 80000,
                "sec_80d_self": 25000,
                "sec_80d_parents": 50000,
                "parents_senior_citizen": True,
                "sec_80tta_ttb": 10000,
            },
            "taxes_paid": {
                "tds_salary": 215000,
                "tds_other": 4200,
            },
        },
        "audit_input": {
            "country": "IN",
            "assessment_year": "2025-26",
            "filing_date": "2025-07-20",
            "age": 33,
            "parents_senior_citizen": True,
            "filed_itr": {
                "itr_form": "ITR-1",
                "regime_chosen": "old",
                "reported_gross_salary": 1650000,
                "reported_other_income": 12000,
                "reported_capital_gains": 0,
                "claimed_deductions": {
                    "sec_80c": 150000,
                    "sec_80d_self": 25000,
                    "sec_80d_parents": 0,
                    "sec_80ccd_2": 0,
                    "sec_80tta_ttb": 10000,
                },
                "tax_paid_claimed": 215000,
                "tax_liability_filed": 235872,
                "refund_claimed": 0,
            },
            "actual_truth_or_ais": {
                "form16_gross_salary": 1650000,
                "basic_plus_da": 800000,
                "professional_tax": 2400,
                "employer_nps_80ccd2_eligible": 80000,
                "eligible_80c": 150000,
                "eligible_80d_self": 25000,
                "eligible_80d_senior_parents": 50000,
                "ais_savings_interest": 12000,
                "ais_fd_interest": 42000,
                "ais_dividends": 0,
                "ais_capital_gains": 0,
                "form26as_total_tds": 219200,
            },
        },
        "sample_documents": [
            {
                "id": "rohan_ais_json",
                "filename": "rohan_ais_ay2025_26.json",
                "doc_type": "ais",
                "title": "AIS JSON — Rohan Verma (Shows Unreported ₹42k FD Interest)",
                "raw_json": {
                    "aisHeader": {
                        "pan": "DVPPV6190M",
                        "assesseeName": "ROHAN VERMA",
                        "financialYear": "2024-25",
                        "assessmentYear": "2025-26",
                    },
                    "tdsTcsInformation": [
                        {
                            "informationCode": "TDS-192",
                            "description": "Salary",
                            "deductorName": "APEX DATA SYSTEMS INDIA PVT LTD",
                            "amountCredited": 1650000,
                            "taxDeducted": 215000,
                        },
                        {
                            "informationCode": "TDS-194A",
                            "description": "Interest other than interest on securities (Fixed Deposit)",
                            "deductorName": "ICICI BANK LIMITED",
                            "amountCredited": 42000,
                            "taxDeducted": 4200,
                        },
                    ],
                    "sftInformation": [
                        {
                            "informationCode": "SFT-005",
                            "description": "Interest from Savings Bank Account",
                            "reportingEntity": "ICICI BANK LIMITED",
                            "amount": 12000,
                        }
                    ],
                },
            },
            {
                "id": "rohan_past_itr",
                "filename": "rohan_filed_itr1_ay2025_26.json",
                "doc_type": "itr_json",
                "title": "Past Filed ITR-1 JSON — Rohan Verma (Wrong Regime & Omitted FD)",
                "raw_json": {
                    "ITR": {
                        "ITR1": {
                            "Form_ITR1": {"FormName": "ITR-1", "AssessmentYear": "2025"},
                            "PersonalInfo": {"AssesseeName": {"FirstName": "ROHAN", "SurNameOrOrgName": "VERMA"}, "PAN": "DVPPV6190M"},
                            "FilingStatus": {"ReturnFileSec": 11, "OptOutNewTaxRegime": "Y"},
                            "ITR1_IncomeDeductions": {
                                "GrossSalary": 1650000,
                                "StandardDeduction": 50000,
                                "ProfessionalTax": 2400,
                                "IncomeFromSal": 1597600,
                                "IncomeOthSrc": 12000,
                                "GrossTotIncome": 1609600,
                                "UsrDeductUndChapVIA": {
                                    "Section80C": 150000,
                                    "Section80D": 25000,
                                    "Section80CCD2": 0,
                                    "Section80TTA": 10000,
                                },
                                "TotalIncome": 1424600,
                            },
                            "ITR1_TaxComputation": {
                                "TotalTaxPayable": 226800,
                                "EducationCess": 9072,
                                "GrossTaxLiability": 235872,
                            },
                            "TaxPaid": {"TaxesPaid": {"TDS": 215000, "TotalTaxesPaid": 215000}},
                        }
                    }
                },
            },
            {
                "id": "rohan_notice_143_1",
                "filename": "rohan_intimation_143_1.txt",
                "doc_type": "intimation_143_1",
                "title": "CPC Intimation u/s 143(1) — Demand & AIS Mismatch Alert",
                "raw_content": (
                    "INCOME TAX DEPARTMENT — CENTRALIZED PROCESSING CENTRE, BENGALURU\n"
                    "INTIMATION UNDER SECTION 143(1) OF THE INCOME-TAX ACT, 1961\n"
                    "PAN: DVPPV6190M | Name: ROHAN VERMA | Assessment Year: 2025-26\n"
                    "DIN / Communication Reference No.: CPC/2526/A6/4981029384\n"
                    "Income as provided by Taxpayer in Return: Rs. 14,24,600\n"
                    "Income as computed under section 143(1) (including 194A FD Interest mismatch): Rs. 14,66,600\n"
                    "Net Amount Payable (Demand Raised): Rs. 29,850\n"
                    "Note: Please respond within 30 days on eportal.incometax.gov.in -> Pending Actions -> Worklist."
                ),
            },
        ],
    },
]


BUILTIN_PORTAL_GUIDES: List[Dict[str, Any]] = [
    {
        "id": "ais_tis",
        "title": "Download AIS & TIS (Annual Information Statement)",
        "category": "fetch_documents",
        "estimated_minutes": 3,
        "what_it_is": "AIS is the Income Tax Department's master passbook of every rupee reported against your PAN — salary, bank savings/FD interest, stock/mutual fund sales, dividends, rent, and foreign remittances.",
        "why_needed": "Matching your return with AIS prevents 95% of automated Section 143(1) & 133(6) mismatch notices.",
        "file_formats": ["JSON (AES-256 encrypted by CBDT — unlocked natively by TaxFiler)", "PDF"],
        "password_hint": "Lowercase PAN + Date of Birth in DDMMYYYY without spaces (e.g., abcde1234f15081995) — unlocks BOTH AIS PDF and encrypted AIS Utility JSON!",
        "steps": [
            {"step": 1, "action": "Log in to the official Income Tax e-Filing Portal", "portal_path": "https://eportal.incometax.gov.in -> Login (PAN / Aadhaar)", "tip": "Keep Aadhaar-linked mobile handy for OTP."},
            {"step": 2, "action": "Open the AIS Compliance Portal", "portal_path": "Top Menu -> AIS -> Proceed (opens ais.insight.gov.in)", "tip": "Allow browser pop-ups if prompted."},
            {"step": 3, "action": "Select Financial Year & click Annual Information Statement (AIS) tile", "portal_path": "AIS tab -> Select F.Y. 2025-26 (for AY 2026-27) -> Click AIS tile -> Click Download", "tip": "Remember: F.Y. 2025-26 corresponds to Assessment Year (AY) 2026-27!"},
            {"step": 4, "action": "Download 'AIS - JSON (for AIS Utility)' or 'AIS - PDF'", "portal_path": "Download popup -> Option 2: 'AIS - JSON (for AIS Utility)' (or Option 1: 'AIS - PDF')", "tip": "CBDT AES-256 encrypts AIS.json (it looks like gibberish in Notepad) — enter lowercase PAN + DDMMYYYY in TaxFiler to decrypt & scan automatically!"},
        ],
    },
    {
        "id": "form_26as",
        "title": "Download Form 26AS (TRACES Tax Credit Statement — Zero Separate Login)",
        "category": "fetch_documents",
        "estimated_minutes": 3,
        "what_it_is": "Your official TRACES tax-paid ledger showing exact TDS deducted by employers/banks/clients, TCS collected, and Advance/Self-Assessment tax challans deposited. You do NOT need a separate TRACES account — incometax.gov.in signs you in via SSO!",
        "why_needed": "Ensures you claim 100% of verified TDS/TCS/Advance Tax credits in Form 26AS.",
        "file_formats": ["PDF", "TXT (>1,500 rows)"],
        "password_hint": "8-digit Date of Birth in DDMMYYYY format (e.g. 15081995) — TaxFiler also auto-unlocks 26AS PDF if you entered pan+DDMMYYYY!",
        "steps": [
            {"step": 1, "action": "Sign in at eportal.incometax.gov.in -> View Form 26AS", "portal_path": "e-File -> Income Tax Returns -> View Form 26AS -> Click 'Confirm'", "tip": "Automatically redirects to TRACES (TDS-CPC) with zero separate login."},
            {"step": 2, "action": "Open Annual Tax Statement on TRACES", "portal_path": "Tick usage consent checkbox -> Proceed -> Click 'View Tax Credit (Form 26AS / Annual Tax Statement)'", "tip": "Select Assessment Year (1 year ahead of Financial Year, e.g. AY 2025-26 for FY 2024-25)."},
            {"step": 3, "action": "Select View As = HTML -> View / Download -> Export as PDF", "portal_path": "View As: 'HTML' -> Click 'View / Download' -> Click 'Export as PDF'", "tip": "Got >1,500 rows? TRACES disables HTML/PDF and gives a Text (.txt) download — drop that .txt straight into TaxFiler!"},
        ],
    },
    {
        "id": "past_itr",
        "title": "Download Past Filed ITR JSON & ITR-V Acknowledgement",
        "category": "audit_past_filing",
        "estimated_minutes": 2,
        "what_it_is": "The exact structured return JSON (<15-digit-Acknowledgement-No>.json, e.g. 659590000123456.json) submitted in prior years.",
        "why_needed": "Lets TaxFiler's Auditor cross-check your past ITR-1/2/3/4 against AIS & Form 26AS to uncover missed refunds, wrong regime choices, or notice risks.",
        "file_formats": ["JSON (No password)", "PDF"],
        "password_hint": "No password on downloaded <15-digit-ack>.json; lowercase PAN + DDMMYYYY on ITR-V PDF.",
        "steps": [
            {"step": 1, "action": "Open View Filed Returns", "portal_path": "e-File -> Income Tax Returns -> View Filed Returns", "tip": "Expand 'View More' on an Assessment Year card if you filed a Revised (139(5)) or Updated (139(8A)) return."},
            {"step": 2, "action": "Click Download JSON", "portal_path": "Target AY card -> Click 'Download JSON' (saves e.g. 659590000123456.json)", "tip": "Upload into Slot 1 of Audit Past Taxes — supports ITR-1, ITR-2, ITR-3, and ITR-4!"},
        ],
    },
    {
        "id": "intimation_143_1",
        "title": "Download Section 143(1) Intimation Order",
        "category": "notices_and_orders",
        "estimated_minutes": 2,
        "what_it_is": "CPC Bengaluru's line-by-line automated comparison between what you filed and what the department's computers accepted.",
        "why_needed": "Shows whether your return was accepted as-is (green), resulted in a refund (blue), or triggered a tax demand (red/amber).",
        "file_formats": ["PDF"],
        "password_hint": "Lowercase PAN + DDMMYYYY Date of Birth (e.g., abcde1234f15081995).",
        "steps": [
            {"step": 1, "action": "Check View Filed Returns or e-Proceedings", "portal_path": "e-File -> Income Tax Returns -> View Filed Returns -> Click 'Download Intimation Order'", "tip": "Also emailed to you from intimations@cpc.incometax.gov.in."},
            {"step": 2, "action": "Unlock & Decode in TaxFiler", "portal_path": "Upload PDF or paste text into TaxFiler's Notice Decoder", "tip": "TaxFiler explains any Section 143(1) variation in plain English."},
        ],
    },
    {
        "id": "form16_and_cg",
        "title": "Get Employer Form 16 (Current & Past Employers) & Broker P&L",
        "category": "fetch_documents",
        "estimated_minutes": 4,
        "what_it_is": "Individuals CANNOT download Form 16 from incometax.gov.in or TRACES — only your employer generates Form 16 (Part A + Part B). Broker P&L comes from Zerodha/Groww/CAMS/KFintech.",
        "why_needed": "Shows HRA/exemptions, Basic+DA (for 80CCD(2)), and RSU perquisites — though if an ex-employer is unresponsive, Past ITR JSON + AIS + 26AS already let TaxFiler run your full audit!",
        "file_formats": ["PDF", "CSV", "XLSX"],
        "password_hint": "Often PAN (upper/lower) + DDMMYYYY, PAN only, or DDMMYYYY — TaxFiler tries all combos automatically.",
        "steps": [
            {"step": 1, "action": "Current Employer: HR / Payroll Portal Archive", "portal_path": "Workday / Darwinbox / GreytHR / Keka / Zoho / ADP / SAP / Rippling -> Tax / Form 16", "tip": "Download BOTH Part A and Part B for the target Financial Year."},
            {"step": 2, "action": "Ex-Employer (3-Step Playbook): Email Search -> Alumni Portal -> HR Desk", "portal_path": "1) Search personal email (May–June 'Form 16') -> 2) Company Alumni Portal -> 3) Email HR w/ PAN & Emp ID (mandatory u/s Sec 203)", "tip": "Ex-employer shut down or unresponsive? You're NOT blocked — Past ITR JSON + AIS (TDS-Ann.II-SAL) + Form 26AS cover your full audit!"},
            {"step": 3, "action": "Download Tax P&L Report from Stock/MF Broker", "portal_path": "Zerodha Console / Groww / CAMS / KFintech -> Tax P&L -> Download CSV/PDF", "tip": "Includes pre/post July 23, 2024 STCG/LTCG split."},
        ],
    },
    {
        "id": "upload_itr_json",
        "title": "Upload TaxFiler's ITR JSON & e-Verify with Aadhaar OTP",
        "category": "complete_filing",
        "estimated_minutes": 4,
        "what_it_is": "How to finish filing on the official zero-fee government portal in under 4 minutes using the JSON exported by TaxFiler.",
        "why_needed": "Zero middleman credentials shared — you upload directly on eportal.incometax.gov.in and e-Verify cleanly.",
        "file_formats": ["JSON"],
        "password_hint": "6-digit Aadhaar OTP sent to your Aadhaar-registered mobile number.",
        "steps": [
            {"step": 1, "action": "Export Portal-Ready ITR JSON from TaxFiler", "portal_path": "Guided Filing Wizard -> Step 5 -> Click 'Download Portal-Ready ITR JSON'", "tip": "Verify your PAN, Bank Account IFSC (pre-validated for refund!), and Regime choice."},
            {"step": 2, "action": "Start Offline Filing on Official Portal", "portal_path": "e-File -> Income Tax Returns -> File Income Tax Return -> Select AY -> Mode: 'Offline'", "tip": "Choose Filing Type: '139(1) Original Return' (or '139(5) Revised Return' if fixing an earlier return)."},
            {"step": 3, "action": "Attach JSON & Run Official Validation", "portal_path": "Select ITR Form (ITR-1/2/4) -> Attach File -> Upload TaxFiler JSON -> Proceed to Verification", "tip": "If balance tax is due, pay via e-Pay Tax (UPI/NetBanking) first so Challan BSR & Serial No. are recorded."},
            {"step": 4, "action": "e-Verify Immediately within 30 Days!", "portal_path": "Choose 'I would like to e-Verify now' -> Aadhaar OTP -> Submit", "tip": "CRITICAL: A filed return is legally invalid unless e-Verified within 30 days of submission!"},
        ],
    },
]


BUILTIN_TAX_KNOWLEDGE_BASE: List[Dict[str, Any]] = [
    {
        "id": "sec_115bac_ay2026_27",
        "section": "Section 115BAC(1A) & Section 87A",
        "title": "AY 2026-27 (FY 2025-26) New Tax Regime Slabs, ₹12L Zero-Tax Rebate & Marginal Relief",
        "assessment_years": ["2026-27", "2027-28"],
        "keywords": ["12 lakh", "12.75", "new regime", "slabs", "87a", "rebate", "marginal relief", "115bac", "zero tax", "ay 2026-27", "fy 2025-26"],
        "eli5": "Under Finance Act 2025 (effective FY 2025-26 / AY 2026-27), resident individuals pay ZERO income tax up to ₹12,00,000 of normal taxable income (₹12,75,000 gross salary after the ₹75,000 Standard Deduction) thanks to a ₹60,000 Section 87A rebate.",
        "details": (
            "New Tax Regime Slabs for AY 2026-27 (FY 2025-26) & TY 2026-27:\n"
            "• ₹0 – ₹4,00,000: Nil (0%)\n"
            "• ₹4,00,001 – ₹8,00,000: 5%\n"
            "• ₹8,00,001 – ₹12,00,000: 10%\n"
            "• ₹12,00,001 – ₹16,00,000: 15%\n"
            "• ₹16,00,001 – ₹20,00,000: 20%\n"
            "• ₹20,00,001 – ₹24,00,000: 25%\n"
            "• Above ₹24,00,000: 30%\n\n"
            "**Section 87A Rebate & Marginal Relief**:\n"
            "- Resident individuals with normal taxable income <= ₹12,00,000 receive up to ₹60,000 rebate (reducing slab tax to ₹0).\n"
            "- **Crucial Exclusion**: Special-rate income such as Equity STCG u/s 111A (20%), Equity LTCG u/s 112A (12.5%), and Crypto VDA u/s 115BBH (30%) is **NOT eligible** for Section 87A rebate.\n"
            "- **Marginal Relief**: If normal taxable income slightly exceeds ₹12,00,000 (e.g., ₹12,15,000), tax before 4% cess cannot exceed the income above ₹12,00,000 (so tax before cess is capped at ₹15,000 instead of ₹62,250, up to ~₹12.70L)."
        ),
        "official_url": "https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1",
    },
    {
        "id": "sec_115bac_ay2025_26",
        "section": "Section 115BAC(1A) (AY 2025-26 & AY 2024-25)",
        "title": "AY 2025-26 vs AY 2024-25 New & Old Regime Rules",
        "assessment_years": ["2024-25", "2025-26"],
        "keywords": ["ay 2025-26", "ay 2024-25", "fy 2024-25", "7 lakh", "25000 rebate", "old regime", "standard deduction 75000", "50000"],
        "eli5": "In AY 2025-26 (FY 2024-25), the New Regime 87A zero-tax limit was ₹7,00,000 (₹7.75L salary with ₹75k Standard Deduction) with 0-3-7-10-12-15L slabs. In AY 2024-25, Standard Deduction was ₹50k in both regimes.",
        "details": (
            "• **AY 2025-26 (FY 2024-25)** New Regime slabs: 0–3L (0%), 3–7L (5%), 7–10L (10%), 10–12L (15%), 12–15L (20%), >15L (30%); Standard Deduction ₹75,000; Sec 87A Rebate up to ₹25,000 up to ₹7L.\n"
            "• **AY 2024-25 (FY 2023-24)** New Regime slabs: 0–3L (0%), 3–6L (5%), 6–9L (10%), 9–12L (15%), 12–15L (20%), >15L (30%); Standard Deduction ₹50,000.\n"
            "• **Old Regime Slabs (All AYs)**: 0–2.5L (0%; ₹3L for Senior 60–79; ₹5L for Super Senior 80+), 2.5–5L (5%), 5–10L (20%), >10L (30%), with ₹12,500 Sec 87A rebate up to ₹5L and ₹50,000 Standard Deduction."
        ),
        "official_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "capital_gains_111a_112a_112",
        "section": "Sections 111A, 112A, 112 & 50AA",
        "title": "Capital Gains Rates (July 23, 2024 Reform), ₹1.25L LTCG Exemption & Property Indexation Grandfathering",
        "assessment_years": ["2025-26", "2026-27", "2027-28"],
        "keywords": ["capital gains", "stcg", "ltcg", "111a", "112a", "112", "1.25 lakh", "indexation", "property", "real estate", "20%", "12.5%", "july 23", "mutual fund", "stocks", "harvesting"],
        "eli5": "Listed equity & equity mutual fund STCG (<12 months) is taxed at 20% u/s 111A, while LTCG (>12 months) above ₹1,25,000 per year is taxed at 12.5% u/s 112A. Resident individuals selling property bought before July 23, 2024 can pick the LOWER of 12.5% without indexation or 20% with CII indexation!",
        "details": (
            "1. **Listed Equity & Equity MFs (STT paid)**:\n"
            "   - **STCG u/s 111A**: 15% for transfers before 23-Jul-2024; **20%** on or after 23-Jul-2024.\n"
            "   - **LTCG u/s 112A**: Aggregate annual exemption of **₹1,25,000**; gains above ₹1.25L taxed at 10% pre-23-Jul-2024 and **12.5%** on/after 23-Jul-2024.\n"
            "2. **Real Estate / Land & Building (Held > 24 months, Sec 112)**:\n"
            "   - Standard rate from 23-Jul-2024: **12.5% without indexation**.\n"
            "   - **Grandfathering Relief for Resident Individuals/HUFs**: For property acquired BEFORE 23-Jul-2024, compute tax both ways — (a) 12.5% without indexation and (b) 20% with CII indexation — and pay the **LOWER** tax (note: indexation cannot create a carry-forward capital loss).\n"
            "3. **Specified Debt Mutual Funds (Sec 50AA, bought on/after 1-Apr-2023)**: Taxed at normal applicable slab rates regardless of holding period."
        ),
        "official_url": "https://incometaxindia.gov.in/Pages/acts/income-tax-act.aspx",
    },
    {
        "id": "crypto_vda_115bbh",
        "section": "Section 115BBH & Section 194S",
        "title": "Crypto, NFTs & Virtual Digital Assets (VDA) Taxation",
        "assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
        "keywords": ["crypto", "bitcoin", "vda", "115bbh", "194s", "30%", "virtual digital asset", "loss offset"],
        "eli5": "Every profitable crypto trade is taxed at a flat 30% + 4% cess u/s 115BBH. Losses on one coin CANNOT offset gains on another coin or salary, and no Section 87A rebate applies.",
        "details": (
            "• **Flat 30% Tax (+ Surcharge & 4% Cess)** under Section 115BBH on positive VDA transfer gains.\n"
            "• **Only Cost of Acquisition Deductible**: Exchange trading fees, gas fees, or transfer expenses are NOT deductible.\n"
            "• **Strict Ring-Fencing**: Loss from one VDA transaction cannot be set off against gain from another VDA transaction, nor carried forward, nor set off against any other head of income.\n"
            "• **1% TDS u/s 194S**: Deducted by exchanges above ₹50,000 (specified persons) / ₹10,000 threshold — claimable as TDS credit in Schedule VDA (ITR-2/ITR-3)."
        ),
        "official_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "new_regime_deductions_80ccd2",
        "section": "Section 80CCD(2), Section 16(ia), Section 24(b) & Section 57(iia)",
        "title": "Deductions Allowed Even in the New Tax Regime (Hidden Tax Savers)",
        "assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
        "keywords": ["80ccd(2)", "80ccd2", "employer nps", "14%", "new regime deductions", "let out", "family pension", "standard deduction"],
        "eli5": "Even in the New Regime, you STILL get ₹75,000 Standard Deduction, up to 14% of Basic+DA via Employer Corporate NPS u/s 80CCD(2), interest on let-out property loans, and ₹25,000 family pension deduction!",
        "details": (
            "Deductions permitted in **New Tax Regime u/s 115BAC(1A)**:\n"
            "1. **Standard Deduction u/s 16(ia)**: ₹75,000 (₹50,000 in AY 2024-25).\n"
            "2. **Employer NPS Contribution u/s 80CCD(2)**: Up to **14% of Basic + DA** for ALL employees (private & government) from AY 2025-26 onwards in the New Regime (10% for private in Old Regime).\n"
            "3. **Let-Out House Property Loan Interest u/s 24(b)**: Deductible up to net rental income (inter-head loss set-off against salary is not allowed in New Regime).\n"
            "4. **Family Pension Deduction u/s 57(iia)**: ₹25,000 (up from ₹15,000) or 1/3rd of pension, whichever is lower.\n"
            "5. **Agniveer Corpus u/s 80CCH(2)** & **Sec 80JJAA**."
        ),
        "official_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "presumptive_44ada_44ad",
        "section": "Section 44ADA & Section 44AD",
        "title": "Presumptive Taxation for Freelancers, Doctors, Engineers, Designers & Small Businesses",
        "assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
        "keywords": ["44ada", "44ad", "freelancer", "consultant", "presumptive", "itr-4", "50%", "75 lakh"],
        "eli5": "Under Section 44ADA, Indian freelancers, software developers, designers, doctors, lawyers, and consultants earning up to ₹75 Lakh (with >=95% digital receipts) can declare flat 50% as profit and pay tax ONLY on that half — no expense bills or audit needed!",
        "details": (
            "• **Section 44ADA (Specified Professionals)**: Gross receipts up to ₹50L (enhanced to **₹75,00,000** when cash receipts <= 5%). Declare **50%** (or actual higher%) as taxable profit in **ITR-4 (Sugam)**. Combine with AY 2026-27 New Regime -> up to **₹24,00,000** gross freelance receipts = ₹12,00,000 taxable income = **₹0 income tax**!\n"
            "• **Section 44AD (Eligible Small Businesses)**: Turnover up to ₹2 Cr (₹3 Cr if cash <= 5%). Deemed profit **6%** on digital turnover and **8%** on cash receipts.\n"
            "• **Advance Tax Rule**: 44ADA/44AD taxpayers only need to pay 100% of Advance Tax in a single installment by **March 15** (no June/Sept/Dec installments!)."
        ),
        "official_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "revisions_and_notices_139_5_8a_154",
        "section": "Sections 139(5), 154, 139(8A) ITR-U, 143(1), 139(9), 133(6) & 148",
        "title": "Fixing Past Tax Mistakes (Revised vs Rectification vs ITR-U) & Decoding Notices",
        "assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
        "keywords": ["revised return", "139(5)", "154", "rectification", "itr-u", "139(8a)", "updated return", "notice", "143(1)", "139(9)", "148", "133(6)", "missed deduction", "wrong regime"],
        "eli5": "Made a mistake in a filed ITR? File a Revised Return u/s 139(5) before Dec 31 of the Assessment Year to switch regimes (if original was filed on time u/s 139(1)), claim missed refunds, or declare missed AIS income penalty-free. After Dec 31, file ITR-U u/s 139(8A) within 48 months to fix underreported income.",
        "details": (
            "1. **Revised Return u/s 139(5)**: Deadline **December 31 of the Assessment Year**. Can claim refunds, add missed deductions, report omitted AIS income, and switch Old <-> New regime (for non-business taxpayers if original ITR was filed within 139(1) due date).\n"
            "2. **Rectification u/s 154**: Up to 4 years from the end of the FY in which 143(1) order was passed — strictly for **mistakes apparent from record** (e.g., unmatched TDS credit now appearing in 26AS, clerical challan typo), NOT for adding fresh deductions or switching regimes.\n"
            "3. **Updated Return ITR-U u/s 139(8A)**: Extended to **48 months (4 years)** from the end of the Assessment Year by Finance Act 2025! Additional tax of 25% (within 12m), 50% (12–24m), 60% (24–36m), or 70% (36–48m) on net additional tax+interest. Cannot be used to claim a fresh refund or reduce tax liability."
        ),
        "official_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "residency_sec6_foreign_assets",
        "section": "Section 6, Schedule FA & Form 67 (DTAA)",
        "title": "NRI / RNOR / ROR Residential Status, Foreign RSUs & Black Money Act Schedule FA",
        "assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
        "keywords": ["nri", "rnor", "ror", "section 6", "residential status", "rsu", "espp", "foreign stocks", "schedule fa", "form 67", "dtaa", "182 days"],
        "eli5": "ROR residents are taxed on worldwide income AND must declare every foreign brokerage/bank account or US RSU in Schedule FA (ITR-2/3) — omitting Schedule FA carries a ₹10 Lakh Black Money Act penalty even if zero tax is due! File Form 67 to claim credit for US tax withheld.",
        "details": (
            "• **Basic Condition u/s 6(1)**: >=182 days in India in FY, OR (>=60 days in FY AND >=365 days in preceding 4 FYs). Exception: 60-day limb replaced by 182 days for Indian citizens leaving for overseas employment/crew, or visiting citizens/PIOs with Indian income <= ₹15L (120 days -> RNOR if Indian income > ₹15L).\n"
            "• **ROR vs RNOR u/s 6(6)**: Resident is RNOR if Non-Resident in 9 out of 10 preceding FYs OR in India <= 729 days during 7 preceding FYs.\n"
            "• **Schedule FA & Form 67**: Mandatory for ROR holding any foreign shares/RSUs/ESPP/bank accounts during the calendar year (Jan–Dec). File **Form 67** online before/with ITR u/s 139(1)/139(4) to claim Foreign Tax Credit (FTC) under India-US DTAA."
        ),
        "official_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "loans_and_hra_plus_homeloan",
        "section": "Sections 10(13A), 80GG, 24(b), 80E, 80EEB & 80EE/80EEA",
        "title": "Claiming BOTH Rent (HRA) & Home Loan Together + Complete Loans Tax Guide (Education, EV, Car & Personal Loans)",
        "assessment_years": ["2024-25", "2025-26", "2026-27", "2027-28"],
        "keywords": ["both hra and home loan", "rent and home loan", "car loan", "ev loan", "80eeb", "80e", "education loan", "personal loan", "gold loan", "80gg", "80ee", "80eea", "pre-construction", "renovation loan"],
        "eli5": "YES — you can 100% legally claim BOTH House Rent (HRA u/s 10(13A)) AND Home Loan Interest (Sec 24(b)) + Principal (Sec 80C) in the same year (e.g., own home in another city, far from office, or rented out)! Education loans (80E) have an uncapped 8-year interest deduction, EV loans (80EEB) get up to ₹1.5L, Personal/Gold loans get Sec 24(b) ONLY if used for home purchase/renovation (₹30k repair cap), and salaried personal petrol/diesel car loans get ₹0.",
        "details": (
            "1. **Both Rent (HRA) + Home Loan Together**: Fully permitted in Old Regime when you live in a rented home near work while owning a self-occupied/family home in another city (or let-out property, where let-out loan interest ALSO offsets rent in the New Regime!).\n"
            "2. **Rent Paid Without HRA (Sec 80GG)**: Up to ₹5,000/month (₹60,000/year; min of ₹60k, 25% of adjusted income, or Rent - 10% of income) in Old Regime ONLY if neither you, spouse, nor minor child owns a self-occupied home.\n"
            "3. **Education Loan (Sec 80E)**: 100% uncapped interest deduction for up to 8 years (Old Regime).\n"
            "4. **Car / EV Loan (Sec 80EEB vs Petrol/Diesel)**: EV loan sanctioned 2019–2023 gets up to ₹1,50,000 interest u/s 80EEB (Old Regime). Regular petrol/diesel car loans get ₹0 for salaried employees (deductible only as business expense + 15% depreciation in ITR-3; already baked into 50% deemed profit u/s 44ADA).\n"
            "5. **Personal / Gold / Top-Up Loan**: Tax law looks at **End-Use of Funds**, not loan label! Personal spend = ₹0; used for home repair/renovation = up to ₹30,000 u/s 24(b) within ₹2L Old Regime cap.\n"
            "6. **Pre-Construction Interest & 80EE/80EEA**: Pre-construction interest is deductible in 5 equal annual 20% slices from possession FY; first-time affordable home buyers get up to ₹1,50,000 extra u/s 80EE/80EEA."
        ),
        "official_url": "https://www.incometax.gov.in/iec/foportal/help/deductions-on-which-you-can-get-tax-benefit",
    },
    {
        "id": "income_tax_act_2025",
        "section": "Income-tax Act, 2025 (Effective 1 April 2026 — Tax Year 2026-27)",
        "title": "New Income-tax Act, 2025 — 'Tax Year' Replaces FY/AY Confusion",
        "assessment_years": ["2027-28"],
        "keywords": ["income tax act 2025", "new income tax bill", "tax year", "ty 2026-27", "ay 2027-28", "april 2026"],
        "eli5": "Starting April 1, 2026, India's simplified Income-tax Act, 2025 replaces the 64-year-old 1961 Act! Confusing 'Previous Year vs Assessment Year' jargon is replaced by a single 'Tax Year' (e.g., Tax Year 2026-27), while preserving the exact same ₹12L zero-tax slabs and deductions.",
        "details": (
            "• **Effective Date**: April 1, 2026 (first applicable to **Tax Year 2026-27**, equivalent to legacy AY 2027-28).\n"
            "• **Key Simplifications**: Unifies 'Financial Year' and 'Assessment Year' into one **Tax Year**; consolidates provisos and explanations into clean tabular schedules (e.g., Salary deductions, TDS tables, Exemptions); retains existing tax rates, ₹12L zero-tax rebate, ₹75,000 Standard Deduction, and Capital Gains rates."
        ),
        "official_url": "https://incometaxindia.gov.in/",
    },
]


BUILTIN_AU_PORTAL_GUIDES: List[Dict[str, Any]] = [
    {
        "id": "au_mygov_prefill",
        "title": "Download ATO Pre-Fill Report & STP Income Statement (myGov)",
        "category": "fetch_documents",
        "estimated_minutes": 3,
        "what_it_is": "ATO Pre-fill consolidates STP Tax Ready salary, bank interest, franked dividends, and HELP balance.",
        "why_needed": "Prevents ATO pre-fill variance adjustments and ensures 100% PAYG & franking credit recovery.",
        "file_formats": ["JSON", "PDF"],
        "password_hint": "No file password on downloaded myTax summary.",
        "steps": [
            {"step": 1, "action": "Sign in to myGov -> Australian Taxation Office", "portal_path": "https://my.gov.au -> ATO -> Employment -> Income statements", "tip": "Wait for 'Tax ready' STP status."},
        ],
    }
]

BUILTIN_US_PORTAL_GUIDES: List[Dict[str, Any]] = [
    {
        "id": "us_irs_transcript_download",
        "title": "Download IRS Wage & Income Transcript via ID.me Online Account",
        "category": "fetch_documents",
        "estimated_minutes": 4,
        "what_it_is": "IRS Wage & Income Transcript shows every W-2, 1099-NEC, 1099-INT, 1099-DIV, and 1099-B filed under your SSN.",
        "why_needed": "Prevents IRS CP2000 Automated Underreporter mismatch notices.",
        "file_formats": ["JSON", "PDF"],
        "password_hint": "No file password; authenticated via ID.me.",
        "steps": [
            {"step": 1, "action": "Sign in to IRS Online Account via ID.me", "portal_path": "https://www.irs.gov/individuals/get-transcript", "tip": "Download both Wage & Income and Account Transcripts."},
        ],
    }
]

BUILTIN_AU_KB_ENTRIES: List[Dict[str, Any]] = [
    {
        "id": "au_stage3_resident_rates_builtin",
        "section": "Income Tax Rates Act 1986 Sch 7 Part I (Stage 3)",
        "title": "Australian Resident Stage 3 Tax Brackets & Medicare Levy",
        "assessment_years": ["2024-25", "2025-26"],
        "keywords": ["stage 3", "resident", "18200", "45000", "135000", "190000", "medicare levy", "2%", "mls", "ato"],
        "eli5": "Australian tax residents get $0–$18,200 tax-free, 16% ($18,201–$45,000), 30% ($45,001–$135,000), 37% ($135,001–$190,000), and 45% ($190,001+), plus a 2% Medicare Levy (and 1.0%–1.5% MLS above $101,000 single without private hospital cover).",
        "details": "Stage 3 tax cuts apply in FY 2024-25 and FY 2025-26. LITO provides up to $700 offset ($37,500–$66,667).",
        "official_url": "https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents",
    },
]

BUILTIN_US_KB_ENTRIES: List[Dict[str, Any]] = [
    {
        "id": "us_qbi_199a_builtin",
        "section": "IRC § 199A & Form 1040 (OBBBA)",
        "title": "US QBI Section 199A 20% Deduction & Federal Form 1040 Rules",
        "assessment_years": ["2025", "2026"],
        "keywords": ["qbi", "199a", "20%", "form 1040", "schedule c", "s-corp", "irs", "401k", "salt"],
        "eli5": "IRC § 199A lets eligible sole proprietors, partnerships, and S-Corp owners deduct up to 20% of Qualified Business Income (capped at 20% of taxable income before QBI minus net capital gain) on Form 1040.",
        "details": "Full 20% deduction applies below $197,300 Single / $394,600 MFJ (TY 2025) and $201,750 Single / $403,500 MFJ (TY 2026).",
        "official_url": "https://www.irs.gov/newsroom/qualified-business-income-deduction",
    },
]


def _norm_persona_id(val: str) -> str:
    return val.strip().lower().replace("_", "-")


def _normalize_persona(
    raw: Dict[str, Any],
    fallback_by_id: Dict[str, Dict[str, Any]],
    country_hint: str = "IN",
) -> Dict[str, Any]:
    """Merge disk persona with canonical API keys across AU, IN, and US."""
    cc = _normalize_country(raw.get("country") or country_hint, default=country_hint)
    country_dir = COUNTRY_DIRS.get(cc, TAX_DATA_IN_DIR)

    raw_id = str(raw.get("id") or raw.get("persona_id") or raw.get("name", "")).strip().lower()
    matched_key = None
    if cc == "IN":
        if raw_id in fallback_by_id:
            matched_key = raw_id
        else:
            name_lower = str(raw.get("name", "")).lower()
            for k in ("priya", "riya", "aarav", "rohan"):
                if raw_id.startswith(k) or name_lower.startswith(k):
                    matched_key = k
                    break

    base = dict(fallback_by_id[matched_key]) if matched_key and matched_key in fallback_by_id else {}
    merged = {**base, **raw}
    if matched_key:
        merged["id"] = matched_key

    merged["country"] = cc
    default_yr = "2025-26" if cc == "AU" else ("2025" if cc == "US" else "2026-27")
    merged["assessment_year"] = str(
        merged.get("assessment_year")
        or merged.get("financial_year")
        or merged.get("tax_year")
        or base.get("assessment_year")
        or default_yr
    )
    default_form = (
        "Form 1040"
        if cc == "US"
        else ("Individual Tax Return (myTax)" if cc == "AU" else "ITR-1")
    )
    merged["recommended_itr"] = str(
        merged.get("recommended_itr")
        or merged.get("recommended_form")
        or base.get("recommended_itr")
        or default_form
    )
    merged.setdefault("mode", base.get("mode", "filing"))
    merged.setdefault("badge", base.get("badge", merged.get("role", "Taxpayer Persona")))
    merged.setdefault("tagline", base.get("tagline", merged.get("description", "")))
    merged.setdefault("life_situations", base.get("life_situations", ["salary"]))
    if "tax_input" not in merged or not isinstance(merged["tax_input"], dict):
        merged["tax_input"] = dict(base.get("tax_input") or {})
    else:
        merged["tax_input"] = dict(merged["tax_input"])

    ti = merged["tax_input"]
    ti.setdefault("country", cc)
    ti.setdefault("assessment_year", merged["assessment_year"])
    if isinstance(ti.get("deductions"), dict):
        ti_ded = dict(ti["deductions"])
        ti_ded.setdefault("us_itemized_deductions", 0)
        ti["deductions"] = ti_ded

    if merged["mode"] == "audit":
        if "audit_input" not in merged or not isinstance(merged["audit_input"], dict):
            merged["audit_input"] = dict(base.get("audit_input") or {})
        else:
            merged["audit_input"] = dict(merged["audit_input"])
        ai = merged["audit_input"]
        if isinstance(ai.get("filed_itr"), dict):
            fi = dict(ai["filed_itr"])
            if isinstance(fi.get("claimed_deductions"), dict):
                cd = dict(fi["claimed_deductions"])
                if "sec_80d" in cd and "sec_80d_self" not in cd:
                    cd["sec_80d_self"] = cd.pop("sec_80d")
                    cd.setdefault("sec_80d_parents", 0)
                fi["claimed_deductions"] = cd
            ai["filed_itr"] = fi

    # Hydrate sample documents from tax_data/{cc}/sample_documents if referenced by path
    sample_docs = merged.get("sample_documents")
    if sample_docs is None:
        sample_docs = base.get("sample_documents", [])
    hydrated_docs: List[Dict[str, Any]] = []
    for idx, doc in enumerate(sample_docs):
        if isinstance(doc, str):
            doc_path = country_dir / doc
            if not doc_path.exists():
                doc_path = country_dir / "sample_documents" / Path(doc).name
            entry: Dict[str, Any] = {
                "id": f"{merged['id']}_doc_{idx+1}",
                "filename": Path(doc).name,
                "doc_type": "document",
                "title": Path(doc).name,
            }
            if doc_path.exists() and doc_path.is_file():
                text = doc_path.read_text(encoding="utf-8", errors="replace")
                if doc_path.suffix.lower() == ".json":
                    try:
                        entry["raw_json"] = json.loads(text)
                    except Exception:
                        entry["raw_content"] = text
                else:
                    entry["raw_content"] = text
            hydrated_docs.append(entry)
        elif isinstance(doc, dict):
            dcopy = dict(doc)
            rel_path = dcopy.get("path") or dcopy.get("file") or dcopy.get("filename")
            if rel_path and "raw_content" not in dcopy and "raw_json" not in dcopy:
                candidate = PROJECT_ROOT / str(rel_path)
                if not candidate.exists():
                    candidate = country_dir / str(rel_path)
                if not candidate.exists():
                    candidate = country_dir / "sample_documents" / Path(str(rel_path)).name
                if candidate.exists() and candidate.is_file():
                    text = candidate.read_text(encoding="utf-8", errors="replace")
                    if candidate.suffix.lower() == ".json":
                        try:
                            dcopy["raw_json"] = json.loads(text)
                        except Exception:
                            dcopy["raw_content"] = text
                    else:
                        dcopy["raw_content"] = text
            hydrated_docs.append(dcopy)
    if not hydrated_docs and cc == "IN" and base.get("sample_documents"):
        hydrated_docs = list(base["sample_documents"])
    merged["sample_documents"] = hydrated_docs
    return merged


def _load_country_personas(cc: str, fallback_by_id: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    country_dir = COUNTRY_DIRS.get(cc, TAX_DATA_IN_DIR)
    disk_data = _read_json_cached(country_dir / "demo_personas.json")

    raw_list: List[Dict[str, Any]] = []
    if isinstance(disk_data, list):
        raw_list = [x for x in disk_data if isinstance(x, dict)]
    elif isinstance(disk_data, dict):
        if isinstance(disk_data.get("personas"), list):
            raw_list = [x for x in disk_data["personas"] if isinstance(x, dict)]
        else:
            raw_list = [
                {"id": k, **v} for k, v in disk_data.items() if isinstance(v, dict)
            ]

    if raw_list:
        personas = [_normalize_persona(item, fallback_by_id, country_hint=cc) for item in raw_list]
        if cc == "IN":
            seen_ids = {p["id"] for p in personas}
            for fb in BUILTIN_PERSONAS:
                if fb["id"] not in seen_ids:
                    personas.append(_normalize_persona(fb, fallback_by_id, country_hint="IN"))
        return personas

    if cc == "IN":
        return [_normalize_persona(fb, fallback_by_id, country_hint="IN") for fb in BUILTIN_PERSONAS]
    return []


def load_personas(include_raw_docs: bool = False, country: Optional[str] = None) -> List[Dict[str, Any]]:
    """Load demo personas across AU, IN, and US (or filtered to a single validated country)."""
    fallback_by_id = {p["id"]: p for p in BUILTIN_PERSONAS}
    if country is not None and str(country).strip():
        target_countries = [_normalize_country(country)]
    else:
        target_countries = ["IN", "AU", "US"]

    personas: List[Dict[str, Any]] = []
    for cc in target_countries:
        personas.extend(_load_country_personas(cc, fallback_by_id))

    if not include_raw_docs:
        trimmed: List[Dict[str, Any]] = []
        for p in personas:
            pcopy = dict(p)
            pcopy["sample_documents"] = [
                {
                    k: v
                    for k, v in doc.items()
                    if k not in ("raw_content", "raw_json")
                }
                for doc in p.get("sample_documents", [])
            ]
            trimmed.append(pcopy)
        return trimmed
    return personas


def get_persona_by_id(persona_id: str) -> Optional[Dict[str, Any]]:
    """Find a persona by exact ID, slug, or name prefix (normalizing `_` and `-` identically)."""
    needle = _norm_persona_id(persona_id)
    if not needle:
        return None
    personas = load_personas(include_raw_docs=True)
    # 1. Exact normalized match
    for p in personas:
        pid = _norm_persona_id(str(p.get("id", "")))
        slug = _norm_persona_id(str(p.get("slug", "")))
        name_slug = _norm_persona_id(str(p.get("name", "")).replace(" ", "-"))
        if needle in (pid, slug, name_slug):
            return p
    # 2. Prefix match
    for p in personas:
        pid = _norm_persona_id(str(p.get("id", "")))
        if pid and (needle.startswith(pid) or pid.startswith(needle)):
            return p
    return None


def load_portal_guides(country: str = "IN") -> Dict[str, Any]:
    """Load official portal guides from tax_data/{cc}/portal_guides.json with country-specific fallbacks."""
    cc = _normalize_country(country, default="IN")
    country_dir = COUNTRY_DIRS.get(cc, TAX_DATA_IN_DIR)
    disk_data = _read_json_cached(country_dir / "portal_guides.json")

    default_portal = (
        "https://my.gov.au"
        if cc == "AU"
        else ("https://www.irs.gov/payments/your-online-account" if cc == "US" else "https://eportal.incometax.gov.in")
    )
    default_pw_hint = (
        "No file password on ATO myTax exports."
        if cc == "AU"
        else ("Authenticated via ID.me; no PDF password." if cc == "US" else "Lowercase PAN + DDMMYYYY (if protected PDF)")
    )
    default_why = (
        "Required for accurate ATO pre-fill reconciliation and lodgment."
        if cc == "AU"
        else ("Required for IRS Wage & Income Transcript reconciliation and e-filing." if cc == "US" else "Required for accurate tax filing & AIS reconciliation.")
    )

    guides: List[Dict[str, Any]] = []
    if isinstance(disk_data, list):
        guides = [g for g in disk_data if isinstance(g, dict)]
    elif isinstance(disk_data, dict):
        if isinstance(disk_data.get("guides"), list):
            guides = [g for g in disk_data["guides"] if isinstance(g, dict)]
        elif isinstance(disk_data.get("workflows"), list):
            guides = [g for g in disk_data["workflows"] if isinstance(g, dict)]

    if not guides:
        guides = (
            BUILTIN_AU_PORTAL_GUIDES
            if cc == "AU"
            else (BUILTIN_US_PORTAL_GUIDES if cc == "US" else BUILTIN_PORTAL_GUIDES)
        )
    else:
        normalized_guides: List[Dict[str, Any]] = []
        for idx, g in enumerate(guides):
            gcopy = dict(g)
            gcopy.setdefault("id", f"{cc.lower()}_guide_{idx+1}")
            gcopy.setdefault("title", gcopy.get("name", f"Portal Guide {idx+1}"))
            gcopy.setdefault("category", "fetch_documents")
            gcopy.setdefault("estimated_minutes", 3)
            gcopy.setdefault("what_it_is", gcopy.get("description", gcopy.get("summary", "")))
            gcopy.setdefault("why_needed", gcopy.get("purpose", default_why))
            gcopy.setdefault("file_formats", gcopy.get("formats", ["PDF", "JSON"]))
            gcopy.setdefault("password_hint", gcopy.get("password_rule", default_pw_hint))
            raw_steps = gcopy.get("steps", [])
            norm_steps: List[Dict[str, Any]] = []
            for s_idx, s in enumerate(raw_steps):
                if isinstance(s, str):
                    norm_steps.append({"step": s_idx + 1, "action": s, "portal_path": default_portal, "tip": ""})
                elif isinstance(s, dict):
                    norm_steps.append({
                        "step": s.get("step", s_idx + 1),
                        "action": s.get("action") or s.get("title") or s.get("instruction", ""),
                        "portal_path": s.get("portal_path") or s.get("ui_location") or s.get("navigation") or s.get("path", default_portal),
                        "tip": s.get("tip") or s.get("pro_tip") or s.get("note") or s.get("detail", ""),
                    })
            gcopy["steps"] = norm_steps
            normalized_guides.append(gcopy)
        guides = normalized_guides

    extra_meta: Dict[str, Any] = {}
    if isinstance(disk_data, dict):
        for k in ("portal_name", "portal_url", "business_portal_url", "ais_portal_url", "prerequisites", "password_cheat_sheet", "e_verification_methods"):
            if k in disk_data:
                extra_meta[k] = disk_data[k]

    res: Dict[str, Any] = {
        "country": cc,
        "portal_url": extra_meta.pop("portal_url", default_portal),
        **extra_meta,
        "guides": guides,
    }
    if cc == "IN":
        res.setdefault("ais_portal_url", "https://ais.insight.gov.in")
    return res


def load_notice_profiles(country: str = "IN") -> List[Dict[str, Any]]:
    """Load structured notice definitions from tax_data/{cc}/tax_knowledge_base.json['notices']."""
    cc = _normalize_country(country, default="IN")
    country_dir = COUNTRY_DIRS.get(cc, TAX_DATA_IN_DIR)
    disk_data = _read_json_cached(country_dir / "tax_knowledge_base.json")
    if isinstance(disk_data, dict) and isinstance(disk_data.get("notices"), list):
        return [n for n in disk_data["notices"] if isinstance(n, dict)]
    return []


def load_tax_knowledge_base(country: str = "IN") -> Tuple[List[Dict[str, Any]], bool]:
    """Load structured tax knowledge base entries from tax_data/{cc}/tax_knowledge_base.json + fallbacks."""
    cc = _normalize_country(country, default="IN")
    country_dir = COUNTRY_DIRS.get(cc, TAX_DATA_IN_DIR)
    disk_data = _read_json_cached(country_dir / "tax_knowledge_base.json")
    default_url = (
        "https://www.ato.gov.au/"
        if cc == "AU"
        else ("https://www.irs.gov/" if cc == "US" else "https://www.incometax.gov.in/")
    )

    entries: List[Dict[str, Any]] = []
    from_disk = False

    if isinstance(disk_data, list):
        entries = [x for x in disk_data if isinstance(x, dict)]
        from_disk = bool(entries)
    elif isinstance(disk_data, dict):
        from_disk = True
        for key in ("sections", "entries", "topics", "rules", "knowledge_base"):
            if isinstance(disk_data.get(key), list):
                entries.extend([x for x in disk_data[key] if isinstance(x, dict)])

        for form_item in disk_data.get("itr_forms") or []:
            if isinstance(form_item, dict):
                entries.append({
                    "id": f"itr_{form_item.get('form', '')}",
                    "section": str(form_item.get("form") or "ITR Form Eligibility"),
                    "title": f"{form_item.get('form', 'ITR')} — Who Can File & Disqualifiers",
                    "keywords": [str(form_item.get("form", "")).lower(), "which itr", "itr form", "eligibility"],
                    "eli5": str(form_item.get("who_can_file") or ""),
                    "details": "Disqualifiers:\n• " + "\n• ".join(str(d) for d in (form_item.get("disqualifiers") or [])),
                    "official_url": form_item.get("official_url", default_url),
                })

        for ent_item in disk_data.get("entity_types") or []:
            if isinstance(ent_item, dict):
                ent_id = str(ent_item.get("entity_type") or ent_item.get("label") or "entity")
                entries.append({
                    "id": f"entity_{cc.lower()}_{ent_id}",
                    "section": str(ent_item.get("tax_form") or ent_item.get("label") or ent_id),
                    "title": str(ent_item.get("label") or ent_id),
                    "keywords": [ent_id.lower(), str(ent_item.get("tax_form") or "").lower(), "entity"],
                    "eli5": str(ent_item.get("tax_rate_summary") or ""),
                    "details": str(ent_item.get("tax_rate_summary") or ""),
                    "official_url": ent_item.get("official_url", default_url),
                })

        for n_item in disk_data.get("notices") or []:
            if isinstance(n_item, dict) and n_item.get("title"):
                code = str(n_item.get("code") or n_item.get("section") or "")
                what_list = n_item.get("what_to_do") or []
                entries.append({
                    "id": f"notice_{cc.lower()}_{code.lower()}",
                    "section": str(n_item.get("section") or code or "Tax Notice"),
                    "title": str(n_item.get("title")),
                    "keywords": [code.lower(), str(n_item.get("section") or "").lower(), "notice"],
                    "eli5": str(n_item.get("why_you_got_it") or ""),
                    "details": str(n_item.get("why_you_got_it") or "") + ("\n• " + "\n• ".join(str(w) for w in what_list) if what_list else ""),
                    "official_url": n_item.get("official_url", default_url),
                })

        for faq_idx, faq_item in enumerate(disk_data.get("faqs") or []):
            if isinstance(faq_item, dict) and faq_item.get("question"):
                entries.append({
                    "id": f"faq_{cc.lower()}_{faq_idx+1}",
                    "section": ", ".join(str(s) for s in (faq_item.get("related_sections") or [f"{cc} Tax Law"])),
                    "title": str(faq_item["question"]),
                    "question": str(faq_item["question"]),
                    "answer": str(faq_item.get("answer") or ""),
                    "keywords": [str(faq_item["question"]).lower()],
                    "eli5": str(faq_item.get("answer") or ""),
                    "details": str(faq_item.get("answer") or ""),
                    "official_url": default_url,
                })

        if not entries:
            for k, v in disk_data.items():
                if isinstance(v, dict) and k != "cii_table":
                    entries.append({"id": k, "section": v.get("section", k), **v})

    # Merge country-appropriate built-in fallback entries
    builtin_list = (
        BUILTIN_AU_KB_ENTRIES
        if cc == "AU"
        else (BUILTIN_US_KB_ENTRIES if cc == "US" else BUILTIN_TAX_KNOWLEDGE_BASE)
    )
    merged = list(entries)
    existing_ids = {str(e.get("id", "")) for e in merged}
    for builtin in builtin_list:
        if builtin["id"] not in existing_ids:
            merged.append(builtin)

    return merged, from_disk or bool(merged)
