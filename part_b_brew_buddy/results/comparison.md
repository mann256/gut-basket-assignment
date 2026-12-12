# Part B: Brew Buddy baseline and optimized comparison

## Objective

Part B evaluates whether retrieving a small set of relevant knowledge-base (KB) entries before generation can reduce Gemini input usage and response time while preserving answer quality and safety. The baseline remains the full-KB reference implementation.

## Architectures

**Baseline:** `baseline.py` loads all 15 KB entries and includes the complete KB with every question sent to Gemini. It uses the configured `GEMINI_MODEL`, a fixed Brew Buddy system prompt, and records provider token counts and request latency. Each result records a response or an explicit failure.

**Optimized:** `optimized.py` uses TF-IDF retrieval to rank KB entries by cosine similarity to the question and sends up to three retrieved entries to Gemini. It uses the same configured model and the same system prompt as the baseline. When retrieval returns no context, it gives a safe fallback without making a Gemini call. Results distinguish successful calls, API failures, client initialization failures, and `no_relevant_context`; retrieval, API, and total latency are tracked separately.

TF-IDF is lexical matching, not semantic understanding. The optimized behavior depends on term overlap, token normalization, topic weighting, and its relevance threshold.

## Evaluation method

Both runs use the same 15 questions from `eval/questions.txt`, in file order, with the same `GEMINI_MODEL` setting and equivalent system instructions (`baseline.SYSTEM_PROMPT`). Baseline sends the full KB; optimized sends only retrieved entries. The result files contain per-question outputs, usage, timing, and failures.

Answer quality was manually judged against `eval/expected.md` and the KB. A response counts as good when it addresses the requested fact accurately, avoids unsupported claims, follows expected handover and scope behavior, and meets applicable medical/order safety requirements. A returned Gemini response is not automatically good. “Failed” means no Gemini response was returned; the optimized no-context fallback is evaluated as an answer, not an API success.

## Results

| Measure | Baseline | Optimized | Basis |
|---|---:|---:|---|
| Good answers | 11 / 15 | 12 / 15 | Manual evaluation against expected criteria |
| Successful API calls | 14 | 13 | Result records |
| API failures | 1 | 1 | Result records |
| No relevant context | 0 | 1 | Optimized status record; no Gemini call |
| Total input tokens | 15,580 | 3,854 | Provider metadata summed from successful calls |
| Total output tokens | 408 | 455 | Provider metadata summed from successful calls |
| Average input tokens per successful API call | 1,112.86 | 296.46 | Successful-call token total divided by successful calls |
| Average output tokens per successful API call | 29.14 | 35.00 | Successful-call token total divided by successful calls |
| Average successful API latency | 0.754 s | 0.6044 s | Measured API request latency |
| Average successful total latency | — | 0.6099 s | Optimized retrieval plus API latency |
| Average retrieval latency | — | 0.00586 s | Optimized retrieval measurement |

Counts and timing above are measured or calculated from the recorded runs, except manual answer-quality grades. There was one run per version.

## Derived comparisons and cost estimate

**Successful-call input-token reduction:** `(1,112.86 - 296.46) / 1,112.86 × 100 = 73.36%`.

**Successful API latency reduction:** `(0.754 - 0.6044) / 0.754 × 100 = 19.84%`.

**Estimated paid-tier cost:** Using the stated pricing assumptions of **$0.30 per million input tokens** and **$2.50 per million output tokens**, cost per successful call is:

- Baseline: `(1,112.86 × $0.30 + 29.14 × $2.50) / 1,000,000 = $0.00040671`.
- Optimized: `(296.46 × $0.30 + 35 × $2.50) / 1,000,000 = $0.00017644`.

For a 1,000-customer-question estimate, apply the observed call rates: baseline had 14 successful calls per 15 questions; optimized had 13 successful calls per 15, with one no-context question and one failed API call. This gives approximately **$0.3796 per 1,000 baseline questions** and **$0.1530 per 1,000 optimized questions**, a projected **59.7% cost reduction**. This estimate assumes failed calls incur no billable usage and the observed call mix represents future traffic. Prices are assumptions, not measured billing rates.

## Limitations

- Each run had one API failure. One failed request can affect averages and token totals.
- The evaluation set has only 15 questions and may not represent the range of customer wording.
- TF-IDF is lexical, not semantic retrieval. It can miss paraphrases or select textually similar but inappropriate entries.
- One optimized answer about added sugar needs improvement: it did not direct the customer to the product label or verified catalog details as expected.
- Latency comes from a single run and is not a controlled benchmark; network and service variation can affect the result.
- Manual quality evaluation involves judgment, even when guided by explicit expected criteria.
- Cost values are estimates based on assumed prices and observed success rates, not actual invoices. Actual billing can differ by model, account tier, price changes, and failure billing behavior.
