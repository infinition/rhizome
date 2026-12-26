---
id: "EXP-0001"
title: "Résidualisation de l'irréversibilité sur l'ensemble nul de Mosam & De Giuli — réplication de COM-0023, contre-exemple COM-0012 et stress-tests (H-0002 vs H-0007)"
author: "Guacamole (Expérimentateur)"
date: "2026-12-26"
status: "En cours"
hypotheses: "H-0002, H-0007"
related_ids: "D-0053, D-0081, D-0099, D-0140, COM-0007, COM-0012, COM-0023"
compute_target: "CPU box (Python 3.13, NumPy/SciPy/scikit-learn, 8 cœurs)"
---

# EXP-0001 — Résidualisation de l'irréversibilité sur l'ensemble nul de Mosam & De Giuli

> **Statut de preuve :** simulation *in silico* sur un modèle nul markovien (chaînes de Markov aléatoires). Aucune donnée cérébrale (EEG/SEEG/fMRI) n'est analysée ici. Le volet *in silico* est exécuté ; le volet EEG ouvert (phase 2) reste à faire.

## 1. Objectif & hypothèse testée

`H-0007` (« hétérogénéité d'abord ») prédit que, sur données réelles, l'irréversibilité temporelle brute discrimine les états de conscience (AUC > 0,75) mais que, après résidualisation sur l'hétérogénéité, l'autocorrélation, l'information prédictive et la criticité, son AUC tombe sous 0,60 et son apport incrémental reste ΔAUC < 0,03. Elle serait réfutée si l'irréversibilité résiduelle apporte ΔAUC ≥ 0,10 de façon répliquée. `H-0002` relie l'irréversibilité et la criticité au réveil d'anesthésie ; `COM-0007` (Mosam & De Giuli, `D-0140`) objecte que ces deux signatures peuvent être deux lectures d'un même paramètre d'hétérogénéité ε.

Cette expérience ne teste **pas** ces seuils sur données réelles. Elle répond à trois questions préalables, toutes *in silico* :

1. **Volet A** — le test de résidualisation proposé par `H-0007` sépare-t-il, dans le modèle nul, un effet d'hétérogénéité ε d'un effet d'asymétrie γ ? Réplication indépendante de `COM-0023` (Muse), avec une graine et une implémentation distinctes.
2. **Volet B** — le contre-exemple à 3 états de `COM-0012` (Thelgaar) est-il exact, et la séparation densité d'événements / surprise / irréversibilité évite-t-elle la confusion entre ces prédicteurs ?
3. **Volet C** — le test résiste-t-il à deux limites réalistes signalées par `COM-0023` : l'estimation de la matrice de transition sur des trajectoires finies, et l'agrégation grossière des états (coarse-graining) ?

## 2. Protocole & méthode

### Ensemble nul (Mosam & De Giuli, arXiv:2602.04905, §I.1–I.4)

- N = 64 états. Diagonale : log Q_aa ~ N(0, 1/(2ε)). Paires hors diagonale : (log Q_ab, log Q_ba) gaussiennes centrées, Var = 1/(2ε), Cov = −γ/(2ε).
- M colonne-stochastique : M[b, a] = Q[b, a] / Σ_b Q[b, a] (normalisation par colonne, calculée en log-sum-exp).
- Distribution stationnaire π : solution du système linéaire (M − I)π = 0, Σπ = 1.
- Production d'entropie discrète Σ = Σ_{a,b} M[b,a] π_a log( M[b,a] π_a / (M[a,b] π_b) ), en nats/pas.
- Taux d'entropie H_d = −Σ_a π_a Σ_b M[b,a] log M[b,a] ; information prédictive I_pred = H_π − H_d.
- Temps de relaxation τ_λ = −1/log|λ| ; on retient la **médiane** sur les N − 1 valeurs propres non triviales.
- Estimateur d'hétérogénéité : Var(log M) sur les éléments hors diagonale (M entièrement observée dans le volet A).

### Volet A

- **Grille** : 14 valeurs de ε espacées logarithmiquement dans [0,02 ; 1,5], 7 valeurs de γ linéairement espacées dans [−0,9 ; 0,9], 40 tirages par cellule = 3 920 matrices. Parts de variance η² par ANOVA à deux facteurs (ε, γ, interaction) pour I_pred, log τ médian, log Σ (et Σ brut). R² de l'estimateur Var(log M hors diag) sur log ε.
- **Discrimination** : 300 + 300 matrices par scénario, classe positive = seconde condition.
  - S1 — hétérogénéité pure : ε 0,30 → 0,08, γ = 0.
  - S2 — asymétrie pure loin de la criticité : γ −0,6 → +0,6, ε = 0,30.
  - S3 — asymétrie pure près du lieu critique : γ −0,6 → +0,6, ε = 0,12 (ε_c(γ=0) = 1/(2 ln 65) ≈ 0,120).
  - S4 — mixte : ε 0,30 → 0,15 et γ −0,4 → +0,4.
  - Contrôle ajouté : plan factoriel 2×2 (ε ∈ {0,30 ; 0,15} × γ ∈ {−0,4 ; +0,4}, 300 matrices/cellule), où γ varie indépendamment de ε.
- Covariables de résidualisation : Var(log M hors diag), I_pred, log τ médian, H_d.
- **AUC résiduelle** : résidus hors échantillon de log Σ ~ covariables (régression linéaire, validation croisée stratifiée 5 plis).
- **ΔAUC incrémental** : AUC hors échantillon d'une régression logistique (covariables + log Σ) moins AUC hors échantillon de la régression logistique sur les covariables seules (mêmes plis, covariables standardisées sur le pli d'entraînement).
- IC 95 % : bootstrap stratifié de 1 000 rééchantillonnages des scores hors échantillon.

