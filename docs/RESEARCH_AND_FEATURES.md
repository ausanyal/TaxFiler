# TaxFiler — Comprehensive Indian Tax Domain Research & Product Architecture

> **Last Verified:** November 27, 2026  
> **Primary Jurisdiction:** India (`IN` — Full Production Coverage across AY 2024-25, AY 2025-26, AY 2026-27, and Tax Year 2026-27 / AY 2027-28 under the Income-tax Act, 2025)  
> **Secondary Multi-Country Adapter:** United States (`US` — Form 1040 Federal Preview)

---

## 1. Executive Summary & Competitive UX Principles

Filing taxes in India remains stressful for three structural reasons:
1. **Fragmented Government Portals:** Taxpayers must juggle `eportal.incometax.gov.in` (ITR & Filed Returns), the Compliance Portal (AIS/TIS), TRACES (Form 26AS), employer HRMS portals (Form 16), RTAs (`camsonline.com` / KFintech), and foreign custodians (E\*TRADE / Fidelity / Schwab) — each with different FY vs AY conventions and arcane PDF password rules.
2. **Rapid Statutory Transitions (2023–2026):** Within four years, India overhauled New Regime slabs twice, introduced a mid-year Capital Gains split on **July 23, 2024**, expanded the Section 87A tax-free threshold to **₹12,00,000** (₹12.75L for salaried) under **Finance Act 2025**, extended `ITR-U` updated returns to **48 months**, and enacted the **Income-tax Act, 2025** effective **April 1, 2026** (replacing "Previous Year / Assessment Year" with a unified **"Tax Year"**).
3. **Silent Overpayment & Notice Traps:** Millions of salaried Indians blindly pick the wrong regime, forget **Employer NPS u/s 80CCD(2)** (up to 14% of Basic EVEN in the New Regime!), omit accrued bank FD interest tracked in AIS, or trigger **Black Money Act** exposure by filing `ITR-1` while holding vested US RSUs.

### Competitive UX Synthesis (Wealthsimple Tax, TurboTax, ClearTax, Quicko)
| UX Pillar | Benchmark Leader | How TaxFiler Implements It |
| :--- | :--- | :--- |
| **Life-Situation Interview (Progressive Disclosure)** | TurboTax | Wizard Step 1 asks human questions (*"Did you earn salary? Sell stocks/MF? Freelance? Hold US RSUs?"*) rather than dumping 40 statutory schedules upfront. |
| **Calm Editorial Clarity & Live Refund Meter** | Wealthsimple Tax | Warm-paper high-contrast UI (`#FAF9F6`), Indian `en-IN` lakh/crore formatting (`₹12,75,000`), persistent Old vs New Regime delta badge, and "Explain Like I'm 5" tooltips on every tax line. |
| **Document-First Auto-Hydration** | ClearTax / Quicko | Deterministic + optional Gemini multimodal extraction for Form 16, AIS JSON/PDF, Form 26AS, Broker CSV, Past ITR JSON, and CPC `143(1)` notices — with per-field confidence badges. |
| **Past Return X-Ray Auditor ("Did My CA Botch Last Year?")** | TaxFiler Differentiator | Cross-reconciles Past Filed ITR JSON against AIS, Form 26AS, and Form 16 to compute a `0–100` Filing Health Score, exact `₹` refund left on the table, notice risk, and legal remediation (`139(5)`, `154`, `139(8A)` ITR-U, or `119(2)(b)`). |
| **Noob-Proof Portal Concierge** | TaxFiler Differentiator | Exact click-by-click `eportal.incometax.gov.in` guides, PDF password cheat-sheet (`lowercase PAN + DDMMYYYY`), and 4-minute offline `.json` upload + Aadhaar OTP e-Verification checklist. |

---

## 2. Multi-Year Indian Tax Rules Matrix (AY 2024-25 to Tax Year 2026-27)

### 2.1 Evolution of the Default New Tax Regime (`Sec 115BAC` -> `Sec 202` of ITA 2025)

