"""
Layer 5 -- Integration & API layer.

Serves the digital twin's data on demand instead of baking it into the
frontend: patient list (from metadata.csv), available scenarios per
patient, and computed ODE traces for any scenario -- reusing the existing
Layer 3/4 modules rather than duplicating their logic.

Run locally with:
    uvicorn api:app --reload --port 8000

Then open http://localhost:8000/docs for interactive API docs.
"""

import asyncio
import os

import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from cardiac_ode_model import simulate_ap_train, load_real_beat_times, DEFAULT_PARAMS
import scenario_engine as afib_engine
import scenario_engine_normal as normal_engine

app = FastAPI(title="Cardiac Digital Twin API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # local prototype only -- restrict this before any real deployment
    allow_methods=["*"],
    allow_headers=["*"],
)

METADATA_PATH = "/mnt/project/metadata.csv"

# Registry mapping each twin-supported patient to its scenario engine module.
# Adding a new patient means adding one line here, not touching the API routes.
PATIENT_REGISTRY = {
    1738: afib_engine,
    1314: normal_engine,
}

# Layer 3 diagnostic component: rhythm classifier trained on real windowed
# RR-interval features from 459 patients (see ml/train_classifier.py).
# Held-out-patient performance: 91% accuracy, ROC-AUC 0.97.
_CLASSIFIER_BUNDLE = joblib.load("rhythm_classifier.joblib")
_CLF = _CLASSIFIER_BUNDLE["model"]
_CLF_FEATURES = _CLASSIFIER_BUNDLE["features"]


def _classify_from_rr(rr_seconds):
    """Compute the same feature set the classifier was trained on, from an
    array of RR intervals (seconds), and return {label, afib_probability}."""
    rr = np.asarray(rr_seconds)
    rr = rr[rr > 0]
    if len(rr) < 3:
        return {"label": "insufficient_data", "afib_probability": None}
    hr = 60 / rr
    feats = pd.DataFrame([{
        "mean_hr": hr.mean(), "hr_std": hr.std(), "min_hr": hr.min(), "max_hr": hr.max(),
        "rr_mean": rr.mean(), "rr_std": rr.std(),
        "rr_cv_pct": rr.std() / rr.mean() * 100, "n_beats": len(rr) + 1,
    }])[_CLF_FEATURES]
    proba = float(_CLF.predict_proba(feats)[0, 1])
    return {"label": "AFib/AFL" if proba >= 0.5 else "Normal", "afib_probability": round(proba, 3)}


@app.get("/api/patients")
def list_patients():
    """List patients the twin currently supports, with headline clinical
    context pulled from metadata.csv."""
    meta = pd.read_csv(METADATA_PATH)
    out = []
    for case_id in PATIENT_REGISTRY:
        row = meta[meta["case_id"] == case_id]
        if row.empty:
            continue
        r = row.iloc[0]
        out.append({
            "case_id": int(case_id),
            "age": int(r["age"]) if pd.notna(r["age"]) else None,
            "sex": r["sex"],
            "dx": r["dx"],
            "rhythm_classes": r["rhythm_classes"],
        })
    return out


@app.get("/api/patients/{case_id}/scenarios")
def list_scenarios(case_id: int):
    """List the what-if scenarios available for a given patient."""
    if case_id not in PATIENT_REGISTRY:
        raise HTTPException(404, f"No twin registered for case_id {case_id}")
    engine = PATIENT_REGISTRY[case_id]
    return [
        {"key": name, "label": cfg["label"]}
        for name, cfg in engine.SCENARIOS.items()
    ]


@app.get("/api/patients/{case_id}/scenarios/{scenario}/trace")
def get_trace(case_id: int, scenario: str, window_seconds: int = 20, n_points: int = 300):
    """Run the ODE model for the requested scenario and return a
    downsampled action-potential trace plus summary stats.

    This is computed fresh on every call -- nothing is precomputed or
    cached -- which is what makes it a live simulation endpoint rather
    than a static data dump. A new scenario, a new parameter, or a new
    patient added to the registry is immediately queryable with no
    separate data-generation step.
    """
    if case_id not in PATIENT_REGISTRY:
        raise HTTPException(404, f"No twin registered for case_id {case_id}")
    engine = PATIENT_REGISTRY[case_id]
    if scenario not in engine.SCENARIOS:
        raise HTTPException(404, f"Unknown scenario '{scenario}' for case_id {case_id}")

    t, u, v, stats = engine.run_scenario(scenario, case_id=case_id, window_seconds=window_seconds)

    mask = t <= window_seconds * 1000
    t_w, u_w = t[mask], u[mask]
    if len(t_w) > n_points:
        idx = [int(i) for i in (len(t_w) - 1) * (pd.Series(range(n_points)) / (n_points - 1))]
        t_w, u_w = t_w[idx], u_w[idx]

    return {
        "case_id": case_id,
        "scenario": scenario,
        "label": engine.SCENARIOS[scenario]["label"],
        "t": [round(float(x), 1) for x in t_w],
        "u": [round(float(max(0, x)), 4) for x in u_w],
        "hr": round(stats["mean_hr"], 1),
        "rr_cv_pct": round(stats["rr_cv_pct"], 1),
    }


