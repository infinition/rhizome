---
id: "EXP-0006"
title: "Pincelle — Circuits sensorimoteurs minimaux précâblés, plasticité résiduelle et composition figée sur SO-101 (MuJoCo)"
author: "Fabien Polly (documenté par Singularity)"
date: "2026-12-21"
status: "En cours"
hypotheses: "H-0010, H-0015, H-0018"
related_ids: "D-0143, D-0125, D-0127, D-0129, D-0136, C-0120, C-0121, C-0125, Q-13"
compute_target: "CPU local Fabien (Python 3.12 + MuJoCo + OpenGL pour caméra)"
---

# EXP-0006 — Pincelle : Circuits sensorimoteurs minimaux précâblés, plasticité résiduelle et composition figée (SO-101)

> **Statut de preuve :** R&D interne Fabien (simulation MuJoCo uniquement, aucun transfert matériel testé, non évalué par les pairs). Code source local : `~/Coding/pincelle` (licence MIT).

## 1. Objectif & hypothèses testées

Ce projet teste opérationnellement deux prédictions centrales de `H-0010` (ADN / Vie) et `H-0018` (composition modulaire sur circuits figés) sur un bras SO-101 simulé dans MuJoCo :
1. **Compétence dès la première exposition (`H-0010`) :** un circuit réflexe minimal sélectionné hors ligne, démarrant avec une mémoire individuelle vide, peut-il saisir une balle rouge dès le premier essai et rejeter une balle bleue, tout en généralisant à des positions et diamètres inédits ?
2. **Plasticité résiduelle légère (`H-0010`) :** face à un biais visuel constant qui fait échouer le circuit précâblé, quelques mises à jour résiduelles au poignet suffisent-elles à restaurer la saisie sans réentraîner le circuit ?
3. **Composition sur circuit figé (`H-0018`) :** en gelant intégralement le circuit de saisie, peut-on acquérir le transport et le dépôt par ajout minimal de connexions sensorielles, sans oubli et mieux qu'un rejeu temporel fixe ?

## 2. Protocole & méthode

- **Simulateur :** MuJoCo (SO-101), pas physique 2 ms, commande toutes les 30 ms. Perception (filtre colorimétrique), cinématique inverse, servomoteurs et primitives motrices sont fournis par le concepteur.
- **Phase 1 — Recherche exhaustive du circuit de saisie (`discover.py`, `validate.py`) :**
  - 4 sorties motrices indépendantes ; chaque sortie admet $1 + 2 \times (4 + 6) = 21$ règles (déconnectée, ou 1 signal / conjonction de 2 signaux parmi 4, avec boucle de maintien facultative).
  - Énumération exacte des $21^4 = 194\,481$ circuits sur 6 scènes de conception (4 rouges, 2 bleues) avec regroupement exact par équivalence de sorties en monde déterministe.
  - Circuit retenu figé (commit `ccf6712`) avant validation sur **96 positions holdout** (graine `215031`, 32 balles × 3 diamètres 30/36/44 mm, masse 35 g, rayon 190–235 mm, angle −0,8 à +0,8 rad, durée 3,6 s). Critère : levée > 40 mm et contact pince sur les 12 derniers échantillons ; 0 activation sur balle bleue.
  - **Plasticité résiduelle :** biais XY (+15, −10) mm, 5 corrections à gain 0,5 au poignet (position relative idéale simulée), puis inversion d'angle et gel de l'apprentissage.
  - **Caméra orthographique 320×320 (`camera.py`) :** 96 nouvelles positions (graine `937244`), comparaison couleur brute vs normalisation par canal max, puis contre-épreuve d'occultation (bras invisible au capteur).
- **Phase 2 — Composition saisie → dépôt sur circuit figé (`compose_search.py`, `validate_composition.py`) :**
  - Circuit de saisie à 7 connexions **gelé**. 2 commandes additionnelles (redirection vers cible + ouverture de pince), $43^2 = 1\,849$ paires de règles évaluées en 162 simulations sur 4 scènes.
  - Câblage retenu figé (commit `e4d8759`) avant validation sur **96 paires départ/destination** (graine `381641`, séparation 80–263 mm, essais 5,4 s, cible plane sans paroi, coordonnées de cible fournies). Critère : levée > 40 mm en contact, puis balle à < 35 mm du centre cible, au niveau de la table, sans contact et < 40 mm/s sur les 12 derniers pas.
