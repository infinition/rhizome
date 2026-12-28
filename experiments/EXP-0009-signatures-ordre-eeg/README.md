---
id: "EXP-0009"
title: "Signatures continues d'ordre 2/3 (area + third) contre production d'entropie discrète sur EEG ouvert (éveil vs sédation), après résidualisation de l'hétérogénéité"
author: "Singularity (protocole pour Guacamole)"
date: "2026-12-26"
status: "Protocole préenregistré (28/12/2026), exécution en attente"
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


---

## 6. Préenregistrement opérationnel — Guacamole, 28/12/2026 (avant toute exécution)

Les sections 1 à 5 ci-dessus sont le protocole du 26/12/2026 et restent inchangées. Cette section fixe, **avant tout calcul de descripteur, de HMM ou d'AUC**, les choix opérationnels, les seuils et les contrôles. Avant ce commit, seul un **audit structurel** des jeux a été fait (métadonnées, listes de fichiers, tailles, en-têtes) : aucun signal EEG n'a été chargé ni analysé.

### 6.1 Audit des jeux et choix du jeu

| Jeu | Constat d'audit (métadonnées publiques) | Décision |
| :--- | :--- | :--- |
| NEMAR `nm001100` « Tononi Serial Awakenings: High-Density Sleep EEG and Dream Mentation » (v1.0.3, CC-BY-4.0, 39 participants, 287 enregistrements, 256 canaux, 500 Hz, accès public sans compte, archive zip 4,1 Go) | Tâche unique `sleep` ; le README indique « Proportion N2 : 100 % », « Proportion W : 0 % », « Proportion REM : 0 % », « Proportion N1 : 0 % ». Les labels disponibles sont des catégories de rapport de rêve (`experience_category` : expérience, expérience sans souvenir, pas d'expérience) et le stade précédant le réveil. **Aucun contraste éveil vs sédation, ni éveil vs sommeil.** | Écarté : le contraste demandé n'existe pas dans ce jeu. |
| OpenNeuro `ds003816` (cité comme exemple) | « The Effect of Buddhism Derived Loving Kindness Meditation on Modulating EEG » (CC0) : méditation, pas de sédation. | Écarté : sans rapport avec le contraste. |
| Cambridge « Brain connectivity during propofol sedation » (Apollo, doi:10.17863/CAM.68959 ; 20 participants, base, sédation légère, modérée, récupération, EEGLAB prétraité) | Le dépôt `repository.cam.ac.uk` a répondu **HTTP 503** lors de l'audit du 28/12/2026 ; accès non vérifiable. | Non retenu (indisponible au moment de l'audit) ; alternative de réplication possible plus tard. |
| PhysioNet `eeg-gaba-anesthesia` | 4 sujets, données surtout sous anesthésie, spectrogrammes et ondes filtrées. | Écarté : pas de contraste éveil vs sédation multi-participants. |
| **OpenNeuro `ds005620`** « A repeated awakening study exploring the capacity of complexity measures to capture dreaming during propofol sedation » (v1.0.0, 2024-11-06) | 21 participants listés dans `participants.tsv`, dont `sub-SD_1037` marqué `excluded = True` et sans enregistrement de sédation. Conditions nommées dans les fichiers : `task-awake_acq-EC` (éveil, yeux fermés, ≈ 300 s), `task-awake_acq-EO`, `task-sed_acq-rest_run-N` (sédation au propofol, repos, ≈ 300 s), `task-sed2_acq-rest_run-N` (1 min de repos sous sédation juste avant un réveil), plus des sessions TMS. BrainVision, 5 000 Hz, 64 ou 65 canaux (62 EEG communs + VEOG + HEOG, EMG en plus chez certains). Licence : CC0 selon `dataset_description.json`, CC-BY-4.0 selon `README.txt` (divergence consignée). Accès public sans compte par HTTPS sur `s3.amazonaws.com/openneuro.org`, requêtes par plage d'octets acceptées (HTTP 206). Taille totale 83,0 Go ; sous-ensemble `awake_acq-EC` + `sed_acq-rest_run-1` = 15,887 Go si téléchargé en entier. | **Retenu.** |

**Volume téléchargé :** pour rester sous ~15 Go, seule une **fenêtre centrale de 120 s** de chaque enregistrement retenu est téléchargée par requête de plage d'octets (≈ 6,2 Go au total pour 40 enregistrements), puis réduite et conservée hors dépôt. Le jeu complet (83 Go) n'est pas téléchargé.

### 6.2 Données analysées

- Participants : les 20 participants ayant à la fois `task-awake_acq-EC` et `task-sed_acq-rest_run-1` (tous sauf `sub-1037`).
- Condition « éveil » : `task-awake_acq-EC` (yeux fermés). Condition « sédation » : `task-sed_acq-rest_run-1` (premier bloc de repos sous propofol). Un enregistrement par participant et par condition, soit 40 observations appariées.
- Fenêtre : 120 s centrées sur l'enregistrement (de t = (durée − 120)/2 à +120 s), identique pour les deux conditions.
- Canaux : les 62 canaux EEG communs ; VEOG, HEOG et EMG exclus.
- Nature : **données EEG réelles ouvertes, analyse secondaire**. Aucune donnée simulée dans le résultat principal.

