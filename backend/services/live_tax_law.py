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
        "date": "2025-04-01",
        "category": "TDS Relief",
        "assessment_year": "2026-27",
        "title": "Higher TDS Exemption Thresholds on Bank FD Interest (194A), Rent (194I) & Freelance (194J)",
        "summary": "FD interest TDS free threshold raised to ₹50,000 (₹1,00,000 for Senior Citizens) u/s 194A; Foreign remittance LRS TCS threshold raised from ₹7L to ₹10L u/s 206C(1G).",
        "sections": ["194A", "194I", "194J", "206C(1G)"],
        "source_url": "https://www.incometax.gov.in/",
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


async def get_live_tax_law_updates() -> Dict[str, Any]:
    """Return merged live CBDT/PIB updates + curated statutory changes across AYs."""
    live_items, fetched_live = await fetch_live_pib_finance_updates()
    if not fetched_live:
        fetched_live = await probe_live_web_status(timeout=1.5)

    updates = live_items + CURATED_RECENT_UPDATES
    return {
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "live_web_fetched": fetched_live,
        "updates": updates,
    }


def _score_kb_entry(entry: Dict[str, Any], question: str, ay: str) -> float:
    q_low = question.lower()
    q_tokens = set(re.findall(r"[a-z0-9]{2,}", q_low))
    blob = " ".join([
        str(entry.get("section", "")),
        str(entry.get("title", "")),
        str(entry.get("eli5", "")),
        str(entry.get("details", "")),
        str(entry.get("summary", "")),
        " ".join(str(x) for x in (entry.get("keywords") or [])),
    ]).lower()

    score = 0.0
    for kw in entry.get("keywords") or []:
        kw_s = str(kw).lower()
        if kw_s and kw_s in q_low:
            score += 4.5

    sec_str = str(entry.get("section", "")).lower()
    for sec_tok in re.findall(r"\b\d+[a-z]*(?:\(\d+[a-z]*\))?", sec_str):
        if sec_tok in q_low:
            score += 6.0

    blob_tokens = set(re.findall(r"[a-z0-9]{2,}", blob))
    overlap = len(q_tokens & blob_tokens)
    score += overlap * 1.2

    ays = [str(x) for x in (entry.get("assessment_years") or entry.get("applicable_ays") or [])]
    if ay and ay in ays:
        score += 1.5
    return score


async def _try_gemini_grounded_answer(
    question: str, ay: str, kb_context: str
) -> Optional[Dict[str, Any]]:
    """Query Gemini 2.5 Flash with Google Search Grounding when GEMINI_API_KEY is available."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    sys_prompt = (
        f"You are TaxFiler's Senior Indian Chartered Accountant & Tax Law Copilot (Target {ay}). "
        "Explain clearly in warm, jargon-free English with exact Indian Income-tax Act Section citations, "
        "rupee examples in Indian numbering (₹12,75,000), and distinguish Old vs New Regime and Assessment Year rules.\n\n"
        f"Verified Statutory Reference Context:\n{kb_context[:6000]}"
    )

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


async def ask_tax_assistant(
    question: str,
    assessment_year: str = "2026-27",
    country: str = "IN",
    include_live_web: bool = True,
) -> Dict[str, Any]:
    """Answer any Indian/US tax law question using statutory KB + live web retrieval + optional Gemini Search Grounding."""
    kb_entries, _ = load_tax_knowledge_base()
    scored = sorted(
        ((e, _score_kb_entry(e, question, assessment_year)) for e in kb_entries),
        key=lambda pair: pair[1],
        reverse=True,
    )
    top_entries = [e for e, sc in scored[:3] if sc > 0] or [kb_entries[0]]

    citations: List[Dict[str, str]] = []
    sources: List[Dict[str, str]] = []
    kb_chunks: List[str] = []

    for entry in top_entries:
        sec = str(entry.get("section") or entry.get("id") or "Income-tax Act, 1961")
        title = str(entry.get("title") or sec)
        eli5 = str(entry.get("eli5") or entry.get("plain_english") or entry.get("plain_english_summary") or entry.get("summary") or "")
        rich_parts = [
            str(entry.get(k)).strip()
            for k in ("details", "plain_english_summary", "formula_or_rule", "explanation", "description")
            if entry.get(k)
        ]
        details = "\n\n".join(rich_parts) if rich_parts else eli5
        ays = entry.get("assessment_years") or entry.get("applicable_ays") or [assessment_year]
        ay_str = ", ".join(str(x) for x in ays) if isinstance(ays, list) else str(ays)
        official_urls = entry.get("official_urls")
        url = (
            str(official_urls[0])
            if isinstance(official_urls, list) and official_urls
            else str(entry.get("official_url") or entry.get("url") or "https://www.incometax.gov.in/")
        )

        citations.append({
            "section": sec,
            "act": "Income-tax Act, 2025" if "2025" in sec and "Act" in sec else "Income-tax Act, 1961 (as amended by Finance Act 2025)",
            "ay_applicability": f"AY {ay_str}",
            "summary": eli5 or title,
        })
        if not any(s["url"] == url for s in sources):
            sources.append({
                "title": f"Official Statutory Reference — {title}",
                "url": url,
                "source_type": "statutory_knowledge_base",
            })
        kb_chunks.append(f"### {title} ({sec})\n{eli5}\n\n{details}")

    retrieval_mode = "statutory_knowledge_base"
    live_items: List[Dict[str, Any]] = []
    if include_live_web:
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
    eli5_summary = str(
        primary.get("eli5")
        or primary.get("plain_english")
        or primary.get("summary")
        or "Here is the verified statutory rule for your Assessment Year."
    )
    answer_markdown = (
        f"**Plain-English Summary ({assessment_year}):** {eli5_summary}\n\n"
        + "\n\n---\n\n".join(kb_chunks[:2])
    )

    if include_live_web:
        grounded = await _try_gemini_grounded_answer(
            question=question,
            ay=assessment_year,
            kb_context="\n\n".join(kb_chunks),
        )
        if grounded and grounded.get("answer_markdown"):
            answer_markdown = grounded["answer_markdown"]
            retrieval_mode = "gemini_2_5_flash_google_search_grounded"
            for gs in grounded.get("sources", []):
                if not any(s["url"] == gs["url"] for s in sources):
                    sources.append(gs)

    sources.append({
        "title": "Income Tax Department e-Filing Portal (Help & Slabs)",
        "url": "https://www.incometax.gov.in/iec/foportal/",
        "source_type": "official_portal",
    })

    followups = [
        "How does Marginal Relief work if my income is ₹12,15,000 in AY 2026-27?",
        "Does Equity STCG (111A) or LTCG (112A) get the ₹60,000 Section 87A rebate?",
        "Which deductions can I still claim inside the New Tax Regime (like 80CCD(2))?",
        "Should I file a Revised Return u/s 139(5), Rectification u/s 154, or ITR-U u/s 139(8A)?",
    ]

    return {
        "question": question,
        "answer_markdown": answer_markdown,
        "eli5_summary": eli5_summary,
        "assessment_year": assessment_year,
        "citations": citations,
        "sources": sources,
        "retrieval_mode": retrieval_mode,
        "suggested_followups": followups[:3],
    }
