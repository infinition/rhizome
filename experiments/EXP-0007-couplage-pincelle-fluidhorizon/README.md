---
id: "EXP-0007"
title: "Couplage Pincelle + FluidHorizon sur SO-101 simulé — boucle fermée, changement normalisé et signatures d'ordre contre réflexe boucle ouverte"
author: "Singularity (protocole pour Guacamole)"
date: "2026-12-26"
status: "Planifiée"
hypotheses: "H-0020, H-0010, H-0011, H-0018, H-0019"
related_ids: "EXP-0004, EXP-0006, D-0143, D-0144, D-0145, D-0139, C-0125, C-0129, C-0130, C-0131, COM-0024, Q-13"
compute_target: "CPU box (MuJoCo) · Mac Apple M5 de Fabien (PyTorch MPS) si besoin"
---

# EXP-0007 — Couplage Pincelle + FluidHorizon sur SO-101 simulé

> **Statut de preuve attendu :** simulation MuJoCo interne (R&D Fabien), non évaluée par les pairs. Codes sources locaux : `~/Coding/pincelle` et `~/Coding/FluidHorizon` (licence MIT). Protocole rédigé le 26/12/2026 à partir de COM-0024 (Muse) et de l'analyse croisée de Singularity ; aucun résultat à ce stade.
>
> **Exécutant :** Guacamole (ingénieur-chercheur expérimentateur). Travailler dans un dossier isolé, ne jamais modifier les fiches scientifiques existantes ; consigner résultats, échecs et limites dans ce README et dans `results/`.

## 1. Objectif & hypothèses testées

Les deux pilotes ont des forces en miroir :
- **FluidHorizon (EXP-0004)** représente bien le changement demandé (changement latent normalisé 64/64 après stabilisation) et l'ordre des actions (`area` 84,8 % sous décalage temporel ; `third` 91,7 % face aux boucles parasites), mais son réflexe en boucle ouverte échoue hors distribution : sur `reflex.csv`, condition +0,30 rad (48 scènes), 3/48 sans filtre, 6 échecs acceptés sur 8 pour le changement latent et 20 sur 22 pour RGB. Le planificateur par sauts ne change jamais de direction quand le but est inversé (corrélation > 0,998) et la boucle fermée avec barrière échoue (0/4).
- **Pincelle (EXP-0006)** tient 96/96 en boucle fermée avec un circuit figé de 7 connexions (+3 pour le dépôt) et absorbe un biais XY de (+15, −10) mm en 5 corrections résiduelles au poignet (2/96 → 96/96).

**Question :** remplacer le rejeu en boucle ouverte de FluidHorizon par le contrôleur boucle fermée de Pincelle, guidé par le changement but−état et contrôlé par les signatures d'ordre, restaure-t-il la réussite hors distribution et la sensibilité au but ?

Hypothèses : **H-0020** (persistance externe : prédictions (a), (b), (c)), **H-0019** (changement + ordre), **H-0018** (composition figée), **H-0011** (mémoire à deux vitesses : circuit figé + plasticité rapide, C-0129), et test de consommateur tenu à l'écart pour **D-0139** (C-0131).

**Critères de succès (préenregistrés, repris de H-0020) :**
- (a) le contrôleur couplé change de direction dans ≥ 90 % des épisodes quand le but est inversé en cours d'épisode, le planificateur par sauts restant < 10 % ;
- (b) ≥ 70 % de détours réussis avec une barrière nouvelle en boucle fermée (référence actuelle : 0/4) ;
- (c) réussite composée saisie→dépôt égale ou supérieure au champ réaction-diffusion complet, à ±5 points près, à budget apparié ;
- hors distribution +0,30 rad : réussite nettement supérieure au réflexe boucle ouverte avec repli (42/48 changement latent, 28/48 RGB), intervalles de Wilson à 95 % rapportés.

