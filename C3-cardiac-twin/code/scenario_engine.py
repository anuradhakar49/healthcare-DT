"""
Layer 4 -- Scenario simulation engine.

Extends cardiac_ode_model.py with a small library of "what-if" clinical
scenarios for case 1738 (AFib, kidney transplant, preop K+ 5.2 -- mild
hyperkalemia, common and clinically significant in end-stage renal disease).

Two distinct intervention mechanisms are modeled, deliberately kept separate
so it's clear *why* each scenario changes the trace:

  1. Beat-timing interventions -- change WHEN the heart is stimulated
     (rate control, cardioversion, untreated progression). These act on the
     RR-interval sequence fed into the model.

  2. Cellular/parameter interventions -- change HOW the cell responds to a
     stimulus (hyperkalemia correction). This acts on the Aliev-Panfilov
     model parameters directly, representing a real electrophysiological
     mechanism: elevated extracellular K+ reduces cell excitability and
     slows the depolarization upstroke.

NOTE on the hyperkalemia parameter mapping: the direction of the parameter
shift (higher excitation threshold 'a', slower upstroke 'k') is
electrophysiologically motivated but the magnitude is illustrative, not
derived from a validated ion-channel model. This is a simplification
appropriate for a course-scale project, not a clinical prediction tool.
"""

import numpy as np
from cardiac_ode_model import (
    simulate_ap_train, load_real_beat_times, DEFAULT_PARAMS, MS_PER_MODEL_UNIT
)

# Parameter set representing case 1738's actual preop hyperkalemic state (K+ 5.2)
HYPERKALEMIC_PARAMS = dict(DEFAULT_PARAMS)
HYPERKALEMIC_PARAMS["a"] = 0.16     # raised excitation threshold -> reduced excitability
HYPERKALEMIC_PARAMS["k"] = 6.0      # slower upstroke kinetics


# --- Beat-timing transforms -------------------------------------------------

def timing_untouched(beat_times):
    return beat_times

def timing_rate_control(beat_times, slow_factor=1.3, regularize_factor=0.5):
    rr = np.diff(beat_times)
    mean_rr = rr.mean()
    new_rr = mean_rr * slow_factor + (rr - mean_rr) * regularize_factor
    return np.concatenate([[beat_times[0]], beat_times[0] + np.cumsum(new_rr)])

def timing_cardioversion(beat_times, target_rr=0.72):
    """Successful electrical/pharmacological cardioversion: rhythm reverts
    to a fully regular sinus pattern at a normal resting rate (~83 bpm)."""
    n = len(beat_times)
    return beat_times[0] + np.arange(n) * target_rr

def timing_untreated_progression(beat_times, speedup_factor=0.8, worsen_factor=1.4):
    """No intervention: rate increases and irregularity worsens, as AFib
    with poor rate control commonly does under ongoing surgical stress."""
    rr = np.diff(beat_times)
    mean_rr = rr.mean()
    new_rr = mean_rr * speedup_factor + (rr - mean_rr) * worsen_factor
    new_rr = np.clip(new_rr, 0.28, None)  # physiological floor (~214 bpm)
    return np.concatenate([[beat_times[0]], beat_times[0] + np.cumsum(new_rr)])


SCENARIOS = {
    "baseline_afib": dict(
        label="Current state -- untreated AFib, hyperkalemic",
        timing_fn=timing_untouched,
        params=HYPERKALEMIC_PARAMS,
    ),
    "rate_control": dict(
        label="+ Rate control (e.g. beta-blocker)",
        timing_fn=timing_rate_control,
        params=HYPERKALEMIC_PARAMS,
    ),
    "cardioversion": dict(
        label="+ Successful cardioversion (rhythm control)",
        timing_fn=timing_cardioversion,
        params=HYPERKALEMIC_PARAMS,
    ),
    "hyperkalemia_correction": dict(
        label="+ K+ corrected (dialysis), AFib untreated",
        timing_fn=timing_untouched,
        params=DEFAULT_PARAMS,
    ),
    "untreated_progression": dict(
        label="No intervention -- progression under surgical stress",
        timing_fn=timing_untreated_progression,
        params=HYPERKALEMIC_PARAMS,
    ),
}


def run_scenario(name, case_id=1738, window_seconds=20):
    cfg = SCENARIOS[name]
    beat_times = load_real_beat_times(case_id, window_seconds=window_seconds)
    scenario_times = cfg["timing_fn"](beat_times)
    t, u, v = simulate_ap_train(scenario_times, params=cfg["params"])
    rr = np.diff(scenario_times)
    stats = dict(
        mean_hr=60 / rr.mean(),
        rr_cv_pct=rr.std() / rr.mean() * 100,
    )
    return t, u, v, stats


if __name__ == "__main__":
    results = {}
    for name in SCENARIOS:
        t, u, v, stats = run_scenario(name)
        results[name] = dict(t=t, u=u, v=v, **stats)
        print(f"{name:28s} | {SCENARIOS[name]['label']:48s} | "
              f"HR={stats['mean_hr']:5.1f} bpm | RR-CV={stats['rr_cv_pct']:5.1f}%")

    np.savez("/mnt/user-data/outputs/scenario_traces.npz",
             **{f"{k}_t": v["t"] for k, v in results.items()},
             **{f"{k}_u": v["u"] for k, v in results.items()})
    print("\nSaved all scenario traces to scenario_traces.npz")
