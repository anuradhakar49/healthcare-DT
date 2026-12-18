"""Collapse-to-door cinematic timeline."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..schemas import Phase

BEATS: list[tuple[float, Phase, str]] = [
    (0, "collapse", "Witnessed collapse. Bystander CPR. Clock starts."),
    (90, "dispatch", "911 dispatch. ALS ambulance rolling."),
    (360, "on_scene", "Crew on scene. Monitor attached."),
    (420, "ecg_streaming", "Live ECG stream. Twin ingesting Lead II."),
    (480, "twin_initialized", "Cardiac twin initialized — baseline vitals + rhythm class."),
    (540, "predicting", "15-minute deterioration trajectory computed."),
    (620, "hospital_reacting", "Hospital twin reacting: bed, cath lab, cardiologist."),
    (780, "en_route", "En route. Destination locked. PCI team activating."),
    (1680, "arrival", "Doors. Pre-allocated ICU + cath lab. Hands-off."),
    (1920, "pci", "Wire crossing. Balloon inflation. Reperfusion."),
    (2160, "complete", "Loop closed. Door-to-balloon recorded."),
]


@dataclass
class Timeline:
    sim_time_s: float = 0.0
    phase: Phase = "collapse"
    narrative: str = BEATS[0][2]
    speed: float = 12.0
    running: bool = False
    events_emitted: set[str] = field(default_factory=set)

    def reset(self, speed: float = 12.0) -> None:
        self.sim_time_s = 0.0
        self.phase = "collapse"
        self.narrative = BEATS[0][2]
        self.speed = speed
        self.running = False
        self.events_emitted = set()

    def advance(self, wall_dt: float) -> list[str]:
        if not self.running:
            return []
        self.sim_time_s += wall_dt * self.speed
        new_events: list[str] = []
        for beat in BEATS:
            if self.sim_time_s >= beat[0]:
                self.phase, self.narrative = beat[1], beat[2]
                if beat[1] not in self.events_emitted:
                    self.events_emitted.add(beat[1])
                    new_events.append(beat[2])
        if self.sim_time_s >= BEATS[-1][0]:
            self.running = False
            self.phase = "complete"
        return new_events

    @property
    def progress(self) -> float:
        return min(1.0, self.sim_time_s / BEATS[-1][0])


def lerp(a: float, b: float, t: float) -> float:
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t
