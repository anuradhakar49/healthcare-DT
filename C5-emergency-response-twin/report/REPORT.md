# Emergency Response Twin

## A Pre-Hospital Cardiac Digital Twin in a Metaverse Hospital

**Technical Report — Digital Health Studio, August 2026**

**Group Members:** Likhita Yerra and Remi Uttejitha Allam

Code: <https://github.com/LikhitaYerra/emergency-response-twin>

---

## Abstract

Every minute of delay between a heart attack and reperfusion therapy destroys heart muscle, yet today's emergency workflow is serial: the hospital only begins preparing after the patient arrives at the door. We present **Emergency Response Twin**, a working prototype that couples a **patient digital twin** — built in real time from the ambulance ECG stream — with a **hospital operational twin** that pre-allocates ICU beds, catheterization laboratories, and staff *while the patient is still in transit*. Both twins are visualized in a shared 3D "metaverse" command center that runs in an ordinary web browser. A hybrid ECG classifier (1-D convolutional neural network plus clinical decision rules) identifies six rhythm classes from 5-second Lead-II windows; a physiological state engine forecasts 15-minute deterioration trajectories; a hospital network simulator makes accept/reserve/divert decisions from the forecast. In the canonical simulated STEMI case, the twin protocol reduced door-to-balloon time from **89 to 32 minutes (57 minutes saved, 64% reduction)**; across 200 Monte Carlo runs with randomized hospital occupancy, mean door-to-balloon fell from **85 to 32 minutes** with a 66.5% diversion rate. All results are simulation-based and are intended as a proof of concept for decision support, not as clinical evidence.

---

## 1. Introduction

### 1.1 Clinical problem

ST-elevation myocardial infarction (STEMI) is a complete blockage of a coronary artery. The definitive treatment is percutaneous coronary intervention (PCI, "balloon"), and guidelines target a **door-to-balloon (D2B) time under 90 minutes** because infarct size and mortality rise with every minute of ischemia. In current practice the phases are largely *serial*:

1. Paramedics monitor the patient in the ambulance.
2. On arrival, the emergency department triages and repeats the ECG.
3. Cardiology is paged; a cath lab and ICU bed are located.
4. Only then does the balloon go up.

The ambulance carries the single most valuable piece of information — the live ECG — but the receiving hospital typically cannot see it, cannot anticipate the patient's trajectory, and cannot reserve resources ahead of arrival. Diversion decisions (when the nearest PCI center is saturated) are made late, sometimes after the ambulance has already arrived.

### 1.2 Objectives

The project set out to demonstrate, end to end, that:

- **O1.** A patient digital twin can be initialized from a streaming pre-hospital ECG and updated continuously with vitals and rhythm classification.
- **O2.** The twin can *forecast* deterioration (VF risk, hemodynamic decline) 15 minutes ahead, early enough for the hospital to act.
- **O3.** A hospital operational twin can turn that forecast into concrete actions — reserve an ICU bed, hold a cath lab, page an interventional cardiologist, or divert to another facility — before the patient arrives.
- **O4.** Both twins can share one immersive 3D operational picture (the "metaverse hospital") viewable by paramedics and hospital staff in a browser.
- **O5.** The closed loop measurably shortens simulated time-to-reperfusion versus the standard serial protocol.

All five objectives were met in the delivered prototype.

---

## 2. Literature Review

### 2.1 Digital twins in cardiology and healthcare

The digital-twin concept — a continuously updated computational replica of a physical asset — entered medicine from industrial engineering. Corral-Acero et al. (2020) articulated the vision of the *cardiac* digital twin for precision cardiology, combining mechanistic heart models with statistical learning from patient data streams. Reviews of healthcare digital twins (e.g., Coorey et al., 2022, *npj Digital Medicine*) consistently identify two families: **patient twins** (physiology-level replicas used for prediction and therapy planning) and **process/operational twins** (replicas of clinical workflows and resources used for capacity management). Published systems almost always address one family at a time; the coupling of a *patient* twin to a *hospital operations* twin in a single closed loop — the core contribution of this project — is largely unexplored in the pre-hospital window.

### 2.2 Deep learning for ECG rhythm classification

