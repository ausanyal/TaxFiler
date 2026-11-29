"""Real-Time Internet-Connected Tax Law Intelligence & Copilot.

Combines:
1. Structured Indian statutory corpus (tax_data/in/tax_knowledge_base.json + built-in multi-AY rules)
2. Live async HTTP web retrieval from official government/PIB/Income Tax portals (with TTL cache & timeout)
3. Optional Gemini 2.5 Flash with Google Search Grounding when GEMINI_API_KEY is present
"""

from __future__ import annotations

import datetime as dt
import os
import re
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

from backend.services.data_loader import load_tax_knowledge_base

_LIVE_CACHE: Dict[str, Tuple[float, Any]] = {}
_CACHE_TTL_SECONDS = 600.0


CURATED_RECENT_UPDATES: List[Dict[str, Any]] = [
    {
        "id": "ita_2025_effective_2026",
        "country": "IN",
        "date": "2026-04-01",
        "category": "New Income-tax Act, 2025",
        "assessment_year": "2027-28",
        "title": "Simplified Income-tax Act, 2025 Takes Effect — Unified 'Tax Year 2026-27' Replaces PY/AY",
        "summary": "Replaces confusing Previous Year vs Assessment Year terminology with a single 'Tax Year', streamlines TDS/Salary schedules, and retains the ₹12L zero-tax rebate & slabs.",
        "sections": ["Income-tax Act 2025", "Section 115BAC", "Section 87A"],
        "source_url": "https://incometaxindia.gov.in/",
    },
    {
        "id": "fa_2025_12l_rebate",
        "country": "IN",
        "date": "2025-04-01",
        "category": "Finance Act 2025 • Slabs & Rebate",
        "assessment_year": "2026-27",
        "title": "Zero Income Tax Up to ₹12,00,000 (₹12,75,000 Salaried) in AY 2026-27 New Regime",
        "summary": "Section 87A rebate raised from ₹25,000 to ₹60,000 for normal income up to ₹12L with 0-4-8-12-16-20-24L slabs + marginal relief above ₹12L. Special-rate CG (111A/112A) & VDA (115BBH) excluded from 87A rebate.",
        "sections": ["115BAC(1A)", "87A", "16(ia)"],
        "source_url": "https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1",
    },
    {
        "id": "fa_2025_itru_48m",
        "country": "IN",
        "date": "2025-04-01",
        "category": "Compliance & Past Returns",
        "assessment_year": "2026-27",
        "title": "ITR-U Updated Return Window Extended from 24 Months to 48 Months u/s 139(8A)",
        "summary": "Taxpayers who missed filing or omitted AIS income in past years now get 4 full years from the end of the Assessment Year to voluntarily regularize via ITR-U (with 60%/70% additional tax in years 3 & 4).",
        "sections": ["139(8A)", "140B"],
        "source_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "cg_july23_grandfathering",
        "country": "IN",
        "date": "2024-07-23",
        "category": "Capital Gains & Real Estate",
        "assessment_year": "2025-26",
        "title": "Unified Capital Gains Regime: 20% STCG (111A), 12.5% LTCG > ₹1.25L (112A) & Property Indexation Choice",
        "summary": "Equity LTCG tax-free threshold raised to ₹1.25L/year (12.5% thereafter). Resident individuals selling land/building acquired before 23-Jul-2024 automatically pay the LOWER of 12.5% (no indexation) or 20% (with CII indexation).",
        "sections": ["111A", "112A", "112"],
        "source_url": "https://incometaxindia.gov.in/Pages/acts/income-tax-act.aspx",
    },
    {
        "id": "tds_threshold_relief_2025",
        "country": "IN",
        "date": "2025-04-01",
        "category": "TDS Relief",
        "assessment_year": "2026-27",
        "title": "Higher TDS Exemption Thresholds on Bank FD Interest (194A), Rent (194I) & Freelance (194J)",
        "summary": "FD interest TDS free threshold raised to ₹50,000 (₹1,00,000 for Senior Citizens) u/s 194A; Foreign remittance LRS TCS threshold raised from ₹7L to ₹10L u/s 206C(1G).",
        "sections": ["194A", "194I", "194J", "206C(1G)"],
        "source_url": "https://www.incometax.gov.in/",
    },
    {
        "id": "au_stage3_brackets_fy25_26",
        "country": "AU",
        "date": "2025-07-01",
        "category": "ATO Stage 3 Brackets & MLS",
        "assessment_year": "2025-26",
        "title": "Stage 3 Resident Tax Brackets (16%/30%/37%/45%) & A$101,000 MLS Threshold in FY 2025-26",
        "summary": "Australian residents pay 0% up to A$18,200, 16% (A$18,201–A$45,000), 30% (A$45,001–A$135,000), 37% (A$135,001–A$190,000), and 45% (A$190,001+) plus 2% Medicare Levy. Single MLS threshold starts at A$101,000 without private hospital cover.",
        "sections": ["Income Tax Rates Act 1986 Sch 7", "Medicare Levy Act 1986"],
        "source_url": "https://www.ato.gov.au/tax-rates-and-codes/tax-rates-australian-residents",
    },
    {
        "id": "au_marginal_help_reform_2025",
        "country": "AU",
        "date": "2025-07-01",
        "category": "HELP / HECS Marginal Reform",
        "assessment_year": "2025-26",
        "title": "FY 2025-26 Marginal HELP Repayment System Starts at A$67,000 (15c per Dollar Over Threshold)",
        "summary": "Replaces the whole-of-income cliff with marginal HELP bands: 0% up to A$67,000, 15c per dollar from A$67,001 to A$125,000, A$8,700 + 17c per dollar from A$125,001 to A$179,285, and 10% flat above A$179,285.",
        "sections": ["Higher Education Support Act 2003 s 154-20"],
        "source_url": "https://www.ato.gov.au/tax-rates-and-codes/study-and-training-support-loans-rates-and-repayment-thresholds",
    },
    {
        "id": "au_sg_12pct_and_iawo_2025",
        "country": "AU",
        "date": "2025-07-01",
        "category": "Superannuation & Small Business",
        "assessment_year": "2025-26",
        "title": "12.0% Super Guarantee, A$30,000 Concessional Cap & < A$20,000 Instant Asset Write-Off",
        "summary": "Employer Super Guarantee rises to 12.0% from 1 July 2025 within the A$30,000 concessional cap. Small businesses (< A$10M turnover) can immediately write off eligible assets < A$20,000 and claim 16% SBITO up to A$1,000.",
        "sections": ["ITAA 1997 s 291-20", "ITAA 1997 s 328-180", "Div 328 SBITO"],
        "source_url": "https://www.ato.gov.au/businesses-and-organisations/income-deductions-and-concessions/depreciation-and-capital-expenses-and-allowances/simpler-depreciation-for-small-business/instant-asset-write-off",
    },
    {
        "id": "us_obbba_salt_senior_2025",
        "country": "US",
        "date": "2025-07-04",
        "category": "OBBBA • SALT Cap & Senior Deduction",
        "assessment_year": "2025",
        "title": "OBBBA Raises SALT Cap to $40,000 ($40,400 in 2026) & Adds $6,000 Senior Bonus Deduction",
        "summary": "For TY 2025 (Rev. Proc. 2024-40 + OBBBA), Standard Deduction is $15,750 Single / $31,500 MFJ; Schedule A SALT cap increases to $40,000 (phasing down above $500,000 MAGI to a $10,000 floor); taxpayers age 65+ receive an extra $6,000 bonus deduction.",
        "sections": ["IRC § 164(b)(6)", "IRC § 63(c)", "OBBBA 2025"],
        "source_url": "https://www.irs.gov/newsroom/irs-releases-tax-inflation-adjustments-for-tax-year-2025",
    },
    {
        "id": "us_qbi_199a_bonus_dep_2025",
        "country": "US",
        "date": "2025-07-04",
        "category": "Business, QBI & Depreciation",
        "assessment_year": "2025",
        "title": "Permanent 20% QBI Deduction (§ 199A) & 100% Bonus Depreciation Post-Jan 19, 2025",
        "summary": "OBBBA makes the 20% Qualified Business Income deduction permanent and restores 100% first-year Bonus Depreciation (§ 168(k)) for qualified property placed in service after Jan 19, 2025 alongside $2.5M Section 179 expensing.",
        "sections": ["IRC § 199A", "IRC § 168(k)", "IRC § 179"],
        "source_url": "https://www.irs.gov/newsroom/qualified-business-income-deduction",
    },
    {
        "id": "us_retirement_hsa_limits_2026",
        "country": "US",
        "date": "2025-11-01",
        "category": "Retirement & Health Savings",
        "assessment_year": "2026",
        "title": "2025/2026 401(k) ($23,500 / $24,500), HSA & Standard Deduction Inflation Updates",
        "summary": "401(k) elective deferral limit rises from $23,500 (TY 2025) to $24,500 (TY 2026), with $11,250 super catch-up for ages 60–63. HSA limits are $4,300/$8,550 (2025) and $4,400/$8,750 (2026).",
        "sections": ["IRC § 402(g)", "IRC § 223", "Rev. Proc. 2025-32"],
        "source_url": "https://www.irs.gov/retirement-plans/plan-participant-employee/retirement-topics-401k-and-profit-sharing-plan-contribution-limits",
    },
]


