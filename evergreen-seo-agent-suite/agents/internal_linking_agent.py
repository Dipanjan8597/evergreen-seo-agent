"""Smart Internal Linking & Safe HTML Auto-Injector Agent.

Finds orphan pages, maps contextual internal link pairs using topic/keyword
similarity (never linking to pruned/dead URLs), builds a clean Related Tools
HTML widget, and optionally auto-injects links into local HTML files between
<!-- AUTO-INTERNAL-LINKS-START --> and <!-- AUTO-INTERNAL-LINKS-END --> markers.
"""

from __future__ import annotations
import html
import os
import re
from urllib.parse import urlparse

STOPWORDS = {
    "the", "and", "for", "with", "free", "online", "your", "from", "that",
    "this", "tool", "tools", "html", "index", "com", "net", "org", "www",
    "how", "best", "guide", "without", "into", "page"
}

START_MARKER = "<!-- AUTO-INTERNAL-LINKS-START -->"
END_MARKER = "<!-- AUTO-INTERNAL-LINKS-END -->"
SINGLE_MARKER = "<!-- AUTO-INTERNAL-LINKS -->"


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) >= 3 and w not in STOPWORDS}


def _clean_anchor(title: str, path: str) -> str:
    if title:
        # Take the concise first segment before separators like | or — or -
        part = re.split(r"\s*[|—–\-:]\s*", title.strip())[0].strip()
        if 4 <= len(part) <= 55:
            return part
    slug = path.strip("/").split("/")[-1] if path.strip("/") else "Home"
    return slug.replace("-", " ").replace("_", " ").title() or "Image Resizer Tool"