Automatic arrhythmia detection from single-lead ECG reached cardiologist-level performance with the 34-layer 1-D convolutional network of Hannun et al. (2019, *Nature Medicine*), trained on >90,000 ambulatory recordings. Ribeiro et al. (2020, *Nature Communications*) extended this to 12-lead diagnosis at scale. These works established the 1-D CNN over raw waveform samples as the standard architecture — the approach adopted in our Module A, at a smaller scale suited to a 6-class problem and a 5-second window. Classical feature-based methods (R-R statistics, QRS morphology, ST-segment measurements; see Pan & Tompkins, 1985 for the canonical QRS detector) remain valuable for interpretability and as safety fallbacks, motivating our hybrid CNN + rules design.

Standard public data resources are the **MIT-BIH Arrhythmia Database** (Moody & Mark, 2001) and the **PhysioNet** platform (Goldberger et al., 2000); our pipeline includes an optional MIT-BIH download path for fine-tuning and external validation.

### 2.3 Pre-hospital ECG and early cath-lab activation

The clinical premise — that acting on the pre-hospital ECG saves time — is well established. Meta-analyses and registry studies of **pre-hospital 12-lead ECG transmission with early cath-lab activation** consistently report D2B reductions on the order of 15–40 minutes and improved survival (e.g., Le May et al., 2008, *NEJM*, for paramedic-referred primary PCI; American Heart Association *Mission: Lifeline* program reports). Our contribution is not the transmission itself but the *automation and extension* of what happens next: probabilistic deterioration forecasting, resource pre-allocation, and physiology-aware diversion, none of which are part of today's transmission programs.

### 2.4 Hospital capacity simulation and ambulance diversion

Emergency-department crowding and ambulance diversion have long been studied with **discrete-event and Monte Carlo simulation** (see Günal & Pidd, 2010, for a review of hospital simulation modelling). Existing diversion models optimize on travel time and static capacity; they do not incorporate a live physiological forecast of the individual incoming patient. Module C follows the standard capacity-simulation formalism (stochastic occupancy, resource reservation, nearest-feasible-facility ranking) but is driven by the twin's risk label — diverting *only* when the predicted clinical need (PCI) cannot be met at the nearest facility.

### 2.5 Metaverse and 3D operational awareness in medicine

"Medical metaverse" literature (e.g., reviews in *The Lancet Digital Health* and IEEE surveys, 2022–2024) covers surgical training, tele-presence, and patient education, mostly with VR headsets. We use the term in the lighter sense of a **shared, real-time 3D operational picture** rendered with WebGL (Three.js) in a standard browser — no headset required — closer to the "common operating picture" concept from emergency management than to consumer VR.

### 2.6 Gap addressed

In summary, prior art provides (i) accurate ECG deep learning, (ii) evidence that pre-hospital ECG use saves minutes, (iii) mature hospital capacity simulation, and (iv) 3D visualization technology. What is missing — and what this project demonstrates — is the **closed bidirectional loop**: live patient physiology driving hospital resource decisions during transport, with hospital state feeding back into routing, all visualized in one shared environment.

---

## 3. Methodology

### 3.1 System architecture

The system comprises five modules connected by an 8 Hz WebSocket tick loop:

![System architecture](../presentation/assets/architecture.png)

| Module | Role | Key code |
|---|---|---|
| **A — ECG Intelligence** | Classify rhythm from 5-s Lead-II windows; extract clinical features | `backend/app/ml/model.py`, `backend/app/modules/ecg_intelligence.py` |
| **B — Digital Twin Engine** | Maintain patient state; simulate deterioration; forecast 15-min risk | `backend/app/modules/twin_engine.py` |
| **C — Hospital Simulation** | Track ICU/cath-lab/staff capacity across 3 facilities; allocate or divert | `backend/app/modules/hospital_sim.py` |
| **D — Metaverse Environment** | 3D ambulance + hospital command floor in the browser | `frontend/src/scenes/`, `frontend/src/App.tsx` |
| **E — Integration Layer** | FastAPI + WebSocket orchestration; scenario timeline; metrics | `backend/app/simulation/loop.py`, `backend/app/main.py` |

### 3.2 Module A — ECG intelligence

**Input.** 5-second Lead-II windows sampled at 360 Hz (1,800 samples), z-normalized.

**CNN.** A compact 1-D CNN (`ECGCNN`, PyTorch): four Conv1d blocks (32 → 64 → 128 → 256 filters, kernel sizes 15/11/7/5, each with batch-norm, ReLU, max-pool), an adaptive average pool to 16 time steps, then a two-layer MLP head (4096 → 256 → 6) with dropout 0.4. Output classes: **NSR, STEMI, VT, VF, AFib, Bradycardia**.

