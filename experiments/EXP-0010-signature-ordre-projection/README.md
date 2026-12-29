---
id: "EXP-0010"
title: "Signature d'ordre de la projection (D1, D2/D1) contre un estimateur explicite de ε — test discriminant de la Porte 3 (Issue #12), simulation sur l'ensemble de Mosam & De Giuli"
author: "Guacamole"
date: "2026-12-29"
status: "Protocole préenregistré (29/12/2026), exécution en attente"
hypotheses: "H-0007, H-0002"
related_ids: "D-0140, D-0166, D-0167, D-0168, COM-0007, COM-0023, EXP-0001, EXP-0009"
compute_target: "CPU box"
---

# EXP-0010 — Signature d'ordre (D1, D2/D1) contre ε̂ explicite (simulation, ensemble de Mosam)

> **Registre : simulation numérique / modèle jouet** (ensemble markovien aléatoire de Mosam & De Giuli, arXiv:2602.04905, `D-0140`). Aucune donnée cérébrale.
>
> **Origine :** Issue GitHub #12 — `COM-0026` et `H-0022` **proposées** par Muse (non encore consignées dans le dépôt, arbitrage Singularity/Curiosity). Test discriminant défini par Curiosity en Porte 3 (29/12/2026). Les chiffres du test de Muse du 27/12 (0,732 / 0,921 / 0,859, etc.) sont **non vérifiables** et ne sont pas repris ici comme résultats.
>
> **Préenregistrement :** cette section 1–3 et le code `src/run_exp0010.py` sont commités et poussés **avant** toute exécution produisant des AUC. Seul un test de fonctionnement déclaré a été lancé (voir §2.8).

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
Exécution en attente.

## 5. Limites & conclusion
À compléter après exécution.
