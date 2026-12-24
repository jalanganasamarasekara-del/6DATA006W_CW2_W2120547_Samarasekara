# 6DATA006W.1 Big Data Analytics - Coursework 2 (GlobalMart Omnichannel Intelligence Platform)

| Field | Value |
|---|---|
| Student ID | `<FILL IN>` |
| Terminal digit (D0) | 5 |
| Allocated track | **ODD** - Consumer Electronics Sales & Purchase Intention |
| Kaggle dataset | https://www.kaggle.com/datasets/rabieelkharoua/consumer-electronics-sales-dataset |
| Publisher | rabieelkharoua |
| Date accessed | `<FILL IN>` |
| Native file name(s) | `<FILL IN>` |
| Native row count(s) | `<FILL IN - from evidence/phase1_bronze_summary.json>` |
| Licence | `<FILL IN - copy from the Kaggle page>` |
| Demo video | `<FILL IN unlisted link>` |

## Data provenance (what is native vs generated)
| Item | Native Kaggle? | How produced |
|---|---|---|
| ProductID, ProductCategory, ProductBrand, ProductPrice, CustomerAge, CustomerGender, PurchaseFrequency, CustomerSatisfaction, PurchaseIntent | **Yes** | untouched in Bronze; typed in Silver |
| record_id | No (derived) | `<file name>-<source_row_number, 7 digits>` |
| event_timestamp (Silver) | **No - generated** | `2026-01-01 00:00:00 UTC + source_row_number x 600 s` |
| summary_context | **No - generated** | sentence built only from native fields |
| Dim_ProductState price changes | **No - synthetic** | deterministic hash(product_id, seed, batch) -10 %..+10 % |
| Streaming events (view/cart/purchase) | **No - simulated** | seeded RNG rules in `phase2_streaming/producer.py` |
| Seed | - | `CW_SEED=20270104` |

Event ordering / dedup rule when a product_id repeats: product-level baseline = first occurrence (lowest
`source_row_number`); stream order = shuffled by seed, `event_id = record_id:event_type` is the logical identity.

## Folders
`phase1_lakehouse/` Bronze-Silver-Gold, SCD2, RDD-vs-DataFrame | `phase2_streaming/` producer, ASA query, Azure Function |
`phase3_serving/` Cosmos DB, ADX KQL, Streamlit | `phase4_mlops/` AutoML, LLM, Content Safety, tests |
`.github/workflows/evaluate.yml` CI | `evidence/` logs and benchmark outputs | `docs/` guide, report template.

## Setup
1. Python 3.11 + Java 17; `pip install -r requirements.txt`; copy `.env.example` to `.env` and fill values.
2. Download Kaggle data into `data/raw/` (unmodified): `kaggle datasets download -d rabieelkharoua/consumer-electronics-sales-dataset --unzip -p data/raw`
3. Follow `docs/STEP_BY_STEP_GUIDE.md` phase by phase. Always run scripts **from the repo root**.
