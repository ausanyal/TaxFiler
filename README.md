# TaxFiler — Intelligent Multi-Country Tax Filing, Past Return Auditor & Tax Optimizer

**TaxFiler** is a deterministic, beginner-friendly tax preparation, past-return auditing, and proactive tax optimization platform built **India-first** (`ITR-1`, `ITR-2`, `ITR-3`, `ITR-4` across `AY 2024-25` to `TY 2026-27 / AY 2027-28`) with an extensible **multi-country adapter architecture** including an interactive **USA (`Form 1040`)** preview.

Every rupee and dollar calculation is executed by a **100% deterministic statutory tax engine** (`tax_engine/`)—never approximated by an LLM—paired with deterministic PDF/JSON/CSV document parsers, optional **Gemini 2.5 Flash** multimodal extraction, and a **live internet-grounded Tax Law Copilot**.

- **GitHub Repository:** [`https://github.com/ausanyal/TaxFiler`](https://github.com/ausanyal/TaxFiler)
- **Cloud Run Service:** `taxfiler` (`project: taxfiler-516011`, `region: asia-south1`)

---

## Key Capabilities

### 1. Guided Tax Filing Wizard (Noob-First + Expert Quick-Edit)
- **Life-Situation Interview:** Plain-English onboarding covering Salary, HRA, Home Loans, Stocks/Mutual Funds, Crypto/VDAs, Freelance/Consulting (`44ADA`/`44AD`), Foreign RSUs, and Senior Citizen Parents.
- **Assessment Year Coverage:**
  - **AY 2026-27 (FY 2025-26, Default):** Full Finance Act 2025 slabs (`0–4–8–12–16–20–24L`), `₹75,000` New Regime standard deduction, **`₹60,000` Section 87A rebate** (zero slab tax up to `₹12,00,000` taxable / `₹12,75,000` salaried gross), and **exact Marginal Relief** above `₹12,00,000`.
  - **AY 2025-26 (FY 2024-25):** Pre- vs. Post-**July 23, 2024** Capital Gains transition (`111A` STCG `15% -> 20%`, `112A` LTCG `10% -> 12.5%` with `₹1.25L` exemption, and resident real-estate indexation grandfathering `12.5% without CII` vs `20% with CII`).
  - **AY 2024-25 (FY 2023-24)** & **TY 2026-27 / AY 2027-28 (Income-tax Act, 2025 transition).**
- **Special Rate Isolation & Statutory Edge Cases:** Enforces statutory exclusion of `Sec 111A` / `112A` equity gains from `Sec 87A` rebate, flat `30%` VDA/Crypto tax (`Sec 115BBH`) with strict loss ring-fencing, surcharge marginal relief (`₹50L` / `₹1Cr` / `₹2Cr` / `₹5Cr` with `25%` cap in New Regime and `15%` cap on `111A`/`112A`/dividends), and `Sec 234A/B/C/F` interest & fees.
- **Old vs. New Regime Showdown & Portal Export:** Side-by-side rupee waterfall, automatic `ITR-1` / `ITR-2` / `ITR-3` / `ITR-4` form selection with disqualifier checks, **1-click Portal-Ready ITR JSON export**, and a 5-step Aadhaar OTP e-Verification checklist.

### 2. Past Tax Return Auditor ("Did I File Correctly?")
- Reconciles **Filed ITR JSON/PDF**, **Form 16**, **AIS/TIS**, and **Form 26AS** to compute a **Filing Health Score (0–100)**.
- Catches unreported savings/FD interest or dividends in AIS, unclaimed TDS credits in 26AS, suboptimal regime selection, and missed New Regime deductions (`Sec 80CCD(2)` 14% employer NPS) or Senior Citizen parent health insurance (`Sec 80D`).
- Prescribes the exact statutory remediation path: **Revised Return (`Sec 139(5)`)**, **Rectification (`Sec 154`)**, or **Updated Return (`Sec 139(8A)` ITR-U)** with deadline and additional-tax math.

### 3. Proactive Tax Optimizer & Simulators
- **What-If Deduction Sliders:** Real-time `₹` tax savings across `80C`, `80D`, `80CCD(1B)`, and `80CCD(2)` Employer NPS, plus Old-Regime break-even deduction thresholds.
- **Capital Gains & Tax-Loss Harvesting:** Computes remaining `₹1,25,000` tax-free `Sec 112A` LTCG headroom and STCL/LTCL set-off opportunities.
- **NRI / RNOR Residential Status (`Sec 6`):** Evaluates 182-day, 60/365-day, `₹15L` 120-day Indian citizen/PIO, and deemed residency rules alongside **Schedule FA** and **Form 67 (DTAA)** guidance.

### 4. Smart Document Scanner, Portal Concierge & Notice Decoder
- **Deterministic + AI Multimodal Parsing (`POST /api/documents/parse`):** Parses Form 16, AIS/TIS, Form 26AS, official Portal ITR JSON, `143(1)` Intimation Orders, and Broker CG CSV/PDF statements 100% offline using `pypdf` and native JSON/CSV parsers, with optional `gemini-2.5-flash` enhancement when `GEMINI_API_KEY` is configured.
- **Portal Document Concierge:** Beginner click-by-click instructions for downloading every required file from `eportal.incometax.gov.in`.
- **Income Tax Notice Decoder:** Translates `Sec 143(1)`, `139(9)`, `148`, `133(6)`, and `245` notices into plain English with urgency deadlines and step-by-step portal actions.

### 5. Live Internet-Grounded Tax Law Copilot
- Combines the curated statutory corpus (`tax_data/in/tax_knowledge_base.json`) with live web retrieval and Google Search grounding to answer tax questions with exact Section, Rule, Assessment Year tags, and official CBDT/`incometax.gov.in` links.

---

## Architecture & Multi-Country Design

```mermaid
flowchart LR
    UI["React 19 + TypeScript + Tailwind SPA<br/>(frontend/)"]
    API["FastAPI Application & Routers<br/>(backend/)"]
    SCAN["Deterministic PDF/JSON/CSV Scanner<br/>+ Optional Gemini 2.5 Flash"]
    COPILOT["Tax Knowledge Base<br/>+ Live Web / Grounded Search"]
    ENGINE["Country-Agnostic Dispatcher<br/>(tax_engine/)"]
    IN_MOD["India Adapter (tax_engine/countries/in/)<br/>ITR-1..4, Audit, Optimizer, ITR JSON"]
    US_MOD["USA Adapter (tax_engine/countries/us/)<br/>Form 1040 Single/MFJ Preview & SPT"]
    DATA["Curated Statutory Corpus & Personas<br/>(tax_data/in/)"]

    UI <-->|"/api/*"| API
    API --> SCAN
    API --> COPILOT
    API --> ENGINE
    ENGINE --> IN_MOD
    ENGINE --> US_MOD
    IN_MOD --> DATA
    COPILOT --> DATA
```

### Repository Structure

```text
TaxFiler/
├── tax_engine/                 # Pure-Python deterministic multi-country tax engine
│   ├── __init__.py             # Public entrypoints (calculate, audit, optimize, export_itr_json)
│   ├── schemas.py              # Normalized input/output schemas & AY constants
│   └── countries/
│       ├── in/                 # Complete Indian Income Tax engine (AY 2024-25 .. AY 2027-28)
│       └── us/                 # Extensible US Federal Form 1040 adapter preview
├── tax_data/
│   └── in/                     # Portal guides, statutory knowledge base, CII table & 4 demo personas
├── backend/                    # FastAPI server, document scanner, notice decoder & SPA static host
│   ├── main.py                 # App entrypoint serving /api/* and compiled frontend/dist
│   ├── routers/                # Modular REST API routers
│   ├── services/               # Deterministic parsers & live tax-law copilot services
│   └── requirements.txt        # Production Python dependencies
├── frontend/                   # React 19 + TypeScript + Vite + Tailwind CSS SPA
├── tests/                      # Unit, API, and end-to-end integration test suites
├── docs/                       # Statutory research & multi-year Indian tax rules matrix
├── Dockerfile                  # Multi-stage build (Node 20 Alpine -> Python 3.12 Slim on :8080)
├── cloudbuild.yaml             # Google Cloud Build -> Artifact Registry -> Cloud Run pipeline
├── .github/workflows/          # GitHub Actions CI verification & Cloud Run auto-deploy
├── Makefile                    # Developer convenience commands
└── pyproject.toml              # Package metadata & pytest pythonpath configuration
```

---

## Local Development Setup

### Prerequisites
- **Python** `3.10+` (`3.12` recommended)
- **Node.js** `20+` and `npm`

### 1. Install Dependencies
```bash
# Python backend & tax engine dependencies
python3 -m pip install -r backend/requirements.txt

# Frontend SPA dependencies
cd frontend && npm install && cd ..
```

### 2. Run in Development Mode (Hot Reload)
Start the FastAPI backend on `http://127.0.0.1:8000` and the Vite dev server on `http://127.0.0.1:5173` (which proxies `/api` to `:8000`):

```bash
# Terminal 1 — FastAPI Backend
PYTHONPATH=. uvicorn backend.main:app --reload --port 8000

# Terminal 2 — React + Vite Frontend
cd frontend && npm run dev
```

*(Optional)* Set `GEMINI_API_KEY` in your shell to enable multimodal Gemini 2.5 Flash document extraction and Google Search-grounded copilot answers. All calculations, PDF/JSON/CSV scanners, notice decoding, and statutory Q&A work 100% deterministically without an API key:
```bash
export GEMINI_API_KEY="your-api-key"
```

### 3. Run Integrated Single-Port Production Build Locally (`:8080`)
```bash
make start
# Or manually:
cd frontend && npm run build && cd ..
PYTHONPATH=. PORT=8080 uvicorn backend.main:app --host 0.0.0.0 --port 8080
```
Open `http://127.0.0.1:8080` in your browser.

---

## Running Tests

`pyproject.toml` configures `pythonpath = ["."]` so `tax_engine` and `backend` import cleanly from the repository root:

```bash
pytest
```

Run individual test suites:
```bash
pytest tests/test_tax_engine.py
pytest tests/test_backend.py
pytest tests/test_e2e_integration.py
```

---

## Docker Build & Run

TaxFiler ships with a production multi-stage `Dockerfile`:
1. **Stage 1 (`node:20-alpine`):** Installs frontend dependencies and compiles `frontend/dist`.
2. **Stage 2 (`python:3.12-slim`):** Installs `backend/requirements.txt`, copies `tax_engine/`, `tax_data/`, `backend/`, and `frontend/dist`, runs as a non-root user, and serves the unified API + SPA on `${PORT:-8080}`.

```bash
docker build -t taxfiler:local .
docker run --rm -p 8080:8080 -e PORT=8080 taxfiler:local
```

---

## Google Cloud Run Auto-Deploy

TaxFiler is configured for continuous deployment to **Google Cloud Run**:
- **GCP Project:** `taxfiler-516011`
- **Region:** `asia-south1` (Mumbai)
- **Service:** `taxfiler`
- **Container Port:** `8080`

### Option A: Native Google Cloud Build GitHub Trigger (Recommended)
Pushes to `main` on [`ausanyal/TaxFiler`](https://github.com/ausanyal/TaxFiler) trigger Cloud Build using either the root `Dockerfile` or `cloudbuild.yaml`:
1. Builds and tags the multi-stage container in Artifact Registry (`asia-south1-docker.pkg.dev/taxfiler-516011/cloud-run-source-deploy/taxfiler`).
2. Deploys a new revision to `taxfiler` in `asia-south1` using `--update-env-vars` so runtime secrets/env vars configured in Cloud Run (such as `GEMINI_API_KEY`) are preserved across deployments.

### Option B: Manual CLI Deploy via Cloud Build
```bash
gcloud builds submit --project=taxfiler-516011 --config=cloudbuild.yaml
```

### Option C: GitHub Actions CI/CD (`.github/workflows/deploy-cloudrun.yml`)
Every push and pull request runs `pytest`, `npm run build`, and `docker build` verification automatically. On pushes to `main`, if `GCP_WORKLOAD_IDENTITY_PROVIDER` + `GCP_SERVICE_ACCOUNT` (or `GCP_SA_KEY`) repository secrets are configured, GitHub Actions submits the build and deploys directly to Cloud Run.

---

## Disclaimer

TaxFiler is a tax computation, educational, and self-audit preparation tool. Always verify your final ITR JSON preview and Form 26AS / AIS figures on the official Income Tax e-Filing portal (`https://eportal.incometax.gov.in`) or consult a Chartered Accountant / CPA for complex cross-border or scrutiny matters.
