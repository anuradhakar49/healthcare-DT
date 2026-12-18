"""Compare twin vs standard protocol across Monte Carlo hospital loads."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.modules.hospital_sim import HospitalNetwork  # noqa: E402
from app.simulation.loop import TwinLoop  # noqa: E402
from sklearn.metrics import classification_report  # noqa: E402

from app.data.synthetic_ecg import RHYTHMS, generate_dataset  # noqa: E402
from app.modules.ecg_intelligence import ECGIntelligence  # noqa: E402


def protocol_study(n: int = 200) -> None:
    rng = np.random.default_rng(0)
    saved = []
    diversions = 0
    d2b_std, d2b_twin = [], []
    for i in range(n):
        net = HospitalNetwork()
        # randomize occupancy
        for f in net.facilities:
            f.icu_occupied = int(rng.integers(0, f.icu_total))
            f.cath_busy = int(rng.integers(0, f.cath_labs + 1)) if f.pci_capable else 0
            f.cardiologists = int(rng.integers(0, 3)) if f.pci_capable else 1
        alloc = net.react("STEMI", 0.8, 40.7282, -73.9942)
        if alloc.diverted:
            diversions += 1
        d2b_std.append(net.door_to_balloon(True))
        d2b_twin.append(net.door_to_balloon(False))
        saved.append(d2b_std[-1] - d2b_twin[-1])

    print("=== Hospital protocol study (STEMI, n={}) ===".format(n))
    print(f"mean D2B standard : {np.mean(d2b_std):.1f} min")
    print(f"mean D2B twin     : {np.mean(d2b_twin):.1f} min")
    print(f"mean minutes saved: {np.mean(saved):.1f} min")
    print(f"diversion rate    : {100*diversions/n:.1f}%")


def classifier_eval() -> None:
    print("\n=== ECG intelligence on held-out synthetic windows ===")
    x, y = generate_dataset(n_per_class=80, seed=99)
    intel = ECGIntelligence()
    preds = []
    for row in x:
        cls, _ = intel.analyze(row)
        preds.append(["NSR", "STEMI", "VT", "VF", "AFIB", "BRADY"].index(cls.rhythm))
    print(classification_report(y, preds, target_names=list(RHYTHMS), digits=3))
    print("cnn_ready:", intel.cnn_ready)


if __name__ == "__main__":
    protocol_study()
    classifier_eval()
    # Smoke the loop
    sim = TwinLoop("stemi")
    sim.command("start")
    sim.timeline.speed = 60
    for _ in range(50):
        t = sim.tick(1.0)
    print("\nSmoke tick phase:", t.phase, "dest:", t.allocation.hospital_name, "diverted:", t.allocation.diverted)
