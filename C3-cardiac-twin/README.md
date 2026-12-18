# Virtual Cardiac Patient Digital Twin — archive du projet

Source des données : VitalDB Arrhythmia Database (cas 1314 — patient sain de référence ; cas 1738 — AFib, transplantation rénale).

## Structure des dossiers

- `report/` — rapport complet du projet (`cardiac_digital_twin_report.docx`). À lire en premier.
- `docs/` — document de référence sur l'architecture (`cardiac_digital_twin_architecture.md`).
- `code/` — code source Python, dans l'ordre de construction :
  1. `generate_twin_ecg.py` — Couches 1-2 : signal réel (avec `fetch_real_ecg.py`) et repli synthétique, détection automatique
  2. `cardiac_ode_model.py` — Couche 3 : modèle ODE d'Aliev-Panfilov + intégrateur RK4
  3. `scenario_engine.py` — Couche 4 : 5 scénarios "what-if" pour le cas 1738 (AFib)
  4. `scenario_engine_normal.py` — Couche 4 : 4 scénarios "what-if" pour le cas 1314 (sain)
  5. `build_features.py` — Couche 3 : extraction de features RR sur les 459 patients éligibles
  6. `train_classifier.py` — Couche 3 : entraînement du classifieur de rythme (split par patient)
  7. `rhythm_classifier.joblib` — le modèle entraîné (à charger avec `joblib.load(...)`)
  8. `rhythm_features.csv` — le jeu de données d'entraînement extrait (44 050 fenêtres, 459 patients)
  9. `api.py` — Couche 5 : couche d'intégration FastAPI REST + WebSocket, avec `/classify`
