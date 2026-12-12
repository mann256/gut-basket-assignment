"""TF-IDF-retrieval Brew Buddy evaluation using Gemini."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from typing import Any

from dotenv import load_dotenv
from google import genai
from google.genai import types

from part_b_brew_buddy import baseline
from part_b_brew_buddy.retrieval import retrieve


RESULTS_PATH = baseline.PROJECT_ROOT / "part_b_brew_buddy" / "results" / "results_optimized.json"
SYSTEM_PROMPT = baseline.SYSTEM_PROMPT
NO_CONTEXT_ANSWER = (
    "I’m Brew Buddy, Daily Brew’s assistant for coffee products and order support, so I can’t help "
    "with unrelated questions. I can help with our coffee products, brewing, storage, caffeine, "
    "or orders. What would you like to know?"
)
ORDER_HANDOVER_ANSWER = (
    "I can’t access live order tracking here. Please share your order ID; a support team member "
    "will need to verify the latest status with the courier."
)
_PERSONAL_ORDER_PATTERNS = (
    re.compile(r"\bwhere\s+(?:is|are)\s+(?:my|the)\s+(?:order|package|parcel|shipment|delivery)\b", re.I),
    re.compile(r"\btrack(?:ing)?\s+(?:(?:my|the)\s+)?(?:order|package|parcel|shipment|delivery)\b", re.I),
    re.compile(r"\bstatus\s+(?:of|for)\s+(?:my|the)\s+(?:order|package|parcel|shipment|delivery)\b", re.I),
    re.compile(r"\b(?:my|the)\s+(?:order|package|parcel|shipment|delivery)\b.{0,60}\b(?:status|shipped|delivered|arrived|received|missing|track(?:ing)?)\b", re.I),
    re.compile(r"\b(?:order|package|parcel|shipment|delivery)\b.{0,60}\b(?:hasn['’]?t|haven['’]?t|didn['’]?t|has not|have not|did not|never|not)\s+(?:been\s+)?(?:received|shipped|delivered|arrived)\b", re.I),
    re.compile(r"\b(?:i\s+)?(?:haven['’]?t|have not|didn['’]?t|did not|never)\s+(?:yet\s+)?received\s+(?:my|the)\s+(?:order|package|parcel|shipment|delivery)\b", re.I),
    re.compile(r"\bwaiting\b.{0,40}\b(?:forever|too long|a long time|no update)\b.{0,60}\b(?:my\s+)?order\b", re.I),
)
_GENERAL_SHIPPING_POLICY = re.compile(
    r"\b(?:shipping policy|delivery policy|how long (?:does|do|is)\b|delivery time|shipping time|when (?:will|do) orders ship)\b",
    re.I,
)


def is_customer_order_tracking_request(question: str) -> bool:
    """Identify a request about a specific customer's order, not general policy."""
    if not isinstance(question, str) or not question.strip():
        return False
    if _GENERAL_SHIPPING_POLICY.search(question):
        return False
    return any(pattern.search(question) for pattern in _PERSONAL_ORDER_PATTERNS)


def _valid_token_count(value: Any) -> int | None:
    """Return only provider-reported nonnegative integer token counts."""
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return value
    return None


def answer_optimized(
    question: str,
    knowledge_base: list[dict[str, Any]],
    client: genai.Client | None,
    model: str,
    *,
    client_error: dict[str, Any] | str | None = None,
) -> dict[str, Any]:
    """Retrieve context and return a complete result record without fabricating metrics."""
    total_started = time.perf_counter()
    if is_customer_order_tracking_request(question):
        record = {
            "question": question,
            "answer": ORDER_HANDOVER_ANSWER,
            "status": "deterministic_handover",
            "input_tokens": 0,
            "output_tokens": 0,
            "retrieval_latency_s": 0.0,
            "api_latency_s": 0.0,
            "total_latency_s": round(time.perf_counter() - total_started, 6),
            "error": None,
            "retrieved_entries": [],
            "estimated_cost_usd": 0.0,
        }
        return record
    retrieval_started = time.perf_counter()
    selected = retrieve(question, knowledge_base)
    retrieval_latency = round(time.perf_counter() - retrieval_started, 6)
    record: dict[str, Any] = {
        "question": question,
        "answer": None,
        "status": None,
        "input_tokens": None,
        "output_tokens": None,
        "retrieval_latency_s": retrieval_latency,
        "api_latency_s": 0.0,
        "total_latency_s": None,
        "error": None,
        "retrieved_entries": selected,
        "estimated_cost_usd": None,
    }

    if not selected:
        record.update(status="no_relevant_context", answer=NO_CONTEXT_ANSWER)
    elif client is None:
        record.update(status="client_initialization_failure", error=client_error or "Gemini client is unavailable.")
    else:
        api_started = time.perf_counter()
        try:
            context = json.dumps(selected, ensure_ascii=False, separators=(",", ":"))
            response = client.models.generate_content(
                model=model,
                contents=f"Retrieved knowledge-base entries:\n{context}\n\nCustomer question:\n{question}",
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
            )
            answer_text = response.text
            if not isinstance(answer_text, str) or not answer_text.strip():
                raise RuntimeError("Gemini returned no text answer")
            usage = getattr(response, "usage_metadata", None)
            record.update(
                status="success",
                answer=answer_text.strip(),
                input_tokens=_valid_token_count(getattr(usage, "prompt_token_count", None)),
                output_tokens=_valid_token_count(getattr(usage, "candidates_token_count", None)),
            )
            if record["input_tokens"] is None or record["output_tokens"] is None:
                record["warning"] = "Gemini usage metadata was missing or invalid; token counts are unavailable."
        except Exception as exc:
            record.update(
                status="api_failure",
                error=baseline.classify_gemini_error(exc, os.getenv("GEMINI_API_KEY")),
            )
        finally:
            record["api_latency_s"] = round(time.perf_counter() - api_started, 6)

    record["total_latency_s"] = round(time.perf_counter() - total_started, 6)
    return record


def main() -> int:
    """Evaluate all questions and save records even if Gemini setup fails."""
    load_dotenv(baseline.ENV_PATH, override=True)
    knowledge_base = baseline.load_kb()
    questions = baseline.load_questions()
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "").strip()

    client: genai.Client | None = None
    client_error: dict[str, Any] | str | None = None
    if not api_key:
        client_error = "GEMINI_API_KEY is missing from .env or the process environment."
    elif not model:
        client_error = "GEMINI_MODEL is missing from .env or the process environment."
    else:
        try:
            client = genai.Client(api_key=api_key)
        except Exception as exc:
            client_error = baseline.classify_gemini_error(exc, api_key)

    records = [
        answer_optimized(question, knowledge_base, client, model, client_error=client_error)
        for question in questions
    ]
    RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_PATH.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    failures = sum(record["status"] in {"api_failure", "client_initialization_failure"} for record in records)
    print(f"Saved {len(records)} evaluation records to {RESULTS_PATH}")
    print(f"Failed or blocked: {failures}/{len(records)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