**Rule head.** In parallel, `extract_features()` computes heart rate from R-peak detection (SciPy `find_peaks`), QRS duration, ST-segment elevation at the J-point (in mm), R-R irregularity (σ/μ of intervals), and spectral entropy. `rule_classify()` applies guideline-style thresholds (e.g., ST elevation ≥ 1 mm → STEMI; chaotic spectrum + no organized QRS → VF).

**Hybrid inference.** The final probability vector blends CNN and rule outputs, weighting the CNN when its confidence is high and falling back to rules otherwise. This guarantees sensible output even if model weights are absent — important for live demos and a common safety pattern in clinical ML.

**Training data.** A physiologically-inspired **synthetic ECG generator** (`backend/app/data/synthetic_ecg.py`) composes P-QRS-T complexes from parameterized Gaussians with rhythm-specific morphology: ST-segment ramps for STEMI, chaotic baseline for VF, wide-complex tachycardia for VT, irregular R-R with absent P-waves for AFib. Amplitude jitter, baseline wander, and noise artifacts are added for robustness. Training uses Adam on a balanced synthetic dataset; weights are saved to `models/ecg_cnn.pt` (`backend/train.py`).

### 3.3 Module B — digital twin state engine

The twin state vector is (rhythm, HR, systolic/diastolic BP, SpO₂, ST elevation, QRS duration, R-R irregularity, consciousness, minutes-from-onset). Between ticks the engine integrates scenario-specific progression laws — for evolving STEMI: ST elevation grows ≈ 0.09 mm/min, heart rate rises, blood pressure falls as the infarct extends, with stochastic noise. A **VF hazard function** grows with ischemic burden and hypotension; if triggered, the rhythm degenerates to VT/VF.

The **15-minute forecast** integrates the hazard forward from the current state, producing a risk trajectory `p(deterioration | t + Δ)` for Δ = 1…15 min and a categorical label: `stable`, `STEMI`, or `arrhythmic_emergency`. This label — not raw ECG — is what the hospital twin consumes.

![15-minute risk forecast](../presentation/assets/risk_curve.png)

### 3.4 Module C — hospital operational twin

Three synthetic facilities are modeled: *St. Mary's PCI Center* (nearest, 1 cath lab), *Riverside Heart Institute* (2 cath labs), and *County General* (no PCI). Each tracks ICU beds (total/occupied/reserved), cath-lab occupancy, and on-call cardiologists, with stochastic background occupancy.

Decision logic (`react()`): if the twin label requires PCI, facilities are ranked by (PCI capability, drive time); the first that can accept a STEMI gets the patient, and a **diversion** is declared only when the nearest facility cannot. On acceptance the twin immediately **reserves an ICU bed, holds a cath lab, and pages the interventional cardiologist** — the pre-allocation that produces the time savings. Non-PCI emergencies (e.g., unstable AFib) reserve a bed only. The allocation and new ETA flow back to the ambulance — the *bidirectional* half of the loop.

### 3.5 Module D — metaverse environment

React 18 + TypeScript + Vite frontend; Three.js via React Three Fiber. Split view: an **ambulance interior** with a beating 3D heart whose rate, color, and motion track BPM and risk, and a **hospital command floor** with a live ICU bed board (occupied / reserved / this-patient) and cath-lab hold indicator. A HUD overlays live vitals, the scrolling ECG strip, classification confidence bars, the deterioration sparkline, hospital occupancy meters, and the D2B comparison panel. Keyboard: Space = pause, R = reset.

### 3.6 Module E — integration layer

A FastAPI backend exposes REST endpoints (`GET /api/scenarios`, `POST /api/command`, `GET /api/snapshot`, `GET /api/health`) and a WebSocket (`/ws`) that streams a validated `Tick` JSON (Pydantic schemas) at 8 Hz: simulation clock, phase, narrative, patient state, ECG samples, hospital states, allocation, ambulance position/ETA, and impact metrics. The `TwinLoop` class advances a scenario timeline (collapse → dispatch → on-scene → ECG streaming → twin initialized → predicting → hospital reacting → en-route/diverted → arrival → PCI) at selectable speed (1× to 48×).

### 3.7 Evaluation protocol

