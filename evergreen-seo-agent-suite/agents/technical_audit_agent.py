"""Technical SEO, On-Page Bug Fixer, Uptime, Core Web Vitals & AdSense Readiness Agent."""

from __future__ import annotations
import os
import re
import time
from collections import deque
from urllib.parse import urljoin, urlparse
import xml.etree.ElementTree as ET
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "EvergreenSEOAgent/1.0 (+https://developers.google.com/search/docs/crawling-indexing/overview-google-crawlers)"
}

ADSENSE_TRUST_SLUGS = {
    "about": ["about", "about-us"],
    "contact": ["contact", "contact-us"],
    "privacy": ["privacy", "privacy-policy"],
    "terms": ["terms", "terms-of-service", "terms-and-conditions"],
    "disclaimer": ["disclaimer"],
}


def fetch_url(url: str, timeout: int = 12):
    start = time.time()
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        elapsed_ms = int((time.time() - start) * 1000)
        return resp, elapsed_ms, None
    except Exception as exc:
        elapsed_ms = int((time.time() - start) * 1000)
        return None, elapsed_ms, str(exc)


def check_pagespeed(url: str) -> dict:
    """Uses Google's free PageSpeed Insights API for mobile Core Web Vitals."""
    endpoint = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
    params = {
        "url": url,
        "strategy": "mobile",
        "category": ["performance", "seo", "accessibility", "best-practices"],
    }
    api_key = os.getenv("PAGESPEED_API_KEY", "").strip()
    if api_key:
        params["key"] = api_key
    try:
        r = requests.get(endpoint, params=params, timeout=30)
        if r.status_code != 200:
            return {"status": "unavailable", "http_code": r.status_code}
        data = r.json()
        cats = data.get("lighthouseResult", {}).get("categories", {})
        audits = data.get("lighthouseResult", {}).get("audits", {})
        return {
            "status": "ok",
            "performance": int((cats.get("performance", {}).get("score") or 0) * 100),
            "seo": int((cats.get("seo", {}).get("score") or 0) * 100),
            "accessibility": int((cats.get("accessibility", {}).get("score") or 0) * 100),
            "best_practices": int((cats.get("best-practices", {}).get("score") or 0) * 100),
            "lcp": audits.get("largest-contentful-paint", {}).get("displayValue", "N/A"),
            "cls": audits.get("cumulative-layout-shift", {}).get("displayValue", "N/A"),
            "tbt": audits.get("total-blocking-time", {}).get("displayValue", "N/A"),
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def parse_sitemap_urls(base_url: str, limit: int = 40) -> tuple[bool, list[str]]:
    sitemap_url = urljoin(base_url, "/sitemap.xml")
    resp, _, err = fetch_url(sitemap_url, timeout=10)
    if err or not resp or resp.status_code != 200:
        return False, []
    urls = []
    try:
        root = ET.fromstring(resp.content)
        for elem in root.iter():
            if elem.tag.endswith("loc") and elem.text:
                urls.append(elem.text.strip())
                if len(urls) >= limit:
                    break
        return True, urls
    except Exception:
        return True, []


def run_technical_audit(site_cfg: dict, demo: bool = False) -> dict:
    base_url = site_cfg["url"].rstrip("/") + "/"
    if demo:
        return _demo_audit(site_cfg)

    parsed_base = urlparse(base_url)
    domain = parsed_base.netloc
    max_pages = int(site_cfg.get("max_crawl_pages", 30))

    # 1. Root uptime, robots.txt, ads.txt, sitemap.xml
    root_resp, root_ms, root_err = fetch_url(base_url)
    robots_resp, _, _ = fetch_url(urljoin(base_url, "/robots.txt"))
    ads_resp, _, _ = fetch_url(urljoin(base_url, "/ads.txt"))
    has_sitemap, sitemap_urls = parse_sitemap_urls(base_url, limit=max_pages)

    robots_ok = bool(robots_resp and robots_resp.status_code == 200)
    robots_blocks_all = False
    if robots_ok and re.search(r"Disallow:\s*/\s*$", robots_resp.text, re.MULTILINE):
        robots_blocks_all = True

    # 2. BFS Crawl up to max_pages
    queue = deque([base_url] + sitemap_urls[:max_pages])
    visited = set()
    pages = []
    broken_links = []
    internal_graph = {}
    found_trust_pages = {k: False for k in ADSENSE_TRUST_SLUGS}

    while queue and len(visited) < max_pages:
        url = queue.popleft().split("#")[0]
        if url in visited:
            continue
        if urlparse(url).netloc != domain:
            continue
        visited.add(url)

        resp, ms, err = fetch_url(url)
        if err or not resp:
            broken_links.append({"url": url, "status": "connection_error", "detail": err})
            continue
        if resp.status_code >= 400:
            broken_links.append({"url": url, "status": resp.status_code, "detail": "HTTP error"})
            continue

        ct = resp.headers.get("Content-Type", "")
        if "text/html" not in ct.lower():
            continue

        soup = BeautifulSoup(resp.text, "lxml")
        title = soup.title.string.strip() if soup.title and soup.title.string else ""
        meta_desc_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        meta_desc = (meta_desc_tag.get("content") or "").strip() if meta_desc_tag else ""
        canonical_tag = soup.find("link", rel=lambda v: v and "canonical" in v)
        canonical = canonical_tag.get("href", "").strip() if canonical_tag else ""
        viewport_tag = soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)})
        h1s = [h.get_text(" ", strip=True) for h in soup.find_all("h1")]
        imgs = soup.find_all("img")
        missing_alt = sum(1 for i in imgs if not (i.get("alt") or "").strip())
        schemas = soup.find_all("script", type="application/ld+json")

        # Word count excluding scripts/styles
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        words = len(soup.get_text(" ", strip=True).split())

        # Internal links & trust pages
        out_links = set()
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"]).split("#")[0]
            p = urlparse(href)
            if p.netloc == domain and p.scheme in ("http", "https"):
                out_links.add(href)
                path_slug = p.path.strip("/").lower()
                for trust_key, slugs in ADSENSE_TRUST_SLUGS.items():
                    if any(s in path_slug for s in slugs):
                        found_trust_pages[trust_key] = True
                if href not in visited and len(visited) + len(queue) < max_pages * 2:
                    queue.append(href)

        internal_graph[url] = list(out_links)

        issues = []
        if not title:
            issues.append("Missing <title> tag")
        elif len(title) < 30 or len(title) > 62:
            issues.append(f"Title length {len(title)} chars (target 35-60)")
        if not meta_desc:
            issues.append("Missing meta description")
        elif len(meta_desc) < 110 or len(meta_desc) > 160:
            issues.append(f"Meta description length {len(meta_desc)} chars (target 120-155)")
        if len(h1s) == 0:
            issues.append("Missing H1 heading")
        elif len(h1s) > 1:
            issues.append(f"Multiple H1 tags ({len(h1s)})")
        if not canonical:
            issues.append("Missing canonical tag")
        if not viewport_tag:
            issues.append("Missing mobile viewport tag")
        if missing_alt > 0:
            issues.append(f"{missing_alt} image(s) missing alt text")
        if len(schemas) == 0:
            issues.append("No JSON-LD structured data (Schema.org)")
        if words < 300:
            issues.append(f"Thin content ({words} words; AdSense prefers 400+ words of helpful context)")

        pages.append({
            "url": url,
            "status": resp.status_code,
            "response_ms": ms,
            "title": title,
            "meta_description": meta_desc,
            "h1_count": len(h1s),
            "word_count": words,
            "missing_alt": missing_alt,
            "has_schema": len(schemas) > 0,
            "has_canonical": bool(canonical),
            "issues": issues,
        })

    # Compute health score & bug-fix patches
    pagespeed = check_pagespeed(base_url)
    bug_fixes = _generate_bug_fixes(
        base_url, site_cfg, root_resp, robots_ok, robots_blocks_all,
        has_sitemap, bool(ads_resp and ads_resp.status_code == 200),
        found_trust_pages, pages, broken_links
    )
    score = _compute_health_score(
        root_resp, robots_ok, robots_blocks_all, has_sitemap,
        found_trust_pages, pages, broken_links
    )

    return {
        "site_url": base_url,
        "uptime_ok": bool(root_resp and root_resp.status_code == 200 and not root_err),
        "root_response_ms": root_ms,
        "https_enabled": base_url.startswith("https://"),
        "robots_ok": robots_ok,
        "robots_blocks_all": robots_blocks_all,
        "sitemap_ok": has_sitemap,
        "ads_txt_ok": bool(ads_resp and ads_resp.status_code == 200),
        "adsense_trust_pages": found_trust_pages,
        "pagespeed": pagespeed,
        "pages_crawled": len(pages),
        "pages": pages,
        "broken_links": broken_links,
        "internal_graph": internal_graph,
        "health_score": score,
        "bug_fixes": bug_fixes,
    }