| Parameter | AY 2024-25 (FY 2023-24) | AY 2025-26 (FY 2024-25) | AY 2026-27 (FY 2025-26) | TY 2026-27 / AY 2027-28 (FY 2026-27) |
| :--- | :--- | :--- | :--- | :--- |
| **Governing Statute** | Finance Act, 2023 (ITA 1961) | Finance (No. 2) Act, 2024 | **Finance Act, 2025** | **Income-tax Act, 2025** (w.e.f. Apr 1, 2026) |
| **Default Regime?** | Yes (`Sec 115BAC(1A)`) | Yes | Yes | Yes (`Sec 202`) |
| **Salary Standard Deduction** | `₹50,000` | **`₹75,000`** | **`₹75,000`** | **`₹75,000`** |
| **Sec 87A Tax-Free Limit (Normal Income)** | Up to `₹7,00,000` | Up to `₹7,00,000` | **Up to `₹12,00,000`** (`₹12.75L` salaried) | **Up to `₹12,00,000`** (`₹12.75L` salaried) |
| **Max Sec 87A Rebate** | `₹25,000` | `₹25,000` | **`₹60,000`** | **`₹60,000`** |
| **87A Marginal Relief Window** | `₹7,00,001 – ₹7,27,777` | `₹7,00,001 – ₹7,22,222` | **`₹12,00,001 – ₹12,70,588`** | **`₹12,00,001 – ₹12,70,588`** |
| **Employer NPS `80CCD(2)` Cap** | `10%` Private / `14%` Govt | **`14%` ALL employees** | **`14%` ALL employees** | **`14%` ALL employees** (`Sec 124`) |
| **Family Pension `57(iia)` Cap** | `₹15,000` (or 1/3rd) | **`₹25,000`** (or 1/3rd) | **`₹25,000`** (or 1/3rd) | **`₹25,000`** (or 1/3rd) |
| **Max Surcharge (> ₹5 Cr)** | `25%` (down from 37%) | `25%` | `25%` | `25%` |
| **Status as of Nov 2026** | `ITR-U` open (50% tier) | `154` & `ITR-U` open (25% tier) | **Active Filing (`139(4)`/`139(5)` till Dec 31, 2026)** | **Ongoing Current Tax Year (Advance Tax)** |

#### Exact New Regime Slab Comparison by Year
* **AY 2024-25 (FY 2023-24):** `0–3L: 0%` | `3–6L: 5%` | `6–9L: 10%` | `9–12L: 15%` | `12–15L: 20%` | `>15L: 30%` *(Tax at ₹15L = ₹1,50,000)*
* **AY 2025-26 (FY 2024-25):** `0–3L: 0%` | `3–7L: 5%` | `7–10L: 10%` | `10–12L: 15%` | `12–15L: 20%` | `>15L: 30%` *(Tax at ₹15L = ₹1,40,000)*
* **AY 2026-27 & TY 2026-27 (AY 2027-28):**
  * `₹0 – ₹4,00,000`: **Nil (0%)**
  * `₹4,00,001 – ₹8,00,000`: **5%** *(Max ₹20,000)*
  * `₹8,00,001 – ₹12,00,000`: **10%** *(Max ₹40,000 -> Cumulative ₹60,000)*
  * `₹12,00,001 – ₹16,00,000`: **15%** *(Max ₹60,000 -> Cumulative ₹1,20,000)*
  * `₹16,00,001 – ₹20,00,000`: **20%** *(Max ₹80,000 -> Cumulative ₹2,00,000)*
  * `₹20,00,001 – ₹24,00,000`: **25%** *(Max ₹1,00,000 -> Cumulative ₹3,00,000)*
  * `Above ₹24,00,000`: **30%**

### 2.2 Old Tax Regime Slabs (Unchanged Across AY 2024-25 to TY 2026-27)
* **Standard Deduction:** `₹50,000` | **Sec 87A Rebate:** Up to `₹12,500` if net taxable income `<= ₹5,00,000` *(No marginal relief above ₹5L in Old Regime!)* | **Max Surcharge (>₹5 Cr):** `37%`.
* **Age Brackets (Resident Individuals):**
  * **Below 60 years (and all NRIs/HUFs):** `0–2.5L (0%)`, `2.5–5L (5%)`, `5–10L (20%)`, `>10L (30%)`.
  * **Senior Citizens (60 to 79 years, Resident):** `0–3.0L (0%)`, `3.0–5L (5%)`, `5–10L (20%)`, `>10L (30%)`.
  * **Super Senior Citizens (80+ years, Resident):** `0–5.0L (0%)`, `5.0–10L (20%)`, `>10L (30%)`.
