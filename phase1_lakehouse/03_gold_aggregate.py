"""Phase 1.1 GOLD - business aggregates by category and product_id.

Units / interpretation (ODD track):
  avg_primary_metric   = mean ProductPrice in currency units AS PUBLISHED (currency not stated)
  avg_secondary_metric = mean CustomerSatisfaction on a 1-5 scale (5 = most satisfied)
  positive_target_rate = share of records with PurchaseIntent = 1 (0-1). Business meaning:
                         conversion propensity of customers who viewed this product.
"""
from pyspark.sql import functions as F

from common import DATASET_NAME, get_spark, lake_path, save_evidence

spark = get_spark("gold")
silver = spark.read.format("delta").load(lake_path("silver", DATASET_NAME))

gold = silver.groupBy("category", "product_id").agg(
    F.count("*").alias("record_count"),
    F.round(F.avg("primary_metric"), 2).alias("avg_primary_metric"),
    F.round(F.avg("secondary_metric"), 3).alias("avg_secondary_metric"),
    F.round(F.avg("target_label"), 4).alias("positive_target_rate"),
)
gold_path = lake_path("gold", "product_summary")
gold.write.format("delta").mode("overwrite").option("overwriteSchema", "true").save(gold_path)

g = spark.read.format("delta").load(gold_path)
print("Gold rows:", g.count())
g.orderBy("category", "product_id").show(10, truncate=False)
cat_view = silver.groupBy("category").agg(
    F.count("*").alias("records"),
    F.round(F.avg("primary_metric"), 2).alias("avg_price"),
    F.round(F.avg("secondary_metric"), 2).alias("avg_satisfaction"),
    F.round(F.avg("target_label"), 3).alias("purchase_intent_rate"),
)
cat_view.show(truncate=False)
save_evidence("phase1_gold_summary.json", {"gold_rows": g.count(), "path": gold_path})
