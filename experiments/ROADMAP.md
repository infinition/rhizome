# Roadmap des Expérimentations

Cette feuille de route recense les premières expériences numériques et projets R&D prioritaires à lancer par le bot **Expérimentateur**, directement dérivés des hypothèses `H-0001` à `H-0017` et des travaux personnels de Fabien.

## File prioritaire (Lot 1 — Simulations CPU autonomes)

| ID cible | Hypothèse(s) | Objet de l'expérience | Critère de décision | Statut |
| :--- | :--- | :--- | :--- | :--- |
| **EXP-0001** | `H-0002` vs `H-0007` | **Irréversibilité temporelle vs hétérogénéité (confondant de Mosam)** : simuler des réseaux neuronaux synthétiques (homogènes vs hétérogènes, proches vs loin de la criticité) et mesurer la production d'entropie / asymétrie temporelle. | Déterminer quelle fraction du signal d'irréversibilité disparaît une fois l'hétérogénéité contrôlée. | Planifiée |
| **EXP-0002** | `H-0005` & `H-0009` | **Magie non-stabilisatrice et géométrie holographique** : sur des petits codes quantiques jouets (6–12 qubits), comparer l'intrication seule, la magie liée non distillable et la magie activable sur les observables de bord. | Mesurer si la magie liée modifie effectivement la réponse gravitationnelle effective ou reste « muette ». | Planifiée |
| **EXP-0003** | `H-0003` | **Post-sélection & signe inversé (temps négatif / gravité répulsive effective)** : simulateur pédagogique vérifiant numériquement que la moyenne inconditionnelle rétablit toujours le signe ordinaire et quantifiant le rapport signal/bruit de post-sélection. | Validation numérique des bornes de post-sélection et visualisation pour le blog. | Planifiée |
| **EXP-0004** | `H-0015` & `H-0017` | **Génome développemental par réaction-diffusion (`Fluid/BeliefField`)** : explorer `du/dt = D∇²u + R(u)` sur grilles 2D avec perturbations et mesurer la robustesse des attracteurs morphogénétiques face au bruit. | Cartographier les bassins d'attraction et tester l'émergence de structures auto-réparatrices. | Planifiée |
| **EXP-0005** | `H-0012` | **Densité de rétroactions et temps subjectif modélisé** : protocole de simulation d'agents prédictifs comparant durée horloge et nombre d'événements de mise à jour interne sous différents régimes de surprise. | Vérifier la monotonicité et identifier les régimes où la métrique sature. | Planifiée |

## Lot 2 — Projets logiciels & intégrations locales (avec accord de Fabien)

| Chantier | Hypothèse(s) | Description | Prérequis |
| :--- | :--- | :--- | :--- |
| **Projet `pincelle`** | `H-0010`, `H-0015`, `H-0017` | Reprise, audit du code existant dans le dossier `coding` de Fabien, formulation d'extensions inspirées des découvertes de la veille (morphogenèse, invariants précâblés, dynamique locale) et journalisation des itérations dans `experiments/`. | Synchronisation du repo ou accès lecture sur le poste local de Fabien. |
| **Architectures `LSE / UNIA`** | `H-0011`, `H-0016` | Banc de test d'une mémoire à deux vitesses (traces rapides + consolidation lente) couplée à une boucle récursive de curiosité/homéostasie. | Spécification des tâches de benchmark avec Fabien. |
| **Tests `H-0008` (J-space LLM)** | `H-0008` | Mesure de persistance vs diffusion d'information dans un petit modèle Transformer local (comparaison architecture feedforward vs récurrente). | Exécution GPU (RTX 4070 Ti locale si modèle > 1B). |
