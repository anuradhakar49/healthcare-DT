"""
Patient entity used by the discrete-event simulation.

Each simulated patient carries a severity score (1-5, ESI-like triage scale)
which drives both routing (which department they are sent to) and their
length of stay distribution. This keeps the simulation simple while still
producing realistic-looking occupancy dynamics for the dashboard and the
AI models downstream.
"""
from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field

_id_counter = itertools.count(1)

# severity -> (target department, mean length-of-stay in hours, std-dev)
SEVERITY_PROFILE = {
    1: {"department": "GEN", "los_mean_h": 18, "los_std_h": 6, "label": "Low"},
    2: {"department": "GEN", "los_mean_h": 30, "los_std_h": 10, "label": "Moderate"},
    3: {"department": "ER", "los_mean_h": 6, "los_std_h": 3, "label": "Elevated"},
    4: {"department": "SURG", "los_mean_h": 48, "los_std_h": 18, "label": "Severe"},
    5: {"department": "ICU", "los_mean_h": 72, "los_std_h": 30, "label": "Critical"},
}


@dataclass
class Patient:
    severity: int
    patient_id: str = field(default_factory=lambda: f"P{next(_id_counter):05d}")
    arrival_time: float = 0.0
    department: str = ""
    length_of_stay_minutes: float = 0.0
    admitted_time: float | None = None
    discharge_time: float | None = None

    def __post_init__(self) -> None:
        profile = SEVERITY_PROFILE[self.severity]
        self.department = profile["department"]
        mean_min = profile["los_mean_h"] * 60
        std_min = profile["los_std_h"] * 60
        # log-normal-ish draw, clipped to stay positive and reasonable
        draw = random.gauss(mean_min, std_min)
        self.length_of_stay_minutes = max(15.0, draw)

    @property
    def severity_label(self) -> str:
        return SEVERITY_PROFILE[self.severity]["label"]

    @staticmethod
    def draw_severity(distribution: dict[str, float]) -> int:
        """Draw a severity level (1-5) from the configured probability distribution."""
        weights = list(distribution.values())
        levels = [1, 2, 3, 4, 5]
        return random.choices(levels, weights=weights, k=1)[0]
