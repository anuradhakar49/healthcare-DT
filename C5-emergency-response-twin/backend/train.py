"""Train the 1-D CNN on synthetic ECG windows and report held-out accuracy."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import classification_report, confusion_matrix
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import MODELS_DIR  # noqa: E402
from app.data.synthetic_ecg import RHYTHMS, generate_dataset  # noqa: E402
from app.ml.model import ECGCNN  # noqa: E402


def main() -> None:
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device("cpu")
    print("Generating synthetic ECG dataset...", flush=True)
    x, y = generate_dataset(n_per_class=280, duration=5.0, fs=360, seed=42)
    # z-norm per window
    x = (x - x.mean(axis=1, keepdims=True)) / (x.std(axis=1, keepdims=True) + 1e-6)

    n = len(y)
    n_val = int(0.2 * n)
    x_tr, y_tr = x[n_val:], y[n_val:]
    x_va, y_va = x[:n_val], y[:n_val]

    train_ds = TensorDataset(torch.from_numpy(x_tr), torch.from_numpy(y_tr))
    val_ds = TensorDataset(torch.from_numpy(x_va), torch.from_numpy(y_va))
    train_loader = DataLoader(train_ds, batch_size=64, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=128)

    model = ECGCNN(n_classes=len(RHYTHMS)).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=1e-3, weight_decay=1e-4)
    loss_fn = nn.CrossEntropyLoss()

    best_acc = 0.0
    best_state = None
    epochs = 4
    for epoch in range(1, epochs + 1):
        model.train()
        total, correct, running = 0, 0, 0.0
        for xb, yb in train_loader:
            xb = xb.to(device)
            yb = yb.to(device)
            opt.zero_grad()
            logits = model(xb)
            loss = loss_fn(logits, yb)
            loss.backward()
            opt.step()
            running += loss.item() * len(yb)
            pred = logits.argmax(1)
            correct += int((pred == yb).sum())
            total += len(yb)
        train_acc = correct / total

        model.eval()
        vtot, vcor = 0, 0
        with torch.no_grad():
            for xb, yb in val_loader:
                logits = model(xb.to(device))
                vcor += int((logits.argmax(1).cpu() == yb).sum())
                vtot += len(yb)
        val_acc = vcor / vtot
        print(f"epoch {epoch:02d}  loss={running/total:.4f}  train={train_acc:.3f}  val={val_acc:.3f}")
        if val_acc >= best_acc:
            best_acc = val_acc
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

    assert best_state is not None
    model.load_state_dict(best_state)
    out = MODELS_DIR / "ecg_cnn.pt"
    torch.save(model.state_dict(), out)

    model.eval()
    preds, labels = [], []
    with torch.no_grad():
        for xb, yb in val_loader:
            preds.append(model(xb).argmax(1).numpy())
            labels.append(yb.numpy())
    y_true = np.concatenate(labels)
    y_pred = np.concatenate(preds)
    print("\nHeld-out classification report")
    print(classification_report(y_true, y_pred, target_names=list(RHYTHMS), digits=3))
    print("Confusion matrix (rows true, cols pred)")
    print(confusion_matrix(y_true, y_pred))
    print(f"\nBest val accuracy: {best_acc:.3f}")
    print(f"Saved {out}")
    if best_acc < 0.85:
        print("WARNING: accuracy below the 85% target. Re-run or increase n_per_class.")


if __name__ == "__main__":
    main()
