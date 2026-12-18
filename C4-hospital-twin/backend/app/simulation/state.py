"""
Thread-safe state store shared between the simulation thread and the
FastAPI async event loop.

Design: only the simulation background thread ever mutates `Hospital` /
`Department` objects. Once per tick it builds a plain-dict *snapshot* and
publishes it here behind a lock. The API layer (sync REST handlers and the
async WebSocket broadcaster) only ever reads `get_snapshot()`, so there is
no risk of reading a half-mutated object from another thread.
"""
from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass, field

from app.config import EVENT_LOG_MAXLEN, OCCUPANCY_HISTORY_MAXLEN


@dataclass
class OccupancySample:
    sim_time_minutes: float
    department: str
    occupied: int
    total: int


class StateStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._snapshot: dict | None = None

        # Time series kept for charts + AI models (append-only, bounded)
        self.occupancy_history: dict[str, deque] = {}
        self.event_log: deque = deque(maxlen=EVENT_LOG_MAXLEN)
        self.admission_timestamps: dict[str, deque] = {}

        # Running KPI counters (mutated only by the sim thread)
        self.admissions_total = 0
        self.discharges_total = 0
        self.diverted_total = 0
        self.wait_times_minutes: deque = deque(maxlen=1000)
        self.los_values_hours: deque = deque(maxlen=1000)

    # -- snapshot (thread-safe read/write) --------------------------------
    def set_snapshot(self, snapshot: dict) -> None:
        with self._lock:
            self._snapshot = snapshot

    def get_snapshot(self) -> dict | None:
        with self._lock:
            return self._snapshot

    # -- history helpers (only ever called from the sim thread) -----------
    def record_occupancy(self, department: str, sim_time_minutes: float, occupied: int, total: int) -> None:
        buf = self.occupancy_history.setdefault(department, deque(maxlen=OCCUPANCY_HISTORY_MAXLEN))
        buf.append(OccupancySample(sim_time_minutes, department, occupied, total))

    def record_admission(self, department: str, sim_time_minutes: float) -> None:
        buf = self.admission_timestamps.setdefault(department, deque(maxlen=2000))
        buf.append(sim_time_minutes)
        self.admissions_total += 1

    def log_event(self, event: dict) -> None:
        self.event_log.appendleft(event)

    def get_history(self, department: str) -> list[OccupancySample]:
        return list(self.occupancy_history.get(department, []))

    def reset(self) -> None:
        with self._lock:
            self._snapshot = None
        self.occupancy_history.clear()
        self.event_log.clear()
        self.admission_timestamps.clear()
        self.admissions_total = 0
        self.discharges_total = 0
        self.diverted_total = 0
        self.wait_times_minutes.clear()
        self.los_values_hours.clear()
