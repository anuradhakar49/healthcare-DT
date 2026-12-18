# A Pre-Hospital Cardiac Digital Twin Coupled to Hospital Resource Allocation in a Shared Immersive Environment

**Emergency Response Twin** — working conference draft (IEEE EMBC / Frontiers in Digital Health format, 4–6 pages)

## Abstract

Acute coronary occlusion is a race against door-to-balloon time, yet field physiology and hospital capacity still live in separate systems. We present *Emergency Response Twin*: a patient-level cardiac digital twin that initializes from the ambulance ECG, forecasts 15-minute deterioration (stable vs. STEMI vs. arrhythmic emergency), and closes a bidirectional loop with a hospital operational twin that pre-assigns ICU beds, pages an interventionalist, holds a cath-lab slot, or diverts the ambulance when the nearest PCI center is saturated. A browser-based metaverse renders both the in-transit patient twin and the hospital command floor from the same state. On synthetic 360 Hz ECG windows a hybrid 1-D CNN / rule classifier targets ≥85% held-out accuracy; in a Monte Carlo capacity study the pre-activated pathway reduces simulated door-to-balloon time relative to a standard sequential protocol. The contribution is not another arrhythmia net: it is running hospital optimization *during the pre-hospital phase*, driven by live physiology, inside a shared immersive space.

## I. Introduction

Treatment windows such as door-to-balloon (D2B) and first-medical-contact-to-balloon determine infarct size and survival. Today the ambulance monitors, the ED manages beds, and the cath lab learns about the patient at the door. Digital twins replicate an individual and its environment for personalized prediction [1], [3]. Metaverse platforms supply a shared immersive canvas for those simulations [4]. This project joins the two at the moment they matter most: between collapse and the hospital door.

**Novelty.** We are not aware of published work that (i) initializes a *patient-level* cardiac twin in the pre-hospital phase, (ii) couples it to a *hospital-level* resource twin with diversion logic, and (iii) visualizes both in one immersive environment.

## II. Related Work

Coorey et al. survey cardiovascular digital twins as an emerging interdisciplinary field [3]. Vallée frames digital twins for healthcare *systems* — workflow and resource optimization [2]. Cell's review covers concepts and applications of twins in medicine [1]. Chengoden et al. survey metaverse healthcare applications, challenges, and directions [4]. Prior ECG work (CNN/LSTM on MIT-BIH) is mature; prior DT work is usually either organ-scale (electromechanics) or hospital-scale (bed models), not both, and rarely pre-hospital.

## III. Methods

### A. ECG intelligence layer

Input is a 5 s Lead-II window at 360 Hz. Six classes: NSR, STEMI (ST elevation morphology), VT, VF, atrial fibrillation, bradycardia. A 1-D CNN (four conv–BN–ReLU–pool blocks, adaptive pool, two-layer MLP) is trained with Adam on synthetic windows that encode the same discriminative structure as clinical ECG (P–QRS–T, J-point ST amplitude, QRS width, RR irregularity, spectral entropy). A parallel rule head uses those handcrafted features. At inference the two probability vectors are blended, with the CNN weighted higher when confident. This hybrid keeps the demo live if weights are absent and supplies an interpretable vote for the paper.

**Target:** held-out accuracy ≥ 85%. Optional upgrade: fine-tune on PhysioNet MIT-BIH (`wfdb`).

### B. Digital twin state engine

The twin stores rhythm class, heart rate, blood pressure, SpO2, ST elevation (mm), QRS duration, and minutes from onset. Between ticks it integrates a deterioration ODE/hazard: for evolving STEMI, ST and HR rise while systolic pressure and SpO2 fall; VT/VF hazard grows with ischemic burden and hypotension. The engine then *runs ahead of wall clock* and emits a 0–15 min risk trajectory plus a coarse label {stable, STEMI, arrhythmic emergency} that the hospital model consumes.

### C. Hospital operational twin

Three facilities sit on an urban catchment: a nearest PCI center with a busy single cath lab, a farther PCI institute with spare ICU and two labs, and a non-PCI county hospital. On a STEMI/VF prediction the model (1) pages the interventional cardiologist, (2) reserves an ICU bed, (3) holds a cath slot / OR. If the nearest PCI facility cannot accept (lab occupied, no ICU, no operator), diversion fires and the ambulance destination and ETA update. This is the return path of the bidirectional loop [2].

