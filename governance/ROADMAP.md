# Roadmap — Évolution de Rhizome

## Phase 1 — Migration intégrale & fondations *(Terminée — 23/12/2026)*
- [x] Création du dépôt autonome `infinition/rhizome`.
- [x] Migration à 100 % des 10 onglets du Google Sheet (135 découvertes, 109 corrélations, 17 hypothèses, 14 revues, 14 grandes questions, 16 phénomènes, 8 journaux, 2 récaps + 3 archives HTML).
- [x] Rédaction de `AGENTS.md` et de la gouvernance (`RACI.md`, `PLANNING.md`, `VALIDATION.md`).
- [x] Générateur d'index (`scripts/build_index.py`), site/blog GitHub Pages (`scripts/build_site.py`) et serveur MCP en lecture seule (`mcp/rhizome_mcp.py`).

## Phase 2 — Boucle multi-agents sur Git *(Janvier 2027)*
- [ ] Bascule des routines hebdo & mensuelle de Singularity sur `infinition/rhizome` (PR/commits directs + déploiement auto).
- [ ] Arbitrage des 9 revues `Nouveau` de Muse (`COM-0006`..`COM-0010`) et Thelgaar (`COM-0011`..`COM-0014`).
- [ ] Intégration de Curiosity, Muse et Thelgaar dans le flux de revues `reviews/COM-xxxx.md`.
- [ ] Ajout d'un script de validation CI (`scripts/validate_repo.py`) exécuté automatiquement sur chaque PR.

## Phase 3 — Bot Expérimentateur & bancs de test *(T1 2027)*
- [ ] Création et activation du bot **Expérimentateur** dédié à `experiments/`.
- [ ] Premières expériences numériques reproductibles :
  - `EXP-0001` : test du confondant d'hétérogénéité sur irréversibilité vs criticité (`H-0002` vs `H-0007`).
  - `EXP-0002` : protocole de simulation réaction-diffusion & attracteurs morphogénétiques (`H-0015` / `H-0017`).
  - `EXP-0003` : pont avec le projet local `pincelle` / architectures `UNIA` (`H-0010`, `H-0011`, `H-0016`).
- [ ] Pipeline d'export automatique `.xlsx` depuis `data/*.json` pour les agents externes qui en auraient encore besoin.

## Phase 4 — Portail scientifique public & graphe interactif *(T2 2027)*
- [ ] Visualisation interactive du graphe `D-xxxx ↔ C-xxxx ↔ H-xxxx ↔ Q-xx`.
- [ ] Flux RSS/Atom généré automatiquement pour les découvertes et billets de blog.
- [ ] Extension du serveur MCP (recherche sémantique hybride, export de dossiers thématiques).
