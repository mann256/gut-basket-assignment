"""Full-knowledge-base Brew Buddy baseline using Google's Gemini API."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types


PROJECT_ROOT = Path(__file__).resolve().parents[1]
KB_PATH = PROJECT_ROOT / "part_b_brew_buddy" / "kb" / "knowledge_base.json"
QUESTIONS_PATH = PROJECT_ROOT / "part_b_brew_buddy" / "eval" / "questions.txt"
RESULTS_PATH = PROJECT_ROOT / "part_b_brew_buddy" / "results" / "results_baseline.json"
ENV_PATH = PROJECT_ROOT / ".env"

SYSTEM_PROMPT = """You are Brew Buddy, the Daily Brew customer assistant.
Answer only with information contained in the complete knowledge base supplied
with the customer question. Do not add product facts, company policies, or
assumptions that are not in that knowledge base. If the information is
unavailable, say that you do not know and do not speculate; offer a support
handover when appropriate. Never provide medical advice. For pregnancy, heart
conditions, or medication questions, say Daily Brew products are food, not
medicine, and advise the customer to consult their doctor. Be concise and
empathetic, especially when a customer is upset."""


def sanitize_secret(text: str, secret: str | None) -> str:
    """Remove the configured API key from exception text before persistence or output."""
    return text.replace(secret, "[REDACTED]") if secret else text


def load_kb(path: Path = KB_PATH) -> list[dict[str, Any]]:
    """Load and validate every knowledge-base entry from the JSON file."""
    with path.open("r", encoding="utf-8") as file:
        document = json.load(file)

    entries = document.get("entries") if isinstance(document, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"Knowledge base at {path} must contain a non-empty entries list")
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict) or not all(
            isinstance(entry.get(field), str) and entry[field].strip()
            for field in ("id", "topic", "text")
        ):
            raise ValueError(f"Knowledge-base entry {index} must have non-empty id, topic, and text")
    return entries


def load_questions(path: Path = QUESTIONS_PATH) -> list[str]:
    """Load numbered evaluation questions in their original order."""
    questions: list[str] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        match = re.match(r"^\s*\d+\.\s*(.+?)\s*$", line)
        if not match:
            raise ValueError(f"Expected a numbered question on line {line_number} of {path}")
        questions.append(match.group(1))
    if len(questions) != 15:
        raise ValueError(f"Expected exactly 15 evaluation questions in {path}, found {len(questions)}")
    return questions


def call_llm(
    question: str,
    knowledge_base: list[dict[str, Any]],
    client: genai.Client,
    model: str,
) -> tuple[str, int | None, int | None]:
    """Send the full KB and one question to Gemini; return answer and reported usage."""
    kb_context = json.dumps(knowledge_base, ensure_ascii=False, separators=(",", ":"))
    response = client.models.generate_content(
        model=model,
        contents=f"Complete knowledge base:\n{kb_context}\n\nCustomer question:\n{question}",
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
    )

    answer_text = response.text
    if not isinstance(answer_text, str) or not answer_text.strip():
        raise RuntimeError("Gemini returned no text answer")

    usage = response.usage_metadata
    input_tokens = getattr(usage, "prompt_token_count", None) if usage is not None else None
    output_tokens = getattr(usage, "candidates_token_count", None) if usage is not None else None
    if not isinstance(input_tokens, int):
        input_tokens = None
    if not isinstance(output_tokens, int):
        output_tokens = None
    return answer_text.strip(), input_tokens, output_tokens


def classify_gemini_error(exc: Exception, secret: str | None = None) -> dict[str, Any]:
    """Preserve exception type and provider details while classifying common Gemini failures."""
    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and current not in chain:
        chain.append(current)
        current = current.__cause__ or current.__context__

    http_status: int | None = None
    provider_message: str | None = None
    provider_status: str | None = None
    for item in chain:
        code = getattr(item, "code", None)
        response = getattr(item, "response", None)
        if not isinstance(code, int) and response is not None:
            code = getattr(response, "status_code", None)
        if isinstance(code, int):
            http_status = code

        response_json = getattr(item, "response_json", None)
        if isinstance(response_json, dict):
            error_body = response_json.get("error", response_json)
            if isinstance(error_body, dict):
                message = error_body.get("message")
                status = error_body.get("status")
                body_code = error_body.get("code")
                if isinstance(message, str):
                    provider_message = message
                if isinstance(status, str):
                    provider_status = status
                if http_status is None and isinstance(body_code, int):
                    http_status = body_code
        message = getattr(item, "message", None)
        if provider_message is None and isinstance(message, str):
            provider_message = message

    raw_message = str(exc)
    if provider_message is None:
        provider_message = raw_message
    if secret:
        raw_message = raw_message.replace(secret, "[REDACTED]")
        provider_message = provider_message.replace(secret, "[REDACTED]")

    socket_permission_error = any(
        getattr(item, "winerror", None) == 10013
        or getattr(item, "errno", None) == 10013
        or "WinError 10013" in str(item)
        for item in chain
    )
    is_connect_error = any(
        type(item).__name__ == "ConnectError"
        or isinstance(item, (ConnectionError, TimeoutError))
        for item in chain
    )
    status_text = (provider_status or "").upper()

    if http_status is None and (socket_permission_error or is_connect_error):
        category = "socket_permission_error" if socket_permission_error else "connection_error"
    elif http_status in (401, 403) or status_text in {"UNAUTHENTICATED", "PERMISSION_DENIED"}:
        category = "authentication_error"
    elif http_status == 429 or status_text == "RESOURCE_EXHAUSTED":
        category = "rate_limit_error"
    elif http_status == 404 or status_text == "NOT_FOUND":
        category = "http_404_error"
    elif http_status is not None:
        category = "http_api_error"
    else:
        category = "client_or_unknown_error"

    return {
        "category": category,
        "error_type": type(exc).__name__,
        "http_status_code": http_status,
        "provider_status": provider_status,
        "provider_error_message": provider_message,
        "message": raw_message,
    }


def answer(
    question: str,
    knowledge_base: list[dict[str, Any]],
    client: genai.Client | None,
    model: str,
) -> dict[str, Any]:
    """Answer one question and preserve failures without inventing output or usage."""
    result: dict[str, Any] = {
        "question": question,
        "answer": None,
        "input_tokens": None,
        "output_tokens": None,
        "latency_s": None,
    }
    if client is None:
        result["error"] = "Gemini request not sent: GEMINI_API_KEY is missing."
        return result

    started = time.perf_counter()
    try:
        answer_text, input_tokens, output_tokens = call_llm(question, knowledge_base, client, model)
    except Exception as exc:  # A failed item should not prevent the rest of the evaluation from running.
        result["latency_s"] = round(time.perf_counter() - started, 6)
        result["error"] = classify_gemini_error(exc, os.getenv("GEMINI_API_KEY"))
        return result

    result.update(
        answer=answer_text,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_s=round(time.perf_counter() - started, 6),
    )
    if input_tokens is None or output_tokens is None:
        result["warning"] = "Gemini response omitted one or more usage metadata token counts."
    return result


def main() -> int:
    """Run all 15 questions against the full KB and save actual results or explicit failures."""
    load_dotenv(ENV_PATH, override=True)
    knowledge_base = load_kb()
    questions = load_questions()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip()

    client: genai.Client | None = None
    setup_error: str | None = None
    if not api_key:
        setup_error = "GEMINI_API_KEY is missing from .env or the process environment."
    elif not model:
        setup_error = "GEMINI_MODEL is missing from .env or the process environment."
    else:
        try:
            client = genai.Client(api_key=api_key)
        except Exception as exc:
            safe_message = sanitize_secret(str(exc), api_key)
            setup_error = f"Gemini client initialization failed ({type(exc).__name__}): {safe_message}"

    results = [answer(question, knowledge_base, client, model) for question in questions]
    if setup_error:
        for result in results:
            result["error"] = setup_error

    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    failures = sum("error" in result for result in results)
    print(f"Saved {len(results)} evaluation records to {RESULTS_PATH.relative_to(PROJECT_ROOT)}")
    if failures:
        print(f"Gemini evaluation incomplete: {failures}/{len(results)} questions failed or were blocked.")
        for index, result in enumerate(results, start=1):
            if "error" in result:
                error = result["error"]
                if isinstance(error, dict):
                    print(
                        f"  {index}. {error['category']} ({error['error_type']}, "
                        f"HTTP {error['http_status_code']}): {error['provider_error_message']}"
                    )
                else:
                    print(f"  {index}. {error}")
        return 1
    print(f"Gemini evaluation completed for model {model} ({len(results)} questions).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
