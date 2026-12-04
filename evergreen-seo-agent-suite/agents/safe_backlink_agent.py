"""100% White-Hat Backlink Prospecting, Anchor Diversity & Internal Link Graph Agent."""

from __future__ import annotations
from agents.ai_helper import ask_gemini


WHITE_HAT_DIRECTORIES = [
    {"platform": "Mozilla Add-ons (AMO)", "type": "NoFollow / High Trust", "action": "Optimize listing description & changelog with link to tool pages"},
    {"platform": "Chrome Web Store", "type": "NoFollow / High Trust", "action": "Publish companion Chrome extension linking to yourfitting.net"},
    {"platform": "Product Hunt", "type": "DoFollow / High Authority", "action": "Launch as a free privacy-first browser image fitter utility"},
    {"platform": "AlternativeTo", "type": "NoFollow / Niche Targeted", "action": "List as a free, private alternative to TinyPNG / Canva Resizer"},
    {"platform": "SaaSHub & Toolify", "type": "Mixed DoFollow/NoFollow", "action": "Submit verified free utility profile for Tier-1 discovery"},
    {"platform": "GitHub Open-Source Mini-Tool", "type": "NoFollow / Developer Trust", "action": "Release a small open-source aspect-ratio calculator README linking back"},
]


def run_safe_backlink_strategy(site_cfg: dict, audit_data: dict) -> dict:
    # 1. Internal Link Graph Audit (find orphan pages)
    graph = audit_data.get("internal_graph", {})
    inbound_counts = {url: 0 for url in graph}
    for src, targets in graph.items():
        for t in targets:
            if t in inbound_counts and t != src:
                inbound_counts[t] += 1

    orphan_pages = [u for u, c in inbound_counts.items() if c == 0 and u != audit_data.get("site_url")]

    # 2. Safe Anchor-Text & DoFollow/NoFollow Mix Guidelines
    safe_profile_target = {
        "ratio_guideline": "Natural mix (~60-70% DoFollow editorial/resource links, ~30-40% NoFollow/UGC/directory links)",
        "anchor_distribution": {
            "Branded (e.g., YourFitting, yourfitting.net)": "55-65%",
            "Naked URL / Generic (e.g., visit tool, here)": "20-25%",
            "Partial-Match Descriptive (e.g., free aspect ratio fitter)": "10-15%",
            "Exact-Match Keyword": "<5% (keeps you 100% safe from Google Link Spam penalties)",
        },
        "strict_prohibitions": [
            "NEVER use automated backlink generators, GSA blasts, PBNs, or paid link farms.",
            "NEVER swap excessive reciprocal links or comment spam.",
        ],
    }

    # 3. Draft a White-Hat Outreach Email Template (Human reviews & sends)
    default_email = (
        f"Subject: Quick free resource suggestion for your image optimization guide\n\n"
        f"Hi [Editor Name],\n\n"
        f"I noticed your article on image sizing and web performance. "
        f"I built a 100% free, browser-side (no server upload) aspect-ratio fitter and compressor at {site_cfg['url']} "
        f"that helps creators resize photos to exact platform dimensions without losing quality.\n\n"
        f"If you think your readers would find a privacy-first free tool helpful, feel free to include it as a resource. "
        f"No pressure at all — thanks for putting together such a clear guide!\n\n"
        f"Best regards,\n[Your Name]"
    )
    outreach_template = ask_gemini(
        f"Write a short, polite, 100% white-hat resource-page backlink outreach email for {site_cfg['url']} ({site_cfg['niche']}). Keep it under 110 words.",
        fallback=default_email,
    )

    return {
        "orphan_pages_needing_internal_links": orphan_pages,
        "recommended_safe_directories": WHITE_HAT_DIRECTORIES,
        "safe_link_profile_guidelines": safe_profile_target,
        "white_hat_outreach_email_draft": outreach_template,
    }
