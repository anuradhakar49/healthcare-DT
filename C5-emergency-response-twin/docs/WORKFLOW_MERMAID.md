# Emergency Response Twin — Mermaid Schemas

Rendered PNGs live in [`diagrams/`](diagrams/). Regenerate with:

```bash
python3 scripts/render_mermaid_diagrams.py
```

Copy any Mermaid block below into [mermaid.live](https://mermaid.live) to edit or export SVG.

---

## 1. System architecture (Modules A–E)

![System architecture](diagrams/01_system_architecture_modules_a_e.png)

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

---

## 2. Phase state machine (STEMI timeline)

![Phase state machine](diagrams/02_phase_state_machine_stemi_timeline.png)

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

## 3. TwinLoop tick pipeline (every 125 ms)

![TwinLoop tick pipeline](diagrams/03_twinloop_tick_pipeline_every_125_ms.png)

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

---

## 4. Module A — ECG intelligence

![Module A ECG intelligence](diagrams/04_module_a_ecg_intelligence.png)

```mermaid
flowchart LR
  IN["Input\n1,800 samples\n5 s @ 360 Hz"] --> FEAT["extract_features()\nHR, QRS, ST, RR, entropy"]
  IN --> CNN["ECGCNN (PyTorch)\n6-class softmax"]
  FEAT --> RULES["rule_classify()\nclinical thresholds"]
  CNN --> BLEND["Hybrid blend\nα=0.75 if CNN conf≥0.55\nelse α=0.45"]
  RULES --> BLEND
  BLEND --> OUT["Classification\nrhythm, confidence, probs, source"]
```

---

## 5. Module B — 15-minute forecast

![Module B forecast](diagrams/05_module_b_15_minute_forecast.png)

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

---

## 6. Module C — Hospital react() decision tree

![Module C decision tree](diagrams/06_module_c_hospital_react_decision_tree.png)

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

---

## 7. Standard vs twin protocol (D2B timeline)

![D2B timeline comparison](diagrams/07_standard_vs_twin_protocol_d2b_timeline.png)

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

---

## 8. Module D — UI rendering from Tick

![Module D UI rendering](diagrams/08_module_d_ui_rendering_from_tick.png)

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

---

## 9. End-to-end sequence (STEMI critical path)

![STEMI sequence diagram](diagrams/09_end_to_end_sequence_stemi_critical_path.png)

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

## 10. Bidirectional twin loop (summary)

![Bidirectional twin loop](diagrams/10_bidirectional_twin_loop_summary.png)

```mermaid
flowchart TB
  subgraph Ambulance["Ambulance side"]
    ECG2["ECG stream"] --> A2["Classify rhythm"]
    A2 --> B2["Forecast 15 min"]
  end

  subgraph Hospital2["Hospital side"]
    C2["Check capacity\n3 facilities"]
    C2 --> ACT["Reserve bed / cath / staff\nor DIVERT"]
  end

  B2 -->|"STEMI / emergency label"| C2
  ACT -->|"New destination + ETA"| GPS["Ambulance routing"]
  GPS --> FE2["Shared 3D command center"]

  style B2 fill:#2a9d8f,color:#fff
  style ACT fill:#e63946,color:#fff
  style FE2 fill:#457b9d,color:#fff
```