def _compute_health_score(root_resp, robots_ok, robots_blocks_all, has_sitemap, trust_pages, pages, broken_links) -> int:
    score = 100
    if not root_resp or root_resp.status_code != 200:
        score -= 40
    if not robots_ok or robots_blocks_all:
        score -= 15
    if not has_sitemap:
        score -= 10
    missing_trust = sum(1 for k in ("about", "contact", "privacy", "terms") if not trust_pages.get(k))
    score -= missing_trust * 5
    score -= min(15, len(broken_links) * 5)
    if pages:
        thin_ratio = sum(1 for p in pages if p["word_count"] < 300) / len(pages)
        no_schema_ratio = sum(1 for p in pages if not p["has_schema"]) / len(pages)
        score -= int(thin_ratio * 15)
        score -= int(no_schema_ratio * 10)
    return max(5, min(100, score))


def _generate_bug_fixes(base_url, site_cfg, root_resp, robots_ok, robots_blocks_all, has_sitemap, ads_txt_ok, trust_pages, pages, broken_links) -> list[dict]:
    fixes = []
    if not root_resp or root_resp.status_code != 200:
        fixes.append({
            "priority": "CRITICAL",
            "issue": "Homepage unreachable or non-200 status",
            "fix": "Check hosting uptime, DNS, and SSL certificate immediately. Downtime causes sudden Search Console impression drops to 0."
        })
    if robots_blocks_all:
        fixes.append({
            "priority": "CRITICAL",
            "issue": "robots.txt blocks search engine crawlers (Disallow: /)",
            "fix": f"Replace robots.txt with:\nUser-agent: *\nAllow: /\nSitemap: {base_url}sitemap.xml"
        })
    elif not robots_ok:
        fixes.append({
            "priority": "HIGH",
            "issue": "Missing robots.txt",
            "fix": f"Create /robots.txt containing:\nUser-agent: *\nAllow: /\nSitemap: {base_url}sitemap.xml"
        })
    if not has_sitemap:
        fixes.append({
            "priority": "HIGH",
            "issue": "Missing or invalid /sitemap.xml",
            "fix": "Generate an XML sitemap listing all canonical tool & guide URLs and submit it in Google Search Console."
        })
    missing_trust = [k for k in ("about", "contact", "privacy", "terms") if not trust_pages.get(k)]
    if missing_trust:
        fixes.append({
            "priority": "HIGH (AdSense)",
            "issue": f"Missing essential AdSense trust pages: {', '.join(missing_trust)}",
            "fix": "Publish original About Us, Contact Us, Privacy Policy (mentioning Google AdSense/cookies), and Terms pages linked clearly in the site footer."
        })
    if not ads_txt_ok and site_cfg.get("adsense_target"):
        fixes.append({
            "priority": "MEDIUM (AdSense)",
            "issue": "ads.txt not found at root",
            "fix": "Once AdSense gives your publisher ID, place /ads.txt at the root domain (google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0)."
        })
    thin_pages = [p["url"] for p in pages if p["word_count"] < 300]
    if thin_pages:
        fixes.append({
            "priority": "HIGH (AdSense & SEO)",
            "issue": f"{len(thin_pages)} page(s) have thin content (<300 words)",
            "fix": "Add 400-700 words of genuinely helpful how-to steps, pixel/aspect-ratio reference tables, privacy details (browser-side processing), and FAQs below each tool."
        })
    no_schema = [p["url"] for p in pages if not p["has_schema"]]
    if no_schema:
        fixes.append({
            "priority": "MEDIUM (CTR Boost)",
            "issue": f"{len(no_schema)} page(s) lack JSON-LD Schema markup",
            "fix": "Add WebApplication + FAQPage JSON-LD schema to earn rich snippets and boost CTR from 0.1% toward 2-4%+."
        })
    if broken_links:
        fixes.append({
            "priority": "HIGH",
            "issue": f"{len(broken_links)} broken internal URL(s) detected",
            "fix": "Fix or 301-redirect broken URLs: " + ", ".join(b["url"] for b in broken_links[:5])
        })
    return fixes


