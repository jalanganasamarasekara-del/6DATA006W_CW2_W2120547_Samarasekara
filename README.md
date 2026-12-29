# 6DATA006W.1 Big Data Analytics - Coursework 2 (GlobalMart Omnichannel Intelligence Platform)

| Field | Value |
|---|---|
| Student ID | `W2120547` |
| Terminal digit (D0) | 7 |
| Allocated track | **ODD** - Consumer Electronics Sales & Purchase Intention |
| Kaggle dataset | https://www.kaggle.com/datasets/rabieelkharoua/consumer-electronics-sales-dataset |
| Publisher | rabieelkharoua |
| Date accessed | `24/12/2026` |
| Native file name(s) | `consumer_electronics_sales_data.csv` |
| Native row count(s) | `9001` |
| Licence | `Attribution 4.0 International (CC BY 4.0)` |


Event ordering / dedup rule when a product_id repeats: product-level baseline = first occurrence (lowest
`source_row_number`); stream order = shuffled by seed, `event_id = record_id:event_type` is the logical identity.

## Folders
`phase1_lakehouse/` Bronze-Silver-Gold, SCD2, RDD-vs-DataFrame | `phase2_streaming/` producer, ASA query, Azure Function |
`phase3_serving/` Cosmos DB, ADX KQL, Streamlit | `phase4_mlops/` AutoML, LLM, Content Safety, tests |
`.github/workflows/evaluate.yml` CI 