def _sync_http_get_text(url: str, timeout: float = 2.5, headers: Optional[Dict[str, str]] = None) -> Tuple[int, str]:
    """Stdlib urllib HTTPS fallback when httpx is not installed."""
    import urllib.request

    req = urllib.request.Request(url, headers=headers or {"User-Agent": "TaxFiler-LegalCopilot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310 - fixed official gov URLs
        status = getattr(resp, "status", 200)
        body = resp.read().decode("utf-8", errors="replace")
        return int(status), body


async def probe_live_web_status(timeout: float = 2.0) -> bool:
    """Quick cached check of whether outbound HTTPS to official Indian portals is reachable."""
    import asyncio

    cached = _LIVE_CACHE.get("probe")
    now = time.time()
    if cached and (now - cached[0]) < 120.0:
        return bool(cached[1])
    target_url = "https://www.incometax.gov.in/iec/foportal/"
    try:
        try:
            import httpx  # type: ignore

            async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                resp = await client.get(target_url)
                ok = resp.status_code < 500
        except ImportError:
            status, _ = await asyncio.to_thread(_sync_http_get_text, target_url, timeout)
            ok = status < 500
        _LIVE_CACHE["probe"] = (now, ok)
        return ok
    except Exception:
        _LIVE_CACHE["probe"] = (now, False)
        return False


async def fetch_live_pib_finance_updates(timeout: float = 3.0) -> Tuple[List[Dict[str, Any]], bool]:
    """Fetch live Ministry of Finance / CBDT press releases from PIB RSS if internet is reachable."""
    import asyncio

    cached = _LIVE_CACHE.get("pib_rss")
    now = time.time()
    if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1], True

    rss_urls = [
        "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3",
    ]
    headers = {"User-Agent": "TaxFiler-LegalCopilot/1.0 (+https://github.com/ausanyal/TaxFiler)"}
    try:
        for url in rss_urls:
            try:
                import httpx  # type: ignore

                async with httpx.AsyncClient(timeout=timeout, follow_redirects=True, headers=headers) as client:
                    resp = await client.get(url)
                    status_code, raw_xml = resp.status_code, resp.text
            except ImportError:
                status_code, raw_xml = await asyncio.to_thread(_sync_http_get_text, url, timeout, headers)

            if status_code == 200 and "<item" in raw_xml:
                root = ET.fromstring(raw_xml)
                live_items: List[Dict[str, Any]] = []
                for idx, item in enumerate(root.findall(".//item")[:10]):
                    title = (item.findtext("title") or "").strip()
                    link = (item.findtext("link") or "https://pib.gov.in").strip()
                    pub_date = (item.findtext("pubDate") or "").strip()
                    if any(
                        kw in title.lower()
                        for kw in ("tax", "itr", "cbdt", "pan", "tds", "refund", "finance", "gst", "income")
                    ):
                        live_items.append({
                            "id": f"live_pib_{idx+1}",
                            "date": pub_date[:16] if pub_date else dt.date.today().isoformat(),
                            "category": "Live PIB / Ministry of Finance",
                            "assessment_year": "2026-27",
                            "title": title,
                            "summary": "Official Press Information Bureau (Ministry of Finance / CBDT) live release.",
                            "sections": ["CBDT Circular / Notification"],
                            "source_url": link,
                        })
                if live_items:
                    _LIVE_CACHE["pib_rss"] = (now, live_items)
                    return live_items, True
    except Exception:
        pass
    return [], False


async def get_live_tax_law_updates(country: Optional[str] = None) -> Dict[str, Any]:
    """Return merged live CBDT/PIB updates + curated statutory changes across AU, IN, and US."""
    cc: Optional[str] = None
    if country is not None and str(country).strip():
        cc = str(country).strip().upper()
        if cc not in ("AU", "IN", "US"):
            raise ValueError(f"Unsupported country '{country}'. Supported values: AU, IN, US.")

    live_items: List[Dict[str, Any]] = []
    fetched_live = False
    if cc in (None, "IN"):
        live_items, fetched_live = await fetch_live_pib_finance_updates()
        if not fetched_live:
            fetched_live = await probe_live_web_status(timeout=1.5)
        for li in live_items:
            li.setdefault("country", "IN")

    curated = (
        [u for u in CURATED_RECENT_UPDATES if u.get("country") == cc]
        if cc is not None
        else list(CURATED_RECENT_UPDATES)
    )
    updates = live_items + curated
    res: Dict[str, Any] = {
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "live_web_fetched": fetched_live,
        "updates": updates,
    }
    if cc is not None:
        res["country"] = cc
    return res


def _score_kb_entry(entry: Dict[str, Any], question: str, ay: str) -> float:
    q_low = question.lower()
    stopwords = {"the", "and", "for", "with", "how", "what", "when", "does", "can", "are", "is", "in", "of", "to", "a", "an", "on", "my", "do", "i"}
    q_tokens = {t for t in re.findall(r"[a-z0-9]{2,}", q_low) if t not in stopwords}
    title_str = str(entry.get("title", "")).lower()
    sec_str = str(entry.get("section", "")).lower()
    blob = " ".join([
        sec_str,
        title_str,
        str(entry.get("eli5", "")),
        str(entry.get("details", "")),
        str(entry.get("plain_english_summary", "")),
        str(entry.get("formula_or_rule", "")),
        str(entry.get("summary", "")),
        " ".join(str(x) for x in (entry.get("keywords") or [])),
    ]).lower()

    score = 0.0
    for kw in entry.get("keywords") or []:
        kw_s = str(kw).lower().strip()
        if not kw_s:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(kw_s)}(?![a-z0-9])", q_low):
            score += 5.5
        elif kw_s in q_low:
            score += 3.0

    for sec_tok in re.findall(r"\b\d+[a-z]*(?:\(\d+[a-z]*\))?", sec_str):
        if re.search(rf"(?<![a-z0-9]){re.escape(sec_tok)}(?![a-z0-9])", q_low):
            score += 8.0

    title_tokens = {t for t in re.findall(r"[a-z0-9]{2,}", title_str) if t not in stopwords}
    score += len(q_tokens & title_tokens) * 2.5

    blob_tokens = set(re.findall(r"[a-z0-9]{2,}", blob))
    overlap = len(q_tokens & blob_tokens)
    score += overlap * 1.2

    ays = [
        str(x)
        for x in (
            entry.get("assessment_years")
            or entry.get("applicable_ays")
            or entry.get("applicable_fys")
            or entry.get("applicable_tys")
            or []
        )
    ]
    if ay and ay in ays:
        score += 1.5
    return score


