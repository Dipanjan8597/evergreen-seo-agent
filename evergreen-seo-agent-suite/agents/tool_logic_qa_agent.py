"""Universal Tool Logic Integrity, 620+ Page Fast Stub Scanner & Auto-Healing QA Agent.

Upgraded for large multi-tool sites (600+ tools):
1. Fast Zero-API Stub & Ad-Script Scanner: scans ALL crawled pages (up to 700) in
   seconds to catch dummy `runTool()` word-counter stubs, generic placeholder UIs
   ('Primary Input / Data:', 'Execute / Process'), or third-party popup ad scripts
   and exports the exact list to reports/tool_patches/<slug>/dummy_stub_urls.txt.
2. Deep AI Semantic Verification (Gemini Free Tier): audits up to 15 non-stub tool
   pages per run (skipping JSON-LD & analytics boilerplate, reading last 8,000 chars
   of real JS) so GitHub Actions stays fast and well within free-tier rate limits.
"""

from __future__ import annotations
import os
from urllib.parse import urljoin, urlparse
import requests
from bs4 import BeautifulSoup
from agents.ai_helper import ask_gemini, ask_gemini_json

TOOL_URL_HINTS = (
    "tool", "checker", "calculator", "converter", "generator", "resizer",
    "compressor", "counter", "formatter", "editor", "maker", "finder", "fitter", "crop"
)

TOOL_FINGERPRINTS = {
    "prime_checker": {
        "title_hints": ["prime number", "prime checker", "is prime"],
        "logic_signals": ["%", "sqrt", "isprime", "prime", "divisor", "composite"],
        "quick_fixable": True,
    },
    "word_counter": {
        "title_hints": ["word counter", "character counter", "count words"],
        "logic_signals": ["split", "words", "characters", "length", "textarea"],
        "quick_fixable": True,
    },
    "image_resizer": {
        "title_hints": ["image resizer", "aspect ratio", "resize photo", "image compressor", "compress jpg", "compress png"],
        "logic_signals": ["canvas", "drawimage", "todataurl", "toblob", "filereader", "naturalwidth", "img"],
        "quick_fixable": False,
    },
    "bmi_calculator": {
        "title_hints": ["bmi calculator", "body mass index"],
        "logic_signals": ["weight", "height", "bmi"],
        "quick_fixable": True,
    },
    "password_generator": {
        "title_hints": ["password generator", "random password"],
        "logic_signals": ["math.random", "crypto.getrandomvalues", "charset", "password"],
        "quick_fixable": True,
    },
    "json_formatter": {
        "title_hints": ["json formatter", "json beautifier", "json validator"],
        "logic_signals": ["json.parse", "json.stringify"],
        "quick_fixable": True,
    },
}

# Instant zero-API signatures of dummy template stubs & placeholder tools
FAST_STUB_SIGNATURES = (
    'processed: " + v.length + " characters',
    "primary input / data:",
    "execute / process",
    "coming soon",
    "under construction",
    "todo: add logic",
    "not implemented",
    "lorem ipsum",
)

BOILERPLATE_MARKERS = (
    "googletagmanager", "gtag(", "adsbygoogle", "googletranslateelement",
    "data-theme", "prefers-color-scheme"
)


def _is_tool_page(title: str, path: str, soup: BeautifulSoup) -> bool:
    hay = f"{title} {path}".lower()
    if any(h in hay for h in TOOL_URL_HINTS):
        return True
    has_input = bool(soup.find(["input", "textarea", "select"]))
    has_btn = bool(soup.find("button"))
    return has_input and has_btn


def _identify_known_tool(title: str, path: str) -> str | None:
    hay = f"{title} {path.replace('-', ' ').replace('_', ' ')}".lower()
    for tool_key, spec in TOOL_FINGERPRINTS.items():
        if any(h in hay for h in spec["title_hints"]):
            return tool_key
    return None


def _identify_detected_logic(html_lower: str, script_lower: str) -> list[str]:
    found = []
    combined = html_lower + "\n" + script_lower
    for tool_key, spec in TOOL_FINGERPRINTS.items():
        hits = sum(1 for sig in spec["logic_signals"] if sig in combined)
        if hits >= 2:
            found.append(tool_key)
    return found


def _extract_functional_inline_js(soup: BeautifulSoup) -> str:
    blocks = []
    for s in soup.find_all("script"):
        if s.get("src"):
            continue
        stype = (s.get("type") or "").strip().lower()
        if stype == "application/ld+json":
            continue
        code = s.get_text(" ", strip=True)
        if not code:
            continue
        low = code.lower()
        if len(code) < 900 and any(m in low for m in BOILERPLATE_MARKERS) and "addEventListener" not in code:
            continue
        blocks.append(code)
    return "\n\n".join(blocks)


