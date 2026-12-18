"""
Aliev-Panfilov single-cell cardiac action potential model, driven by real
patient beat timing extracted from VitalDB annotations.

This is Layer 3 (digital twin core) of the architecture: instead of just
classifying or replaying a recorded rhythm, this model *simulates* the
underlying excitation dynamics -- which is what lets Layer 4 ask "what if"
questions by changing a parameter and re-running the simulation.

Model reference: Aliev, R.R. & Panfilov, A.V. (1996), "A simple two-variable
model of cardiac excitation", Chaos, Solitons & Fractals.
Standard parameterization and the 12.9 ms/model-time-unit conversion follow
the convention used in Goktepe & Kuhl (2009).

State variables:
  u -- normalized transmembrane potential (0 = resting, ~1 = depolarized peak)
  v -- recovery variable (repolarization gate)
"""

import numpy as np
import pandas as pd

MS_PER_MODEL_UNIT = 12.9  # standard AP-model time scaling


def ap_rhs(u, v, params, I=0.0):
    a, k, eps0, mu1, mu2 = params["a"], params["k"], params["eps0"], params["mu1"], params["mu2"]
    eps = eps0 + mu1 * v / (u + mu2)
    du = -k * u * (u - a) * (u - 1) - u * v + I
    dv = eps * (-v - k * u * (u - a - 1))
    return du, dv


DEFAULT_PARAMS = dict(a=0.1, k=8.0, eps0=0.002, mu1=0.2, mu2=0.3)


def simulate_ap_train(beat_times_sec, params=None, dt_model=0.05, stim_amp=0.6, stim_duration_model=2.0):
    """Simulate the action potential trace across a whole sequence of real
    beat times (in seconds, as extracted from an annotation file).

    Each beat time triggers a stimulus pulse -- mimicking the depolarizing
    current a real SA/AV node impulse would deliver to the cell. The model
    itself governs how the cell responds: at physiological rates it fully
    recovers between beats; at fast/irregular rates (as in AFib), it may not
    fully repolarize before the next stimulus arrives -- which is a genuine
    electrophysiological phenomenon (rate-dependent restitution), not a
    scripted effect.
    """
    params = params or DEFAULT_PARAMS
    beat_times_model = (np.array(beat_times_sec) - beat_times_sec[0]) * 1000 / MS_PER_MODEL_UNIT
    total_model_time = beat_times_model[-1] + 40  # tail room after last beat
    n_steps = int(total_model_time / dt_model)

    u, v = 0.0, 0.0
    u_trace = np.zeros(n_steps)
    v_trace = np.zeros(n_steps)
    beat_idx = 0

    for i in range(n_steps):
        t = i * dt_model
        I = 0.0
        if beat_idx < len(beat_times_model) and t >= beat_times_model[beat_idx]:
            if t < beat_times_model[beat_idx] + stim_duration_model:
                I = stim_amp
            else:
                beat_idx += 1

        def f(u, v):
            return ap_rhs(u, v, params, I=I)

        k1u, k1v = f(u, v)
        k2u, k2v = f(u + dt_model / 2 * k1u, v + dt_model / 2 * k1v)
        k3u, k3v = f(u + dt_model / 2 * k2u, v + dt_model / 2 * k2v)
        k4u, k4v = f(u + dt_model * k3u, v + dt_model * k3v)
        u += dt_model / 6 * (k1u + 2 * k2u + 2 * k3u + k4u)
        v += dt_model / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)

        u_trace[i] = u
        v_trace[i] = v

    time_ms = np.arange(n_steps) * dt_model * MS_PER_MODEL_UNIT
    return time_ms, u_trace, v_trace


def load_real_beat_times(case_id, window_start=0, window_seconds=20):
    df = pd.read_csv(f"/mnt/project/Annotation_file_{case_id}.csv")
    t = df["time_second"].values
    t = t - t[0]
    mask = (t >= window_start) & (t < window_start + window_seconds)
    return t[mask]


def rate_control_scenario(beat_times_sec, slow_factor=1.3, regularize_factor=0.5):
    """Layer 4 preview: simulate the effect of a rate-control intervention
    (e.g. beta-blocker) on an irregular beat sequence -- slows the mean rate
    and reduces RR variability, which is the mechanistic goal of rate-control
    therapy in AFib."""
    rr = np.diff(beat_times_sec)
    mean_rr = rr.mean()
    new_rr = mean_rr * slow_factor + (rr - mean_rr) * regularize_factor
    new_times = np.concatenate([[beat_times_sec[0]], beat_times_sec[0] + np.cumsum(new_rr)])
    return new_times


if __name__ == "__main__":
    print("Simulating case 1314 (normal sinus, real beat timing)...")
    bt_normal = load_real_beat_times(1314, window_seconds=20)
    t1, u1, v1 = simulate_ap_train(bt_normal)
    print(f"  {len(bt_normal)} beats simulated, trace length {len(t1)} samples")

    print("Simulating case 1738 (AFib, real irregular beat timing)...")
    bt_afib = load_real_beat_times(1738, window_seconds=20)
    t2, u2, v2 = simulate_ap_train(bt_afib)
    print(f"  {len(bt_afib)} beats simulated, trace length {len(t2)} samples")

    print("Simulating case 1738 UNDER simulated rate-control treatment...")
    bt_treated = rate_control_scenario(bt_afib)
    t3, u3, v3 = simulate_ap_train(bt_treated)
    print(f"  {len(bt_treated)} beats simulated, trace length {len(t3)} samples")

    np.savez("/mnt/user-data/outputs/ap_model_traces.npz",
             t1=t1, u1=u1, t2=t2, u2=u2, t3=t3, u3=u3)
    print("Saved traces to ap_model_traces.npz")
