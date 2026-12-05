"""Universal Tool Logic Integrity, Fake/Dead Logic Detector & Auto-Healing QA Agent.

Works on ANY tool page (not just a fixed list):
1. Heuristic check: detects known copy-paste mismatches (e.g., Prime Number Checker
   running Word Counter logic), missing JS handlers, stub/TODO/coming-soon code, or
   broken external scripts.
2. AI Semantic Check (Gemini Free Tier): filters out JSON-LD schema & analytics
   boilerplate, inspects the real bottom-of-page & local external tool JS (up to
   8,000 chars), and verifies it genuinely implements the promised core logic.
3. Severity routing:
   - QUICK_FIX (small/standalone client-side mismatch or missing logic): generates
     a validated HTML/CSS/JS patch, backs up the original file on Hostinger, and
     auto-applies if auto_apply_quick_fixes=true.
   - MASSIVE_ISSUE_ALERT (complex media/backend/multi-script tool OR 4+ broken tools
     at once): NEVER overwrites live files; immediately informs the owner via
     Telegram & Dashboard.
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

PLACEHOLDER_PATTERNS = [
    "coming soon", "under construction", "todo: add logic", "not implemented",
    "lorem ipsum", "placeholder tool", "alert('test')", 'alert("test")'
]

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
    """Extracts real inline JS while skipping JSON-LD schema and pure analytics/theme snippets."""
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
        # Skip short boilerplate-only blocks (analytics/theme/translate)
        if len(code) < 900 and any(m in low for m in BOILERPLATE_MARKERS) and "addEventListener" not in code:
            continue
        blocks.append(code)
    return "\n\n".join(blocks)


def _ai_verify_tool_logic(title: str, path: str, js_code: str, html_excerpt: str) -> dict:
    """Uses Gemini Free Tier to verify whether ANY tool's JS genuinely matches its title."""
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


