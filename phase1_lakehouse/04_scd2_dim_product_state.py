"""Phase 1.2 - SCD Type 2 Dim_ProductState (electronics price history) with ONE atomic Delta MERGE.

Table columns: product_id, scd_value (price), valid_from, valid_to, is_current, version
Rules (document these in the report):
  * baseline = first occurrence of each product_id (lowest source_row_number), first 500 ids by id
  * synthetic change batches are deterministic: hash(product_id, SEED, batch_no)
      - ~80 % of products get a new price between -10 % and +10 %, ~20 % are unchanged
  * the base Kaggle data (Bronze/Silver) is never modified
"""
from delta.tables import DeltaTable
from pyspark.sql import Window
from pyspark.sql import functions as F

from common import DATASET_NAME, SEED, get_spark, lake_path, save_evidence

spark = get_spark("scd2")
N_PRODUCTS = 500
BASELINE_TS = "2026-01-01 00:00:00"
BATCHES = [(1, "2026-03-01 00:00:00"), (2, "2026-06-01 00:00:00")]
DIM_PATH = lake_path("gold", "dim_product_state")

silver = spark.read.format("delta").load(lake_path("silver", DATASET_NAME))

first_seen = Window.partitionBy("product_id").orderBy("source_row_number")
baseline = (
    silver.withColumn("rn", F.row_number().over(first_seen))
    .filter("rn = 1")
    .select("product_id", "scd_value")
    .orderBy(F.col("product_id").cast("long").asc_nulls_last(), "product_id")
    .limit(N_PRODUCTS)
)

# ---- initial load: every product has exactly one current version --------------------------
dim0 = (
    baseline.withColumn("valid_from", F.to_timestamp(F.lit(BASELINE_TS)))
    .withColumn("valid_to", F.lit(None).cast("timestamp"))
    .withColumn("is_current", F.lit(True))
    .withColumn("version", F.lit(1))
)
dim0.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(DIM_PATH)
print("Initial Dim_ProductState rows:", spark.read.format("delta").load(DIM_PATH).count())


def synthetic_batch(current_df, batch_no):
    """Deterministic 'upstream' price feed derived from the CURRENT state."""
    h = F.pmod(F.hash(F.col("product_id"), F.lit(SEED), F.lit(batch_no)), F.lit(1000))
    pct = (h - F.lit(500)) / F.lit(5000.0)  # -10.0 % .. +9.98 %
    selected = (h % 5) != 0  # ~80 % of products receive a new price
    new_val = F.when(selected, F.round(F.col("scd_value") * (F.lit(1.0) + pct), 2)).otherwise(
        F.col("scd_value")
    )
    return current_df.select("product_id", new_val.alias("scd_value")).orderBy("product_id")


def show_rows(ids, title):
    print(f"\n--- {title} ---")
    (
        spark.read.format("delta")
        .load(DIM_PATH)
        .filter(F.col("product_id").isin(ids))
        .orderBy("product_id", "version")
        .show(truncate=False)
    )


def apply_batch(batch_no, change_ts):
    dim = DeltaTable.forPath(spark, DIM_PATH)
    cur = (
        dim.toDF()
        .filter("is_current = true")
        .select(
            "product_id",
            F.col("scd_value").alias("cur_value"),
            F.col("version").alias("cur_version"),
        )
    )
    incoming = synthetic_batch(cur.select("product_id", F.col("cur_value").alias("scd_value")), batch_no)
    j = incoming.join(cur, "product_id", "left")

    # change detection: value differs from the current version (or product is brand new)
    changed = j.filter("cur_value IS NOT NULL AND scd_value <> cur_value")
    new_rows = j.filter("cur_value IS NULL")
    new_version = F.coalesce(F.col("cur_version") + 1, F.lit(1)).alias("version")

    # Classic SCD2 trick: each changed product appears TWICE in the merge source
    #   - once with merge_key = product_id  -> matches the current row -> close it
    #   - once with merge_key = NULL        -> never matches            -> insert new version
    to_insert = changed.unionByName(new_rows).select(
        F.lit(None).cast("string").alias("merge_key"), "product_id", "scd_value", new_version
    )
    to_close = changed.select(F.col("product_id").alias("merge_key"), "product_id", "scd_value", new_version)
    staged = to_insert.unionByName(to_close).withColumn(
        "change_ts", F.to_timestamp(F.lit(change_ts))
    )

    sample_ids = [r.product_id for r in changed.orderBy("product_id").limit(3).collect()]
    show_rows(sample_ids, f"BEFORE batch {batch_no}")

    (
        dim.alias("t")
        .merge(staged.alias("s"), "t.product_id = s.merge_key AND t.is_current = true")
        .whenMatchedUpdate(set={"is_current": "false", "valid_to": "s.change_ts"})
        .whenNotMatchedInsert(
            values={
                "product_id": "s.product_id",
                "scd_value": "s.scd_value",
                "valid_from": "s.change_ts",
                "valid_to": "CAST(NULL AS TIMESTAMP)",
                "is_current": "true",
                "version": "s.version",
            }
        )
        .execute()
    )
    show_rows(sample_ids, f"AFTER batch {batch_no}")
    return {"batch": batch_no, "change_ts": change_ts, "changed_products": changed.count()}


stats = [apply_batch(b, ts) for b, ts in BATCHES]

# ---- invariants (print these in the report / demo) -----------------------------------------
d = spark.read.format("delta").load(DIM_PATH)
one_current = d.groupBy("product_id").agg(F.sum(F.col("is_current").cast("int")).alias("n"))
assert one_current.filter("n != 1").count() == 0, "every product must have exactly one current row"
w = Window.partitionBy("product_id").orderBy("version")
gaps = (
    d.withColumn("next_from", F.lead("valid_from").over(w))
    .filter(F.col("next_from").isNotNull() & (F.col("valid_to") != F.col("next_from")))
)
assert gaps.count() == 0, "valid_to of version n must equal valid_from of version n+1"
print("INVARIANTS OK: exactly one current row per product; no gaps/overlaps in validity")

print("\nDelta transaction log (screenshot):")
(
    DeltaTable.forPath(spark, DIM_PATH)
    .history()
    .select("version", "timestamp", "operation", "operationMetrics")
    .show(truncate=False)
)
save_evidence(
    "phase1_scd2_summary.json",
    {"rows_total": d.count(), "rows_current": d.filter("is_current").count(), "batches": stats},
)
