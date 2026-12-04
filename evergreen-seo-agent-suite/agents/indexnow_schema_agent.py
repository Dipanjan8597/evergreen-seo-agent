"""Instant IndexNow Submission (Free) & Auto JSON-LD Rich-Snippet Schema Agent."""

from __future__ import annotations
import json
import os
from urllib.parse import urlparse
import requests


def run_indexnow_and_schema(site_cfg: dict, healthy_urls: list[str], out_dir: str, demo: bool = False) -> dict:
    base_url = site_cfg["url"].rstrip("/")
    host = urlparse(base_url).netloc
    key = (site_cfg.get("indexnow_key") or os.getenv("INDEXNOW_KEY", "")).strip()

    # 1. Generate WebApplication + FAQPage JSON-LD Schema for higher CTR rich snippets
    schema_obj = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebApplication",
                "name": site_cfg["name"],
                "url": base_url + "/",
                "applicationCategory": "MultimediaApplication",
                "operatingSystem": "All",
                "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                "description": f"Free, privacy-first {site_cfg['niche']} running directly in your browser.",
            },
            {
                "@type": "FAQPage",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": f"Is {site_cfg['name']} completely free to use?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": f"Yes, {site_cfg['name']} is 100% free with no signup or watermarks.",
                        },
                    },
                    {
                        "@type": "Question",
                        "name": "Are my uploaded images private and secure?",
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": "Yes, processing happens safely with privacy-first handling and no permanent file storage.",
                        },
                    },
                ],
            },
        ],
    }

    schema_dir = os.path.join(out_dir, "schema", site_cfg["slug"])
    os.makedirs(schema_dir, exist_ok=True)
    schema_path = os.path.join(schema_dir, "schema_snippet.html")
    with open(schema_path, "w", encoding="utf-8") as fh:
        fh.write('<script type="application/ld+json">\n')
        fh.write(json.dumps(schema_obj, indent=2))
        fh.write("\n</script>\n")

    # 2. Ping IndexNow (Bing, Yandex, DuckDuckGo, AI search crawlers — 100% Free)
    indexnow_result = {"status": "skipped", "reason": "Add indexnow_key in sites.json or GitHub Secret to enable instant free indexing."}
    if demo:
        indexnow_result = {"status": "demo_ready", "urls_queued": len(healthy_urls), "endpoint": "https://api.indexnow.org/indexnow"}
    elif key and healthy_urls:
        payload = {
            "host": host,
            "key": key,
            "keyLocation": f"{base_url}/{key}.txt",
            "urlList": healthy_urls[:100],
        }
        try:
            r = requests.post("https://api.indexnow.org/indexnow", json=payload, timeout=12)
            indexnow_result = {
                "status": "submitted" if r.status_code in (200, 202) else "error",
                "http_code": r.status_code,
                "urls_submitted": len(healthy_urls[:100]),
            }
        except Exception as exc:
            indexnow_result = {"status": "error", "error": str(exc)}

    return {
        "schema_snippet_path": schema_path,
        "schema_preview": json.dumps(schema_obj, indent=2)[:700] + "\n...",
        "indexnow": indexnow_result,
    }
