# TaxFiler — Multi-Country Tax Filing, Past Return Auditor & Optimizer (India · Australia · USA)

**Live Web App:** [https://taxfiler-901348949522.asia-south1.run.app](https://taxfiler-901348949522.asia-south1.run.app)  
**GitHub Repository:** [https://github.com/ausanyal/TaxFiler](https://github.com/ausanyal/TaxFiler)

**What TaxFiler does in plain English:**  
Filing taxes or checking whether your past return was accurate shouldn't require decoding dense tax statutes or trusting black-box LLM math. **TaxFiler** runs a **100% deterministic statutory tax engine** across **India (`IN`), Australia (`AU`), and the United States (`US`)**—covering both **Individuals** and **Businesses**—paired with automated document scanning (including native AES-256 decryption of Indian CBDT `AIS.json`), forensic past-return auditing, interactive tax-saving simulators, and a live statutory Tax Law Copilot.

---

## Quick Start: Pick Your Country in One Click

Open [TaxFiler](https://taxfiler-901348949522.asia-south1.run.app) and click your jurisdiction in the top navigation bar:
- **`IN · India`** — `AY 2024-25` through `AY 2027-28` (`ITR-1` to `ITR-6`, Old vs. New Regime, Sec 87A + Marginal Relief, AIS/26AS Audit, Presumptive `44AD`/`44ADA`, Partnership/LLP, Domestic Companies `115BAA`/`115BAB`).
- **`AU · Australia`** — `FY 2024-25` & `FY 2025-26` (ATO Stage 3 cuts, LITO, Medicare Levy & Surcharge, marginal HELP/HECS, 50% CGT discount, franking credits, Super caps & carry-forward, Sole Trader `SBITO`/`IAWO`, `25%` Base Rate Entity Pty Ltd & Division 7A).
- **`US · USA`** — `TY 2025` & `TY 2026` including OBBBA (Form `1040` Standard vs. Itemized `$40k` SALT cap, `401(k)`/HSA/IRA, Schedule C/SE & `20%` QBI § 199A, Partnership `1065`, S-Corp `1120-S`, C-Corp `1120` & IRS `CP2000` Transcript Audit).

Want to try the app immediately without typing your own numbers? Click any **1-Click Demo Persona** pill under the navigation bar to explore a realistic pre-loaded scenario for your country.

---

## Country-by-Country New User Guide

### 1. India (`IN · India`) — Salaried, Investors, Freelancers & Companies

![TaxFiler India — Guided Filing Wizard, Old vs. New Regime Showdown & Demo Personas](docs/screenshots/01-india-wizard.png)

1. **Select `IN · India` & Assessment Year** (`AY 2026-27` / `FY 2025-26` default, with full support for `AY 2024-25`, `AY 2025-26` pre/post-July 23 2024 CG split, and `AY 2027-28`).
2. **Choose Your Entity & Life Situations (Step 1):** Pick `Individual / Salaried (ITR-1/ITR-2)`, `Sole Prop / 44ADA / 44AD (ITR-3/ITR-4)`, `Partnership / LLP (ITR-5)`, or `Domestic Company (ITR-6 · 115BAA/115BAB)`. You can select **both Rent (HRA / 80GG) and Home Loan (Sec 24(b) + 80C)** simultaneously, plus Education (`80E`), EV (`80EEB`), and Renovation loans.
3. **Upload Your Documents (Step 2 — Zero Manual Typing):**
   - Drop your **Form 16 (Part A & B)**, **AIS (`AIS.json` or `AIS.pdf`)**, **Form 26AS (TRACES PDF or `.txt`)**, **Past Filed ITR JSON**, or **Broker Tax P&L CSV**.
   - **Native Encrypted `AIS.json` Support:** Files downloaded as *`Annual Information Statement (AIS) - JSON (for AIS Utility)`* from `ais.insight.gov.in` are AES-256 encrypted by CBDT (so they look like gibberish in Notepad). Just enter your standard **`lowercase PAN + DDMMYYYY`** password once in TaxFiler's unlock bar — TaxFiler decrypts `AIS.json`, `AIS.pdf`, `143(1)`, and `Form 26AS` (`DDMMYYYY`) automatically!
4. **Compare Old vs. New Regime & Export Portal JSON (Step 5):** Watch the **Live IN Tax Meter** update in real time with exact ₹ slabs, Sec 87A ₹60,000 rebate + Marginal Relief, surcharge caps, and **1-click Portal-Ready ITR JSON export**.

---

### 2. Australia (`AU · Australia`) — myTax Individuals, Sole Traders & Pty Ltd Companies

![TaxFiler Australia — ATO Stage 3 Guided Filing Wizard, Entity Switcher & Live AU Tax Meter](docs/screenshots/02-australia-wizard.png)

1. **Select `AU · Australia` & Financial Year** (`FY 2025-26` Stage 3 · Marginal HELP · `12%` SG, or `FY 2024-25`).
2. **Try a 1-Click AU Persona or Pick Your Entity (Step 1):**
   - **`Individual / Employee (myTax · Stage 3)`** — e.g. *Maya — Individual + Audit*: computes Stage 3 resident brackets, LITO, `2%` Medicare Levy & Medicare Levy Surcharge (MLS), marginal HELP/HECS repayment, `50%` CGT discount, franking credit gross-up, WFH fixed rate (`70c/hr`), car cents-per-km, and concessional Super caps + carry-forward.
   - **`Sole Trader (ABN · SBITO 16% + IAWO)`** — e.g. *Liam — Sole Trader*: tracks ABN business revenue/expenses, GST/BAS obligations, `16%` Small Business Income Tax Offset (up to `A$1,000`), and `A$20,000` Instant Asset Write-Off.
   - **`Pty Ltd Company (25% BRE / 30% NAT 0656)`** — e.g. *Acme — Pty Ltd*: evaluates Base Rate Entity (`25%` vs `30%`) eligibility, franking account credits, and Division 7A loan compliance.
   - **`Partnership / Trust`** — flow-through net income distribution schedules.
3. **Upload ATO Pre-Fill / PAYG / BAS / NoA (Step 2):** Drop your ATO myGov Pre-Fill JSON, PAYG summary, BAS CSV, or Notice of Assessment to auto-fill and cross-check every dollar.

---

### 3. United States (`US · USA`) — Form 1040, Schedule C, Partnerships, S-Corp & C-Corp

![TaxFiler USA — Form 1040 / Schedule C / 1120-S OBBBA Wizard & Live Standard vs. Itemized Meter](docs/screenshots/03-usa-wizard.png)

1. **Select `US · USA` & Tax Year** (`TY 2025` or `TY 2026` with OBBBA `$40,000` SALT cap, `100%` bonus depreciation, and updated SSA OASDI wage bases).
2. **Try a 1-Click US Persona or Pick Your Entity (Step 1):**
   - **`Individual (W-2 / 1099 · Form 1040)`** & **`Sole Proprietor (Schedule C + SE + QBI)`** — e.g. *Alex — Form 1040 + Sch C*: compares **Standard vs. Itemized (Schedule A)** live, computes Self-Employment tax + 50% SE deduction, `20%` § 199A QBI deduction, `401(k)` / HSA / IRA shields, Net Investment Income Tax (`3.8%` NIIT), Child Tax Credit, and EITC.
   - **`S-Corp (Form 1120-S · Officer W-2 + K-1)`** — e.g. *Summit — S-Corp 1120-S*: models reasonable officer salary vs. K-1 pass-through distributions and payroll tax savings.
   - **`Partnership / LLC (Form 1065 + K-1)`** & **`C-Corp (Form 1120)`**: models 21% flat corporate tax, IRC § 274(n) 50% meals disallowance, and K-1 allocations.
3. **Upload W-2, 1099-NEC, 1120-S CSV, or IRS Wage & Income Transcript (Step 2):** Auto-extract income, federal withholding, and run a `CP2000` underreporter check.

---

### 4. Forensic Past Tax Return Auditor ("Did I File Correctly?")

![TaxFiler Forensic Past Return Auditor — 4-Slot Uploader with Inline How-to-Get Helpers & Health Score](docs/screenshots/04-past-auditor.png)

Switch to **`Audit Past Taxes`** to cross-examine any previously filed return against official government records (**AIS / Form 26AS / Form 16** in India, **ATO Pre-Fill / NoA** in Australia, or **IRS Wage & Income Transcript / CP2000** in the US):
- **Inline `? How to get` Helper on Every Card:** Don't know where to find Form 26AS, AIS, Past ITR JSON, or an ex-employer's Form 16? Click **`? How to get`** on any upload slot for exact click-by-click portal instructions, password rules, FY-vs-AY matchers, and a **1-click copyable HR Form 16 request email**.
- **0–100 Filing Health Score & Reconciliation Matrix:** Surfaces exact rupee/dollar discrepancies (e.g., omitted FD interest, unclaimed TDS, wrong regime, or missed `80CCD(2)` / Super / QBI deductions) with statutory citations and the exact remediation path (`Sec 139(5)` Revised Return, `Sec 154` Rectification, `ITR-U`, ATO Amendment, or IRS `Form 1040-X`).

---

### 5. Tax Optimizer & What-If Simulators + Notice Decoder + Live Tax Law Copilot

![TaxFiler Tax Optimizer & Simulators — Interactive What-If Sliders & Ranked Action Cards](docs/screenshots/05-optimizer-studio.png)

- **Tax Optimizer & Simulators:** Drag real-time **What-If sliders** (`80C`, `80D`, `80CCD(1B)`, `80CCD(2)` Employer NPS in India; Personal Super, WFH, DGR, IAWO, Private Hospital Cover MLS shield in Australia; `401(k)`, HSA, IRA, Itemized deductions in the US) to quantify exact annual tax savings, capital gains harvesting headroom, and residency (`Sec 6` ROR/RNOR/NRI, ATO Residency, IRS Substantial Presence Test).
- **Notice Decoder:** Paste or upload any government notice (`Sec 143(1)`, `139(9)`, `133(6)`, `148`, `245`, ATO Notice of Assessment / Review, IRS `CP2000` / `CP14`) for a plain-English translation, urgency deadline, and response checklist.
- **Live Tax Law Copilot:** Ask any tax question grounded in our curated statutory corpus (`tax_data/{au,in,us}/tax_knowledge_base.json`) with exact Section/Rule citations and optional live web grounding.

---

## Architecture & Repository Structure

```text
TaxFiler/
├── tax_engine/                 # 100% deterministic multi-country Python tax engine
│   ├── __init__.py             # Country dispatcher (calculate, audit, optimize, export_itr_json)
│   ├── schemas.py              # Multi-country individual & business input/output schemas
│   └── countries/
│       ├── au/                 # Australia ATO engine (FY 2024-25 & FY 2025-26)
│       ├── in/                 # India Income Tax engine (AY 2024-25 .. AY 2027-28)
│       └── us/                 # US IRS Federal engine (TY 2025 & TY 2026 incl. OBBBA)
├── tax_data/
│   ├── au/                     # ATO statutory KB, portal guides, personas & sample docs
│   ├── in/                     # CBDT statutory KB, portal guides, personas & sample docs
│   └── us/                     # IRS statutory KB, portal guides, personas & sample docs
├── backend/                    # FastAPI server, AES-256 AIS/PDF scanner, notice decoder & SPA host
├── frontend/                   # React 19 + TypeScript 5.6 + Vite + Tailwind CSS SPA
├── tests/                      # 189/189 unit, backend, worked-example & TS/schema tests
├── docs/screenshots/           # Live 1440x900 walkthrough screenshots for AU, IN & US
├── Dockerfile                  # Multi-stage build (Node 20 Alpine -> Python 3.12 Slim on :8080)
└── cloudbuild.yaml             # Google Cloud Build -> Artifact Registry -> Cloud Run pipeline
```

---

## Local Development & Testing

```bash
# 1. Install Python dependencies
python3 -m pip install -r backend/requirements.txt

# 2. Run all 189 verification tests (Tax Engine + Backend + Worked Examples + TS/Schema)
python3 tests/test_tax_engine.py
python3 -m unittest tests/test_backend.py tests/test_e2e_integration.py
python3 -m unittest tests/test_e2e_worked_examples.py tests/test_schema_and_ts_alignment.py

# 3. Start locally on http://127.0.0.1:8080
PYTHONPATH=. PORT=8080 uvicorn backend.main:app --host 0.0.0.0 --port 8080
```

*(Optional)* Set `export GEMINI_API_KEY="your-api-key"` to enable Gemini 2.5 Flash multimodal vision OCR and Google Search-grounded copilot responses. Every statutory calculation, AES-256 `AIS.json` / PDF parser, auditor, and optimizer works **100% deterministically offline** without an API key.

---

## Google Cloud Run Auto-Deploy

- **GCP Project:** `taxfiler-516011` · **Region:** `asia-south1` · **Service:** `taxfiler`
- **Live URL:** [https://taxfiler-901348949522.asia-south1.run.app](https://taxfiler-901348949522.asia-south1.run.app)
- Every push to `main` automatically runs `Dockerfile` Stage 1 (`tsc --noEmit && vite build`) + Stage 2 (`python:3.12-slim`) via Google Cloud Build and rolls out a fresh Cloud Run revision.

---

## Disclaimer

TaxFiler is an educational, deterministic tax computation, and self-audit preparation tool. Always verify your final return figures on your official government portal (`eportal.incometax.gov.in`, `my.gov.au` / ATO, or `irs.gov`) or consult a licensed Chartered Accountant, Registered Tax Agent, or CPA for complex cross-border or scrutiny matters.
