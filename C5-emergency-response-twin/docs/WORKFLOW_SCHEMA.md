# Emergency Response Twin — Complete Workflow Schema

**Group:** Likhita Yerra · Remi Uttejitha Allam  
**Version:** prototype v0.1 · August 2026

This document is the authoritative end-to-end schema: phases, modules, decisions, data contracts, and timing. It maps directly to the running code in `backend/app/simulation/loop.py`.

---

## 1. System overview

```mermaid
flowchart LR
  subgraph PreHospital["Pre-hospital (Ambulance)"]
    ECG["Live Lead-II ECG\n360 Hz · 5 s windows"]
    A["Module A\nECG Intelligence"]
    B["Module B\nPatient Digital Twin"]
  end

  subgraph Integration["Module E — Integration"]
    TL["TwinLoop\n8 Hz tick"]
    WS["WebSocket /ws"]
  end

  subgraph Hospital["Hospital network"]
    C["Module C\nOperational Twin"]
    H1["St. Mary's PCI"]
    H2["Riverside Heart"]
    H3["County General"]
  end

  subgraph UI["Module D — Metaverse UI"]
    FE["React + Three.js\nCommand center"]
  end

  ECG --> A --> B
  B -->|"risk_label, risk_score"| C
  C -->|"destination, ETA, allocation"| TL
  TL --> WS --> FE
  C --> H1 & H2 & H3
  TL -->|"Tick JSON"| WS
```

**Closed loop (bidirectional):**

| Direction | Payload | Effect |
|-----------|---------|--------|
| Patient → Hospital | `deterioration.label`, `risk_score` | Reserve bed, hold cath lab, page cardiologist, or divert |
| Hospital → Ambulance | `allocation`, `ambulance.destination_*`, `eta_min` | Route ambulance to prepared facility |

---

## 2. Master timeline (canonical STEMI scenario)

Simulation clock runs at selectable speed (default **12×**). One full run = **2,160 simulated seconds (36 min)**.

| Sim time | Wall @ 12× | Phase | Narrative | System triggers |
|----------|------------|-------|-----------|-----------------|
| T+0:00 | 0:00 | `collapse` | Witnessed collapse. Bystander CPR. Clock starts. | Session idle; twin holds baseline |
| T+1:30 | 0:08 | `dispatch` | 911 dispatch. ALS ambulance rolling. | Timeline advances only |
| T+6:00 | 0:30 | `on_scene` | Crew on scene. Monitor attached. | Twin `step()` begins (after dispatch) |
| T+7:00 | 0:35 | `ecg_streaming` | Live ECG stream. Twin ingesting Lead II. | **ECG generation + Module A analysis starts** (sim ≥ 420 s) |
| T+8:00 | 0:40 | `twin_initialized` | Cardiac twin initialized — baseline vitals + rhythm class. | Classification visible; vitals updating |
| T+9:00 | 0:45 | `predicting` | 15-minute deterioration trajectory computed. | **Module B `predict()` active** |
| T+10:20 | 0:52 | `hospital_reacting` | Hospital twin reacting: bed, cath lab, cardiologist. | **Module C `react()` from sim ≥ 540 s** |
| T+13:00 | 1:05 | `en_route` | En route. Destination locked. PCI team activating. | Ambulance interpolates scene → hospital (780–1680 s) |
| T+13:00+ | 1:05+ | `diverted` *(if applicable)* | Diverted to alternate PCI center. | Set when St. Mary's cath lab busy → Riverside |
| T+28:00 | 2:20 | `arrival` | Doors. Pre-allocated ICU + cath lab. Hands-off. | `hospitals.on_arrival()` — reserved bed → occupied |
| T+32:00 | 2:40 | `pci` | Wire crossing. Balloon inflation. Reperfusion. | STEMI rhythm → NSR; ST resolves |
| T+36:00 | 3:00 | `complete` | Loop closed. Door-to-balloon recorded. | Simulation stops; metrics frozen |

```mermaid
stateDiagram-v2
  [*] --> collapse
  collapse --> dispatch
  dispatch --> on_scene
  on_scene --> ecg_streaming
  ecg_streaming --> twin_initialized
  twin_initialized --> predicting
  predicting --> hospital_reacting
  hospital_reacting --> en_route
  en_route --> diverted: nearest PCI full
  en_route --> arrival: direct route
  diverted --> arrival
  arrival --> pci
  pci --> complete
  complete --> [*]
```