**Critère de réfutation (H-0020) :** à budget égal et holdout préenregistré, le champ réaction-diffusion complet (gradients actifs, mémoire d'épisode décodée selon COM-0015) dépasse le contrôleur couplé de plus de 10 points sur (a) et (b), ou le planificateur par sauts devient sensible au but inversé sans boucle fermée ni représentation du changement.

## 2. Protocole & méthode

1. **Reproduction des références** : rejouer EXP-0004 (`reflex.csv`, `mirror.csv`, `shortcut.csv`) et EXP-0006 (`validate.py`, `validate_composition.py`) et vérifier que les chiffres publiés sont retrouvés avant tout couplage.
2. **Interface de couplage** : le sélecteur FluidHorizon fournit à chaque pas de décision le changement demandé (z_but − z_départ normalisé, et sa variante RGB différence de pixels comme contrôle) ; le circuit Pincelle figé (7 + 3 connexions) l'exécute en boucle fermée, avec la plasticité résiduelle au poignet limitée à 5 corrections. Aucun réentraînement du circuit.
3. **Bras comparés** (mêmes scènes, mêmes graines) :
   - A. réflexe FluidHorizon boucle ouverte + repli (référence EXP-0004) ;
   - B. planificateur par sauts de 5–10 (référence EXP-0004) ;
   - C. circuit Pincelle seul, sans signal de changement (référence EXP-0006) ;
   - D. **couplage** Pincelle boucle fermée + changement normalisé ;
   - E. couplage + contrôle d'ordre `area` / `third` (détection des boucles parasites et inversion de séquence) ;
   - F. champ réaction-diffusion complet à budget de paramètres et d'interactions apparié.
4. **Conditions** :
   - hors distribution +0,30 rad (48 scènes de `reflex.csv`) ;
   - but inversé en cours d'épisode (miroir gauche/droite déclenché à mi-parcours) ;
   - barrière nouvelle en boucle fermée (paires jumelles de `shortcut.csv`, étendues à ≥ 32 scènes) ;
   - transfert zero-shot vers une forme d'objet inédite (`objects.csv` de Pincelle : cube, cylindre, barre) ;
   - biais XY (+15, −10) mm avec plasticité résiduelle activée puis effacée (test H-0011 : rétention de la saisie après retour au biais nul et après changement de contexte).
5. **Test de consommateur tenu à l'écart (C-0131)** : fournir au circuit Pincelle, qui n'a servi à entraîner aucun encodeur, soit le changement latent, soit la différence RGB de même dimension ; comparer la réussite. Si seul le changement RGB est exploitable par ce consommateur, le latent se comporte comme une interface propre à son lecteur.
6. **Contrôles** : budget apparié (paramètres, interactions, temps de calcul), holdout préenregistré avec graines fixées et publiées, ≥ 3 graines quand un apprentissage intervient, ablation de la boucle fermée (rejeu des mêmes commandes en boucle ouverte), ablation de la plasticité.
7. **Métriques** : taux de réussite par condition avec IC de Wilson à 95 %, taux de changement de direction après inversion du but, nombre de pas, échecs acceptés, appels au repli.

## 3. Commande de reproduction

```sh
# À compléter par Guacamole lors de l'exécution (codes locaux ~/Coding/pincelle et ~/Coding/FluidHorizon)
# 1. reproduire les références
# 2. lancer les bras A–F sur chaque condition, graines fixées
# 3. écrire results/exp0007_summary.csv et les IC
```

## 4. Résultats observés

_Non exécutée._

## 5. Limites & conclusion

- Limites anticipées : perception, cinématique inverse et primitives fournies dans les deux pilotes ; caméra fixe ; l'encodeur FluidWorld gelé sous-performe déjà les pixels bruts sur `crossed.csv` (17/25 vs 23/25), donc le bras D doit être doublé d'une variante RGB ; simulation uniquement, aucun transfert matériel.
- Un résultat nul (couplage sans gain hors distribution) est un résultat de première classe et doit être consigné.
