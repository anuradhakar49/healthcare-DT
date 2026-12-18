"""
Admission-surge anomaly detection.

Uses scikit-learn's IsolationForest — an unsupervised model well suited to
"is this unusual?" questions without needing labeled anomalies. It is
trained on the synthetic (hour_of_day, admission_rate) history so it learns
what a *normal* admission rate looks like for every hour of the day, then
flags live admission rates that fall outside that learned envelope
(e.g. an unexpected night-time surge, a mass-casualty-like spike).
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import IsolationForest

from app.ai.data_generator import generate_hourly_history
from app.config import ANOMALY_CONTAMINATION


class AdmissionAnomalyDetector:
    def __init__(self, department_id: str, capacity: int, seed: int = 11):
        self.department_id = department_id
        self.capacity = capacity
        self.model = IsolationForest(
            contamination=ANOMALY_CONTAMINATION,
            random_state=seed,
            n_estimators=150,
        )
        self._trained = False
        self._expected_by_hour: np.ndarray | None = None

    def train(self) -> None:
        seed = abs(hash(self.department_id)) % (2**31)
        history = generate_hourly_history(self.capacity, seed=seed)
        hour_of_day = history["hour_of_day"].astype(float)
        rate = history["admission_rate"].astype(float)

        X = np.column_stack([hour_of_day, rate])
        self.model.fit(X)

        # Expected admission rate per hour-of-day (mean of the synthetic
        # history) — used to produce a human-readable "observed vs expected"
        # figure alongside the raw anomaly score.
        self._expected_by_hour = np.array(
            [rate[hour_of_day == h].mean() if np.any(hour_of_day == h) else rate.mean() for h in range(24)]
        )
        self._trained = True

    def detect(self, hour_of_day: float, observed_rate_per_hour: float) -> dict:
        if not self._trained:
            self.train()

        X = np.array([[hour_of_day % 24, observed_rate_per_hour]])
        raw_score = float(self.model.decision_function(X)[0])  # >0 normal, <0 anomalous
        is_anomaly = bool(self.model.predict(X)[0] == -1)
        expected = float(self._expected_by_hour[int(hour_of_day) % 24])

        return {
            "is_anomaly": is_anomaly,
            "anomaly_score": round(raw_score, 3),
            "observed_admission_rate": round(observed_rate_per_hour, 2),
            "expected_admission_rate": round(expected, 2),
        }
