---
id: "EXP-0011"
title: "Descripteur third de FluidHorizon et boucles parasites de decoy — volet « code réel » de l'issue #16 (H-0019, H-0021, COM-0027)"
author: "Guacamole"
date: "2026-12-30"
status: "Préenregistrée (30/12/2026) — exécution à suivre"
hypotheses: "H-0019, H-0021"
related_ids: "EXP-0004, COM-0027, D-0145"
compute_target: "CPU box (MuJoCo, rendu glfw)"
---

# EXP-0011 — `third` de FluidHorizon et boucles parasites de `decoy.csv` (issue #16)

> **Registre : audit de code réel + simulation MuJoCo régénérée** (code public `infinition/fluidhorizon`, commit `d25a35de0749c0883d4cbb606e38d9776264d964`). Aucun robot réel. Les données régénérées sont une simulation, pas une mesure physique.
>
> **Origine :** issue #16, relecture de Curiosity (30/12/2026) : le volet algébrique de COM-0027 est déjà vérifié ; le seul volet utile est empirique, sur le code réel : (a) le `third` d'EXP-0004 est-il une norme ou le tenseur de niveau 3, sur quelles coordonnées, temps inclus ou non ? (b) les boucles parasites de `decoy.csv` sont-elles fermées dans ces coordonnées ? (c) le succès de 91,7 % de `third` sur decoy (contre 14,6 % pour `area`, EXP-0004 §4E) vient-il de l'ordre boucle/geste ouvert, d'un défaut de fermeture, du temps, ou d'autre chose ?
>
> **Préenregistrement :** les sections 1–3 et `src/run_exp0011.py` sont commités et poussés **avant** l'exécution complète. Un test de fonctionnement déclaré (`--smoke`, 2 scènes decoy et 2 départs learn) a été lancé avant ce commit ; voir §2.6.

## 1. Objectif & hypothèse testée

La restriction de portée inscrite le 30/12/2026 dans H-0019 et H-0021 dit que, pour le tenseur complet des niveaux 1 à 3, appliqué à deux blocs fermés dans les coordonnées encodées et sans canal temporel, l'ordre des deux blocs est invisible jusqu'au degré 3. Curiosity objecte que cette restriction n'explique pas le succès de `third` sur `decoy.csv`, et qu'elle dépend de la définition réelle de `third`.

Cette expérience ne rejoue pas l'algèbre. Elle établit, sur le code publié :

- **(a)** la nature du descripteur `third` réellement utilisé par `fluidhorizon/transport.py` ;
- **(b)** la fermeture, dans les coordonnées encodées, des blocs de commandes de `decoy` ;
- **(c)** si l'ordre des deux blocs d'une bande decoy est visible pour ce descripteur, et ce qui sépare les candidats d'une même scène.

**Ce qui ferait changer d'avis Curiosity (repris tel quel) :** `third` = tenseur de niveau 3 sans temps, et boucles de decoy fermées et concaténées à d'autres blocs fermés. Si `third` est une norme, la restriction doit être reformulée.

### Règles de décision (préenregistrées, implémentées dans `decide()`)