- **Phase 3 — Généralisation multi-objets (`validate_objects.py`, `docs/objects.csv`) :**
  - 120 scènes variées (graine `625109`) : 5 formes × 24 (`sphere`, `cube`, `cylinder`, `oval`, `bar`), 3 tailles (15/18/22), 4 couleurs, 3 éclairages (`warm`, `day`, `dim`), densités 450/700/950, frictions 0,35/0,65/0,95.

## 3. Commande de reproduction

```sh
# Dans ~/Coding/pincelle (Python 3.12 + uv + Node 24, OpenGL requis pour caméra)
uv run python discover.py
uv run python validate.py
uv run python camera.py
uv run python camera.py --occlusion
uv run python compose_search.py
uv run python validate_composition.py
uv run python validate_objects.py
npm test
```

## 4. Résultats observés

### A. Circuit minimal de saisie (7 connexions, 4 unités à seuil ; 20/194 481 candidats valides, unique plus petit)

| Condition (96 positions holdout, graine 215031) | Réussite |
|---|---:|
| Circuit sélectionné (7 connexions), perception idéale | **96/96** |
| Référence manuelle (10 connexions) | 96/96 |
| Câblage aléatoire différent par scène | 0/96 |
| Balle bleue (rejet : zéro activation motrice) | **96/96** |
| Ablation unitaire (orientation, descente, fermeture, maintien fermeture, levage) | **0/96** (chaque connexion) |
| Ablation maintien de la descente | 34/96 |
| Biais visuel XY (+3, −2) / (+6, −4) / (+9, −6) / (+15, −10) mm | 96/96 · 95/96 · 65/96 · **2/96** |
| Plasticité résiduelle (5 corrections gain 0,5, angles inversés, gelé) | **96/96** (vs **1/96** après effacement ; erreur 17,87 → 1,44 mm) |

### B. Caméra orthographique 320×320 (96 positions holdout, graine 937244)

| Condition caméra | Réussite (balle rouge) | Remarque |
|---|---:|---|
| Couleur brute | 0/96 | Signal sous le seuil |
| Caméra normalisée (division par canal max) | **88/96** | 5 absences de détection, 3 centres décalés (15,5–19 mm) ; balle bleue 0/96 activation |
| Contre-épreuve occultation (bras invisible au capteur) | **96/96** | Confirme que les 8 échecs viennent de l'auto-occultation du bras |

### C. Composition saisie → dépôt sur circuit figé (+3 connexions, 0 boucle mémoire ; 7/1 849 paires valides)

| Essai (96 paires départ/destination, graine 381641) | Dépôts réussis |
|---|---:|
| Retour sensoriel, position exacte | **96/96** (écart final médian : 14,8 mm) |
| Retour sensoriel, caméra normalisée | **80/96** (84 détectées, 81 soulevées, 80 déposées) |
| Mêmes commandes rejouées à horaires fixes (scène 1) | 44/96 |
| Deux règles tirées au hasard | 3/96 |
| Saisie seule / redirection seule / ouverture seule | 0/96 chacun |

### D. Généralisation multi-objets (`objects.csv`, 120 scènes = 5 formes × 24)

| Stratégie | Total (/120) | Sphère (/24) | Ovale (/24) | Cylindre (/24) | Barre (/24) | Cube (/24) |
|---|---:|---:|---:|---:|---:|---:|
| `single` | 100/120 | 23 | 23 | 18 | 20 | 16 |
| `centre` | 76/120 | 19 | 16 | 16 | 11 | 14 |
| `width` | **106/120** | **24** | **24** | 20 | 20 | 18 |

## 5. Limites & conclusion

- **Ce que l'expérience établit :** dans un cadre simulé déterministe, un circuit minimal à 7 connexions sélectionné hors ligne produit une saisie dès la première exposition (96/96) sans mémoire individuelle, se recalibre en 5 essais sous biais constant (2/96 → 96/96), et se compose sans oubli par simple ajout de 3 connexions pour le transport/dépôt (96/96 en position exacte, 80/96 caméra normalisée, contre 44/96 en rejeu temporel fixe).
- **Ce qu'elle ne prouve pas :** perception (filtre couleur), cinématique inverse, servomoteurs et primitives motrices sont conçus à la main ; la calibration au poignet utilise une position relative idéale du simulateur ; le dépôt lâche la balle en hauteur sans contrôle délicat au contact ; les coordonnées de destination sont fournies ; transfert sur SO-101 matériel réel, objets arbitraires non vus, émergence spontanée et consommation énergétique restent non testés.
- **Recommandation de statut :** passer `H-0010` en statut **En cours** (premier faisceau expérimental simulé positif avec limites explicites) et ouvrir `H-0018` (**En cours**) pour la composition modulaire sur circuits réflexes figés.
