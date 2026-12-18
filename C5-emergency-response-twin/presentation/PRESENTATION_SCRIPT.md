# Emergency Response Twin — Presentation Script

Read this while presenting, or print it and keep it beside you.  
Slides are numbered to match **Emergency_Response_Twin.pptx** (21 slides).

**Before you start:** run `./scripts/dev.sh` and open http://localhost:5173 so the live demo is ready.

---

## Slide 1 — Title

Good [morning/afternoon]. My project is called **Emergency Response Twin**.

We built a system that reads the patient’s ECG in the ambulance, predicts how they will deteriorate, and tells the hospital to prepare a bed and cath lab **before** the patient arrives — all shown in a 3D command center in the browser.

The flow is: live ECG → AI twin → hospital pre-allocation → 3D visualization.

---

## Slide 2 — Agenda

Here’s what I’ll cover today.

First, the **clinical background** — what STEMI is, why door-to-balloon time matters, and why minutes count.

Then the **gap** — ambulance and hospital systems don’t share information during transport.

Next, **our solution** — a patient twin, a hospital twin, and a metaverse-style UI.

I’ll walk through the **technical modules A through E** — the ECG AI, twin engine, hospital simulation, 3D front end, and API.

Then a **live demo cheat sheet**, our **results** — including 57 minutes saved in simulation — and a **glossary** for questions.

Slides 3 to 5 are in plain language. Slides 9 to 14 are technical backup if someone asks deep questions. Slide 18 is your demo script. Slide 19 is for Q&A.

---

## Slide 3 — Clinical Context

Before the tech, a few medical terms.

**STEMI** is a serious heart attack — ST elevation on the ECG means a blocked coronary artery. The patient needs urgent **PCI**, a catheter procedure where a balloon opens the artery.

**ECG** is the electrical trace of the heart; paramedics attach the monitor in the ambulance.

**Door-to-balloon** is the time from hospital arrival to balloon inflation — guidelines say under 90 minutes.

**FMC-to-balloon** is the full chain from first paramedic contact to balloon — that’s the metric we care about most.

Why does this matter? **Heart muscle dies every minute** the artery stays blocked.

Today, the hospital usually only starts preparing **after** the patient arrives.

Our idea: the hospital starts preparing **during the ambulance ride**.

We want to **overlap transport time with hospital prep** so door-to-balloon gets shorter.

STEMI is the most time-critical heart emergency. The ECG tells us it’s happening — often by minute seven. PCI is the cure. Our project asks: **what if the hospital knew at minute seven instead of minute forty?**

---

## Slide 4 — Problem

Here’s how the standard workflow works today — and it’s **serial**, not parallel.

Step one: the ambulance monitors the patient alone.  
Step two: patient arrives and goes through ED triage.  
Step three: repeat ECG at the hospital.  
Step four: call the cardiology team.  
Step five: find a free cath lab and ICU bed.  
Step six: finally, balloon inflation.

In our simulation, that adds up to about **89 minutes** door-to-balloon.

The problems are: the ambulance has the ECG but the hospital can’t see it live. The nearest PCI center may have a **busy cath lab**. Diversion often happens **late**, after arrival. There’s no prediction of deterioration en route. And paramedics and hospital staff don’t share one visual picture.

The ambulance may already know it’s STEMI at minute seven — but the hospital still runs steps two through five **after** arrival. That’s why we see 89 minutes in our model.

---

## Slide 5 — What Is a Digital Twin?

A **digital twin** is a live computer model that mirrors something real and can predict the future.

The **patient twin** is a software copy of one patient, built from live ECG and vitals. It updates heart rate, blood pressure, ST elevation, and SpO₂. It predicts the next 15 minutes — will they go into VF? Will blood pressure crash? Think of it as a **virtual patient running ahead of real time**.

The **hospital twin** is a software copy of **hospital resources** — ICU beds, cath labs, staff on call. It decides whether to accept the patient, reserve a bed, hold a cath lab, or **divert** the ambulance. Think of it as a **live capacity dashboard** for the whole network.

The **metaverse** piece — in our project — is a **3D browser view of both twins** so paramedics and hospital staff see the same picture.

Analogy: it’s like a **flight simulator for a patient and a hospital**. The patient twin is fed by the ECG. The hospital twin is fed by bed occupancy. We connect them so the hospital reacts to patient risk in real time.

---

## Slide 6 — Solution

This is the core of what we built: **Emergency Response Twin**.

**Module B — Patient twin:** reads the ECG, classifies rhythm, and forecasts a 15-minute risk trajectory.

**Module C — Hospital twin:** reserves ICU beds, holds the cath lab, pages the cardiologist, and diverts if the nearest hospital is full.

**Module D — Metaverse UI:** shows a 3D heart in the ambulance and a hospital bed board in one browser tab.

