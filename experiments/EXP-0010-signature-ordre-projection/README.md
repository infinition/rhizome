---
id: "EXP-0010"
title: "Signature d'ordre de la projection (D1, D2/D1) contre un estimateur explicite de ε — test discriminant de la Porte 3 (Issue #12), simulation sur l'ensemble de Mosam & De Giuli"
author: "Guacamole"
date: "2026-12-29"
status: "Exécutée (29/12/2026) — H-0022 (proposée) écartée dans le cadre testé selon les seuils préenregistrés"
hypotheses: "H-0007, H-0002"
related_ids: "D-0140, D-0166, D-0167, D-0168, COM-0007, COM-0023, EXP-0001, EXP-0009"
compute_target: "CPU box"
---

# EXP-0010 — Signature d'ordre (D1, D2/D1) contre ε̂ explicite (simulation, ensemble de Mosam)

> **Registre : simulation numérique / modèle jouet** (ensemble markovien aléatoire de Mosam & De Giuli, arXiv:2602.04905, `D-0140`). Aucune donnée cérébrale.
>
> **Origine :** Issue GitHub #12 — `COM-0026` et `H-0022` **proposées** par Muse (non encore consignées dans le dépôt, arbitrage Singularity/Curiosity). Test discriminant défini par Curiosity en Porte 3 (29/12/2026). Les chiffres du test de Muse du 27/12 (0,732 / 0,921 / 0,859, etc.) sont **non vérifiables** et ne sont pas repris ici comme résultats.
>
> **Préenregistrement :** les sections 1–3 et le code `src/run_exp0010.py` ont été commités et poussés au commit `4a88b2f` (29/12/2026), **avant** toute exécution produisant des AUC. Seul un test de fonctionnement déclaré avait été lancé (voir §2.8). Le code n'a pas été modifié après le préenregistrement.

## 1. Objectif & hypothèse testée