* **Old vs New Break-Even Deduction Threshold (AY 2026-27):** For a salaried employee earning `>= ₹24,75,000`, Old Regime beats New Regime **ONLY** if total exemptions + deductions (including ₹50k Old Std Deduction) exceed **`₹8,00,000`** (i.e., more than `₹7,50,000` in HRA + Sec 24(b) + 80C + 80CCD(1B) + 80D combined!).

### 2.3 Exact Section 87A Marginal Relief & Special-Rate Exclusion Math
1. **Marginal Relief Formula (New Regime, AY 2026-27+):**
   Let $N$ be Resident Individual **Normal Slab-Rate Taxable Income** above `₹12,00,000`:
   $$\text{Excess Income} = N - 12,00,000$$
   If $\text{SlabTax}(N) > (N - 12,00,000)$, then:
   $$\text{Marginal Relief} = \text{SlabTax}(N) - (N - 12,00,000) \implies \text{Tax Before Cess} = N - 12,00,000$$
   * *Verified Benchmark Case:* Gross Salary `₹12,90,000` $\rightarrow$ Less `₹75,000` Std Ded = `₹12,15,000` taxable. Raw slab tax = `₹60,000 + 15% × ₹15,000 = ₹62,250`. Excess over `₹12L` = `₹15,000`. Marginal relief = `₹47,250`. Tax before cess = **`₹15,000`** + 4% cess (`₹600`) = **`₹15,600`**.
   * *Breakeven Point:* At $N = ₹12,70,588$, $60,000 + 0.15(N - 12,00,000) = N - 12,00,000 \implies 0.85 \times \Delta = 60,000 \implies \Delta = ₹70,588$.
2. **Mandatory Special-Rate Exclusion (Codified by Finance Act 2025):**
   Section 87A rebate **NEVER** offsets tax on special-rate incomes:
   * `Sec 111A` Equity STCG (`20%`)
   * `Sec 112A` Equity LTCG (`12.5%` above `₹1,25,000`)
   * `Sec 112` Other LTCG (`12.5%` / `20%`)
   * `Sec 115BBH` Crypto / VDA (`30%`)
   * `Sec 115BB / 115BBJ` Lottery / Online Gaming (`30%`)
   *(Example: ₹8,00,000 salary + ₹2,00,000 STCG u/s 111A $\rightarrow$ Total income ₹10L is $\le$ ₹12L, so salary tax is ₹0 via 87A, **but ₹40,000 + 4% cess = ₹41,600 tax is STILL payable on STCG!**)*

### 2.4 What Changed on April 1, 2026: The New Income-tax Act, 2025
* Replaced the 64-year-old Income-tax Act, 1961 starting **April 1, 2026** (**Tax Year 2026-27**, corresponding to legacy `AY 2027-28`).
* Compressed **819 sections** into **536 streamlined sections** across 23 chapters and 16 schedules, eliminating dense provisos and *Explanations* in favor of clean mathematical tables.
* **Abolished "Previous Year" vs "Assessment Year":** All income earned between April 1, 2026 and March 31, 2027 is simply assessed for **Tax Year 2026-27**.
* **Key Section Crosswalk (ITA 1961 $\rightarrow$ ITA 2025):**
  * `Sec 6` (Residency) $\rightarrow$ `Sec 6` | `Sec 15–17` (Salary) $\rightarrow$ `Sec 15–20` | `Sec 16(ia)` (Std Ded) $\rightarrow$ `Sec 19`
  * `Sec 22–24` (House Property) $\rightarrow$ `Sec 21–22` | `Sec 44AD/44ADA` $\rightarrow$ `Sec 58`
  * `Sec 80C` $\rightarrow$ `Sec 123` | `Sec 80CCD(1B)/(2)` $\rightarrow$ `Sec 124` | `Sec 80D` $\rightarrow$ `Sec 126` | `Sec 87A` $\rightarrow$ `Sec 156`
  * `Sec 115BAC` (Default New Regime) $\rightarrow$ `Sec 202` | `Sec 139(1)/(4)/(5)/(8A)` (Returns & ITR-U) $\rightarrow$ `Sec 263` | `Sec 143(1)` $\rightarrow$ `Sec 270` | `Sec 148` $\rightarrow$ `Sec 280`.