The loop is **bidirectional**. Patient risk drives hospital action. Hospital capacity drives ambulance routing and ETA.

This is **not** just another ECG classifier. The contribution is **hospital optimization during the pre-hospital phase**.

If St. Mary’s cath lab is busy, the ambulance is **rerouted to Riverside automatically** — that’s the key demo moment.

---

## Slide 7 — Architecture

We have **five modules plus an integration layer**.

**Module A — ECG Intelligence:** a 1-D CNN plus rules classify six rhythms from a five-second Lead-II strip at 360 Hz.

**Module B — Digital Twin Engine:** maintains vitals, simulates deterioration, outputs a 15-minute risk forecast.

**Module C — Hospital Simulation:** models three hospitals, allocates beds and labs, runs diversion logic.

**Module D — Metaverse:** React and Three.js render the ambulance scene and hospital command floor.

**Module E — Integration:** FastAPI and WebSocket at 8 Hz; the TwinLoop orchestrates the full collapse-to-PCI timeline.

Follow the diagram left to right. Module E is the Python server ticking eight times per second.

Code lives in `ecg_intelligence.py`, `twin_engine.py`, `hospital_sim.py`, `frontend/src/scenes/`, and `simulation/loop.py`.

---

## Slide 8 — Module A (ECG Intelligence)

Module A is how we **read the heart monitor**.

We take **five seconds of Lead-II ECG at 360 Hz** — that’s 1,800 samples — and classify into six rhythms: normal sinus, STEMI, VT, VF, atrial fibrillation, and bradycardia.

A **1-D convolutional neural network** in PyTorch learns waveform patterns. A parallel **rule head** checks ST elevation, QRS width, and beat irregularity. We **blend** CNN and rules so the demo still works even if model weights are missing.

On our held-out synthetic test set we see **100% accuracy** on 336 windows — real-world fine-tuning on MIT-BIH is the next step.

What to say simply: *“We feed five seconds of ECG into a neural network. It outputs STEMI with high confidence. Rules double-check: is the ST segment elevated? Is the QRS wide?”*

Training uses synthetic ECG that mimics real P-QRS-T morphology. Training code is in `backend/train.py`; the model is in `backend/app/ml/model.py`.

If someone asks technically: four conv blocks, adaptive pooling, MLP classifier. Optional MIT-BIH fine-tune via WFDB.

---

## Slide 9 — Module A Technical (backup slide)

Use this slide **only if someone asks deep ML questions**.

The CNN has four Conv1d blocks — 32, 64, 128, 256 filters — batch norm, ReLU, pooling, then a two-layer MLP to six classes. We train with Adam on synthetic windows and save weights to `models/ecg_cnn.pt`.

The rule head extracts heart rate from R-R peaks, QRS duration, ST elevation at the J-point, RR irregularity, and spectral entropy. A rule classifier applies clinical thresholds.

At inference we **blend CNN softmax and rule probabilities**.

Why hybrid? **Reliability plus explainability** — the CNN finds patterns; the rules give clinicians something interpretable.

Target on real data: at least **85%** accuracy after MIT-BIH fine-tuning.

---

## Slide 10 — Module B (Digital Twin Engine)

Module B is the **patient digital twin engine**.

It tracks rhythm, heart rate, blood pressure, SpO₂, ST elevation in millimeters, and QRS duration.

Between each tick it **simulates deterioration** — for STEMI, ST and heart rate rise while blood pressure and SpO₂ fall as ischemia progresses.

It outputs a **15-minute risk trajectory** and a coarse label: stable, STEMI, or arrhythmic emergency. That forecast goes to the hospital **before the ambulance leaves the scene**.

What to say: *“Once STEMI is detected, the twin simulates the next fifteen minutes. Will the patient crash? Go into VF? The hospital gets this forecast during transport — not at the door.”*

Implementation is in `backend/app/modules/twin_engine.py`. VF hazard grows with ischemic burden and hypotension. Updates run at 8 Hz over WebSocket.

Important: the twin is **not** just displaying numbers — it **forward-simulates**. The hospital model uses the label to choose PCI versus ICU-only pathways.

---

## Slide 11 — Module C (Hospital Twin)

Module C is the **hospital operational twin**.

We model **three hospitals**. St. Mary’s is the nearest PCI center but in our demo its **single cath lab is busy**. Riverside is farther but has spare capacity. County General is non-PCI — ICU only.

When the twin predicts STEMI or VF, the system **pages the cardiologist, reserves an ICU bed, and holds a cath lab slot**.

If the nearest PCI center **cannot accept** the case, **diversion** fires — the ambulance destination and ETA update.

Demo story: St. Mary’s is full, so the system sends the patient to **Riverside** with a new ETA. Without our system, the ambulance would drive to St. Mary’s first and only then discover the delay.

