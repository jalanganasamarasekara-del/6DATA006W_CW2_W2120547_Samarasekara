# Technical Report template (max 2,500 words +-10 %, excluding tables, code snippets, references)
Write it in YOUR words from YOUR results. Every claim needs evidence (figure/table) + file reference.
Word budget: Intro 150 | Phase 1 600 | Phase 2 600 | Phase 3 600 | Phase 4 500 | Conclusion/FinOps 50-100

## 0. Title page: module, student ID, D0 = 5, track ODD, word count, GitHub URL, video link
## 1. Introduction and data provenance (150)
- Dataset URL, publisher, date accessed, file name(s), native rows/columns, licence + attribution (Table: native vs generated fields).
- Architecture diagram (draw.io/PowerPoint): Kaggle -> ADLS Bronze/Silver/Gold -> events -> Event Hubs -> ASA -> ADLS sink -> Function; Silver -> Cosmos / ADX -> Streamlit; Original data -> AML AutoML; LLM + Content Safety; GitHub Actions.
- Cost approach: budget alerts $20/$50/$75, deploy-test-capture-teardown, actual spend.
## 2. Phase 1 - Lakehouse (600)  [Fig: Bronze header/counts, ADLS paths, SCD2 before/after, plans]
- Medallion design decisions: Bronze all-string + provenance; Silver typing/derivations/rejects/partition by category (why: low-cardinality, query filter); Gold aggregates + units + business meaning.
- Delta Lake benefits used: ACID, schema enforcement, time travel/history.
- SCD2: columns, deterministic change batches (rule + seed), how the single MERGE closes+inserts atomically, invariants.
- RDD vs Catalyst: lineage vs optimised/physical plan; shuffle; WSCG; pushdown/pruning; runtime interpretation for a small dataset.
## 3. Phase 2 - Streaming and serverless (600)  [Fig: producer log, ASA config+query, sink JSON, function log]
- Event contract (7 fields + provenance fields); simulation rules; replay timestamp handling.
- Event Hubs: 1 TU, 2 partitions, partition key = category (justify + skew risk); retention/replay; consumer group.
- ASA: TIMESTAMP BY event time, tumbling vs hopping/sliding/session (why tumbling), late/out-of-order policy, 1 SU, output partitioning.
- Function: blob trigger, thresholds (coursework only), structured logging to App Insights, idempotency/dedup_key, at-least-once.
- Teardown evidence and deviations (e.g., Flex Consumption).
## 4. Phase 3 - Serving and visualisation (600)  [Fig: RU table, partition analysis, KQL outputs, Streamlit]
- /product_id vs /category (cardinality, skew, query patterns, trade-offs; no guarantee against hot partitions).
- RU benchmark table + interpretation (point read < single-partition query < cross-partition).
- KQL: three queries, units, term index explanation, simulated dates; imported record count.
- Streamlit: caching, filtering, data labelling, security (no keys in code).
## 5. Phase 4 - MLOps and safe GenAI (500)  [Fig: ROC, confusion matrix, importance, safety table, green CI]
- AutoML setup: features used, excluded columns, split strategy, class balance, 15-min cap, champion model, ROC-AUC/F1/confusion/importance, leakage discussion, limitations.
- LLM: grounding design, schema validation, retries, env-based auth, example output.
- Content Safety: thresholds, benign vs adversarial results, false positives/negatives.
- CI: lint + unit tests on push.
## 6. Critical evaluation and conclusion (50-100)
- Limitations: synthetic events/timestamps, small dataset, free-tier constraints, polling trigger latency.
- Production improvements: managed identity/Key Vault, Event Hubs Capture, checkpointing, monitoring/alerts, data contracts, IaC.
## References (Harvard): Microsoft Learn pages used, Delta Lake docs, Spark docs, Kaggle dataset citation.
## Appendix (not counted): AI-use note - state how you used AI tools (planning, debugging explanations) and confirm you understand and can defend every script (Part B).
