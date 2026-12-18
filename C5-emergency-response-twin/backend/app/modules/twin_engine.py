"""Module B — Digital twin state engine.

Holds the patient's live state and rolls a 15-minute deterioration
trajectory ahead of wall clock so the hospital model can pre-allocate.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..schemas import Classification, Deterioration, PatientState, Rhythm


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


@dataclass
class TwinInternal:
    true_rhythm: Rhythm
    st_mm: float
    hr: float
    spo2: float
    bp_sys: float
    bp_dia: float
    qrs_ms: float
    irregular: float
    minutes_from_onset: float = 0.0
    vf_triggered: bool = False
    rng: np.random.Generator = field(default_factory=lambda: np.random.default_rng(21))


class DigitalTwinEngine:
    def __init__(self, scenario_seed: int = 21):
        self.rng = np.random.default_rng(scenario_seed)
        self.state = TwinInternal(
            true_rhythm="NSR",
            st_mm=0.2,
            hr=78,
            spo2=98,
            bp_sys=128,
            bp_dia=78,
            qrs_ms=88,
            irregular=0.04,
            rng=self.rng,
        )

    def reset_stemi_evolving(self) -> None:
        """Canonical demo: evolving anterior STEMI that can degenerate to VT/VF."""
        self.state = TwinInternal(
            true_rhythm="STEMI",
            st_mm=1.6,
            hr=96,
            spo2=96,
            bp_sys=108,
            bp_dia=64,
            qrs_ms=94,
            irregular=0.06,
            minutes_from_onset=8.0,
            rng=self.rng,
        )

    def reset_scenario(self, kind: str) -> None:
        if kind == "stemi":
            self.reset_stemi_evolving()
        elif kind == "vf_arrest":
            self.state = TwinInternal(
                true_rhythm="VF",
                st_mm=0.0,
                hr=0,
                spo2=78,
                bp_sys=0,
                bp_dia=0,
                qrs_ms=0,
                irregular=1.0,
                minutes_from_onset=4.0,
                vf_triggered=True,
                rng=self.rng,
            )
        elif kind == "unstable_afib":
            self.state = TwinInternal(
                true_rhythm="AFIB",
                st_mm=0.3,
                hr=142,
                spo2=93,
                bp_sys=88,
                bp_dia=56,
                qrs_ms=90,
                irregular=0.38,
                minutes_from_onset=20.0,
                rng=self.rng,
            )
        else:
            self.reset_stemi_evolving()

    def step(self, dt_s: float, phase: str) -> None:
        s = self.state
        s.minutes_from_onset += dt_s / 60.0
        m = s.minutes_from_onset

        if s.true_rhythm == "STEMI" and not s.vf_triggered:
            # ST climbs; HR rises; BP falls as infarct extends
            s.st_mm = _clip(1.4 + 0.09 * m + float(self.rng.normal(0, 0.04)), 1.2, 6.0)
            s.hr = _clip(90 + 0.7 * m + float(self.rng.normal(0, 1.2)), 70, 140)
            s.bp_sys = _clip(118 - 0.55 * m + float(self.rng.normal(0, 1.5)), 70, 140)
            s.bp_dia = _clip(70 - 0.25 * m, 40, 90)
            s.spo2 = _clip(97 - 0.12 * m, 84, 99)
            # Arrhythmic degeneration after prolonged ischemia
            p_vf = self._vf_hazard(s)
            # Keep the canonical STEMI demo ischemic (not VF) through a typical 30–40 min door time.
            if self.rng.random() < p_vf * (dt_s / 60.0) and m > 48:
                s.true_rhythm = "VT"
                s.hr = 178
                s.qrs_ms = 160
                s.vf_triggered = True
        elif s.true_rhythm == "VT":
            s.hr = _clip(170 + float(self.rng.normal(0, 4)), 150, 220)
            s.bp_sys = _clip(s.bp_sys - 8 * (dt_s / 60), 40, 100)
            s.spo2 = _clip(s.spo2 - 4 * (dt_s / 60), 60, 95)
            if self.rng.random() < 0.08 * (dt_s / 60.0) and m > 22:
                s.true_rhythm = "VF"
                s.hr = 0
                s.bp_sys = 0
                s.bp_dia = 0
        elif s.true_rhythm == "VF":
            s.hr = 0
            s.spo2 = _clip(s.spo2 - 10 * (dt_s / 60), 40, 90)
            s.bp_sys = 0
            s.bp_dia = 0
        elif s.true_rhythm == "AFIB":
            s.hr = _clip(130 + 8 * np.sin(m / 3) + float(self.rng.normal(0, 6)), 90, 170)
            s.irregular = 0.35
            s.bp_sys = _clip(92 + float(self.rng.normal(0, 4)), 70, 120)
            s.spo2 = _clip(93 + float(self.rng.normal(0, 0.4)), 88, 97)

        if phase in ("pci", "complete") and s.true_rhythm == "STEMI":
            # reperfusion: ST resolves, BP recovers
            s.st_mm = _clip(s.st_mm - 1.8 * (dt_s / 60), 0.2, 6.0)
            s.bp_sys = _clip(s.bp_sys + 12 * (dt_s / 60), 70, 130)
            s.hr = _clip(s.hr - 6 * (dt_s / 60), 70, 140)
            s.spo2 = _clip(s.spo2 + 2 * (dt_s / 60), 90, 99)

    def _vf_hazard(self, s: TwinInternal) -> float:
        """Instantaneous per-minute hazard of VT/VF given ischemia burden."""
        st_term = max(0.0, s.st_mm - 1.5) * 0.015
        hypo_term = max(0.0, 90 - s.bp_sys) * 0.002
        time_term = max(0.0, s.minutes_from_onset - 12) * 0.004
        return _clip(st_term + hypo_term + time_term, 0.0, 0.25)

    def predict(self, cls: Classification, feats: dict[str, float]) -> Deterioration:
        s = self.state
        st = max(s.st_mm, feats.get("st_elevation_mm", 0.0))
        hr = feats.get("heart_rate", s.hr) or s.hr
        p_stemi = float(_clip(cls.probs.get("STEMI", 0) * 0.7 + _clip((st - 0.8) / 4.0, 0, 1) * 0.3, 0, 1))
        p_arr = float(
            _clip(
                cls.probs.get("VT", 0) + cls.probs.get("VF", 0) + 0.35 * cls.probs.get("AFIB", 0),
                0,
                1,
            )
        )
        p_vf = float(_clip(self._vf_hazard(s) * 8 + cls.probs.get("VF", 0) * 0.8, 0, 0.95))
        if cls.rhythm == "VF":
            p_vf = 0.95
            p_arr = 0.99
        if cls.rhythm == "VT":
            p_vf = _clip(0.35 + s.minutes_from_onset * 0.01, 0.3, 0.8)
            p_arr = 0.92

        p_worse = float(_clip(0.25 * p_stemi + 0.55 * p_vf + 0.2 * p_arr, 0, 1))
        if hr > 0 and s.bp_sys < 90:
            p_worse = _clip(p_worse + 0.15, 0, 1)

        risk = float(_clip(0.45 * p_stemi + 0.40 * p_vf + 0.15 * (1 - s.spo2 / 100), 0, 1))
        if cls.rhythm in ("VF", "VT"):
            risk = max(risk, 0.88)
            label = "arrhythmic_emergency"
        elif p_stemi > 0.55 or cls.rhythm == "STEMI":
            label = "STEMI"
            risk = max(risk, 0.62)
        elif cls.rhythm == "AFIB":
            label = "stable"
            risk = max(risk, 0.56)
        else:
            label = "stable"

        minutes = list(range(0, 16, 3))
        trajectory = []
        r = risk
        for i, _ in enumerate(minutes):
            trajectory.append(float(_clip(r, 0, 0.99)))
            if label == "stable":
                r += 0.005
            elif cls.rhythm == "VF":
                r = min(0.99, r + 0.02)
            else:
                r = min(0.98, r + 0.035 + 0.01 * i)

        return Deterioration(
            p_stemi=p_stemi,
            p_arrhythmia=p_arr,
            p_vf_15min=p_vf,
            p_worsening=p_worse,
            risk_score=risk,
            label=label,  # type: ignore[arg-type]
            trajectory=trajectory,
            minutes_ahead=minutes,
        )

    def snapshot(self, cls: Classification, feats: dict[str, float], det: Deterioration) -> PatientState:
        s = self.state
        hr = feats.get("heart_rate", s.hr)
        if cls.rhythm == "VF":
            hr = 0.0
        return PatientState(
            rhythm=cls.rhythm,
            heart_rate=float(hr if hr else s.hr),
            spo2=float(s.spo2),
            bp_sys=float(s.bp_sys),
            bp_dia=float(s.bp_dia),
            st_elevation_mm=float(max(s.st_mm, feats.get("st_elevation_mm", 0))),
            qrs_ms=float(feats.get("qrs_ms", s.qrs_ms)),
            rr_irregularity=float(feats.get("rr_irregularity", s.irregular)),
            consciousness="unresponsive" if cls.rhythm in ("VF", "VT") and s.bp_sys < 70 else "pain_awake",
            risk_score=det.risk_score,
            classification=cls,
            deterioration=det,
        )