---

## 3. TwinLoop — single tick pipeline (8 Hz)

Every **125 ms** wall time (8 ticks/s), `TwinLoop.tick(wall_dt)` executes this ordered pipeline:

```mermaid
flowchart TD
  START([tick wall_dt]) --> ADV["1. timeline.advance(wall_dt × speed)"]
  ADV --> STEP{"phase ∉ collapse/dispatch?"}
  STEP -->|yes| TWIN_STEP["2. twin.step(sim_dt, phase)"]
  STEP -->|no| ECG
  TWIN_STEP --> ECG{"sim_time ≥ 420 s?"}
  ECG -->|yes, new bucket| GEN["3. generate_ecg(true_rhythm)"]
  GEN --> ANALYZE["4. ecg.analyze → Classification + features"]
  ECG -->|cached bucket| CACHE["Use cached waveform + cls"]
  ECG -->|no| ZERO["Empty waveform; cls = NSR 0%"]
  ANALYZE --> PCI_CHECK
  CACHE --> PCI_CHECK
  ZERO --> PCI_CHECK{"phase ∈ pci/complete\nand STEMI?"}
  PCI_CHECK -->|yes| NSR["Force NSR 90% (reperfusion)"]
  PCI_CHECK -->|no| PRED
  NSR --> PRED["5. twin.predict(cls, feats) → Deterioration"]
  PRED --> SNAP["6. twin.snapshot → PatientState"]
  SNAP --> AMB["7. _ambulance_pose() → lat/lon/heading"]
  AMB --> HOSP{"sim_time ≥ 540 s?"}
  HOSP -->|yes| REACT["8. hospitals.react(label, risk, amb_pos)"]
  HOSP -->|no| REACT_STABLE["react(stable, 0.1) — no pre-alloc yet"]
  REACT --> ARR
  REACT_STABLE --> ARR{"sim_time ≥ 1680 s\nand not handled?"}
  ARR -->|yes| ON_ARR["9. hospitals.on_arrival()"]
  ARR -->|no| MET
  ON_ARR --> MET["10. _metrics() → ImpactMetrics"]
  MET --> OUT(["11. assemble Tick JSON → broadcast"])
```

**Key timing gates in code:**

| Gate | Sim seconds | What unlocks |
|------|-------------|--------------|
| ECG streaming | ≥ 420 | Synthetic Lead-II + Module A |
| Hospital react | ≥ 540 | Module C pre-allocation / diversion |
| Ambulance motion | ≥ 780 | GPS lerp toward destination |
| Arrival | ≥ 1680 | Bed reserved → occupied; ETA = 0 |

---

## 4. Module A — ECG intelligence workflow

```mermaid
flowchart LR
  IN["Input\n1,800 samples\n5 s @ 360 Hz"] --> FEAT["extract_features()\nHR, QRS, ST, RR, entropy"]
  IN --> CNN["ECGCNN (PyTorch)\n6-class softmax"]
  FEAT --> RULES["rule_classify()\nclinical thresholds"]
  CNN --> BLEND["Hybrid blend\nα=0.75 if CNN conf≥0.55\nelse α=0.45"]
  RULES --> BLEND
  BLEND --> OUT["Classification\nrhythm, confidence, probs, source"]
```

| Output class | Clinical meaning | Downstream effect |
|--------------|------------------|-------------------|
| `NSR` | Normal sinus | Stable label unless high risk score |
| `STEMI` | ST-elevation MI | `label=STEMI` → PCI pathway |
| `VT` / `VF` | Lethal arrhythmia | `label=arrhythmic_emergency` → fastest PCI |
| `AFIB` | Atrial fibrillation | Bed-only if unstable (high risk) |
| `BRADY` | Bradycardia | Stable unless combined vitals |

**Files:** `backend/app/modules/ecg_intelligence.py`, `backend/app/ml/model.py`

---

## 5. Module B — patient digital twin workflow

### 5.1 Internal state vector