- **Classifier**: accuracy and per-class confusion on a held-out synthetic test set (n = 336 windows, balanced across the 6 classes), generated with a different random seed than training.
- **Protocol impact**: paired comparison of the standard serial protocol vs. the twin protocol on the same scenario. The standard arm models sequential ED triage → repeat ECG → paging → resource search; the twin arm overlaps hospital preparation with transport. A **Monte Carlo study (n = 200)** randomizes hospital occupancy, cath-lab status, and travel times, recording D2B, FMC-to-balloon, and diversion frequency (`backend/evaluate.py`).
- **Workflow validation**: all three demo scenarios (evolving STEMI, VF arrest, unstable AFib) run end-to-end with assertion checks on phase ordering, allocation correctness, and metric computation.

---

## 4. Results

### 4.1 ECG classifier

The hybrid classifier reached **100% accuracy on the held-out synthetic test set** (n = 336; all six classes separated cleanly). This figure reflects the controlled morphology of synthetic data and is an upper bound; the realistic target on real recordings (MIT-BIH fine-tuning, planned) is ≥ 85%, in line with published single-lead results.

### 4.2 Time-to-reperfusion impact

![Door-to-balloon comparison](../presentation/assets/d2b_chart.png)

| Metric | Standard protocol | Twin protocol | Saved |
|---|---|---|---|
| Door-to-balloon (canonical STEMI) | 89 min | 32 min | **57 min (−64%)** |
| FMC-to-balloon (canonical STEMI) | 110 min | 53 min | **57 min (−52%)** |
| Door-to-balloon (Monte Carlo mean, n = 200) | 85 min | 32 min | **53 min** |
| Diversion rate (Monte Carlo) | — | 66.5% | — |

The savings come from three overlapped intervals: (1) rhythm diagnosis completed en route rather than after arrival, (2) cath lab and team activated during transport, and (3) diversion decided at the point of prediction rather than at the door of a saturated hospital.

### 4.3 Live system

Real screenshots of the running prototype (Evolving STEMI scenario, 12×):

**Command center during the acute phase** — live ECG strip, STEMI at 98% confidence, VF hazard 81%, diversion banner active:

![Live dashboard](../presentation/assets/screenshots/app_dashboard.png)

**Hospital command view** — Riverside Heart Institute's ICU bed board with the incoming patient's bed reserved before arrival:

![Hospital command](../presentation/assets/screenshots/app_hospital.png)

**Post-PCI reperfusion** — rhythm returns to normal sinus after balloon inflation; the twin reflects it in real time:

![Reperfusion](../presentation/assets/screenshots/app_reperfusion.png)

**Impact panel at loop closure** — 57 minutes saved, 51.8% FMC-to-balloon reduction, D2B 89 vs 32 min:

![Impact panel](../presentation/assets/screenshots/app_impact.png)

### 4.4 Scenario coverage

| Scenario | Twin behaviour verified |
|---|---|
| Evolving STEMI | ST trend detected → STEMI label → nearest cath lab busy → diversion to Riverside → bed + lab pre-allocated → PCI → reperfusion to NSR |
| VF arrest | Instant VF recognition → `arrhythmic_emergency` → fastest activation path |
| Unstable AFib | AFib + hypotension → ICU bed reserved, **no** cath lab held → demonstrates need-proportional allocation |

---

## 5. Discussion and Limitations

**What the prototype shows.** A single, continuously updated risk artifact (the twin forecast) is sufficient to drive concrete, early hospital actions, and the whole loop fits in commodity web technology at interactive rates.

**Limitations.**

1. **Synthetic physiology.** ECG training data and deterioration laws are simulated; classifier accuracy will drop on real, noisy recordings and must be re-validated (MIT-BIH/PTB-XL fine-tuning is scaffolded but not yet run).
2. **Simulated operations.** Hospital occupancy, travel times, and the standard-protocol baseline are modeled, not drawn from real EHR/CAD data; the 57-minute saving is a *potential*, not a measured clinical outcome.
3. **Decision support only.** The system proposes; clinicians dispose. No autonomous clinical action is intended or implied.
4. **Single-lead input.** Real pre-hospital STEMI confirmation uses 12-lead ECG; Lead II alone was chosen for demo tractability.

**Future work.** Real-data fine-tuning; integration with real hospital bed-management feeds; multi-patient/multi-ambulance load; extension of the same twin loop to stroke, trauma, and sepsis pathways; user studies with paramedics and ED staff; IEEE EMBC paper submission (draft in `paper/EMBC_draft.md`).

