"""1-D CNN for windowed ECG rhythm classification + handcrafted features."""

from __future__ import annotations

import numpy as np
import torch
from torch import nn


class ECGCNN(nn.Module):
    def __init__(self, n_classes: int = 6):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv1d(1, 32, kernel_size=15, padding=7),
            nn.BatchNorm1d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(2),
            nn.Conv1d(32, 64, kernel_size=11, padding=5),
            nn.BatchNorm1d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(2),
            nn.Conv1d(64, 128, kernel_size=7, padding=3),
            nn.BatchNorm1d(128),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(2),
            nn.Conv1d(128, 256, kernel_size=5, padding=2),
            nn.BatchNorm1d(256),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool1d(16),
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(256 * 16, 256),
            nn.ReLU(inplace=True),
            nn.Dropout(0.4),
            nn.Linear(256, n_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.dim() == 2:
            x = x.unsqueeze(1)
        return self.classifier(self.features(x))


def extract_features(sig: np.ndarray, fs: int = 360) -> dict[str, float]:
    from scipy.signal import find_peaks

    x = np.asarray(sig, dtype=np.float64)
    x = x - np.median(x)
    xn = x / (np.std(x) + 1e-8)

    spec = np.abs(np.fft.rfft(xn)) ** 2
    spec = spec / (spec.sum() + 1e-12)
    spec = spec[spec > 0]
    spectral_entropy = float(-(spec * np.log(spec)).sum() / np.log(len(spec)))

    peaks, _ = find_peaks(xn, prominence=0.6, distance=int(0.28 * fs))
    if peaks.size < 2:
        peaks, _ = find_peaks(xn, prominence=0.35, distance=int(0.22 * fs))

    if peaks.size >= 2:
        rr = np.diff(peaks) / fs
        hr = float(60.0 / np.median(rr))
        irreg = float(np.std(rr) / (np.mean(rr) + 1e-8))
        widths = []
        half = int(0.08 * fs)
        for p in peaks:
            a, b = max(0, p - half), min(len(xn), p + half)
            seg = xn[a:b]
            thr = 0.3 * seg.max() if seg.size else 0
            above = np.where(seg >= thr)[0]
            if above.size:
                widths.append((above[-1] - above[0]) / fs * 1000)
        qrs_ms = float(np.median(widths) if widths else 90.0)
        st_vals = []
        for p in peaks:
            pr0, pr1 = p - int(0.18 * fs), p - int(0.12 * fs)
            st0, st1 = p + int(0.06 * fs), p + int(0.10 * fs)
            if pr0 < 0 or st1 >= len(x):
                continue
            baseline = float(np.mean(x[pr0:pr1]))
            st = float(np.mean(x[st0:st1]) - baseline)
            st_vals.append(st / 0.1)
        st_mm = float(np.median(st_vals) if st_vals else 0.0)
    else:
        hr, irreg, qrs_ms, st_mm = 0.0, 1.0, 0.0, 0.0

    return {
        "heart_rate": hr,
        "rr_irregularity": irreg,
        "qrs_ms": qrs_ms,
        "st_elevation_mm": st_mm,
        "spectral_entropy": spectral_entropy,
        "amp_std": float(np.std(x)),
        "zero_cross": float(np.mean(np.abs(np.diff(np.signbit(xn))))),
        "n_peaks": float(peaks.size),
    }


def rule_classify(features: dict[str, float]) -> tuple[str, dict[str, float]]:
    hr = features["heart_rate"]
    irreg = features["rr_irregularity"]
    qrs = features["qrs_ms"]
    st = features["st_elevation_mm"]
    ent = features["spectral_entropy"]
    n_peaks = features["n_peaks"]

    scores = {k: 0.05 for k in ("NSR", "STEMI", "VT", "VF", "AFIB", "BRADY")}

    if n_peaks < 3 and ent > 0.72:
        scores["VF"] += 3.0
    if hr > 150 and qrs > 120:
        scores["VT"] += 2.6
    if hr > 150 and qrs <= 120:
        scores["AFIB"] += 1.2
        scores["VT"] += 0.6
    if irreg > 0.22 and 70 < hr < 170 and qrs < 130:
        scores["AFIB"] += 2.2
    if 0 < hr < 50:
        scores["BRADY"] += 2.4
    if st > 1.6 and 50 < hr < 140 and qrs < 130:
        scores["STEMI"] += 2.5
    if 55 <= hr <= 100 and irreg < 0.12 and st < 1.2 and qrs < 120:
        scores["NSR"] += 2.0
    if st > 1.0 and scores["STEMI"] < 1.5:
        scores["STEMI"] += 0.8

    total = sum(scores.values())
    probs = {k: v / total for k, v in scores.items()}
    label = max(probs, key=probs.get)
    return label, probs
