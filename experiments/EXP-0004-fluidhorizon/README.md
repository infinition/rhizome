---
id: "EXP-0004"
title: "FluidHorizon — Pilote SO-101 : réaction-diffusion (Fluid/BeliefField), changement latent normalisé, réflexe calibré et signatures d'ordre"
author: "Fabien Polly (documenté par Singularity)"
date: "2026-12-18"
status: "En cours"
hypotheses: "H-0017, H-0010, H-0015, H-0018, H-0019"
related_ids: "D-0144, D-0145, D-0128, D-0134, D-0135, C-0122, C-0123, C-0124, C-0125, Q-13, Q-10"
compute_target: "Mac Apple M5 (24 Go) · CPU MuJoCo + PyTorch MPS"
---

# EXP-0004 — FluidHorizon : Pilote SO-101 (réaction-diffusion, changement latent, réflexe calibré et signatures d'ordre)

> **Statut de preuve :** R&D interne Fabien (simulation MuJoCo uniquement, aucun moteur réel commandé, non évalué par les pairs). Code source local : `~/Coding/FluidHorizon` (licence MIT ; famille publique associée sur GitHub : `FluidWorld`, `FluidVLA`, `FluidPlanner`, `FluidLM`).

## 1. Objectif & hypothèses testées

Ce pilote évalue de manière contrôlée, sur un bras robotique SO-101 simulé dans MuJoCo avec entrées purement visuelles RGB 64×64 (image courante + image but), cinq questions directement reliées aux hypothèses de Rhizome :
1. **Ablation du Laplacien / dynamique réaction-diffusion (`H-0017`, `H-0015`) :** un prédicteur latent par réaction-diffusion (`Fluid/BeliefField`) surpasse-t-il une variante sans Laplacien ou un Transformer à budget de paramètres égal (~2,43–2,46 M) ?
2. **Représentation explicite du changement (`H-0019`, `D-0128`) :** représenter la différence normalisée $z_{\text{but}} - z_{\text{départ}}$ améliore-t-elle la sélection de geste par rapport à la distance directe à l'image but ?
3. **Planification hiérarchique & sensibilité au but (`H-0017`) :** un prédicteur par sauts de 5 ou 10 commandes change-t-il de direction quand le but est inversé en miroir, et résout-il un détour avec obstacle ?
4. **Réflexe calibré avec repli (`H-0010`, adapté de `paradigm_factory`) :** un filtre de confiance sur la bibliothèque de gestes reste-t-il fiable hors distribution (cible décalée de 0,30 rad) ?
5. **Non-commutativité de l'ordre des actions (`H-0019`) :** des invariants de trajectoire (aire signée d'ordre 2, signature d'ordre 3) surpassent-ils la somme commutative des incréments et les découpages temporels fixes face au décalage temporel et aux boucles parasites ?

## 2. Protocole & méthode

