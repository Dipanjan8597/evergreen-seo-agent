"""Google Search Console (GSC) Performance Monitor & Tier-1 CTR Optimizer Agent."""

from __future__ import annotations
import datetime
import json
import os
from agents.ai_helper import ask_gemini_json

TIER1_ISO3 = {"usa", "gbr", "can", "aus"}


def run_gsc_ctr_analysis(site_cfg: dict, demo: bool = False) -> dict:
    if demo:
        return _demo_gsc_data(site_cfg)

    sa_path = os.getenv("GSC_SERVICE_ACCOUNT_JSON", "service_account.json")
    if not os.path.exists(sa_path):
        return {
            "status": "setup_needed",
            "message": f"GSC Service Account file '{sa_path}' not found. Follow README.md Step 2 to connect free GSC API.",
            "summary": {},
            "drop_alert": False,
            "quick_win_ctr_opportunities": [],
        }

    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build

        creds = service_account.Credentials.from_service_account_file(
            sa_path, scopes=["https://www.googleapis.com/auth/webmasters.readonly"]
        )
        service = build("searchconsole", "v1", credentials=creds)
        prop = site_cfg.get("gsc_property") or site_cfg["url"]

        end_date = datetime.date.today() - datetime.timedelta(days=2)
        start_date = end_date - datetime.timedelta(days=28)

        # Query 1: Daily trend (for sudden drop detection)
        daily_resp = service.searchanalytics().query(
            siteUrl=prop,
            body={
                "startDate": start_date.isoformat(),
                "endDate": end_date.isoformat(),
                "dimensions": ["date"],
                "rowLimit": 35,
            },
        ).execute()
        daily_rows = daily_resp.get("rows", [])
        zero_days = [r["keys"][0] for r in daily_rows if r.get("impressions", 0) == 0]
        drop_alert = len(zero_days) >= 2

        # Query 2: Query + Page + Country (Tier-1 focus)
        qp_resp = service.searchanalytics().query(
            siteUrl=prop,
            body={
                "startDate": start_date.isoformat(),
                "endDate": end_date.isoformat(),
                "dimensions": ["query", "page", "country"],
                "rowLimit": 250,
            },
        ).execute()
        rows = qp_resp.get("rows", [])

        total_clicks = sum(r.get("clicks", 0) for r in daily_rows)
        total_impr = sum(r.get("impressions", 0) for r in daily_rows)
        avg_ctr = round((total_clicks / total_impr * 100), 2) if total_impr else 0.0

        quick_wins = []
        for r in rows:
            query, page, country = r["keys"]
            impr = r.get("impressions", 0)
            clicks = r.get("clicks", 0)
            ctr = round(r.get("ctr", 0) * 100, 2)
            pos = round(r.get("position", 0), 1)
            if impr >= 25 and ctr < 2.5 and 4 <= pos <= 55:
                quick_wins.append({
                    "query": query,
                    "page": page,
                    "country": country.upper(),
                    "tier1": country.lower() in TIER1_ISO3,
                    "impressions": impr,
                    "clicks": clicks,
                    "ctr_pct": ctr,
                    "position": pos,
                })

        quick_wins.sort(key=lambda x: (x["tier1"], x["impressions"]), reverse=True)
        top_wins = quick_wins[:12]
        rewrites = _generate_ctr_rewrites(site_cfg, top_wins)

        return {
            "status": "ok",
            "summary": {
                "window": f"{start_date} to {end_date}",
                "total_clicks": int(total_clicks),
                "total_impressions": int(total_impr),
                "avg_ctr_pct": avg_ctr,
                "zero_impression_days": zero_days,
            },
            "drop_alert": drop_alert,
            "page_metrics": [
                {"page": r["keys"][1], "impressions": r.get("impressions", 0), "clicks": r.get("clicks", 0)}
                for r in rows
            ],
            "quick_win_ctr_opportunities": rewrites,
        }
    except Exception as exc:
        return {
            "status": "error",
            "message": str(exc),
            "summary": {},
            "drop_alert": False,
            "quick_win_ctr_opportunities": [],
        }


def _generate_ctr_rewrites(site_cfg: dict, opportunities: list[dict]) -> list[dict]:
    if not opportunities:
        return []
    fallback = []
    for item in opportunities:
        q = item["query"].title()
        fallback.append({
            **item,
            "suggested_title": f"{q} — Free, Fast & Private Online Tool (No Signup)",
            "suggested_meta": f"Use our free {item['query']} tool right in your browser. Zero quality loss, exact pixel & aspect ratio presets, 100% private. Try it now!",
        })

    prompt = (
        "You are an ethical Tier-1 (US/UK/CA) SEO CTR specialist. "
        f"Website niche: {site_cfg['niche']}. "
        "For each item below, write a compelling, honest, high-CTR Title (50-60 chars) "
        "and Meta Description (135-155 chars) that matches user intent without clickbait. "
        "Return ONLY a JSON array matching the input order with keys: "
        "query, page, country, tier1, impressions, clicks, ctr_pct, position, suggested_title, suggested_meta.\n\n"
        + json.dumps(opportunities[:8])
    )
    return ask_gemini_json(prompt, fallback)


def _demo_gsc_data(site_cfg: dict) -> dict:
    sample_wins = [
        {
            "query": "aspect ratio image fitter online free",
            "page": site_cfg["url"],
            "country": "USA",
            "tier1": True,
            "impressions": 4200,
            "clicks": 5,
            "ctr_pct": 0.12,
            "position": 18.4,
        },
        {
            "query": "compress image to 50kb without losing quality",
            "page": site_cfg["url"],
            "country": "GBR",
            "tier1": True,
            "impressions": 3150,
            "clicks": 3,
            "ctr_pct": 0.10,
            "position": 24.1,
        },
        {
            "query": "resize photo for instagram 4:5 no crop",
            "page": site_cfg["url"],
            "country": "CAN",
            "tier1": True,
            "impressions": 1890,
            "clicks": 2,
            "ctr_pct": 0.11,
            "position": 14.7,
        },
    ]
    return {
        "status": "demo",
        "summary": {
            "window": "Last 90 days (from user GSC screenshot baseline)",
            "total_clicks": 36,
            "total_impressions": 28900,
            "avg_ctr_pct": 0.1,
            "zero_impression_days": ["2026-11-18", "2026-11-24"],
        },
        "drop_alert": True,
        "quick_win_ctr_opportunities": _generate_ctr_rewrites(site_cfg, sample_wins),
    }