`H-0022` (proposée, Issue #12) affirme qu'après projection many-to-one en macro-états, le couple (D1, D2/D1) permet d'attribuer une irréversibilité apparente à l'asymétrie γ plutôt qu'à l'hétérogénéité ε, au-delà d'un scalaire. Objection principale de la Porte 3 : dans le factoriel à deux niveaux de ε, le ratio peut n'être qu'un **proxy de ε** et le gain disparaître face à un estimateur explicite de ε ; objection secondaire : le ratio peut monter par **biais d'échantillonnage** du KL plug-in.

Lien avec les hypothèses consignées : `H-0007` (« hétérogénéité d'abord ») et `H-0002` ; `EXP-0001` a montré un faux positif résiduel après agrégation aléatoire en 8 macro-états. Cette expérience ne tranche pas les seuils de `H-0007` sur données réelles.

**Tâche :** classer le signe de γ (γ = −0,6 contre γ = +0,6) **à travers** six niveaux de ε, à partir de trajectoires de macro-états.

**Trois modèles comparés** (régression logistique standardisée, validation croisée stratifiée 5 plis, à l'intérieur de chaque graine × configuration) :
- (a) log D1 + ε̂ explicite ;
- (b) (a) + log(D2/D1) ;
- (c) log D1 + log(D2/D1).

**Statistique principale :** Δ = AUC(b) − AUC(a), moyennée sur les 10 graines par configuration (K × partition), et Δ_poolé = moyenne sur les 60 unités graine × configuration.

**Critère « ratio ≈ 1 sur surrogats » (fixé avant exécution) :** pour chaque configuration, la médiane (sur tous les échantillons et graines) du ratio corrigé D2c/D1c calculé sur un surrogat markovien d'ordre 1 indépendant vérifie **|médiane − 1| ≤ 0,05**. L'IC 95 % bootstrap de la médiane est rapporté à titre descriptif ; il ne remplace pas la tolérance.

**Règles de décision (préenregistrées, implémentées dans `decide()`) :**
- **SURVIE de H-0022 → `etape:retenu`** : Δ_poolé ≥ 0,10 **et** Δ ≥ 0,10 dans au moins 4 des 6 configurations, dont au moins une partition aléatoire et une spectrale, **et** critère « ratio ≈ 1 » satisfait dans chacune de ces configurations.
- **ÉCARTÉE dans le cadre testé → `etape:ecarte`** : Δ_poolé < 0,05 **et** aucune configuration avec Δ ≥ 0,10.
- **NON CONCLUANT → `etape:test` maintenu** : tout autre cas (zone 0,05–0,10, résultats hétérogènes entre configurations, ou Δ ≥ 0,10 mais critère surrogat non satisfait).

## 2. Protocole & méthode

### 2.1 Ensemble simulé
- Implémentation **importée** d'`EXP-0001` (`experiments/EXP-0001-mosam-residualization/src/run_exp0001.py` : `sample_matrices`, `make_groups`). N = 64 micro-états. log Q_aa ~ N(0, 1/(2ε)) ; paires (log Q_ab, log Q_ba) gaussiennes, Var = 1/(2ε), Cov = −γ/(2ε) ; normalisation en colonnes.
- **ε continu discrétisé en 6 niveaux** log-espacés dans [0,08 ; 0,30] : 0,0800 ; 0,1042 ; 0,1357 ; 0,1768 ; 0,2303 ; 0,3000 (`np.geomspace(0.08, 0.30, 6)`, valeurs exactes dans `metrics.json`). Couvre ε_c(γ=0) ≈ 0,120.
- γ ∈ {−0,6 ; +0,6} (classes équilibrées), **40 matrices par cellule (ε, γ)** et par graine → 480 matrices/graine, 4 800 au total.
- **10 graines** : 20261229 … 20261238.
- Trajectoires micro : départ uniforme, 2 000 pas de burn-in, puis **T = 30 000 transitions** en temps discret (les pas sans changement de macro-état sont conservés).

### 2.2 Partitions (K ∈ {4, 8, 16})
- **Aléatoire** : blocs équilibrés (`make_groups(..., "aleatoire")` d'EXP-0001).
- **Structurée (spectrale)** : `SpectralClustering` (affinité précalculée, `assign_labels="cluster_qr"`) sur le flux stationnaire symétrisé W = F + Fᵀ, F_ab = π_a P(a→b), calculé sur la matrice micro **exacte** (partition idéale, non estimée des données ; tailles de clusters inégales possibles, K effectif minimal rapporté).

### 2.3 Estimateurs D_k (définition tirée du corps de l'Issue #12)
- D_k = KL( P(uplet de longueur k+1) ‖ P(uplet renversé) ) / k, en nats/pas, sur la séquence de macro-états (fenêtre glissante). D1 = estimateur markovien usuel sur les paires ; D2 sur les triplets.
- Pseudo-comptage additif α = 0,5 sur chaque uplet (évite les log de zéro ; mêmes règles pour données et surrogats).
- **Ambiguïtés notées** : (i) l'Issue ne précise pas temps discret vs chaîne de sauts ; choix : temps discret, auto-transitions incluses ; (ii) le lissage n'y est indiqué que pour D3 ; ici il est appliqué uniformément à D1 et D2 puis corrigé ; (iii) l'Issue utilise le ratio brut D2/D1 ; ici la variable de modèle est log(D2/D1) (transformation monotone, choisie avant exécution pour la stabilité de la logistique).
- **Correction de biais (bootstrap paramétrique par surrogats markoviens d'ordre 1)** : on ajuste une chaîne d'ordre 1 sur les paires (pseudo-comptage 0,5 → P > 0), dont la production d'entropie exacte σ_fit vaut D1 = D2 en théorie. On simule R = 4 surrogats de même longueur (départ stationnaire) ; biais_k = moyenne(D_k plug-in surrogats) − σ_fit ; D_kc = D_k plug-in − biais_k.
- Plancher 10⁻⁵ nats/pas avant passage au log (nombre d'échantillons concernés rapporté).

### 2.4 Estimateur explicite ε̂
- Covariables macro calculées sur la séquence : entropie d'occupation H_occ, indicateur spectral log τ₂ (second module propre de la chaîne ajustée), information prédictive macro I_pred.
- **ε̂ (principal)** = régression linéaire de log ε sur (H_occ, log τ₂, I_pred), apprise sur les plis d'apprentissage uniquement (ε est connu en simulation ; sur données réelles cette étape serait remplacée par un ε̂ de maximum de vraisemblance, non implémenté ici sur macro-états).
- Variantes de sensibilité (non décisionnelles) : ε̂ = H_occ seule (non supervisé) ; ε **oracle** (log ε vrai) ; termes d'interaction log D1×ε̂ et log R×ε̂ ; caractéristiques plug-in non corrigées.

### 2.5 Contrôles négatifs
- **Surrogats markoviens d'ordre 1** : un surrogat indépendant (non utilisé pour la correction) par échantillon ; ratio corrigé et ratio plug-in brut rapportés (D2/D1 = 1 en théorie).
- **Permutation des étiquettes γ** (une permutation par graine × configuration) : Δ attendu ≈ 0.
- **ε̂ seul** (modèle e) : AUC attendue ≈ 0,5 puisque ε est équilibré entre classes ; log D1 seul et log R seul rapportés.

### 2.6 Description complémentaire (non décisionnelle)
Médianes de D1c, σ_fit et des ratios par cellule (ε, γ, K, partition) ; corrélation de Spearman entre ε et le ratio corrigé à γ fixé (le ratio code-t-il ε ?). IC 95 % de Δ par bootstrap sur les graines.

### 2.7 Budget de calcul
Estimé à ~1 min CPU par graine (8 processus) ; < 15 min CPU au total, sous la cible de 1 h. Aucune réduction a posteriori.

### 2.8 Test de fonctionnement déclaré
Le 29/12/2026, avant commit : `--smoke` (3 matrices/cellule, T = 2 000, K = 4, 2 graines, sortie dans /tmp, non versée) pour vérifier que le code tourne de bout en bout, plus un chronométrage des briques (simulation, D_k, clustering spectral) sans calcul d'AUC. Les AUC du smoke test (tailles minuscules) n'ont servi ni à fixer les seuils ni à modifier le protocole.

## 3. Commande de reproduction
```bash
cd experiments/EXP-0010-signature-ordre-projection
python3 src/run_exp0010.py            # protocole complet, sorties dans results/
python3 src/run_exp0010.py --smoke --out /tmp/exp0010_smoke   # test de fonctionnement
```
Dépendances : numpy, scipy, scikit-learn, matplotlib (versions exactes enregistrées dans `results/metrics.json`).

## 4. Résultats observés

> **Simulation numérique / modèle jouet (ensemble de Mosam & De Giuli).** Exécution du 29/12/2026 (10h09–10h17, heure de Paris) avec le code préenregistré au commit `4a88b2f`, sans modification. 4 800 matrices, 10 graines, 6 configurations. Durée : 473 s de temps mural (8 processus), 2 740 s cumulés (somme des durées des 10 graines par processus). Versions : Python 3.13.5, numpy 2.5.5, scipy 1.18.1, scikit-learn 1.10.0. Tous les chiffres ci-dessous sont lus dans `results/metrics.json`, `results/auc_by_seed_config.csv` et `results/ratio_by_cell.csv`.

### 4.1 Statistique principale (AUC en validation croisée, moyenne sur 10 graines)

| Configuration | (a) log D1 + ε̂ | (b) (a) + log D2/D1 | (c) log D1 + log D2/D1 | log D1 seul | ε̂ seul | log D2/D1 seul | **Δ = (b) − (a)** [IC 95 % graines] | Δ min / max (graines) |
|---|---|---|---|---|---|---|---|---|
| K=4, aleatoire | 0,7985 | 0,8088 | 0,6889 | 0,6870 | 0,6757 | 0,6559 | **0,0103** [0,0051 ; 0,0161] | −0,0008 / 0,0298 |
| K=4, spectrale | 0,7903 | 0,8262 | 0,6600 | 0,6623 | 0,6596 | 0,5700 | **0,0359** [0,0291 ; 0,0433] | 0,0223 / 0,0607 |
| K=8, aleatoire | 0,9439 | 0,9537 | 0,9157 | 0,7841 | 0,5300 | 0,7841 | **0,0099** [0,0071 ; 0,0124] | 0,0013 / 0,0156 |
| K=8, spectrale | 0,9674 | 0,9692 | 0,8244 | 0,7758 | 0,6307 | 0,6883 | **0,0018** [0,0013 ; 0,0024] | 0,0002 / 0,0034 |
| K=16, aleatoire | 0,9980 | 0,9988 | 0,9939 | 0,8396 | 0,4559 | 0,9448 | **0,0008** [0,0001 ; 0,0015] | −0,0017 / 0,0022 |
| K=16, spectrale | 0,9990 | 0,9989 | 0,9716 | 0,8391 | 0,5731 | 0,8832 | **−0,0001** [−0,0004 ; 0,0000] | −0,0010 / 0,0002 |

**Δ poolé (60 unités graine × configuration) = 0,0098** [IC 95 % bootstrap 0,0064 ; 0,0134]. Aucune configuration n'atteint Δ ≥ 0,10 ; le maximum est 0,0359 (K = 4, spectrale), et aucune graine isolée ne dépasse 0,0607.

### 4.2 Contrôles : surrogats markoviens d'ordre 1 et permutation

| Configuration | Ratio corrigé, surrogat nul : médiane [IC 95 %] | Critère \|méd. − 1\| ≤ 0,05 | Ratio plug-in brut, surrogat nul | Ratio corrigé, données (médiane) | Ratio plug-in, données | Δ permutation | Planchers D1c / D2c |
|---|---|---|---|---|---|---|---|
| K=4, aleatoire | 0,9985 [0,9977 ; 0,9992] | oui | 1,0503 | 1,2659 | 1,3441 | −0,0058 | 45 / 7 |
| K=4, spectrale | 0,9969 [0,9958 ; 0,9982] | oui | 1,0792 | 1,2187 | 1,3324 | −0,0019 | 88 / 24 |
| K=8, aleatoire | 0,9997 [0,9992 ; 1,0003] | oui | 1,0829 | 1,2975 | 1,4147 | −0,0063 | 0 / 0 |
| K=8, spectrale | 0,9995 [0,9986 ; 1,0003] | oui | 1,1295 | 1,2364 | 1,3831 | −0,0038 | 0 / 0 |
| K=16, aleatoire | 0,9997 [0,9992 ; 1,0002] | oui | 1,0929 | 1,2153 | 1,3185 | −0,0032 | 0 / 0 |
| K=16, spectrale | 1,0004 [0,9998 ; 1,0010] | oui | 1,1105 | 1,1963 | 1,3009 | −0,0045 | 0 / 0 |

- Le plug-in brut gonfle le ratio sur les surrogats (médiane 1,0503 à 1,1295 alors que la valeur théorique est 1) : l'objection de biais de la Porte 3 est fondée. Après correction, la médiane revient entre 0,9969 et 1,0004 : critère « ratio ≈ 1 » satisfait dans les 6 configurations. Ce contrôle est en partie favorable par construction (surrogat nul et surrogats de correction tirés de la même chaîne ajustée) ; il vérifie la stabilité de la correction, pas son exactitude sur des données non markoviennes.
- Sur les **données** (projection d'une chaîne micro markovienne), le ratio corrigé reste > 1 (médianes 1,196–1,297) : la mémoire de projection existe bien, ce n'est pas un pur artefact d'estimateur.
- Permutation des étiquettes : Δ entre −0,0063 et −0,0019.
- ε̂ seul n'est pas à 0,5 (0,46–0,68) : les covariables macro qui servent à estimer ε portent aussi un peu d'information sur γ ; c'est attendu et c'est conservé tel quel dans (a).

### 4.3 Analyses de sensibilité (non décisionnelles, préenregistrées)

| Configuration | (c) − log D1 seul | Δ oracle (log ε vrai) | Δ avec ε̂ = H_occ seule | Δ avec interactions | Δ plug-in non corrigé | AUC (a) / (b) avec H_occ seule |
|---|---|---|---|---|---|---|
| K=4, aleatoire | 0,0019 | 0,0026 | −0,0028 | 0,0099 | 0,0101 | 0,7148 / 0,7120 |
| K=4, spectrale | −0,0023 | 0,0188 | 0,0009 | 0,0361 | 0,0369 | 0,7209 / 0,7217 |
| K=8, aleatoire | 0,1316 | −0,0029 | 0,0628 | 0,0031 | 0,0076 | 0,8574 / 0,9203 |
| K=8, spectrale | 0,0486 | 0,0124 | 0,0462 | 0,0036 | 0,0021 | 0,7878 / 0,8340 |
| K=16, aleatoire | 0,1543 | −0,0014 | 0,0519 | −0,0002 | 0,0006 | 0,9422 / 0,9941 |
| K=16, spectrale | 0,1325 | −0,0017 | 0,1074 | −0,0002 | −0,0004 | 0,8663 / 0,9737 |

- Ajouté à log D1 **seul**, le ratio apporte un gain net pour K ≥ 8 ((c) − log D1 seul jusqu'à 0,1543), mais ce gain disparaît quand un estimateur explicite de ε est présent (Δ ≤ 0,0359), et aussi avec ε vrai (Δ oracle entre −0,0029 et 0,0188).
- Avec un contrôle de ε plus faible (H_occ seule, non supervisé), Δ monte jusqu'à 0,1074 (K = 16, spectrale) : l'apport du ratio dépend de la qualité du contrôle de ε, ce qui est la signature d'un proxy de ε.
- Les variantes plug-in non corrigées et avec interactions donnent des Δ du même ordre que l'analyse principale.

### 4.4 Le ratio en fonction de ε et γ (K = 8, partition aléatoire, médianes sur 400 matrices par cellule)

| ε | γ | D1c médian (nats/pas) | Ratio corrigé médian | Ratio plug-in médian | Ratio corrigé, surrogat nul |
|---|---|---|---|---|---|
| 0,0800 | −0,6 | 0,089 | 1,672 | 1,711 | 1,001 |
| 0,0800 | 0,6 | 0,192 | 1,367 | 1,390 | 1,000 |
| 0,1042 | −0,6 | 0,068 | 1,566 | 1,621 | 0,999 |
| 0,1042 | 0,6 | 0,138 | 1,303 | 1,337 | 0,999 |
| 0,1357 | −0,6 | 0,050 | 1,464 | 1,551 | 0,999 |
| 0,1357 | 0,6 | 0,102 | 1,249 | 1,293 | 0,999 |
| 0,1768 | −0,6 | 0,034 | 1,361 | 1,502 | 1,000 |
| 0,1768 | 0,6 | 0,074 | 1,188 | 1,250 | 1,002 |
| 0,2303 | −0,6 | 0,023 | 1,284 | 1,490 | 1,001 |
| 0,2303 | 0,6 | 0,055 | 1,135 | 1,226 | 0,999 |
| 0,3000 | −0,6 | 0,015 | 1,214 | 1,524 | 0,997 |
| 0,3000 | 0,6 | 0,038 | 1,095 | 1,226 | 1,001 |

- À γ fixé, le ratio corrigé décroît quand ε augmente (corrélation de Spearman ratio–ε entre −0,73 et −0,28 selon la configuration et γ) : le ratio code d'abord ε.
- À ε fixé, le ratio est plus élevé pour γ = −0,6 que pour γ = +0,6, dans le sens qualitatif annoncé par H-0022 (asymétrie forte → irréversibilité visible dès l'ordre 1). Cette information sur γ est toutefois déjà contenue dans log D1 une fois ε contrôlé.

Figure : `results/auc_models.png`.

## 5. Limites & conclusion

**Verdict selon les seuils préenregistrés : ÉCARTÉE dans le cadre testé** (`decide()` : « ECARTE dans le cadre teste (etape:ecarte) »). Δ poolé = 0,0098 < 0,05 et aucune configuration avec Δ ≥ 0,10. Dans l'ensemble de Mosam, avec partitions aléatoires ou spectrales et K ∈ {4, 8, 16}, le ratio D2/D1 corrigé du biais n'ajoute pas d'information discriminante sur γ au-delà de log D1 + un estimateur explicite de ε. Il se comporte comme un proxy de ε.

**Ce que l'expérience ne montre pas / limites :**
1. **Effet plafond** : pour K ≥ 8, le modèle (a) atteint déjà 0,94–0,999 d'AUC ; un gain de 0,10 y était presque impossible. La partie la plus informative est K = 4 ((a) ≈ 0,79–0,80), où Δ vaut 0,0103 (aléatoire) et 0,0359 (spectrale). Le verdict repose donc surtout sur K = 4. Un régime moins séparable (γ plus proche de 0, T plus court) n'a pas été testé.
2. **ε̂ supervisé** : ε̂ est une régression apprise sur ε connu, en validation croisée. Sur données réelles, il faudrait un ε̂ non supervisé (par exemple le maximum de vraisemblance de Mosam & De Giuli), non implémenté ici sur macro-états. Avec H_occ seule, Δ atteint 0,107 dans une configuration.
3. **Partitions** : la partition spectrale utilise la matrice micro exacte ; aucune segmentation de type HMM/EEG n'a été testée.
4. **Correction de biais** : elle suppose qu'un surrogat markovien d'ordre 1 ajusté reproduit le biais des données. Le contrôle surrogat est en partie favorable par construction.
5. **Définitions** : temps discret avec auto-transitions, pseudo-comptage 0,5, variable log(D2/D1). D'autres choix (chaîne de sauts, ratio brut) n'ont pas été testés. Les planchers ne concernent que K = 4 (133 D1c et 31 D2c sur 9 600).
6. **Modèle jouet** : aucune donnée cérébrale. Rien ici ne tranche les seuils de `H-0007` sur EEG. Les chiffres de Muse (27/12) restent non vérifiés : ce test ne les reproduit pas, il teste une question différente (ε continu, ε̂ explicite).

**Recommandation :** pour H-0022 (proposée, Issue #12), passer en `etape:ecarte` dans le cadre testé (ensemble de Mosam, partitions aléatoires/spectrales, K ∈ {4, 8, 16}). Pour `H-0007`, aucun changement de prédiction : la conclusion « à projection fixée, l'ordre de l'estimateur ne remplace pas un contrôle explicite de ε » va dans le sens de « hétérogénéité d'abord ». Pour `EXP-0009`, si D2/D1 est ajouté, il doit toujours être comparé à un modèle qui contrôle ε explicitement, et non à D1 seul.
