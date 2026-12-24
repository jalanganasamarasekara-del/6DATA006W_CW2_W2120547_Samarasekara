"""Export small local files used by Phases 2-4 (producer, Cosmos, ADX, Streamlit, AutoML check).

silver_export.csv/.parquet : cleaned original records + derived columns (one row per record)
gold_export.parquet        : product-level Gold table (Streamlit fallback after teardown)
"""
from pathlib import Path

from common import DATASET_NAME, get_spark, lake_path, save_evidence

spark = get_spark("export")
out = Path("data/derived")
out.mkdir(parents=True, exist_ok=True)

s = (
    spark.read.format("delta")
    .load(lake_path("silver", DATASET_NAME))
    .selectExpr(
        "record_id",
        "product_id",
        "category",
        "ProductBrand AS brand",
        "primary_metric",
        "secondary_metric",
        "target_label",
        "CustomerAge AS customer_age",
        "CustomerGender AS customer_gender",
        "PurchaseFrequency AS purchase_frequency",
        "date_format(event_timestamp, \"yyyy-MM-dd'T'HH:mm:ss'Z'\") AS event_timestamp",
        "summary_context",
        "source_row_number",
    )
    .orderBy("source_row_number")
)
pdf = s.toPandas()
pdf.to_csv(out / "silver_export.csv", index=False)
pdf.to_parquet(out / "silver_export.parquet", index=False)

g = spark.read.format("delta").load(lake_path("gold", "product_summary")).toPandas()
g.to_parquet(out / "gold_export.parquet", index=False)
print(f"silver_export rows={len(pdf)}  gold_export rows={len(g)}  -> {out.resolve()}")
save_evidence("phase1_export_summary.json", {"silver_rows": len(pdf), "gold_rows": len(g)})