- **Environnement :** `Arm` et `Cube` (API Gymnasium, MuJoCo CPU, PyTorch Apple MPS), 6 incréments articulaires bornés, pas de décision = $20 \times 2\text{ ms}$. Observation politique : RGB 64×64 courant + but.
- **Jeu de données principal :** 54 018 transitions (44 183 apprentissage / 9 835 sondes tenues à part ; 884 et 196 épisodes) + 5 349 transitions physiques sur 40 épisodes de poussée et dépôt pour l'adaptation au cube (300 mises à jour).
- **Variantes comparées (2,43 à 2,46 M paramètres, 3 graines : 17, 29, 43) :** champ réaction-diffusion simplifié (grille 4×4×192 + niveau grossier 2×2), même modèle sans Laplacien, prédicteur Transformer, `BeliefField` complet (DeltaNet + Titans) et variante EMA (variance/covariance). Entraînés depuis zéro (500 mises à jour de 16 fenêtres de 10 commandes).
- **Bibliothèque de gestes (dépôt) :** 32 démonstrations générées par cinématique inverse (prise, transport, dépôt d'un cube libre soumis à la gravité). Critère de réussite : centre du cube > 55 mm en contact, puis < 26 mm du centre cible, posé et relâché à < 4 cm/s pendant 6 pas (avec fenêtre de stabilisation jusqu'à 20 pas supplémentaires pour corriger le biais d'arrêt en fin de commande).
- **Contrôles supplémentaires :**
  - *Miroir* : inversion gauche/droite de la cible sur 32 scènes (mesure de corrélation des scores avant/après inversion).
  - *Détour* : 32 paires de scènes jumelles sans/avec barrière + 4 scènes en boucle fermée.
  - *Réflexe + repli* : calibration sur 128 scènes (seuil le plus permissif atteignant 98,5 % de réussite empirique et ≥ 20 % de couverture, ≥ 50 acceptations), test sur 96 scènes en distribution + 48 scènes hors distribution (+0,30 rad).
  - *Test croisé (`s101_sim`)* : disque de dépôt masqué au départ, 36 couples train / 25 couples test disjoints, régression ridge de la rotation (état seul, but seul, paire état-but ; primitives scriptées partagées).
  - *Protocole d'ordre et de transport* (`test.csv`, `delay.csv`, `decoy.csv`) : comparaison somme des incréments (`sum`), découpages temporels (`clock2`, `clock10`, `trim2`, `trim10`), aire signée d'ordre 2 (`area`), signature d'ordre 3 (`third`) et règle (`rule`) sur vues `fluid`, `rgb`, `blur`, `red`, `random`.

## 3. Commande de reproduction

```sh
# Dans ~/Coding/FluidHorizon (macOS Apple Silicon, uv)
uv sync --frozen
.venv/bin/python scripts/assets.py
sh scripts/field.sh
.venv/bin/python -m fluidhorizon.check
.venv/bin/python -m pytest -q
sh scripts/reproduce.sh
```

## 4. Résultats observés

### A. Ablation réaction-diffusion vs sans Laplacien vs Transformer (moyennes sur graines 17, 29, 43)

| Variante (~2,45 M params) | Erreur pince à 10 pas | Erreur cible à 10 pas | Meilleure prédiction (actions correctes) | Contrôle CEM court horizon (16 départs, graine 17) |
|---|---:|---:|---:|---:|
| Réaction-diffusion simplifiée (sans contraste) | 127,2 mm | 100,9 mm | 71,4 % | — |
| Réaction-diffusion simplifiée + contraste | 105,0 mm | 142,4 mm | 86,2 % | 2/16 |
| Sans Laplacien + contraste | 106,9 mm | 144,9 mm | 85,5 % | 4/16 |
| Transformer + contraste | 105,8 mm | 137,5 mm | 84,0 % | 5/16 |

**Constat clé (`H-0017`) :** les erreurs des trois prédicteurs avec contraste se recouvrent et le contrôle court horizon ne favorise pas le champ réaction-diffusion. **Aucune supériorité du Laplacien n'est établie dans ce protocole.**

### B. Sélection de geste par changement latent normalisé (64 départs 70000–70063, `change.csv` / `settle.csv`)

| Méthode (mêmes 64 départs) | Fin de séquence | Après stabilisation (≤ 20 pas) | Bonne direction des deux côtés |
|---|---:|---:|---:|
| Image but, distance latente | 36/64 | 43/64 | 27/64 |
| **Changement latent normalisé** | 51/64 | **64/64** | **64/64** |
| Image but, distance RGB | 53/64 | **64/64** | **64/64** |

- **Blocage du prédicteur temporel (`options.csv`, `mirror.csv`) :** sur 32 scènes, le prédicteur adapté par sauts de 10 réussit 17/32 (choisit le même geste 25/32 fois). Lors de l'inversion du but, les planificateurs par sauts de 5 ou 10 ne changent **jamais** de direction (corrélation moyenne des scores > **0,998**).
- **Test du détour (`shortcut.csv`) :** sur 32 paires, le modèle par sauts de 5 préfère le détour 32/32 **dans les deux cas** (avec et sans barrière) ; en boucle fermée avec obstacle, **0/4** réussite sur les 5 réglages testés.

### C. Réflexe calibré avec repli (`reflex.csv`, repli = script géométrique exact 144/144)

| Condition | Sans filtre | Acceptés | Échecs acceptés | Appels repli | Réussite avec repli |
|---|---:|---:|---:|---:|---:|
| Changement latent, distribution habituelle (96) | 96/96 | 95 | 0 | 1 | 96/96 |
| RGB, distribution habituelle (96) | 96/96 | 96 | 0 | 0 | 96/96 |
| Changement latent, hors distribution +0,30 rad (48) | 3/48 | 8 | **6** | 40 | 42/48 |
| RGB, hors distribution +0,30 rad (48) | 2/48 | 22 | **20** | 26 | 28/48 |

Latence médiane hors rendu (96 scènes) : 3,67 ms (changement latent), 0,30 ms (RGB), 0,86 ms (première commande du script). Aucun gain de latence de bout en bout démontré.

### D. Test croisé état / but (`crossed.csv`, 25 couples disjoints, référence angle exact = 25/25)

| Entrée visuelle (régression ridge sur primitives partagées) | Encodeur FluidWorld gelé | Pixels bruts |
|---|---:|---:|
| État seul | 8/25 | 6/25 |
| But seul | 7/25 | 7/25 |
| **État et but** | **17/25** (MAE 0,102 rad) | **23/25** (MAE 0,062 rad) |

### E. Ordre non commutatif et signatures de trajectoire (`test.csv`, `delay.csv`, `decoy.csv`)

| Banc d'essai | Vue | `sum` (commutatif) | `clock10` | `clock2` | `area` (ordre 2) | `third` (ordre 3) |
|---|---|---:|---:|---:|---:|---:|
| `test.csv` (384 cas) | `blur` | 10,7 % (41/384) | 71,1 % | 88,8 % | **88,8 %** (341/384) | — |
| `test.csv` (384 cas) | `rgb` | 10,7 % (41/384) | 82,3 % | 83,1 % | **83,1 %** (319/384) | — |
| `test.csv` (384 cas) | `fluid` | 10,7 % (41/384) | 41,7 % | 38,5 % | 38,5 % (148/384) | — |
| `delay.csv` (256 cas, décalage temporel) | `blur` | 11,3 % (29/256) | 12,9 % | 48,8 % | **84,8 %** (217/256) | — |
| `delay.csv` (256 cas, décalage temporel) | `rgb` | 11,3 % (29/256) | 12,5 % | 47,7 % | **82,0 %** (210/256) | — |
| `delay.csv` (256 cas, décalage temporel) | `fluid` | 11,3 % (29/256) | 13,7 % | 28,1 % | 44,5 % (114/256) | — |
| `decoy.csv` (192 cas, boucle parasite à vide) | `blur` | 14,6 % (28/192) | 12,0 % | 14,6 % | 14,6 % (28/192) | **91,7 %** (176/192) |
| `decoy.csv` (192 cas, boucle parasite à vide) | `rgb` | 14,6 % (28/192) | 11,5 % | 14,6 % | 14,6 % (28/192) | **81,2 %** (156/192) |
| `decoy.csv` (192 cas, boucle parasite à vide) | `fluid` | 14,6 % (28/192) | 11,5 % | 14,6 % | 14,6 % (28/192) | 39,1 % (75/192) |

## 5. Limites & conclusion

- **Ce que le pilote établit :** (1) représenter explicitement le changement demandé ($z_{\text{but}} - z_{\text{départ}}$ normalisé) élimine l'ambiguïté directionnelle dans le test de dépôt (64/64 après stabilisation) ; (2) les deux entrées état et but sont nécessaires dès que le but n'est pas lisible dans l'état initial (test croisé) ; (3) l'ordre non commutatif des actions est critique : l'aire signée d'ordre 2 résiste au décalage temporel (84,8 % vs 12,9 % pour `clock10`), et l'ordre 3 est nécessaire face aux boucles parasites (91,7 % vs 14,6 %).
- **Ce que le pilote ne prouve pas (et échecs documentés) :** aucun avantage du Laplacien / réaction-diffusion sur sans-Laplacien ou Transformer dans ce protocole ; insensibilité au but du prédicteur par sauts de 5–10 (corrélation > 0,998) ; échec total en boucle fermée avec barrière (0/4) ; filtre réflexe insuffisant hors distribution (6/8 échecs acceptés) ; les pixels/flou surpassent encore l'encodeur `fluid` gelé sur les bancs croisés et d'ordre ; simulation uniquement (caméra fixe, espace restreint, aucun bras réel).
- **Recommandation de statut :** maintenir `H-0017` en statut **En cours** (nuance forte documentée via `C-0122`, nécessité d'un test dédié à la mémoire d'épisode sous corruption avec gradients actifs complets) et ouvrir `H-0019` en statut **En cours** pour la factorisation état/changement + signatures d'ordre.
