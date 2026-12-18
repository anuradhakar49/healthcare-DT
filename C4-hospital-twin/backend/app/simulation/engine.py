"""
Core discrete-event simulation engine (the "digital twin" clock).

Runs `simpy` processes for patient arrivals and patient flow (admission ->
stay -> discharge) on a background thread so it never blocks FastAPI's
async event loop. Pacing (start/pause/reset/speed) is handled manually by
alternating `env.run(until=...)` with real-time sleeps, which is simpler
and easier to control than simpy's built-in RealtimeEnvironment.

Time convention: simulated time unit = minutes. `speed_factor` = simulated
minutes advanced per real second.
"""
from __future__ import annotations

import math
import random
import threading
import time
from datetime import datetime, timedelta

import simpy

from app.config import HOSPITAL_LAYOUT_PATH, WS_BROADCAST_INTERVAL_SECONDS
from app.simulation.hospital import Hospital
from app.simulation.patient import Patient
from app.simulation.state import StateStore

TICK_REAL_SECONDS = WS_BROADCAST_INTERVAL_SECONDS


def _time_of_day_multiplier(sim_time_minutes: float) -> float:
    """Mimic realistic daily seasonality: more arrivals in the afternoon/
    evening, fewer at night, following a smooth sinusoidal curve."""
    hour = (sim_time_minutes / 60.0) % 24.0
    # Peak around 18:00, trough around 04:00
    return 1.0 + 0.55 * math.sin((hour - 8.0) / 24.0 * 2 * math.pi)