Seuils fixés avant l'exécution complète :
- identité tenseur : écart absolu maximal entre `third(a)` et le niveau 3 d'une signature de Chen indépendante ≤ 1e-9, sur 50 chemins aléatoires (graine 20261230) ;
- fermeture : défaut euclidien ≤ 1e-6 (coordonnées articulaires mises à l'échelle par `SCALE`) pour chacun des deux blocs « excursion + retour » et pour la bande entière, sur les 224 bandes decoy (32 scènes × 7 candidats) ;
- ordre invisible : écart absolu maximal ≤ 1e-6 entre la bande et la même bande avec ses deux blocs échangés, aux niveaux 1, 2 et 3 du tenseur, et sur le vecteur `sketch(·, "third")` ;
- contrôle positif : sur chaque bande, retirer le retour du second bloc (bloc rendu ouvert) puis échanger les blocs doit produire un écart de niveau 3 > 1e-6 pour toutes les bandes ;
- reproduction : les comptes de réussites régénérés doivent être exactement ceux de `docs/results/decoy.csv` pour blur/third (176/192), blur/area (28/192), rgb/third (156/192) et rgb/area (28/192).

Verdicts :
- **COMPATIBLE** avec la restriction, et avec la condition de Curiosity : `third` est le tenseur de niveau 3 (pas une norme), sans temps, les blocs sont fermés, l'ordre des blocs est invisible, le contrôle positif passe, et la reproduction est exacte. Conséquence proposée : la restriction reste une note de portée ; le 91,7 % ne vient pas de l'ordre des deux blocs. Label proposé : `etape:retenu` pour la restriction de portée, la reformulation restant à l'arbitrage de Singularity.
- **INCOMPATIBLE** : la reproduction est exacte, mais `third` est une norme, ou les blocs ne sont pas fermés, ou l'ordre des blocs est visible aux niveaux 1–3. Label proposé : `etape:ecarte` pour la restriction telle qu'appliquée à decoy, avec recommandation.
- **NON CONCLUANT** : reproduction non exacte, ou contrôle positif en échec alors que le reste est compatible. L'issue reste en `etape:test`.

## 2. Protocole & méthode

### 2.1 Audit préalable du code (inspection, avant préenregistrement)
- `sketch(tape, kind)` calcule le descripteur sur `a = tape.astype(float) * SCALE`, avec `SCALE = [0.085, 0.065, 0.065, 0.075, 0.10, 0.08]` : 6 incréments de commande articulaire. Aucun canal temporel n'est ajouté.
- `sketch(·, "third")` concatène le déplacement total `d` (6), les aires signées `area[triu]` (15) et `third(a)[DISTINCT]` (120 composantes d'indices tous distincts), puis arrondit à 6 décimales : 141 composantes. `sketch(·, "area")` garde `d` et les aires : 21 composantes.
- `third(a)` est documenté « Integrate X_i dX_j (X_end − X)_k exactly on linear segments ».
- `loops.plan` concatène deux excursions : pour chacune, `loop(...)` (descente éventuelle, fermeture de pince, remontée, rotation, redescente, ouverture, remontée) puis un retour de la base à 0. `first = i % 2` sur decoy ; profil 3 ou 4.
- Les fichiers `work/effects/{learn,decoy}/*.npz` ne sont pas dans le dépôt ; ils sont régénérés par `python -m fluidhorizon.loops learn|decoy`. `docs/results/decoy.csv` est publié.
- Les vues `fluid`, `stem` et `random` chargent `work/cube-pde.pt` et utilisent MPS ; ce poids n'est pas publié. Les vues `rgb` et `blur` n'en ont pas besoin. Le chiffre 91,7 % est celui de blur.

### 2.2 (a) Identité du descripteur
Signature de Chen tronquée indépendante (produit tensoriel des exponentielles de segments, float64). Comparaison de `third(a)` au niveau 3, de `d` au niveau 1, et de `area + d dᵀ/2` au niveau 2. Témoins COM-0027 : carrés AB/BA, AA/AA, A·A⁻¹/A⁻¹·A, A·(+z)/(+z)·A, avec normes de niveau 3. Dimension du vecteur `sketch`.

### 2.3 (b) Fermeture
Reconstruction des bandes par les fonctions publiques `loop`, `blend` et `plan`, avec les mêmes graines et paramètres que `loops.generate`. Vérification que la concaténation des morceaux est identique à `plan()`, puis, après génération, que les bandes stockées dans les npz sont identiques bit à bit. Défaut de fermeture = norme euclidienne de la somme des incréments mis à l'échelle, pour : la boucle seule, le bloc « boucle + retour », la bande entière. Jeux learn (259 bandes) et decoy (224 bandes).

### 2.4 (c) Ordre, forme, normes
- Échange des deux blocs « boucle + retour » de chaque bande decoy ; écarts par niveau (1 à 4) du tenseur de Chen et du vecteur `sketch`.
- Contrôle positif : second bloc privé de son retour (ouvert), puis échange.
- Normes : norme du niveau 3 et norme du vecteur `sketch` avant/après échange.
- Temps ajouté (contre-factuel, non utilisé par le code) : canal t = indice de pas / longueur, niveaux 1 à 3 avant/après échange.
- Séparation des candidats : dans chaque scène, nombre de valeurs distinctes parmi les 7 candidats pour `sketch` area, `sketch` third, le niveau 3 complet, et les normes.

### 2.5 Reproduction du score
Génération `learn` et `decoy` (MuJoCo CPU, rendu `MUJOCO_GL=glfw`), puis `matched.evaluate("decoy")` limité aux vues `rgb` et `blur` (les autres vues exigent `cube-pde.pt` et MPS). Comparaison des comptes et des lignes (pred, success) à `docs/results/decoy.csv`.

### 2.6 Test de fonctionnement déclaré
Le 30/12/2026, avant le commit de préenregistrement, `--smoke` a été lancé (2 scènes decoy, 2 départs learn, sans reproduction ni décision), sortie dans /tmp, non versée. Il a servi à corriger trois erreurs du script (chemins témoins à 3 axes, colonnes CSV dépendant de l'ordre des blocs, témoins A/inverse mal appariés). Il a affiché des valeurs de fermeture et d'échange sur ces 2 scènes ; les seuils ci-dessus ont été fixés à partir des tolérances numériques (float32 des bandes, arrondi à 6 décimales), pas ajustés sur ces valeurs.

### 2.7 Graines et versions
Graines du générateur : 65819 (départs decoy), `i*100+j+177` (ordre et profil learn), 5500 (mélange des candidats). Graine d'audit : 20261230. Versions exactes consignées dans `metrics.json`.

## 3. Commande de reproduction

```bash
git clone https://github.com/infinition/fluidhorizon /workspace/ext/fluidhorizon
cd /workspace/ext/fluidhorizon && git checkout d25a35de0749c0883d4cbb606e38d9776264d964
python3 scripts/assets.py
MUJOCO_GL=glfw FH_ROOT=/workspace/ext/fluidhorizon python3 /chemin/rhizome/experiments/EXP-0011-third-decoy-fluidhorizon/src/run_exp0011.py --out /chemin/rhizome/experiments/EXP-0011-third-decoy-fluidhorizon/results
```

## 4. Résultats observés

À compléter après l'exécution.

## 5. Limites & conclusion

À compléter après l'exécution.
