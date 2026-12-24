"""Phase 4.1 (optional but excellent for Part B) - local sanity-check baseline on the SAME splits.

Gives an independent ROC-AUC / F1 / confusion matrix / permutation importance to compare with
the AutoML champion. Run after 01_prepare_automl_data.py.
"""
from pathlib import Path

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import confusion_matrix, f1_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

TARGET = "PurchaseIntent"
train = pd.read_csv("data/automl/train/data.csv")
test = pd.read_csv("data/automl/test/data.csv")
X_tr, y_tr = train.drop(columns=[TARGET]), train[TARGET]
X_te, y_te = test.drop(columns=[TARGET]), test[TARGET]

cat = ["ProductCategory", "ProductBrand"]
pre = ColumnTransformer([("oh", OneHotEncoder(handle_unknown="ignore"), cat)], remainder="passthrough")
model = Pipeline([("pre", pre), ("gb", GradientBoostingClassifier(random_state=42))]).fit(X_tr, y_tr)

proba = model.predict_proba(X_te)[:, 1]
pred = (proba >= 0.5).astype(int)
imp = permutation_importance(model, X_te, y_te, scoring="roc_auc", n_repeats=10, random_state=42)
imp_df = pd.Series(imp.importances_mean, index=X_te.columns).sort_values(ascending=False)

report = (
    f"ROC-AUC: {roc_auc_score(y_te, proba):.3f}\n"
    f"F1: {f1_score(y_te, pred):.3f}\n"
    f"Confusion matrix [[TN, FP], [FN, TP]]:\n{confusion_matrix(y_te, pred)}\n"
    f"Permutation importance (drop in AUC):\n{imp_df.round(4).to_string()}\n"
)
print(report)
Path("evidence").mkdir(exist_ok=True)
Path("evidence/phase4_sklearn_baseline.txt").write_text(report)
