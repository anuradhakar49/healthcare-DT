"""
Unit tests for the core simulation + AI logic.

These run the *underlying* simpy environment directly (not through the
background real-time thread) so they execute fast and deterministically —
useful both for local development and for the GitHub Actions CI workflow.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import simpy

from app.ai.anomaly_detection import AdmissionAnomalyDetector
from app.ai.recommender import _optimize_staff_allocation, build_recommendations
from app.config import HOSPITAL_LAYOUT_PATH
from app.simulation.hospital import Hospital
from app.simulation.patient import Patient
from app.simulation.state import StateStore


def make_hospital():
    hospital = Hospital(HOSPITAL_LAYOUT_PATH)
    env = simpy.Environment()
    hospital.attach_env(env)
    return hospital, env


def test_hospital_loads_all_departments():
    hospital, _ = make_hospital()
    assert "ICU" in hospital.departments
    assert "ER" in hospital.departments
    assert "GEN" in hospital.departments
    assert "SURG" in hospital.departments
    assert hospital.total_beds == sum(d.beds_total for d in hospital.departments.values())


def test_patient_severity_routes_to_expected_department():
    p1 = Patient(severity=5, arrival_time=0)
    assert p1.department == "ICU"
    p2 = Patient(severity=1, arrival_time=0)
    assert p2.department == "GEN"


def test_bed_occupancy_increases_and_decreases_with_flow():
    hospital, env = make_hospital()
    state = StateStore()
    dept = hospital.departments["ICU"]

    def admit_and_discharge():
        patient = Patient(severity=5, arrival_time=env.now)
        with dept.bed_resource.request() as req:
            yield req
            dept.occupants[patient.patient_id] = patient
            state.record_admission(dept.id, env.now)
            assert dept.beds_occupied == 1
            yield env.timeout(30)
            dept.occupants.pop(patient.patient_id)

    env.process(admit_and_discharge())
    env.run(until=60)
    assert dept.beds_occupied == 0
    assert state.admissions_total == 1


def test_department_cannot_exceed_bed_capacity():
    hospital, env = make_hospital()
    dept = hospital.departments["ICU"]
    admitted_concurrently = []

    def occupy_bed(hold_time):
        with dept.bed_resource.request() as req:
            yield req
            admitted_concurrently.append(env.now)
            yield env.timeout(hold_time)

    # Request more patients than there are beds, all at once.
    for _ in range(dept.beds_total + 5):
        env.process(occupy_bed(1000))

    env.run(until=1)
    # simpy.Resource guarantees no more concurrent holders than capacity
    assert dept.bed_resource.count <= dept.beds_total


def test_anomaly_detector_trains_and_returns_expected_shape():
    detector = AdmissionAnomalyDetector("ICU", capacity=16)
    detector.train()
    result = detector.detect(hour_of_day=14, observed_rate_per_hour=1.0)
    assert "is_anomaly" in result
    assert "anomaly_score" in result


def test_staff_allocation_no_op_when_balanced():
    departments = [
        {"id": "A", "floor": 0, "utilization_pct": 60, "staff_nurses": 10},
        {"id": "B", "floor": 0, "utilization_pct": 65, "staff_nurses": 10},
    ]
    plan = _optimize_staff_allocation(departments)
    assert plan["transfers"] == []


def test_staff_allocation_moves_nurses_when_imbalanced():
    departments = [
        {"id": "LOW", "name": "Low load", "floor": 0, "utilization_pct": 30, "staff_nurses": 20, "beds_total": 10, "beds_occupied": 3},
        {"id": "HIGH", "name": "High load", "floor": 1, "utilization_pct": 95, "staff_nurses": 10, "beds_total": 10, "beds_occupied": 9},
    ]
    plan = _optimize_staff_allocation(departments)
    assert len(plan["transfers"]) >= 1
    assert plan["transfers"][0]["to"] == "HIGH"


def test_build_recommendations_flags_critical_department():
    departments = [
        {"id": "ICU", "name": "ICU", "utilization_pct": 95, "beds_available": 1, "beds_total": 16, "critical_patients": 5},
    ]
    recos, _ = build_recommendations(departments, forecasts={}, anomalies={})
    assert any(r["severity"] == "critical" for r in recos)