def _demo_audit(site_cfg: dict) -> dict:
    base_url = site_cfg["url"].rstrip("/") + "/"
    pages = [
        {
            "url": base_url,
            "status": 200,
            "response_ms": 280,
            "title": "YourFitting - Image Resizer",
            "meta_description": "Resize images online.",
            "h1_count": 1,
            "word_count": 145,
            "missing_alt": 2,
            "has_schema": False,
            "has_canonical": False,
            "issues": [
                "Title length 27 chars (target 35-60)",
                "Meta description length 21 chars (target 120-155)",
                "Missing canonical tag",
                "No JSON-LD structured data (Schema.org)",
                "Thin content (145 words; AdSense prefers 400+ words of helpful context)"
            ],
        }
    ]
    trust = {"about": False, "contact": False, "privacy": True, "terms": False, "disclaimer": False}
    fixes = _generate_bug_fixes(base_url, site_cfg, type("R", (), {"status_code": 200})(), True, False, False, False, trust, pages, [])
    return {
        "site_url": base_url,
        "uptime_ok": True,
        "root_response_ms": 280,
        "https_enabled": True,
        "robots_ok": True,
        "robots_blocks_all": False,
        "sitemap_ok": False,
        "ads_txt_ok": False,
        "adsense_trust_pages": trust,
        "pagespeed": {"status": "demo", "performance": 86, "seo": 78, "accessibility": 88, "best_practices": 92, "lcp": "2.1 s", "cls": "0.02", "tbt": "120 ms"},
        "pages_crawled": len(pages),
        "pages": pages,
        "broken_links": [],
        "internal_graph": {base_url: []},
        "health_score": 52,
        "bug_fixes": fixes,
    }
