# Virtual Cardiac Patient Digital Twin — Technical Architecture (As-Built)

> This document describes the architecture as actually implemented and tested, not the original design plan. For the full narrative, methodology, and results, see the project report (`report/cardiac_digital_twin_report.docx` or `_fr.docx`). This file is the fast technical reference.

## 1. Design Philosophy

A cardiac digital twin has three jobs that pull in different directions:
1. **Fidelity** — the model must reflect a real patient's electrophysiology closely enough to be trustworthy.
2. **Interactivity** — a clinician or student needs to change a variable (a treatment, an electrolyte, a period of stress) and see a plausible consequence in seconds, not minutes.
3. **Legibility** — the output has to be understandable to someone who isn't a signal-processing expert, which is where the 3D/WebXR visualization earns its place.

The system is organized as six layers, each solving one of these problems, so that fidelity (which needs heavy computation) doesn't block interactivity (which needs low latency). Every layer below was implemented, tested, and run end-to-end — not just planned.

---

## 2. Layer-by-Layer Breakdown

### Layer 1 — Data Acquisition
**Implemented with:** the VitalDB Arrhythmia Database (482 surgical cases, `metadata.csv` + `Annotation_file_*.csv`), plus real ECG waveforms fetched directly from VitalDB.

- Two representative patients were selected after exploring the rhythm-class distribution across all 482 cases:
  - **Case 1314** — 39F, breast surgery, 100% Normal Sinus Rhythm, 0% bad-signal-quality.
  - **Case 1738** — 57M, kidney transplant, end-stage renal disease, preop K+ 5.2 (hyperkalemic), 100% AFIB/AFL, new-onset intraoperatively.