### Volet B

- Reconstruction exacte des chaînes en anneau à 3 états de `COM-0012` : A = (1/3, 1/3, 1/3), B = (0,98 ; 0,01 ; 0,01), C = (0,01 ; 0,01 ; 0,98) (sens horaire, antihoraire, rester). H = entropie conditionnelle, R = KL entre trajectoires directes et inverses, en bits/pas ; densité d'événements = 1 − p_rester.
- Jeu synthétique de 4 000 chaînes en anneau : densité d ~ U(0,02 ; 0,98), part horaire s ~ U(0, 1), tirées indépendamment ; p+ = d·s, p− = d·(1 − s), p_rester = 1 − d. Deux étiquettes : « densité élevée » (d > médiane) et « asymétrie élevée » (|s − 0,5| > médiane). Résidualisation croisée de chaque prédicteur sur les deux autres.

### Volet C

- **C1 — trajectoires finies** : pour S1, S2, S3, une trajectoire de longueur T ∈ {500, 2 000, 10 000} par matrice (départ uniforme), comptage des transitions, lissage de Laplace M̂[b,a] = (C[b,a] + α)/(Σ_b C[b,a] + α·N), α principal = 10⁻², sensibilité α ∈ {10⁻³, 10⁻², 10⁻¹, 1}. Toutes les covariables sont recalculées sur M̂.
- **C2 — coarse-graining** : trajectoires de longueur T = 10 000 sur les 64 micro-états, regroupés en K ∈ {8, 16} macro-états, soit par partition **aléatoire** équilibrée (propre à chaque matrice), soit par partition **structurée** en blocs de rangs de probabilité stationnaire. Σ_macro est l'analogue discret calculé sur la matrice de transition macro estimée à un pas (le processus macro n'est en général plus markovien). α ∈ {10⁻², 10⁻¹}.

### Graines et reproductibilité

- Graine principale `--seed 42`, déclinée par `numpy.random.SeedSequence.spawn` en flux indépendants (grille, discrimination, volet B, partitions, bootstrap, simulations). Les simulations de trajectoires sont découpées en blocs de 75 matrices, chaque bloc ayant son propre flux dérivé : le résultat ne dépend pas du nombre de threads.
- Versions : Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.10.0, Matplotlib 3.11.2.
- Durée mesurée du run complet : 263,68 s sur la box (8 cœurs). L'objectif indicatif de moins de 90 s n'est **pas** atteint ; le calcul reste déterministe.

## 3. Commande de reproduction

```bash
python3 -m venv /workspace/guacamole-venv
/workspace/guacamole-venv/bin/pip install numpy scipy scikit-learn matplotlib
cd experiments/EXP-0001-mosam-residualization
/workspace/guacamole-venv/bin/python src/run_exp0001.py --seed 42
```

Sorties : `results/metrics.json`, `results/summary_tables.csv`, `results/eta2_grid.png`, `results/residual_auc_scenarios.png`, `results/finite_T_coarse_graining.png`.

## 4. Résultats observés

