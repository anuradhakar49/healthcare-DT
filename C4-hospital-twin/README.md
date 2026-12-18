# 🏥 Hospital Digital Twin Simulation Dashboard

**Projet — cours "AI for Health"**
Consigne : *Design a healthcare simulated metaverse environment using Digital Twins and AI.*

Ce projet construit un **jumeau numérique (digital twin) d'hôpital** : un environnement virtuel qui simule en temps réel l'occupation des lits (Urgences, Réanimation/ICU, Chirurgie, Médecine générale), le flux de patients (arrivée → admission → séjour → sortie) et l'utilisation des ressources (lits, médecins, infirmiers). Le tout est piloté par un moteur de simulation à événements discrets et enrichi par des modules d'**IA** (prévision d'occupation, détection d'anomalies, aide à la décision pour la réallocation de personnel), visualisé dans un dashboard web avec une **vue 3D façon "métavers"** de l'hôpital.

> Projet inspiré par le concept exploré dans [PulseFlow AI](https://devpost.com/software/pulseflow-ai) (Devpost) — un outil de gestion de flux hospitalier assisté par IA. Nous reprenons l'idée d'un cockpit temps réel piloté par l'IA, mais en l'ancrant dans une approche **digital twin** (simulation du système complet, pas seulement du dashboard) et une **représentation 3D navigable** de l'hôpital.

---

## Sommaire

1. [Ce que fait le projet](#1-ce-que-fait-le-projet)
2. [Architecture](#2-architecture)
3. [Arborescence du projet](#3-arborescence-du-projet)
4. [Stack technique](#4-stack-technique)
5. [Démarrage rapide](#5-démarrage-rapide)
6. [Utiliser le dashboard](#6-utiliser-le-dashboard)
7. [Les modules IA en détail](#7-les-modules-ia-en-détail)
8. [Référence API](#8-référence-api)
9. [Tests & CI](#9-tests--ci)
10. [Personnaliser le jumeau numérique](#10-personnaliser-le-jumeau-numérique)
11. [Pistes d'amélioration](#11-pistes-damélioration)
12. [Équipe](#12-équipe)
13. [Licence](#13-licence)

---

## 1. Ce que fait le projet

- **Digital twin de l'hôpital** : un moteur de simulation à événements discrets (SimPy) modélise 4 services (Urgences, ICU, Chirurgie, Médecine générale) avec un nombre de lits et de personnel réaliste, des arrivées de patients aléatoires (avec saisonnalité jour/nuit), un niveau de sévérité (triage 1 à 5) qui détermine le service d'admission et la durée de séjour.
- **Dashboard temps réel** : les données de simulation sont poussées en direct via WebSocket vers une interface web (KPIs, graphiques d'occupation, journal des événements).
- **Vue 3D "métavers"** : chaque service est représenté comme une zone colorée avec une grille de lits en 3D (Three.js), que l'on peut faire tourner/zoomer à la souris. La couleur de chaque lit change en direct (libre / occupé / patient critique).
- **Intelligence artificielle** :
  - **Prévision d'occupation** (RandomForestRegressor, scikit-learn) : prédit l'occupation de chaque service sur les 12 prochaines heures, avec un intervalle de confiance.
  - **Détection d'anomalies** (IsolationForest, scikit-learn) : détecte des pics d'admission inhabituels par rapport au profil horaire attendu.
  - **Aide à la décision** : un moteur de recommandations (règles + IA) génère des alertes (surcharge, saturation prévue, anomalie) et un module d'**optimisation linéaire** (`scipy.optimize.linprog`) propose une réallocation de personnel infirmier entre services sous-chargés et surchargés.
- **Contrôle de la simulation** : démarrer / mettre en pause / réinitialiser le jumeau numérique, et ajuster la vitesse (de x10 à x300 : 1 seconde réelle = N minutes simulées).

---

## 2. Architecture

```mermaid
flowchart LR
    subgraph Twin["🧬 Digital Twin Engine (SimPy)"]
        H[Hospital / Departments / Beds]
        P[Patient flow: arrival → admission → stay → discharge]
    end

    subgraph AI["🤖 AI Layer (scikit-learn / scipy)"]
        F[Occupancy Forecaster<br/>RandomForestRegressor]
        A[Anomaly Detector<br/>IsolationForest]
        R[Recommender + Staff LP Optimizer<br/>scipy.optimize.linprog]
    end

    subgraph API["⚙️ FastAPI Backend"]
        REST[REST API]
        WS[WebSocket /ws/live]
    end

    subgraph UI["🌐 Frontend (static, no build step)"]
        D3[3D Digital Twin view<br/>Three.js]
        C[Live charts<br/>Chart.js]
        AIPanel[AI Insights panel]
    end

    Twin -->|state snapshot every 1s| API
    Twin -->|history buffers| AI
    AI --> REST
    REST --> AIPanel
    WS -->|live occupancy + events| D3
    WS --> C
    REST -->|layout + control| Twin
```

**Comment ça marche, concrètement :**

1. `backend/app/simulation/engine.py` fait tourner la simulation dans un **thread dédié** : à chaque tick (~1s réelle), il avance l'horloge simulée, exécute les événements SimPy (arrivées, admissions, sorties) et publie un instantané (*snapshot*) thread-safe dans `StateStore`.
2. `backend/app/main.py` diffuse ce snapshot à tous les clients connectés via WebSocket (`/ws/live`), et FastAPI expose aussi une API REST (`/api/...`) pour l'état, l'historique et les endpoints IA.
3. Les modules IA (`backend/app/ai/`) sont entraînés **au démarrage du serveur** sur des données historiques synthétiques (saisonnalité jour/semaine réaliste) — donc aucun dataset externe à télécharger, le projet tourne "out of the box".
4. Le frontend (`frontend/`) est un site statique (HTML/CSS/JS vanilla, sans étape de build) servi directement par FastAPI. Il se connecte au WebSocket pour la vue 3D et les graphiques temps réel, et interroge l'API REST pour le panneau IA.

---

## 3. Arborescence du projet

```
hospital-digital-twin/
├── README.md
├── LICENSE
├── docker-compose.yml
├── .github/workflows/ci.yml        # CI : tests + build Docker
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py                 # App FastAPI, WebSocket, fichiers statiques
│   │   ├── runtime.py              # Singletons partagés (state, runner)
│   │   ├── config.py               # Constantes / chemins
│   │   ├── data/
│   │   │   └── hospital_layout.json  # Plan de l'hôpital (services, lits, positions 3D)
│   │   ├── models/
│   │   │   └── schemas.py          # Modèles Pydantic (contrats API)
│   │   ├── simulation/             # Le "digital twin" (SimPy)
│   │   │   ├── hospital.py         # Hôpital / Services / Ressources (lits)
│   │   │   ├── patient.py          # Entité Patient + triage/sévérité
│   │   │   ├── engine.py           # Moteur de simulation temps réel (thread)
│   │   │   └── state.py            # État partagé thread-safe
│   │   ├── ai/                     # Modules d'intelligence artificielle
│   │   │   ├── data_generator.py   # Génération de données historiques synthétiques
│   │   │   ├── forecasting.py      # Prévision d'occupation (RandomForest)
│   │   │   ├── anomaly_detection.py# Détection d'anomalies (IsolationForest)
│   │   │   ├── recommender.py      # Recommandations + optimisation LP du staff
│   │   │   └── manager.py          # Orchestration IA ↔ état de simulation
│   │   └── api/
│   │       ├── routes.py           # Endpoints REST
│   │       └── websocket_manager.py# Gestion des connexions WebSocket
│   └── tests/
│       └── test_simulation.py      # Tests unitaires (pytest)
│
└── frontend/                       # Site statique, aucun build nécessaire
    ├── index.html
    ├── css/style.css
    └── js/
        ├── api.js                  # Appels REST
        ├── ws.js                   # Client WebSocket (reconnexion auto)
        ├── charts.js               # Graphiques Chart.js
        ├── digitalTwin3D.js        # Scène 3D Three.js (le "métavers")
        └── main.js                 # Orchestration de l'UI
```

---

## 4. Stack technique

| Couche              | Techno                                                            |
|---------------------|--------------------------------------------------------------------|
| Simulation (digital twin) | [SimPy](https://simpy.readthedocs.io/) (simulation à événements discrets) |
| Backend / API        | [FastAPI](https://fastapi.tiangolo.com/) + [Uvicorn](https://www.uvicorn.org/), WebSocket natif |
| IA — prévision       | scikit-learn `RandomForestRegressor`                              |
| IA — anomalies       | scikit-learn `IsolationForest`                                    |
| IA — optimisation    | `scipy.optimize.linprog` (problème de transport / réallocation)   |
| Frontend             | HTML / CSS / JavaScript vanilla (aucun framework, aucun build)    |
| Visualisation 3D     | [Three.js](https://threejs.org/) (fichiers embarqués dans `frontend/vendor/`) |
| Graphiques           | [Chart.js](https://www.chartjs.org/) (fichiers embarqués dans `frontend/vendor/`) |
| Conteneurisation     | Docker + docker-compose                                            |
| Tests / CI           | Pytest + GitHub Actions                                            |

Aucune base de données n'est requise : l'état vit en mémoire pendant l'exécution du serveur (cohérent avec un projet de simulation/démo pédagogique). Voir [Pistes d'amélioration](#11-pistes-damélioration) pour la persistance.

> **Note :** Three.js et Chart.js sont embarqués directement dans le repo (`frontend/vendor/`) plutôt que chargés depuis un CDN public, afin que le dashboard fonctionne même sans accès à Internet ou derrière un réseau restrictif (voir `frontend/vendor/README.md`).

---

## 5. Démarrage rapide

### Option A — Docker (recommandé, le plus simple)

Prérequis : [Docker](https://docs.docker.com/get-docker/) + Docker Compose.

```bash
git clone <url-du-repo>
cd hospital-digital-twin
docker compose up --build
```

Puis ouvrez **http://localhost:8000** — la simulation démarre automatiquement.

### Option B — En local avec Python

Prérequis : Python 3.11+.

```bash
git clone <url-du-repo>
cd hospital-digital-twin/backend

python3 -m venv .venv
source .venv/bin/activate          # Windows : .venv\Scripts\activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Puis ouvrez **http://localhost:8000**.

> Le frontend est servi directement par FastAPI (aucune étape `npm install` / build nécessaire) — un seul serveur, un seul port.

### Vérifier que tout fonctionne

- `http://localhost:8000/api/health` doit renvoyer `{"status":"ok", "ai_ready": true, "simulation_running": true}`
- La documentation interactive de l'API (Swagger) est disponible sur `http://localhost:8000/docs`

---

## 6. Utiliser le dashboard

- **Barre du haut** : horloge simulée, statut de connexion WebSocket, boutons `Start` / `Pause` / `Reset`, et un curseur de vitesse (×10 à ×300, c.-à-d. 1 seconde réelle = N minutes simulées).
- **Bandeau de KPIs** : taux d'occupation global, patients dans le système, lits occupés/total, admissions, sorties, événements de débordement ("overflow"), durée moyenne de séjour, temps d'attente moyen pour un lit.
- **Vue 3D (jumeau numérique)** : chaque étage/service de l'hôpital est représenté en 3D. Cliquer-glisser pour tourner, molette pour zoomer. Survoler un lit affiche une info-bulle. Couleurs : gris = libre, orange = occupé, rouge = patient critique.
- **Onglet "Live Monitoring"** : cartes par service (taux d'occupation), graphique d'occupation dans le temps, graphique en barres de l'utilisation actuelle par service.
- **Onglet "AI Insights"** : sélection d'un service → prévision d'occupation à 12h avec intervalle de confiance, liste de recommandations générées par l'IA, plan de réallocation de personnel (optimisation linéaire), et statut de détection d'anomalies par service.
- **Onglet "Event Log"** : journal chronologique des admissions, sorties et débordements.

---

## 7. Les modules IA en détail

### 7.1 Prévision d'occupation — `ai/forecasting.py`

- Modèle : `RandomForestRegressor` (scikit-learn), un par service.
- Entraînement : sur un historique **synthétique** de 45 jours (`ai/data_generator.py`) reproduisant une saisonnalité journalière (pics en soirée) et hebdomadaire, générée au démarrage du serveur (~2 secondes pour tous les services — aucun modèle pré-entraîné à committer dans le repo).
- Caractéristiques (features) : heure du jour et jour de la semaine (encodés en sin/cos), plus deux variables autorégressives (occupation il y a 1h et il y a 24h).
- À l'inférence, le modèle est réalimenté avec l'**historique réel de la simulation en cours** (pas seulement les données synthétiques d'entraînement), puis "déroulé" heure par heure pour produire la prévision à horizon 12h.
- L'intervalle de confiance est calculé à partir de la dispersion des prédictions des différents arbres de la forêt (technique standard pour les ensembles d'arbres).

### 7.2 Détection d'anomalies — `ai/anomaly_detection.py`

- Modèle : `IsolationForest` (scikit-learn), non supervisé — adapté car on n'a pas de vraies étiquettes "anomalie".
- Entraîné sur le couple (heure du jour, taux d'admission) issu de l'historique synthétique : il apprend ce qu'est un taux d'admission "normal" pour chaque heure.
- En direct, le taux d'admission observé sur la dernière heure simulée est comparé à ce modèle → score d'anomalie + comparaison "observé vs attendu".

### 7.3 Recommandations & optimisation du personnel — `ai/recommender.py`

- Un moteur à règles combine occupation actuelle, prévision IA et détection d'anomalies pour générer des alertes classées par sévérité (`info` / `warning` / `critical`).
- Le module de **réallocation de personnel** résout un mini **problème de transport** avec `scipy.optimize.linprog` : il cherche à déplacer des infirmiers "flottants" des services sous-chargés (< 55 % d'occupation) vers les services surchargés (> 80 %), en minimisant un coût pondéré par la distance entre étages — un vrai petit problème d'optimisation, pas seulement une règle fixe.

---

## 8. Référence API

| Méthode | Endpoint                          | Description |
|---------|------------------------------------|--------------|
| GET     | `/api/health`                      | Statut du serveur, de l'IA et de la simulation |
| GET     | `/api/layout`                      | Plan statique de l'hôpital (services, lits, positions 3D) |
| GET     | `/api/state`                       | Dernier instantané de simulation (identique à ce qui est diffusé en WebSocket) |
| GET     | `/api/history/{department_id}`     | Historique d'occupation d'un service (`?hours=24`) |
| POST    | `/api/control`                     | `{"action": "start"\|"pause"\|"reset"\|"set_speed", "speed_factor": 60}` |
| GET     | `/api/ai/forecast/{department_id}` | Prévision d'occupation IA (`?hours=12`) |
| GET     | `/api/ai/anomalies`                | Détection d'anomalies pour tous les services |
| GET     | `/api/ai/recommendations`          | Recommandations + plan de réallocation du personnel |
| WS      | `/ws/live`                         | Flux temps réel de l'instantané de simulation (push chaque seconde) |

La documentation interactive complète (générée automatiquement par FastAPI) est disponible sur **`/docs`** une fois le serveur lancé.

---

## 9. Tests & CI

```bash
cd backend
source .venv/bin/activate
pytest -v
```

Les tests couvrent : le chargement du plan de l'hôpital, le routage des patients par sévérité, la dynamique d'occupation des lits (admission/sortie), le respect de la capacité maximale des services, l'entraînement du détecteur d'anomalies, et l'optimiseur de réallocation de personnel (cas équilibré vs déséquilibré).

Un workflow **GitHub Actions** (`.github/workflows/ci.yml`) exécute automatiquement `pytest` et vérifie que l'image Docker se construit correctement à chaque push / pull request sur `main`.

---

## 10. Personnaliser le jumeau numérique

Tout le plan de l'hôpital (nombre de services, nombre de lits, personnel, position 3D, paramètres par défaut de la simulation) est piloté par un seul fichier :

```
backend/app/data/hospital_layout.json
```

Modifier ce fichier (ajouter un service, changer un nombre de lits, ajuster `mean_interarrival_minutes` ou `severity_distribution`) suffit à changer à la fois **la simulation, l'API et la vue 3D** — ils partagent tous la même source de vérité, ce qui garantit que le jumeau numérique et sa représentation visuelle ne divergent jamais.

Pour ajouter un nouveau service, ajoutez un objet dans `floors[].departments[]` puis mettez à jour `SEVERITY_PROFILE` dans `backend/app/simulation/patient.py` si ce service doit devenir une destination possible pour un niveau de sévérité donné.

---

## 11. Pistes d'amélioration

- Remplacer les données synthétiques par un vrai jeu de données hospitalier public (ex. MIMIC-IV) pour l'entraînement des modèles.
- Persister l'historique dans une base de données (PostgreSQL / TimescaleDB) plutôt qu'en mémoire.
- Authentification et rôles (médecin, administrateur, superviseur de flux).
- Export PDF/Excel des rapports de garde et des recommandations.
- Vraie expérience immersive **WebXR/VR** de la vue 3D (casque de réalité virtuelle).
- Simulation multi-hôpitaux avec transferts inter-établissements.
- Alertes push / intégration Slack-Teams pour les recommandations critiques.

---

## 12. Équipe

| Nom | Rôle |
|-----|------|
| _À compléter_ | _À compléter_ |
| _À compléter_ | _À compléter_ |
| _À compléter_ | _À compléter_ |

---

## 13. Licence

Ce projet est distribué sous licence [MIT](./LICENSE) — libre à utiliser et modifier dans le cadre du cours.
