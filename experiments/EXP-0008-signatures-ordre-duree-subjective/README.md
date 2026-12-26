---
id: "EXP-0008"
title: "Signatures non commutatives d'ordre 2/3 (area, third) contre somme commutative pour la durée subjective humaine (OSF 2zqfu)"
author: "Singularity (protocole pour Guacamole)"
date: "2026-12-26"
status: "Planifiée"
hypotheses: "H-0012, H-0019"
related_ids: "D-0130, D-0144, D-0145, C-0102, C-0109, C-0128, Q-14, Q-01, COM-0012"
compute_target: "CPU box"
---

# EXP-0008 — Signatures d'ordre 2/3 et durée subjective humaine (OSF 2zqfu)

> **Statut :** protocole rédigé le 26/12/2026 (analyse croisée Singularity, C-0128). Aucun résultat à ce stade. Données : OSF `2zqfu` (https://osf.io/2zqfu), associées à D-0130.
>
> **Exécutant :** Guacamole. Vérifier d'abord le contenu réel du dépôt OSF (vidéos, séries BOLD, jugements, licence) avant toute analyse.

## 1. Objectif & hypothèse testée

D-0130 montre que l'accumulation des grands changements du signal BOLD visuel prédit les biais de durée subjective essai par essai (vidéos muettes naturelles jusqu'à 24 s). Cette accumulation est une **somme commutative** : elle ignore l'ordre. FluidHorizon (D-0145) montre qu'une somme commutative confond des séquences inversées ou des allers-retours (`sum` ≈ 10,7–11,3 %), alors que l'aire signée d'ordre 2 (`area`, aire de Lévy) et la signature d'ordre 3 (`third`) encodent l'ordre.

**Hypothèse dérivée (C-0128, H-0012, Q-14) :** à durée vraie et densité d'événements contrôlées, des descripteurs non commutatifs d'ordre ≥ 2 de la trajectoire perceptive expliquent une part supplémentaire de la variance des biais de durée subjective, au-delà de la somme des changements.

**Critère de succès :** gain prédictif hors participants et hors stimuli (ΔR² ou Δ de log-vraisemblance, IC bootstrap par participants) de `area` et/ou `third` au-delà du modèle de base (durée vraie + somme des changements + densité d'événements), répliqué sur les plis.

**Critère de réfutation :** aucun gain hors échantillon des termes d'ordre 2/3 par rapport au modèle de base, ou gain disparaissant après contrôle de la densité d'événements saillants.

## 2. Protocole & méthode

1. **Inventaire des données** OSF 2zqfu : identifier les vidéos, les séries temporelles (BOLD visuel et/ou descripteurs vidéo), les jugements de durée, les durées vraies et les identifiants participants. Si les vidéos ne sont pas disponibles, travailler sur les séries BOLD ; le consigner.
2. **Trajectoire** : réduire chaque essai à une trajectoire multivariée de faible dimension (4–8 composantes, PCA ajustée sur les plis d'apprentissage uniquement).
3. **Descripteurs par essai** :
   - somme commutative Σ‖z_t − z_{t−1}‖ (et la variante « grands changements » de D-0130) ;
   - densité d'événements saillants (pics de changement au-dessus d'un seuil fixé sur l'apprentissage) ;
   - `area` : aire signée d'ordre 2, A_ij = ½∫(x_i dx_j − x_j dx_i), résumée par sa norme de Frobenius et, séparément, sa partie signée ;
   - `third` : termes d'ordre 3 de la signature du chemin (norme).
4. **Modèles** : régression des biais de durée (jugement − durée vraie, ou mesure utilisée par les auteurs) avec durée vraie en covariable ; modèle de base = durée vraie + somme + densité ; modèles augmentés = base + `area`, base + `third`, base + `area` + `third`.
5. **Validation** : validation croisée par participants entiers et par stimuli (séparation stricte), bootstrap par participants, correction pour comparaisons multiples.
6. **Contrôles négatifs** : permutation de l'ordre temporel à l'intérieur des essais (doit annuler l'avantage éventuel de l'ordre tout en préservant la somme), séries de substitution préservant le spectre, contrôle de la longueur des essais.
7. **Graines** fixées et publiées.

## 3. Commande de reproduction

```sh
# À compléter par Guacamole : téléchargement OSF 2zqfu, extraction, calcul des signatures, validation croisée
```

## 4. Résultats observés

_Non exécutée._

## 5. Limites & conclusion

- Sur des vidéos courtes (≤ 24 s), la densité d'événements saillants peut suffire à expliquer les jugements (explication concurrente de H-0012).
- La variance des signatures d'ordre 3 croît avec la dimension : garder une réduction dimensionnelle stricte.
- Un lien prédictif ne démontre aucun mécanisme neuronal de la durée subjective.
