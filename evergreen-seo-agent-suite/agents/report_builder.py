"""Generates a clean, white-label HTML Executive SEO, Pruning & AdSense Report (Client-Ready)."""

from __future__ import annotations
import datetime
import html
import os


def build_html_report(agency_name: str, site_cfg: dict, audit: dict, gsc: dict, kw: dict, bl: dict, pruning: dict, internal_links: dict, idx_schema: dict, tool_qa: dict, out_path: str):
    now = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    score = audit.get("health_score", 0)
    score_color = "#16a34a" if score >= 80 else ("#d97706" if score >= 55 else "#dc2626")

    trust_badges = ""
    for page_name, exists in audit.get("adsense_trust_pages", {}).items():
        cls = "badge-ok" if exists else "badge-miss"
        label = "FOUND" if exists else "MISSING"
        trust_badges += f'<span class="badge {cls}">{html.escape(page_name.title())}: {label}</span> '

    fix_rows = ""
    for f in audit.get("bug_fixes", []):
        fix_rows += (
            f"<tr><td><strong>{html.escape(f['priority'])}</strong></td>"
            f"<td>{html.escape(f['issue'])}</td>"
            f"<td><pre>{html.escape(f['fix'])}</pre></td></tr>"
        )
    if not fix_rows:
        fix_rows = "<tr><td colspan='3'>No critical bugs detected in this run.</td></tr>"

    prune_rows = ""
    for c in pruning.get("candidates", []):
        prune_rows += (
            f"<tr><td><code>{html.escape(c['path'])}</code></td>"
            f"<td>{c.get('impressions_90d', 0)} impr / {c.get('word_count', 0)} words</td>"
            f"<td>{html.escape('; '.join(c.get('reasons', [])))}</td>"
            f"<td><span class='badge badge-miss'>{html.escape(c['recommended_action'])}</span></td></tr>"
        )
    if not prune_rows:
        prune_rows = "<tr><td colspan='4'>All crawled pages are healthy — no zombie or useless tool pages found!</td></tr>"

    ctr_rows = ""
    for c in gsc.get("quick_win_ctr_opportunities", []):
        t1 = "Tier-1" if c.get("tier1") else "Global"
        ctr_rows += (
            f"<tr><td>{html.escape(str(c.get('query','')))}<br><small>{html.escape(str(c.get('country','')))} ({t1})</small></td>"
            f"<td>{c.get('impressions',0)} / {c.get('ctr_pct',0)}% / Pos {c.get('position',0)}</td>"
            f"<td><strong>{html.escape(str(c.get('suggested_title','')))}</strong><br>"
            f"<small>{html.escape(str(c.get('suggested_meta','')))}</small></td></tr>"
        )
    if not ctr_rows:
        ctr_rows = "<tr><td colspan='3'>Connect Google Search Console API to populate live CTR rewrites.</td></tr>"

    kw_rows = ""
    for k in kw.get("top_tier1_keywords", [])[:12]:
        kw_rows += (
            f"<tr><td>{html.escape(k['keyword'])}</td>"
            f"<td>{html.escape(', '.join(k.get('countries', [])))}</td>"
            f"<td><strong>{k['opportunity_score']}/100</strong></td>"
            f"<td>{html.escape(k['estimated_competition'])}</td></tr>"
        )

    dir_rows = ""
    for d in bl.get("recommended_safe_directories", []):
        dir_rows += (
            f"<tr><td><strong>{html.escape(d['platform'])}</strong></td>"
            f"<td>{html.escape(d['type'])}</td>"
            f"<td>{html.escape(d['action'])}</td></tr>"
        )

    il_rows = ""
    for r in internal_links.get("recommendations", [])[:12]:
        il_rows += (
            f"<tr><td><code>{html.escape(r['source_path'])}</code></td>"
            f"<td><code>{html.escape(r['target_path'])}</code></td>"
            f"<td><strong>{html.escape(r['anchor_text'])}</strong></td>"
            f"<td>{html.escape(r['reason'])}</td></tr>"
        )
    if not il_rows:
        il_rows = "<tr><td colspan='4'>Internal link structure looks balanced.</td></tr>"

    qa_rows = ""
    for q in tool_qa.get("issues", []):
        bcls = "badge-ok" if q["severity"] == "QUICK_FIX" else "badge-miss"
        qa_rows += (
            f"<tr><td><code>{html.escape(q['path'])}</code></td>"
            f"<td><span class='badge {bcls}'>{html.escape(q['severity'])}</span></td>"
            f"<td>{html.escape(q['diagnosis'])}</td>"
            f"<td>{html.escape(q['action'])}</td></tr>"
        )
    if not qa_rows:
        qa_rows = "<tr><td colspan='4'>All inspected tool pages match their promised core JavaScript logic!</td></tr>"

    ps = audit.get("pagespeed", {})
    gsc_sum = gsc.get("summary", {})
    idx_status = idx_schema.get("indexnow", {}).get("status", "skipped")

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(site_cfg['name'])} — Automated SEO, Pruning &amp; AdSense Report</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background:#f8fafc; color:#0f172a; margin:0; padding:24px; line-height:1.5; }}
  .wrap {{ max-width: 1080px; margin: 0 auto; }}
  .hero {{ background:#0f172a; color:#fff; padding:28px; border-radius:14px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px; }}
  .hero h1 {{ margin:0 0 6px; font-size:1.6rem; }}
  .hero p {{ margin:0; color:#cbd5e1; font-size:0.95rem; }}
  .score {{ background:{score_color}; color:#fff; padding:14px 22px; border-radius:12px; text-align:center; font-weight:700; font-size:1.5rem; }}
  .grid {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap:14px; margin:20px 0; }}
  .card {{ background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:18px; }}
  .card h3 {{ margin:0 0 6px; font-size:0.82rem; text-transform:uppercase; color:#64748b; letter-spacing:.04em; }}
  .card .val {{ font-size:1.35rem; font-weight:700; }}
  .section {{ background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:22px; margin-bottom:20px; }}
  .section h2 {{ margin-top:0; font-size:1.18rem; border-bottom:2px solid #f1f5f9; padding-bottom:8px; }}
  table {{ width:100%; border-collapse:collapse; font-size:0.9rem; }}
  th, td {{ text-align:left; padding:10px; border-bottom:1px solid #e2e8f0; vertical-align:top; }}
  th {{ background:#f1f5f9; font-weight:600; }}
  pre {{ white-space:pre-wrap; font-family:ui-monospace, monospace; font-size:0.8rem; background:#f8fafc; padding:10px; border-radius:6px; margin:0; overflow-x:auto; }}
  .badge {{ display:inline-block; padding:4px 10px; border-radius:999px; font-size:0.75rem; font-weight:600; margin:3px; }}
  .badge-ok {{ background:#dcfce7; color:#166534; }}
  .badge-miss {{ background:#fee2e2; color:#991b1b; }}
  .alert {{ background:#fef2f2; border-left:4px solid #dc2626; padding:12px 16px; border-radius:8px; margin-bottom:16px; color:#991b1b; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>{html.escape(site_cfg['name'])} — Evergreen SEO &amp; Cleanup Report</h1>
      <p>{html.escape(site_cfg['url'])} &bull; Generated by {html.escape(agency_name)} on {now}</p>
    </div>
    <div class="score">{score}/100<div style="font-size:0.75rem;font-weight:500;">SEO Health</div></div>
  </div>

  {"<div class='alert'><strong>Traffic Drop Alert:</strong> Zero-impression days detected in Google Search Console. Verify server uptime, DNS, and robots.txt immediately!</div>" if gsc.get("drop_alert") else ""}

  <div class="grid">
    <div class="card"><h3>Uptime &amp; Speed</h3><div class="val">{"UP" if audit.get("uptime_ok") else "DOWN"} ({audit.get("root_response_ms",0)} ms)</div></div>
    <div class="card"><h3>Mobile PageSpeed</h3><div class="val">Perf {ps.get("performance","N/A")} / SEO {ps.get("seo","N/A")}</div></div>
    <div class="card"><h3>GSC Clicks / CTR</h3><div class="val">{gsc_sum.get("total_clicks","N/A")} ({gsc_sum.get("avg_ctr_pct","N/A")}%)</div></div>
    <div class="card"><h3>Dead/Useless Pages</h3><div class="val">{pruning.get("pruning_candidates_count", 0)} flagged</div></div>
    <div class="card"><h3>IndexNow Ping</h3><div class="val">{html.escape(str(idx_status).upper())}</div></div>
  </div>

  <div class="section">
    <h2>1. AdSense Readiness &amp; Trust Signals</h2>
    <p>{trust_badges}</p>
    <p><strong>HTTPS:</strong> {"Yes" if audit.get("https_enabled") else "No"} &bull;
       <strong>Sitemap.xml:</strong> {"Found" if audit.get("sitemap_ok") else "Missing"} &bull;
       <strong>robots.txt:</strong> {"OK" if audit.get("robots_ok") and not audit.get("robots_blocks_all") else "Fix Needed"} &bull;
       <strong>ads.txt:</strong> {"Found" if audit.get("ads_txt_ok") else "Not yet added"}</p>
  </div>

  <div class="section">
    <h2>2. Zombie Page &amp; Useless Tool Auto-Cleaner (Safe 301 / 410 Pruning)</h2>
    <p>Automatically detects 0-impression pages, broken URLs, and thin/useless tools while protecting homepage &amp; AdSense trust pages. Ready-to-deploy <code>_redirects</code>, <code>cleanup.htaccess</code>, and <code>clean_sitemap.xml</code> are saved in <code>reports/cleanup/{html.escape(site_cfg['slug'])}/</code>.</p>
    <table><thead><tr><th>Flagged Path</th><th>Stats</th><th>Why Flagged</th><th>Safe Cleanup Action</th></tr></thead>
    <tbody>{prune_rows}</tbody></table>
  </div>

  <div class="section">
    <h2>3. Automated Technical &amp; On-Page Bug Fixes</h2>
    <table><thead><tr><th>Priority</th><th>Detected Issue</th><th>Recommended Safe Fix</th></tr></thead>
    <tbody>{fix_rows}</tbody></table>
  </div>

  <div class="section">
    <h2>4. Tier-1 CTR Optimization Rewrites (Human-in-the-Loop)</h2>
    <table><thead><tr><th>Query &amp; Country</th><th>Impr / CTR / Pos</th><th>AI-Suggested Title &amp; Meta Description</th></tr></thead>
    <tbody>{ctr_rows}</tbody></table>
  </div>

  <div class="section">
    <h2>5. Tier-1 High-Demand, Low-Competition Keywords (US / UK / CA / AU)</h2>
    <table><thead><tr><th>Keyword Idea</th><th>Countries</th><th>Opportunity</th><th>Est. Competition</th></tr></thead>
    <tbody>{kw_rows}</tbody></table>
  </div>

  <div class="section">
    <h2>6. 100% White-Hat Backlink Plan (Zero Spam)</h2>
    <p><strong>Safe Ratio:</strong> {html.escape(bl["safe_link_profile_guidelines"]["ratio_guideline"])}</p>
    <table><thead><tr><th>High-Authority Platform</th><th>Link Type</th><th>Action Step</th></tr></thead>
    <tbody>{dir_rows}</tbody></table>
    <h3>Personalized Resource Outreach Draft</h3>
    <pre>{html.escape(bl.get("white_hat_outreach_email_draft",""))}</pre>
  </div>

  <div class="section">
    <h2>7. Smart Internal Linking &amp; Orphan-Page Auto-Fixer</h2>
    <p>Orphan pages detected: <strong>{internal_links.get("orphan_pages_detected", 0)}</strong> &bull;
       Ready-to-paste Related Tools HTML widget saved at <code>reports/internal_links/{html.escape(site_cfg['slug'])}/related_tools_widget.html</code>.
       Add <code>&lt;!-- AUTO-INTERNAL-LINKS --&gt;</code> to any local HTML page and enable <code>auto_inject_local_repo</code> to auto-update links safely.</p>
    <table><thead><tr><th>From Page</th><th>Link To</th><th>Natural Anchor Text</th><th>Why</th></tr></thead>
    <tbody>{il_rows}</tbody></table>
  </div>

  <div class="section">
    <h2>8. Tool Logic Integrity &amp; Auto-Healing QA (Quick-Fix vs Major Alert)</h2>
    <p>Detects mismatched/copy-pasted tool logic (e.g., Prime Checker running Word Counter code) or missing core scripts.
       Quick-fixable pages generate validated patches in <code>reports/tool_patches/{html.escape(site_cfg['slug'])}/</code> (backed up before auto-deploy); complex/major issues trigger an owner alert without overwriting live files.</p>
    <table><thead><tr><th>Tool Path</th><th>Severity</th><th>Diagnosis</th><th>Action Taken</th></tr></thead>
    <tbody>{qa_rows}</tbody></table>
  </div>

  <div class="section">
    <h2>9. Auto-Generated JSON-LD Rich Snippet Schema &amp; IndexNow</h2>
    <p>Saved ready-to-paste snippet at <code>reports/schema/{html.escape(site_cfg['slug'])}/schema_snippet.html</code>. IndexNow status: <strong>{html.escape(str(idx_status))}</strong>.</p>
    <pre>{html.escape(idx_schema.get("schema_preview",""))}</pre>
  </div>
</div>
</body>
</html>
"""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html_doc)
