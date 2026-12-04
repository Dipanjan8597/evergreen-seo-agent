# Evergreen Multi-Site Agentic SEO & Monitoring Suite (100% Free Forever)

An automated, Google-policy-compliant, multi-site Agentic SEO system designed to run **completely free forever** on **GitHub Actions** + **Gemini API Free Tier** + **Google Search Console API** + **Google PageSpeed Insights API**.

Pre-configured for `https://yourfitting.net/`, and ready to scale to unlimited personal websites or paid freelance client sites via `sites.json`.

## What It Automates Safely (Zero Google Policy Violations)
1. **Technical, On-Page & AdSense Readiness Audit** (`agents/technical_audit_agent.py`): Checks uptime, HTTPS, `robots.txt`, `sitemap.xml`, `ads.txt`, Core Web Vitals (Mobile PageSpeed), broken links, missing meta/H1/canonical/alt/Schema tags, thin content (<300 words), and mandatory AdSense trust pages (`About`, `Contact`, `Privacy Policy`, `Terms`).
2. **GSC Drop Alerts & Tier-1 CTR Optimizer** (`agents/gsc_ctr_agent.py`): Connects to Google Search Console API, detects sudden zero-impression drops, finds high-impression / low-CTR queries in **USA, UK, Canada, Australia**, and drafts high-CTR Titles & Meta Descriptions using Gemini Free Tier.
3. **Tier-1 Keyword, Trend & Safe Programmatic SEO Agent** (`agents/keyword_trend_agent.py`): Uses Google Autocomplete (geo-targeted to US/UK/CA/AU) + Google Trends RSS to find high-demand, low-competition long-tail keywords and generates a Google-safe Programmatic SEO blueprint.
4. **White-Hat Backlink & Internal Linking Agent** (`agents/safe_backlink_agent.py`): Finds orphan pages needing internal links, enforces a safe DoFollow/NoFollow & anchor-text ratio, lists high-authority directories, and drafts personalized resource outreach emails (human-in-the-loop — never spams links).
5. **White-Label Client HTML Dashboard** (`agents/report_builder.py`): Generates a clean HTML report per website in `reports/` that you can host free on GitHub Pages or deliver to clients as a paid SEO Audit & Monitoring service.

## 10-Minute Free-Forever Setup Guide
1. **Create a Free GitHub Repository** (Public = unlimited free GitHub Actions minutes; Private = 2,000 free minutes/month) and upload all files from this folder.
2. **Add Free API Keys in GitHub Repository Settings → Secrets and variables → Actions**:
   - `GEMINI_API_KEY` — Get free at [Google AI Studio](https://aistudio.google.com/).
   - `GSC_SERVICE_ACCOUNT_B64` *(optional but recommended)* — Create a free Google Cloud Service Account, add its email as a **Restricted User** in Google Search Console, base64-encode the JSON key, and paste it here.
   - `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` *(optional)* — Instant free alerts if your site goes down or impressions drop to 0.
3. **Enable GitHub Pages** (Settings → Pages → Deploy from branch `main`, folder `/reports`) to view your live auto-updating SEO Dashboard online!
4. **Add More Websites or Client Sites**: Open `sites.json` and add another object inside `"sites": [...]`. The workflow automatically audits every site on schedule (Mondays & Thursdays, auto-updating dependencies every run).

## Local Test (Offline Demo Mode)
```bash
python3 orchestrator.py --demo
```
Open `reports/yourfitting_seo_report.html` in your browser to preview the executive dashboard.

## New Upgrades Included (v2)
6. **Zombie Page & Useless Tool Auto-Cleaner** (`agents/content_pruning_agent.py`):
   - Automatically detects pages with **0 impressions**, **Google SEO/indexing errors**, or **useless/thin tools** while protecting your homepage and AdSense trust pages (`/about`, `/contact`, `/privacy-policy`, `/terms`).
   - Generates ready-to-deploy **301 Redirect / 410 Gone** rules (`reports/cleanup/<slug>/_redirects` for Cloudflare/Netlify & `cleanup.htaccess` for Apache/cPanel) plus a **clean `sitemap.xml`** excluding dead URLs.
   - Set `"auto_clean_local_repo": true` and `"local_site_root": "./your-site-folder"` in `sites.json` to automatically archive & remove dead local tool files into `_archived_pruned/` safely (reversible!).
7. **Instant IndexNow Ping & Auto JSON-LD Schema** (`agents/indexnow_schema_agent.py`):
   - Auto-generates `WebApplication` + `FAQPage` JSON-LD rich-snippet schema (`reports/schema/<slug>/schema_snippet.html`) to boost CTR.
   - Automatically pings **IndexNow** (free instant indexing for Bing, Yandex, DuckDuckGo, and AI search engines) whenever you add an `indexnow_key` in `sites.json`.

## New Upgrade Included (v3)
8. **Smart Internal Linking & Auto-Injector** (`agents/internal_linking_agent.py`):
   - Maps contextual internal links across healthy pages (excluding pruned/dead URLs), prioritizing orphan pages with 0 inbound links.
   - Outputs a ready-to-paste Related Tools HTML widget at `reports/internal_links/<slug>/related_tools_widget.html`.
   - Place `<!-- AUTO-INTERNAL-LINKS -->` inside any local HTML page and set `"auto_inject_local_repo": true` in `sites.json` to automatically insert and keep internal links updated safely.

## Hostinger (HTML/CSS/JS) Automatic Live Sync (v4)
1. Open **Hostinger hPanel → Files → FTP Accounts** and copy your FTP Host/IP, Username, and Password.
2. Add these 4 **GitHub Repository Secrets** (Settings → Secrets and variables → Actions):
   - `HOSTINGER_FTP_HOST` (e.g., `ftp.yourfitting.net` or your Hostinger IP)
   - `HOSTINGER_FTP_USER` (e.g., `u123456789`)
   - `HOSTINGER_FTP_PASS` (your FTP password)
   - `HOSTINGER_REMOTE_DIR` (`public_html`)
3. On every daily run, the bot automatically uploads `sitemap.xml`, `robots.txt` (if missing), `seo-widgets/related-tools.html`, and safely merges `301`/`410` pruning rules into `public_html/.htaccess` without touching your existing Hostinger rules.
4. **Bonus AdSense Starter Pages:** Upload the 4 files inside `hostinger_starter_pages/` (`about.html`, `contact.html`, `privacy-policy.html`, `terms.html`) to `public_html/` after replacing `[Your Support Email]` with your real email address.

## New Upgrade Included (v5 — Tool Logic Integrity & Auto-Healing QA)
9. **Tool Logic QA & Auto-Healer** (`agents/tool_logic_qa_agent.py`):
   - Inspects tool pages to verify their JavaScript/HTML core logic matches the promised title/URL (e.g., catches a Prime Number Checker accidentally running Word Counter logic or missing JS handlers).
   - **Quick-Fix Mode:** Generates a validated standalone HTML/JS patch in `reports/tool_patches/<slug>/`. When `"auto_apply_quick_fixes": true` is enabled in `sites.json`, Hostinger FTP automatically backs up the original file into `public_html/_backups_before_autofix/` before deploying the fix.
   - **Major Issue Circuit Breaker:** Complex media/multi-script tools or 4+ simultaneous failures are NEVER blindly overwritten — the bot immediately notifies you via Telegram & the dashboard.
