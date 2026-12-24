"""Phase 1.1 BRONZE - ingest the UNALTERED Kaggle CSV + provenance columns into a Delta table.

Run from the repo root:  python phase1_lakehouse/01_bronze_ingest.py
Everything stays a STRING (no type inference) so Bronze mirrors the file exactly.
"""
import os

from pyspark.sql import functions as F
from pyspark.sql.types import LongType, StructField, StructType

from common import (
    DATASET_NAME,
    DATASET_PUBLISHER,
    DATASET_URL,
    get_spark,
    lake_path,
    raw_csv_path,
    save_evidence,
)

spark = get_spark("bronze")
raw = raw_csv_path()
print("Reading:", raw)

df = spark.read.option("header", True).option("inferSchema", False).csv(raw)
native_columns = df.columns
print("NATIVE HEADER (screenshot this):", native_columns)

# _metadata.file_path works locally and on Databricks (input_file_name() is deprecated)
df = df.select("*", F.col("_metadata.file_path").alias("source_file_path"))

# Stable row position in the source file (1-based) -> used later to build record_id
schema = StructType(df.schema.fields + [StructField("source_row_number", LongType(), False)])
rdd = df.rdd.zipWithIndex().map(lambda t: tuple(t[0]) + (t[1] + 1,))
df = spark.createDataFrame(rdd, schema)

bronze = (
    df.withColumn("source_file", F.element_at(F.split("source_file_path", "/"), -1))
    .withColumn("ingest_timestamp", F.current_timestamp())
    .withColumn("source_dataset_url", F.lit(DATASET_URL))
    .withColumn("source_publisher", F.lit(DATASET_PUBLISHER))
    .withColumn("source_date_accessed", F.lit(os.getenv("DATE_ACCESSED", "SET-DATE_ACCESSED")))
    .withColumn("source_licence", F.lit(os.getenv("DATASET_LICENCE", "SET-DATASET_LICENCE")))
    .withColumn("data_origin", F.lit("original_kaggle"))
)

path = lake_path("bronze", DATASET_NAME)
bronze.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(path)

n = spark.read.format("delta").load(path).count()
print(f"Bronze rows: {n}  ->  {path}")
bronze.show(5, truncate=False)
save_evidence(
    "phase1_bronze_summary.json",
    {"native_columns": native_columns, "bronze_row_count": n, "path": path, "source": raw},
)