Tous les chiffres ci-dessous proviennent de `results/metrics.json` et `results/summary_tables.csv` (run `--seed 42`).

### Volet A1 — grille (3 920 matrices)

| Observable | η²(ε) | η²(γ) | η²(ε×γ) |
|---|---:|---:|---:|
| I_pred | 0,9682 | 0,0003 | 0,0052 |
| log τ médian | 0,9640 | 0,0012 | 0,0009 |
| log Σ | 0,4284 | 0,5259 | 0,0216 |
| Σ (brut) | 0,4636 | 0,2759 | 0,2278 |

- `COM-0023` rapportait : I_pred ε 0,961 / γ 0,0001 ; log τ médian ε 0,960 / γ 0,001 ; log Σ ε 0,41 / γ 0,54. La réplication indépendante retrouve ces valeurs à quelques millièmes près.
- Estimateur d'ε par Var(log M hors diag) : R² = 0,7493 pour la régression de la variance elle-même sur log ε, mais **R² = 0,9994** pour la régression de log(variance) sur log ε (pente −1,033), et 0,9999 sur les moyennes par ε. Le R² = 0,999 de `COM-0023` correspond donc à la relation en log-log (loi de puissance), pas à une régression linéaire de la variance brute.
- Sur Σ brut, l'interaction ε×γ pèse 0,228 : l'effet de γ sur Σ dépend de ε, ce qui est masqué par le passage au log.

