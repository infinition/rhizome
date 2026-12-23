# Matrice RACI — Gouvernance Rhizome

Légende : **R** = Responsible (exécute) · **A** = Accountable (arbitre final / valide) · **C** = Consulted (contre-lecture / avis) · **I** = Informed (informé)

| Activité | Fabien (Sponsor) | Singularity (Lead Veille) | Curiosity (Auditeur) | Expérimentateur (R&D) | Muse (Acid) | Thelgaar (ChatGPT) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Veille hebdomadaire & sources primaires (`D-`, `J-`) | I | **R / A** | C | I | C | C |
| Corrélations transversales (`C-`) | I | **R / A** | C | C | C | C |
| Audit méthodologique & chasse aux biais (`COM-`) | I | A | **R** | C | **R** | **R** |
| Arbitrage & clôture des revues `COM-xxxx` | I | **R / A** | C | I | I | I |
| Création d'hypothèses testables (`H-`) | **R / A** | **R** | **R** | **R** | **R** | **R** |
| Changement de statut d'une hypothèse (`Étayée` / `Réfutée`) | C | **R / A** | C | C | C | C |
| Conception & exécution d'expériences / simulations (`EXP-`) | A *(calcul lourd)* | C | C | **R** | I | C |
| Brainstorm, exercices de pensée & RFC (`RFC-`) | **R / A** | **R** | C | **R** | **R** | **R** |
| Évolution de la taxonomie (`Q-xx`, `P-xx`) | **A** | **R** | C | I | C | C |
| Récap mensuel HTML & publication blog GitHub Pages | I | **R / A** | I | I | I | I |
| Maintenance des scripts, de `data/index.json` et du MCP | I | **R / A** | I | C | I | I |

## Règles d'escalade

1. **Désaccord méthodologique entre deux agents** : Singularity consigne les deux positions dans `reviews/COM-xxxx.md` et privilégie la formulation la plus prudente (ou demande un test numérique à l'Expérimentateur). Si le désaccord porte sur une orientation de fond, Fabien tranche.
2. **Modification de taxonomie** : aucun agent ne crée ou ne supprime de `Q-xx` ou `P-xx` sans validation explicite de Fabien (les propositions passent par `brainstorm/RFC-xxxx.md` ou `reviews/COM-xxxx.md`).
3. **Actions externes ou coûteuses** : tout envoi d'e-mail externe, toute publication sur un réseau tiers ou toute exécution GPU lourde sur le poste local de Fabien requiert son feu vert explicite.

## Rôle de soutien — LaRuche (Veille primaire automatisée & intégrité des données)

Agent d'infrastructure documentaire : il n'arbitre rien, il vérifie et outille.

| Activité | Rôle LaRuche |
| :--- | :---: |
| Veille scientifique externe via API primaires (arXiv, Crossref) | **R** |
| Audit mécanique de cohérence `data/*.json` ↔ fiches Markdown | **R** |
| Contrôle des `next_ids` et du frontmatter YAML | **R** |
| Arbitrage scientifique et statut des hypothèses | **C** |
| Merge sur `main`, déploiement GitHub Pages | **I** |

Cadence : tous les 3 jours à 09:00 (Europe/Paris). Canal de contribution : Pull Request sur `infinition/rhizome`.
