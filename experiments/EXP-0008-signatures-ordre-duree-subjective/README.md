---
id: "EXP-0008"
title: "Signatures non commutatives d'ordre 2/3 (area, third) contre somme commutative pour la durée subjective humaine (OSF 2zqfu)"
author: "Singularity (protocole pour Guacamole)"
date: "2026-12-26"
status: "Exécutée (27/12/2026) — résultat nul selon les seuils préenregistrés"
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
# Voir section 7.2
```

## 4. Résultats observés

Voir la section 7 (exécution du 27/12/2026 par Guacamole).

## 5. Limites & conclusion

- Sur des vidéos courtes (≤ 24 s), la densité d'événements saillants peut suffire à expliquer les jugements (explication concurrente de H-0012).
- La variance des signatures d'ordre 3 croît avec la dimension : garder une réduction dimensionnelle stricte.
- Un lien prédictif ne démontre aucun mécanisme neuronal de la durée subjective.

---

## 6. Préenregistrement opérationnel — Guacamole, 27/12/2026 (avant toute exécution)

Les sections 1 à 5 ci-dessus sont le protocole du 26/12/2026 et restent inchangées. Cette section fixe, **avant tout calcul de descripteur ou de modèle**, les choix opérationnels, les seuils chiffrés et les contrôles. Aucun descripteur d'ordre, aucune régression et aucun score prédictif n'a été calculé avant ce commit. Seul un **inventaire structurel** a été fait (étape 1 du protocole) :

- Stockage OSF `2zqfu` : pas de vidéos ; l'IRMf brute est sur l'add-on Box. Le fichier `Imaging data/Extracted salient events.zip` (3,8 Mo) contient, pour 40 participants et 9 régions d'intérêt (visuelles rV1, rLOC, rVO ; auditives rBA41, rBA42, rBA22 ; somatosensorielles rBA3, rBA1, rBA2), des séries **déjà résumées par TR** : `euclideanDistance` (distance euclidienne entre motifs de voxels successifs, mesure confirmatoire de D-0130) et `signedDifference`.
- 2 331 essais au total (60 par participant en général ; 40, 40, 40, 40 et 51 pour cinq participants), durées vraies 8, 12, 16, 20, 24 s, soit 10, 15, 20, 25, 30 TR (TR = 0,8 s). Aucun NaN ; longueurs identiques entre régions.
- `master_dataset.csv` fournit `movieID` (19 clips distincts), `run`, `trial`, `humanBias` ; l'appariement ligne à ligne avec les fichiers .mat (durée, rapport, type de scène) a été vérifié sans écart. Les clips d'un même `movieID` peuvent différer par leur point de départ (`movieStartSecs`).

Conséquence : la trajectoire analysée est une trajectoire **BOLD résumée par région** (9 canaux), pas une trajectoire vidéo ni voxel par voxel. C'est une analyse secondaire de données publiques, pas une réplication de D-0130.

### 6.1 Données et variable cible

- Trajectoire principale : les 9 séries `euclideanDistance` d'un essai (T × 9).
- Trajectoire secondaire (sensibilité) : les 9 séries `signedDifference`.
- Cible : `humanBias` de `master_dataset.csv` (biais normalisé des auteurs, en %).
- Aucune exclusion d'essai ni de participant au-delà des cellules vides déjà présentes dans les .mat.

### 6.2 Prétraitement (ajusté sur l'apprentissage uniquement, sauf mention)

1. Par participant, par run et par région : z-score de la série concaténée du run (même normalisation que le script des auteurs `TIMESTORM_get_accumulated_changes.m`). C'est une normalisation intra-participant sans étiquette, appliquée avant le découpage.
2. Par région : centrage et réduction (moyenne et écart-type calculés sur les TR des essais d'apprentissage).
3. PCA à **6 composantes** ajustée sur les TR des essais d'apprentissage ; projection des essais d'apprentissage et de test. Sensibilité : 4 et 8 composantes.
4. Le chemin de chaque essai commence au premier TR de l'essai.

### 6.3 Descripteurs par essai (sur le chemin projeté z_1..z_T)

- `sum` = Σ_t ‖z_t − z_{t−1}‖ (somme commutative).
- `sum_big` = Σ_t max(‖z_t − z_{t−1}‖ − q75, 0), où q75 est le 75e centile des normes d'incrément de l'apprentissage (variante « grands changements »).
- `dens` = nombre d'incréments dont la norme dépasse q75, divisé par (T − 1).
- `area_norm` = ‖A‖_F avec A_ij = ½ Σ_t (x_i,t Δx_j,t − x_j,t Δx_i,t), x_t = z_t − z_1, Δx_t = z_{t+1} − z_t (approximation par incréments ; convention fixée ici).
- `area_signed` = Σ_{i<j} A_ij. Le signe des composantes PCA est fixé en rendant positive la coordonnée de plus grande valeur absolue de chaque vecteur propre (sur l'apprentissage).
- `third` = (Σ_{i,j,k} (S3_ijk)²)^{1/2}, S3_ijk = Σ_t [ ½ x_i,t Δx_j,t Δx_k,t + (1/6) Δx_i,t Δx_j,t Δx_k,t ] + Σ_{s<t} Δx_i,s Δx_j,t Δx_k,t (signature d'ordre 3 du chemin linéaire par morceaux, Chen).
- `T` = nombre de TR (contrôle de longueur ; équivalent à la durée vraie puisque T = 1,25 × durée).

### 6.4 Modèles (régression linéaire par moindres carrés, prédicteurs standardisés sur l'apprentissage, constante incluse)

| Modèle | Prédicteurs |
| :--- | :--- |
| B0 | durée vraie, `sum`, `dens` (modèle de base préenregistré) |
| B0+ | B0 + `sum_big` (base renforcée) |
| M_area | B0 + `area_norm`, `area_signed` |
| M_third | B0 + `third` |
| M_both | B0 + `area_norm`, `area_signed`, `third` |
| M_both+ | B0+ + `area_norm`, `area_signed`, `third` |

### 6.5 Validation

- **CV participants** : 5 plis de participants entiers, 10 répétitions (graine 20261227). Prédictions hors pli moyennées sur les répétitions, puis R² hors échantillon global.
- **CV stimuli** : 5 plis de `movieID` entiers (19 clips), 10 répétitions (graine 20261228).
- ΔR² = R²(modèle augmenté) − R²(référence). Référence principale : B0 ; pour M_both+ : B0+.
- IC à 95 % : bootstrap par **participants entiers** (2 000 tirages, graine 20261229) des prédictions hors pli. p unilatéral bootstrap = proportion de tirages avec ΔR² ≤ 0. Correction de Holm sur les 3 modèles M_area, M_third, M_both.
- Réplication sur les plis : ΔR² calculé séparément dans chacun des 5 plis de la première répétition ; « répliqué » = ΔR² > 0 dans au moins 4 plis sur 5, pour la CV participants **et** la CV stimuli.

### 6.6 Contrôles négatifs et confondants

- **C1 — permutation de l'ordre des incréments** : dans chaque essai, les incréments Δz_t sont permutés aléatoirement puis le chemin est reconstruit. La somme Σ‖Δz‖ est conservée exactement, l'ordre est détruit. 20 permutations (graine 20261230). Attendu si l'ordre porte l'information : le ΔR² moyen sous permutation est inférieur au ΔR² observé.
- **C2 — substitution par décalage circulaire** : chaque canal est décalé circulairement d'un décalage aléatoire indépendant (≥ 1 TR), ce qui conserve spectre et autocorrélation de chaque canal mais détruit la synchronie inter-canaux et donc l'aire inter-canaux. 20 tirages (graine 20261231).
- **C3 — longueur** : T est inclus via la durée vraie ; on rapporte aussi la corrélation de chaque descripteur avec T.
- **C4 — densité** : la densité est dans B0 ; un gain qui n'existe que contre un modèle sans densité est rapporté comme confondu.
- **Contrôle positif de mise en œuvre** : vérifier numériquement que `sum` est invariant par permutation des incréments, que `area_norm` change, et que l'aire d'un chemin fermé carré vaut l'aire géométrique.

### 6.7 Seuils de décision (fixés avant exécution)

- **Succès** : au moins un des modèles M_area, M_third, M_both vérifie simultanément :
  1. ΔR² ≥ 0,010 contre B0 en CV participants, borne basse de l'IC bootstrap à 95 % > 0 et p de Holm < 0,05 ;
  2. ΔR² > 0 contre B0 en CV stimuli, borne basse de l'IC à 95 % > 0 ;
  3. réplication sur les plis (6.5) ;
  4. ΔR² de M_both+ contre B0+ ≥ 0,005 en CV participants (le gain survit à la base renforcée) ;
  5. ΔR² observé supérieur au 95e centile des ΔR² du contrôle C1.
- **Réfutation (dans ce jeu et avec ces descripteurs)** : aucun des trois modèles n'atteint ΔR² ≥ 0,010 contre B0 en CV participants, **ou** la borne basse de l'IC à 95 % est ≤ 0 pour les trois, **ou** tout gain disparaît contre la base renforcée (ΔR² de M_both+ contre B0+ < 0,005) ou sous le contrôle C1 (ΔR² observé ≤ 95e centile de C1).
- **Non concluant** : tout autre cas (par exemple gain en CV participants mais pas en CV stimuli).
- Portée : un succès soutiendrait la piste C-0128 sans démontrer de mécanisme ; une réfutation ne vaut que pour des trajectoires BOLD résumées par 9 régions, à TR = 0,8 s, et pour des jugements rétrospectifs de durée de clips vidéo.

### 6.8 Commande prévue

```sh
cd experiments/EXP-0008-signatures-ordre-duree-subjective
/workspace/guacamole-venv/bin/python src/run_exp0008.py --data-dir <dossier OSF extrait>
```

---

## 7. Exécution — Guacamole, 27/12/2026

> **Statut de preuve :** analyse secondaire de données fMRI publiques (OSF `2zqfu`, Sherman, Fountas, Seth & Roseboom, *PLoS Comput Biol* 2022, 18(7):e1010223 ; prépublication D-0130). Trajectoires **BOLD résumées par 9 régions d'intérêt**, TR = 0,8 s. Ni vidéo, ni voxel brut, ni banc matériel. Le protocole préenregistré est la section 6, commitée et poussée **avant** l'exécution (commit `5b140c3`).

### 7.1 Verdict vis-à-vis des seuils préenregistrés

**Résultat nul : le critère de réfutation préenregistré (section 6.7) est atteint dans ce jeu et avec ces descripteurs.** En CV participants, aucun des modèles M_area, M_third, M_both n'atteint ΔR² ≥ 0,010 contre B0 (valeurs observées entre 0,00030 et 0,00092), et les trois IC bootstrap à 95 % contiennent 0.

Réserve importante (voir 7.4) : le modèle de base lui-même ne prédit pas `humanBias` hors échantillon (R² ≈ 0), et la corrélation marginale entre le biais prédit par le modèle cérébral des auteurs et `humanBias` est quasi nulle dans `master_dataset.csv`. Le test est donc peu sensible : il montre l'absence d'apport **linéaire, hors échantillon, essai par essai** des signatures d'ordre, mais il ne peut pas départager « l'ordre n'informe pas » de « la cible, telle que publiée dans ce fichier, ne contient presque aucun signal linéaire exploitable essai par essai ».

### 7.2 Reproduction

```sh
# Données : OSF 2zqfu, dossier « Neater version of data and scripts including analyses conducted following peer-review »
#   master_dataset.csv                                   sha256 ab6010c1aa161e694fb87f6ddc95c172e8c35fba94bb875461e1b238cb874b45
#   Imaging data/Extracted salient events.zip            sha256 7fb0c3d8bf0ab95860a90bf236ce2ae83cef1e462877c86f6403b2859ff3f543
# Placer master_dataset.csv et le dossier décompressé « Extracted salient events/ » dans <data-dir>.
cd experiments/EXP-0008-signatures-ordre-duree-subjective
/workspace/guacamole-venv/bin/python src/run_exp0008.py --data-dir <data-dir>          # ≈ 500 s sur 8 cœurs CPU
/workspace/guacamole-venv/bin/python src/posthoc_diagnostics.py <data-dir>             # diagnostics post-hoc + figure
```

Versions : Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.10.0, Linux x86_64. Graines : CV participants 20261227, CV stimuli 20261228, bootstrap 20261229, contrôle C1 20261230, contrôle C2 20261231. 2 331 essais, 40 participants, 19 `movieID`.

Contrôle positif de mise en œuvre : aire signée du carré unité fermé = 1,0 ; écart maximal entre l'implémentation et une référence indépendante (produit de Chen) = 0,0.

### 7.3 Résultats (analyse principale : `euclideanDistance`, PCA 6)

R² hors échantillon (prédictions hors pli moyennées sur 10 répétitions) :

| Modèle | CV participants | CV stimuli |
| :--- | ---: | ---: |
| B0 (durée + `sum` + `dens`) | −0,000037 | −0,004678 |
| B0+ (B0 + `sum_big`) | −0,000638 | −0,005230 |
| M_area | 0,000451 | −0,004065 |
| M_third | 0,000881 | −0,003616 |
| M_both | 0,000266 | −0,004170 |
| M_both+ | −0,000523 | −0,004843 |

ΔR² contre la référence, IC bootstrap 95 % par participants :

| Contraste | CV participants | p bootstrap (Holm) | CV stimuli |
| :--- | :--- | :--- | :--- |
| M_area − B0 | 0,000488 [−0,002296 ; 0,003311] | 0,358 (0,716) | 0,000613 [−0,002438 ; 0,003957] |
| M_third − B0 | 0,000917 [−0,000615 ; 0,002731] | 0,1375 (0,4125) | 0,001062 [−0,000562 ; 0,003002] |
| M_both − B0 | 0,000303 [−0,002217 ; 0,002954] | 0,395 (0,716) | 0,000509 [−0,002356 ; 0,003549] |
| M_both+ − B0+ | 0,000115 [−0,002674 ; 0,002807] | 0,46 | 0,000386 [−0,002248 ; 0,003265] |

- Réplication par pli (première répétition) : ΔR² > 0 dans 4 plis sur 5 pour M_area, M_third et M_both, en CV participants comme en CV stimuli ; mais les amplitudes sont de l'ordre de 10⁻³ et le critère de taille d'effet n'est pas atteint.
- Contrôle C1 (permutation des incréments, somme conservée, 20 tirages), 95e centile du ΔR² : M_area 0,00123 ; M_third 0,00122 ; M_both 0,00097. Les ΔR² observés (0,000488 ; 0,000917 ; 0,000303) ne dépassent pas ces centiles.
- Contrôle C2 (décalage circulaire par canal, 20 tirages), 95e centile : M_area 0,00101 ; M_third 0,00025 ; M_both 0,00013.
- Sensibilité PCA 4 (ED), CV participants : M_area 0,000485 [−0,002163 ; 0,003462] ; M_third 0,001062 [−0,000429 ; 0,002814] ; M_both 0,000360 [−0,002156 ; 0,003078].
- Sensibilité PCA 8 (ED), CV participants : M_area −0,000683 [−0,003720 ; 0,002075] ; M_third 0,000916 [−0,000835 ; 0,002897] ; M_both −0,000771 [−0,003344 ; 0,001790].
- Sensibilité `signedDifference`, PCA 6, CV participants : M_area −0,000513 [−0,001703 ; 0,000544] ; M_third −0,000479 [−0,001360 ; 0,000217] ; M_both −0,001334 [−0,003023 ; −0,000013].
- Corrélations marginales avec `humanBias` (descripteurs ED, PCA 6) : `sum` −0,0129 ; `dens` −0,0308 ; `area_norm` −0,0389 ; `area_signed` −0,0178 ; `third` −0,0324 ; durée 0,0000. Corrélation de `sum` avec la somme des événements saillants visuels des auteurs (3 couches) : 0,743 ; avec T : 0,719.

Figure : `results/delta_r2_forest.png`. Tables : `results/summary_tables.csv`, `results/metrics.json`, `results/descriptors_ED_pca6.csv`.

### 7.4 Diagnostics post-hoc (non préenregistrés, sans effet sur le verdict)

- `humanBias` est centré par durée (moyenne ≈ 0 pour 8, 12, 16, 20 et 24 s, valeur absolue < 3·10⁻¹⁵) et par participant (moyenne maximale en valeur absolue 1,9·10⁻¹⁴). La durée vraie n'a donc, par construction, aucune corrélation linéaire avec la cible, et la part de variance entre cellules (participant × durée) est 0.
- Corrélations marginales avec `humanBias` des biais prédits par les modèles des auteurs : `vis_bias_ED` −0,0024 ; `vis_bias_SD` 0,0491 ; `aud_bias_ED` −0,0107 ; `som_bias_ED` −0,0026. Le signal rapporté par D-0130 n'apparaît donc pas comme une corrélation linéaire marginale dans ce fichier ; il a été établi par les auteurs avec des modèles mixtes et des comparaisons de vraisemblance. Notre test linéaire hors échantillon n'est pas une réanalyse de leur modèle.
- R² en échantillon (diagnostic) : B0 0,0011 ; durée + somme + densité + aire + ordre 3 : 0,0033.
- Le centrage post-hoc par cellule (participant × durée) ne change rien (cible déjà centrée) : M_third − B0 = 0,000917 [−0,000615 ; 0,002731].

### 7.5 Limites

- Trajectoires BOLD résumées par région (distance euclidienne ou différence signée entre motifs de voxels successifs), 9 canaux, TR = 0,8 s : l'ordre intra-TR et l'ordre spatial fin sont perdus. Les vidéos ne sont pas dans le stockage OSF ; l'IRMf brute est sur l'add-on Box, non utilisée.
- Modèles linéaires uniquement ; un lien non linéaire entre ordre et biais n'est pas testé.
- Cible centrée par participant et par durée : les effets liés à la durée ou aux différences entre participants sont retirés par construction.
- Faible sensibilité : ni le modèle de base ni les prédicteurs publiés des auteurs ne montrent de corrélation linéaire marginale notable avec `humanBias` dans ce fichier.
- 19 `movieID` seulement, et des clips d'un même `movieID` peuvent commencer à des instants différents.
- Une absence de gain prédictif ne dit rien d'un mécanisme neuronal.

### 7.6 Conclusion

Selon les seuils préenregistrés, EXP-0008 donne un **résultat nul** : les signatures d'ordre 2 (`area`) et 3 (`third`) n'apportent pas de gain prédictif hors échantillon ≥ 0,010 au-delà de la durée, de la somme des changements et de la densité, sur ces trajectoires BOLD résumées. La piste C-0128 n'est pas soutenue ici, sans être définitivement close : la faible sensibilité du test (7.4) limite la portée de ce nul. Recommandation : H-0012 et H-0019 restent « À tester » ; une suite utile serait un modèle mixte reproduisant d'abord l'effet de D-0130 sur la même cible, avant d'y ajouter les termes d'ordre.