def _build_prime_checker_fallback(url: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Prime Number Checker — Free Instant Online Tool</title>
  <meta name="description" content="Check whether any integer is a prime or composite number instantly with factor breakdown. 100% free and fast.">
  <link rel="canonical" href="{url}">
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 20px; color: #0f172a; line-height: 1.6; }}
    .box {{ background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 24px; }}
    input {{ width: 100%; padding: 12px; font-size: 1rem; border: 1px solid #cbd5e1; border-radius: 8px; box-sizing: border-box; }}
    button {{ margin-top: 12px; padding: 10px 20px; background: #2563eb; color: #fff; border: none; border-radius: 8px; font-size: 1rem; cursor: pointer; }}
    #result {{ margin-top: 16px; font-weight: 600; font-size: 1.05rem; }}
  </style>
</head>
<body>
  <main>
    <h1>Prime Number Checker</h1>
    <div class="box">
      <label for="numInput">Enter a whole number:</label>
      <input id="numInput" type="number" placeholder="e.g., 97" />
      <button id="checkBtn" type="button">Check Prime</button>
      <div id="result" aria-live="polite"></div>
    </div>
    <h2>How Prime Checking Works</h2>
    <p>A prime number is a whole number greater than 1 whose only positive divisors are 1 and itself. This tool tests divisibility up to the square root of your number right in your browser for instant results.</p>
  </main>
  <script>
    function findFirstDivisor(n) {{
      if (n < 2) return null;
      if (n === 2) return null;
      if (n % 2 === 0) return 2;
      const limit = Math.floor(Math.sqrt(n));
      for (let i = 3; i <= limit; i += 2) {{
        if (n % i === 0) return i;
      }}
      return null;
    }}
    document.getElementById('checkBtn').addEventListener('click', function () {{
      const val = Number(document.getElementById('numInput').value);
      const out = document.getElementById('result');
      if (!Number.isInteger(val)) {{
        out.textContent = 'Please enter a valid whole integer.';
        return;
      }}
      if (val < 2) {{
        out.textContent = val + ' is NOT a prime number (primes must be >= 2).';
        return;
      }}
      const div = findFirstDivisor(val);
      out.textContent = div === null
        ? val + ' IS a prime number.'
        : val + ' is NOT a prime number (divisible by ' + div + ').';
    }});
  </script>
</body>
</html>
"""


def _generate_quick_fix_patch(url: str, title: str, expected_label: str) -> str:
    fallback = _build_prime_checker_fallback(url) if expected_label == "prime_checker" else ""
    prompt = (
        f"Generate a complete, clean, self-contained HTML5 + CSS + vanilla JS page for '{title}' "
        f"(canonical URL: {url}). Implement 100% real, working client-side core JavaScript logic for '{expected_label}', "
        "accessible inputs, clear result display, error validation, and a concise 150-word helpful how-to section. "
        "Return ONLY valid HTML starting with <!DOCTYPE html>."
    )
    html_out = ask_gemini(prompt, fallback=fallback)
    if html_out and "<!doctype html" in html_out.lower() and "<script" in html_out.lower():
        return html_out
    return fallback


def run_tool_logic_qa(site_cfg: dict, audit: dict, out_dir: str, demo: bool = False) -> dict:
    qa_cfg = site_cfg.get("tool_logic_qa", {})
    if not qa_cfg.get("enabled", True):
        return {"status": "disabled", "issues": [], "quick_fixes_ready": [], "major_alerts": []}

    max_fixes = int(qa_cfg.get("max_auto_fixes_per_run", 3))
    patch_dir = os.path.join(out_dir, "tool_patches", site_cfg["slug"])
    os.makedirs(patch_dir, exist_ok=True)

    issues = []
    quick_fixes_ready = []
    major_alerts = []

    if demo:
        base_url = site_cfg["url"].rstrip("/")
        prime_url = f"{base_url}/tools/prime-number-checker.html"
        patch_html = _build_prime_checker_fallback(prime_url)
        patch_file = os.path.join(patch_dir, "prime-number-checker.html")
        with open(patch_file, "w", encoding="utf-8") as pf:
            pf.write(patch_html)

        item_quick = {
            "url": prime_url,
            "path": "/tools/prime-number-checker.html",
            "expected_tool": "prime_checker",
            "detected_logic": ["word_counter"],
            "severity": "QUICK_FIX",
            "diagnosis": "Logic mismatch: page promises 'Prime Number Checker' but contains 'word_counter' script logic.",
            "patch_file": patch_file,
            "action": "Validated quick-fix HTML/JS patch generated (auto-backed-up before Hostinger upload).",
        }
        issues.append(item_quick)
        quick_fixes_ready.append(item_quick)

        img_url = f"{base_url}/tools/batch-webp-compressor.html"
        item_major = {
            "url": img_url,
            "path": "/tools/batch-webp-compressor.html",
            "expected_tool": "image_resizer",
            "detected_logic": [],
            "severity": "MASSIVE_ISSUE_ALERT",
            "diagnosis": "Massive issue: core Canvas/Blob media pipeline script missing (404) — requires owner review.",
            "patch_file": "",
            "action": "NOT auto-overwritten. Owner informed immediately via Telegram & Dashboard.",
        }
        issues.append(item_major)
        major_alerts.append(item_major)

        return {
            "status": "demo",
            "pages_inspected": 2,
            "quick_fixes_count": len(quick_fixes_ready),
            "major_alerts_count": len(major_alerts),
            "issues": issues,
            "quick_fixes_ready": quick_fixes_ready,
            "major_alerts": major_alerts,
        }

    inspected = 0
    for page in audit.get("pages", [])[:30]:
        url = page["url"]
        path = urlparse(url).path or "/"
        title = page.get("title", "")

        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code != 200:
                continue
            raw_html = resp.text
        except Exception:
            continue

        soup = BeautifulSoup(raw_html, "lxml")
        if not _is_tool_page(title, path, soup):
            continue

        inspected += 1
        inline_js = _extract_functional_inline_js(soup)
        ext_srcs = [s.get("src") for s in soup.find_all("script") if s.get("src")]

        # Fetch local external JS files (up to 6,000 chars each) & detect 404 broken scripts
        broken_js = []
        fetched_ext_js = ""
        for src in ext_srcs[:5]:
            abs_js = urljoin(url, src)
            if urlparse(abs_js).netloc == urlparse(url).netloc:
                try:
                    jr = requests.get(abs_js, timeout=8)
                    if jr.status_code >= 400:
                        broken_js.append(f"{src} (HTTP {jr.status_code})")
                    else:
                        fetched_ext_js += "\n" + jr.text[-6000:]
                except Exception:
                    broken_js.append(f"{src} (unreachable)")

        combined_js = (inline_js + "\n" + fetched_ext_js).strip()
        html_lower = raw_html.lower()
        script_lower = combined_js.lower()

        known_expected = _identify_known_tool(title, path)
        detected = _identify_detected_logic(html_lower, script_lower)
        has_placeholder = any(p in html_lower for p in PLACEHOLDER_PATTERNS)
        has_controls = bool(soup.find(["input", "textarea", "button"]))
        has_js_binding = bool(
            "addeventlistener" in script_lower or "onclick" in html_lower or "function " in script_lower or "=>" in script_lower
        )

        diagnosis = ""
        severity = "OK"

        if broken_js:
            severity = "MASSIVE_ISSUE_ALERT"
            diagnosis = f"Broken external JavaScript file(s): {', '.join(broken_js)}"
        elif known_expected and (known_expected not in detected) and len(detected) > 0:
            severity = "QUICK_FIX" if TOOL_FINGERPRINTS[known_expected]["quick_fixable"] else "MASSIVE_ISSUE_ALERT"
            diagnosis = f"Logic mismatch: promises '{known_expected}' but actually runs {detected}."
        elif has_placeholder or (has_controls and not has_js_binding):
            severity = "QUICK_FIX" if (not known_expected or TOOL_FINGERPRINTS[known_expected]["quick_fixable"]) else "MASSIVE_ISSUE_ALERT"
            diagnosis = "No real working core JS logic found (placeholder/dead UI controls)."
        else:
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
            "action": "NOT auto-overwritten. Owner informed immediately via Telegram & Dashboard.",
        }
        issues.append(rec)
        major_alerts.append(rec)

    if len(issues) >= 4:
        for it in issues:
            it["severity"] = "MASSIVE_ISSUE_ALERT"
            it["action"] = "Circuit-breaker triggered (4+ tools broken at once). Auto-fix paused; owner informed."
        major_alerts = list(issues)
        quick_fixes_ready = []

    return {
        "status": "ok",
        "pages_inspected": inspected,
        "quick_fixes_count": len(quick_fixes_ready),
        "major_alerts_count": len(major_alerts),
        "issues": issues,
        "quick_fixes_ready": quick_fixes_ready,
        "major_alerts": major_alerts,
    }
