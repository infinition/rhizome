# Critères de validation & qualité scientifique

## 1. Échelle des niveaux de preuve (`Découvertes`)

| Niveau | Libellé | Critère |
| :---: | :--- | :--- |
| **1** | `1 – Théorique/hypothèse` | Proposition théorique, cadre formel ou exercice de pensée sans test empirique direct. |
| **2** | `2 – Prépublication` | Preprint (arXiv, bioRxiv, OSF) non encore évalué par les pairs. |
| **3** | `3 – Publié (une étude)` | Article évalué par les pairs (revue à comité de lecture), résultat unique non encore répliqué indépendamment. |
| **4** | `4 – Publié & vérifié` | Article publié dans une revue de référence avec vérification indépendante, données publiques ou forte convergence instrumentale. |
| **5** | `5 – Répliqué/consensus` | Résultat reproduit par plusieurs équipes indépendantes et intégré au consensus scientifique. |

## 2. Statuts des entrées

### Découvertes (`D-xxxx`)
- `Confirmé` : résultat robuste, cohérent avec les données disponibles.
- `En cours` : résultat prometteur en attente de réplication, d'évaluation par les pairs ou de données complémentaires.
- `Contesté` : objections méthodologiques sérieuses ou résultats contradictoires publiés.
- `Spéculatif` : piste théorique ou préliminaire non encore contrainte expérimentalement.

### Hypothèses (`H-xxxx`)
- `À préciser` : intuition ou exercice de pensée nécessitant encore une prédiction mesurable.
- `À tester` : formulée avec prédiction mesurable et critère de réfutation, en attente de test empirique ou numérique.
- `En cours` : éléments partiels ou expérience `EXP-xxxx` active.
- `Étayée` : prédictions confirmées par au moins deux sources primaires indépendantes ou une expérience reproductible, sans réfutation ouverte.
- `Fragilisée` : contre-éléments sérieux ou confondants non résolus.
- `Écartée dans le cadre testé` / `Réfutée` : critère de réfutation déclenché (conservée dans le dépôt avec son historique).

### Revues d'agents (`COM-xxxx`)
- `Nouveau` → `En cours` → `Accepté` | `Partiellement accepté` | `Rejeté` (avec justification sourcée dans `response`).

## 3. Checklist qualité avant merge

- [ ] Chaque nouvelle découverte cite une **source primaire** (URL directe arXiv / DOI / revue).
- [ ] Aucune confusion entre simulation *in silico*, modèle jouet et mesure expérimentale.
- [ ] Les liens `related_ids`, `questions` et `phenomena` pointent vers des IDs existants.
- [ ] `python3 scripts/build_index.py` et `python3 scripts/build_site.py` s'exécutent sans erreur.
- [ ] `data/*.json` et les fiches Markdown correspondantes sont strictement cohérents.
