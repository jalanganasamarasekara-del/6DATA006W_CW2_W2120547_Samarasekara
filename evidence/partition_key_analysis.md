# Partition key analysis (documents that would be loaded into Cosmos DB)

- **/product_id**: 9000 distinct values, docs per value: min=1, mean=1.0, max=1, coefficient of variation=0.00
- **/category**: 5 distinct values, docs per value: min=1738, mean=1800.0, max=1842, coefficient of variation=0.02

Interpretation: /category has very low cardinality, so a few logical partitions hold everything (each logical partition has a size cap and shares one physical partition's throughput) and one popular category could become hot. /product_id has high cardinality and makes point reads cheap, BUT category-level queries become cross-partition. Neither key can *guarantee* the absence of hot partitions - request distribution must be monitored (Azure Monitor / Cosmos DB Insights).