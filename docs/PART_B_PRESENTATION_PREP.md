# Part B (40 marks) - 15-minute presentation prep
Marks reward: confident walkthrough, working live demo, theory answers, and **knowing your own code line by line**.

## Suggested 15-minute run sheet
| Min | Content |
|---|---|
| 0-1 | ID, track ODD, dataset, one-slide architecture |
| 1-3 | Phase 1: Bronze/Silver/Gold, SCD2 before/after, plan comparison |
| 3-6 | Phase 2: 2-3 min cloud video (producer -> ASA -> Function alert) + explain event time/tumbling window |
| 6-8 | Phase 3: **live Streamlit demo**, Cosmos RU table, KQL results |
| 8-10 | Phase 4: AutoML metrics, grounded LLM JSON, Content Safety table, green CI |
| 10-15 | Examiner questions - keep answers to 30-45 seconds, then offer to show the code |

## Rehearse these (short model answers)
1. **Why Delta Lake, not plain Parquet?** ACID transactions via `_delta_log`, schema enforcement, MERGE, time travel; needed for atomic SCD2.
2. **Why Bronze as strings?** Preserve the source exactly (auditability, replay); typing/validation belongs in Silver.
3. **Why partition Silver by category?** Low cardinality (few values), common filter -> partition pruning; avoid high-cardinality keys (small-files problem).
4. **How does your MERGE do SCD2 atomically?** Changed products appear twice in the source: with merge_key to close the current row, with NULL key to insert the new version; one MERGE = one transaction.
5. **How do you detect change / what stops two current rows?** Compare incoming value with the current row; invariants assert one current row per product and no validity gaps.
6. **RDD vs DataFrame?** RDD lambdas are opaque Python; DataFrame goes through Catalyst (pushdown, pruning) and Tungsten/WSCG; both shuffle once for the aggregation; tiny data so timings are overhead-dominated.
7. **What is a shuffle / stage boundary?** Wide dependency (reduceByKey/groupBy) redistributes by key across the network; Spark cuts a new stage there.
8. **Event time vs processing time; why TIMESTAMP BY?** Windows should reflect when it happened; otherwise ASA uses arrival time.
9. **Why tumbling here?** Fixed, non-overlapping 10 s summaries - each event counted once; hopping/sliding overlap and double count if summed.
10. **Late/out-of-order events?** ASA tolerance policies (defaults 5 s late, 0 s out-of-order); outside tolerance events are dropped/adjusted; trade-off completeness vs latency.
11. **Partition key choice in Event Hubs?** category keeps per-category order; only 5 keys over 2 partitions -> possible skew; order is per partition, not global.
12. **At-least-once and duplicates?** Retries/redelivery can duplicate; event_id/dedup_key and idempotent handling.
13. **Why is the Function stateless/idempotent?** Instances are ephemeral and may be retriggered when ASA appends; logging only, dedup_key included.
14. **Cosmos RU?** Normalised cost of CPU/memory/IO; 1 KB point read = 1 RU; queries cost more; serverless bills consumed RUs.
15. **Why /product_id?** High cardinality, spreads data/requests, point reads cheap; trade-off: category queries cross-partition; no guarantee vs hot partitions - monitor.
16. **Why serverless Cosmos?** Intermittent small workload; no idle provisioned RU/s cost; limits on burst throughput.
17. **KQL `has_any` vs `contains`?** `has_any` = whole-term match using the term index; `contains` = substring scan, slower.
18. **Streamlit rerun model + caching?** Script reruns top-to-bottom on each interaction; `cache_data` memoises queries with TTL; `cache_resource` keeps the client; cached data is shared across users.
19. **AutoML metric choice?** AUC (threshold-independent) + F1/confusion matrix for class balance; accuracy misleading when imbalanced.
20. **Leakage?** Satisfaction may be post-purchase; group-aware split avoids same product in train/test; no target/ID features.
21. **How did you stop the LLM hallucinating?** Facts computed in code, JSON schema, evidence-field allow-list, number-grounding check, no quotes, temp 0, retries; still verify manually.
22. **Content Safety severity levels?** 0/2/4/6 per category; threshold 2 is strict (more false positives) - tune by risk.
23. **What does CI check?** Ruff lint + pytest unit tests for schema/grounding/summary builder on every push (no cloud dependency).
24. **FinOps?** Budgets at $20/$50/$75, ephemeral compute, teardown evidence, actual spend.
25. **What would you change for production?** Managed identities + Key Vault, Event Hubs Capture/checkpointing, IaC (Bicep/Terraform), monitoring alerts, data contracts, tests on Spark logic.

## Before the day
- Run the whole pipeline once more end-to-end and time it; keep resources deployed *only* if the video/live demo needs them.
- Be able to open any script and explain each block; practise changing one parameter live (e.g., window size, threshold).
- Have Streamlit running locally with fallback data in case Wi-Fi/Azure fails.