async def _try_gemini_grounded_answer(
    question: str, ay: str, kb_context: str, country: str = "IN"
) -> Optional[Dict[str, Any]]:
    """Query Gemini 2.5 Flash with Google Search Grounding when GEMINI_API_KEY is available."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    if country == "AU":
        persona_line = (
            f"You are TaxFiler's Senior Australian Registered Tax Agent & Tax Law Copilot (Target FY {ay}). "
            "Explain clearly in warm, jargon-free English with exact ITAA 1997 / ITAA 1936 / ATO ruling citations and A$ (AUD) examples."
        )
    elif country == "US":
        persona_line = (
            f"You are TaxFiler's Senior US CPA / Enrolled Agent & Tax Law Copilot (Target TY {ay}). "
            "Explain clearly in warm, jargon-free English with exact Internal Revenue Code (IRC) / OBBBA / IRS citations and $ (USD) examples."
        )
    else:
        persona_line = (
            f"You are TaxFiler's Senior Indian Chartered Accountant & Tax Law Copilot (Target AY {ay}). "
            "Explain clearly in warm, jargon-free English with exact Indian Income-tax Act Section citations, "
            "rupee examples in Indian numbering (₹12,75,000), and distinguish Old vs New Regime and Assessment Year rules."
        )

    sys_prompt = f"{persona_line}\n\nVerified Statutory Reference Context:\n{kb_context[:6000]}"

    # 1) Try google-genai with GoogleSearch tool
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore

        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"{sys_prompt}\n\nUser Question: {question}",
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())],
                temperature=0.2,
            ),
        )
        if resp and resp.text:
            grounded_sources: List[Dict[str, str]] = []
            try:
                cands = getattr(resp, "candidates", []) or []
                if cands:
                    gm = getattr(cands[0], "grounding_metadata", None)
                    chunks = getattr(gm, "grounding_chunks", []) if gm else []
                    for ch in chunks or []:
                        web = getattr(ch, "web", None)
                        if web and getattr(web, "uri", None):
                            grounded_sources.append({
                                "title": getattr(web, "title", None) or "Google Search Grounded Official Source",
                                "url": web.uri,
                                "source_type": "gemini_google_search_grounding",
                            })
            except Exception:
                pass
            return {"answer_markdown": resp.text, "sources": grounded_sources}
    except Exception:
        pass

    # 2) httpx REST fallback with google_search grounding tool
    try:
        import httpx

        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        async with httpx.AsyncClient(timeout=8.0) as client:
            r = await client.post(
                url,
                json={
                    "contents": [{"parts": [{"text": f"{sys_prompt}\n\nUser Question: {question}"}]}],
                    "tools": [{"google_search": {}}],
                    "generationConfig": {"temperature": 0.2},
                },
            )
            if r.status_code == 200:
                data = r.json()
                cand = (data.get("candidates") or [{}])[0]
                ans = ((cand.get("content") or {}).get("parts") or [{}])[0].get("text", "")
                sources: List[Dict[str, str]] = []
                for ch in (cand.get("groundingMetadata") or {}).get("groundingChunks") or []:
                    web = ch.get("web") or {}
                    if web.get("uri"):
                        sources.append({
                            "title": web.get("title") or "Grounded Web Source",
                            "url": web["uri"],
                            "source_type": "gemini_google_search_grounding",
                        })
                if ans:
                    return {"answer_markdown": ans, "sources": sources}
    except Exception:
        pass

    return None


def _build_user_context_note(country: str, user_context: Optional[Dict[str, Any]]) -> str:
    if not isinstance(user_context, dict) or not user_context:
        return ""
    notes: List[str] = []
    if country == "AU":
        inc_raw = user_context.get("taxable_income") or user_context.get("gross_salary") or user_context.get("income")
        try:
            inc = float(inc_raw) if inc_raw is not None else 0.0
        except (TypeError, ValueError):
            inc = 0.0
        has_cover = user_context.get("has_private_hospital_cover")
        if has_cover is False and inc > 0:
            if inc > 158000:
                mls_rate, tier = 0.015, "Tier 3 (1.5%)"
            elif inc > 118000:
                mls_rate, tier = 0.0125, "Tier 2 (1.25%)"
            elif inc > 101000:
                mls_rate, tier = 0.01, "Tier 1 (1.0%)"
            else:
                mls_rate, tier = 0.0, "Below A$101,000 threshold (0%)"
            mls_amt = round(inc * mls_rate, 2)
            if mls_amt > 0:
                notes.append(
                    f"Based on your context (taxable income A${inc:,.0f}, no private hospital cover), "
                    f"you fall in MLS {tier}, incurring A${mls_amt:,.2f}/yr in Medicare Levy Surcharge unless covered by eligible private hospital insurance."
                )
            else:
                notes.append(
                    f"Based on your context (taxable income A${inc:,.0f}, no private hospital cover), "
                    "you are under the A$101,000 single MLS threshold (A$0.00 MLS)."
                )
        elif has_cover is True:
            notes.append("With private hospital cover held for the full year, your Medicare Levy Surcharge is A$0.00.")
        elif inc > 0:
            notes.append(f"Context taxable income considered: A${inc:,.0f}.")
    elif country == "US":
        fs = user_context.get("filing_status")
        ent = user_context.get("entity_type")
        inc_raw = user_context.get("taxable_income") or user_context.get("w2_wages") or user_context.get("gross_salary")
        parts: List[str] = []
        if fs:
            parts.append(f"filing status `{fs}`")
        if ent:
            parts.append(f"entity `{ent}`")
        if inc_raw is not None:
            try:
                parts.append(f"income ${float(inc_raw):,.0f}")
            except (TypeError, ValueError):
                pass
        if parts:
            notes.append(f"Tailored to your US profile ({', '.join(parts)}).")
    else:
        inc_raw = user_context.get("taxable_income") or user_context.get("gross_salary")
        reg = user_context.get("regime") or user_context.get("preferred_regime")
        age = user_context.get("age")
        parts = []
        if inc_raw is not None:
            try:
                parts.append(f"income ₹{float(inc_raw):,.0f}")
            except (TypeError, ValueError):
                pass
        if reg:
            parts.append(f"regime `{reg}`")
        if age is not None:
            parts.append(f"age {age}")
        if parts:
            notes.append(f"Tailored to your Indian profile ({', '.join(parts)}).")
    return " ".join(notes)


async def ask_tax_assistant(
    question: str,
    assessment_year: Optional[str] = None,
    country: str = "IN",
    include_live_web: bool = True,
    user_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Answer any AU, IN, or US tax law question using statutory KB + live web retrieval + optional Gemini Search Grounding."""
    q_clean = str(question or "").strip()
    if len(q_clean) < 2:
        raise ValueError("Question must not be empty or whitespace-only (minimum 2 characters).")

    cc = str(country or "IN").strip().upper()
    if cc not in ("AU", "IN", "US"):
        raise ValueError(f"Unsupported country '{country}'. Supported values: AU, IN, US.")

    ctx = user_context if isinstance(user_context, dict) else {}
    ctx_yr = ctx.get("assessment_year") or ctx.get("financial_year") or ctx.get("tax_year")
    if assessment_year is not None and str(assessment_year).strip():
        eff_ay = str(assessment_year).strip()
    elif ctx_yr is not None and str(ctx_yr).strip():
        eff_ay = str(ctx_yr).strip()
    else:
        eff_ay = "2025-26" if cc == "AU" else ("2025" if cc == "US" else "2026-27")

    question = q_clean
    assessment_year = eff_ay

    kb_entries, _ = load_tax_knowledge_base(country=cc)
    scored = sorted(
        ((e, _score_kb_entry(e, question, assessment_year)) for e in kb_entries),
        key=lambda pair: pair[1],
        reverse=True,
    )
    top_entries = [e for e, sc in scored[:3] if sc > 0] or [kb_entries[0]]

    default_act = (
        "ITAA 1997 / ITAA 1936 & ATO Rulings"
        if cc == "AU"
        else ("Internal Revenue Code (Title 26 USC) & OBBBA" if cc == "US" else "Income-tax Act, 1961 (as amended by Finance Act 2025)")
    )
    default_url = (
        "https://www.ato.gov.au/"
        if cc == "AU"
        else ("https://www.irs.gov/" if cc == "US" else "https://www.incometax.gov.in/")
    )
    yr_prefix = "FY" if cc == "AU" else ("TY" if cc == "US" else "AY")

    citations: List[Dict[str, str]] = []
    sources: List[Dict[str, str]] = []
    kb_chunks: List[str] = []

    for entry in top_entries:
        sec = str(entry.get("section") or entry.get("id") or default_act)
        title = str(entry.get("title") or sec)
        eli5 = str(entry.get("eli5") or entry.get("plain_english") or entry.get("plain_english_summary") or entry.get("summary") or "")
        rich_parts = [
            str(entry.get(k)).strip()
            for k in ("details", "plain_english_summary", "formula_or_rule", "explanation", "description")
            if entry.get(k)
        ]
        details = "\n\n".join(rich_parts) if rich_parts else eli5
        ays = (
            entry.get("assessment_years")
            or entry.get("applicable_ays")
            or entry.get("applicable_fys")
            or entry.get("applicable_tys")
            or [assessment_year]
        )
        ay_str = ", ".join(str(x) for x in ays) if isinstance(ays, list) else str(ays)
        official_urls = entry.get("official_urls")
        url = (
            str(official_urls[0])
            if isinstance(official_urls, list) and official_urls
            else str(entry.get("official_url") or entry.get("url") or default_url)
        )

        if cc == "IN":
            act_label = "Income-tax Act, 2025" if "2025" in sec and "Act" in sec else default_act
        else:
            act_label = default_act

        citations.append({
            "section": sec,
            "act": act_label,
            "ay_applicability": f"{yr_prefix} {ay_str}",
            "summary": eli5 or title,
        })
        if not any(s["url"] == url for s in sources):
            sources.append({
                "title": f"Official Statutory Reference — {title}",
                "url": url,
                "source_type": "statutory_knowledge_base",
            })
        kb_chunks.append(f"### {title} ({sec})\n{eli5}\n\n{details}")

    context_note = _build_user_context_note(cc, user_context)
    if context_note:
        kb_chunks.insert(0, f"### Personalized Context Analysis\n{context_note}")

    retrieval_mode = "statutory_knowledge_base"
    if include_live_web and cc == "IN":
        live_items, live_ok = await fetch_live_pib_finance_updates(timeout=2.5)
        if live_ok:
            retrieval_mode = "hybrid_kb_plus_live_web"
            for li in live_items[:2]:
                sources.append({
                    "title": f"PIB Live Update: {li['title']}",
                    "url": li["source_url"],
                    "source_type": "live_pib_rss",
                })

    primary = top_entries[0]
    cand_eli5 = str(primary.get("eli5") or primary.get("plain_english") or "").strip()
    cand_summary = str(primary.get("plain_english_summary") or primary.get("summary") or "").strip()
    if cand_eli5 and cand_summary:
        q_toks = set(re.findall(r"[a-z0-9]{3,}", question.lower()))
        e_hits = len(q_toks & set(re.findall(r"[a-z0-9]{3,}", cand_eli5.lower())))
        s_hits = len(q_toks & set(re.findall(r"[a-z0-9]{3,}", cand_summary.lower())))
        eli5_summary = cand_summary if s_hits > e_hits else cand_eli5
    else:
        eli5_summary = (
            cand_eli5
            or cand_summary
            or f"Here is the verified {cc} statutory rule for {yr_prefix} {assessment_year}."
        )
    if context_note:
        eli5_summary = f"{context_note} {eli5_summary}"

    answer_markdown = (
        f"**Plain-English Summary ({cc} • {yr_prefix} {assessment_year}):** {eli5_summary}\n\n"
        + "\n\n---\n\n".join(kb_chunks[:3])
    )

    if include_live_web:
        grounded = await _try_gemini_grounded_answer(
            question=question,
            ay=assessment_year,
            kb_context="\n\n".join(kb_chunks),
            country=cc,
        )
        if grounded and grounded.get("answer_markdown"):
            answer_markdown = grounded["answer_markdown"]
            retrieval_mode = "gemini_2_5_flash_google_search_grounded"
            for gs in grounded.get("sources", []):
                if not any(s["url"] == gs["url"] for s in sources):
                    sources.append(gs)

    if cc == "AU":
        sources.append({
            "title": "Australian Taxation Office (ATO) — Rates & Individuals Portal",
            "url": "https://www.ato.gov.au/individuals-and-families/your-tax-return",
            "source_type": "official_portal",
        })
        followups = [
            "How does the FY 2025-26 marginal HELP repayment threshold at A$67,000 work?",
            "When does Medicare Levy Surcharge (1.0%–1.5%) trigger without private hospital cover?",
            "How do franking credit offsets and the 50% CGT discount work for Australian residents?",
        ]
    elif cc == "US":
        sources.append({
            "title": "Internal Revenue Service (IRS) — Form 1040 & Business Guidance",
            "url": "https://www.irs.gov/individuals",
            "source_type": "official_portal",
        })
        followups = [
            "How does the 20% QBI deduction (§ 199A) interact with S-Corp Officer W-2 vs K-1 income?",
            "When does the OBBBA $40,000 SALT cap beat the $15,750 / $31,500 standard deduction?",
            "How does 100% post-Jan 19 2025 Bonus Depreciation reduce Schedule C or 1120-S profit?",
        ]
    else:
        sources.append({
            "title": "Income Tax Department e-Filing Portal (Help & Slabs)",
            "url": "https://www.incometax.gov.in/iec/foportal/",
            "source_type": "official_portal",
        })
        followups = [
            "How does Marginal Relief work if my income is ₹12,15,000 in AY 2026-27?",
            "Does Equity STCG (111A) or LTCG (112A) get the ₹60,000 Section 87A rebate?",
            "Which deductions can I still claim inside the New Tax Regime (like 80CCD(2))?",
        ]

    return {
        "country": cc,
        "question": question,
        "answer_markdown": answer_markdown,
        "eli5_summary": eli5_summary,
        "assessment_year": assessment_year,
        "citations": citations,
        "sources": sources,
        "retrieval_mode": retrieval_mode,
        "suggested_followups": followups[:3],
    }
