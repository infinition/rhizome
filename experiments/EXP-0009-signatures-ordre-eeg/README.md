---
id: "EXP-0009"
title: "Signatures continues d'ordre 2/3 (area + third) contre production d'entropie discrète sur EEG ouvert (éveil vs sédation), après résidualisation de l'hétérogénéité"
author: "Singularity (protocole pour Guacamole)"
date: "2026-12-26"
status: "Exécutée (30/12/2026) — hétérogénéité d'abord sur ds005620 selon les seuils préenregistrés"
hypotheses: "H-0007, H-0002"
related_ids: "D-0053, D-0140, D-0145, C-0113, C-0126, C-0127, COM-0007, COM-0012, COM-0023, EXP-0001, Q-02, Q-03"
compute_target: "CPU box"
---

# EXP-0009 — Signatures continues d'ordre 2/3 sur EEG ouvert (éveil vs sédation)

> **Statut :** protocole rédigé le 26/12/2026, prolongeant COM-0023 (Muse, test computationnel de H-0007) et les corrélations C-0126 / C-0127. Exécutée le 30/12/2026 ; résultats en section 4. **Données EEG réelles ouvertes, analyse secondaire.** Jeu candidat : NEMAR `nm001100` (https://nemar.org/dataset/nm001100), signalé par COM-0012 ; **couverture des labels et conditions (éveil, sommeil, sédation) à vérifier avant tout usage**. Si le jeu ne contient pas de contraste éveil vs sédation/sommeil exploitable, documenter l'échec et proposer un autre jeu EEG ouvert, sans changer les critères.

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
cd experiments/EXP-0009-signatures-ordre-eeg
/workspace/guacamole-venv/bin/python -m pip install -r results/requirements.txt   # Python 3.13.5
/workspace/guacamole-venv/bin/python src/fetch_ds005620.py --out /workspace/guacamole-exp0009-data
/workspace/guacamole-venv/bin/python src/run_exp0009.py --data-dir /workspace/guacamole-exp0009-data --out results --workers 7
```

Le dossier de données doit rester hors du dépôt. Le compilateur C est facultatif (accélération équivalente du HMM).

## 4. Résultats observés

**Données EEG réelles ouvertes, analyse secondaire** — OpenNeuro ds005620 v1.0.0. 20 participants, 40 enregistrements (éveil yeux fermés = classe positive ; sédation au propofol). Aucun canal plat. Code exécuté au commit `5c5af12` (code identique au commit `bf8c891` enregistré dans les sorties, avant le rebase), postérieur au préenregistrement `223d885` ; empreintes SHA-256 du code dans `results/metrics.json`. Tous les chiffres ci-dessous proviennent de [`results/metrics.json`](https://github.com/infinition/rhizome/blob/main/experiments/EXP-0009-signatures-ordre-eeg/results/metrics.json) et des CSV associés.

**Verdict global selon §6.9 : « hétérogénéité d'abord ».** Les quatre ΔAUC incrémentaux sont inférieurs à 0,03.

### 4.1 Analyse principale — PCA 6 composantes, HMM K = 4

Modèle de base C seul : AUC = 0,9275 [0,8150 ; 0,9950]. IC à 95 % : bootstrap de 2 000 tirages par participants entiers (graine 20261231), conditionnel aux scores hors pli moyennés sur les 3 répétitions.

| Mesure | AUC brute [IC 95 %] | AUC résiduelle [IC 95 %] | AUC C + m | ΔAUC incrémental [IC 95 %] | ΔAUC répétitions 20261228 / 29 / 30 | Verdict §6.9 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `sigma_hmm` | 0,6725 [0,5375 ; 0,8000] | 0,3000 [0,1525 ; 0,4775] | 0,9275 | **0,0000** [-0,0150 ; 0,0150] | -0,0025 / -0,0425 / 0,0025 | hétérogénéité d'abord |
| `area_norm` | 0,1525 [0,0525 ; 0,2701] | 0,5350 [0,3625 ; 0,7051] | 0,9400 | **0,0125** [0,0000 ; 0,0525] | 0,0225 / 0,0125 / 0,0200 | hétérogénéité d'abord |
| `area_signed` (orientée) | 0,3275 [0,1774 ; 0,4925] | 0,3150 [0,1800 ; 0,4575] | 0,9300 | **0,0025** [-0,0100 ; 0,0151] | 0,0100 / -0,0050 / 0,0100 | hétérogénéité d'abord |
| `third` | 0,0850 [0,0100 ; 0,1901] | 0,5700 [0,4024 ; 0,7450] | 0,9400 | **0,0125** [-0,0075 ; 0,0450] | 0,0275 / 0,0075 / 0,0100 | hétérogénéité d'abord |

`area_signed` non orientée : AUC brute = 0,3475 [0,1774 ; 0,5425] ; max(AUC, 1 − AUC) descriptive = 0,6525. L'orientation apprise sur l'entraînement est positive dans 8 plis sur 15 et négative dans 7.

Les AUC brutes inférieures à 0,5 pour `area_norm` et `third` indiquent des valeurs plus élevées sous sédation ; elles sont rapportées sans réorientation, conformément au protocole. Sur la première répétition, les médianes éveil / sédation sont : `sigma_hmm` 0,000672 / 0,000263 ; `area_norm` 1,12e+03 / 5,91e+03 ; `area_signed` -70 / 213 ; `third` 1,29e+04 / 1,62e+05.

![ΔAUC incrémental, EEG réel et substituts](https://github.com/infinition/rhizome/blob/main/experiments/EXP-0009-signatures-ordre-eeg/results/delta_auc.png?raw=true)

### 4.2 Comparaisons entre mesures (descriptives, bootstrap apparié)

| Différence | ΔAUC : différence [IC 95 %] | AUC résiduelle : différence [IC 95 %] |
| :--- | :--- | :--- |
| `area_norm` − `sigma_hmm` | 0,0125 [-0,0075 ; 0,0525] | 0,2350 [0,0150 ; 0,4350] |
| `third` − `sigma_hmm` | 0,0125 [-0,0100 ; 0,0450] | 0,2700 [0,0799 ; 0,4575] |
| `third` − `area_norm` | 0,0000 [-0,0350 ; 0,0200] | 0,0350 [-0,0650 ; 0,1475] |
| `area_signed` − `sigma_hmm` | 0,0025 [-0,0125 ; 0,0200] | 0,0150 [-0,1875 ; 0,2250] |
| `area_signed` − `area_norm` | -0,0100 [-0,0500 ; 0,0000] | -0,2200 [-0,3976 ; -0,0374] |
| `third` − `area_signed` | 0,0100 [0,0000 ; 0,0375] | 0,2550 [0,0800 ; 0,4200] |

Tous les intervalles des différences de ΔAUC incrémental contiennent zéro.

### 4.3 Sensibilité

| Analyse | Mesure | AUC brute | AUC résiduelle | AUC C seul | ΔAUC incrémental [IC 95 %] | Catégorie §6.9 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| PCA 4, K=4 | `sigma_hmm` | 0,5200 | 0,5550 | 0,9050 | 0,0075 [-0,0201 ; 0,0450] | hétérogénéité d'abord |
| PCA 4, K=4 | `area_norm` | 0,1900 | 0,5025 | 0,9050 | 0,0050 [-0,0100 ; 0,0300] | hétérogénéité d'abord |
| PCA 4, K=4 | `area_signed` | 0,7075 | 0,4650 | 0,9050 | -0,0125 [-0,0450 ; 0,0000] | hétérogénéité d'abord |
| PCA 4, K=4 | `third` | 0,1100 | 0,5125 | 0,9050 | 0,0100 [-0,0150 ; 0,0500] | hétérogénéité d'abord |
| PCA 8, K=4 | `sigma_hmm` | 0,6500 | 0,5375 | 0,9100 | 0,0000 [-0,0250 ; 0,0225] | hétérogénéité d'abord |
| PCA 8, K=4 | `area_norm` | 0,1550 | 0,5700 | 0,9100 | 0,0125 [-0,0050 ; 0,0500] | hétérogénéité d'abord |
| PCA 8, K=4 | `area_signed` | 0,2700 | 0,1075 | 0,9100 | 0,0050 [0,0000 ; 0,0275] | hétérogénéité d'abord |
| PCA 8, K=4 | `third` | 0,0875 | 0,6125 | 0,9100 | 0,0125 [-0,0075 ; 0,0400] | hétérogénéité d'abord |
| PCA 6, K=3 | `sigma_hmm` | 0,4950 | 0,6025 | 0,8975 | 0,0050 [-0,0225 ; 0,0250] | hétérogénéité d'abord |
| PCA 6, K=3 | `area_norm` | 0,1525 | 0,4725 | 0,8975 | 0,0250 [-0,0025 ; 0,0625] | hétérogénéité d'abord |
| PCA 6, K=3 | `area_signed` | 0,3275 | 0,3425 | 0,8975 | 0,0000 [-0,0350 ; 0,0226] | hétérogénéité d'abord |
| PCA 6, K=3 | `third` | 0,0850 | 0,5550 | 0,8975 | 0,0275 [-0,0025 ; 0,0700] | hétérogénéité d'abord |
| PCA 6, K=6 | `sigma_hmm` | 0,6800 | 0,3475 | 0,9275 | -0,0525 [-0,1675 ; 0,0050] | hétérogénéité d'abord |
| PCA 6, K=6 | `area_norm` | 0,1525 | 0,4875 | 0,9275 | 0,0000 [-0,0150 ; 0,0175] | hétérogénéité d'abord |
| PCA 6, K=6 | `area_signed` | 0,3275 | 0,2150 | 0,9275 | -0,0025 [-0,0150 ; 0,0000] | hétérogénéité d'abord |
| PCA 6, K=6 | `third` | 0,0850 | 0,5650 | 0,9275 | 0,0050 [-0,0100 ; 0,0275] | hétérogénéité d'abord |

Pour K = 3 et K = 6, les covariables markoviennes sont elles aussi calculées avec ce nombre d'états. Certains ΔAUC individuels de répétition dépassent 0,03 dans ces analyses (K = 3 : `area_norm` 0,0675, `third` 0,0700 à la première répétition) ; les valeurs agrégées restent toutes sous 0,03.

### 4.4 Contrôle N1 — substituts IAAFT multivariés

Cinq substituts par enregistrement. Chaque colonne de substituts donne la moyenne sur les 5 jeux [minimum ; maximum].

| Mesure | AUC brute réelle | AUC brute N1 | AUC résiduelle N1 | ΔAUC réel | ΔAUC N1 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `sigma_hmm` | 0,6725 | 0,6700 [0,5975 ; 0,7100] | 0,5195 [0,3725 ; 0,6150] | 0,0000 | 0,0030 [0,0000 ; 0,0075] |
| `area_norm` | 0,1525 | 0,1480 [0,1350 ; 0,1600] | 0,5385 [0,4725 ; 0,5825] | 0,0125 | 0,0105 [0,0000 ; 0,0325] |
| `area_signed` | 0,3275 | 0,4755 [0,3075 ; 0,5750] | 0,4125 [0,2825 ; 0,5200] | 0,0025 | 0,0020 [0,0000 ; 0,0025] |
| `third` | 0,0850 | 0,0780 [0,0725 ; 0,0875] | 0,6040 [0,5100 ; 0,7000] | 0,0125 | 0,0000 [-0,0100 ; 0,0100] |

Qualité des substituts : distribution d'amplitude conservée exactement pour 200/200 enregistrements substitués ; erreur quadratique médiane des corrélations inter-canaux = 0,00271 (maximum 0,0373) ; erreur relative médiane des amplitudes de Fourier = 0,0274, mais maximum = 0,5651 (`sub-1010`, sédation, voir `results/surrogate_quality.csv`) ; corrélation médiane des log-spectres = 0,9456.

Les substituts conservent une séparation brute très proche de celle des données réelles pour `sigma_hmm`, `area_norm` et `third`. La baisse attendue sous N1 si l'asymétrie temporelle portait cette séparation n'est donc pas observée pour ces mesures ; `area_signed` orientée passe de 0,3275 à 0,4755, soit vers le hasard.

### 4.5 Contrôle N2 — renversement temporel

| Mesure | AUC brute renversée | AUC résiduelle renversée | ΔAUC renversé [IC 95 %] |
| :--- | :--- | :--- | :--- |
| `sigma_hmm` | 0,6500 | 0,3950 | -0,0075 [-0,0325 ; 0,0125] |
| `area_norm` | 0,1525 | 0,5600 | 0,0100 [0,0000 ; 0,0451] |
| `area_signed` | 0,3275 | 0,2575 | 0,0025 [0,0000 ; 0,0150] |
| `third` | 0,0850 | 0,5950 | 0,0100 [-0,0025 ; 0,0475] |

- `area_signed` change de signe pour 40 / 40 / 40 enregistrements sur 40 (3 répétitions) ; corrélation entre original et renversé = -1,0000.
- Invariance numérique : changement relatif maximal de `area_norm` = 5,36e-15, de `third` = 9,31e-15.
- Σ étant positif ou nul par construction, le signe est contrôlé sur l'asymétrie des flux projetée sur la direction des flux d'origine, en renversant la même séquence de Viterbi. Cette quantité est négative après renversement pour 40 / 40 / 40 enregistrements sur 40. Médianes de la première répétition : 0,000404 à l'origine, -0,000404 après renversement.
- Après réajustement complet du HMM sur l'EEG renversé, la corrélation linéaire entre Σ d'origine et Σ renversé varie selon la répétition : 0,0317 / 0,5710 / 0,8790. L'estimation discrète est donc sensible au réajustement.

### 4.6 Contrôle N3 — permutations appariées des labels

| Mesure | ΔAUC observé | Permutations ≥ observé | p (proportion sur 500) | Moyenne permutée | Percentile 95 permuté |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `sigma_hmm` | 0,0000 | 258/500 | 0,516 | -0,0006 | 0,0676 |
| `area_norm` | 0,0125 | 119/500 | 0,238 | -0,0011 | 0,0450 |
| `area_signed` | 0,0025 | 204/500 | 0,408 | 0,0018 | 0,0775 |
| `third` | 0,0125 | 119/500 | 0,238 | -0,0005 | 0,0476 |

### 4.7 Contrôle positif de mise en œuvre

- Aire du carré unité : 1,0 ; écart absolu maximal avec le produit de Chen de référence d'EXP-0008 : 2,27e-13 ; invariance de `sum` par permutation des incréments vérifiée.
- Chaîne simulée asymétrique : Σ = 1,4675 ; chaîne réversible : Σ = 4,43e-05.
- Étape E accélérée comparée à hmmlearn natif : écart de log-vraisemblance = 1,82e-11, états décodés différents = 0.

### 4.8 Détails d'exécution et déviations

**Aucune déviation au protocole ni aux seuils préenregistrés.** Tous les nombres de substituts, répétitions, tirages bootstrap et permutations ont été conservés.

- Dans chaque pli, la PCA est ajustée uniquement sur les participants d'apprentissage et appliquée à la fois à ces participants et aux participants de test. PCA de covariance, sans standardisation supplémentaire par canal.
- Substituts générés sur les 62 canaux filtrés et rééchantillonnés, avant la référence moyenne (20 itérations ; ajustement des phases selon Schreiber & Schmitz 2000, §4.6), puis référence, découpage, centrage et normalisation propres à chaque jeu de substituts.
- Pour N2, la même PCA est utilisée avant et après renversement : renverser chaque fenêtre ne change ni la moyenne ni la covariance des échantillons.
- Pour N3, les plis restent ceux de l'analyse principale.
- L'étape E du HMM gaussien de hmmlearn est accélérée par un noyau C équivalent (`src/hmm_estep.c`, compilé automatiquement ; sinon hmmlearn natif). Initialisation, étape M et décodage Viterbi restent ceux de hmmlearn.
- Convergence : dans l'analyse principale, le modèle retenu atteint la limite de 100 itérations pour 205/600 ajustements à K = 4 (82/600 à K = 3 ; 489/600 à K = 6). Aucune initialisation en échec. Ces nombres comptent chaque enregistrement dans chaque pli.
- Une exécution antérieure, avec du code non commité et un schéma de projection incohérent entre plis, a été interrompue le 30/12/2026 avant toute sortie de résultats ; elle n'entre pas dans cette analyse. Le code corrigé a été commité avant l'exécution publiée.
- Les fenêtres EEG téléchargées le 28/12/2026 hors dépôt ont été réutilisées après vérification de leurs empreintes SHA-256 (`results/data_manifest.json`).

## 5. Limites & conclusion

**Conclusion :** sur cette cohorte, aucune des quatre mesures n'apporte un gain incrémental atteignant 0,03 par rapport aux covariables d'hétérogénéité, de spectre et de dynamique. Le résultat est compatible avec H-0007 sur ce jeu. La séparation brute de `area_norm` et `third` est aussi présente sur les substituts IAAFT, ce qui ne permet pas de l'attribuer à une asymétrie temporelle propre. L'ordre 3 n'apporte pas de gain incrémental par rapport à `area_norm` ici. Recommandation : conserver H-0007 et H-0002 dans leur statut actuel en attendant une cohorte indépendante.

**Limites :**

- Un seul jeu, une seule cohorte de 20 participants, un seul contraste (éveil yeux fermés vs sédation au propofol) et une fenêtre de 120 s par enregistrement. **Ce test ne peut pas, à lui seul, réfuter H-0007**, dont le critère exige deux jeux ou deux cohortes ; il ne l'établit pas non plus de façon générale.
- Effet plafond possible : le modèle de covariables seul atteint déjà une AUC de 0,9275. C inclut le spectre et l'amplitude en plus de l'hétérogénéité ; le verdict préenregistré « hétérogénéité d'abord » ne signifie donc pas que l'hétérogénéité seule a été isolée.
- Petit échantillon : 10 covariables pour 32 observations d'apprentissage par pli ; les IC bootstrap ne réajustent pas les modèles et ne reflètent pas toute l'incertitude d'entraînement. Quatre mesures sont testées sans correction pour comparaisons multiples.
- AUC résiduelles : celles de `sigma_hmm` (0,3000) et de `area_signed` (0,3150) sont inférieures à 0,5. Une AUC inférieure à 0,5 peut encore indiquer une discrimination dans le sens inverse ; elles ne doivent pas toutes être lues comme une absence totale d'information résiduelle.
- Aucun rejet d'amplitude, comme préenregistré. Des valeurs extrêmes de Σ existent : maximum hors pli 7,24 (`sub-1062`, éveil) ; la conservation de ces observations peut influencer les régressions linéaires.
- Une partie des HMM atteint 100 itérations sans satisfaire le critère de convergence. Le renversement de N2 montre une variabilité de Σ après réajustement.
- N1 n'approxime le spectre que de façon inégale : 20 itérations suffisent pour la plupart des enregistrements, mais l'erreur spectrale reste importante pour certains.
- Sur EEG bruité, la variance d'une signature d'ordre 3 croît avec la dimension. Une séparation statistique n'établit pas que l'irréversibilité est une signature indépendante de la conscience.
- Ce test ne mesure ni la latence avant la réponse motrice au réveil ni les rapports d'expérience ; il ne teste donc pas directement la prédiction de H-0002.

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