@app.get("/api/patients/{case_id}/scenarios/{scenario}/classify")
def classify_scenario(case_id: int, scenario: str, window_seconds: int = 20):
    """Run the trained rhythm classifier on a scenario's SIMULATED beat
    timing. This closes a loop in the twin: a model trained on 459 real
    patients' rhythms judges whether a simulated intervention (e.g.
    cardioversion) statistically resembles a normal rhythm or not, using
    the same RR-interval features regardless of whether the timing came
    from a real recording or a scenario transform.
    """
    if case_id not in PATIENT_REGISTRY:
        raise HTTPException(404, f"No twin registered for case_id {case_id}")
    engine = PATIENT_REGISTRY[case_id]
    if scenario not in engine.SCENARIOS:
        raise HTTPException(404, f"Unknown scenario '{scenario}' for case_id {case_id}")

    beat_times = engine.load_real_beat_times(case_id, window_seconds=window_seconds)
    scenario_times = engine.SCENARIOS[scenario]["timing_fn"](beat_times)
    rr = np.diff(scenario_times)

    result = _classify_from_rr(rr)
    result.update({"case_id": case_id, "scenario": scenario, "label_display": engine.SCENARIOS[scenario]["label"]})
    return result


@app.get("/api/patients/{case_id}/real_ecg")
def get_real_ecg(case_id: int, n_points: int = 600):
    """Serve the real ECG waveform for a patient, if it was fetched locally
    via fetch_real_ecg.py (see README). Returns 404 -- not an empty/fake
    trace -- if the file isn't present, so the frontend can tell the
    difference between "no real signal available" and "flat real signal".
    """
    path = f"case_{case_id}_real_ecg.npz"
    if not os.path.exists(path):
        raise HTTPException(404, f"No real ECG file found for case_id {case_id} (run fetch_real_ecg.py locally)")
    data = np.load(path)
    t, ecg = data["time"], data["ecg"]
    idx = np.linspace(0, len(t) - 1, min(n_points, len(t))).astype(int)
    return {
        "case_id": case_id,
        "t": [round(float(x), 2) for x in t[idx]],
        "ecg": [round(float(x), 4) for x in ecg[idx]],
        "duration_sec": round(float(t[-1]), 1),
        "window_start_in_case_sec": float(data["window_start_in_case_sec"]) if "window_start_in_case_sec" in data else None,
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


def _compute_stream_points(case_id: int, scenario: str, window_seconds: int = 20, n_points: int = 500):
    """Shared helper: run the ODE scenario and return a list of (t_ms, u)
    points plus stats, used by both the WebSocket streamer and (indirectly)
    the REST trace endpoint's logic."""
    engine = PATIENT_REGISTRY[case_id]
    t, u, v, stats = engine.run_scenario(scenario, case_id=case_id, window_seconds=window_seconds)
    mask = t <= window_seconds * 1000
    t_w, u_w = t[mask], u[mask]
    idx = np.linspace(0, len(t_w) - 1, min(n_points, len(t_w))).astype(int)
    points = list(zip(
        [round(float(x), 1) for x in t_w[idx]],
        [round(float(max(0, x)), 4) for x in u_w[idx]],
    ))
    return points, stats


@app.websocket("/ws/twin")
async def ws_twin(websocket: WebSocket):
    """Live streaming endpoint -- pushes the action-potential trace point
    by point, paced to real elapsed time, rather than returning a whole
    array in one response. This is what a continuous bedside monitor view
    would connect to, instead of the REST endpoint (which suits a
    dashboard that pulls a scenario snapshot on demand).

    Protocol:
      Client -> server (optional, anytime): {"case_id": int, "scenario": str}
                switches the live stream to a different patient/scenario
                without reconnecting.
      Server -> client (continuous): {"case_id", "scenario", "t", "u",
                "hr", "rr_cv_pct"} -- one simulated sample per message.
    """
    await websocket.accept()
    state = {"case_id": 1738, "scenario": "baseline_afib"}
    points, stats = _compute_stream_points(state["case_id"], state["scenario"])

    async def receiver():
        nonlocal points, stats
        try:
            while True:
                msg = await websocket.receive_json()
                cid = int(msg.get("case_id", state["case_id"]))
                scn = msg.get("scenario", state["scenario"])
                if cid in PATIENT_REGISTRY and scn in PATIENT_REGISTRY[cid].SCENARIOS:
                    state["case_id"], state["scenario"] = cid, scn
                    points, stats = _compute_stream_points(cid, scn)
        except WebSocketDisconnect:
            pass

    recv_task = asyncio.create_task(receiver())
    try:
        i = 0
        while True:
            t_ms, u_val = points[i % len(points)]
            await websocket.send_json({
                "case_id": state["case_id"],
                "scenario": state["scenario"],
                "t": t_ms, "u": u_val,
                "hr": round(stats["mean_hr"], 1),
                "rr_cv_pct": round(stats["rr_cv_pct"], 1),
            })
            nxt_t, _ = points[(i + 1) % len(points)]
            dt_ms = (nxt_t - t_ms) if nxt_t > t_ms else 20  # wrap-around fallback pace
            i += 1
            await asyncio.sleep(max(dt_ms, 5) / 1000.0)
    except WebSocketDisconnect:
        pass
    finally:
        recv_task.cancel()