| Field | Unit | Source |
|-------|------|--------|
| `true_rhythm` | enum | Scenario seed (ground truth for ECG gen) |
| `st_mm` | mm | Simulated ischemia progression |
| `hr`, `bp_sys`, `bp_dia`, `spo2` | vitals | ODE / hazard model in `step()` |
| `qrs_ms`, `irregular` | morphology | Rhythm-specific |
| `minutes_from_onset` | min | Accumulated sim time |

### 5.2 Physiology step (STEMI path)

```
each tick (when phase active):
  ST  ← clip(1.4 + 0.09×minutes + noise, 1.2–6.0)
  HR  ← clip(90 + 0.7×minutes + noise, 70–140)
  BP  ← falls ~0.55 sys / 0.25 dia per minute
  SpO₂ ← slowly declines
  VF hazard ← f(ST elevation, hypotension, time since onset)
  if hazard triggers AND minutes > 48 → degenerate to VT (optional)
```

### 5.3 Fifteen-minute forecast (`predict`)

```mermaid
flowchart TD
  CLS["Classification probs"] --> PSTEMI["p_stemi"]
  FEAT["ST elevation features"] --> PSTEMI
  HAZ["VF hazard function"] --> PVF["p_vf_15min"]
  CLS --> PARR["p_arrhythmia"]
  PSTEMI & PVF & PARR --> RISK["risk_score"]
  RISK --> LABEL{"Decision"}
  LABEL -->|VF/VT| EMERG["arrhythmic_emergency"]
  LABEL -->|STEMI or p_stemi>0.55| STEMI_L["STEMI"]
  LABEL -->|else| STABLE["stable"]
  RISK --> TRAJ["trajectory[0..15 min]\n6 points every 3 min"]
```

**Output consumed by Module C:** `deterioration.label` and `deterioration.risk_score`

**Files:** `backend/app/modules/twin_engine.py`

---

## 6. Module C — hospital operational twin workflow

### 6.1 Facility inventory (demo network)

| Hospital | PCI | ICU (occ/total) | Cath labs (busy/total) | Demo role |
|----------|-----|-----------------|------------------------|-----------|
| St. Mary's PCI Center | Yes | 7/8 | 1/1 **BUSY** | Nearest — triggers diversion |
| Riverside Heart Institute | Yes | 6/12 | 0/2 | **Accepts** diverted STEMI |
| County General | No | 11/16 | 0/0 | Non-PCI fallback |

### 6.2 `react()` decision tree

```mermaid
flowchart TD
  IN["react(risk_label, risk_score, amb_lat, amb_lon)"] --> NEED_PCI{"label ∈ {STEMI,\narrhythmic_emergency}?"}
  NEED_PCI -->|yes| RANK_PCI["Rank facilities:\n1. PCI capable first\n2. shortest drive time"]
  RANK_PCI --> LOOP["For each in rank:\ncan_accept_stemi()?"]
  LOOP -->|first OK| CHOOSE["chosen = facility"]
  LOOP -->|nearest fails| DIV["diverted = true\nlog reason"]
  NEED_PCI -->|no| NEED_BED{"risk_score ≥ 0.5?"}
  NEED_BED -->|yes| BED["Reserve nearest ICU bed\n(no cath lab)"]
  NEED_BED -->|no| NEAREST["Default nearest facility"]
  CHOOSE --> PAGE{"needs_pci and\nnot paged?"}
  PAGE -->|yes| PAGE_DR["PAGE cardiologist"]
  CHOOSE --> RES{"needs_pci and\ncan accept?"}
  RES -->|yes| HOLD["icu_reserved += 1\nor_held = true\ncath_busy += 1"]
  HOLD --> ALLOC["Return Allocation:\nbed_id, cath_lab_id,\ncardiologist, status"]
```

### 6.3 `can_accept_stemi()` checks (all must pass)

1. `pci_capable == true`
2. `cath_free > 0` (cath lab not fully occupied)
3. `icu_free > 0` (bed available for post-PCI recovery)
4. `cardiologists > 0` (interventionalist on duty)

### 6.4 Arrival handoff

At sim ≥ 1680 s, `on_arrival()`:
- `icu_reserved -= 1`, `icu_occupied += 1`
- Event: `"ARRIVAL — {hospital} bed occupied, PCI team in lab"`