- **Real ECG waveform:** `fetch_real_ecg.py` downloads lead-II ECG (500 Hz) via the `vitaldb` package, run **locally by the user** (the sandboxed development environment cannot reach `api.vitaldb.net` — confirmed `host_not_allowed` at the network layer). The script targets the exact time window where the beat annotations begin (`ANNOTATION_START_SEC`, e.g. 893.1s into case 1314's recording), not the start of the file — the `.vital` file contains the entire surgical case, sometimes several hours. NaN gaps are interpolated; amplitude spikes beyond ±3mV (sensor-disconnect artifacts) are clipped and reported.
- **Beat-level ground truth:** `time_second`, `beat_type`, `rhythm_label`, and signal-quality flags come directly from the annotation files — this is what drives the ODE model's timing (Layer 3) and the classifier's training labels (Layer 3).

### Layer 2 — Signal Reconstruction
**Implemented with:** `generate_twin_ecg.py`, with automatic source selection.

- **Preferred path:** if `case_{id}_real_ecg.npz` (from Layer 1) is present, it is loaded and used directly — genuine recorded signal.
- **Fallback path:** if absent, a synthetic beat template (`neurokit2`'s ECGSYN model) is stitched at the real R-peak timestamps from the annotation file. For AFib beats, the P-wave portion is flattened to reflect the loss of organized atrial depolarization.
- The source actually used is always reported explicitly (`source: "real"` or `"synthetic"` in the saved `.npz`, and printed at call time) — never silently substituted.
- **Important architectural note:** this layer feeds *visualization and validation*. The ODE model in Layer 3 is driven by beat **timing**, not by these waveform samples — see Layer 3.

### Layer 3 — Digital Twin Core
Two components, both implemented and tested:

**3a. Mechanistic model — `cardiac_ode_model.py`**
- Aliev-Panfilov two-variable ODE model of cardiac excitation (`u` = normalized transmembrane potential, `v` = recovery/repolarization gate), integrated with fixed-step RK4.
- Driven directly by real beat timestamps from the annotation files: each real beat triggers a stimulus pulse, and the model itself governs the resulting action-potential shape and recovery.
- At fast/irregular pacing (real AFib timing), the model may not fully repolarize before the next stimulus — a genuine electrophysiological phenomenon (rate-dependent restitution), reproduced directly by running the model on real data, not scripted.
- Known simplification: single-cell (0-D), not a spatial tissue model — does not capture multi-wavelet re-entry.

**3b. Diagnostic classifier — `build_features.py` + `train_classifier.py` + `rhythm_classifier.joblib`**
- Gradient Boosting classifier (Normal vs. AFib/AFL) trained on RR-interval-derived features (mean/min/max HR, RR mean/std/CV) over 20-second sliding windows.
- Training data: **459 real patients** (44,050 windows) from the full 482-case dataset — not just the two twin patients — using each window's real per-beat `rhythm_label` as ground truth.
- **Patient-level train/test split** (344 train / 115 held-out patients) to avoid leaking correlated windows between train and test.
- Performance on unseen patients: **91% accuracy, ROC-AUC 0.970**. Dominant feature: RR-interval coefficient of variation (66% importance) — statistically confirms the manual observation used throughout the project (13.2% CV for case 1314 vs. 25.1% for case 1738).
- Connected to the scenario engine (Layer 4) via the API's `/classify` endpoint, so it can score a scenario's *simulated* timing, not just recorded data. This surfaced two honest limitations: it cannot detect parameter-only interventions (e.g. hyperkalemia correction, which doesn't change timing), and it is less reliable on short/extreme synthetic windows than on real physiological data.

### Layer 4 — Scenario Simulation Engine
**Implemented with:** `scenario_engine.py` (case 1738, 5 scenarios) and `scenario_engine_normal.py` (case 1314, 4 scenarios) — 9 scenarios total, using two deliberately separated intervention mechanisms:

| Mechanism | Changes | Scenarios |
|---|---|---|
| Beat-timing | WHEN the cell is stimulated | rate control, cardioversion, untreated progression, surgical stress, vagal bradycardia, new-onset arrhythmia risk |
| Cellular parameters | HOW the cell responds | hyperkalemia correction (reverts Aliev-Panfilov excitability parameters toward normal) |

This separation is clinically meaningful: correcting case 1738's potassium doesn't fix the AFib rhythm (timing stays irregular) but does restore a fuller action-potential shape — two distinct real mechanisms, two distinguishable model outputs.

### Layer 5 — Integration & API Layer
**Implemented with:** `api.py`, a FastAPI application reusing Layers 3–4 directly (no duplicated simulation logic).

| Endpoint | Purpose |
|---|---|
| `GET /api/patients` | List twin-supported patients with metadata.csv context |
| `GET /api/patients/{case_id}/scenarios` | List available what-if scenarios |
| `GET /api/patients/{case_id}/scenarios/{scenario}/trace` | Run the ODE model on demand, return a downsampled trace + stats |
| `GET /api/patients/{case_id}/scenarios/{scenario}/classify` | Run the Layer 3 classifier on a scenario's simulated timing |
| `GET /api/patients/{case_id}/real_ecg` | Serve the real ECG waveform (Layer 1/2) if present; explicit 404 otherwise |
| `WS /ws/twin` | Live streaming trace, paced to real time; client can switch patient/scenario mid-connection |

Tested programmatically, not just visually: live `curl` requests including a 404 error case, and `TestClient` WebSocket tests including live scenario switching and two concurrent, independently-stateful client sessions.

Known simplifications: `allow_origins=["*"]` (fine for local use, not production), no caching layer (recomputes every request).

### Layer 6 — Visualization Layer
**Implemented with:** three self-contained HTML files (Three.js embedded directly in each file — no CDN dependency, avoids browser tracking-prevention blocking).

- `cardiac_twin_3d.html` — static, all data embedded, no server needed.
- `cardiac_twin_3d_live.html` — polls the REST API (`/trace`, `/classify`, `/real_ecg`).
- `cardiac_twin_3d_stream.html` — WebSocket-driven live trace (`/ws/twin`), plus REST calls for `/classify` and `/real_ecg`. Most complete version.

What's rendered:
- A stylized extruded 3D heart mesh (OrbitControls) that scales with the ODE model's `u(t)` output and shifts color (teal → coral) when RR variability exceeds a 5% demonstration threshold.
- A scrolling canvas trace of the model output, mimicking a bedside monitor.
- **Closing the loop (live/stream versions only):** a "predicted rhythm" stat card (from `/classify`, updates on every scenario change) and a second scrolling trace showing the *real* ECG waveform (from `/real_ecg`), shown alongside the model output. If no real-signal file exists server-side, this panel hides gracefully (explicit 404 handling) rather than breaking.
- **WebXR support:** an "ENTER VR" button (`THREE.VRButton`) in all three files, enabling stereoscopic immersion on a compatible headset. Requires `renderer.xr.enabled = true` and `renderer.setAnimationLoop()` in place of `requestAnimationFrame` (mandatory for XR frame sync). This is minimal but functional: no controller models, no locomotion, no shared multi-user session.

Known simplification: the heart mesh is a stylized shape, not an anatomical model. A natural extension is a licensed `.glb`/`.gltf` mesh via Three.js's `GLTFLoader` — the animation/data-binding logic would not need to change.

---

## 3. Actual Tech Stack

| Concern | Tool used |
|---|---|
| Data | VitalDB Arrhythmia Database (`metadata.csv`, `Annotation_file_*.csv`), `vitaldb` package for raw waveform |
| Signal processing | Python, `neurokit2` (ECGSYN synthesis), `numpy`, `pandas` |
| ML classifier | `scikit-learn` `GradientBoostingClassifier`, `joblib` for persistence |
| Physiological simulation | Custom Aliev-Panfilov ODE + fixed-step RK4 (pure `numpy`, no external solver) |
| Backend API | FastAPI + `uvicorn[standard]` (WebSocket support), `httpx`/`starlette` TestClient for testing |
| Storage | Flat files — `.npz` for traces/signals, `.csv` for extracted features, `.joblib` for the trained model. No database was needed at this scale. |
| Frontend/3D | Three.js r0.128 (embedded inline, not CDN-loaded), `OrbitControls`, `VRButton` (WebXR) |
| Report/docs | `docx` (npm) for the Word reports, `pptxgenjs` for the presentation |

Deliberately not used, despite being reasonable choices in the original plan: PyTorch (gradient boosting on tabular RR features was both more accurate and more interpretable for this task), PostgreSQL/TimescaleDB (flat files were sufficient at this data scale), Docker (single-machine local execution was the actual deployment target).

---

## 4. Real Build Order (what actually happened)

Unlike a top-down plan, the system was built and validated incrementally, each step tested before the next began:

1. Explored the VitalDB rhythm-class distribution, selected the two twin patients, cross-checked their RR-CV against clinical expectations.
2. Built the synthetic ECG reconstruction (Layer 2 fallback) first, since raw waveform access was initially blocked.
3. Built and validated the Aliev-Panfilov ODE model (Layer 3a) against both patients' real beat timing.
4. Extended to 9 what-if scenarios (Layer 4), validating each against expected clinical direction (HR, RR-CV).
5. Built the 3D visualization (Layer 6) — first static, then REST-polling, then WebSocket-streaming.
6. Built the FastAPI integration layer (Layer 5) connecting the existing Layer 3/4 modules.
7. Added the ML rhythm classifier (Layer 3b), trained on the full 459-patient dataset, connected it to both the API and the scenario engine for cross-validation.
8. Added WebXR support to close the "immersive visualization" gap.
9. Resolved the raw-signal network restriction by moving `fetch_real_ecg.py` to run locally (not in the sandboxed dev environment), fixed two real bugs surfaced by real data (wrong array indexing, wrong time window), and integrated real signal into both the twin pipeline and the live visualizations.

This order reflects a genuine engineering trajectory — including several real bugs (see the report's "Implementation notes" section) that only appeared when the system was actually run end-to-end outside its original build environment, not just when the code was read.

---

## 5. Known Limitations (see report Section 6 for full detail)

- Real ECG signal is limited to a 60-second window per patient (full-case `.vital` file processing time); longer windows fall back to the synthetic signal.
- The ODE model is single-cell (0-D); it does not model spatial re-entry.
- The rhythm classifier only observes RR-timing features — blind to parameter-only interventions.
- WebXR is functional but minimal — not yet a multi-user "metaverse" environment.
- The 3D heart is a stylized shape, not an anatomical mesh.
