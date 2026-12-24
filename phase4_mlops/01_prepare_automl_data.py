"""Phase 4.1 - build leakage-aware train/validation/test MLTables from the ORIGINAL Kaggle file.

Run from repo root:  python phase4_mlops/01_prepare_automl_data.py
* uses <=10,000 original rows, ODD features only, target = PurchaseIntent
* ProductID is excluded from the features but used as the GROUP in a group-aware split, so the
  same product never appears in two splits (if ProductID is unique this equals a random split;
  say so in the report).
"""
import glob
from pathlib import Path

import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

SEED = 42
FEATURES = [
    "ProductCategory",
    "ProductBrand",
    "ProductPrice",
    "CustomerAge",
    "CustomerGender",
    "PurchaseFrequency",
    "CustomerSatisfaction",
]
TARGET = "PurchaseIntent"
GROUP = "ProductID"

csv = sorted(glob.glob("data/raw/*.csv"))[0]
df = pd.read_csv(csv)
if len(df) > 10_000:
    df = df.sample(10_000, random_state=SEED)
print(f"Rows used: {len(df)} (native rows: {len(df)})")
print("Class balance (PurchaseIntent):\n", df[TARGET].value_counts(normalize=True).round(3))
print("Distinct ProductID:", df[GROUP].nunique(), "of", len(df), "rows")

gss1 = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=SEED)
train_idx, rest_idx = next(gss1.split(df, groups=df[GROUP]))
train, rest = df.iloc[train_idx], df.iloc[rest_idx]
gss2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=SEED)
val_idx, test_idx = next(gss2.split(rest, groups=rest[GROUP]))
splits = {"train": train, "validation": rest.iloc[val_idx], "test": rest.iloc[test_idx]}

MLTABLE = """type: mltable
paths:
  - file: ./data.csv
transformations:
  - read_delimited:
      delimiter: ','
      encoding: utf8
      header: all_files_same_headers
"""
for name, part in splits.items():
    folder = Path("data/automl") / name
    folder.mkdir(parents=True, exist_ok=True)
    part[FEATURES + [TARGET]].to_csv(folder / "data.csv", index=False)
    (folder / "MLTable").write_text(MLTABLE)
    print(f"{name:<10} rows={len(part):>5}  positive rate={part[TARGET].mean():.3f}")
