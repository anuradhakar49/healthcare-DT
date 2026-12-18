"""
Wires the AI models (forecaster + anomaly detector, one of each per
department) to the live simulation state, and exposes simple functions the
API routes can call directly.

Models are trained once at application startup on synthetic historical
data (see `data_generator.py`) — training takes well under a second per
department so there is no need to ship a pre-trained model file in the
repo, which keeps the project easy to clone-and-run for every teammate.
"""
from __future__ import annotations

from app.ai.anomaly_detection import AdmissionAnomalyDetector
from app.ai.forecasting import ForecastStep, OccupancyForecaster
from app.ai.recommender import build_recommendations
from app.config import FORECAST_HORIZON_HOURS_DEFAULT
from app.simulation.hospital import Hospital
from app.simulation.state import StateStore


class AIManager:
    def __init__(self) -> None:
        self.forecasters: dict[str, OccupancyForecaster] = {}
        self.detectors: dict[str, AdmissionAnomalyDetector] = {}
        self._ready = False

    def train_all(self, hospital: Hospital) -> None:
        for dept in hospital.departments.values():
            forecaster = OccupancyForecaster(dept.id, dept.beds_total)
            forecaster.train()
            self.forecasters[dept.id] = forecaster

            detector = AdmissionAnomalyDetector(dept.id, dept.beds_total)
            detector.train()
            self.detectors[dept.id] = detector
        self._ready = True

    @property
    def ready(self) -> bool:
        return self._ready

    # -- helpers -----------------------------------------------------------
    @staticmethod
    def _resample_hourly(samples, current_sim_minutes: float, hours_back: int = 48) -> list[float]:
        if not samples:
            return []
        buckets: dict[int, float] = {}
        for s in samples:
            buckets[int(s.sim_time_minutes // 60)] = s.occupied

        current_hour = int(current_sim_minutes // 60)
        start_hour = current_hour - hours_back + 1
        series: list[float] = []
        last_known = None
        for h in range(start_hour, current_hour + 1):
            if h in buckets:
                last_known = buckets[h]
            if last_known is not None:
                series.append(last_known)
        return series

    def forecast(self, department_id: str, state: StateStore, current_sim_minutes: float, horizon_hours: int | None = None) -> list[ForecastStep]:
        forecaster = self.forecasters.get(department_id)
        if forecaster is None:
            return []
        samples = state.get_history(department_id)
        series = self._resample_hourly(samples, current_sim_minutes)
        return forecaster.forecast(current_sim_minutes, series, horizon_hours or FORECAST_HORIZON_HOURS_DEFAULT)

    def anomaly(self, department_id: str, state: StateStore, current_sim_minutes: float) -> dict:
        detector = self.detectors.get(department_id)
        if detector is None:
            return {
                "is_anomaly": False,
                "anomaly_score": 0.0,
                "observed_admission_rate": 0.0,
                "expected_admission_rate": 0.0,
            }
        timestamps = state.admission_timestamps.get(department_id, [])
        window_start = current_sim_minutes - 60.0
        observed_rate = sum(1 for t in timestamps if t >= window_start)
        hour_of_day = (current_sim_minutes / 60.0) % 24.0
        return detector.detect(hour_of_day, observed_rate)

    def all_forecasts(self, hospital: Hospital, state: StateStore, current_sim_minutes: float, horizon_hours: int | None = None) -> dict[str, list[ForecastStep]]:
        return {
            dept_id: self.forecast(dept_id, state, current_sim_minutes, horizon_hours)
            for dept_id in hospital.departments.keys()
        }

    def all_anomalies(self, hospital: Hospital, state: StateStore, current_sim_minutes: float) -> dict[str, dict]:
        return {
            dept_id: self.anomaly(dept_id, state, current_sim_minutes)
            for dept_id in hospital.departments.keys()
        }

    def recommendations(self, departments_snapshot: list[dict], forecasts: dict, anomalies: dict):
        return build_recommendations(departments_snapshot, forecasts, anomalies)


ai_manager = AIManager()
