"""Shared helpers for Phase 1. Runs on a laptop / GitHub Codespaces / Azure Databricks.

LAKE_MODE=adls  -> abfss://<layer>@<account>.dfs.core.windows.net/<name>
LAKE_MODE=local -> ./lake/<layer>/<name>   (zero-cost fallback)
"""
import glob
import json
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional (e.g. on Databricks)
    pass

LAKE_MODE = os.getenv("LAKE_MODE", "adls")
ACCOUNT = os.getenv("STORAGE_ACCOUNT", "")
ACCOUNT_KEY = os.getenv("STORAGE_KEY", "")
LOCAL_ROOT = os.getenv("LOCAL_LAKE_ROOT", "./lake")
RAW_DIR = os.getenv("RAW_DIR", "data/raw")
EVIDENCE_DIR = Path(os.getenv("EVIDENCE_DIR", "evidence"))

DATASET_NAME = "consumer_electronics"
DATASET_URL = "https://www.kaggle.com/datasets/rabieelkharoua/consumer-electronics-sales-dataset"
DATASET_PUBLISHER = "rabieelkharoua"
SEED = int(os.getenv("CW_SEED", "20270104"))

# Documented generation rule for the DERIVED event_timestamp (the source has no timestamp):
#   event_timestamp = EVENT_TIME_BASE + source_row_number * EVENT_TIME_STEP_SEC
EVENT_TIME_BASE = "2026-01-01 00:00:00"
EVENT_TIME_STEP_SEC = 600


def get_spark(app_name="cw2"):
    """Return a Delta-enabled SparkSession (existing one on Databricks, local one elsewhere)."""
    from pyspark.sql import SparkSession

    if os.getenv("DATABRICKS_RUNTIME_VERSION"):
        spark = SparkSession.builder.getOrCreate()
    else:
        from delta import configure_spark_with_delta_pip

        builder = (
            SparkSession.builder.appName(app_name)
            .master("local[*]")
            .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
            .config(
                "spark.sql.catalog.spark_catalog",
                "org.apache.spark.sql.delta.catalog.DeltaCatalog",
            )
            .config("spark.sql.shuffle.partitions", "8")
        )
        extra = ["org.apache.hadoop:hadoop-azure:3.3.4"] if LAKE_MODE == "adls" else []
        spark = configure_spark_with_delta_pip(builder, extra_packages=extra).getOrCreate()
    spark.conf.set("spark.sql.session.timeZone", "UTC")
    if LAKE_MODE == "adls":
        spark.conf.set(f"fs.azure.account.key.{ACCOUNT}.dfs.core.windows.net", ACCOUNT_KEY)
    spark.sparkContext.setLogLevel("WARN")
    return spark


def lake_path(layer, name):
    if LAKE_MODE == "adls":
        return f"abfss://{layer}@{ACCOUNT}.dfs.core.windows.net/{name}"
    return str((Path(LOCAL_ROOT) / layer / name).resolve())


def raw_csv_path():
    override = os.getenv("RAW_SOURCE")  # e.g. an abfss:// path when running on Databricks
    if override:
        return override
    files = sorted(glob.glob(os.path.join(RAW_DIR, "*.csv")))
    if len(files) != 1:
        raise SystemExit(f"Expected exactly one CSV in {RAW_DIR}, found: {files}")
    return Path(files[0]).resolve().as_uri()


def save_evidence(name, obj):
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    path = EVIDENCE_DIR / name
    with open(path, "w", encoding="utf-8") as fh:
        if isinstance(obj, str):
            fh.write(obj)
        else:
            json.dump(obj, fh, indent=2, default=str)
    print(f"[evidence] wrote {path}")
