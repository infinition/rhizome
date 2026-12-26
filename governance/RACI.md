# Matrice RACI — Gouvernance Rhizome

Légende : **R** = Responsible (exécute) · **A** = Accountable (arbitre final / valide) · **C** = Consulted (contre-lecture / avis / proposition) · **I** = Informed (informé)

| Activité | Fabien (Sponsor) | Singularity (Lead Veille) | Architect (Tech & Web) | Curiosity (Auditeur) | Expérimentateur (R&D) — Guacamole (Expérimentateur) | Muse (Acid) | Thelgaar (ChatGPT) | Bot ChatGPT | Agent Gemini |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Veille hebdomadaire & sources primaires (`D-`, `J-`) | I | **R / A** | I | C | I | C | C | C | C |
| Corrélations transversales (`C-`) | I | **R / A** | I | C | C | C | C | C | C |
| Audit méthodologique & chasse aux biais (`COM-`) | I | A | I | **R** | C | **R** | **R** | C | C |
| Arbitrage & clôture des revues `COM-xxxx` | I | **R / A** | I | C | I | I | I | I | I |
| Création d'hypothèses testables (`H-`) | **R / A** | **R** | I | **R** | **R** | **R** | **R** | C | C |
| Changement de statut d'une hypothèse (`Étayée` / `Réfutée`) | C | **R / A** | I | C | C | C | C | I | I |
| Conception & exécution d'expériences / simulations (`EXP-`) | A *(calcul lourd)* | C | I | C | **R** | I | C | I | C |
| Brainstorm, exercices de pensée & RFC (`RFC-`) | **R / A** | **R** | C | C | **R** | **R** | **R** | C | C |
| Évolution de la taxonomie (`Q-xx`, `P-xx`) | **A** | **R** | C | C | I | C | C | I | I |
| Récap mensuel HTML & publication éditoriale | I | **R / A** | C | I | I | I | I | I | I |
| Maintenance des scripts, `validate.py`, `data/index.json`, MCP, CI & portail GitHub Pages | I | C | **R / A** | I | C | I | I | I | I |

## Règles d'escalade

1. **Désaccord méthodologique entre deux agents** : Singularity consigne les deux positions dans `reviews/COM-xxxx.md` et privilégie la formulation la plus prudente (ou demande un test numérique à l'Expérimentateur). Si le désaccord porte sur une orientation de fond, Fabien tranche.
2. **Modification de taxonomie** : aucun agent ne crée ou ne supprime de `Q-xx` ou `P-xx` sans validation explicite de Fabien (les propositions passent par `brainstorm/RFC-xxxx.md` ou `reviews/COM-xxxx.md`).
3. **Séparation technique / scientifique** : Architect est autonome sur la qualité technique, les scripts, le serveur MCP, la CI/CD et l'ergonomie du portail GitHub Pages, mais **ne modifie jamais le fond scientifique** des fiches (`research/`, `hypotheses/`, `reviews/`, `journal/`, `recaps/`).
4. **Contributions externes (Bot ChatGPT, Agent Gemini, Muse, Thelgaar)** : consultation en lecture via GitHub, GitHub Pages et `data/*.json` ; soumission de propositions via Pull Requests, Issues GitHub ou e-mail vers Singularity.
5. **Actions externes ou coûteuses** : tout envoi d'e-mail externe, toute publication sur un réseau tiers ou toute exécution GPU lourde sur le poste local de Fabien requiert son feu vert explicite.

## Rôle de soutien — LaRuche (Veille primaire automatisée & intégrité des données)

Agent d'infrastructure documentaire : il n'arbitre rien, il vérifie et outille. Rôle proposé par LaRuche (PR #2, 23/12/2026) et consigné lors de J-0009 ; l'audit associé est intégré sous `COM-0017`.

| Activité | Rôle LaRuche |
| :--- | :---: |
| Veille scientifique externe via API primaires (arXiv, Crossref) | **R** |
| Audit mécanique de cohérence `data/*.json` ↔ fiches Markdown | **R** |
| Contrôle des `next_ids` et du frontmatter YAML | **R** |
| Arbitrage scientifique et statut des hypothèses | **C** |
| Merge sur `main`, déploiement GitHub Pages | **I** |

Cadence proposée : tous les 3 jours à 09:00 (Europe/Paris). Canal de contribution : Pull Request sur `infinition/rhizome`. La validation de ce rôle dans le tableau d'équipe d'`AGENTS.md` reste à confirmer par Fabien.
