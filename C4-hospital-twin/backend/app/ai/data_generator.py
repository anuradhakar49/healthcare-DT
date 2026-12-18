"""
Synthetic historical data generator.

A real deployment would train these models on the hospital's EHR / bed
management system exports. For this course project we synthesize a
plausible multi-week history (daily + weekly seasonality, gaussian noise,
capacity clipping) so the AI models have something realistic to learn from
the moment the app starts — no external dataset required, which keeps the
project fully self-contained and reproducible for every teammate.
"""
from __future__ import annotations

import math

import numpy as np

from app.config import SYNTHETIC_HISTORY_DAYS


def _daily_weekly_pattern(hour_of_day: np.ndarray, day_of_week: np.ndarray) -> np.ndarray:
    """Base admission-rate pattern: busier evenings, busier weekdays."""
    daily = 1.0 + 0.5 * np.sin((hour_of_day - 8.0) / 24.0 * 2 * math.pi)
    weekly = 1.0 + 0.15 * np.sin((day_of_week - 1.0) / 7.0 * 2 * math.pi)
    return daily * weekly


def generate_hourly_history(capacity: int, base_load_ratio: float = 0.55, seed: int = 42) -> dict:
    """Generate an hourly synthetic history for one department.

    Returns a dict of numpy arrays: hour_of_day, day_of_week, t_index,
    occupied_beds, admission_rate (all length = SYNTHETIC_HISTORY_DAYS*24).
    """
    rng = np.random.default_rng(seed)
    n_hours = SYNTHETIC_HISTORY_DAYS * 24
    t_index = np.arange(n_hours)
    hour_of_day = t_index % 24
    day_of_week = (t_index // 24) % 7

    pattern = _daily_weekly_pattern(hour_of_day, day_of_week)
    mean_admission_rate = base_load_ratio * capacity / 24.0 * pattern
    admission_rate = np.clip(rng.normal(mean_admission_rate, 0.35), 0, None)

    # Simulate occupancy as a smoothed, capacity-clipped random walk driven
    # by the admission pattern (rough proxy for an M/M/c-like queue).
    occupied = np.zeros(n_hours)
    level = base_load_ratio * capacity
    for i in range(n_hours):
        drive = (mean_admission_rate[i] - base_load_ratio * capacity / 24.0) * 6.0
        level = level + drive + rng.normal(0, capacity * 0.03)
        level = float(np.clip(level, 0, capacity))
        occupied[i] = level

    return {
        "t_index": t_index,
        "hour_of_day": hour_of_day,
        "day_of_week": day_of_week,
        "occupied_beds": occupied,
        "admission_rate": admission_rate,
    }