Code is in `hospital_sim.py`. Distance and ETA use a haversine formula on GPS coordinates.

Twin protocol **overlaps** triage and team assembly with transport — that’s how we get door-to-balloon from **89 minutes down to 32** in simulation.

---

## Slide 12 — Module E (Integration)

Module E is how everything **connects**.

The backend is **Python, FastAPI, and Uvicorn**. The **TwinLoop** class in `loop.py` is the single source of truth.

Every tick at **8 Hz** it runs: ECG analysis → twin step → hospital reaction → build a JSON **Tick** object.

REST endpoints: list scenarios, send commands like start, pause, reset, and set speed, and get a snapshot.

The **WebSocket at `/ws`** streams each Tick to every connected browser.

Each Tick includes simulation time and phase, patient rhythm and vitals, classification and deterioration, the ECG waveform array, hospital occupancy, bed and lab allocation, ambulance GPS and ETA, and **door-to-balloon metrics**.

The React front end connects through `useTwin.ts`. Vite proxies WebSocket to port 8000.

Commands flow **browser to server**; state flows **server to browser**.

---

## Slide 13 — Module D (Metaverse UI)

Module D is the **3D command center** — our metaverse layer.

Built with **React, TypeScript, Vite, Three.js, and React Three Fiber**.

The **ambulance view** shows a 3D beating heart whose rate and color track risk.

The **hospital view** shows an ICU bed board and cath lab hold indicator.

The HUD shows vitals, a live ECG strip, and door-to-balloon comparison bars.

You can switch split view, ambulance-only, or hospital-only. Space bar pauses; R resets.

Important for audience: **metaverse here does not mean VR headsets**. It’s a **shared 3D operational picture in the browser**. The heart turns red when risk is critical. A bed **lights up** when reserved.

Open at **localhost:5173**.

---

## Slide 14 — Live System Screenshots

What you see here are **real screenshots of the running system** — not mockups.

**Top left:** the command center during the STEMI phase — live ECG strip, the classifier reading **STEMI at 98%**, vitals updating, and the 15-minute VF hazard at 81%.

**Top right:** the hospital command view — Riverside Heart Institute with the ICU bed board; the reserved bed is highlighted **before the ambulance arrives**.

**Bottom left:** after balloon inflation the rhythm returns to **normal sinus** — the twin shows reperfusion in real time.

**Bottom right:** the impact panel at the end of the run — **57 minutes saved**, a 51.8% reduction, door-to-balloon 89 versus 32 minutes.

If anyone doubts the system is real, this slide is the proof.

---

## Slide 15 — Tech Stack

Quick technology summary.

**Backend and ML:** Python 3.12, FastAPI, Uvicorn, PyTorch 1-D CNN, NumPy, SciPy, scikit-learn, Pydantic, synthetic ECG at 360 Hz.

**Frontend and 3D:** React 18, TypeScript, Vite, Three.js, React Three Fiber, WebSocket hook, dark command-center UI.

**Evaluation and deploy:** `train.py` saves `models/ecg_cnn.pt`; `evaluate.py` runs Monte Carlo door-to-balloon comparisons; `./scripts/dev.sh` starts everything in one command; optional MIT-BIH download via WFDB.

**To run the demo:** `./scripts/dev.sh` → open localhost:5173 → select Evolving STEMI at 12× speed → press Start.

Run this **before** you enter the presentation room.

---

## Slide 16 — Workflow Timeline

Here’s the **story of the demo** — 36 simulated minutes compressed to about three minutes at 12× speed.

**T+0 — Collapse:** patient goes down; 911 is called.  
**T+7 — ECG and twin:** Lead II streams; STEMI is detected; twin initializes.  
**T+8 — Hospital:** St. Mary’s is busy → divert to Riverside; bed reserved.  
**T+10 — En route:** ambulance heads to Riverside; ETA updates on screen.  
**T+36 — PCI:** arrival and balloon; metrics panel shows 89 versus 32 minutes.

The **key moment** is T+7 to T+8: ECG streams, rhythm goes to STEMI, diversion banner appears, hospital bed lights up.

When demoing, point at the **clock**, the **phase pill**, the **diversion banner**, and the **D2B panel** at the end.

---

## Slide 17 — Results

Here are the **numbers**.

In our canonical STEMI demo: door-to-balloon drops from **89 minutes to 32 minutes** — **57 minutes saved**, a 64% reduction. FMC-to-balloon goes from 110 to 53 minutes.

Monte Carlo over 200 random hospital occupancies: mean door-to-balloon **85 to 32 minutes**. Diversion happens in about **66.5%** of cases.

ECG classifier: **100%** held-out accuracy on synthetic data.

Lead with: **“Fifty-seven minutes saved.”** That’s the headline.

