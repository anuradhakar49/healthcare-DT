"""
Rhythm classifier -- Normal Sinus Rhythm vs AFib/AFL, from RR-interval
derived features computed over 20s windows.

Train/test split is done at the PATIENT level, not the window level: windows
from the same patient are highly correlated (same physiology, same signal
quality), so a window-level random split would leak information and
overstate accuracy. Splitting by patient gives an honest estimate of how the
model performs on a genuinely new patient.
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
import joblib

FEATURES = ["mean_hr", "hr_std", "min_hr", "max_hr", "rr_mean", "rr_std", "rr_cv_pct", "n_beats"]

data = pd.read_csv("/home/claude/ml/rhythm_features.csv")

# Patient-level split
patients = data["case_id"].unique()
train_patients, test_patients = train_test_split(patients, test_size=0.25, random_state=42)

train_df = data[data["case_id"].isin(train_patients)]
test_df = data[data["case_id"].isin(test_patients)]

print(f"Train: {len(train_df)} windows from {len(train_patients)} patients")
print(f"Test:  {len(test_df)} windows from {len(test_patients)} patients")

X_train, y_train = train_df[FEATURES], train_df["label"]
X_test, y_test = test_df[FEATURES], test_df["label"]

clf = GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.1, random_state=42)
clf.fit(X_train, y_train)

y_pred = clf.predict(X_test)
y_proba = clf.predict_proba(X_test)[:, 1]

print("\n--- Held-out patient performance ---")
print(classification_report(y_test, y_pred, target_names=["Normal", "AFib/AFL"]))
print("ROC-AUC:", round(roc_auc_score(y_test, y_proba), 4))
print("Confusion matrix (rows=true, cols=pred):")
print(confusion_matrix(y_test, y_pred))

print("\n--- Feature importances ---")
for feat, imp in sorted(zip(FEATURES, clf.feature_importances_), key=lambda x: -x[1]):
    print(f"  {feat:12s}: {imp:.3f}")

joblib.dump({"model": clf, "features": FEATURES}, "/home/claude/ml/rhythm_classifier.joblib")
print("\nSaved model to rhythm_classifier.joblib")