---

## 6. Code and Resources

### 6.1 Project repository

**https://github.com/LikhitaYerra/emergency-response-twin**

```
backend/
  app/config.py                 settings
  app/schemas.py                Pydantic message contracts
  app/data/synthetic_ecg.py     synthetic ECG generator (6 rhythms)
  app/data/physionet.py         optional MIT-BIH downloader
  app/ml/model.py               ECGCNN + feature extraction + rules
  app/modules/ecg_intelligence.py   Module A (hybrid classifier)
  app/modules/twin_engine.py    Module B (state + 15-min forecast)
  app/modules/hospital_sim.py   Module C (capacity + diversion)
  app/simulation/loop.py        Module E (TwinLoop orchestrator)
  app/main.py                   FastAPI + WebSocket server
  train.py / evaluate.py        training and Monte Carlo evaluation
frontend/
  src/App.tsx                   command-center UI
  src/useTwin.ts                WebSocket hook
  src/scenes/                   Three.js ambulance + hospital scenes
presentation/                   PPTX deck + full speaker script
paper/EMBC_draft.md             conference paper draft
report/REPORT.md                this report
scripts/dev.sh                  one-command start
```

**Run it:** `./scripts/dev.sh` → open `http://localhost:5173` → scenario *Evolving STEMI*, speed 12× → Start.

### 6.2 Third-party implementations used

| Resource | Link | Used for |
|---|---|---|
| PyTorch | https://github.com/pytorch/pytorch | 1-D CNN training/inference |
| FastAPI | https://github.com/fastapi/fastapi | REST + WebSocket backend |
| React Three Fiber | https://github.com/pmndrs/react-three-fiber | 3D scenes in React |
| Three.js | https://github.com/mrdoob/three.js | WebGL rendering |
| drei | https://github.com/pmndrs/drei | R3F helpers |
| wfdb-python | https://github.com/MIT-LCP/wfdb-python | MIT-BIH data access |
| SciPy / NumPy | https://github.com/scipy/scipy | signal processing |
| python-pptx | https://github.com/scanny/python-pptx | presentation generation |

### 6.3 Reference implementations for further study

- Stanford ML Group ECG model (Hannun et al.): https://github.com/awni/ecg
- Automatic 12-lead diagnosis (Ribeiro et al.): https://github.com/antonior92/automatic-ecg-diagnosis
- PhysioNet / MIT-BIH Arrhythmia Database: https://physionet.org/content/mitdb/1.0.0/
- PTB-XL 12-lead dataset: https://physionet.org/content/ptb-xl/1.0.3/

---

## References

1. Corral-Acero, J. et al. (2020). The "Digital Twin" to enable the vision of precision cardiology. *European Heart Journal*, 41(48), 4556–4564.
2. Coorey, G. et al. (2022). The health digital twin to tackle cardiovascular disease. *npj Digital Medicine*, 5, 126.
3. Hannun, A. Y. et al. (2019). Cardiologist-level arrhythmia detection and classification in ambulatory electrocardiograms using a deep neural network. *Nature Medicine*, 25, 65–69.
4. Ribeiro, A. H. et al. (2020). Automatic diagnosis of the 12-lead ECG using a deep neural network. *Nature Communications*, 11, 1760.
5. Pan, J., & Tompkins, W. J. (1985). A real-time QRS detection algorithm. *IEEE Transactions on Biomedical Engineering*, 32(3), 230–236.
6. Moody, G. B., & Mark, R. G. (2001). The impact of the MIT-BIH Arrhythmia Database. *IEEE Engineering in Medicine and Biology Magazine*, 20(3), 45–50.
7. Goldberger, A. L. et al. (2000). PhysioBank, PhysioToolkit, and PhysioNet. *Circulation*, 101(23), e215–e220.
8. Le May, M. R. et al. (2008). A citywide protocol for primary PCI in ST-segment elevation myocardial infarction. *New England Journal of Medicine*, 358, 231–240.
9. Günal, M. M., & Pidd, M. (2010). Discrete event simulation for performance modelling in health care: a review of the literature. *Journal of Simulation*, 4(1), 42–51.
10. O'Gara, P. T. et al. (2013). 2013 ACCF/AHA guideline for the management of ST-elevation myocardial infarction. *Circulation*, 127(4), e362–e425.