---

## 3. ITR Form Selector Matrix (`ITR-1`, `ITR-2`, `ITR-3`, `ITR-4`)

| Criterion | ITR-1 (Sahaj) | ITR-4 (Sugam) | ITR-2 | ITR-3 |
| :--- | :--- | :--- | :--- | :--- |
| **Eligible Taxpayers** | **ROR Individual** only | **ROR Individual, HUF, Firm (non-LLP)** | **Individual or HUF** (ROR / RNOR / NRI) | **Individual or HUF** (ROR / RNOR / NRI) |
| **Total Income Cap** | Up to `₹50,00,000` | Up to `₹50,00,000` *(net taxable)* | **Unlimited** | **Unlimited** |
| **Salary / Pension** | Yes | Yes | Yes | Yes |
| **House Property** | Up to **1** *(no B/F loss)* | Up to **1** *(no B/F loss)* | **1 or More** | **1 or More** |
| **Presumptive `44AD`/`44ADA`/`44AE`** | **No** | **Yes** *(core purpose)* | **No** | Yes *(or regular books)* |
| **Regular Business / F&O / Intraday** | **No** | **No** | **No** | **Yes (Mandatory)** |
| **Sec 112A Equity LTCG $\le ₹1.25L$** | **YES!** *(AY 25-26+ if zero STCG & zero losses)* | **YES!** *(AY 25-26+ if zero STCG & zero losses)* | Yes | Yes |
| **STCG (`111A`) / LTCG $> ₹1.25L$ / Property CG / Losses** | **Disqualified** $\rightarrow$ ITR-2 | **Disqualified** $\rightarrow$ ITR-3 | **Yes** | **Yes** |
| **Crypto / VDA (`Sec 115BBH`)** | **Disqualified** $\rightarrow$ ITR-2 | **Disqualified** $\rightarrow$ ITR-3 | **Yes (Schedule VDA)** | **Yes (Schedule VDA)** |
| **Foreign Assets (`Schedule FA`) / US RSUs / NRI** | **Disqualified** $\rightarrow$ ITR-2 | **Disqualified** $\rightarrow$ ITR-3 | **Yes** | **Yes** |
| **Company Director / Unlisted Equity Shares** | **Disqualified** $\rightarrow$ ITR-2 | **Disqualified** $\rightarrow$ ITR-3 | **Yes** | **Yes** |

---

## 4. Deep-Dive Rules by Income Head & Special Regimes

### 4.1 Capital Gains Overhaul (The July 23, 2024 Pivot)
1. **Holding Periods Rationalized to ONLY Two Buckets (post July 23, 2024):**
   * **12 Months:** All **listed** securities on recognized Indian stock exchanges (listed shares, equity MFs, listed REITs/InvITs, listed Gold/Silver ETFs).
   * **24 Months:** **All other assets** — Real estate (land/building), physical gold/jewellery, unlisted shares, and **foreign equities (e.g., US RSUs/ESPPs of Apple/Google/CloudScale!)**.
