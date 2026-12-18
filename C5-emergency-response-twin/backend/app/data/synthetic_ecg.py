"""Physiologically-inspired synthetic ECG generator."""

from __future__ import annotations

from typing import Literal

import numpy as np

Rhythm = Literal["NSR", "STEMI", "VT", "VF", "AFIB", "BRADY"]
RHYTHMS: tuple[Rhythm, ...] = ("NSR", "STEMI", "VT", "VF", "AFIB", "BRADY")
RHYTHM_TO_ID = {r: i for i, r in enumerate(RHYTHMS)}
ID_TO_RHYTHM = {i: r for r, i in RHYTHM_TO_ID.items()}


def _gauss_add(sig: np.ndarray, fs: float, mu: float, sigma: float, amp: float) -> None:
    sigma = max(sigma, 1e-4)
    i0 = max(0, int((mu - 4.0 * sigma) * fs))
    i1 = min(sig.size, int((mu + 4.0 * sigma) * fs) + 1)
    if i1 <= i0:
        return
    t = np.arange(i0, i1) / fs
    sig[i0:i1] += amp * np.exp(-0.5 * ((t - mu) / sigma) ** 2)


def _one_nsr_beat(
    sig: np.ndarray,
    fs: float,
    qrs_t: float,
    st_mm: float,
    qrs_width: float,
    invert_t: bool,
    rng: np.random.Generator,
) -> None:
    p_t = qrs_t - 0.16 + rng.normal(0, 0.004)
    t_t = qrs_t + 0.22 + rng.normal(0, 0.008)
    st_amp = st_mm * 0.1
    _gauss_add(sig, fs, p_t, 0.025, 0.12 * rng.uniform(0.8, 1.2))
    _gauss_add(sig, fs, qrs_t - qrs_width * 0.25, qrs_width * 0.18, -0.12)
    _gauss_add(sig, fs, qrs_t, qrs_width * 0.22, 1.15 * rng.uniform(0.85, 1.2))
    _gauss_add(sig, fs, qrs_t + qrs_width * 0.28, qrs_width * 0.16, -0.28)
    j = qrs_t + qrs_width * 0.45
    st_end = t_t - 0.04
    i0 = max(0, int(j * fs))
    i1 = min(sig.size, int(st_end * fs) + 1)
    if i1 > i0 and st_amp != 0:
        t = np.arange(i0, i1) / fs
        ramp = np.clip((t - j) / 0.02, 0, 1)
        sig[i0:i1] += st_amp * ramp
    t_amp = (-0.18 if invert_t else 0.28) * rng.uniform(0.85, 1.15)
    if st_mm > 1.0:
        t_amp *= 1.4
        t_t += 0.02
    _gauss_add(sig, fs, t_t, 0.055, t_amp)


def _beat_times(duration: float, mean_hr: float, irregular: bool, rng: np.random.Generator) -> np.ndarray:
    times = []
    t = rng.uniform(0.05, 0.25)
    while t < duration + 0.4:
        times.append(t)
        rr = 60.0 / max(mean_hr, 30.0)
        if irregular:
            rr *= rng.uniform(0.55, 1.55)
        else:
            rr *= rng.normal(1.0, 0.035)
        t += max(rr, 0.22)
    return np.array(times)


def _add_artifacts(sig: np.ndarray, fs: int, rng: np.random.Generator, noise: float = 0.025) -> np.ndarray:
    n = sig.size
    t = np.arange(n) / fs
    wander = rng.uniform(0.02, 0.08) * np.sin(
        2 * np.pi * rng.uniform(0.12, 0.35) * t + rng.uniform(0, 6)
    )
    emg = rng.normal(0, noise, n)
    mains = rng.uniform(0.005, 0.02) * np.sin(2 * np.pi * rng.choice([50.0, 60.0]) * t)
    return sig + wander + emg + mains


