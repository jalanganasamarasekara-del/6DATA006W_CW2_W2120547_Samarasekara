"""Phase 1.3 - RDD (map/reduceByKey) vs DataFrame (Catalyst) for the SAME question.

Question (ODD): count LOW-satisfaction records (CustomerSatisfaction <= 2) by category + brand.
Set PAUSE_FOR_UI=1 to keep Spark alive so you can screenshot the Spark UI (http://localhost:4040).
"""
import contextlib
import io
import os
import statistics
import time
from operator import add

from pyspark.sql import functions as F

from common import DATASET_NAME, get_spark, lake_path, save_evidence

spark = get_spark("rdd_vs_df")
sc = spark.sparkContext
silver = spark.read.format("delta").load(lake_path("silver", DATASET_NAME))


def rdd_job():
    return (
        silver.select("category", "ProductBrand", "CustomerSatisfaction")
        .rdd.filter(lambda r: r["CustomerSatisfaction"] is not None and r["CustomerSatisfaction"] <= 2)
        .map(lambda r: ((r["category"], r["ProductBrand"]), 1))
        .reduceByKey(add)
    )


def df_job():
    return (
        silver.filter(F.col("CustomerSatisfaction") <= 2)
        .groupBy("category", "ProductBrand")
        .count()
    )


def timed(label, action, runs=5):
    action()  # warm-up so file listing / JVM warm-up is not counted
    times = []
    for _ in range(runs):
        t0 = time.perf_counter()
        action()
        times.append(time.perf_counter() - t0)
    print(f"{label}: median {statistics.median(times):.3f}s  (runs: {[round(t, 3) for t in times]})")
    return times


sc.setJobDescription("RDD: filter-map-reduceByKey")
rdd_times = timed("RDD      ", lambda: rdd_job().collect())
sc.setJobDescription("DataFrame: filter-groupBy-count")
df_times = timed("DataFrame", lambda: df_job().collect())

rdd_res = {k: v for k, v in rdd_job().collect()}
df_res = {(r["category"], r["ProductBrand"]): r["count"] for r in df_job().collect()}
assert rdd_res == df_res, "RDD and DataFrame results must match"
print("Results identical. Groups:", len(df_res), " low-satisfaction records:", sum(df_res.values()))

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    print("=== RDD lineage: rdd.toDebugString() ===")
    print(rdd_job().toDebugString().decode("utf-8"))
    print("\n=== DataFrame: explain(extended=True) ===")
    df_job().explain(extended=True)
    print("\n=== DataFrame: explain(mode='formatted') ===")
    df_job().explain(mode="formatted")
plans = buf.getvalue()
print(plans)
save_evidence("phase1_plans.txt", plans)
save_evidence(
    "phase1_rdd_vs_df_timing.json",
    {
        "rdd_seconds": rdd_times,
        "dataframe_seconds": df_times,
        "rows_in_silver": silver.count(),
        "note": "tiny dataset: runtime dominated by task scheduling and Python serialisation",
    },
)

if os.getenv("PAUSE_FOR_UI") == "1":
    print("Spark UI:", sc.uiWebUrl)
    input("Screenshot the Jobs/Stages/SQL tabs, then press Enter to exit ...")