2. **Rate Matrix:**
   * **Listed Equity / Equity MF (`>=65%` domestic equity, STT paid):**
     * **STCG (`Sec 111A`, $\le 12$ months):** `15%` before July 23, 2024 $\rightarrow$ **`20%`** on/after July 23, 2024.
     * **LTCG (`Sec 112A`, $> 12$ months):** `10%` above ₹1L before July 23, 2024 $\rightarrow$ **`12.5%`** above **`₹1,25,000`** aggregate annual exemption on/after July 23, 2024.
   * **Real Estate (Land & Building, $> 24$ months) — Grandfathering Relief (`Sec 112` Second Proviso):**
     * Standard rate on/after July 23, 2024: **`12.5%` without indexation**.
     * **Grandfathering for Resident Individuals & HUFs** on land/building **acquired BEFORE July 23, 2024**: Compute tax BOTH ways and pay **whichever is LOWER**:
       $$\text{Property LTCG Tax} = \min\Big(0.125 \times \max(0, \text{Sale} - \text{Cost}),\;\; 0.20 \times \max(0, \text{Sale} - \text{IndexedCost})\Big)$$
       where $\text{IndexedCost} = \text{Cost} \times \frac{\text{CII}_{\text{Sale FY}}}{\text{CII}_{\text{Purchase FY (or 2001-02)}}}$. *(Note: NRIs do NOT get the 20% CII option; notional indexation loss cannot offset other capital gains).*
     * **Cost Inflation Index (CII) Reference:** `2001-02: 100` ... `2018-19: 280` | `2019-20: 289` | `2020-21: 301` | `2021-22: 317` | `2022-23: 331` | `2023-24: 348` | `2024-25: 363` | **`2025-26: 376`** *(Notif. 70/2025)* | **`2026-27: 384`** *(Notif. 85/2026)*.
   * **Specified Debt Mutual Funds (`Sec 50AA`):** Units acquired on/after April 1, 2023 in mutual funds investing `>65%` in debt & money-market instruments (plus Market-Linked Debentures & unlisted bonds) are **deemed Short-Term Capital Gains at slab rates** regardless of holding duration.
   * **Reinvestment Exemptions:** `Sec 54` (Residential $\rightarrow$ 1 Residential house in India [2 houses once in a lifetime if LTCG $\le$ ₹2 Cr], max ₹10 Cr cap), `Sec 54F` (Any non-residential LT asset $\rightarrow$ 1 Residential house proportionate to Net Sale Consideration, max ₹10 Cr cap), `Sec 54EC` (Land/Building $\rightarrow$ NHAI/REC/PFC/IRFC 5-year bonds within 6 months, max ₹50 Lakh cap).
   * **Annual Tax-Gain & Tax-Loss Harvesting:**
     * *LTCG Harvesting:* Realizing up to `₹1,25,000` of unrealized equity LTCG before March 31 and repurchasing steps up cost basis for free, saving **`₹16,250`** (`12.5% × ₹1.25L × 1.04`) annually.
     * *Loss Set-off Hierarchy:* **STCL** offsets BOTH **STCG (20%)** and **LTCG (12.5%)**; **LTCL** offsets **ONLY LTCG**. Unabsorbed losses carry forward **8 Assessment Years** ONLY if filed on/before the original `Sec 139(1)` due date!

### 4.2 Virtual Digital Assets / Crypto (`Sec 115BBH` & `Sec 194S`)
* **Flat `30%` Tax + Applicable Surcharge + `4%` Cess** (`31.2%` minimum effective rate) on every profitable VDA transfer (crypto-to-INR, crypto-to-stablecoin USDT, or crypto-to-crypto swap).
* **Ring-Fenced Zero-Offset Rule:**
  1. **ONLY Cost of Acquisition** is deductible (exchange fees, gas fees, hardware wallets disallowed).
  2. **Loss on Coin B CANNOT offset Gain on Coin A** within the same year!
  3. VDA losses CANNOT offset Salary/Capital Gains and **CANNOT be carried forward**.
  4. **No Basic Exemption Shift & No Sec 87A Rebate** against `115BBH` tax.
* **`Sec 194S` 1% TDS:** Deducted on VDA sales exceeding `₹50,000` (`₹10,000` for non-specified persons), immediately visible in AIS & Form 26AS (creditable against total tax liability).

### 4.3 Presumptive Taxation (`Sec 44ADA` & `Sec 44AD`)
* **`Sec 44ADA` (Specified Professionals — Software, UX/Design, Engineering, Medical, Legal, Accountancy, Architecture, Technical Consultancy):**
  * Eligible up to `₹50,00,000` gross receipts, **extended to `₹75,00,000`** if cash receipts $\le 5\%$!
  * Declare **`50%` of Gross Receipts** as net taxable income (all business expenses & depreciation deemed deducted; zero books or `44AB` audit required).
  * **AY 2026-27 Freelancer Superpower:** Up to **`₹24,00,000`** digital freelance revenue $\rightarrow$ 50% deemed profit = `₹12,00,000` $\rightarrow$ **₹0 tax in New Regime via ₹60,000 Sec 87A rebate**, unlocking a **100% refund of all 10% `194J` client TDS**!