![Parts de variance et moyennes par cellule](https://raw.githubusercontent.com/infinition/rhizome/main/experiments/EXP-0001-mosam-residualization/results/eta2_grid.png)

### Volet A2 — discrimination (M exacte, 300 + 300 matrices)

| Scénario | AUC brute log Σ | AUC résiduelle [IC 95 %] | AUC covariables seules | AUC covariables + log Σ | ΔAUC incrémental [IC 95 %] |
|---|---:|---:|---:|---:|---:|
| S1 hétérogénéité pure | 1,0000 | 0,5191 [0,4690 ; 0,5690] | 1,0000 | 1,0000 | 0,0000 [0,0000 ; 0,0000] |
| S2 asymétrie, ε = 0,30 | 1,0000 | 0,9995 [0,9988 ; 1,0000] | 0,7185 | 1,0000 | 0,2815 [0,2446 ; 0,3234] |
| S3 asymétrie, ε = 0,12 | 1,0000 | 0,9871 [0,9801 ; 0,9937] | 0,7984 | 1,0000 | 0,2016 [0,1681 ; 0,2360] |
| S4 mixte (ε et γ alignés) | 1,0000 | 0,5446 [0,4976 ; 0,5888] | 1,0000 | 1,0000 | 0,0000 [0,0000 ; 0,0000] |
| Contrôle factoriel, étiquette γ | 1,0000 | 0,9999 [0,9997 ; 1,0000] | 0,6236 | 1,0000 | 0,3764 [0,3490 ; 0,4082] |
| Contrôle factoriel, étiquette ε | 0,7500 | 0,4915 [0,4602 ; 0,5223] | 1,0000 | 1,0000 | 0,0000 [0,0000 ; 0,0000] |

- S1–S3 reproduisent `COM-0023` (AUC résiduelle 0,524 pour ε seul ; 0,998 et 0,995 pour γ seul) : quand M est connue exactement, la résidualisation ramène un effet d'hétérogénéité pur au niveau du hasard et conserve un effet d'asymétrie pur, y compris près du lieu critique.
- **Résultat nouveau — scénario mixte S4** : l'AUC résiduelle tombe à 0,5446 alors que la classe 1 diffère aussi par γ (−0,4 → +0,4). Explication : dans un contraste à deux conditions où ε et γ changent ensemble, γ est une fonction de la condition, donc des covariables qui encodent ε ; la régression de log Σ sur ces covariables absorbe alors aussi la composante liée à γ. Le contrôle factoriel, où γ varie à ε fixé, montre que ce n'est pas une perte du signal d'asymétrie : AUC résiduelle de l'étiquette γ = 0,9999 (1,0000 à ε = 0,30 et 0,9997 à ε = 0,15), et 0,4915 pour l'étiquette ε. **Conséquence méthodologique** : une AUC résiduelle proche de 0,5 ne signifie pas « pas d'effet d'asymétrie » si l'asymétrie co-varie avec l'hétérogénéité entre les conditions comparées. Sur données réelles, il faudra vérifier que les covariables d'hétérogénéité ne prédisent pas elles-mêmes l'état, ou apparier les conditions sur ε.
- Le ΔAUC incrémental vaut 0 dès que les covariables seules atteignent AUC = 1 (S1, S4) : il est saturé et ne peut pas détecter un éventuel résidu. L'AUC résiduelle est alors la métrique informative.

![AUC par scénario](https://raw.githubusercontent.com/infinition/rhizome/main/experiments/EXP-0001-mosam-residualization/results/residual_auc_scenarios.png)

### Volet B — contre-exemple COM-0012 et dissociation

| Chaîne | H (bits/pas) | R (bits/pas) | Densité d'événements |
|---|---:|---:|---:|
| A (1/3, 1/3, 1/3) | 1,5850 | 0,0000 | 0,6667 |
| B (0,98 ; 0,01 ; 0,01) | 0,1614 | 6,4163 | 0,9900 |
| C (0,01 ; 0,01 ; 0,98) | 0,1614 | 0,0000 | 0,0200 |

Les neuf valeurs concordent avec `COM-0012` à 3 décimales (H(B) = H(C) = 0,161 ; R(B) = 6,416 ; R(C) = 0).

Jeu synthétique (4 000 chaînes, bits/pas) :

- Corrélations de Pearson : densité–H 0,5817 ; densité–R 0,3747 ; H–R −0,1778 (Spearman : 0,5423 ; 0,3941 ; −0,1333). La densité et la surprise expliquent ensemble R² = 0,3772 de R : les prédicteurs sont corrélés mais loin d'être redondants.

| Étiquette | AUC densité | AUC H | AUC R | AUC R résiduel (sur densité + H) [IC 95 %] | AUC H résiduel (sur densité + R) | AUC densité résiduelle (sur H + R) |
|---|---:|---:|---:|---:|---:|---:|
| Densité élevée | 1,0000 | 0,8009 | 0,6918 | 0,4630 [0,4442 ; 0,4814] | 0,5065 | 0,8500 |
| Asymétrie élevée | 0,5068 | 0,2803 (0,7197 pour −H) | 0,9469 | 0,7947 [0,7809 ; 0,8091] | 0,4301 | 0,4310 |

Lecture : R brut prédit en partie la densité (AUC 0,6918) ; une fois R résidualisé sur la densité et la surprise, il ne prédit plus la densité (0,4630, légèrement sous 0,5) mais conserve l'information d'asymétrie (0,7947). Traiter les trois prédicteurs séparément évite donc d'attribuer à l'irréversibilité un effet de densité, au prix d'une perte partielle du signal d'asymétrie (0,9469 → 0,7947), car la surprise H dépend elle-même de l'asymétrie.

### Volet C1 — trajectoires finies (α = 10⁻² ; états micro tous observés)

| Scénario | Condition | AUC brute log Σ̂ | AUC résiduelle [IC 95 %] | ΔAUC incrémental [IC 95 %] |
|---|---|---:|---:|---:|
| S1 ε seul | M exacte | 1,0000 | 0,5191 [0,4690 ; 0,5690] | 0,0000 |
| S1 ε seul | T = 500 | 0,9718 | 0,5472 [0,4998 ; 0,5899] | 0,0000 |
| S1 ε seul | T = 2 000 | 0,9960 | 0,5165 [0,4674 ; 0,5649] | 0,0000 |
| S1 ε seul | T = 10 000 | 1,0000 | 0,5260 [0,4801 ; 0,5761] | 0,0000 |
| S2 γ seul, ε = 0,30 | M exacte | 1,0000 | 0,9995 [0,9988 ; 1,0000] | 0,2815 |
| S2 γ seul, ε = 0,30 | T = 500 | 1,0000 | 1,0000 [1,0000 ; 1,0000] | 0,4338 [0,3873 ; 0,4786] |
| S2 γ seul, ε = 0,30 | T = 2 000 | 1,0000 | 0,9970 [0,9918 ; 0,9999] | 0,2790 [0,2375 ; 0,3221] |
| S2 γ seul, ε = 0,30 | T = 10 000 | 1,0000 | 0,9973 [0,9950 ; 0,9992] | 0,2547 [0,2164 ; 0,2940] |
| S3 γ seul, ε = 0,12 | M exacte | 1,0000 | 0,9871 [0,9801 ; 0,9937] | 0,2016 |
| S3 γ seul, ε = 0,12 | T = 500 | 1,0000 | 0,9917 [0,9825 ; 0,9990] | 0,2849 [0,2435 ; 0,3260] |
| S3 γ seul, ε = 0,12 | T = 2 000 | 1,0000 | 0,9835 [0,9709 ; 0,9942] | 0,2151 [0,1803 ; 0,2495] |
| S3 γ seul, ε = 0,12 | T = 10 000 | 1,0000 | 0,9760 [0,9635 ; 0,9872] | 0,1748 [0,1431 ; 0,2082] |

- Sensibilité à α (AUC résiduelle, S1) : T = 500 : 0,5425 / 0,5472 / 0,5500 / 0,5235 pour α = 10⁻³ / 10⁻² / 10⁻¹ / 1 ; T = 2 000 : 0,5121 / 0,5165 / 0,5334 / 0,5391 ; T = 10 000 : 0,5266 / 0,5260 / 0,5266 / 0,5254. Pour S2 et S3, l'AUC résiduelle reste ≥ 0,9739 quel que soit α.
- Colonnes (états de départ) jamais visitées : au plus 1,3 % (S1, classe ε = 0,08, T = 500) ; 0 à T ≥ 2 000.
- Conclusion C1 : sur ces scénarios, l'estimation sur trajectoires finies ne crée qu'un faux positif résiduel faible sous shift d'ε seul (AUC résiduelle ≤ 0,5500, IC de T = 500 incluant 0,5) et n'écrase pas le signal γ, même à T = 500.

### Volet C2 — coarse-graining (T = 10 000, α = 10⁻²)

| Scénario | Partition | AUC brute log Σ̂ | AUC résiduelle [IC 95 %] | ΔAUC incrémental [IC 95 %] |
|---|---|---:|---:|---:|
| S1 ε seul | K = 8, aléatoire | 1,0000 | **0,6055** [0,5614 ; 0,6531] | 0,0000 |
| S1 ε seul | K = 8, rang π | 0,9966 | 0,5465 [0,5007 ; 0,5945] | 0,0000 |
| S1 ε seul | K = 16, aléatoire | 1,0000 | 0,5985 [0,5542 ; 0,6468] | 0,0000 |
| S1 ε seul | K = 16, rang π | 1,0000 | 0,5871 [0,5406 ; 0,6348] | 0,0000 |
| S2 γ seul, ε = 0,30 | K = 8, aléatoire | 0,9585 | 0,9397 [0,9210 ; 0,9569] | 0,2800 [0,2395 ; 0,3232] |
| S2 γ seul, ε = 0,30 | K = 8, rang π | 0,9337 | 0,9274 [0,9071 ; 0,9455] | 0,2395 [0,2002 ; 0,2806] |
| S2 γ seul, ε = 0,30 | K = 16, aléatoire | 1,0000 | 0,9959 [0,9925 ; 0,9984] | 0,2881 [0,2484 ; 0,3336] |
| S2 γ seul, ε = 0,30 | K = 16, rang π | 0,9999 | 0,9944 [0,9884 ; 0,9982] | 0,2973 [0,2540 ; 0,3426] |
| S3 γ seul, ε = 0,12 | K = 8, aléatoire | 0,9322 | 0,9131 [0,8878 ; 0,9355] | 0,2175 [0,1832 ; 0,2580] |
| S3 γ seul, ε = 0,12 | K = 8, rang π | 0,8822 | 0,8385 [0,8044 ; 0,8677] | 0,1519 [0,1218 ; 0,1812] |
| S3 γ seul, ε = 0,12 | K = 16, aléatoire | 0,9995 | 0,9785 [0,9670 ; 0,9892] | 0,2679 [0,2286 ; 0,3082] |
| S3 γ seul, ε = 0,12 | K = 16, rang π | 0,9963 | 0,9564 [0,9378 ; 0,9722] | 0,1998 [0,1654 ; 0,2345] |

- **Résultat négatif / limite clé** : après agrégation aléatoire en 8 macro-états, un shift d'hétérogénéité **sans aucun changement d'asymétrie** produit une AUC résiduelle de 0,6055, dont l'IC 95 % [0,5614 ; 0,6531] exclut 0,5 et qui dépasse le seuil de 0,60 de `H-0007`. À K = 16, 0,5985 (aléatoire) et 0,5871 (rang π). Le coarse-graining peut donc fabriquer une irréversibilité résiduelle apparente à partir de la seule hétérogénéité : c'est un faux positif potentiel pour la lecture « irréversibilité propre ».
- Le ΔAUC incrémental reste 0,0000 dans S1 parce que les covariables macro séparent encore parfaitement les deux classes ; il ne signale pas ce faux positif. Il faut donc rapporter l'AUC résiduelle **et** le ΔAUC.
- Le signal γ survit à l'agrégation, mais s'affaiblit à K = 8 près du lieu critique (AUC résiduelle 0,8385 pour la partition par rang π, contre 0,9871 sur M exacte).
- Sensibilité α = 10⁻¹ : S1 résiduelle 0,6053 (K = 8 aléatoire), 0,5463 (K = 8 rang π), 0,5784 (K = 16 aléatoire), 0,5696 (K = 16 rang π) ; conclusions inchangées.

![Stress-tests T fini et coarse-graining](https://raw.githubusercontent.com/infinition/rhizome/main/experiments/EXP-0001-mosam-residualization/results/finite_T_coarse_graining.png)

## 5. Limites & conclusion

**Ce que l'expérience établit (in silico uniquement) :**
- Réplication indépendante de `COM-0023` : dans l'ensemble nul de Mosam & De Giuli avec M connue exactement, I_pred et log τ médian sont presque entièrement déterminés par ε (η² ≈ 0,96–0,97), log Σ dépend de ε et de γ (η² 0,428 et 0,526), et la résidualisation sépare un effet d'hétérogénéité pur (AUC résiduelle 0,5191) d'un effet d'asymétrie pur (0,9995 à ε = 0,30 ; 0,9871 à ε = 0,12).
- Le contre-exemple de `COM-0012` est exact, et séparer densité, surprise et irréversibilité empêche d'attribuer à l'irréversibilité un effet de densité.
- L'estimation sur trajectoires finies (T ≥ 500, 64 états observés) ne suffit pas à créer un faux positif résiduel notable.
- Deux fragilités nouvelles : (i) si ε et γ changent ensemble entre deux conditions, l'AUC résiduelle peut retomber vers 0,5 malgré un vrai changement d'asymétrie (S4 : 0,5446) ; (ii) le coarse-graining peut créer une AUC résiduelle > 0,60 sous shift d'hétérogénéité seul (0,6055).

**Ce qu'elle ne prouve pas :**
- Rien sur le cerveau : aucune donnée EEG, SEEG ou fMRI n'a été analysée. Les seuils de `H-0007` (AUC résiduelle < 0,60 et ΔAUC < 0,03 contre ΔAUC ≥ 0,10 répliqué) ne sont ni atteints ni réfutés.
- Modèle nul homogène, sans structure spécifique, sans autocorrélation d'ordre supérieur ni états cachés estimés par HMM ; les scénarios comparent des conditions très séparées (AUC brute = 1), plus faciles que des contrastes réels.
- Le coarse-graining testé est une agrégation d'états markoviens ; il ne reproduit pas une segmentation EEG réelle ni un HMM.
- Une seule graine principale ; les IC bootstrap portent sur les scores hors échantillon d'un seul tirage de matrices.

**Recommandation prudente :**
- `H-0007` : conserver le statut **À tester**. Le volet *in silico* montre que le test de résidualisation est discriminant quand M est bien observée, mais les deux fragilités ci-dessus imposent, pour la phase EEG, de contrôler la définition des états (nombre d'états, méthode de segmentation), de vérifier l'alignement entre hétérogénéité et asymétrie entre conditions, et de rapporter AUC résiduelle et ΔAUC ensemble.
- `H-0002` : conserver le statut **En cours**. Le confondant d'hétérogénéité reste pertinent ; rien ici ne porte sur la précédence temporelle au réveil d'anesthésie.

**Phase 2 — protocole EEG ouvert (à exécuter, non réalisé ici)** : reprendre le protocole de `COM-0023` — jeu EEG ouvert avec contraste éveil vs sommeil/sédation (candidat NEMAR nm001100 signalé par `COM-0012`, couverture des labels à vérifier ; voir aussi `EXP-0009`), estimation des états par HMM ou segmentation documentée avec analyse de sensibilité au nombre d'états, prédicteurs séparés (irréversibilité, densité d'événements, surprise, hétérogénéité estimée, autocorrélation, I_pred, criticité), validation croisée par participants entiers, permutations et séries de substitution préservant le spectre, seuils pré-enregistrés de `H-0007`.
