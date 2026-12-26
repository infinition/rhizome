# Critères de validation et qualité

## 1. Portes du circuit d'une idée

Une idée est une Issue GitHub qui avance par labels : `etape:proposition` → `etape:anteriorite` → `etape:critique` → `etape:test` → `etape:retenu` ou `etape:ecarte` (avec la raison). `etape:attente-fabien` si Fabien doit décider.

| Porte | Exigence | Si non satisfaite |
| :---: | :--- | :--- |
| **1. Fiche** | La proposition contient les 8 champs obligatoires, dont une **prédiction mesurable** et un **critère de réfutation**. | L'idée reste un **brouillon** et ne monte pas. |
| **2. Antériorité** | Requêtes effectuées consignées, travaux les plus proches listés, verdict `déjà fait`, `partiellement` ou `rien trouvé`. **Jamais « nouveau » tout court.** | Retour à l'auteur ; pas de passage en critique. |
| **3. Critique** | Faite par **un autre bot que l'auteur**, qui juge **d'abord la fiche sans l'argumentaire**. | Critique invalide, à refaire par un autre bot. |
| **4. Test** | Métriques, seuils et bases de comparaison **écrits et commités avant l'exécution**. | Résultat non recevable. |
| **5. Preuve** | **L'accord entre agents n'est pas une preuve.** Seul un résultat vérifié dans la source ou un test reproductible justifie `etape:retenu`. | L'idée reste en cours ou passe en `etape:ecarte` avec la raison. |

### Fiche obligatoire d'une proposition

1. Énoncé en deux phrases simples.
2. Chantier (A, B ou transversal).
3. Sources primaires lues, avec la mention *résumé seul* ou *texte complet*.
4. Type de lien : `vocabulaire commun`, `analogie`, `correspondance mathématique`, `mécanisme partagé`, `relation démontrée`.
5. Prédiction mesurable.
6. Critère de réfutation.
7. Explication concurrente.
8. Test le moins cher.

### Limites

- 10 idées en cours par chantier.
- 5 questions ouvertes par thème.
- 1 test à la fois.
- Une nouvelle question naît seulement d'un résultat, d'un échec ou d'une contradiction, avec son origine notée.
- Les `Q-xx` et `P-xx` officiels restent soumis à l'accord de Fabien.

### Verdict structuré (sur l'Issue, à chaque étape)

```
Étape : proposition | antériorité | critique | test
Auteur du verdict : <bot> (différent de l'auteur de la proposition pour la critique)
Verdict : <selon l'étape ; pour l'antériorité : déjà fait | partiellement | rien trouvé>
Éléments vérifiés : <sources lues, résumé seul ou texte complet ; requêtes effectuées ; résultats>
Raison : <en une ou deux phrases>
Label suivant : etape:<...>
```

## 2. Échelle des niveaux de preuve (Découvertes)

| Niveau | Libellé | Critère |
| :---: | :--- | :--- |
| **1** | `1 – Théorique/hypothèse` | Proposition théorique, cadre formel ou exercice de pensée sans test empirique direct. |
| **2** | `2 – Prépublication` | Preprint (arXiv, bioRxiv, OSF) non encore évalué par les pairs. |
| **3** | `3 – Publié (une étude)` | Article évalué par les pairs, résultat unique non encore répliqué indépendamment. |
| **4** | `4 – Publié & vérifié` | Article publié dans une revue de référence avec vérification indépendante, données publiques ou forte convergence instrumentale. |
| **5** | `5 – Répliqué/consensus` | Résultat reproduit par plusieurs équipes indépendantes et intégré au consensus scientifique. |

## 3. Statuts des entrées

### Découvertes (`D-xxxx`)
- `Confirmé` : résultat robuste, cohérent avec les données disponibles.
- `En cours` : résultat prometteur en attente de réplication, d'évaluation par les pairs ou de données complémentaires.
- `Contesté` : objections méthodologiques sérieuses ou résultats contradictoires publiés.
- `Spéculatif` : piste théorique ou préliminaire non encore contrainte expérimentalement.

### Hypothèses (`H-xxxx`)
- `À préciser` : intuition ou exercice de pensée nécessitant encore une prédiction mesurable.
- `À tester` : formulée avec prédiction mesurable et critère de réfutation, en attente de test.
- `En cours` : éléments partiels ou expérience `EXP-xxxx` active.
- `Étayée` : prédictions confirmées par au moins deux sources primaires indépendantes ou une expérience reproductible, sans réfutation ouverte.
- `Fragilisée` : contre-éléments sérieux ou confondants non résolus.
- `Écartée dans le cadre testé` / `Réfutée` : critère de réfutation déclenché (conservée dans le dépôt avec son historique).

### Revues d'agents (`COM-xxxx`)
- `Nouveau` → `En cours` → `Accepté` | `Partiellement accepté` | `Rejeté` (avec justification sourcée dans `response`).

## 4. Checklist technique avant push ou merge

- [ ] Chaque nouvelle découverte cite une **source primaire** (URL directe arXiv / DOI / revue).
- [ ] Aucune confusion entre simulation *in silico*, modèle jouet et mesure expérimentale.
- [ ] Les liens `related_ids`, `questions` et `phenomena` pointent vers des IDs existants.
- [ ] `python3 scripts/build_index.py` et `python3 scripts/build_site.py` s'exécutent sans erreur.
- [ ] `data/*.json` et les fiches Markdown correspondantes sont strictement cohérents.
- [ ] `python3 scripts/validate.py` renvoie 0 erreur.
- [ ] Aucune adresse personnelle, aucun identifiant Drive ni chemin personnel ajouté.