* **`Sec 44AD` (Eligible Small Businesses):**
  * Eligible up to `₹2 Crore` turnover, **extended to `₹3 Crore`** if cash receipts $\le 5\%$.
  * Deemed profit: **`6%`** on digital turnover + **`8%`** on cash turnover. *(5-year lock-in rule u/s `44AD(4)` applies if opting out after claiming)*.
* **Single-Instalment Advance Tax (`Sec 211(1)(b)`):** `44AD` and `44ADA` taxpayers skip June 15, Sept 15, and Dec 15 instalments — paying 100% Advance Tax in **one single payment by March 15**!

### 4.4 Hidden Gems Allowed INSIDE the Default New Tax Regime
1. **Employer NPS Contribution u/s `80CCD(2)` — Up to `14%` of `(Basic + DA)`:** The biggest legal tax shelter left in the New Regime (saves ₹65,520/yr on ₹15L Basic in the 30% bracket).
2. **Let-Out House Property Interest u/s `24(b)` + `30%` Standard Maintenance Deduction u/s `24(a)`:** While self-occupied home loan interest (`₹2L`) is blocked in New Regime, **rented property** still gets 30% NAV deduction PLUS home loan interest deduction up to the remaining net rent (reducing net taxable rent all the way to `₹0`)!
3. **Family Pension Deduction u/s `57(iia)`:** Enhanced to **`₹25,000`** (or 1/3rd) in New Regime vs only `₹15,000` in Old Regime.
4. **Transport/Conveyance Allowances for Specially-Abled Employees & Official Tour/Transfer Allowances** u/s `10(14)`, Gratuity `10(10)`, Leave Encashment `10(10AA)` (`₹25L` private cap), EPF/PPF/SSY exempt maturity, and Agniveer Seva Nidhi `80CCH(2)`.
5. **High-Earner Surcharge Cap:** Capped at **`25%`** above ₹5 Crore in New Regime vs **`37%`** in Old Regime (saving 3.744% marginal tax rate on every rupee above ₹5 Cr).

### 4.5 Advance Tax, Interest (`234A`/`234B`/`234C`) & Late Fee (`234F`)
* **Advance Tax (`Sec 208`):** Mandatory if net tax after TDS/TCS $\ge ₹10,000$ (Senior Citizens 60+ without business income exempt u/s `207`). Cumulative schedule: **15% by Jun 15**, **45% by Sep 15**, **75% by Dec 15**, **100% by Mar 15**.
* **`Sec 234C` Deferment Interest:** `1%/month × 3 months` on shortfall below `12%` (Jun 15), `36%` (Sep 15), or `75%` (Dec 15), plus `1% × 1 month` below `100%` (Mar 15). *Proviso:* No `234C` interest on unexpected Capital Gains / Dividends for quarters prior to the gain if paid in remaining instalments!
* **`Sec 234B` Default Interest:** `1%` per month (or part) from April 1 of AY if Advance Tax paid $< 90\%$ of Assessed Tax.
* **`Sec 234A` Late Filing Interest:** `1%` per month (or part) on unpaid self-assessment tax after the original `139(1)` due date (July 31).
* **`Sec 234F` Late Filing Fee:** `₹5,000` if Total Income $> ₹5,00,000$; `₹1,000` if Total Income $\le ₹5,00,000$; `₹0` if Gross Total Income $\le$ Basic Exemption.

