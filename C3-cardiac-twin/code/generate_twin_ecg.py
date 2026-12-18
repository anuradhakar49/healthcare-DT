"""
ECG reconstruction for the digital twin, with automatic fallback.

Preferred path: if a real waveform file (fetched locally via fetch_real_ecg.py,
since this environment cannot reach api.vitaldb.net) is present for a given
case_id, it is loaded and used directly -- genuine recorded signal, not a
reconstruction.

Fallback path: if no real waveform file is found, a synthetic beat template
(neurokit2's ECGSYN model) is stitched at the *real* R-peak timestamps found
in the annotation file. This preserves the true heart rate and RR-interval
variability of the recording while the beat morphology itself is synthetic.
For AFib beats in the fallback path, the P-wave component of the template is
flattened to reflect the loss of organized atrial depolarization -- the
hallmark ECG finding in atrial fibrillation.

Which path was used is always reported explicitly (via the `source` field
in the returned data / printed at call time) -- never silently substituted.
"""

import os
import numpy as np
import pandas as pd
import neurokit2 as nk

SR = 500  # Hz, matches VitalDB's native ECG sampling rate
REAL_ECG_DIR = "."  # directory to look in for case_{id}_real_ecg.npz files


def load_real_ecg_if_available(case_id, window_start=0, window_seconds=20, real_ecg_dir=REAL_ECG_DIR):
    """Check for a real waveform file fetched via fetch_real_ecg.py. Returns
    (time, ecg) if found and long enough for the requested window, else None."""
    path = os.path.join(real_ecg_dir, f"case_{case_id}_real_ecg.npz")
    if not os.path.exists(path):
        return None
    data = np.load(path)
    t, ecg, sr = data["time"], data["ecg"], int(data["sampling_rate"])
    start_idx = int(window_start * sr)
    end_idx = int((window_start + window_seconds) * sr)
    if end_idx > len(ecg):
        print(f"  [case {case_id}] fichier réel trouvé mais trop court pour la fenêtre demandée -> fallback synthétique")
        return None
    return t[start_idx:end_idx], ecg[start_idx:end_idx]


def make_beat_template(sampling_rate=SR, heart_rate=70, flatten_p_wave=False):
    """Generate one synthetic beat cycle. Optionally flatten the P-wave
    (first ~15% of the cycle) to approximate AFib morphology."""
    beat = nk.ecg_simulate(
        duration=1.0, sampling_rate=sampling_rate,
        heart_rate=heart_rate, method="ecgsyn", noise=0, random_state=42
    )
    if flatten_p_wave:
        p_wave_end = int(0.15 * len(beat))
        baseline = np.median(beat)
        beat = beat.copy()
        beat[:p_wave_end] = baseline + np.random.normal(0, 0.02, p_wave_end)
    return beat


def stitch_ecg(r_peak_times, sampling_rate=SR, is_afib=False, jitter_seed=0):
    """Build a continuous ECG trace by placing a beat template at each
    real R-peak timestamp from the annotation file."""

    rng = np.random.default_rng(jitter_seed)
    total_duration = r_peak_times[-1] - r_peak_times[0] + 1.0
    n_samples = int(total_duration * sampling_rate)
    signal = np.zeros(n_samples)
    t0 = r_peak_times[0]

    for i, t in enumerate(r_peak_times):
        # local heart rate from surrounding RR interval, for beat-shape scaling
        if i == 0:
            rr = r_peak_times[1] - r_peak_times[0]
        elif i == len(r_peak_times) - 1:
            rr = r_peak_times[i] - r_peak_times[i - 1]
        else:
            rr = 0.5 * (r_peak_times[i + 1] - r_peak_times[i - 1])
        local_hr = np.clip(60.0 / rr, 40, 180)

        beat = make_beat_template(sampling_rate, heart_rate=local_hr, flatten_p_wave=is_afib)
        # small amplitude jitter for realism
        beat = beat * rng.uniform(0.92, 1.08)

        r_pos_in_beat = int(0.4 * len(beat))  # R-peak sits ~40% into the template
        start = int((t - t0) * sampling_rate) - r_pos_in_beat
        end = start + len(beat)
        if start < 0:
            beat = beat[-start:]
            start = 0
        if end > n_samples:
            beat = beat[: n_samples - start]
            end = n_samples
        signal[start:end] = np.maximum(signal[start:end], beat[: end - start])

    return signal


def build_patient_twin_signal(case_id, is_afib, window_start=0, window_seconds=30, out_prefix="/mnt/user-data/outputs", real_ecg_dir=REAL_ECG_DIR):
    df = pd.read_csv(f"/mnt/project/Annotation_file_{case_id}.csv")
    t = df["time_second"].values
    t = t - t[0]  # zero the recording

    mask = (t >= window_start) & (t < window_start + window_seconds)
    r_peaks = t[mask]
    if len(r_peaks) < 3:
        raise ValueError("Window too short, not enough beats")

    real = load_real_ecg_if_available(case_id, window_start, window_seconds, real_ecg_dir)
    if real is not None:
        time_axis, ecg = real
        source = "real"
        print(f"  [case {case_id}] signal RÉEL chargé depuis case_{case_id}_real_ecg.npz")
    else:
        ecg = stitch_ecg(r_peaks, sampling_rate=SR, is_afib=is_afib)
        time_axis = r_peaks[0] + np.arange(len(ecg)) / SR
        source = "synthetic"
        print(f"  [case {case_id}] signal SYNTHÉTIQUE (aucun fichier réel trouvé)")

    np.savez(f"{out_prefix}/case_{case_id}_synthetic_ecg.npz",
             time=time_axis, ecg=ecg, sampling_rate=SR, case_id=case_id, is_afib=is_afib, source=source)
    return time_axis, ecg, r_peaks


if __name__ == "__main__":
    print("Building calibrated synthetic ECG for case 1314 (normal sinus)...")
    t1, ecg1, rp1 = build_patient_twin_signal(1314, is_afib=False, window_start=0, window_seconds=20)
    print(f"  {len(ecg1)} samples, {len(rp1)} beats, saved to case_1314_synthetic_ecg.npz")

    print("Building calibrated synthetic ECG for case 1738 (AFib)...")
    t2, ecg2, rp2 = build_patient_twin_signal(1738, is_afib=True, window_start=0, window_seconds=20)
    print(f"  {len(ecg2)} samples, {len(rp2)} beats, saved to case_1738_synthetic_ecg.npz")
