"""
Layer 4 scenario engine -- patient 1314 (healthy 39F, normal sinus rhythm,
breast surgery under general anesthesia).

Different clinical story than case 1738: this patient starts healthy, so the
interesting "what-if" questions are about intraoperative stress responses
rather than treatment of an existing arrhythmia -- and, as a cautionary
scenario, what an unmanaged stress response could escalate into.
"""

import numpy as np
from cardiac_ode_model import simulate_ap_train, load_real_beat_times, DEFAULT_PARAMS


def timing_untouched(beat_times):
    return beat_times

def timing_surgical_stress(beat_times, speedup_factor=0.72):
    """Sympathetic surge from surgical stimulus (e.g. incision under light
    anesthesia): heart rate rises, rhythm stays essentially regular."""
    rr = np.diff(beat_times) * speedup_factor
    return np.concatenate([[beat_times[0]], beat_times[0] + np.cumsum(rr)])

def timing_vagal_bradycardia(beat_times, slow_factor=1.5):
    """Vagal response to anesthesia induction / airway instrumentation:
    heart rate drops, rhythm stays regular."""
    rr = np.diff(beat_times) * slow_factor
    return np.concatenate([[beat_times[0]], beat_times[0] + np.cumsum(rr)])

def timing_new_onset_arrhythmia_risk(beat_times, speedup_factor=0.8, irregularity_gain=9.0):
    """Cautionary scenario: unmanaged stress + electrolyte shifts can
    precipitate new-onset atrial arrhythmia even in a previously healthy
    heart. RR variability is amplified well beyond this patient's real
    (mild) baseline variability to illustrate what onset would look like."""
    rr = np.diff(beat_times)
    mean_rr = rr.mean() * speedup_factor
    jittered = mean_rr + (rr - rr.mean()) * irregularity_gain
    jittered = np.clip(jittered, 0.3, None)
    return np.concatenate([[beat_times[0]], beat_times[0] + np.cumsum(jittered)])


SCENARIOS = {
    "baseline_normal": dict(
        label="Current state -- healthy, normal sinus rhythm",
        timing_fn=timing_untouched,
    ),
    "surgical_stress": dict(
        label="Surgical stress response (sympathetic surge)",
        timing_fn=timing_surgical_stress,
    ),
    "vagal_bradycardia": dict(
        label="Vagal response to induction (bradycardia)",
        timing_fn=timing_vagal_bradycardia,
    ),
    "new_onset_arrhythmia_risk": dict(
        label="Cautionary: unmanaged stress precipitating new-onset arrhythmia",
        timing_fn=timing_new_onset_arrhythmia_risk,
    ),
}


def run_scenario(name, case_id=1314, window_seconds=20):
    cfg = SCENARIOS[name]
    beat_times = load_real_beat_times(case_id, window_seconds=window_seconds)
    scenario_times = cfg["timing_fn"](beat_times)
    t, u, v = simulate_ap_train(scenario_times, params=DEFAULT_PARAMS)
    rr = np.diff(scenario_times)
    stats = dict(mean_hr=60 / rr.mean(), rr_cv_pct=rr.std() / rr.mean() * 100)
    return t, u, v, stats


if __name__ == "__main__":
    results = {}
    for name in SCENARIOS:
        t, u, v, stats = run_scenario(name)
        results[name] = dict(t=t, u=u)
        print(f"{name:28s} | {SCENARIOS[name]['label']:56s} | "
              f"HR={stats['mean_hr']:5.1f} bpm | RR-CV={stats['rr_cv_pct']:5.1f}%")

    np.savez("/mnt/user-data/outputs/scenario_traces_normal.npz",
             **{f"{k}_t": v["t"] for k, v in results.items()},
             **{f"{k}_u": v["u"] for k, v in results.items()})
    print("\nSaved to scenario_traces_normal.npz")
