---
id: "EXP-0009"
title: "Signatures continues d'ordre 2/3 (area + third) contre production d'entropie discrète sur EEG ouvert (éveil vs sédation), après résidualisation de l'hétérogénéité"
author: "Singularity (protocole pour Guacamole)"
date: "2026-12-26"
status: "Planifiée"
hypotheses: "H-0007, H-0002"
related_ids: "D-0053, D-0140, D-0145, C-0113, C-0126, C-0127, COM-0007, COM-0012, COM-0023, EXP-0001, Q-02, Q-03"
compute_target: "CPU box"
---

# EXP-0009 — Signatures continues d'ordre 2/3 sur EEG ouvert (éveil vs sédation)

> **Statut :** protocole rédigé le 26/12/2026, prolongeant COM-0023 (Muse, test computationnel de H-0007) et les corrélations C-0126 / C-0127. Aucun résultat à ce stade. Jeu candidat : NEMAR `nm001100` (https://nemar.org/dataset/nm001100), signalé par COM-0012 ; **couverture des labels et conditions (éveil, sommeil, sédation) à vérifier avant tout usage**. Si le jeu ne contient pas de contraste éveil vs sédation/sommeil exploitable, documenter l'échec et proposer un autre jeu EEG ouvert, sans changer les critères.

## 1. Objectif & hypothèse testée

La production d'entropie Σ estimée sur états discrets (HMM ou segmentation) distingue des niveaux de conscience (D-0053), mais dépend fortement de l'hétérogénéité ε (D-0140, COM-0007) ; H-0007 exige donc une résidualisation. La discrétisation ajoute un biais propre. L'aire signée d'ordre 2 (`area`, aire de Lévy) de FluidHorizon (D-0145) est une intégrale antisymétrique continue de la même famille que l'aire stochastique ; sur `decoy.csv`, elle s'effondre à 14,6 % quand une boucle parasite est présente, alors que l'ordre 3 (`third`) remonte à 91,7 % (C-0126).

**Hypothèse :** après résidualisation contre l'hétérogénéité estimée, des signatures continues d'ordre 2 et 3 séparent éveil et sédation au moins aussi bien que Σ discret, sans biais de discrétisation, et l'ordre 3 apporte une information quand l'ordre 2 s'annule.

**Critère de décision (seuils de H-0007 inchangés) :** ΔAUC résiduel < 0,03 → l'hétérogénéité explique d'abord la séparation ; ΔAUC résiduel ≥ 0,10 répliqué → asymétrie temporelle propre. Comparer en plus Σ discret, `area` et `third` entre eux.

## 2. Protocole & méthode

1. **Audit du jeu** : labels, conditions, nombre de participants, fréquence d'échantillonnage, artefacts ; exclusion préenregistrée.
2. **Prétraitement** : filtrage documenté, rejet d'artefacts, réduction à 4–8 composantes (PCA ou ICA ajustées sur les participants d'apprentissage uniquement).
3. **Prédicteurs séparés** (COM-0012) : Σ discret (HMM, nombre d'états documenté), `area` (norme et partie signée), `third` (norme), densité d'événements, surprise statistique, hétérogénéité estimée (variance des log-transitions), autocorrélation, information prédictive.
4. **Résidualisation** : régression croisée de chaque mesure d'asymétrie sur les prédicteurs d'hétérogénéité et de spectre ; AUC résiduelle éveil vs sédation.
5. **Contrôles** : séries de substitution préservant le spectre et l'autocorrélation (détruisent l'asymétrie temporelle), inversion temporelle (contrôle de signe), permutations des labels.
6. **Validation** : par participants entiers, ≥ 3 découpages, IC bootstrap par participants.
7. **Graines** fixées et publiées.

## 3. Commande de reproduction

```sh
# À compléter par Guacamole après audit du jeu EEG retenu
```

## 4. Résultats observés

_Non exécutée._

## 5. Limites & conclusion

- Sur EEG bruité, la variance d'une signature d'ordre 3 croît vite avec la dimension.
- Le jeu candidat peut ne pas contenir le contraste attendu (NEMAR nm001100 est décrit dans la base comme portant sur des rapports de rêve).
- Une séparation statistique n'établit pas que l'irréversibilité est une signature indépendante de la conscience.
