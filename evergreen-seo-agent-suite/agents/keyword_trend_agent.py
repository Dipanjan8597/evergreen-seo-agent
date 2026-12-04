"""Tier-1 High-Demand, Low-Competition Keyword, Trend & Safe Programmatic SEO Agent."""

from __future__ import annotations
import requests
import xml.etree.ElementTree as ET
from agents.ai_helper import ask_gemini_json

HIGH_INTENT_MODIFIERS = [
    "without losing quality", "exact pixels", "kb", "mb", "instagram",
    "youtube", "passport", "linkedin", "shopify", "etsy", "free", "online",
    "batch", "bulk", "4:5", "16:9", "1:1", "webp", "png", "jpg", "no crop"
]


def fetch_google_autocomplete(seed: str, gl: str = "us") -> list[str]:
    """Queries public Google Suggest endpoint targeted to a Tier-1 country (us/gb/ca/au)."""
    url = "https://suggestqueries.google.com/complete/search"
    params = {"client": "firefox", "q": seed, "hl": "en", "gl": gl}
    try:
        r = requests.get(url, params=params, timeout=8)
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, list) and len(data) > 1:
                return [s for s in data[1] if isinstance(s, str)]
    except Exception:
        pass
    return []


def fetch_daily_trends(geo: str = "US") -> list[str]:
    """Fetches public Google Trends daily RSS feed for Tier-1 trend radar."""
    url = f"https://trends.google.com/trending/rss?geo={geo}"
    try:
        r = requests.get(url, timeout=8)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.content)
        titles = []
        for item in root.findall(".//item/title"):
            if item.text:
                titles.append(item.text.strip())
        return titles[:10]
    except Exception:
        return []


def score_keyword(kw: str) -> dict:
    words = kw.lower().split()
    wc = len(words)
    # Long-tail (4-7 words) = lower competition, higher conversion
    length_score = 35 if 4 <= wc <= 7 else (20 if wc >= 3 else 10)
    modifier_hits = sum(1 for m in HIGH_INTENT_MODIFIERS if m in kw.lower())
    intent_score = min(45, modifier_hits * 18)
    specificity_score = 20 if any(ch.isdigit() for ch in kw) else 10
    total = min(99, length_score + intent_score + specificity_score)
    competition = "Low" if total >= 65 else ("Medium" if total >= 45 else "High")
    return {"opportunity_score": total, "estimated_competition": competition, "word_count": wc}


def run_keyword_research(site_cfg: dict, countries: list[str], demo: bool = False) -> dict:
    if demo:
        return _demo_keywords(site_cfg)

    discovered = {}
    for seed in site_cfg.get("seed_keywords", [])[:5]:
        for c in countries[:3]:  # US, GB, CA
            suggestions = fetch_google_autocomplete(seed, gl=c.lower())
            for s in suggestions:
                key = s.lower().strip()
                if key not in discovered:
                    metrics = score_keyword(key)
                    discovered[key] = {
                        "keyword": s,
                        "countries": [c],
                        **metrics,
                    }
                elif c not in discovered[key]["countries"]:
                    discovered[key]["countries"].append(c)

    ranked = sorted(
        discovered.values(),
        key=lambda x: (x["opportunity_score"], len(x["countries"])),
        reverse=True,
    )[:20]

    trends_us = fetch_daily_trends("US")
    pseo_plan = _build_safe_pseo_blueprint(site_cfg, ranked[:8])

    return {
        "target_countries": countries,
        "top_tier1_keywords": ranked,
        "us_trend_radar": trends_us,
        "safe_programmatic_seo_blueprint": pseo_plan,
    }


def _build_safe_pseo_blueprint(site_cfg: dict, top_kws: list[dict]) -> list[dict]:
    """Creates a Google-safe Programmatic SEO plan (zero Scaled Content Abuse)."""
    fallback = []
    for k in top_kws[:5]:
        slug = "-".join(k["keyword"].lower().split()[:6])
        fallback.append({
            "slug": f"/tools/{slug}",
            "target_keyword": k["keyword"],
            "unique_value_requirement": (
                "Pre-loaded preset dimensions/KB slider + live before/after file-size preview "
                "+ 500-word original tutorial + platform-specific spec table + 4 unique FAQs."
            ),
            "adsense_safety_check": "PASS if human-reviewed & >450 words of unique helpful context.",
        })
    return fallback


def _demo_keywords(site_cfg: dict) -> dict:
    seeds = [
        ("resize image for instagram 4:5 without cropping", ["US", "GB", "CA"]),
        ("compress jpg to 50kb online free without losing quality", ["US", "GB", "AU"]),
        ("fit photo to 16:9 youtube thumbnail exact pixels", ["US", "CA"]),
        ("resize product image for etsy listing 2000x2000", ["US", "GB"]),
        ("convert png to webp under 100kb for website speed", ["US", "GB", "CA", "AU"]),
        ("passport photo resizer 2x2 inches usa free online", ["US"]),
        ("linkedin banner image resizer 1584x396 no blur", ["US", "GB", "CA"]),
    ]
    ranked = [
        {"keyword": kw, "countries": cs, **score_keyword(kw)}
        for kw, cs in seeds
    ]
    ranked.sort(key=lambda x: x["opportunity_score"], reverse=True)
    return {
        "target_countries": ["US", "GB", "CA", "AU"],
        "top_tier1_keywords": ranked,
        "us_trend_radar": ["AI photo editing presets", "Etsy seller image rules 2026", "WebP Core Web Vitals"],
        "safe_programmatic_seo_blueprint": _build_safe_pseo_blueprint(site_cfg, ranked),
    }
