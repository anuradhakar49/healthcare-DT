"""Download MIT-BIH via WFDB when you want real-data evaluation.

Usage:
    python -m app.data.physionet
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "mitbih"


def download() -> None:
    try:
        import wfdb
    except ImportError as e:
        raise SystemExit("pip install wfdb") from e
    RAW.mkdir(parents=True, exist_ok=True)
    print("Downloading MIT-BIH Arrhythmia Database (PhysioNet)...")
    wfdb.dl_database("mitdb", str(RAW))
    print(f"Saved to {RAW}")


if __name__ == "__main__":
    download()
