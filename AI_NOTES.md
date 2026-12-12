# AI Notes

## Three AI mistakes or sub-optimal suggestions caught

1. **Incorrect `.env` location assumption.** I initially reported that the Gemini configuration file was missing after checking the wrong location under the Brew Buddy directory. I caught this by asking for a path-level investigation; it showed the file at the inner project root, where `baseline.py` derives `ENV_PATH` from `PROJECT_ROOT`. I corrected the finding: the code's path was already correct, and both configuration variables were available after loading that file. No source change was needed.

2. **Insufficient TF-IDF relevance threshold and ranking.** I found that the initial `0.17` threshold did not distinguish unrelated text reliably: a capital-of-France query scored `0.1743`, while a relevant heart-condition question scored `0.1793`. Earlier retrieval also ranked a brewing entry above an angry order complaint and a product entry above a pregnancy-safety question. I caught this with local similarity-score inspection and retrieval tests. Retrieval was revised to combine text/topic cosine scores, filter generic terms, normalize “pregnant” to “pregnancy,” and add regression tests for orders, medical safety, and unrelated questions. The local tests subsequently passed for those cases; this remains lexical matching, not semantic retrieval.

3. **Stopped before completing requested reliability fixes.** After being asked to implement no-context handling, initialization-failure persistence, token validation, latency metrics, and tests, I made only a partial retrieval change and reported that the work was unfinished. The user had to request completion again. I identified this by comparing that response with the requested checklist. I later implemented the optimized result statuses, safe no-context fallback, client initialization handling, token validation, separate latency fields, and tests; the subsequent full local test run passed. This was a completion/process mistake rather than a defect found in a successful run.

## One decision I made against the AI's suggestion

- **AI suggestion:** If the assignment seed CSV could not be found, proceed with a documented synthetic dataset.
- **My decision:** I recovered and used the four original order rows and two ticket rows from the assignment PDF, then generated synthetic records only to extend the dataset. I explicitly rejected using the unrelated stock-market CSV.
- **Reason and evidence:** The assignment README requires generating orders from supplied seed rows. The generated CSVs retain the supplied rows, marked `assignment_seed`, and the Part C tests compare those rows with the seed constants before checking the 1,000-order total.
