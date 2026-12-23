# Roadmap des Expérimentations

Cette feuille de route recense les premières expériences numériques et projets R&D prioritaires à lancer par le bot **Expérimentateur**, directement dérivés des hypothèses `H-0001` à `H-0019` et des travaux personnels de Fabien.

## File prioritaire (Lot 1 — Simulations CPU/MPS et pilotes R&D)

| ID cible | Hypothèse(s) | Objet de l'expérience | Critère de décision | Statut |
| :--- | :--- | :--- | :--- | :--- |
| **EXP-0001** | `H-0002` vs `H-0007` | **Irréversibilité temporelle vs hétérogénéité (confondant de Mosam)** : simuler des réseaux neuronaux synthétiques (homogènes vs hétérogènes, proches vs loin de la criticité) et mesurer la production d'entropie / asymétrie temporelle. | Déterminer quelle fraction du signal d'irréversibilité disparaît une fois l'hétérogénéité contrôlée. | Planifiée |
| **EXP-0002** | `H-0005` & `H-0009` | **Magie non-stabilisatrice et géométrie holographique** : sur des petits codes quantiques jouets (6–12 qubits), comparer l'intrication seule, la magie liée non distillable et la magie activable sur les observables de bord. | Mesurer si la magie liée modifie effectivement la réponse gravitationnelle effective ou reste « muette ». | Planifiée |
| **EXP-0003** | `H-0003` | **Post-sélection & signe inversé (temps négatif / gravité répulsive effective)** : simulateur pédagogique vérifiant numériquement que la moyenne inconditionnelle rétablit toujours le signe ordinaire et quantifiant le rapport signal/bruit de post-sélection. | Validation numérique des bornes de post-sélection et visualisation pour le blog. | Planifiée |
| **[EXP-0004](https://github.com/infinition/rhizome/blob/main/experiments/EXP-0004-fluidhorizon/README.md)** | `H-0017`, `H-0015`, `H-0010`, `H-0019` | **FluidHorizon (pilote SO-101, MuJoCo + PyTorch MPS)** : ablation réaction-diffusion (`Fluid/BeliefField`) vs sans Laplacien vs Transformer, changement latent normalisé (64/64), réflexe calibré + repli, test croisé `s101_sim` et signatures d'ordre non commutatif. | Aucune supériorité du Laplacien établie sur le pilote ; tester ensuite représentation duale (état structuré + changement) et mémoire d'épisode sous corruption appariée. | En cours |
| **EXP-0005** | `H-0012` | **Densité de rétroactions et temps subjectif modélisé** : protocole de simulation d'agents prédictifs comparant durée horloge et nombre d'événements de mise à jour interne sous différents régimes de surprise. | Vérifier la monotonicité et identifier les régimes où la métrique sature. | Planifiée |
| **[EXP-0006](https://github.com/infinition/rhizome/blob/main/experiments/EXP-0006-pincelle/README.md)** | `H-0010`, `H-0015`, `H-0018` | **Pincelle (SO-101, MuJoCo)** : sélection exhaustive d'un circuit réflexe minimal (7 connexions, 96/96 saisie dès la naissance), plasticité résiduelle au poignet (5 essais → 96/96), composition figée (+3 connexions → 96/96 dépôt, 80/96 caméra) et généralisation multi-objets (106/120). | Valider la robustesse sans perception/IK fournis, comparer à des baselines préentraînées à budget égal et préparer le transfert sur matériel réel. | En cours |

## Lot 2 — Projets logiciels & extensions (avec accord de Fabien)

| Chantier | Hypothèse(s) | Description | Prérequis |
| :--- | :--- | :--- | :--- |
| **Couplage `pincelle` ↔ `FluidHorizon`** | `H-0010`, `H-0018`, `H-0019` | Articuler les réflexes précâblés et la composition figée (`EXP-0006`) avec la sélection visuelle par changement latent et signatures d'ordre (`EXP-0004`), puis évaluer le transfert sur SO-101 matériel réel. | Accès banc SO-101 réel et protocole de comparaison à budget égal. |
| **Architectures `LSE / UNIA`** | `H-0011`, `H-0016` | Banc de test d'une mémoire à deux vitesses (traces rapides + consolidation lente) couplée à une boucle récursive de curiosité/homéostasie. | Spécification des tâches de benchmark avec Fabien. |
| **Tests `H-0008` (J-space LLM)** | `H-0008` | Mesure de persistance vs diffusion d'information dans un petit modèle Transformer local (comparaison architecture feedforward vs récurrente). | Exécution GPU (RTX 4070 Ti locale si modèle > 1B). |
