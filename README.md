# Gut Basket — Software Engineer Take-Home

Implementation of two assignment parts:

- **Part B:** Brew Buddy assistant with a preserved full-KB baseline and TF-IDF retrieval path.
- **Part C:** Internal order-support web app with order search, editable suggested replies, and operational flags.

Part B benchmark findings are summarized in [`part_b_brew_buddy/results/comparison.md`](part_b_brew_buddy/results/comparison.md). It separates recorded measurements from estimated paid-tier costs.

Part C provides a local order-support dashboard backed by SQLite. It uses assignment seed rows plus reproducible fictional sample data; see [`part_c_order_tracking/README.md`](part_c_order_tracking/README.md) for the schema, dataset method, and scaling notes.

## Requirements

- Python 3.12
- A Google Gemini API key for live Brew Buddy inference (`GEMINI_API_KEY` in `.env`)

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env and set GEMINI_API_KEY and GEMINI_MODEL.
```

## Part B tests and evaluations

Run local tests without making API calls:

```powershell
.venv\Scripts\python.exe -m pytest tests/ -v -p no:cacheprovider
```

To reproduce the live evaluations after configuring `.env`:

```powershell
.venv\Scripts\python.exe -m part_b_brew_buddy.baseline
.venv\Scripts\python.exe -m part_b_brew_buddy.optimized
```

These commands make Gemini requests and write to `part_b_brew_buddy/results/results_baseline.json` and `results_optimized.json`, respectively. Baseline sends the complete KB; optimized sends retrieved entries, returns a local fallback when retrieval finds no relevant context, and handles customer-specific order tracking with a deterministic support handover without calling Gemini.

## Part C local dashboard

Generate or refresh the reproducible CSV data, then launch FastAPI locally:

```powershell
.venv\Scripts\python.exe -m part_c_order_tracking.generate_data
.venv\Scripts\python.exe -m uvicorn part_c_order_tracking.app:app --reload
```

Open `http://127.0.0.1:8000`. The app initializes its ignored local SQLite database on startup. Run all local tests, including Part C, with:

```powershell
.venv\Scripts\python.exe -m pytest tests/ part_c_order_tracking/tests/ -v -p no:cacheprovider
```

## AI-assisted development

- `AGENTS.md` contains project context and constraints for Codex.
- `ai-logs/` contains genuine exported AI session logs.
- `AI_NOTES.md` records mistakes caught and independent engineering decisions.

## Possible follow-ups

Richer retrieval evaluation, multilingual support, authentication/authorization for the internal dashboard, audit logging, pagination, and deployment hardening are potential future work and are not claimed as implemented.
