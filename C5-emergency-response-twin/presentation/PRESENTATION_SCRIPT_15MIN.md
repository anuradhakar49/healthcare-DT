# Emergency Response Twin — 15-Minute Script

## Slide 1 — Title (0:00–0:30)

Good morning. My project is Emergency Response Twin. It connects a live cardiac patient twin in the ambulance with a hospital operational twin. The goal is simple: let the hospital diagnose, prepare resources, and redirect the ambulance before the patient reaches the door.

---

## Slide 2 — The Problem (0:30–1:50)

In a STEMI heart attack, a coronary artery is blocked and every minute without treatment damages heart muscle. Today the workflow is mostly serial. The ambulance records the ECG, but the hospital often starts triage, repeats the ECG, pages cardiology, and searches for a cath lab only after arrival.

This creates three gaps: the hospital cannot see the patient evolving in real time, the nearest facility may already be saturated, and diversion can happen too late. Our project changes that serial workflow into a parallel one.

---

## Slide 3 — What Is a Digital Twin? (1:50–3:00)

A digital twin is a live software model of something real. Our patient twin mirrors one patient using ECG and vital signs, then forecasts the next fifteen minutes. The hospital twin mirrors resources such as ICU beds, cath labs, and on-call staff.

The important part is that these twins communicate. Patient risk drives hospital preparation, while hospital capacity drives the ambulance destination and ETA.

---

## Slide 4 — What We Built (3:00–4:15)

The system has three visible parts. First, the patient twin classifies the rhythm and predicts deterioration. Second, the hospital twin reserves an ICU bed, holds a cath lab, pages cardiology, or diverts when capacity is unavailable. Third, the browser command center shows both twins in one shared 3D view.

This is not only an ECG classifier. It connects diagnosis directly to an operational response.

---

## Slide 5 — Architecture (4:15–5:35)

The architecture has five modules. Module A reads the ECG. Module B maintains the patient state and forecasts risk. Module C models hospital capacity and allocation. Module D is the 3D command center. Module E connects everything through FastAPI and a WebSocket running at eight updates per second.

The flow is live ECG to classification, classification to forecast, forecast to hospital action, and hospital action back to ambulance routing.

---

## Slide 6 — ECG Intelligence (5:35–7:00)

Module A receives a five-second Lead-II ECG window sampled at 360 hertz, which gives 1,800 samples. A one-dimensional convolutional neural network recognizes waveform morphology across six rhythm classes: normal sinus rhythm, STEMI, VT, VF, atrial fibrillation, and bradycardia.

Clinical rules independently check ST elevation, QRS width, and R–R irregularity. The final result blends the neural network and rule confidence. The synthetic held-out accuracy was 100 percent, but this is not yet real-world clinical validation.

---

## Slide 7 — Fifteen-Minute Forecast (7:00–8:15)

Module B turns the classification into a continuously updated patient state: heart rate, blood pressure, oxygen saturation, ST elevation, and rhythm. It then runs ahead of the real patient to estimate deterioration over the next fifteen minutes.

For STEMI, the model represents increasing ischemia, rising heart rate, falling blood pressure, and growing ventricular-fibrillation hazard. The hospital receives this forecast during transport instead of waiting for deterioration at the door.

---

## Slide 8 — Hospital Twin (8:15–9:35)

Module C represents three hospitals with different ICU and PCI capacity. In the main scenario, St. Mary's is nearest but its cath lab is occupied. The system therefore selects Riverside, reserves an ICU bed, holds a cath lab, pages the cardiologist, and updates the ambulance destination.

For unstable atrial fibrillation, it reserves a bed but does not hold a cath lab. This demonstrates need-based allocation rather than a fixed response for every patient.

---

## Slide 9 — Live System (9:35–10:55)

These are real screenshots of the running prototype. The upper-left image shows STEMI detected at 98 percent with a live ECG and rising risk. The upper-right image shows the Riverside hospital command view and reserved resources.

After PCI, the lower-left screenshot shows the rhythm returning to normal sinus. The lower-right screenshot shows the final impact panel. This slide demonstrates that the modules are connected end to end, not presented as separate mockups.

---

## Slide 10 — Workflow (10:55–12:05)

The complete scenario covers thirty-six simulated minutes and runs in about three minutes at twelve-times speed. At time zero the patient collapses. Around minute seven the ECG starts streaming and the twin detects STEMI. Around minute eight the nearest cath lab is found busy, so the patient is diverted and Riverside begins preparation.

The ambulance then travels to the prepared facility, and the loop ends with arrival and PCI.

---

## Slide 11 — Results (12:05–13:45)

In the canonical simulated STEMI case, door-to-balloon time falls from 89 to 32 minutes: 57 minutes saved, or a 64 percent reduction. Across 200 randomized capacity runs, mean door-to-balloon time falls from 85 to 32 minutes, with diversion in 66.5 percent of cases.

The saving comes from overlapping diagnosis, routing, and hospital preparation with transport. These are simulation results, not clinical-trial outcomes. The next step is validation with real ECG datasets such as MIT-BIH or PTB-XL and real hospital operational data.

---

## Slide 12 — Close (13:45–14:15)

Emergency Response Twin joins patient physiology and hospital capacity before the patient reaches the door. It demonstrates how live ECG intelligence, short-term forecasting, and resource coordination can turn ambulance travel time into preparation time.

Thank you. I am ready for questions or the live demonstration.