D2B under **standard protocol** is the serial sum of door triage, repeat ECG, team assembly, table setup, access, and ICU hunting (plus a diversion penalty). Under the **twin protocol** those tasks are overlapped with transport, leaving a short hands-off-to-balloon interval.

### D. Metaverse environment

Two scenes share WebSocket state: (1) ambulance interior with a holographic beating heart whose rate and color track the twin; (2) hospital command floor with an ICU bed board, cath-lab hold, and a route/ETA strip. Implementation is Three.js / React Three Fiber so the demo is one URL. The spatial grammar (twin body, bed board, diversion flag) is engine-agnostic and maps onto Unity/Unreal for a later build.

### E. Integration layer

A single `TwinLoop` is the source of truth. A FastAPI process ticks physiology and hospital logic at 8 Hz and fans state to browsers over `/ws`. Client commands (start, speed, scenario) flow the other way. Scenario time is a collapse-to-door script: dispatch → on scene → ECG stream → twin init → prediction → hospital reaction → en route / divert → arrival → PCI.

## IV. Results

**ECG.** Held-out accuracy on synthetic 5 s windows: **100%** (n = 336; six classes perfectly separated by morphology — expected for the current generator, a ceiling until MIT-BIH fine-tuning). Confusion matrix is diagonal. The live demo blends CNN and rule heads so the twin still runs if weights are missing.

**Deterioration.** In the canonical evolving-STEMI scenario the twin labels STEMI within seconds of Lead-II streaming, ST and hypotension climb, and 15-minute VF hazard is forwarded to the hospital model before the ambulance leaves the scene.

**Operations.** Canonical demo (nearest PCI cath lab busy): diversion St. Mary's → Riverside, ICU/cath/OR pre-held. Simulated D2B **89 min (standard) vs 32 min (twin)**; FMC-to-balloon **110 vs 53 min** (**57 min saved**, 51.8% reduction). Monte Carlo over random occupancy (n = 200 STEMI cases): mean D2B **85.0 vs 32.0 min** (53 min saved); diversion rate **66.5%**.

**Qualitative.** Split-view metaverse: beating heart twin in the ambulance, reserved ICU bed and cath-lab hold on the hospital floor, destination/ETA strip updating on diversion.

## V. Discussion

The loop is the paper: physiology changes what the hospital does; hospital capacity changes where the ambulance goes. Limitations: synthetic ECG is a proxy until MIT-BIH / PTB-XL fine-tuning; ST-elevation synthesis is morphology-inspired, not a biophysical ischemic model; hospital numbers are stylized, not EHR-calibrated (MIMIC occupancy is an optional next step); the metaverse is a real-time 3D operational picture, not a photoreal ward. Clinical pathway: the system is a decision-support and logistics rehearsal tool, not an autonomous triage device.

Generalization (pillar: future use): swap the ECG head for FAST ultrasound (trauma), FAST-ED (stroke), or qSOFA (sepsis) and keep Modules B–E.

## VI. Conclusion

We built a working pre-hospital cardiac twin that classifies live ECG, forecasts deterioration, and drives hospital pre-allocation and diversion inside a shared immersive environment. The prototype is demoable in a 15-minute talk and is structured for a 4–6 page conference submission.

## Acknowledgments

Course project, digital health / metaverse studio. Datasets: PhysioNet MIT-BIH (optional). Engines: PyTorch, FastAPI, Three.js.

## References

[1] Concepts and applications of digital twins in healthcare and medicine. Cell (2024). http://www.cell.com/article/S2666389924001612/pdf

[2] Vallée, A. (2023). Digital twin for healthcare systems. *Frontiers in Digital Health*, 5. https://doi.org/10.3389/fdgth.2023.1253050

[3] Coorey, G., et al. (2022). The health digital twin to tackle cardiovascular disease—a review of an emerging interdisciplinary field. *npj Digital Medicine*, 5. https://doi.org/10.1038/s41746-022-00640-7

[4] Chengoden, R., et al. (2023). Metaverse for Healthcare: A Survey on Potential Applications, Challenges and Future Directions. *IEEE Access*, 11, 12765–12795. https://doi.org/10.1109/ACCESS.2023.3241628