### 4.6 Section 6 Residency, US RSUs, Schedule FA & Form 67 DTAA
1. **Residency Decision Tree (`Sec 6`):**
   * **Basic Resident Test (`Sec 6(1)`):** Stay in India $\ge 182$ days in FY **OR** ($\ge 60$ days in FY **AND** $\ge 365$ days in preceding 4 FYs).
   * **Exceptions to the 60-Day Limb:** Replaced with **182 days** for Indian Citizens leaving India for employment abroad/ship crew, or Indian Citizens/PIOs residing abroad visiting India — **EXCEPT** if their **Indian-sourced income exceeds `₹15,00,000`**, where the 60-day limb becomes **120 days** (resulting in **RNOR** if stay is 120–181 days!).
   * **Deemed Resident (`Sec 6(1A)`):** Indian Citizen with Indian-sourced income $> ₹15,00,000$ who is not liable to tax in any other country by reason of domicile/residence $\rightarrow$ Deemed **RNOR**.
   * **ROR vs RNOR:** Resident becomes **RNOR** if NRI in **9 out of 10** preceding FYs **OR** stay in India $\le 729$ days in **7** preceding FYs. Otherwise **ROR**.
   * **Tax Scope:** **ROR** = Global Income + mandatory `Schedule FA`; **RNOR & NRI** = Taxed ONLY on Indian-received/accrued income (foreign RSU sales & foreign dividends deposited abroad are 100% tax-free in India during RNOR/NRI years, and `Schedule FA` is NOT required!).
2. **US RSUs & Schedule FA Compliance Rules for ROR Tech Employees:**
   * **Stage 1 (Vesting):** Taxed as Salary Perquisite u/s `17(2)` in Form 16 (employers typically sell-to-cover ~31.2% shares).
   * **Stage 2 (Holding on Dec 31):** Mandatory disclosure in **`Schedule FA` (Table A3 — Foreign Equity)** in `ITR-2`/`ITR-3` using **Calendar Year (Jan 1 – Dec 31)** initial value, peak value, and Dec 31 closing value converted via **Rule 115 SBI TT Buying Rate**. *(Finance (No. 2) Act 2024 exempted non-immovable foreign assets up to **`₹20,00,000`** aggregate from the ₹10 Lakh Black Money Act Sec 42/43 penalty w.e.f. Oct 1, 2024; above ₹20L, ₹10L penalty applies strictly!)*
   * **Stage 3 (Dividends & Sale):** US withholds `25%` tax on dividends under India-US DTAA Article 10 $\rightarrow$ File **Form 67** online to claim Foreign Tax Credit (`Rule 128`). On sale, **Cost of Acquisition = Vesting FMV** (avoiding double taxation!); holding $> 24$ months = `12.5%` LTCG u/s `112`; $\le 24$ months = slab-rate STCG.

---

## 5. Notice Decoder & Past-Return Remediation Matrix

| Code / Section | Official Title | Trigger / Meaning | Deadline & Legal Fix |
| :--- | :--- | :--- | :--- |
| **`Sec 143(1)`** | CPC Summary Assessment Intimation | Automated 2-column comparison (`As Filed` vs `As Computed`) checking arithmetic, AIS `194A`/`192`, and `26AS` TDS credits. | **30 days** if Demand raised: File `Sec 154` Rectification (if TDS credit missed) or pay `Minor Head 400` / file Revised Return if `139(5)` open. |
| **`Sec 139(9)`** | Defective Return Notice | Claimed TDS without reporting gross income, or filed `ITR-1` despite having STCG / `194S` Crypto in AIS. | **15 days** (`Pending Actions -> e-Proceedings`): Upload corrected ITR JSON using right form (`ITR-2`/`3`), else return is invalidated! |
| **`Sec 139(5)`** | Revised Return | Taxpayer discovered wrong regime (on an on-time `139(1)` return!), missed deduction, or omitted AIS income. | **Up to Dec 31 of the Assessment Year** (e.g., Dec 31, 2026 for `AY 2026-27`). Can freely claim higher refund or switch regimes! |
| **`Sec 154`** | Rectification Request | Mistake apparent from record in `143(1)` order (unmatched `26AS` TDS credit, challan typo, clerical error). | **4 years from end of FY in which order was passed**. Free online submission; can release withheld refunds. |
| **`Sec 139(8A)` (`ITR-U`)** | Updated Return (**48-Month Window** per FA 2025) | Voluntarily disclose omitted income after Dec 31 of AY to prevent `50%–200%` penalty / `148` reassessment. | **Up to 48 months from end of AY**: Additional tax on `(Tax + Interest)` = **`25%`** (0–12m), **`50%`** (12–24m), **`60%`** (24–36m), **`70%`** (36–48m). *Cannot claim refund or reduce tax.* |
| **`Sec 119(2)(b)`** | Condonation of Delay | Genuine hardship where taxpayer missed claiming a legitimate refund/deduction and `139(5)` Dec 31 window expired. | Up to **5 years** from end of AY via portal Condonation Request to Pr. CIT / CIT. |
| **`Sec 133(6)`** | Compliance / AIS Inquiry | High-value SFT spend/investment in AIS inconsistent with declared income. | **~15 days**: Submit bank/source-of-funds explanation on Compliance Portal (+ `ITR-U` if income was omitted). |
| **`Sec 148A` / `148`** | Income Escaping Reassessment | Concrete info of escaped income (3 years normal; 5 years if escaped income $\ge ₹50,00,000$). | Strict **7–30 day** reply to `148A(b)` Show-Cause Notice with full documentary trail; verify DIN on portal. |
| **`Sec 245`** | Refund Set-off Intimation | CPC proposes adjusting current year's refund against a legacy unpaid demand from an older AY. | **21–30 days**: Respond under `Outstanding Demand` + file `Sec 154` on the erroneous old AY to protect current refund. |

