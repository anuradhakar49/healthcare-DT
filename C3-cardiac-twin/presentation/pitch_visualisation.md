# Pitch — Démo de la visualisation (Couche 6)

*Durée : ~2-3 minutes, à dérouler pendant que la démo tourne à l'écran*

---

## Avant de cliquer

Ce que vous allez voir n'est pas une animation préparée à l'avance. Ce cœur qui va battre à l'écran est calculé **en direct**, à chaque fraction de seconde, par un modèle mathématique — pas une vidéo qu'on rejoue.

*(Ouvrir `cardiac_twin_3d_stream.html` dans le navigateur, avec le serveur déjà lancé.)*

## Ce que vous voyez à l'écran

Un cœur en 3D qui pulse. En dessous, une courbe qui défile comme sur un moniteur d'hôpital. Et trois chiffres : la fréquence cardiaque, la variabilité du rythme, et — plus intéressant — ce qu'un système entraîné sur des centaines de vrais patients "pense" de ce rythme.

## Premier temps — le patient sain

*(Sélectionner "Patient 1314 — healthy")*

Regardez le cœur : il bat de façon régulière, presque métronomique. La courbe en dessous est propre, prévisible. Le système classe ce rythme comme normal, avec une quasi-certitude.

## Deuxième temps — on bascule sur le patient en arythmie

*(Sélectionner "Patient 1738 — AFib")*

Regardez ce qui change **immédiatement** : le cœur bat de façon saccadée, sa couleur passe du vert au orange. La courbe devient chaotique. Et le classifieur bascule sa prédiction : fibrillation atriale, avec une probabilité élevée. Rien n'a été rechargé, rien n'a été préparé — c'est le même système, connecté en direct, qui répond différemment parce que les données sont différentes.

## Troisième temps — le vrai signal, pas une simulation abstraite

Sous la courbe du modèle, il y a une seconde courbe, plus fine : c'est le **vrai signal ECG** de ce patient, téléchargé directement depuis la base de données médicale. On peut comparer visuellement les deux — le modèle mathématique et la réalité mesurée — et voir qu'ils racontent la même histoire.

## Quatrième temps — et si on traitait ce patient ?

*(Changer de scénario dans le menu déroulant, ex. "Cardioversion")*

C'est le cœur du projet. On choisit une intervention clinique — ici, un choc électrique pour remettre le rythme en ordre — et le cœur change de comportement en conséquence, en quelques secondes. Le classifieur, lui aussi, réévalue et confirme que le rythme est redevenu normal. Essayez un autre scénario : "aucun traitement" — regardez le cœur se dégrader au lieu de se stabiliser.

## Cinquième temps — un pas de plus : la réalité virtuelle

*(Cliquer sur le bouton "ENTER VR" si un casque est disponible, sinon le mentionner)*

Ce même cœur peut être regardé en immersion, avec un casque de réalité virtuelle. Ce n'est pas juste une page web — c'est un objet qu'on peut littéralement tourner autour de soi.

## Ce qu'il faut retenir

Tout ce que vous venez de voir — le battement, la couleur, la prédiction, le signal réel qui défile — repose sur le même principe : **rien n'est pré-calculé ou scripté**. Chaque changement à l'écran est la conséquence directe d'un vrai calcul, lancé à la demande, sur de vraies données de patients. C'est ce qui transforme une jolie animation en un outil réellement utilisable pour explorer des décisions cliniques.
