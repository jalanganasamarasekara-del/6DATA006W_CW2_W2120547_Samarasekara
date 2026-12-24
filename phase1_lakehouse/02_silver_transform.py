"""Phase 1.1 SILVER - cast types, derive the Table-3 columns, reject invalid rows, partition.

Generated (NOT original Kaggle) columns: event_timestamp, summary_context, record_id, scd_value
are listed in the `generated_fields` column so they are visibly distinguished from native data.
"""
from pyspark.sql import functions as F

from common import (
    DATASET_NAME,
    EVENT_TIME_BASE,
    EVENT_TIME_STEP_SEC,
    get_spark,
    lake_path,
    save_evidence,
)

spark = get_spark("silver")
bronze = spark.read.format("delta").load(lake_path("bronze", DATASET_NAME))

# 1) Cast native columns to proper types (names unchanged -> raw attributes retained)
typed = (
    bronze.withColumn("ProductID", F.trim("ProductID"))
    .withColumn("ProductCategory", F.trim("ProductCategory"))
    .withColumn("ProductBrand", F.trim("ProductBrand"))
    .withColumn("ProductPrice", F.col("ProductPrice").cast("double"))
    .withColumn("CustomerAge", F.col("CustomerAge").cast("int"))
    .withColumn("CustomerGender", F.col("CustomerGender").cast("int"))
    .withColumn("PurchaseFrequency", F.col("PurchaseFrequency").cast("int"))
    .withColumn("CustomerSatisfaction", F.col("CustomerSatisfaction").cast("int"))
    .withColumn("PurchaseIntent", F.col("PurchaseIntent").cast("int"))
)

# 2) Reject invalid rows (empty product_id; empty category because we partition on it)
bad_id = F.coalesce(F.col("ProductID").isNull() | (F.col("ProductID") == ""), F.lit(True))
bad_cat = F.coalesce(F.col("ProductCategory").isNull() | (F.col("ProductCategory") == ""), F.lit(True))
rejects = typed.filter(bad_id | bad_cat).withColumn(
    "reject_reason", F.when(bad_id, "empty_product_id").otherwise("empty_category")
)
valid = typed.filter(~bad_id & ~bad_cat)

# 3) Table-3 derived columns (ODD track mapping)
silver = (
    valid.withColumn("product_id", F.col("ProductID").cast("string"))
    .withColumn("category", F.col("ProductCategory"))
    .withColumn("primary_metric", F.col("ProductPrice"))  # price, currency units as published
    .withColumn("secondary_metric", F.col("CustomerSatisfaction").cast("double"))  # 1-5
    .withColumn("target_label", F.col("PurchaseIntent"))  # original label 0/1
    .withColumn(
        "record_id",
        F.concat_ws(
            "-",
            F.regexp_replace("source_file", r"\.[^.]+$", ""),
            F.lpad(F.col("source_row_number").cast("string"), 7, "0"),
        ),
    )
    .withColumn(  # GENERATED: no timestamp exists in the source
        "event_timestamp",
        (
            F.unix_timestamp(F.lit(EVENT_TIME_BASE))
            + F.col("source_row_number") * F.lit(EVENT_TIME_STEP_SEC)
        ).cast("timestamp"),
    )
    .withColumn(  # GENERATED factual sentence built only from native fields
        "summary_context",
        F.format_string(
            "Product %s is a %s %s priced at %.2f (currency units as published). "
            "Customer satisfaction is %d out of 5 and purchase intention is %s.",
            F.col("product_id"),
            F.col("ProductBrand"),
            F.col("category"),
            F.col("ProductPrice"),
            F.col("CustomerSatisfaction"),
            F.when(F.col("PurchaseIntent") == 1, "yes").otherwise("no"),
        ),
    )
    .withColumn("scd_value", F.col("ProductPrice"))  # price history (changes are synthetic)
    .withColumn("generated_fields", F.lit("record_id,event_timestamp,summary_context"))
)

silver_path = lake_path("silver", DATASET_NAME)
(
    silver.write.format("delta")
    .mode("overwrite")
    .option("overwriteSchema", "true")
    .partitionBy("category")
    .save(silver_path)
)
rejects.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(
    lake_path("silver", DATASET_NAME + "_rejects")
)

s = spark.read.format("delta").load(silver_path)
total = s.count()
distinct_ids = s.select("record_id").distinct().count()
assert total == distinct_ids, "record_id must be unique"
dup_products = s.groupBy("product_id").count().filter("count > 1").count()
summary = {
    "bronze_rows": bronze.count(),
    "silver_rows": total,
    "rejected_rows": rejects.count(),
    "unique_record_ids": distinct_ids,
    "product_ids_with_multiple_records": dup_products,
    "event_timestamp_rule": f"{EVENT_TIME_BASE} UTC + source_row_number * {EVENT_TIME_STEP_SEC}s",
    "business_key_rule": "product-level baseline = first occurrence (lowest source_row_number)",
}
print(summary)
s.show(5, truncate=False)
save_evidence("phase1_silver_summary.json", summary)