---

## 6. Reference Data & Demo Personas Shipped in `tax_data/in/`

1. **[portal_guides.json](file:///Users/aubins/Desktop/personal/Aubin/Coding/TaxFiler/tax_data/in/portal_guides.json):** Step-by-step noob walkthroughs + PDF password cheat-sheet for AIS/TIS JSON, Form 26AS (TRACES HTML-to-PDF trick), Past Filed ITR JSON, `143(1)` Intimation, Form 16 + Broker/RSU statements, and Offline ITR JSON upload + Aadhaar OTP e-Verification.
2. **[tax_knowledge_base.json](file:///Users/aubins/Desktop/personal/Aubin/Coding/TaxFiler/tax_data/in/tax_knowledge_base.json):** Structured section-by-section Indian tax corpus (`AY 2024-25` to `TY 2026-27 / AY 2027-28`), CII table (`2001-02` to `2026-27`), ITR form rules, notices, formulas, and official `incometax.gov.in` / `incometaxindia.gov.in` citations powering `/api/assistant/ask`.
3. **[demo_personas.json](file:///Users/aubins/Desktop/personal/Aubin/Coding/TaxFiler/tax_data/in/demo_personas.json) & `tax_data/in/sample_documents/`:**
   * **Riya Sharma (`riya`, `ITR-1`, `AY 2026-27`):** First-time salaried (`₹11.8L`), `₹14.5k` savings interest, `₹45k` MF LTCG ($\le ₹1.25L$) $\rightarrow$ **`₹0` tax** via `Sec 87A` rebate + **`₹12,500` full TDS refund**.
   * **Aarav Mehta (`aarav`, `ITR-2`, `AY 2026-27`):** Staff Engineer (`₹34L` incl. `₹6.5L` US RSU vest), `₹2.1L` Employer NPS `80CCD(2)` (`14%` of Basic), `₹80k` STCG (`20%`), `₹2.25L` LTCG (`12.5%` over `₹1.25L`), `₹2L` home loan interest, Senior Parent `80D`, `Schedule FA` + `Form 67` US dividend tax credit (`₹5,000`), and STCL/LTCG harvesting opportunities.
   * **Priya Nair (`priya`, `ITR-4`, `AY 2026-27`):** Freelance UX Designer (`₹23.5L` digital receipts $\rightarrow$ `50%` u/s `44ADA` = `₹11.75L` + `₹24k` bank interest = `₹11.99L`) + `₹60k` MF LTCG $\rightarrow$ **`₹0` tax** via `Sec 87A` + **`₹1,65,000` `194J` TDS refund** + `₹15,000` Q4 client Form 26AS mismatch alert.
   * **Rohan Verma (`rohan`, Past Audit `AY 2025-26`):** Botched self-filed `ITR-1` (picked New Regime instead of Old Regime, missed `₹1.10L` `80CCD(2)` & `₹50k` Senior Parent `80D` + `₹2.80L` HRA, AND omitted `₹42,000` SBI FD interest + `₹4,200` TDS in AIS, triggering a `₹9,370` CPC `143(1)` demand despite actually **overpaying `₹67,240`**!).
