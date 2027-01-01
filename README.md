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
| Native data records | `9000` (excluding header) |
| CSV lines | `9001` (including header) |
| Native columns | `9` |
| Licence | `Attribution 4.0 International (CC BY 4.0)` |

## Project Overview
The GlobalMart Omnichannel Intelligence Platform is an end-to-end big data engineering project developed for the ODD Consumer Electronics Sales and Purchase Intention track. It demonstrates the implementation of a cloud-connected data platform using Microsoft Azure, PySpark, Delta Lake, Azure Event Hubs, Azure Stream Analytics, Azure Cosmos DB, Azure Data Explorer, Streamlit, Azure Machine Learning and Generative AI.
The solution is organised into four phases:
->Phase 1 – Lakehouse: Batch ingestion, Bronze-Silver-Gold transformations, historical tracking using SCD Type 2 and distributed processing analysis.
->Phase 2 – Streaming: Simulated shopping events, asynchronous Event Hubs ingestion, Stream Analytics window aggregation and serverless event-driven validation.
->Phase 3 – Serving: Cosmos DB operational storage, request-unit benchmarking, ADX analytical queries and an interactive Streamlit dashboard.
->Phase 4 – MLOps and AI: Purchase-intention classification, grounded LLM summarisation, safety testing and continuous integration.

Event ordering / dedup rule when a product_id repeats: product-level baseline = first occurrence (lowest
`source_row_number`); stream order = shuffled by seed, `event_id = record_id:event_type` is the logical identity.

## LLM Configuration

The Phase 4 summarisation component uses the OpenAI-compatible OpenRouter API. The configured model identifier is `openrouter/free`, which provides free-model routing rather than identifying one fixed underlying model version.
The API endpoint and credentials are configured through environment variables. The summarisation script processes ten source-derived Smartphone records and produces a validated JSON response containing key findings, evidence fields and a recommended action.
Microsoft Foundry was also investigated as the originally intended hosting option; however, service errors prevented successful inference through the tested deployment. OpenRouter was therefore adopted as the alternative inference provider.
No API keys or other credentials are included in this repository.

## Folders
`phase1_lakehouse/` Bronze-Silver-Gold, SCD2, RDD-vs-DataFrame | `phase2_streaming/` producer, ASA query, Azure Function |
`phase3_serving/` Cosmos DB, ADX KQL, Streamlit | `phase4_mlops/` AutoML, LLM, Content Safety, tests |
`.github/workflows/evaluate.yml` CI 

## Demo Video
(https://drive.google.com/file/d/1-DiNQrOfLS_wZvq3-UyoJvmG86vlqjBp/view?usp=sharing)


