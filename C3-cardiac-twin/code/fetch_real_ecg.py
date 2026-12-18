"""
À exécuter EN LOCAL (pas dans l'environnement de développement du projet,
qui n'a pas accès réseau à api.vitaldb.net).

Récupère le vrai signal ECG brut (dérivation II) pour les deux patients
types du projet, directement depuis VitalDB, et le sauvegarde au format
.npz pour être réintégré dans le pipeline existant (generate_twin_ecg.py).

Important : le fichier .vital contient l'intégralité du cas chirurgical
(parfois plusieurs heures), alors que les annotations de battements qu'on
utilise partout ailleurs dans le projet ne couvrent qu'un segment précis de
cet enregistrement (~893s pour le cas 1314, ~9001s pour le cas 1738). Ce
script vise donc explicitement cette même fenêtre temporelle, pas le début
du fichier.

Usage :
    pip install vitaldb numpy
    python fetch_real_ecg.py
"""

import numpy as np
import vitaldb

SAMPLING_RATE = 500  # Hz, résolution native VitalDB pour SNUADC/ECG_II
AMPLITUDE_CLIP_MV = 3.0  # au-delà, quasi certainement un artefact de déconnexion de capteur, pas un vrai signal cardiaque

# Timestamp (en secondes depuis le début du CAS, pas du fichier d'annotations)
# où commencent les annotations de battements pour chaque patient. Le fichier
# .vital contient l'intégralité du cas (parfois plusieurs heures) ; sans ce
# décalage, on récupérerait les toutes premières secondes de l'enregistrement,
# qui ne correspondent pas du tout à la période annotée qu'on utilise partout
# ailleurs dans le projet (scénarios, modèle ODE, classifieur).
ANNOTATION_START_SEC = {
    1314: 893.1,
    1738: 9001.5,
}

CASES = {
    1314: "case_1314_real_ecg.npz",
    1738: "case_1738_real_ecg.npz",
}


def fetch_case(case_id, out_path, max_seconds=60):
    print(f"Téléchargement du cas {case_id}...")
    # vitaldb.load_case renvoie un tableau 2D (lignes=temps, colonnes=capteurs)
    # pour l'INTÉGRALITÉ du cas -- pas de paramètre de fenêtre côté API.
    vals = vitaldb.load_case(case_id, ["SNUADC/ECG_II"], 1 / SAMPLING_RATE)
    full_ecg = np.asarray(vals)[:, 0].astype(float)

    start_sec = ANNOTATION_START_SEC.get(case_id, 0)
    start_idx = int(round(start_sec * SAMPLING_RATE))
    end_idx = start_idx + max_seconds * SAMPLING_RATE
    if start_idx >= len(full_ecg):
        raise ValueError(
            f"start_sec={start_sec}s dépasse la durée du cas ({len(full_ecg)/SAMPLING_RATE:.0f}s)"
        )
    ecg = full_ecg[start_idx:end_idx].copy()
    time_axis = np.arange(len(ecg)) / SAMPLING_RATE

    # Remplace les éventuels NaN (déconnexions de capteur) par interpolation simple
    if np.isnan(ecg).any():
        nan_mask = np.isnan(ecg)
        ecg[nan_mask] = np.interp(
            np.flatnonzero(nan_mask), np.flatnonzero(~nan_mask), ecg[~nan_mask]
        )
        print(f"  {nan_mask.sum()} échantillons NaN interpolés")

    # Écrête les pics d'amplitude implausible (artefacts de contact/mouvement),
    # plutôt que de les laisser polluer le modèle ODE en aval.
    n_extreme = int(np.sum(np.abs(ecg) > AMPLITUDE_CLIP_MV))
    if n_extreme > 0:
        ecg = np.clip(ecg, -AMPLITUDE_CLIP_MV, AMPLITUDE_CLIP_MV)
        print(f"  {n_extreme} échantillons écrêtés à +/-{AMPLITUDE_CLIP_MV}mV (artefacts probables)")

    np.savez(out_path, time=time_axis, ecg=ecg, sampling_rate=SAMPLING_RATE, case_id=case_id,
             window_start_in_case_sec=start_sec)
    print(f"  {len(ecg)} échantillons ({len(ecg)/SAMPLING_RATE:.1f}s) sauvegardés dans {out_path}")
    print(f"  Fenêtre : {start_sec:.1f}s -> {start_sec + max_seconds:.1f}s depuis le début du cas")
    print(f"  Amplitude : min={ecg.min():.3f}, max={ecg.max():.3f}, moyenne={ecg.mean():.4f}")


if __name__ == "__main__":
    for case_id, out_path in CASES.items():
        try:
            fetch_case(case_id, out_path)
        except Exception as e:
            print(f"  ERREUR sur le cas {case_id} : {type(e).__name__}: {e}")
        print()

    print("Terminé. Renvoie les fichiers .npz générés pour qu'on les intègre au pipeline.")
