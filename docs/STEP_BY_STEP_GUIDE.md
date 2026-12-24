# CW2 step-by-step guide (Track ODD): exactly WHERE to do each thing

**You have already done:** resource group, storage account, bronze/silver/gold containers, budget alerts ($20/$50/$75). 
This guide continues from there. Today = 24 Dec 2026; deadline = **Mon 4 Jan 2027, 13:00 GMT** (aim to submit Sat 2 Jan).

---
## 0. The six places you will work (learn these first)

| Name used in this guide | What it is | How to open it |
|---|---|---|
| **PORTAL** | Azure Portal (website) | https://portal.azure.com, sign in with your university account |
| **TERMINAL** | The command line *inside GitHub Codespaces* | see Step B2 (menu ☰ -> Terminal -> New Terminal, or press Ctrl+\`) |
| **EXPLORER** | The file tree on the left of Codespaces (upload/download/edit files) | first icon in the left sidebar |
| **ADX** | Azure Data Explorer web UI | https://dataexplorer.azure.com |
| **AML** | Azure Machine Learning Studio | https://ml.azure.com |
| **GITHUB** | github.com in your browser | https://github.com |

Rule of thumb: **anything that starts with `python`, `az`, `func`, `streamlit`, `git`, `bash` is typed in TERMINAL.** 
Anything with "click" is in PORTAL/ADX/AML/GITHUB. Always run commands from the **repo root** (the folder that contains `phase1_lakehouse/`).
Why Codespaces? Java + Spark + Hadoop on a personal Windows laptop is the #1 cause of student failures. Codespaces is a free Linux machine in your browser with everything pre-installed by `.devcontainer/devcontainer.json`.

**Screenshots:** take them with Windows `Win+Shift+S` / Mac `Cmd+Shift+4`. Save them using the names given (e.g. `P1-01-kaggle-header.png`) and drag them into EXPLORER -> `evidence/screenshots/` (create the folder). You will paste them into the report.

---
## PART A: Check what you already built (PORTAL, ~10 min)

**A1. Note your resource group name.** PORTAL -> search bar (top) -> type "Resource groups" -> open it -> write down the exact name of your group. In this guide it is written `<RG>`.

**A2. Confirm the storage account is ADLS Gen2 (VERY important).** PORTAL -> Storage accounts -> click yours -> **Overview** page -> scroll to the "Properties" tab area -> find **Hierarchical namespace**. 
- It must say **Enabled**. 
- If it says **Disabled**: left menu -> **Settings -> Data Lake Gen2 upgrade** -> follow the 3 steps (Review and agree -> Start upgrade). Wait until it finishes, then your account is ADLS Gen2. (Without this, Spark's `abfss://` paths will fail.)

**A3. Check your containers.** Storage account -> left menu **Data storage -> Containers**. You should see `bronze`, `silver`, `gold`. Click **+ Container** -> Name `streaming-sink` -> Create. (Phase 2 will write to it.)

**A4. Copy the account name and key (you need them in Step B7).** Storage account -> left menu **Security + networking -> Access keys** -> click **Show** next to *key1* -> copy **Storage account name** and **Key** into a private notepad. Never paste the key in the report or on GitHub.

**A5. Check public network access.** Storage account -> **Security + networking -> Networking** -> "Public network access" must be **Enabled from all networks** (otherwise Codespaces cannot reach it).

**A6. Budget evidence.** PORTAL -> search **Cost Management** -> **Budgets**. Screenshot the budget(s) showing the $20, $50, $75 alerts -> `P0-01-budgets.png`.

---
## PART B: Set up your coding workspace (GITHUB + Codespaces, ~20 min)

**B1. Create the repo.** GITHUB -> top-right **+ -> New repository** -> name `6DATA006W-CW2` -> **Private** -> tick **Add a README file** -> **Create repository**.

**B2. Open Codespaces.** On the repo page click the green **<> Code** button -> **Codespaces** tab -> **Create codespace on main**. A browser VS Code opens (1-2 min). 
- TERMINAL: top menu ☰ (three lines, top-left) -> **Terminal -> New Terminal**. A panel appears at the bottom with a prompt like `@yourname ➜ /workspaces/6DATA006W-CW2 (main) $`. This is where you type commands.

**B3. Get the starter kit into the repo.** 
1. Download `cw2_6DATA006W_ODD_starter_kit.zip` from this chat to your computer. 
2. In EXPLORER, right-click the empty area under your files -> **Upload...** -> choose the zip. 
3. In TERMINAL type (one line each, press Enter):
```
unzip cw2_6DATA006W_ODD_starter_kit.zip
cp -r cw2/. .
rm -rf cw2 cw2_6DATA006W_ODD_starter_kit.zip
ls -a
```
You should now see `phase1_lakehouse`, `phase2_streaming`, `.devcontainer`, `.github`, `README.md` etc.

**B4. Rebuild so Java/Azure CLI/Python 3.11 get installed.** Press **Ctrl+Shift+P** (Cmd+Shift+P on Mac) -> type `Codespaces: Rebuild Container` -> Enter -> confirm. Wait ~5 minutes; the Codespace reloads. Open a new TERMINAL again and check:
```
python --version      # Python 3.11.x
java -version         # openjdk 17
az --version | head -1
func --version        # 4.x
```
If `func` is missing: `npm i -g azure-functions-core-tools@4 --unsafe-perm true`.

**B5. Sign in to Azure from the terminal.**
```
az login --use-device-code
```
It prints a code and a URL. Open the URL in a browser tab, type the code, sign in with the university account. Back in TERMINAL run `az account show --query name -o tsv` - should say *Azure for Students*. If several subscriptions: `az account set --subscription "Azure for Students"`.

**B6. Git identity (once).**
```
git config --global user.name "Your Name"
git config --global user.email "you@example.com"
```

**B7. Create your `.env` file (your secrets file).**
```
cp .env.example .env
```
EXPLORER -> click `.env` (hidden files show in VS Code) and fill in, **no quotes, no spaces around `=`**:
```
LAKE_MODE=adls
STORAGE_ACCOUNT=<account name from A4>
STORAGE_KEY=<key1 from A4>
DATE_ACCESSED=2026-12-24
DATASET_LICENCE=<fill in during Step C3>
```
Save (Ctrl+S). `.env` is listed in `.gitignore`, so git will never upload it. Check: `git status` must NOT list `.env`.

**B8. Make the settings available to `az` commands too** (run in every new terminal that needs them):
```
set -a; source .env; set +a
export RG="<RG from A1>"
export SUFFIX="<your student id in lowercase, e.g. w1234567>"
```

**B9. Register Azure services once (takes ~5 min).**
```
bash azure_setup.sh providers
bash azure_setup.sh streaming-sink     # only if you skipped the portal click in A3 (error "already exists" is fine)
```

**B10. First commit.**
```
git add . && git commit -m "starter kit" && git push
```

---
## PART C: Get the Kaggle data (BROWSER + EXPLORER, ~10 min)

**C1. Download.** Browser -> https://www.kaggle.com/datasets/rabieelkharoua/consumer-electronics-sales-dataset -> sign in (free account) -> click **Download** -> **Download dataset as zip** -> unzip on your computer. Do **not** open/edit/save the CSV in Excel (that can change it).

**C2. Upload to Codespaces.** EXPLORER -> right-click folder `data/raw` -> **Upload...** -> choose the CSV.

**C3. Record facts for the README/report.** In TERMINAL:
```
ls -l data/raw
head -3 data/raw/*.csv        # the header line: screenshot -> P1-01-kaggle-header.png
wc -l data/raw/*.csv          # rows = number shown minus 1 (header)  -> screenshot P1-02-rowcount.png
```
On the Kaggle page find **License** (right-hand side "Usage Information") and copy it exactly into `.env` (`DATASET_LICENCE=`) and into `README.md`. Fill in the README table (student ID, file name, row count, date accessed).

**C4. Check the header matches the spec.** Expected columns: `ProductID, ProductCategory, ProductBrand, ProductPrice, CustomerAge, CustomerGender, PurchaseFrequency, CustomerSatisfaction, PurchaseIntent`. If a name differs, edit that name in `phase1_lakehouse/02_silver_transform.py` and mention it in the report.

**C5. Upload the untouched file to Bronze as the "raw landing copy".**
```
FILE=$(basename data/raw/*.csv)
az storage fs file upload -s "data/raw/$FILE" -p "raw/$FILE" -f bronze --account-name "$STORAGE_ACCOUNT" --account-key "$STORAGE_KEY"
```
PORTAL -> Storage account -> Containers -> bronze -> you should see a `raw` folder with your CSV. Screenshot -> `P1-03-bronze-raw.png`.

---
## PART D: PHASE 1: Lakehouse (15 marks) (TERMINAL, ~1-2 h)

The very first Spark run downloads Delta + hadoop-azure jars (1-3 min of "resolving dependencies" text). That is normal.

**D1. Bronze.** TERMINAL:
```
python phase1_lakehouse/01_bronze_ingest.py
```
You should see: `NATIVE HEADER ...`, `Bronze rows: <n>`, a table preview with extra columns `source_file`, `ingest_timestamp`, `source_dataset_url`...
- Check in PORTAL: Storage account -> Containers -> **bronze** -> `consumer_electronics` -> folder `_delta_log` and `part-*.parquet` files. Screenshots: terminal output -> `P1-04-bronze-run.png`, portal folder -> `P1-05-bronze-delta.png`.
- If you see `403`/`AuthorizationFailure`: wrong key or networking (A5). If `ClassNotFoundException ... AzureBlobFileSystem`: re-run (jar download); if still failing set `LAKE_MODE=local` in `.env` (zero-cost fallback; later upload `./lake/*` folders with `az storage fs directory upload`).

**D2. Silver.**
```
python phase1_lakehouse/02_silver_transform.py
```
Prints a summary (bronze rows, silver rows, rejected rows, unique record ids, rule text). PORTAL -> silver -> `consumer_electronics` -> folders `category=Laptops`, `category=Smartphones`... (this is the partitioning). Screenshots `P1-06-silver-run.png`, `P1-07-silver-partitions.png`.

**D3. Gold.**
```
python phase1_lakehouse/03_gold_aggregate.py
```
Screenshot the per-category table -> `P1-08-gold.png`. 
Write down the business interpretation (units): price = currency units as published; satisfaction 1-5; positive rate = share of PurchaseIntent = 1.

**D4. SCD Type 2.**
```
python phase1_lakehouse/04_scd2_dim_product_state.py
```
Screenshots: the `BEFORE batch 1` and `AFTER batch 1` tables (columns `is_current`, `valid_from`, `valid_to`, `version`) -> `P1-09-scd2-before-after.png`; the Delta history table -> `P1-10-delta-history.png`; the line `INVARIANTS OK` -> `P1-11-invariants.png`.

**D5. RDD vs DataFrame.**
```
PAUSE_FOR_UI=1 python phase1_lakehouse/05_rdd_vs_dataframe.py
```
The script waits at "Screenshot the Jobs/Stages/SQL tabs...". 
- In Codespaces click the **PORTS** tab (next to TERMINAL) -> row `4040 Spark UI` -> click the globe icon -> the Spark UI opens. Screenshot **Jobs**, **Stages**, **SQL/DataFrame** tabs -> `P1-12-spark-ui-jobs.png`, `...-stages.png`, `...-sql.png`. 
- Back in TERMINAL press Enter to finish. Plans are saved in `evidence/phase1_plans.txt`; open it in EXPLORER and screenshot the `toDebugString` and `explain(extended=True)` blocks -> `P1-13-rdd-lineage.png`, `P1-14-df-plan.png`.
- Be ready to explain: ShuffledRDD vs Exchange (both = one shuffle/stage boundary); DataFrame "Optimized Logical Plan" pushes the filter into the scan and prunes columns; `*(1)` = Whole-Stage Codegen; timings differ mostly because data is tiny (overhead and Python serialisation, not scalability).

**D6. Export files for later phases.**
```
python phase1_lakehouse/06_export_for_downstream.py
```
Creates `data/derived/silver_export.csv`, `silver_export.parquet`, `gold_export.parquet` (git-ignored).

**D7. Commit.** `git add . && git commit -m "Phase 1" && git push`

---
## PART E: PHASE 2: Streaming + serverless (15 marks)

**Order matters (saves money):** E1 create Function App (cheap) -> E2 deploy code -> E3 create Event Hubs + ASA -> E4 ONE capture session (producer + ASA + function + video) -> E5 teardown immediately.

### E1. Create the Function App (PORTAL)
PORTAL -> **Create a resource** -> search **Function App** -> **Create**.
- Choose hosting plan: **Flex Consumption** (Microsoft's current recommendation; the spec says Linux Consumption, so if you see a plain **Consumption** option you may use that, otherwise state the deviation in the report).
- Subscription = yours, Resource group = `<RG>`, Function App name = `func-bda-<SUFFIX>`, Region = same as your storage, Runtime stack **Python**, Version **3.11**, Instance size default.
- **Storage** tab: choose **Create new** (a separate storage account for the function host; do not reuse your lake account).
- **Monitoring** tab: **Enable Application Insights = Yes** (needed for alert logs).
- **Review + create -> Create** (1-3 min) -> **Go to resource**.

**Add the setting that points at your data lake:** Function App -> left menu **Settings -> Environment variables** -> **App settings** -> **+ Add**:
- Name `SINK_STORAGE_CONNECTION`, value = your lake storage account **connection string** (PORTAL -> lake storage account -> Security + networking -> Access keys -> *Connection string* under key1 -> Show/Copy).
- If you chose Flex Consumption: add another setting `BLOB_TRIGGER_SOURCE` = `EventGrid`.
Click **Apply** -> **Confirm**.

### E2. Deploy the code (TERMINAL)
```
cd phase2_streaming/function_app
func azure functionapp publish func-bda-<SUFFIX> --python
cd ../..
```
Success shows `Functions in func-bda-...: validate_window_file - [blobTrigger]`. 
- **Flex Consumption only:** create the Event Grid subscription: PORTAL -> your *lake* storage account -> left menu **Events** -> **+ Event Subscription** -> Name `sink-created`, Event Types: **Blob Created** only, Endpoint Type **Azure Function** -> *Configure an endpoint* -> pick your Function App and function `validate_window_file` -> Confirm -> **Filters** tab -> *Enable subject filtering* -> Subject begins with `/blobServices/default/containers/streaming-sink/` -> Create.

### E3. Create Event Hubs and the Stream Analytics job
**Event Hubs (TERMINAL):**
```
bash azure_setup.sh eventhubs
```
Copy the printed `EVENTHUB_CONN_STR=...` line into `.env` (replace the empty line). `EVENTHUB_NAME=shop-events` is already set. 
PORTAL -> Event Hubs namespace `ehns-bda-<SUFFIX>` -> **Overview**: confirm *Pricing tier Basic*, *Throughput units 1* -> screenshot `P2-01-eventhub-namespace.png`. Left menu **Entities -> Event Hubs -> shop-events**: *Partition count 2* -> `P2-02-eventhub-partitions.png`.

**Stream Analytics job (PORTAL):** **Create a resource** -> search **Stream Analytics job** -> Create:
- Name `asa-bda-<SUFFIX>`, resource group `<RG>`, same region, Hosting environment **Cloud**, **Streaming units: 1** -> Review + create -> Create -> Go to resource.
- Left menu **Job topology -> Inputs -> + Add input -> Event Hub**: Input alias `EventHubInput` -> *Select Event Hub from your subscriptions* -> namespace `ehns-bda-<SUFFIX>`, hub `shop-events`, consumer group `$Default`, authentication *Connection string*, Event serialization format **JSON**, Encoding **UTF-8** -> Save.
- **Outputs -> + Add output -> Blob storage/ADLS Gen2**: Output alias `AdlsSink`, pick your lake storage account, Container **Use existing -> streaming-sink**, Authentication *Connection string*, Path pattern `windows/{date}/{time}`, Date format `YYYY/MM/DD`, Time format `HH`, Event serialization format **JSON**, Format **Line separated** -> Save.
- **Query**: delete the default text, paste the contents of `phase2_streaming/asa_query.sql` (open it in EXPLORER, select all, copy) -> **Save query**.
- Left menu **Scale** (or the job Overview) -> confirm Streaming units = 1 -> screenshot `P2-03-asa-1su.png`; query screenshot `P2-04-asa-query.png`.

### E4. ONE capture session (do it when you have 30-45 min and are ready to record the video)
1. Start the video recording on your computer (Windows `Win+G` Xbox Game Bar, or Mac `Cmd+Shift+5`), showing your browser with Codespaces and Portal. Say what you are doing.
2. PORTAL -> ASA job -> **Overview -> Start -> Job output start time: Now -> Start**. Wait until Status = **Running** (1-2 min).
3. TERMINAL:
```
python phase2_streaming/producer.py
```
You see `Prepared ... candidate events; sending 10/s ...` then `t=0s sent=..`. Screenshot `P2-05-producer-log.png`. (Use `Ctrl+C` once at the end to show graceful shutdown: "producer closed cleanly"; it also writes `evidence/producer_run_summary.json`.)
4. After ~2 min, PORTAL -> lake storage account -> Containers -> **streaming-sink** -> `windows` -> year/month/day/hour folder -> a `.json` file. Click it -> **Download** or **Edit** to preview: you should see lines like `{"category":"Laptops","window_end":"...","EventVolume":7,"AvgMetricValue":0.21,"MaxLatencyMs":312}` -> `P2-06-sink-json.png` and `P2-07-sink-folders.png`.
5. PORTAL -> Function App -> left menu **Monitoring -> Log stream** (or **Application Insights -> Live metrics**). When a window average < 0 you will see `ALERT {...}` and `WINDOW_FILE_PROCESSED {...}` -> `P2-08-function-log.png`. 
   Application Insights -> **Logs** -> run: `traces | where message startswith "ALERT" or message startswith "WINDOW_FILE" | order by timestamp desc` -> `P2-09-appinsights.png`. (Logs may lag 2-5 minutes.)
6. **Failure-handling evidence (optional, 2 min):** stop the producer, set `EVENTHUB_NAME=wrong` in `.env`, run the producer 15 seconds -> it prints retry/back-off warnings and writes `evidence/failed_events.jsonl` -> screenshot `P2-10-retry.png`. Restore `shop-events`.
7. Stop recording (target 2-3 min). Upload to YouTube (Unlisted) or OneDrive/Panopto link. Keep the link for README.

> If the Function never fires (no logs after 5 min): check `SINK_STORAGE_CONNECTION`; polling triggers on a new Consumption app can take a few minutes; or switch to `BLOB_TRIGGER_SOURCE=EventGrid` + the Event Grid subscription above.

### E5. Teardown immediately (TERMINAL)
```
bash azure_teardown.sh
```
PORTAL -> check that the ASA job says **Stopped** and the Event Hubs namespace is gone -> screenshot `P2-11-teardown.png`. 
`git add . && git commit -m "Phase 2" && git push`

---
## PART F: PHASE 3: Serving, ADX, dashboard (15 marks)

### F1. Cosmos DB (Serverless) + RU benchmark
TERMINAL:
```
bash azure_setup.sh cosmos          # ~5 min; copy COSMOS_ENDPOINT and COSMOS_KEY lines into .env
set -a; source .env; set +a
python phase3_serving/partition_key_analysis.py
python phase3_serving/cosmos_load_and_benchmark.py
```
Outputs: upsert totals, then a table with (a) point read, (b) projected single-partition query, (c) cross-partition query (mean/min/max RU). Screenshots `P3-01-cosmos-load.png`, `P3-02-ru-table.png`, and `P3-03-partition-analysis.png` (open `evidence/partition_key_analysis.md`). 
PORTAL -> Cosmos DB account -> left menu **Data Explorer** -> `retail` -> `products` -> **Items** (documents) and **Settings** (Partition key `/product_id`) -> `P3-04-cosmos-explorer.png`. Also Overview showing **Capacity mode: Serverless** -> `P3-05-serverless.png`.
Interpretation notes: with ~1000 small docs there may be only one physical partition, so the cross-partition penalty looks small; at scale it fans out. Never claim a key "prevents" hot partitions.

### F2. ADX free cluster + 3 KQL queries (ADX)
1. Open https://aka.ms/kustofree -> sign in -> **Create cluster** (free) -> cluster name e.g. `bdaadx` -> **Create database** `CampusAnalytics`. Screenshot `P3-06-adx-cluster.png`.
2. In the query window paste and **Run** the `.create table ConsumerElectronics (...)` command from `phase3_serving/adx_queries.kql` (open the file in EXPLORER and copy).
3. Ingest: left menu **Data** -> **Ingest data** (or database name -> *Get data*) -> Source **Local file** -> drag `data/derived/silver_export.csv` (first download it: EXPLORER -> right-click `data/derived/silver_export.csv` -> **Download**) -> Table: *Existing table* `ConsumerElectronics` -> Format **CSV** -> tick **Ignore the first record** -> Next -> Finish. 
4. Run `ConsumerElectronics | count` and **write the number down** (should equal Silver rows) -> `P3-07-adx-count.png`.
5. Run Query 1, 2, 3 from the file, one at a time -> `P3-08-kql1.png`, `P3-09-kql2.png`, `P3-10-kql3-timechart.png`. Query 3 uses **render timechart**.

### F3. Streamlit dashboard (TERMINAL -> browser)
```
streamlit run phase3_serving/app.py
```
Codespaces shows a pop-up *"Your application running on port 8501 is available"* -> **Open in Browser** (or PORTS tab -> 8501 -> globe icon). 
Use the sidebar category filter; check the satisfaction bar chart and the 10-lowest-rated table. Screenshot with source line "Azure Cosmos DB (retail/products)" -> `P3-11-streamlit.png`. 
Stop with Ctrl+C. Fallback demo: `unset COSMOS_ENDPOINT COSMOS_KEY` then rerun -> source says "Gold Parquet export".
`git add . && git commit -m "Phase 3" && git push`

---
## PART G: PHASE 4: ML + safe GenAI (15 marks)

### G1. Prepare AutoML data (TERMINAL)
```
python phase4_mlops/01_prepare_automl_data.py
```
Screenshot the class balance and group split output -> `P4-01-class-balance.png`.

### G2. Azure ML workspace + AutoML job (start this early; it runs 15+ min)
```
bash azure_setup.sh aml            # creates workspace mlw-bda-<SUFFIX> and a scale-to-zero cluster (3-6 min)
```
Add `AML_WORKSPACE=mlw-bda-<SUFFIX>` and `SUBSCRIPTION_ID=<id>` to `.env` (subscription id: `az account show --query id -o tsv`).
```
set -a; source .env; set +a
python phase4_mlops/02_submit_automl_job.py
```
Open the printed **studio URL** (AML). If you hit "quota exceeded": PORTAL -> Subscriptions -> Usage + quotas, or change `--size` in `azure_setup.sh` to another small CPU VM.
When the job is **Completed** (AML -> Jobs -> your run): 
- **Overview**: best model name -> `P4-02-automl-overview.png` 
- **Models + child jobs / Metrics**: ROC-AUC, F1, **confusion matrix**, ROC curve -> `P4-03-metrics.png`, `P4-04-confusion.png` 
- **Explanations** (or *Model -> Explanations*): feature importance -> `P4-05-importance.png`
Then cross-check locally: `python phase4_mlops/03_baseline_sklearn.py` -> `P4-06-sklearn.png`.
Remember to discuss: class balance, group-aware split, leakage of `CustomerSatisfaction`, native sample count, 15-min cap.

### G3. LLM summarisation
1. GITHUB -> your profile picture -> **Settings -> Developer settings -> Personal access tokens -> Fine-grained tokens -> Generate new token** -> Name `models`, expiry 30 days, repository access: *Public repositories (read-only)*, **Account permissions -> Models: Read-only** -> Generate -> copy. Put into `.env` as `GITHUB_TOKEN=...`.
2. Check the current endpoint + model ID on GitHub Models (github.com/marketplace/models) and update `LLM_ENDPOINT` / `LLM_MODEL` in `.env` if different.
3. TERMINAL: `set -a; source .env; set +a` then
```
python phase4_mlops/llm_inference.py --category Smartphones
```
Output: `attempt 1: OK` and a JSON with `key_findings`, `evidence_fields`, `recommended_action` -> `P4-07-llm-json.png` (file `evidence/llm_output.json`).

### G4. Content Safety + CI
```
bash azure_setup.sh safety         # copy the two printed lines into .env
set -a; source .env; set +a
python phase4_mlops/run_safety_tests.py
python phase4_mlops/llm_inference.py --category Smartphones --with-safety
```
Screenshot the results table (blocked/allowed per category) -> `P4-08-safety-table.png`. Rows marked REVIEW = decide whether to change the threshold (`DEFAULT_THRESHOLD` in `content_safety.py`) and explain.
CI: `ruff check . && pytest -q` (expect "All checks passed" + "12 passed"), then
```
git add . && git commit -m "Phase 4" && git push
```
GITHUB -> your repo -> **Actions** tab -> workflow `evaluate` -> wait for the **green tick** -> open it -> `P4-09-actions-green.png`.

---
## PART H: Write-up, packaging, submission

**H1. Fill README.md** (student ID, D0=5, track ODD, dataset facts, row counts, licence, date accessed, video link).

**H2. Report (max 2,500 words +-10 %).** Use `docs/TECHNICAL_REPORT_TEMPLATE.md`; paste screenshots beside the claim they support; reference the script file names.

**H3. Make the ZIP (TERMINAL).** Replace ID and name:
```
zip -r 6DATA006W_CW2_<StudentID>_<LastName>.zip phase1_lakehouse phase2_streaming phase3_serving phase4_mlops .github requirements.txt README.md evidence docs -x "*/__pycache__/*" "*.env"
```
Add your finished **report PDF** to the zip too (upload it into EXPLORER first, then `zip -u <zipname> <report.pdf>`). Download the zip: EXPLORER -> right-click the zip -> **Download**. 
Open the zip on your computer and check: **no `.env`, no keys, no `data/raw`**.

**H4. Submit.** Blackboard -> module -> CW2 -> upload the single ZIP **before 13:00 GMT, Mon 4 Jan 2027** (do it by 2 Jan). Make sure the GitHub repo is up to date.

**H5. After you submit:** `az group delete -n <RG> --yes --no-wait` is the final clean-up, but only once you no longer need live resources for the January presentation (re-create what you need, or demo from your video + screenshots + local Streamlit fallback).

---
## PART I: Part B presentation
Use `docs/PART_B_PRESENTATION_PREP.md` (run sheet + 25 model Q&As). Practise opening each script and explaining it line by line; you will be asked about *your* code.

## Quick troubleshooting
| Problem | Fix |
|---|---|
| Command says `command not found: java/func/az` | rebuild container (B4) or reopen Codespace |
| `ModuleNotFoundError` | run `pip install -r requirements.txt` in TERMINAL |
| "No module named common" | you must run from repo root: `python phase1_lakehouse/xx.py` |
| Spark `AuthorizationFailure`/`403` | check A5 (networking) + key in `.env`; re-run `set -a; source .env; set +a` |
| `az` "not logged in" | `az login --use-device-code` again |
| ASA output folder empty | job not **Running**, alias names wrong (`EventHubInput`, `AdlsSink`), producer not running |
| Codespace stopped | it auto-stops when idle (files kept); reopen from GitHub -> Codespaces; stop it when you are done to save free hours |
| Credits run out | email Dr Hamzeh immediately; local emulation fallback = no marks lost (spec section 1.1) |

**Honest note:** the scripts were linted, compiled and unit-tested here, but I cannot run them against your live Azure subscription. Portal button names can differ slightly; if something fails, copy the exact error text into this chat and I will fix it with you.
