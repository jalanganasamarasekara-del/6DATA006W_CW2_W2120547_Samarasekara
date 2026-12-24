"""Phase 3.1 - evidence for choosing /product_id over /category (cardinality + skew)."""
from pathlib import Path

import pandas as pd

df = pd.read_csv("data/derived/silver_export.csv", dtype={"product_id": str})
df = df.sort_values("source_row_number").drop_duplicates("product_id", keep="first")

lines = ["# Partition key analysis (documents that would be loaded into Cosmos DB)\n"]
for key in ["product_id", "category"]:
    counts = df.groupby(key).size()
    cv = counts.std(ddof=0) / counts.mean() if len(counts) > 1 else 0.0
    lines.append(
        f"- **/{key}**: {counts.size} distinct values, docs per value: "
        f"min={counts.min()}, mean={counts.mean():.1f}, max={counts.max()}, "
        f"coefficient of variation={cv:.2f}"
    )
lines.append(
    "\nInterpretation: /category has very low cardinality, so a few logical partitions hold "
    "everything (each logical partition has a size cap and shares one physical partition's "
    "throughput) and one popular category could become hot. /product_id has high cardinality "
    "and makes point reads cheap, BUT category-level queries become cross-partition. "
    "Neither key can *guarantee* the absence of hot partitions - request distribution must be "
    "monitored (Azure Monitor / Cosmos DB Insights)."
)
text = "\n".join(lines)
print(text)
Path("evidence").mkdir(exist_ok=True)
Path("evidence/partition_key_analysis.md").write_text(text)