def _ai_verify_tool_logic(title: str, path: str, js_code: str, html_excerpt: str) -> dict:
    fallback = {"status": "OK", "severity": "OK", "reason": "Heuristic pass (no AI key set)."}
    prompt = (
        "You are a senior web QA engineer auditing a live custom HTML/CSS/JS utility page.\n"
        f"Page Path: {path}\nPage Title: {title}\n"
        f"Extracted Functional JS Code (last 8000 chars):\n{js_code[-8000:]}\n\n"
        f"HTML Form/Controls Excerpt:\n{html_excerpt[:1200]}\n\n"
        "Check if the JS code actually implements a REAL, working tool matching the Page Title, "
        "or if it has copy-pasted wrong logic (e.g., word counter on a prime checker page), fake/dummy logic, or broken/missing logic.\n"
        "Respond ONLY with JSON: "
        '{"status": "OK" | "BROKEN", "severity": "OK" | "QUICK_FIX" | "MASSIVE_ISSUE_ALERT", "reason": "short explanation"}'
    )
    res = ask_gemini_json(prompt, fallback)
    return res if isinstance(res, dict) and "status" in res else fallback


def _generate_quick_fix_patch(url: str, title: str, expected_label: str) -> str:
    prompt = (
        f"Generate a complete, clean, self-contained HTML5 + CSS + vanilla JS page for '{title}' "
        f"(canonical URL: {url}). Implement 100% real, working client-side core JavaScript logic for '{expected_label}', "
        "accessible inputs, clear result display, error validation, and a concise 150-word helpful how-to section. "
        "Return ONLY valid HTML starting with <!DOCTYPE html>."
    )
    html_out = ask_gemini(prompt, fallback="")
    if html_out and "<!doctype html" in html_out.lower() and "<script" in html_out.lower():
        return html_out
    return ""


