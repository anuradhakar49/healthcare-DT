# Emergency Response Twin

**Pre-hospital cardiac digital twin in a metaverse hospital**

[![Live demo](https://img.shields.io/badge/demo-emergency--response--twin.onrender.com-2a9d8f?style=for-the-badge)](https://emergency-response-twin.onrender.com)
[![Python](https://img.shields.io/badge/python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)

> **Try it now:** [https://emergency-response-twin.onrender.com](https://emergency-response-twin.onrender.com)  
> Select **Evolving STEMI**, speed **12×**, press **Start**. (Free Render instances sleep after ~15 min idle — allow ~1 min to wake.)

Paramedics stream ECG from the ambulance; the twin classifies rhythm, predicts deterioration, and the hospital pre-allocates ICU / cath lab / cardiologist — or diverts the ambulance when capacity is gone. A browser-based 3D command center shows the bidirectional loop in real time.

**Authors:** Likhita Yerra · Remi Uttejitha Allam

---

## What it does

| Module | Role |
| --- | --- |
| **A — ECG intelligence** | 1-D CNN + rule head · NSR, STEMI, VT, VF, AFib, bradycardia |
| **B — Patient digital twin** | Live vitals, ST trajectory, 15-minute deterioration forecast |
| **C — Hospital operational twin** | ICU / cath / staffing, pre-allocation, diversion |
| **D — Metaverse UI** | React + Three.js ambulance + hospital command views |
| **E — Integration** | TwinLoop + WebSocket bidirectional state sync |

**STEMI demo result:** door-to-balloon **89 → 32 min** (57 min saved, 64% reduction) with hospital diversion when the nearest PCI lab is busy.

---

## Repository layout

```
emergency-response-twin/
├── backend/app/          # FastAPI · modules A–C · TwinLoop · WebSocket
├── frontend/src/         # React + Three.js metaverse UI
├── models/               # Trained ECG CNN weights (ecg_cnn.pt)
├── docs/                 # Workflow schema + architecture diagrams
├── report/               # Technical report (MD, HTML, PDF)
├── presentation/         # Slide decks + speaker scripts + assets
├── paper/                # Conference draft (EMBC)
├── scripts/              # Dev, report/PPT generators, diagram renderer
├── Dockerfile            # Single-container production build
└── render.yaml           # Render.com deploy blueprint
```

---

## Quick start (local)

```bash
git clone https://github.com/LikhitaYerra/emergency-response-twin.git
cd emergency-response-twin

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python backend/train.py          # trains CNN if weights missing

cd frontend && npm install && cd ..

./scripts/dev.sh
```

| Service | URL |
| --- | --- |
| Metaverse UI | http://localhost:5173 |
| Backend API | http://localhost:8000/api/health |

Press **Start** with **Evolving STEMI** at **12×** — the ~36 min simulated case plays in ~3 min.

---

## Deploy

Production runs as **one Docker container** (built frontend + FastAPI + WebSocket on port 7860).

**Live instance:** [https://emergency-response-twin.onrender.com](https://emergency-response-twin.onrender.com)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/LikhitaYerra/emergency-response-twin)

```bash
docker build -t ert . && docker run -p 7860:7860 ert
# open http://localhost:7860
```

---

## Documentation

| Resource | Description |
| --- | --- |
| [Workflow schema](docs/WORKFLOW_SCHEMA.md) | Phases, timing gates, data contracts, module flows |
| [Architecture diagrams](docs/WORKFLOW_MERMAID.md) | Mermaid source + rendered PNGs |
| [Technical report (PDF)](report/Emergency_Response_Twin_Report.pdf) | Literature review, methodology, results |
| [Presentation (PPTX)](presentation/Emergency_Response_Twin.pptx) | Full deck with speaker notes |
| [15-min presentation](presentation/Emergency_Response_Twin_15min.pptx) | Condensed deck for short talks |
| [Paper draft](paper/EMBC_draft.md) | IEEE EMBC / Frontiers-style draft |

Regenerate assets:

```bash
python scripts/generate_report.py
python scripts/generate_presentation.py
python scripts/render_mermaid_diagrams.py
```

---

## Demo script

1. Select **Evolving STEMI**, speed **12×**, hit **Start**.
2. Clock starts at collapse. At ~T+7:00 the monitor streams Lead II and the twin initializes.
3. Rhythm class goes STEMI; ST elevation and risk climb; 15-minute VF hazard is shown.
4. **St. Mary's** (nearest PCI) has a busy cath lab → **divert to Riverside**, ICU bed reserved, cardiologist paged, OR held.
5. Split view: beating heart twin in the ambulance, reserved bed lighting up in the hospital ward.
6. Arrival / PCI. Read **D2B standard vs twin** and minutes saved (FMC-to-balloon).
7. Optional: **VF arrest** and **Unstable AFib** scenarios.

---

## Evaluation

```bash
source .venv/bin/activate
python backend/evaluate.py
```

Reports classification metrics, Monte Carlo door-to-balloon (standard vs twin), and diversion rate.

---

## License

MIT — see [LICENSE](LICENSE).
