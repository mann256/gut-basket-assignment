"""Send one minimal Gemini diagnostic prompt and save its real response or error."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

if __package__:
    from .baseline import ENV_PATH, PROJECT_ROOT, classify_gemini_error
else:
    from baseline import ENV_PATH, PROJECT_ROOT, classify_gemini_error


DIAGNOSTIC_PATH = PROJECT_ROOT / "part_b_brew_buddy" / "results" / "diagnostic_gemini.json"
PROMPT = "Reply with exactly: GEMINI_DIAGNOSTIC_OK"


def main() -> int:
    """Make at most one Gemini generation request; persist actual output without secrets."""
    load_dotenv(ENV_PATH, override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip()
    result: dict[str, Any] = {
        "model": model or None,
        "prompt": PROMPT,
        "response_text": None,
        "input_tokens": None,
        "output_tokens": None,
        "latency_s": None,
        "error": None,
        "warning": None,
    }

    if not api_key or not model:
        missing = [name for name, value in (("GEMINI_API_KEY", api_key), ("GEMINI_MODEL", model)) if not value]
        result["error"] = {
            "category": "configuration_error",
            "error_type": "MissingConfiguration",
            "http_status_code": None,
            "provider_status": None,
            "provider_error_message": None,
            "message": f"Missing required setting(s): {', '.join(missing)}",
        }
        _save_and_print(result)
        return 1

    try:
        client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
    except Exception as exc:
        result["error"] = classify_gemini_error(exc, api_key)
        _save_and_print(result)
        return 1

    started = time.perf_counter()
    try:
        response = client.models.generate_content(model=model, contents=PROMPT)
        result["latency_s"] = round(time.perf_counter() - started, 6)
        result["response_text"] = response.text
        usage = response.usage_metadata
        input_tokens = getattr(usage, "prompt_token_count", None) if usage is not None else None
        output_tokens = getattr(usage, "candidates_token_count", None) if usage is not None else None
        result["input_tokens"] = input_tokens if isinstance(input_tokens, int) else None
        result["output_tokens"] = output_tokens if isinstance(output_tokens, int) else None
        if result["input_tokens"] is None or result["output_tokens"] is None:
            result["warning"] = "Gemini response omitted one or more usage metadata token counts."
        if not isinstance(result["response_text"], str):
            result["warning"] = "Gemini returned no text; inspect any response safety metadata with Google AI Studio."
        _save_and_print(result)
        return 0
    except Exception as exc:
        result["latency_s"] = round(time.perf_counter() - started, 6)
        result["error"] = classify_gemini_error(exc, api_key)
        _save_and_print(result)
        return 1
    finally:
        try:
            client.close()
        except Exception:
            pass


def _save_and_print(result: dict[str, Any]) -> None:
    """Write one diagnostic record and print it without including credentials."""
    DIAGNOSTIC_PATH.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    DIAGNOSTIC_PATH.write_text(serialized, encoding="utf-8")
    print(serialized, end="")
    print(f"Saved diagnostic output to {DIAGNOSTIC_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
