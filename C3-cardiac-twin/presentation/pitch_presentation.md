# Pitch — Jumeau numérique de patient cardiaque

*Durée de lecture : ~4-5 minutes à l'oral*

---

## L'accroche

Imaginez un patient qui développe une arythmie cardiaque pendant une opération. Le chirurgien et l'anesthésiste doivent décider vite : on ralentit le cœur ? On le régularise ? On corrige d'abord un déséquilibre chimique dans le sang ? Chaque option a un effet différent, et on ne peut pas "essayer" sur le vrai patient pour voir.

Ce projet construit un **jumeau numérique** de ce patient — une version simulée de son cœur qui réagit, en temps réel, exactement comme le vrai cœur réagirait à ces différentes options. Pas une animation scriptée : un vrai modèle qui calcule sa réponse.

## Le problème, concrètement

Les arythmies qui apparaissent pendant une chirurgie ont un comportement différent de celles qu'on voit ailleurs — stress opératoire, anesthésie, changements chimiques rapides dans le corps. La plupart des bases de données ECG publiques viennent d'environnements ambulatoires classiques, pas du bloc opératoire. On a utilisé une base de données spécifiquement construite pour ce contexte : **VitalDB**, 482 patients chirurgicaux, validée par des anesthésistes.

## Ce qu'on a construit, en une phrase

Un cœur simulé qui bat au rythme d'un vrai patient, qu'on peut "quoi si" — qu'est-ce qui se passe si on le traite avec tel médicament, si on corrige tel déséquilibre, si on ne fait rien — et qu'on peut regarder battre en 3D, y compris en réalité virtuelle.

## Deux patients, une histoire claire

- **Patient 1 (39 ans, sain)** — rythme cardiaque parfaitement normal, sert de référence.
- **Patient 2 (57 ans, greffe rénale)** — arrive au bloc avec un cœur normal, développe une **fibrillation atriale** en cours d'intervention, dans un contexte d'insuffisance rénale et de déséquilibre en potassium. Un vrai cas clinique, pas un exemple inventé.

## Comment ça marche, sans jargon

Le système a six étages, chacun avec un rôle précis :

1. **On récupère les données** — le vrai signal électrique du cœur du patient, directement depuis la base de données médicale.
2. **On reconstitue le signal** — s'il manque un bout, un signal réaliste le remplace automatiquement, sans jamais tromper l'utilisateur sur son origine.
3. **Le cœur du système : un modèle mathématique du cœur** — pas une image qui bouge, un vrai modèle physique qui simule comment une cellule cardiaque réagit à une impulsion électrique. À côté, un second outil — entraîné sur **459 vrais patients** — sait reconnaître si un rythme ressemble à une fibrillation atriale, avec 91% de réussite sur des patients qu'il n'a jamais vus.
4. **Les scénarios "et si ?"** — neuf situations cliniques différentes : et si on traite avec tel médicament ? Et si on ne traite pas ? Et si on corrige juste la chimie du sang ?
5. **Le pont entre le calcul et l'écran** — un service qui tourne en continu et répond en temps réel à chaque changement de scénario.
6. **La visualisation** — un cœur en 3D qui bat, change de couleur si le rythme devient anormal, et qu'on peut regarder avec un casque de réalité virtuelle.

## Ce qui rend ça crédible, pas juste joli

- Le modèle n'a pas juste "l'air" de battre irrégulièrement pour le patient malade — sa variabilité de rythme calculée (25%) colle précisément à ce qu'on mesure sur les vraies données (25,1%).
- L'outil de reconnaissance a été testé sur 115 patients qu'il n'avait **jamais vus** à l'entraînement — pas de triche.
- Le vrai signal ECG a été téléchargé, vérifié, et comparé au signal reconstitué — les deux se ressemblent, avec le vrai en plus riche.
- Tout — l'API, les connexions en direct, les cas d'erreur — a été testé avec de vraies requêtes, pas juste "ça a l'air de marcher".

## Les limites, assumées sans détour

Ce n'est pas un outil médical certifié. Le modèle du cœur simule une seule cellule, pas tout le tissu cardiaque. Le signal réel n'est disponible que sur une fenêtre d'une minute. La réalité virtuelle fonctionne, mais un seul utilisateur à la fois — pas encore un vrai espace partagé. On le dit clairement plutôt que de le cacher : c'est ce qui rend le reste crédible.

## Pourquoi c'est intéressant

Ce projet montre qu'on peut construire, à partir de données cliniques réelles et de méthodes accessibles, un système qui ne se contente pas de *décrire* un patient — il permet de **explorer ce qui pourrait lui arriver**, visuellement, en direct, avec des chiffres qui tiennent la route derrière chaque image.