def run_internal_linking(site_cfg: dict, audit: dict, pruning: dict, out_dir: str, demo: bool = False) -> dict:
    il_cfg = site_cfg.get("internal_linking", {})
    if not il_cfg.get("enabled", True):
        return {"status": "disabled", "recommendations": [], "injected_files": []}

    max_links = int(il_cfg.get("max_links_per_page", 4))
    base_url = site_cfg["url"].rstrip("/")
    pruned_urls = {c["url"].rstrip("/") for c in pruning.get("candidates", [])}

    if demo:
        pages_pool = [
            {"url": f"{base_url}/", "title": "YourFitting — Free Online Image Resizer & Aspect Ratio Fitter"},
            {"url": f"{base_url}/tools/instagram-4-5-resizer", "title": "Instagram 4:5 Photo Resizer (No Crop)"},
            {"url": f"{base_url}/tools/compress-jpg-50kb", "title": "Compress JPG to 50KB Without Losing Quality"},
            {"url": f"{base_url}/tools/youtube-thumbnail-16-9", "title": "YouTube Thumbnail 16:9 Exact Pixel Fitter"},
            {"url": f"{base_url}/tools/png-to-webp-converter", "title": "Convert PNG to WebP Under 100KB"},
        ]
        graph = {
            f"{base_url}/": [f"{base_url}/tools/instagram-4-5-resizer"],
            f"{base_url}/tools/instagram-4-5-resizer": [f"{base_url}/"],
            f"{base_url}/tools/compress-jpg-50kb": [],
            f"{base_url}/tools/youtube-thumbnail-16-9": [],
            f"{base_url}/tools/png-to-webp-converter": [],
        }
    else:
        pages_pool = [
            p for p in audit.get("pages", [])
            if p["url"].rstrip("/") not in pruned_urls
        ]
        graph = audit.get("internal_graph", {})

    # Count current inbound links per healthy page
    inbound = {p["url"].rstrip("/"): 0 for p in pages_pool}
    for src, targets in graph.items():
        for t in targets:
            tn = t.rstrip("/")
            if tn in inbound and tn != src.rstrip("/"):
                inbound[tn] += 1

    orphan_urls = [u for u, cnt in inbound.items() if cnt == 0 and u != base_url]

    # Build contextual link recommendations
    recommendations = []
    per_page_links = {}

    for src_page in pages_pool:
        src_url = src_page["url"].rstrip("/")
        src_path = urlparse(src_url).path or "/"
        existing_out = {t.rstrip("/") for t in graph.get(src_page["url"], [])}
        src_tokens = _tokenize(src_page.get("title", "") + " " + src_path)

        scored_targets = []
        for tgt_page in pages_pool:
            tgt_url = tgt_page["url"].rstrip("/")
            if tgt_url == src_url or tgt_url in existing_out:
                continue
            tgt_path = urlparse(tgt_url).path or "/"
            tgt_tokens = _tokenize(tgt_page.get("title", "") + " " + tgt_path)
            overlap = len(src_tokens & tgt_tokens)
            # Prioritize orphan pages so no healthy page stays isolated
            orphan_bonus = 3 if tgt_url in orphan_urls else 0
            score = overlap * 2 + orphan_bonus + (1 if tgt_path != "/" else 0)
            scored_targets.append((score, tgt_page, tgt_path, tgt_url in orphan_urls))

        scored_targets.sort(key=lambda x: x[0], reverse=True)
        chosen = scored_targets[:max_links]
        per_page_links[src_path] = []

        for score, tgt_page, tgt_path, is_orphan in chosen:
            anchor = _clean_anchor(tgt_page.get("title", ""), tgt_path)
            reason = "Fixes orphan page (0 inbound links)" if is_orphan else "Contextual topic match"
            rec = {
                "source_path": src_path,
                "target_path": tgt_path,
                "target_url": tgt_page["url"],
                "anchor_text": anchor,
                "reason": reason,
            }
            recommendations.append(rec)
            per_page_links[src_path].append(rec)

    # Generate reusable Related Tools HTML widget
    il_dir = os.path.join(out_dir, "internal_links", site_cfg["slug"])
    os.makedirs(il_dir, exist_ok=True)
    widget_path = os.path.join(il_dir, "related_tools_widget.html")

    top_unique_targets = []
    seen_targets = set()
    for r in recommendations:
        if r["target_path"] not in seen_targets and r["target_path"] != "/":
            seen_targets.add(r["target_path"])
            top_unique_targets.append(r)
        if len(top_unique_targets) >= 6:
            break

    widget_html = _render_widget_html(top_unique_targets)
    with open(widget_path, "w", encoding="utf-8") as fh:
        fh.write(widget_html)

    # Optional Safe Auto-Injection into local HTML files (requires explicit marker comments)
    injected_files = []
    local_root = (site_cfg.get("pruning", {}).get("local_site_root") or "").strip()
    if il_cfg.get("auto_inject_local_repo") and local_root and os.path.isdir(local_root) and not demo:
        for src_path, links in per_page_links.items():
            if not links:
                continue
            rel = src_path.lstrip("/")
            candidates = (
                [os.path.join(local_root, "index.html")]
                if not rel
                else [
                    os.path.join(local_root, rel),
                    os.path.join(local_root, f"{rel}.html"),
                    os.path.join(local_root, rel, "index.html"),
                ]
            )
            block = f"{START_MARKER}\n{_render_widget_html(links)}\n{END_MARKER}"
            for fpath in candidates:
                if os.path.isfile(fpath):
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as rf:
                        content = rf.read()
                    updated = None
                    if START_MARKER in content and END_MARKER in content:
                        updated = re.sub(
                            re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
                            block,
                            content,
                            flags=re.DOTALL,
                        )
                    elif SINGLE_MARKER in content:
                        updated = content.replace(SINGLE_MARKER, block, 1)
                    if updated and updated != content:
                        with open(fpath, "w", encoding="utf-8") as wf:
                            wf.write(updated)
                        injected_files.append(fpath)
                    break

    return {
        "status": "ok",
        "orphan_pages_detected": len(orphan_urls),
        "recommendations_count": len(recommendations),
        "recommendations": recommendations[:20],
        "widget_path": widget_path,
        "injected_files": injected_files,
    }


def _render_widget_html(links: list[dict]) -> str:
    items = "\n".join(
        f'    <li><a href="{html.escape(l["target_path"])}">{html.escape(l["anchor_text"])}</a></li>'
        for l in links
    )
    return (
        '<section class="evergreen-related-tools" aria-label="Related Tools">\n'
        "  <h3>Related Free Tools</h3>\n"
        "  <ul>\n"
        f"{items}\n"
        "  </ul>\n"
        "</section>\n"
    )
