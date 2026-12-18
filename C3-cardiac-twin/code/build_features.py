"""
Feature extraction for the rhythm classifier -- Layer 3 (digital twin core)
risk/diagnostic component.

Builds a windowed, patient-level dataset: for every patient whose case-level
rhythm is either Normal Sinus Rhythm or AFib/AFL, slides a window across the
REAL beat timestamps in that patient's annotation file and computes
RR-interval-derived features (the same kind of features -- HR, RR-CV -- used
throughout this project's scenario engine), with the ground-truth label
taken from the actual per-beat rhythm_label column (not assumed from the
case-level summary).
"""

import pandas as pd
import numpy as np
import glob
import os

DATA_DIR = "/mnt/project"
WINDOW_SEC = 20
STEP_SEC = 10
MIN_BEATS_PER_WINDOW = 5


def extract_windows_for_case(case_id):
    path = os.path.join(DATA_DIR, f"Annotation_file_{case_id}.csv")
    df = pd.read_csv(path)
    df = df[df["bad_signal_quality"] == False].reset_index(drop=True)
    if len(df) < MIN_BEATS_PER_WINDOW * 2:
        return []

    t = df["time_second"].values
    rhythm = df["rhythm_label"].astype(str).values
    t0, t_end = t.min(), t.max()

    rows = []
    win_start = t0
    while win_start + WINDOW_SEC <= t_end:
        mask = (t >= win_start) & (t < win_start + WINDOW_SEC)
        if mask.sum() >= MIN_BEATS_PER_WINDOW:
            t_win = t[mask]
            rr = np.diff(t_win)
            rr = rr[rr > 0]  # guard against duplicate/non-increasing timestamps in a few files
            if len(rr) >= MIN_BEATS_PER_WINDOW - 1 and rr.mean() > 0:
                hr = 60 / rr
                # majority rhythm label within this window
                labels, counts = np.unique(rhythm[mask], return_counts=True)
                majority_label = labels[np.argmax(counts)]
                if majority_label in ("N", "AFIB/AFL"):
                    rows.append(dict(
                        case_id=case_id,
                        mean_hr=hr.mean(),
                        hr_std=hr.std(),
                        min_hr=hr.min(),
                        max_hr=hr.max(),
                        rr_mean=rr.mean(),
                        rr_std=rr.std(),
                        rr_cv_pct=rr.std() / rr.mean() * 100,
                        n_beats=mask.sum(),
                        label=1 if majority_label == "AFIB/AFL" else 0,
                    ))
        win_start += STEP_SEC
    return rows


if __name__ == "__main__":
    meta = pd.read_csv(os.path.join(DATA_DIR, "metadata.csv"))
    top_rhythm = meta["rhythm_classes"].apply(lambda x: str(x).split(",")[0].strip())
    candidates = meta[top_rhythm.isin(["N", "AFIB/AFL"])]["case_id"].tolist()
    print(f"Extracting windows from {len(candidates)} candidate patients...")

    all_rows = []
    for cid in candidates:
        all_rows.extend(extract_windows_for_case(cid))

    data = pd.DataFrame(all_rows)
    print(f"Total windows: {len(data)}")
    print(f"Label distribution:\n{data['label'].value_counts()}")
    print(f"Patients represented: {data['case_id'].nunique()}")

    data.to_csv("/home/claude/ml/rhythm_features.csv", index=False)
    print("Saved to rhythm_features.csv")