- `visualizations/` — Couche 6, trois versions du visualiseur 3D (à ouvrir directement dans un navigateur, aucune dépendance CDN — Three.js est intégré dans chaque fichier) :
  - `cardiac_twin_3d.html` — statique, toutes les données intégrées, aucun serveur requis
  - `cardiac_twin_3d_live.html` — interroge l'API REST (nécessite `api.py` en cours d'exécution)
  - `cardiac_twin_3d_stream.html` — flux WebSocket en direct (nécessite `api.py` en cours d'exécution) — version la plus aboutie
- `figures/` — les graphiques référencés dans le rapport
- `data_outputs/` — traces calculées sauvegardées en `.npz` (NumPy) pour réutilisation sans recalcul

## Lancer la version live

```bash
cd code
pip install "uvicorn[standard]" fastapi pandas numpy neurokit2 scikit-learn joblib
```

Modifie `DATA_DIR` dans `cardiac_ode_model.py` / `build_features.py` et `METADATA_PATH` dans `api.py` pour qu'ils pointent vers ta copie locale de `metadata.csv` et des fichiers `Annotation_file_*.csv` (voir Dépannage ci-dessous).

```bash
uvicorn api:app --port 8000
```

Ouvre ensuite `visualizations/cardiac_twin_3d_stream.html` dans un navigateur — il se connecte automatiquement à `http://127.0.0.1:8000`. Vérifications rapides : `http://127.0.0.1:8000/api/health` et `http://127.0.0.1:8000/docs`.

## Signal ECG réel (Couches 1-2)

Le pipeline utilise désormais le **vrai signal ECG** (récupéré via `fetch_real_ecg.py`) quand il est disponible, avec repli automatique sur le signal synthétique sinon :

```bash
pip install vitaldb
python fetch_real_ecg.py
```

Ça produit `case_1314_real_ecg.npz` et `case_1738_real_ecg.npz` (60 secondes chacun, fenêtre précisément alignée sur le début des annotations de battements — voir Dépannage ci-dessous si les chiffres semblent incohérents). Place-les dans le même dossier que `generate_twin_ecg.py` : la détection est automatique, rien d'autre à configurer.

**Important** : `api.vitaldb.net` n'est pas joignable depuis l'environnement où ce projet a été développé (restriction réseau du sandbox), mais l'est très probablement depuis ta machine — c'est pour ça que ce script est à exécuter en local, pas depuis ce même environnement.

## Points d'accès de l'API

| Endpoint | Rôle |
|---|---|
| `GET /api/patients` | Liste les patients pris en charge par le twin, avec leur contexte clinique |
| `GET /api/patients/{case_id}/scenarios` | Liste les scénarios "what-if" disponibles pour un patient |
| `GET /api/patients/{case_id}/scenarios/{scenario}/trace` | Lance le modèle ODE, renvoie la trace |
| `GET /api/patients/{case_id}/scenarios/{scenario}/classify` | Lance le classifieur entraîné sur le timing simulé d'un scénario |
| `WS /ws/twin` | Trace en flux continu ; envoyer `{"case_id":.., "scenario":..}` pour changer en cours de connexion |

## Visualisation 3D et WebXR (Couche 6)

Les trois versions (`cardiac_twin_3d.html`, `cardiac_twin_3d_live.html`, `cardiac_twin_3d_stream.html`) incluent maintenant un bouton **"ENTER VR"** pour consulter le jumeau en immersion stéréoscopique sur un casque compatible WebXR. Three.js et les scripts nécessaires sont intégrés directement dans chaque fichier HTML (aucune dépendance CDN). Sans casque, un émulateur comme l'extension Chrome "WebXR API Emulator" permet de tester que le bouton apparaît et que la session s'ouvre.

Support actuellement minimal : pas de modèles de contrôleurs, pas de déplacement dans l'espace, pas de session multi-utilisateurs partagée.

## Classifieur de rythme (Couche 3)

Classifieur à gradient boosting (Normal vs. AFib/AFL) entraîné sur des features d'intervalles RR issues de **459 vrais patients** (44 050 fenêtres), avec un split train/test **par patient** pour éviter toute fuite de données. Performance sur données jamais vues : 91% d'accuracy, ROC-AUC 0.97. La feature la plus importante, de loin, est le coefficient de variation des intervalles RR (66% de l'importance du modèle) — ce qui confirme statistiquement l'observation manuelle utilisée tout au long de ce projet pour distinguer les deux patients types.

Comportements à connaître avant de s'y fier :
- Le classifieur ne voit que des features de timing RR. Les scénarios qui modifient les paramètres *cellulaires* sans changer le timing des battements (ex. `hyperkalemia_correction`) sont classés de façon identique au scénario non traité — il ne peut pas "voir" cette intervention.
- Sur des scénarios synthétiques extrêmes avec des fenêtres courtes (ex. `untreated_progression`, seulement ~29 battements), les prédictions sont moins fiables que sur de vraies données physiologiques, car ces valeurs de features tombent dans une zone plus éparse et bruitée de la distribution d'entraînement.

## Dépannage (problèmes rencontrés lors de l'installation)

- **`ValueError: numpy.dtype size changed...`** — incompatibilité binaire entre paquets installés. Solution : utiliser un environnement virtuel neuf et installer tout d'un coup (`python -m venv venv && pip install ...`) plutôt qu'ajouter des paquets progressivement.
- **`No supported WebSocket library detected`** — `pip install "uvicorn[standard]"` (ou `pip install websockets`).
- **`Could not import module "api"`** — tu ne lances pas `uvicorn` depuis le dossier `code/`, ou un des modules voisins (`cardiac_ode_model.py`, `scenario_engine.py`, etc.) est absent de ce dossier. Lance `python -c "import api"` directement pour voir la vraie erreur sous-jacente.
- **`FileNotFoundError: .../Annotation_file_....csv`** — les chemins codés en dur `/mnt/project/...` doivent pointer vers ton dossier de données local. Modifie `DATA_DIR` dans `cardiac_ode_model.py` et `build_features.py`, ainsi que `METADATA_PATH` dans `api.py`.
- **Visualisation 3D vide, la console affiche `THREE is not defined`** — une version précédente de ces fichiers chargeait Three.js depuis un CDN, que certains navigateurs bloquent (protection anti-tracking). Les versions de cette archive ont Three.js intégré directement dans le fichier HTML, donc cela ne devrait plus arriver ; si le problème persiste, vérifie que tu ouvres bien le fichier à jour (ils font ~600 Ko et plus, pas ~9 Ko).
- **404 sur `http://127.0.0.1:8000/`** — normal, il n'y a pas de route à la racine `/`. Utilise `/api/health`, `/api/patients`, ou `/docs`.
- **`ModuleNotFoundError: No module named '_loss'`** — incompatibilité de version scikit-learn lors du chargement du modèle pré-entraîné. Réentraîne localement avec `build_features.py` + `train_classifier.py` plutôt que de dépendre du fichier `.joblib` figé.
- **`IndexError: only integers, slices...` dans `fetch_real_ecg.py`** — `vitaldb.load_case` renvoie un tableau 2D brut (lignes=temps, colonnes=capteurs), pas un dictionnaire indexable par nom. Le script fourni dans cette archive gère déjà ça correctement (`vals[:, 0]`) ; si tu vois encore cette erreur, vérifie que tu utilises bien la dernière version du script.
- **Signal réel récupéré mais incohérent (segment plat au début, amplitude anormalement grande comme ±5mV)** — le fichier `.vital` contient l'intégralité du cas chirurgical (parfois plusieurs heures), donc sans décalage temporel on récupère le tout début de l'enregistrement plutôt que la fenêtre annotée. Le script fourni cible déjà le bon timestamp via `ANNOTATION_START_SEC` ; si tu ajoutes un nouveau patient, il faudra renseigner son propre timestamp de départ (visible via `df['time_second'].min()` sur son fichier d'annotations).

## Limites connues (voir la Section 6 du rapport pour le détail complet)

- Le signal ECG réel n'est disponible que sur une fenêtre de 60 secondes par patient ; au-delà, le pipeline retombe sur le signal synthétique calibré.
- Le modèle cardiaque est une simplification à cellule unique (0-D), pas un modèle de tissu spatial.
- Le cœur 3D est une forme stylisée, pas un maillage anatomique.
- Le classifieur de rythme ne voit que des features de timing RR — voir "Comportements à connaître" ci-dessus.
- Le support WebXR est minimal (pas de contrôleurs, pas de déplacement, pas de multi-utilisateurs) — ce n'est pas encore un véritable environnement "métavers".