def generate_ecg(
    rhythm: Rhythm,
    duration: float = 5.0,
    fs: int = 360,
    seed: int | None = None,
    st_mm: float | None = None,
    heart_rate: float | None = None,
) -> tuple[np.ndarray, dict]:
    rng = np.random.default_rng(seed)
    n = int(duration * fs)
    t = np.arange(n) / fs
    sig = np.zeros(n)
    meta: dict = {"rhythm": rhythm, "fs": fs}

    if rhythm == "VF":
        f1, f2 = rng.uniform(3.5, 6.5), rng.uniform(7.0, 12.0)
        amp = rng.uniform(0.25, 0.55)
        sig = amp * (
            np.sin(2 * np.pi * f1 * t + rng.uniform(0, 6))
            + 0.6 * np.sin(2 * np.pi * f2 * t)
            + 0.35 * np.sin(2 * np.pi * rng.uniform(14, 22) * t)
        )
        sig *= 1.0 + 0.35 * np.sin(2 * np.pi * 0.7 * t)
        sig += rng.normal(0, 0.08, n)
        meta.update(heart_rate=0.0, st_mm=0.0, irregular=True)
        return _add_artifacts(sig, fs, rng).astype(np.float32), meta

    if rhythm == "VT":
        hr = heart_rate or float(rng.uniform(155, 210))
        times = _beat_times(duration, hr, False, rng)
        qrs_w = rng.uniform(0.14, 0.18)
        for qt in times:
            width = qrs_w * rng.uniform(0.95, 1.05)
            _gauss_add(sig, fs, qt, width * 0.28, rng.uniform(1.3, 1.8))
            _gauss_add(sig, fs, qt + width * 0.45, width * 0.22, -rng.uniform(0.5, 0.9))
        meta.update(heart_rate=hr, st_mm=0.0, irregular=False)
        return _add_artifacts(sig, fs, rng, noise=0.035).astype(np.float32), meta

    if rhythm == "AFIB":
        hr = heart_rate or float(rng.uniform(90, 150))
        times = _beat_times(duration, hr, True, rng)
        for qt in times:
            _one_nsr_beat(sig, fs, qt, 0.0, rng.uniform(0.07, 0.09), False, rng)
        sig += 0.06 * np.sin(2 * np.pi * rng.uniform(7, 11) * t)
        sig += 0.04 * np.sin(2 * np.pi * rng.uniform(12, 16) * t + 1.2)
        meta.update(heart_rate=hr, st_mm=0.0, irregular=True)
        return _add_artifacts(sig, fs, rng).astype(np.float32), meta

    if rhythm == "BRADY":
        hr = heart_rate or float(rng.uniform(32, 48))
        times = _beat_times(duration, hr, False, rng)
        for qt in times:
            _one_nsr_beat(sig, fs, qt, 0.0, rng.uniform(0.08, 0.10), False, rng)
        meta.update(heart_rate=hr, st_mm=0.0, irregular=False)
        return _add_artifacts(sig, fs, rng).astype(np.float32), meta

    if rhythm == "STEMI":
        hr = heart_rate or float(rng.uniform(72, 118))
        st = st_mm if st_mm is not None else float(rng.uniform(2.0, 5.5))
        times = _beat_times(duration, hr, False, rng)
        for qt in times:
            _one_nsr_beat(sig, fs, qt, st, rng.uniform(0.08, 0.10), False, rng)
        meta.update(heart_rate=hr, st_mm=st, irregular=False)
        return _add_artifacts(sig, fs, rng).astype(np.float32), meta

    hr = heart_rate or float(rng.uniform(58, 95))
    st = st_mm if st_mm is not None else float(rng.uniform(-0.3, 0.4))
    times = _beat_times(duration, hr, False, rng)
    for qt in times:
        _one_nsr_beat(sig, fs, qt, st, rng.uniform(0.07, 0.09), False, rng)
    meta.update(heart_rate=hr, st_mm=st, irregular=False)
    return _add_artifacts(sig, fs, rng).astype(np.float32), meta


def generate_dataset(
    n_per_class: int = 800,
    duration: float = 5.0,
    fs: int = 360,
    seed: int = 7,
) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    xs, ys = [], []
    for rhythm in RHYTHMS:
        for _ in range(n_per_class):
            sig, _ = generate_ecg(
                rhythm, duration=duration, fs=fs, seed=int(rng.integers(0, 1_000_000_000))
            )
            xs.append(sig)
            ys.append(RHYTHM_TO_ID[rhythm])
    x = np.stack(xs)
    y = np.array(ys, dtype=np.int64)
    perm = rng.permutation(len(y))
    return x[perm], y[perm]