**Files:** `backend/app/modules/hospital_sim.py`

---

## 7. Standard vs twin protocol (time schema)

```mermaid
gantt
    title Door-to-balloon timeline comparison (minutes)
    dateFormat X
    axisFormat %s min

    section Standard (89 min D2B)
    Transport (hidden)           :done, 0, 15
    ED triage                    :active, 15, 23
    Repeat ECG                   :active, 23, 30
    Page cardiology              :active, 30, 48
    Find cath lab + ICU          :active, 48, 70
    Access + wire + balloon      :active, 70, 89

    section Twin protocol (32 min D2B)
    Transport + parallel prep    :crit, 0, 15
    ECG read en route (done)     :done, 7, 15
    Team + lab ready on arrival  :done, 9, 15
    Arrival to balloon           :crit, 15, 32
```

| Interval | Standard protocol | Twin protocol | Overlap saved |
|----------|-------------------|---------------|---------------|
| FMC → scene | ~6 min | ~6 min | — |
| Scene → hospital | ~15 min transport | ~15 min transport | Diagnosis + prep **during** transport |
| Door → balloon | ~89 min (triage→ECG→page→lab→wire) | ~32 min (team waiting, bed held) | **~57 min** |

**Metrics computed in:** `TwinLoop._metrics()` · `HospitalNetwork.door_to_balloon(standard=False)`

---

## 8. Tick JSON — complete data schema

Root object broadcast every 125 ms on `WebSocket /ws`:

```
Tick
├── sim_time_s          float     simulated clock (seconds)
├── wall_dt_s           float     real elapsed since last tick
├── phase               Phase     current timeline phase
├── speed               float     time multiplier (1–48)
├── running             bool
├── scenario_id         string    stemi | vf_arrest | unstable_afib
├── scenario_title      string
├── narrative           string    human-readable beat text
├── patient             PatientState
│   ├── rhythm          Rhythm
│   ├── heart_rate, spo2, bp_sys, bp_dia
│   ├── st_elevation_mm, qrs_ms, rr_irregularity
│   ├── consciousness   string
│   ├── risk_score      float
│   ├── classification  Classification
│   │   ├── rhythm, confidence, probs{}, source
│   └── deterioration   Deterioration
│       ├── p_stemi, p_arrhythmia, p_vf_15min, p_worsening
│       ├── risk_score, label
│       ├── trajectory[]   (6 points)
│       └── minutes_ahead[] (0,3,6,9,12,15)
├── ecg[]               float[]   downsampled waveform (fs/3)
├── ecg_fs              int
├── ambulance           AmbulanceState
│   ├── lat, lon, heading_deg, speed_kmh
│   ├── eta_min, destination_id, destination_name
│   └── diverted        bool
├── hospitals[]         HospitalState[]  (×3 facilities)
├── allocation          Allocation
│   ├── hospital_id, hospital_name
│   ├── bed_id, cath_lab_id, cardiologist
│   ├── or_held, diverted, diversion_from, diversion_reason
│   └── status          string
├── metrics             ImpactMetrics
│   ├── door_to_balloon_standard_min / _twin_min
│   ├── fmc_to_balloon_standard_min / _twin_min
│   ├── minutes_saved, reduction_pct
│   └── diversion_count
├── events[]            string[]  (last 12 log lines)
└── extras
    ├── progress        float 0–1
    ├── cnn_ready       bool
    ├── beats[]         full timeline definition
    └── true_rhythm     ground-truth rhythm
```

**Schema source:** `backend/app/schemas.py`

---

## 9. Frontend ↔ backend command schema

### 9.1 REST

| Method | Path | Body | Effect |
|--------|------|------|--------|
| GET | `/api/health` | — | `{ ok, cnn_ready }` |
| GET | `/api/scenarios` | — | Scenario catalog |
| GET | `/api/snapshot` | — | One Tick (no time advance) |
| POST | `/api/command` | `ClientCommand` | start / pause / resume / reset / set_speed / scenario |

### 9.2 WebSocket