If asked **“Are these real clinical results?”** — be honest: these are **simulation results** from our hospital capacity model, not a clinical trial. They show **potential** time savings if pre-hospital activation were used. ECG numbers are on synthetic test data; we’d fine-tune on MIT-BIH next.

---

## Slide 18 — Scenarios

We built **three clinical pathways**.

**Evolving STEMI** — use this for tomorrow’s demo. Cath lab busy, auto-divert, full PCI pathway, D2B savings.

**VF arrest** — ventricular fibrillation detected instantly; arrhythmic emergency; fastest hospital activation; shows critical alert styling.

**Unstable AFib** — atrial fibrillation with low blood pressure; needs ICU bed but **not** a cath lab; shows the system isn’t one-size-fits-all.

Stick to **Evolving STEMI** unless someone asks to see another case.

---

## Slide 19 — Live Demo Cheat Sheet

**[Switch to browser — localhost:5173]**

1. **Setup:** Backend on port 8000, frontend on 5173 — already running from `dev.sh`.

2. **Select:** Scenario → **Evolving anterior STEMI**. Speed → **12×**.

3. **Start:** Press **Start**. Clock begins at collapse.

4. **At ~07:00 — say aloud:**  
   *“The ECG is now streaming. Watch the rhythm classification — it’s going to STEMI. The twin is initializing.”*

5. **Diversion — say aloud:**  
   *“St. Mary’s cath lab is busy. The system is diverting to Riverside Institute and updating the ETA.”*

6. **Split view — say aloud:**  
   *“On the left you see the beating heart twin in the ambulance. On the right, the reserved ICU bed is lighting up in the hospital ward.”*

7. **At PCI — say aloud:**  
   *“Patient arrives, balloon inflates. Door-to-balloon under the twin protocol: 32 minutes versus 89 under standard protocol — 57 minutes saved.”*

**If the demo fails:** stay on this slide, walk through the screenshot, and narrate the same lines. Keep this script on your phone as backup.

Space = pause. R = reset.

---

## Slide 20 — Glossary (Q&A backup)

Quick definitions if questions come up.

| Term | Meaning |
|------|---------|
| **STEMI** | Heart attack with ST elevation — needs urgent PCI |
| **PCI / Cath lab** | Catheter procedure to open blocked artery |
| **D2B** | Door-to-balloon — arrival to artery open |
| **FMC** | First medical contact — paramedics reach patient |
| **Digital twin** | Live computer model of patient or hospital |
| **Diversion** | Send ambulance to another hospital when nearest is full |
| **VF** | Ventricular fibrillation — lethal arrhythmia |
| **1-D CNN** | Neural network on ECG time series |
| **WebSocket** | Real-time connection between browser and server |
| **Metaverse** | Here: 3D browser command center, not VR |

Most common question: **“Is the data real?”**  
Answer: ECG training uses **synthetic** waveforms; hospital occupancy is **simulated**. The **architecture** is production-style — FastAPI, WebSocket, PyTorch — and the workflow is clinically grounded.

---

## Slide 21 — Wrap-Up

**What we contribute:**

- Pre-hospital **patient twin** coupled to a **hospital resource twin**
- **Diversion** driven by live physiology, not just GPS
- **Shared immersive visualization** for operational awareness
- A **working end-to-end prototype**, not just slides — paper target IEEE EMBC

**Limitations and next steps:**

- Synthetic ECG — fine-tune on MIT-BIH and PTB-XL
- Hospital numbers simulated — calibrate against real EHR occupancy
- This is **decision support**, not autonomous clinical triage
- Generalize to stroke, trauma, and sepsis pathways

Closing line: *“We built a working prototype that connects pre-hospital ECG intelligence to hospital resource optimization, visualized in a shared 3D environment.”*

---

## Slide 22 — Thank You

Thank you for your attention.

**Emergency Response Twin** joins patient physiology and hospital capacity **before the patient reaches the door**.

I’m happy to take questions — or I can run a short live demo of the Evolving STEMI scenario at 12× speed.

Demo URL: **http://localhost:5173**

---

## One-page emergency crib sheet

**Elevator pitch (30 sec):**  
We read ECG in the ambulance, predict STEMI and deterioration, pre-allocate hospital beds and cath labs, and divert if the nearest PCI center is full — all in a 3D browser command center. Simulated time savings: 57 minutes door-to-balloon.

**Three modules:** A = ECG AI · B = patient twin · C = hospital twin · D = 3D UI · E = API/WebSocket

**Demo:** Evolving STEMI · 12× · Start · watch T+7 diversion · show D2B panel

**Headline number:** 89 min → 32 min (57 saved)

**If stuck on a question:** “Simulation prototype for decision support — synthetic ECG, modeled hospital capacity, production-style architecture.”
