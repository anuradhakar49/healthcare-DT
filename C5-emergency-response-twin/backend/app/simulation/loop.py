"""Module E — integration loop tying ambulance twin to hospital twin."""

from __future__ import annotations

import numpy as np

from ..config import settings
from ..data.synthetic_ecg import generate_ecg
from ..modules.ecg_intelligence import ECGIntelligence
from ..modules.hospital_sim import HospitalNetwork
from ..modules.twin_engine import DigitalTwinEngine
from ..schemas import AmbulanceState, Classification, ImpactMetrics, Tick
from .timeline import BEATS, Timeline, lerp

SCENARIOS = {
    "stemi": {"id": "stemi", "title": "Evolving anterior STEMI", "kind": "stemi"},
    "vf_arrest": {"id": "vf_arrest", "title": "Witnessed VF arrest", "kind": "vf_arrest"},
    "unstable_afib": {
        "id": "unstable_afib",
        "title": "Unstable atrial fibrillation",
        "kind": "unstable_afib",
    },
}

SCENE_LAT, SCENE_LON = 40.7282, -73.9942


class TwinLoop:
    """Single source of truth for one live demo session."""

    def __init__(self, scenario_id: str = "stemi"):
        self.ecg = ECGIntelligence()
        self.twin = DigitalTwinEngine()
        self.hospitals = HospitalNetwork(origin_lat=SCENE_LAT, origin_lon=SCENE_LON)
        self.timeline = Timeline()
        self.scenario_id = scenario_id
        self.log: list[str] = []
        self._arrival_handled = False
        self._ecg_bucket = -1
        self._waveform = np.zeros(settings.window_samples, dtype=np.float32)
        self._cached_cls: Classification | None = None
        self._cached_feats: dict[str, float] = {}
        self.reset(scenario_id)

    def reset(self, scenario_id: str = "stemi") -> None:
        if scenario_id not in SCENARIOS:
            scenario_id = "stemi"
        speed = self.timeline.speed or settings.default_speed
        self.scenario_id = scenario_id
        self.twin = DigitalTwinEngine()
        self.twin.reset_scenario(SCENARIOS[scenario_id]["kind"])
        self.hospitals = HospitalNetwork(origin_lat=SCENE_LAT, origin_lon=SCENE_LON)
        self.timeline.reset(speed=speed)
        self.log = ["Session reset. Waiting for START."]
        self._arrival_handled = False
        self._ecg_bucket = -1
        self._waveform = np.zeros(settings.window_samples, dtype=np.float32)
        self._cached_cls = None
        self._cached_feats = {}

    def command(self, action: str, speed: float | None = None, scenario_id: str | None = None) -> None:
        if action == "scenario" and scenario_id:
            self.reset(scenario_id)
            self.timeline.running = True
            self.log.append(f"Scenario {scenario_id} started.")
        elif action == "start":
            if self.timeline.phase == "complete":
                self.reset(self.scenario_id)
            self.timeline.running = True
            self.log.append("Simulation running.")
        elif action == "pause":
            self.timeline.running = False
        elif action == "resume":
            self.timeline.running = True
        elif action == "reset":
            self.reset(self.scenario_id)
        elif action == "set_speed" and speed is not None:
            self.timeline.speed = float(speed)

    def _ambulance_pose(self) -> tuple[float, float, float, str]:
        dest = self.hospitals.facility(self.hospitals.destination_id)
        t = self.timeline.sim_time_s
        if t < 780:
            return SCENE_LAT, SCENE_LON, 0.0, dest.id
        u = min(1.0, (t - 780) / (1680 - 780))
        lat = lerp(SCENE_LAT, dest.lat, u)
        lon = lerp(SCENE_LON, dest.lon, u)
        heading = np.degrees(np.arctan2(dest.lon - SCENE_LON, dest.lat - SCENE_LAT))
        return lat, lon, float(heading), dest.id

    def _metrics(self) -> ImpactMetrics:
        d2b_std = self.hospitals.door_to_balloon(standard=True)
        d2b_twin = self.hospitals.door_to_balloon(standard=False)
        transport = 15.0
        fmc_std = 6 + transport + d2b_std
        fmc_twin = 6 + transport + d2b_twin
        saved = fmc_std - fmc_twin
        return ImpactMetrics(
            door_to_balloon_standard_min=round(d2b_std, 1),
            door_to_balloon_twin_min=round(d2b_twin, 1),
            fmc_to_balloon_standard_min=round(fmc_std, 1),
            fmc_to_balloon_twin_min=round(fmc_twin, 1),
            minutes_saved=round(saved, 1),
            reduction_pct=round(100 * saved / fmc_std, 1),
            bed_turnover_gain=0.18 if self.hospitals._reserved else 0.0,
            staff_task_load_index=0.62 if self.hospitals._reserved else 1.0,
            diversion_count=1 if self.hospitals.diverted else 0,
        )

    def tick(self, wall_dt: float) -> Tick:
        self.log.extend(self.timeline.advance(wall_dt))
        phase = self.timeline.phase
        if phase not in ("collapse", "dispatch") and self.timeline.running:
            self.twin.step(wall_dt * self.timeline.speed, phase)

        s = self.twin.state
        streaming = self.timeline.sim_time_s >= 420
        bucket = int(self.timeline.sim_time_s)
        if streaming and bucket != self._ecg_bucket:
            waveform, _ = generate_ecg(
                s.true_rhythm,
                duration=settings.window_seconds,
                fs=settings.sample_rate,
                seed=bucket + 11,
                st_mm=s.st_mm if s.true_rhythm == "STEMI" else None,
                heart_rate=s.hr if s.hr > 20 else None,
            )
            cls, feats = self.ecg.analyze(waveform)
            self._ecg_bucket = bucket
            self._waveform = waveform
            self._cached_cls = cls
            self._cached_feats = feats
        elif streaming and self._cached_cls is not None:
            waveform, cls, feats = self._waveform, self._cached_cls, self._cached_feats
        else:
            waveform = np.zeros(settings.window_samples, dtype=np.float32)
            cls = Classification(
                rhythm="NSR",
                confidence=0.0,
                probs={k: 0.0 for k in ("NSR", "STEMI", "VT", "VF", "AFIB", "BRADY")},
                source="rules",
            )
            feats = {
                "heart_rate": s.hr,
                "rr_irregularity": s.irregular,
                "qrs_ms": s.qrs_ms,
                "st_elevation_mm": s.st_mm,
            }

        if phase in ("pci", "complete") and s.true_rhythm == "STEMI":
            cls = Classification(
                rhythm="NSR",
                confidence=0.9,
                probs={k: (0.9 if k == "NSR" else 0.02) for k in ("NSR", "STEMI", "VT", "VF", "AFIB", "BRADY")},
                source=cls.source,
            )
        det = self.twin.predict(cls, feats)
        patient = self.twin.snapshot(cls, feats, det)
        amb_lat, amb_lon, heading, _dest_id = self._ambulance_pose()

        if self.timeline.sim_time_s >= 540:
            alloc = self.hospitals.react(det.label, det.risk_score, amb_lat, amb_lon)
            if self.hospitals.diverted and self.timeline.phase == "en_route":
                self.timeline.phase = "diverted"
        else:
            alloc = self.hospitals.react("stable", 0.1, amb_lat, amb_lon)

        if self.timeline.sim_time_s >= 1680 and not self._arrival_handled:
            self.hospitals.on_arrival()
            self._arrival_handled = True

        dest = self.hospitals.facility(self.hospitals.destination_id)
        eta = self.hospitals.drive_min(amb_lat, amb_lon, dest)
        if self.timeline.sim_time_s >= 1680:
            eta = 0.0

        for e in self.hospitals.events:
            if e not in self.log:
                self.log.append(e)

        return Tick(
            sim_time_s=round(self.timeline.sim_time_s, 2),
            wall_dt_s=wall_dt,
            phase=self.timeline.phase,
            speed=self.timeline.speed,
            running=self.timeline.running,
            scenario_id=self.scenario_id,
            scenario_title=SCENARIOS[self.scenario_id]["title"],
            narrative=self.timeline.narrative,
            patient=patient,
            ecg=waveform[::3].astype(float).tolist(),
            ecg_fs=settings.sample_rate // 3,
            ambulance=AmbulanceState(
                lat=amb_lat,
                lon=amb_lon,
                heading_deg=heading,
                speed_kmh=0.0
                if self.timeline.sim_time_s < 780 or self.timeline.sim_time_s > 1680
                else 48.0,
                eta_min=round(eta, 1),
                destination_id=dest.id,
                destination_name=dest.name,
                diverted=self.hospitals.diverted,
            ),
            hospitals=self.hospitals.snapshot(amb_lat, amb_lon),
            allocation=alloc,
            metrics=self._metrics(),
            events=self.log[-12:],
            extras={
                "progress": self.timeline.progress,
                "cnn_ready": self.ecg.cnn_ready,
                "beats": [{"t": b[0], "phase": b[1], "text": b[2]} for b in BEATS],
                "true_rhythm": s.true_rhythm,
            },
        )
