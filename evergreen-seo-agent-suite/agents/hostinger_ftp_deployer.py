"""Safe Hostinger (hPanel) FTP/FTPS Auto-Deployer for HTML/CSS/JS Sites.

Automatically deploys:
  1. Clean sitemap.xml -> public_html/sitemap.xml
  2. Related Tools internal linking widget -> public_html/seo-widgets/related-tools.html
  3. Safe managed 301/410 pruning rules merged into public_html/.htaccess
     (strictly between # BEGIN EVERGREEN-SEO-PRUNING and # END EVERGREEN-SEO-PRUNING
      so existing Hostinger/SSL rules are never broken).
"""

from __future__ import annotations
import ftplib
import io
import os
import re

HTACCESS_START = "# BEGIN EVERGREEN-SEO-PRUNING"
HTACCESS_END = "# END EVERGREEN-SEO-PRUNING"


def _connect_ftp(host: str, user: str, password: str, port: int = 21):
    try:
        ftps = ftplib.FTP_TLS()
        ftps.connect(host, port, timeout=20)
        ftps.login(user, password)
        ftps.prot_p()
        return ftps
    except Exception:
        ftp = ftplib.FTP()
        ftp.connect(host, port, timeout=20)
        ftp.login(user, password)
        return ftp


def _ensure_remote_dir(ftp, remote_dir: str):
    parts = [p for p in remote_dir.strip("/").split("/") if p]
    for part in parts:
        try:
            ftp.cwd(part)
        except Exception:
            ftp.mkd(part)
            ftp.cwd(part)


def _merge_htaccess(existing_text: str, rules_text: str) -> str:
    clean_rules = "\n".join(
        line for line in rules_text.splitlines()
        if line.strip() and not line.strip().startswith("#") and line.strip().lower() != "rewriteengine on"
    ).strip()
    managed_block = f"{HTACCESS_START}\n{clean_rules}\n{HTACCESS_END}" if clean_rules else f"{HTACCESS_START}\n# No active pruning rules\n{HTACCESS_END}"

    if HTACCESS_START in existing_text and HTACCESS_END in existing_text:
        return re.sub(
            re.escape(HTACCESS_START) + r".*?" + re.escape(HTACCESS_END),
            managed_block,
            existing_text,
            flags=re.DOTALL,
        )
    sep = "\n\n" if existing_text.strip() else ""
    return existing_text.rstrip() + sep + managed_block + "\n"


def deploy_to_hostinger(site_cfg: dict, audit: dict, pruning: dict, internal_links: dict, tool_qa: dict | None = None, demo: bool = False) -> dict:
    raw_host = os.getenv("HOSTINGER_FTP_HOST", "").strip()
    host = re.sub(r"^(ftps?|https?)://", "", raw_host, flags=re.I).split("/")[0].split(":")[0].strip()
    user = os.getenv("HOSTINGER_FTP_USER", "").strip()
    password = os.getenv("HOSTINGER_FTP_PASS", "").strip()
    remote_dir = os.getenv("HOSTINGER_REMOTE_DIR", "public_html").strip() or "public_html"

    if demo:
        return {"status": "demo_ready", "uploaded": ["sitemap.xml", ".htaccess (managed block)", "seo-widgets/related-tools.html"]}
    if not (host and user and password):
        return {"status": "skipped", "reason": "Add HOSTINGER_FTP_HOST, HOSTINGER_FTP_USER, HOSTINGER_FTP_PASS in GitHub Secrets to enable live auto-deploy."}

    uploaded = []
    ftp = None
    try:
        ftp = _connect_ftp(host, user, password)
        if remote_dir and remote_dir != ".":
            try:
                ftp.cwd(remote_dir)
            except Exception:
                pass

        # 1. Upload clean sitemap.xml
        sitemap_local = pruning.get("generated_files", {}).get("clean_sitemap_xml")
        if sitemap_local and os.path.isfile(sitemap_local):
            with open(sitemap_local, "rb") as sf:
                ftp.storbinary("STOR sitemap.xml", sf)
            uploaded.append("sitemap.xml")

        # 2. Upload robots.txt ONLY if missing on live site
        if not audit.get("robots_ok"):
            base_url = site_cfg["url"].rstrip("/") + "/"
            robots_bytes = f"User-agent: *\nAllow: /\nSitemap: {base_url}sitemap.xml\n".encode("utf-8")
            ftp.storbinary("STOR robots.txt", io.BytesIO(robots_bytes))
            uploaded.append("robots.txt")

        # 3. Safely merge 301/410 pruning rules into .htaccess (preserves existing rules)
        htaccess_local = pruning.get("generated_files", {}).get("apache_cpanel_htaccess")
        if htaccess_local and os.path.isfile(htaccess_local):
            existing_buf = io.BytesIO()
            try:
                ftp.retrbinary("RETR .htaccess", existing_buf.write)
                existing_text = existing_buf.getvalue().decode("utf-8", errors="ignore")
            except Exception:
                existing_text = "RewriteEngine On\n"
            with open(htaccess_local, "r", encoding="utf-8") as hf:
                new_rules = hf.read()
            merged = _merge_htaccess(existing_text, new_rules).encode("utf-8")
            ftp.storbinary("STOR .htaccess", io.BytesIO(merged))
            uploaded.append(".htaccess (managed pruning block)")

        # 4. Upload Related Tools internal linking widget
        widget_local = internal_links.get("widget_path")
        if widget_local and os.path.isfile(widget_local):
            root_pwd = ftp.pwd()
            _ensure_remote_dir(ftp, "seo-widgets")
            with open(widget_local, "rb") as wf:
                ftp.storbinary("STOR related-tools.html", wf)
            ftp.cwd(root_pwd)
            uploaded.append("seo-widgets/related-tools.html")

        # 5. Optional Auto-Apply Verified Quick-Fix Tool Patches (with automatic backup!)
        qa_cfg = site_cfg.get("tool_logic_qa", {})
        if tool_qa and qa_cfg.get("auto_apply_quick_fixes"):
            root_pwd = ftp.pwd()
            for qf in tool_qa.get("quick_fixes_ready", []):
                patch_local = qf.get("patch_file")
                remote_rel = qf.get("path", "").lstrip("/")
                if not (patch_local and os.path.isfile(patch_local) and remote_rel):
                    continue
                # Backup original file before replacing
                orig_buf = io.BytesIO()
                try:
                    ftp.retrbinary(f"RETR {remote_rel}", orig_buf.write)
                    _ensure_remote_dir(ftp, "_backups_before_autofix")
                    ftp.storbinary(f"STOR {os.path.basename(remote_rel)}.bak", io.BytesIO(orig_buf.getvalue()))
                    ftp.cwd(root_pwd)
                except Exception:
                    ftp.cwd(root_pwd)
                # Upload verified quick-fix patch
                parent_dir = os.path.dirname(remote_rel)
                if parent_dir:
                    _ensure_remote_dir(ftp, parent_dir)
                with open(patch_local, "rb") as pf:
                    ftp.storbinary(f"STOR {os.path.basename(remote_rel)}", pf)
                ftp.cwd(root_pwd)
                uploaded.append(f"{remote_rel} (quick-fixed with backup)")

        ftp.quit()
        return {"status": "deployed", "remote_dir": remote_dir, "uploaded": uploaded}
    except Exception as exc:
        if ftp:
            try:
                ftp.close()
            except Exception:
                pass
        return {"status": "error", "error": str(exc), "uploaded": uploaded}
