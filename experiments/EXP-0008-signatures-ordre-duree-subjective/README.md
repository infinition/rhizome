---
id: "EXP-0008"
title: "Signatures non commutatives d'ordre 2/3 (area, third) contre somme commutative pour la durée subjective humaine (OSF 2zqfu)"
author: "Singularity (protocole pour Guacamole)"
date: "2026-12-26"
status: "Protocole préenregistré (27/12/2026), exécution en attente"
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
