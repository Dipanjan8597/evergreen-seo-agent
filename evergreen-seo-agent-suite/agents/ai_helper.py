"""Optional free-tier Gemini API wrapper with graceful offline/no-key fallback."""

import os
import json
from typing import Optional


def ask_gemini(prompt: str, fallback: str = "") -> str:
    """Calls Gemini Free Tier if GEMINI_API_KEY is set; otherwise returns fallback."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return fallback

    model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        resp = client.models.generate_content(model=model_name, contents=prompt)
        text = getattr(resp, "text", None)
        return text.strip() if text else fallback
    except Exception as exc:
        return f"{fallback}\n\n<!-- Gemini API notice: {exc} -->".strip()


def ask_gemini_json(prompt: str, fallback_obj):
    """Requests JSON from Gemini Free Tier and safely falls back on error."""
    raw = ask_gemini(prompt, fallback="")
    if not raw:
        return fallback_obj
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    try:
        return json.loads(cleaned)
    except Exception:
        return fallback_obj