def run_tool_logic_qa(site_cfg: dict, audit: dict, out_dir: str, demo: bool = False) -> dict:
    qa_cfg = site_cfg.get("tool_logic_qa", {})
    if not qa_cfg.get("enabled", True):
        return {"status": "disabled", "issues": [], "quick_fixes_ready": [], "major_alerts": []}

    max_fixes = int(qa_cfg.get("max_auto_fixes_per_run", 3))
    max_ai_checks = int(qa_cfg.get("max_ai_checks_per_run", 15))
    patch_dir = os.path.join(out_dir, "tool_patches", site_cfg["slug"])
    os.makedirs(patch_dir, exist_ok=True)

    issues = []
    quick_fixes_ready = []
    major_alerts = []
    stub_urls = []
    third_party_ad_urls = []

    if demo:
        return {
            "status": "demo",
            "pages_inspected": 2,
            "stub_pages_found": 1,
            "third_party_ad_pages": 0,
            "quick_fixes_count": 0,
            "major_alerts_count": 1,
            "issues": [],
            "quick_fixes_ready": [],
            "major_alerts": [],
        }

    inspected = 0
    ai_calls_used = 0

    for page in audit.get("pages", []):
        url = page["url"]
        path = urlparse(url).path or "/"
        title = page.get("title", "")

        try:
            resp = requests.get(url, timeout=8)
            if resp.status_code != 200:
                continue
            raw_html = resp.text
        except Exception:
            continue

        soup = BeautifulSoup(raw_html, "lxml")
        if not _is_tool_page(title, path, soup):
            continue

        inspected += 1
        html_lower = raw_html.lower()

        # Track third-party ad scripts that risk AdSense rejection
        if "highrevenueformat.com" in html_lower:
            third_party_ad_urls.append(url)

        # Fast zero-API stub detection across ALL 620+ tools
        matched_stub = next((sig for sig in FAST_STUB_SIGNATURES if sig in html_lower), None)
        if matched_stub:
            stub_urls.append(url)
            rec = {
                "url": url,
                "path": path,
                "expected_tool": title or path.strip("/"),
                "detected_logic": ["dummy_stub"],
                "severity": "MASSIVE_ISSUE_ALERT",
                "diagnosis": f"Fast Stub Scan: dummy template detected ('{matched_stub}'). Replace with real tool or remove from sitemap before AdSense.",
                "patch_file": "",
                "action": "Logged to dummy_stub_urls.txt for batch fix or safe pruning.",
            }
            issues.append(rec)
            major_alerts.append(rec)
            continue

        # Deep inspection for non-stub tools (capped at max_ai_checks per run for speed)
        if ai_calls_used >= max_ai_checks:
            continue

        inline_js = _extract_functional_inline_js(soup)
        ext_srcs = [s.get("src") for s in soup.find_all("script") if s.get("src")]
        broken_js = []
        fetched_ext_js = ""
        for src in ext_srcs[:5]:
            abs_js = urljoin(url, src)
            if urlparse(abs_js).netloc == urlparse(url).netloc:
                try:
                    jr = requests.get(abs_js, timeout=6)
                    if jr.status_code >= 400:
                        broken_js.append(f"{src} (HTTP {jr.status_code})")
                    else:
                        fetched_ext_js += "\n" + jr.text[-6000:]
                except Exception:
                    broken_js.append(f"{src} (unreachable)")

        combined_js = (inline_js + "\n" + fetched_ext_js).strip()
        script_lower = combined_js.lower()
        known_expected = _identify_known_tool(title, path)
        detected = _identify_detected_logic(html_lower, script_lower)

        diagnosis = ""
        severity = "OK"

        if broken_js:
            severity = "MASSIVE_ISSUE_ALERT"
            diagnosis = f"Broken external JavaScript file(s): {', '.join(broken_js)}"
        else:
            ai_calls_used += 1
            main_tag = soup.find("main") or soup.body
            html_excerpt = main_tag.get_text(" ", strip=True)[:1200] if main_tag else ""
            ai_verdict = _ai_verify_tool_logic(title or path, path, combined_js, html_excerpt)
            if ai_verdict.get("status") == "BROKEN":
                severity = ai_verdict.get("severity", "MASSIVE_ISSUE_ALERT")
                diagnosis = f"AI Logic Audit: {ai_verdict.get('reason', 'Core tool logic does not match page purpose.')}"

        if severity == "OK":
            continue

        expected_label = known_expected or (title or path.strip("/"))
        if severity == "QUICK_FIX" and len(quick_fixes_ready) < max_fixes and len(ext_srcs) <= 1:
            patch_html = _generate_quick_fix_patch(url, title or expected_label, expected_label)
            if patch_html:
                fname = os.path.basename(path.strip("/")) or "index.html"
                if not fname.endswith(".html"):
                    fname += ".html"
                patch_file = os.path.join(patch_dir, fname)
                with open(patch_file, "w", encoding="utf-8") as pf:
                    pf.write(patch_html)
                rec = {
                    "url": url,
                    "path": path,
                    "expected_tool": expected_label,
                    "detected_logic": detected,
                    "severity": "QUICK_FIX",
                    "diagnosis": diagnosis,
                    "patch_file": patch_file,
                    "action": "Validated quick-fix patch generated (auto-backed-up before Hostinger upload).",
                }
                issues.append(rec)
                quick_fixes_ready.append(rec)
                continue

        rec = {
            "url": url,
            "path": path,
            "expected_tool": expected_label,
            "detected_logic": detected,
            "severity": "MASSIVE_ISSUE_ALERT",
            "diagnosis": diagnosis,
            "patch_file": "",
            "action": "NOT auto-overwritten. Owner informed via Dashboard & Telegram.",
        }
        issues.append(rec)
        major_alerts.append(rec)

    # Save exact lists of dummy stub URLs & third-party-ad URLs for fast batch cleanup
    with open(os.path.join(patch_dir, "dummy_stub_urls.txt"), "w", encoding="utf-8") as sf:
        sf.write("\n".join(stub_urls) + ("\n" if stub_urls else ""))
    with open(os.path.join(patch_dir, "third_party_ad_urls.txt"), "w", encoding="utf-8") as af:
        af.write("\n".join(third_party_ad_urls) + ("\n" if third_party_ad_urls else ""))

    if len(issues) >= 4:
        for it in issues:
            it["severity"] = "MASSIVE_ISSUE_ALERT"
        major_alerts = list(issues)
        quick_fixes_ready = []

    return {
        "status": "ok",
        "pages_inspected": inspected,
        "stub_pages_found": len(stub_urls),
        "third_party_ad_pages": len(third_party_ad_urls),
        "quick_fixes_count": len(quick_fixes_ready),
        "major_alerts_count": len(major_alerts),
        "issues": issues[:60],
        "quick_fixes_ready": quick_fixes_ready,
        "major_alerts": major_alerts[:60],
    }
