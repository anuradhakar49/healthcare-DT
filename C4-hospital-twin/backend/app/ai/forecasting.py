"""
ICU / department occupancy forecasting model.

Approach: a scikit-learn RandomForestRegressor trained on synthetic
historical data (see `data_generator.py`), using cyclical time features
(hour of day, day of week) plus autoregressive lag features (1h and 24h
ago). At inference time the model is fed the *live* recent history coming
from the digital twin simulation and rolls forward hour-by-hour to produce
a short-term forecast, so the prediction reacts to what is actually
happening in the simulated hospital right now, not just the historical
pattern it was trained on.

Uncertainty bounds come "for free" from the random forest: we use the
spread across individual trees' predictions as a lightweight approximate
confidence interval, which is standard practice for tree ensembles.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import RandomForestRegressor

from app.ai.data_generator import generate_hourly_history


def _features(hour_of_day: float, day_of_week: float, lag1: float, lag24: float) -> list[float]:
    return [
        math.sin(hour_of_day / 24.0 * 2 * math.pi),
        math.cos(hour_of_day / 24.0 * 2 * math.pi),
        math.sin(day_of_week / 7.0 * 2 * math.pi),
        math.cos(day_of_week / 7.0 * 2 * math.pi),
        lag1,
        lag24,
    ]


@dataclass
class ForecastStep:
    horizon_hours: float
    mean: float
    lower: float
    upper: float


class OccupancyForecaster:
    """One forecaster instance per department."""

    def __init__(self, department_id: str, capacity: int, n_estimators: int = 150, seed: int = 7):
        self.department_id = department_id
        self.capacity = capacity
        self.model = RandomForestRegressor(
            n_estimators=n_estimators,
            max_depth=8,
            random_state=seed,
            n_jobs=-1,
        )
        self._trained = False

    def train(self) -> None:
        seed = abs(hash(self.department_id)) % (2**31)
        history = generate_hourly_history(self.capacity, seed=seed)
        occupied = history["occupied_beds"]
        hour_of_day = history["hour_of_day"]
        day_of_week = history["day_of_week"]

        X, y = [], []
        for i in range(24, len(occupied)):
            lag1 = occupied[i - 1]
            lag24 = occupied[i - 24]
            X.append(_features(hour_of_day[i], day_of_week[i], lag1, lag24))
            y.append(occupied[i])

        self.model.fit(np.array(X), np.array(y))
        self._trained = True

    def forecast(
        self,
        current_sim_minutes: float,
        recent_hourly_series: list[float],
        horizon_hours: int = 12,
    ) -> list[ForecastStep]:
        if not self._trained:
            self.train()

        series = list(recent_hourly_series) if recent_hourly_series else [self.capacity * 0.5]
        if len(series) < 24:
            series = [series[0]] * (24 - len(series)) + series

        hour_of_day = (current_sim_minutes / 60.0) % 24.0
        day_of_week = (current_sim_minutes / (60.0 * 24.0)) % 7.0

        steps: list[ForecastStep] = []
        for h in range(1, horizon_hours + 1):
            hour_of_day = (hour_of_day + 1) % 24
            if hour_of_day == 0:
                day_of_week = (day_of_week + 1) % 7

            lag1 = series[-1]
            lag24 = series[-24]
            feat = np.array([_features(hour_of_day, day_of_week, lag1, lag24)])

            tree_preds = np.array([tree.predict(feat)[0] for tree in self.model.estimators_])
            mean = float(np.clip(tree_preds.mean(), 0, self.capacity))
            std = float(tree_preds.std())
            lower = float(np.clip(mean - 1.28 * std, 0, self.capacity))
            upper = float(np.clip(mean + 1.28 * std, 0, self.capacity))

            steps.append(ForecastStep(horizon_hours=h, mean=mean, lower=lower, upper=upper))
            series.append(mean)

        return steps