| Direction | Payload |
|-----------|---------|
| Server → client | Full `Tick` JSON @ 8 Hz |
| Client → server | `{ "action": "start" \| "pause" \| "resume" \| "reset" \| "set_speed" \| "scenario", "speed"?: number, "scenario_id"?: string }` |

**Frontend hook:** `frontend/src/useTwin.ts`

---

## 10. Scenario variants

| Scenario ID | Initial rhythm | Hospital needs | Expected pathway |
|-------------|----------------|----------------|------------------|
| `stemi` | Evolving STEMI | PCI + ICU + cath | Divert St. Mary's → Riverside; full D2B savings |
| `vf_arrest` | VF (immediate) | PCI emergency | Fastest activation; `arrhythmic_emergency` |
| `unstable_afib` | AFib + hypotension | ICU bed only | Bed reserved; **no** cath lab hold |

Each scenario resets: `DigitalTwinEngine.reset_scenario(kind)` + fresh `HospitalNetwork`.

---

## 11. UI rendering workflow (Module D)

```mermaid
flowchart TD
  TICK["Tick received"] --> HUD["HUD overlay\nphase, timer, narrative, banner"]
  TICK --> ECG_UI["ECG strip chart\nLead II scrolling"]
  TICK --> VITALS["Vital cards\nHR BP SpO₂ ST"]
  TICK --> RISK["Deterioration sparkline\n15-min VF hazard"]
  TICK --> HOSP_CARDS["Hospital occupancy meters\nACCEPT / DIVERT / NO PCI"]
  TICK --> METRICS["D2B comparison bars\nminutes saved"]
  TICK --> SCENE{"view mode"}
  SCENE -->|split/ambulance| HEART["3D heart mesh\nBPM + risk color"]
  SCENE -->|split/hospital| BEDS["3D bed board\noccupied / reserved / this patient"]
```

**Keyboard:** Space = pause/resume · R = reset

---

## 12. End-to-end sequence (STEMI demo — critical path)

```mermaid
sequenceDiagram
  participant User
  participant UI as Module D (Browser)
  participant WS as WebSocket
  participant TL as TwinLoop
  participant A as Module A (ECG)
  participant B as Module B (Twin)
  participant C as Module C (Hospital)

  User->>UI: Start · Evolving STEMI · 12×
  UI->>WS: { action: scenario, scenario_id: stemi }
  WS->>TL: command(scenario)
  loop Every 125 ms
    TL->>TL: timeline.advance()
    TL->>B: step() [after on_scene]
    alt sim_time ≥ 420s
      TL->>A: analyze(ECG window)
      A-->>TL: Classification
    end
    TL->>B: predict(cls) → Deterioration
    alt sim_time ≥ 540s
      TL->>C: react(label, risk, GPS)
      C-->>TL: Allocation + diversion
    end
    TL-->>WS: Tick JSON
    WS-->>UI: render HUD + 3D
  end
  Note over C: T+9min St. Mary's busy → divert Riverside
  Note over C: T+28min arrival → bed occupied
  Note over TL: T+32min PCI → NSR reperfusion
  Note over UI: D2B panel: 89 → 32 min
```

---

## 13. File map (implementation reference)

| Concern | Primary file |
|---------|--------------|
| Timeline phases | `backend/app/simulation/timeline.py` |
| Orchestration | `backend/app/simulation/loop.py` |
| ECG AI | `backend/app/modules/ecg_intelligence.py` |
| Patient twin | `backend/app/modules/twin_engine.py` |
| Hospital twin | `backend/app/modules/hospital_sim.py` |
| API + WebSocket | `backend/app/main.py` |
| Data contracts | `backend/app/schemas.py` |
| UI | `frontend/src/App.tsx`, `frontend/src/scenes/` |

---

## 14. Quick reference — one sentence per module

| Module | Workflow role |
|--------|---------------|
| **A** | Turns 5 seconds of ECG into a rhythm label + confidence |
| **B** | Maintains live vitals and forecasts the next 15 minutes |
| **C** | Turns the forecast into bed/lab/staff actions and routing |
| **D** | Shows both twins in a shared 3D command center |
| **E** | Runs the 8 Hz loop and ships one `Tick` to all clients |

**The core innovation:** Module C acts on Module B's forecast **during** Module D's transport phase, instead of waiting for physical arrival.
