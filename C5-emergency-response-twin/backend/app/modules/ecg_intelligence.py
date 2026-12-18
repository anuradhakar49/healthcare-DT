"""Module A — ECG intelligence layer."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import torch
from torch.nn.functional import softmax

from ..config import settings
from ..data.synthetic_ecg import ID_TO_RHYTHM, RHYTHMS
from ..ml.model import ECGCNN, extract_features, rule_classify
from ..schemas import Classification


class ECGIntelligence:
    def __init__(self, model_path: Path | None = None):
        self.fs = settings.sample_rate
        self.device = torch.device("cpu")
        self.model = ECGCNN(n_classes=len(RHYTHMS))
        self.cnn_ready = False
        path = Path(model_path or settings.model_path)
        if path.exists():
            state = torch.load(path, map_location=self.device, weights_only=True)
            self.model.load_state_dict(state)
            self.model.eval()
            self.cnn_ready = True

    def analyze(self, waveform: np.ndarray) -> tuple[Classification, dict[str, float]]:
        feats = extract_features(waveform, fs=self.fs)
        rule_label, rule_probs = rule_classify(feats)

        if self.cnn_ready:
            x = torch.from_numpy(np.asarray(waveform, dtype=np.float32)).unsqueeze(0)
            x = (x - x.mean()) / (x.std() + 1e-6)
            with torch.no_grad():
                logits = self.model(x)
                cnn_probs_t = softmax(logits, dim=1).squeeze(0).cpu().numpy()
            cnn_probs = {ID_TO_RHYTHM[i]: float(p) for i, p in enumerate(cnn_probs_t)}
            cnn_max = float(max(cnn_probs.values()))
            alpha = 0.75 if cnn_max >= 0.55 else 0.45
            blended = {
                k: alpha * cnn_probs[k] + (1 - alpha) * rule_probs[k] for k in RHYTHMS
            }
            z = sum(blended.values())
            blended = {k: v / z for k, v in blended.items()}
            label = max(blended, key=blended.get)
            conf = blended[label]
            source = "hybrid"
            probs = blended
        else:
            label, probs = rule_label, rule_probs
            conf = probs[label]
            source = "rules"

        cls = Classification(
            rhythm=label,  # type: ignore[arg-type]
            confidence=float(conf),
            probs={k: float(v) for k, v in probs.items()},
            source=source,  # type: ignore[arg-type]
        )
        return cls, feats
