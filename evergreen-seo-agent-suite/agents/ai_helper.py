"""Free-tier Gemini API wrapper with automatic model fallback."""

import os
import json

FALLBACK_MODELS = [
    "gemini-4-hydrogen",
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
]


def ask_gemini(prompt: str, fallback: str = "") -> str:
    """Tries Gemini 4 Hydrogen first, then auto-falls back if quota/limit is hit."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return fallback

    preferred = os.getenv("GEMINI_MODEL", "").strip()
    models = ([preferred] if preferred else []) + [m for m in FALLBACK_MODELS if m != preferred]

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except Exception as exc:
        return f"{fallback}\n\n<!-- Gemini client notice: {exc} -->".strip()

    last_err = ""
    for model_name in models:
        try:
            resp = client.models.generate_content(model=model_name, contents=prompt)
            text = getattr(resp, "text", None)
            if text:
                return text.strip()
        except Exception as exc:
            last_err = f"{model_name}: {exc}"
            continue

    return f"{fallback}\n\n<!-- Gemini API notice: {last_err} -->".strip()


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
