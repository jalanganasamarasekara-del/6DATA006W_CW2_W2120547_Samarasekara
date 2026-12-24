"""Phase 4.1 - submit the AutoML classification job (<=15 min) to Azure ML.

Prereq: az login; workspace + compute cluster exist (see docs guide Step 7.1).
Run from repo root:  python phase4_mlops/02_submit_automl_job.py
"""
import os

from azure.ai.ml import Input, MLClient, automl
from azure.ai.ml.constants import AssetTypes
from azure.ai.ml.entities import Data
from azure.identity import DefaultAzureCredential

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

ml = MLClient(
    DefaultAzureCredential(),
    os.environ["SUBSCRIPTION_ID"],
    os.environ["RESOURCE_GROUP"],
    os.environ["AML_WORKSPACE"],
)

inputs = {}
for split in ["train", "validation", "test"]:
    asset = ml.data.create_or_update(
        Data(
            name=f"odd-intent-{split}",
            version="1",
            type=AssetTypes.MLTABLE,
            path=f"data/automl/{split}",
            description=f"Original Kaggle rows, group-aware {split} split",
        )
    )
    inputs[split] = Input(type=AssetTypes.MLTABLE, path=f"azureml:{asset.name}:{asset.version}")

job = automl.classification(
    compute=os.getenv("AML_COMPUTE", "cpu-cluster"),
    experiment_name="odd-purchase-intent",
    training_data=inputs["train"],
    validation_data=inputs["validation"],
    test_data=inputs["test"],
    target_column_name="PurchaseIntent",
    primary_metric="AUC_weighted",
    enable_model_explainability=True,
)
job.set_limits(
    timeout_minutes=15,  # coursework cap
    trial_timeout_minutes=5,
    max_trials=20,
    max_concurrent_trials=1,
    enable_early_termination=True,
)
submitted = ml.jobs.create_or_update(job)
print("Submitted:", submitted.name)
print("Open in Studio:", submitted.studio_url)