class SimulationRunner:
    """Owns the simpy environment, the Hospital digital twin and the
    background thread that advances simulated time."""

    def __init__(self, state: StateStore):
        self.state = state
        self.speed_factor = 60.0  # 1 real second = 60 simulated minutes by default
        self._running = threading.Event()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._sim_start_wall_clock = datetime.now()
        self._build_world()

    # -- lifecycle ----------------------------------------------------
    def _build_world(self) -> None:
        self.hospital = Hospital(HOSPITAL_LAYOUT_PATH)
        self.env = simpy.Environment()
        self.hospital.attach_env(self.env)
        self.env.process(self._patient_generator())

    def start(self) -> None:
        self._running.set()
        if self._thread is None or not self._thread.is_alive():
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()

    def pause(self) -> None:
        self._running.clear()

    def set_speed(self, factor: float) -> None:
        with self._lock:
            self.speed_factor = max(1.0, min(600.0, factor))

    def reset(self) -> None:
        self.pause()
        time.sleep(0.05)
        self.state.reset()
        self._build_world()
        self._sim_start_wall_clock = datetime.now()

    def shutdown(self) -> None:
        self._stop.set()
        self._running.clear()

    @property
    def is_running(self) -> bool:
        return self._running.is_set()

    # -- background loop -----------------------------------------------
    def _loop(self) -> None:
        while not self._stop.is_set():
            loop_start = time.time()
            if self._running.is_set():
                with self._lock:
                    step_minutes = self.speed_factor * TICK_REAL_SECONDS
                target = self.env.now + step_minutes
                try:
                    self.env.run(until=target)
                except Exception:
                    # A misbehaving process should never kill the twin;
                    # log-free swallow keeps the dashboard alive.
                    pass
                self._publish_snapshot()
            elapsed = time.time() - loop_start
            time.sleep(max(0.0, TICK_REAL_SECONDS - elapsed))

    # -- simpy processes -------------------------------------------------
    def _patient_generator(self):
        defaults = self.hospital.defaults
        mean_interarrival = float(defaults.get("mean_interarrival_minutes", 18))
        severity_dist = defaults.get(
            "severity_distribution",
            {"1_low": 0.3, "2_moderate": 0.3, "3_elevated": 0.2, "4_severe": 0.13, "5_critical": 0.07},
        )
        while True:
            multiplier = _time_of_day_multiplier(self.env.now)
            mean_wait = max(2.0, mean_interarrival / multiplier)
            interarrival = random.expovariate(1.0 / mean_wait)
            yield self.env.timeout(interarrival)

            severity = Patient.draw_severity(severity_dist)
            patient = Patient(severity=severity, arrival_time=self.env.now)
            self.env.process(self._admit_patient(patient))

    def _admit_patient(self, patient: Patient):
        dept = self.hospital.departments.get(patient.department)
        if dept is None:
            return

        if dept.beds_available == 0:
            self.state.diverted_total += 1
            self.state.log_event(
                {
                    "sim_time_minutes": round(self.env.now, 1),
                    "type": "diversion",
                    "department": dept.id,
                    "patient_id": patient.patient_id,
                    "severity": patient.severity,
                    "message": (
                        f"{dept.name} at full capacity — {patient.patient_id} "
                        f"(severity {patient.severity}) queued, overflow protocol triggered"
                    ),
                }
            )

        request_time = self.env.now
        with dept.bed_resource.request() as req:
            yield req
            wait_minutes = self.env.now - request_time
            self.state.wait_times_minutes.append(wait_minutes)

            patient.admitted_time = self.env.now
            dept.occupants[patient.patient_id] = patient
            self.state.record_admission(dept.id, self.env.now)
            self.state.log_event(
                {
                    "sim_time_minutes": round(self.env.now, 1),
                    "type": "admission",
                    "department": dept.id,
                    "patient_id": patient.patient_id,
                    "severity": patient.severity,
                    "message": f"{patient.patient_id} admitted to {dept.name} (severity {patient.severity})",
                }
            )

            yield self.env.timeout(patient.length_of_stay_minutes)

            patient.discharge_time = self.env.now
            dept.occupants.pop(patient.patient_id, None)
            self.state.discharges_total += 1
            self.state.los_values_hours.append(patient.length_of_stay_minutes / 60.0)
            self.state.log_event(
                {
                    "sim_time_minutes": round(self.env.now, 1),
                    "type": "discharge",
                    "department": dept.id,
                    "patient_id": patient.patient_id,
                    "severity": patient.severity,
                    "message": f"{patient.patient_id} discharged from {dept.name}",
                }
            )

    # -- snapshot building -------------------------------------------------
    def _publish_snapshot(self) -> None:
        departments = []
        for dept in self.hospital.departments.values():
            self.state.record_occupancy(dept.id, self.env.now, dept.beds_occupied, dept.beds_total)
            departments.append(
                {
                    "id": dept.id,
                    "name": dept.name,
                    "color": dept.color,
                    "floor": dept.floor,
                    "beds_total": dept.beds_total,
                    "beds_occupied": dept.beds_occupied,
                    "beds_available": dept.beds_available,
                    "utilization_pct": dept.utilization_pct,
                    "staff_doctors": dept.doctors,
                    "staff_nurses": dept.nurses,
                    "critical_patients": dept.critical_patients,
                }
            )

        total_beds = self.hospital.total_beds
        total_occupied = self.hospital.total_occupied
        avg_los = (
            sum(self.state.los_values_hours) / len(self.state.los_values_hours)
            if self.state.los_values_hours
            else 0.0
        )
        avg_wait = (
            sum(self.state.wait_times_minutes) / len(self.state.wait_times_minutes)
            if self.state.wait_times_minutes
            else 0.0
        )
        wall_clock = self._sim_start_wall_clock + timedelta(minutes=self.env.now)

        snapshot = {
            "kpis": {
                "sim_time_minutes": round(self.env.now, 1),
                "wall_clock": wall_clock.isoformat(timespec="minutes"),
                "total_beds": total_beds,
                "total_occupied": total_occupied,
                "global_utilization_pct": round(100.0 * total_occupied / total_beds, 1) if total_beds else 0.0,
                "patients_in_system": total_occupied,
                "admissions_total": self.state.admissions_total,
                "discharges_total": self.state.discharges_total,
                "diverted_total": self.state.diverted_total,
                "avg_length_of_stay_hours": round(avg_los, 1),
                "avg_wait_time_minutes": round(avg_wait, 1),
            },
            "departments": departments,
            "recent_events": list(self.state.event_log)[:15],
            "running": self.is_running,
            "speed_factor": self.speed_factor,
        }
        self.state.set_snapshot(snapshot)
