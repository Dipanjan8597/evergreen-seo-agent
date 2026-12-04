"""Master Multi-Site Agentic SEO, Auto-Pruning, Internal Linking & Monitoring Orchestrator."""

from __future__ import annotations
import argparse
import json
import os
import requests

from agents.technical_audit_agent import run_technical_audit
from agents.gsc_ctr_agent import run_gsc_ctr_analysis
from agents.keyword_trend_agent import run_keyword_research
from agents.safe_backlink_agent import run_safe_backlink_strategy
from agents.content_pruning_agent import run_content_pruning
from agents.indexnow_schema_agent import run_indexnow_and_schema
from agents.internal_linking_agent import run_internal_linking
from agents.tool_logic_qa_agent import run_tool_logic_qa
from agents.hostinger_ftp_deployer import deploy_to_hostinger
from agents.report_builder import build_html_report


def send_telegram_alert(message: str):
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message},
            timeout=10,
        )
    except Exception:
        pass


def main():
    parser = argparse.ArgumentParser(description="Evergreen Free-Forever Multi-Site SEO Agent Suite")
    parser.add_argument("--config", default="sites.json", help="Path to multi-site config JSON")
    parser.add_argument("--site", default="all", help="Site slug to run, or 'all'")
    parser.add_argument("--demo", action="store_true", help="Run offline demo mode with sample data")
    args = parser.parse_args()

    with open(args.config, "r", encoding="utf-8") as fh:
        cfg = json.load(fh)

    agency_name = cfg.get("agency_name", "Evergreen SEO AI Suite")
    countries = cfg.get("target_tier1_countries", ["US", "GB", "CA", "AU"])
    os.makedirs("reports", exist_ok=True)

    index_links = []
    for site in cfg.get("sites", []):
        if args.site != "all" and site["slug"] != args.site:
            continue

        print(f"[+] Running 7-Agent SEO, Pruning & Internal Linking Suite for: {site['name']} ({site['url']})")
        audit = run_technical_audit(site, demo=args.demo)
        gsc = run_gsc_ctr_analysis(site, demo=args.demo)
        kw = run_keyword_research(site, countries, demo=args.demo)
        bl = run_safe_backlink_strategy(site, audit)
        pruning = run_content_pruning(site, audit, gsc, out_dir="reports", demo=args.demo)
        internal_links = run_internal_linking(site, audit, pruning, out_dir="reports", demo=args.demo)
        idx_schema = run_indexnow_and_schema(site, pruning.get("healthy_urls", []), out_dir="reports", demo=args.demo)
        tool_qa = run_tool_logic_qa(site, audit, out_dir="reports", demo=args.demo)
        deploy_res = deploy_to_hostinger(site, audit, pruning, internal_links, tool_qa=tool_qa, demo=args.demo)

        json_path = os.path.join("reports", f"{site['slug']}_data.json")
        html_path = os.path.join("reports", f"{site['slug']}_seo_report.html")

        with open(json_path, "w", encoding="utf-8") as out_j:
            json.dump(
                {
                    "audit": audit,
                    "gsc": gsc,
                    "keywords": kw,
                    "backlinks": bl,
                    "pruning": pruning,
                    "internal_linking": internal_links,
                    "indexnow_schema": idx_schema,
                    "tool_logic_qa": tool_qa,
                    "hostinger_deploy": deploy_res,
                },
                out_j,
                indent=2,
            )

        build_html_report(agency_name, site, audit, gsc, kw, bl, pruning, internal_links, idx_schema, tool_qa, html_path)
        index_links.append((
            site["name"],
            f"{site['slug']}_seo_report.html",
            audit["health_score"],
            pruning.get("pruning_candidates_count", 0),
            internal_links.get("recommendations_count", 0),
        ))
        print(
            f"    -> Saved {html_path} "
            f"(Health: {audit['health_score']}/100 | Cleanup: {pruning.get('pruning_candidates_count', 0)} | "
            f"Internal Links: {internal_links.get('recommendations_count', 0)} | Hostinger Deploy: {deploy_res.get('status')})"
        )

        if not audit.get("uptime_ok") or gsc.get("drop_alert") or pruning.get("pruning_candidates_count", 0) > 0 or tool_qa.get("major_alerts_count", 0) > 0:
            send_telegram_alert(
                f"SEO Update for {site['name']} ({site['url']}): "
                f"Uptime={audit.get('uptime_ok')}, GSC Drop={gsc.get('drop_alert')}, "
                f"Score={audit['health_score']}/100, Cleanup={pruning.get('pruning_candidates_count', 0)}, "
                f"Internal Links={internal_links.get('recommendations_count', 0)}, Tool QuickFixes={tool_qa.get('quick_fixes_count', 0)}, MAJOR TOOL ALERTS={tool_qa.get('major_alerts_count', 0)}"
            )

    idx_items = "".join(
        f"<li><a href='{fname}'>{name}</a> — Health: <strong>{sc}/100</strong> | Cleanup: <strong>{pc}</strong> | Internal Links: <strong>{ilc}</strong></li>"
        for name, fname, sc, pc, ilc in index_links
    )
    with open(os.path.join("reports", "index.html"), "w", encoding="utf-8") as idx:
        idx.write(
            f"<!DOCTYPE html><html><head><meta charset='UTF-8'><title>{agency_name} Dashboard</title>"
            f"<style>body{{font-family:sans-serif;max-width:780px;margin:40px auto;padding:0 20px;}}li{{margin:12px 0;font-size:1.05rem;}}</style>"
            f"</head><body><h1>{agency_name} — Multi-Site SEO Reports</h1><ul>{idx_items}</ul></body></html>"
        )
    print("[+] All 7-agent reports, cleanup rules & internal link widgets generated in ./reports/")


if __name__ == "__main__":
    main()
