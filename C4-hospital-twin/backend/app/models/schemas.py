"""
Pydantic models shared between the simulation/AI layers and the API layer.

Keeping them in one module means the frontend team (and anyone reading the
OpenAPI docs at /docs) has a single source of truth for the JSON shapes
returned by the API and pushed over the WebSocket.
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class DepartmentState(BaseModel):
    id: str
    name: str
    color: str
    floor: int
    beds_total: int
    beds_occupied: int
    beds_available: int
    utilization_pct: float
    staff_doctors: int
    staff_nurses: int
    critical_patients: int


class KPISnapshot(BaseModel):
    sim_time_minutes: float
    wall_clock: str
    total_beds: int
    total_occupied: int
    global_utilization_pct: float
    patients_in_system: int
    admissions_total: int
    discharges_total: int
    diverted_total: int
    avg_length_of_stay_hours: float
    avg_wait_time_minutes: float


class SimulationEvent(BaseModel):
    sim_time_minutes: float
    type: Literal["admission", "discharge", "transfer", "diversion"]
    department: str
    patient_id: str
    severity: int
    message: str


class StateSnapshot(BaseModel):
    kpis: KPISnapshot
    departments: list[DepartmentState]
    recent_events: list[SimulationEvent]
    running: bool
    speed_factor: float


class ControlAction(BaseModel):
    action: Literal["start", "pause", "reset", "set_speed"]
    speed_factor: Optional[float] = Field(default=None, gt=0, le=600)


class ForecastPoint(BaseModel):
    horizon_minutes: float
    timestamp_label: str
    predicted_occupied_beds: float
    predicted_utilization_pct: float
    lower_bound: float
    upper_bound: float


class ForecastResponse(BaseModel):
    department: str
    generated_at_sim_minutes: float
    model: str
    points: list[ForecastPoint]


class AnomalyFlag(BaseModel):
    department: str
    is_anomaly: bool
    anomaly_score: float
    observed_admission_rate: float
    expected_admission_rate: float
    message: str


class Recommendation(BaseModel):
    id: str
    severity: Literal["info", "warning", "critical"]
    department: str
    title: str
    detail: str
    suggested_action: str


class RecommendationResponse(BaseModel):
    generated_at_sim_minutes: float
    recommendations: list[Recommendation]
    staff_reallocation: dict