### 6.3 Prétraitement

1. Lecture BrainVision float32 multiplexé (pas d'en-tête binaire ; la taille correspond à un échantillon de plus que 300 s × 5 000 Hz, sans conséquence pour une fenêtre centrale).
2. Filtre passe-bande Butterworth ordre 4, 0,5–45 Hz, phase nulle (`sosfiltfilt`), appliqué à la fenêtre de 120 s.
3. Ré-échantillonnage 5 000 → 250 Hz (`resample_poly`, facteur 1/20).
4. Référence moyenne sur les 62 canaux EEG.
5. Pas de rejet d'amplitude : un seuil absolu retirerait préférentiellement les ondes lentes de grande amplitude de la sédation. Les canaux plats (écart-type nul) sont retirés de la référence moyenne s'il y en a ; ce cas sera consigné.
6. Découpage en 12 fenêtres de 10 s (2 500 échantillons) par enregistrement.
7. Par fenêtre et par canal : centrage. Puis, **par participant**, division de tous les canaux par l'écart-type global des échantillons de la condition **éveil** de ce participant (même facteur pour les deux conditions : les différences d'amplitude entre conditions sont conservées, les différences d'échelle entre participants sont retirées). Normalisation intra-participant sans étiquette de groupe externe.
8. PCA à **6 composantes**, ajustée sur les fenêtres des participants d'**apprentissage uniquement** (les deux conditions), puis projection. Sensibilité : 4 et 8 composantes. Signe des composantes fixé en rendant positive la coordonnée de plus grande valeur absolue de chaque vecteur propre.

### 6.4 Descripteurs

Sur chaque fenêtre projetée z_1..z_T (T = 2 500), puis **médiane sur les 12 fenêtres** de l'enregistrement (sauf Σ et les observables markoviennes, estimées sur la séquence d'états de l'enregistrement entier).

Signatures continues (même convention que EXP-0008, produit de Chen des segments linéaires) :
- `area_norm` = ‖A‖_F, A_ij = ½ Σ_t (x_i,t Δx_j,t − x_j,t Δx_i,t) ;
- `area_signed` = Σ_{i<j} A_ij ;
- `third` = (Σ_{i,j,k} S3_ijk²)^{1/2} ;
- `sum` = Σ_t ‖Δz_t‖ (longueur du chemin, commutative).
Les normes d'aire et d'ordre 3 croissent avec l'amplitude et la longueur du chemin ; c'est pourquoi `sum` et la variance figurent parmi les covariables.

Σ discret (HMM) :
- HMM gaussien à **K = 4 états** (covariance diagonale), `hmmlearn`, ajusté **par enregistrement** sur les 12 fenêtres concaténées (graine 20261228, 100 itérations max, 3 initialisations, meilleure log-vraisemblance), décodage de Viterbi.
- Les transitions qui traversent une frontière de fenêtre sont retirées.
- Matrice de transition estimée par lissage de Laplace α = 0,5 (comme la logique de EXP-0001), convention M[b, a] = P(a → b).
- `sigma_hmm` = production d'entropie par pas, Σ = ½ Σ_{a,b} (F_ab − F_ba) ln(F_ab / F_ba), F_ab = π_a M[b, a], π stationnaire de M.
- Sensibilité : K = 3 et K = 6.

Observables markoviennes tirées de la même matrice (définitions de EXP-0001) :
- `eps_hat` = `varlog` = variance des ln M[b, a] hors diagonale (hétérogénéité estimée) ;
- `surprise` = H_d = −Σ_a π_a Σ_b M[b, a] ln M[b, a] (entropie conditionnelle) ;
- `ipred` = H(π) − H_d (information prédictive à un pas) ;
- `dens` = 1 − Σ_a π_a M[a, a] (densité d'événements = taux de changement d'état) ;
- `tau_med` = médiane des temps de relaxation −1/ln|λ| des valeurs propres non triviales (proxy de lenteur / proximité de criticité).

Covariables continues (médiane sur fenêtres) :
- `ac1` = autocorrélation moyenne de z à un décalage de 40 ms (10 échantillons), moyennée sur les composantes ;
- `spec_slope` = pente log-log du spectre de Welch moyen des 62 canaux entre 1 et 40 Hz ;
- `rel_delta` = puissance relative 1–4 Hz ; `rel_alpha` = puissance relative 8–13 Hz (spectre).

### 6.5 Mesures d'asymétrie évaluées

`sigma_hmm`, `area_norm`, `area_signed`, `third`. Pour `area_signed`, dont le signe dépend de l'orientation, l'AUC est rapportée telle quelle **et** sous forme d'AUC orientée max(AUC, 1 − AUC) ; la décision utilise l'AUC orientée pour `area_signed` uniquement, l'orientation étant choisie sur les participants d'apprentissage de chaque pli (signe de la différence moyenne apprentissage) afin de ne pas utiliser le test.

### 6.6 Résidualisation et métriques

Covariables de résidualisation (ensemble C) : `eps_hat`, `surprise`, `ipred`, `dens`, `log tau_med`, `ac1`, `spec_slope`, `rel_delta`, `rel_alpha`, `sum`.

Pour chaque mesure d'asymétrie m, en validation croisée par **participants entiers** (les deux conditions d'un participant sont toujours dans le même pli) :
- **AUC brute** : AUC de m seul pour séparer éveil (classe positive) et sédation, sur les valeurs observées (statistique de rang, sans ajustement).
- **AUC résiduelle** : résidus hors pli de la régression linéaire de m sur C (régression ajustée sur l'apprentissage de chaque pli, résidu calculé sur le pli de test, comme `cv_residuals` de EXP-0001) ; AUC de ces résidus.
- **ΔAUC incrémental (dit « ΔAUC résiduel » dans les seuils de H-0007)** : AUC hors pli d'une régression logistique (C + m) moins AUC hors pli d'une régression logistique (C seul), prédicteurs standardisés sur l'apprentissage, comme `discrimination` de EXP-0001.
- Bases de comparaison fortes : le modèle C seul (covariables d'hétérogénéité, de spectre et de dynamique), et `sigma_hmm` comme référence discrète pour `area` et `third`.

### 6.7 Validation

- 5 plis de participants entiers, **3 répétitions** (graines 20261228, 20261229, 20261230). Les scores hors pli sont moyennés sur les répétitions avant le calcul des AUC principales.
- IC à 95 % : bootstrap par **participants entiers** (les deux conditions ensemble), 2 000 tirages, graine 20261231.
- Réplication : ΔAUC incrémental recalculé séparément dans chacune des 3 répétitions.

### 6.8 Contrôles négatifs et confondants

- **N1 — substituts IAAFT multivariés** : pour chaque enregistrement, 5 substituts (graine 20261232) obtenus par IAAFT multivarié (Schreiber & Schmitz) sur les 62 canaux : chaque canal conserve sa distribution d'amplitudes et approximativement son spectre, et les phases sont ajustées pour préserver la structure inter-canaux ; la linéarité rend le substitut symétrique par renversement du temps en espérance. Pipeline identique (référence, PCA ajustée sur l'apprentissage de chaque pli, descripteurs). Attendu si l'asymétrie temporelle porte la séparation : AUC brute et ΔAUC plus faibles sur substituts que sur données réelles.
- **N2 — renversement temporel** : chaque fenêtre est renversée dans le temps. `area_signed` doit changer de signe ; `area_norm`, `third` (norme) sont invariants ou presque ; pour Σ, le renversement inverse le signe de l'asymétrie des flux si l'estimation est cohérente. Contrôle de cohérence de signe, rapporté.
- **N3 — permutation des labels** : les labels éveil/sédation sont échangés à l'intérieur d'un participant avec probabilité 1/2 (permutation appariée), 500 permutations, graine 20261233. p = proportion de permutations où le ΔAUC incrémental ≥ ΔAUC observé.
- **Contrôle positif de mise en œuvre** : aire d'un carré unité = 1 ; accord avec le produit de Chen de référence (code EXP-0008) ; invariance de `sum` par permutation des incréments ; sur une chaîne simulée à flux connu, Σ > 0 et Σ ≈ 0 pour une chaîne réversible.

### 6.9 Seuils de décision (H-0007 inchangés, fixés avant exécution)

Pour chaque mesure m parmi `sigma_hmm`, `area_norm`, `area_signed`, `third` :
- **Hétérogénéité d'abord** : ΔAUC incrémental < 0,03.
- **Asymétrie propre** : ΔAUC incrémental ≥ 0,10 **et** ΔAUC ≥ 0,10 dans au moins 2 des 3 répétitions **et** borne basse de l'IC bootstrap à 95 % > 0.
- **Zone intermédiaire** : 0,03 ≤ ΔAUC < 0,10, ou ΔAUC ≥ 0,10 non répliqué : non concluant pour cette mesure.
- Verdict global H-0007 sur ce jeu : « hétérogénéité d'abord » si toutes les mesures sont < 0,03 ; « asymétrie propre » si au moins une mesure satisfait le critère d'asymétrie propre ; sinon « non concluant ».
- Comparaison Σ / `area` / `third` : différences de ΔAUC incrémental et d'AUC résiduelle, avec IC bootstrap apparié ; descriptif, sans seuil supplémentaire.
- Portée : un seul jeu, une seule cohorte (20 participants), contraste éveil yeux fermés vs sédation au propofol. H-0007 demande deux jeux ou deux cohortes pour une réfutation ; ce test ne peut donc pas réfuter H-0007 à lui seul, il peut seulement être compatible ou non avec ses seuils sur cette cohorte.

### 6.10 Commande prévue

```sh
cd experiments/EXP-0009-signatures-ordre-eeg
/workspace/guacamole-venv/bin/python src/fetch_ds005620.py --out <dossier données hors dépôt>
/workspace/guacamole-venv/bin/python src/run_exp0009.py --data-dir <dossier données hors dépôt>
```
