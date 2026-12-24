"""Phase 3.1 - load <=1000 curated product documents into Cosmos DB (Serverless) and benchmark RUs.

Run from repo root:  python phase3_serving/cosmos_load_and_benchmark.py
Container: database 'retail', container 'products', partition key /product_id
"""
import os
import statistics
from pathlib import Path

import pandas as pd
from azure.cosmos import CosmosClient, PartitionKey

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

ENDPOINT = os.environ["COSMOS_ENDPOINT"]
KEY = os.environ["COSMOS_KEY"]
SRC = os.getenv("SILVER_EXPORT", "data/derived/silver_export.csv")
MAX_DOCS = 1000
REPEATS = 20

client = CosmosClient(ENDPOINT, credential=KEY)
db = client.create_database_if_not_exists("retail")
# Serverless account: do NOT pass offer_throughput
container = db.create_container_if_not_exists(id="products", partition_key=PartitionKey(path="/product_id"))

# ---- curated documents: first occurrence per product_id, deterministic order ------------------
df = pd.read_csv(SRC, dtype={"product_id": str})
df = df.sort_values("source_row_number").drop_duplicates("product_id", keep="first")
df = df.sort_values("product_id", key=lambda s: pd.to_numeric(s, errors="coerce")).head(MAX_DOCS)
docs = [
    {
        "id": str(r.product_id),
        "product_id": str(r.product_id),
        "category": r.category,
        "primary_metric": float(r.primary_metric),
        "secondary_metric": float(r.secondary_metric),
        "target_label": int(r.target_label),
    }
    for r in df.itertuples(index=False)
]

charges = []


def hook(headers, _body):
    charges.append(float(headers.get("x-ms-request-charge", 0)))


# NOTE: the Python SDK has no bulk mode, so we upsert sequentially (fine for 1,000 docs).
for d in docs:
    container.upsert_item(d, response_hook=hook)
upsert_ru = sum(charges)
print(f"Upserted {len(docs)} docs; total {upsert_ru:.1f} RU (avg {upsert_ru / len(docs):.2f} RU/doc)")


def measure(label, fn):
    vals, n_items = [], 0
    for _ in range(REPEATS):
        charges.clear()
        n_items = fn()
        vals.append(sum(charges))
    return {
        "operation": label,
        "items_returned": n_items,
        "mean_RU": round(statistics.mean(vals), 2),
        "min_RU": round(min(vals), 2),
        "max_RU": round(max(vals), 2),
    }


pid = docs[len(docs) // 2]["product_id"]  # deterministic 'middle' product

results = [
    measure(
        "(a) point read: read_item(id, partition_key)",
        lambda: len([container.read_item(pid, partition_key=pid, response_hook=hook)]),
    ),
    measure(
        "(b) projected single-partition query",
        lambda: len(
            list(
                container.query_items(
                    "SELECT c.product_id, c.primary_metric FROM c WHERE c.product_id = @p",
                    parameters=[{"name": "@p", "value": pid}],
                    partition_key=pid,
                    response_hook=hook,
                )
            )
        ),
    ),
    measure(
        "(c) cross-partition query filtering secondary_metric",
        lambda: len(
            list(
                container.query_items(
                    "SELECT c.id, c.product_id, c.secondary_metric FROM c WHERE c.secondary_metric <= @m",
                    parameters=[{"name": "@m", "value": 2.0}],
                    enable_cross_partition_query=True,
                    response_hook=hook,
                )
            )
        ),
    ),
]
table = pd.DataFrame(results)
print(table.to_string(index=False))
Path("evidence").mkdir(exist_ok=True)
header = "| " + " | ".join(table.columns) + " |\n|" + "---|" * len(table.columns) + "\n"
rows = "".join("| " + " | ".join(str(v) for v in r) + " |\n" for r in table.itertuples(index=False))
Path("evidence/cosmos_ru_benchmark.md").write_text(
    f"RU benchmark (SDK-reported x-ms-request-charge, {REPEATS} repeats, {len(docs)} docs)\n\n"
    + header
    + rows
)
