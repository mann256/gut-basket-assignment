# Gut Basket Take-Home — Agent Instructions

## Goal
Implement Part B (Brew Buddy AI, mandatory) and Part C (order-tracking support web app) from the supplied take-home assignment.

## Stack
- Python 3.12
- FastAPI for the Part C web application
- SQLite for order/ticket persistence
- Google Gemini API for Brew Buddy; API key loaded from environment
- TF-IDF retrieval for the optimized Brew Buddy path
- HTML, CSS and vanilla JavaScript for the support UI
- pytest for tests

## Repository structure
- `part_b_brew_buddy/`: baseline, optimized assistant, KB, evaluation questions, expected answers and benchmark results.
- `part_c_order_tracking/`: FastAPI app, database layer, business logic, generated CSV/SQLite data, templates, static assets and tests.
- `ai-logs/`: exported Codex session logs. Never fabricate logs; export actual sessions here.
- `AI_NOTES.md`: record three real AI mistakes and one human decision against an AI suggestion as they occur.

## Engineering rules
- Preserve the assignment's baseline approach in `part_b_brew_buddy/baseline.py`; do not silently replace it.
- Use the same 15 evaluation questions for baseline and optimized measurements.
- Record actual provider token usage and measured latency. Never invent benchmark numbers.
- Keep medical questions safe: do not provide medical advice; refer customers to a qualified clinician.
- If the KB cannot answer, say so and offer support handover. Do not invent product policies.
- Order-status questions in Part B should use a deterministic handover response without an LLM call.
- Part C must support search by phone number, order ID and AWB; return a customer's orders newest first.
- Suggested replies must be editable and must not claim actions (refund, reshipment, delivery investigation) that the system has not performed.
- Flag shipped orders older than seven days that are not delivered, and customers with more than one open ticket.
- Use parameterized SQL queries and database indexes for search fields.
- Validate inputs and handle missing/ambiguous records gracefully.
- Do not commit `.env`, API keys, customer secrets or generated credentials.
- Keep dependencies minimal; do not add frameworks without a concrete need.

## Code conventions
- Prefer small, typed functions with clear names and docstrings where useful.
- Separate API routes, business logic and database access.
- Add tests for retrieval, safety rules, order search, reply generation and flags.
- Make all paths relative to the project root or module location, not the current shell directory.
- Run tests and report failures honestly before declaring work complete.

## How to run (target workflow)
1. Create and activate a Python 3.12 virtual environment.
2. Install `requirements.txt`.
3. Copy `.env.example` to `.env` and set `GEMINI_API_KEY` for live AI calls.
4. Run the Brew Buddy baseline/optimized evaluation scripts.
5. Run the Part C FastAPI app with `uvicorn part_c_order_tracking.app:app --reload` (final import path may be adjusted as implementation evolves).

## Do not
- Do not fabricate benchmark results, test results, AI logs or evaluation grades.
- Do not expose API keys in source, logs, screenshots or Git history.
- Do not over-engineer with a vector database, LangChain or Docker unless justified.
