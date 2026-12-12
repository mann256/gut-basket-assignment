# Gut Basket — Software Engineer Take-Home

Implementation of the two selected assignment parts:

- **Part B (mandatory):** Brew Buddy assistant with a preserved full-KB baseline, optimized retrieval path, deterministic order handover, and measured evaluation.
- **Part C:** Internal order-support web app with order search, editable suggested replies, and operational flags.

> This repository is scaffolded first. Benchmark results and completion claims will be added only after running the implementations and tests.

## Requirements
- Python 3.12
- A Google Gemini API key for live Brew Buddy inference (set `GEMINI_API_KEY` in `.env`)

## Setup

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env  # Windows; edit .env and add your key
```

## Run

Run commands will be finalized as the modules are implemented. See each part's directory for its implementation and evaluation instructions.

## Evaluation results

To be populated with measured baseline-versus-optimized token usage, cost, latency and manually graded answer quality after both versions run on the same 15 questions.

## AI-assisted development

- `AGENTS.md` contains project context and constraints for Codex.
- `ai-logs/` will contain genuine exported AI session logs.
- `AI_NOTES.md` records mistakes caught and independent engineering decisions.

## Next steps with another week

Potential follow-ups include richer retrieval evaluation, multilingual support, authentication/authorization for the internal dashboard, audit logging, pagination, and deployment hardening. These are not claimed as implemented.
