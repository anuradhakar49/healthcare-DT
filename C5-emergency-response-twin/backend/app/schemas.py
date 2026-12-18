from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Rhythm = Literal["NSR", "STEMI", "VT", "VF", "AFIB", "BRADY"]
Phase = Literal[
    "collapse",
    "dispatch",
    "on_scene",
    "ecg_streaming",
    "twin_initialized",
    "predicting",
    "hospital_reacting",
    "en_route",
    "diverted",
    "arrival",
    "pci",
    "complete",
]


class ClientCommand(BaseModel):
    action: Literal["start", "pause", "resume", "reset", "set_speed", "scenario"] = "start"
    speed: float | None = None
    scenario_id: str | None = None


class Classification(BaseModel):
    rhythm: Rhythm
    confidence: float
    probs: dict[str, float]
    source: Literal["cnn", "rules", "hybrid"]


class Deterioration(BaseModel):
    p_stemi: float
    p_arrhythmia: float
    p_vf_15min: float
    p_worsening: float
    risk_score: float
    label: Literal["stable", "STEMI", "arrhythmic_emergency"]
    trajectory: list[float]
    minutes_ahead: list[int]


class PatientState(BaseModel):
    rhythm: Rhythm
    heart_rate: float
    spo2: float
    bp_sys: float
    bp_dia: float
    st_elevation_mm: float
    qrs_ms: float
    rr_irregularity: float
    consciousness: str
    risk_score: float
    classification: Classification
    deterioration: Deterioration


class HospitalState(BaseModel):
    id: str
    name: str
    lat: float
    lon: float
    distance_km: float
    drive_min: float
    pci_capable: bool
    icu_total: int
    icu_occupied: int
    icu_reserved: int
    cath_labs: int
    cath_busy: int
    cardiologists: int
    or_held: bool
    accepting: bool
    diversion_reason: str | None = None


class Allocation(BaseModel):
    hospital_id: str
    hospital_name: str
    bed_id: str | None
    cath_lab_id: str | None
    cardiologist: str | None
    or_held: bool
    diverted: bool
    diversion_from: str | None = None
    diversion_reason: str | None = None
    status: str


class AmbulanceState(BaseModel):
    lat: float
    lon: float
    heading_deg: float
    speed_kmh: float
    eta_min: float
    destination_id: str
    destination_name: str
    diverted: bool


class ImpactMetrics(BaseModel):
    door_to_balloon_standard_min: float
    door_to_balloon_twin_min: float
    fmc_to_balloon_standard_min: float
    fmc_to_balloon_twin_min: float
    minutes_saved: float
    reduction_pct: float
    bed_turnover_gain: float
    staff_task_load_index: float
    diversion_count: int


class Tick(BaseModel):
    type: Literal["tick"] = "tick"
    sim_time_s: float
    wall_dt_s: float
    phase: Phase
    speed: float
    running: bool
    scenario_id: str
    scenario_title: str
    narrative: str
    patient: PatientState
    ecg: list[float]
    ecg_fs: int
    ambulance: AmbulanceState
    hospitals: list[HospitalState]
    allocation: Allocation
    metrics: ImpactMetrics
    events: list[str] = Field(default_factory=list)
    extras: dict[str, Any] = Field(default_factory=dict)
