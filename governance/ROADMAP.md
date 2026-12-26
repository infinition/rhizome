# Roadmap — Évolution de Rhizome

> Cette roadmap reflète la **nouvelle organisation de Rhizome** (décembre 2026) : deux chantiers séparés (**A — Physique, temps, conscience** et **B — Intelligence et machines**, priorité d'expérimentation au chantier B), collecte automatisée sans LLM, circuit d'une idée en 5 portes, gouvernance sobre et site orienté décision.
>
> Documents de référence : [`AGENTS.md`](../AGENTS.md) · [`governance/RACI.md`](RACI.md) · [`governance/PLANNING.md`](PLANNING.md) · [`governance/VALIDATION.md`](VALIDATION.md).

---

## Vue d'ensemble des phases de migration (0 → 5)

| Phase | Intitulé | Statut |
| :--- | :--- | :--- |
| **Phase 0** | Inventaire & verrouillage sécurité (audit dépôt, workflows, droits) | Terminée (26/12/2026) |
| **Phase 1** | Sauvegarde & préparation (isolation des 59 fichiers non commités, règles de branche Étape A) | Terminée (26/12/2026) |
| **Phase 2** | Bascule organisation & routines (gouvernance, CODEOWNERS, formulaires d'Issues, 11 labels, 5 bots alignés, collecte sans LLM) | Terminée (27/12/2026) |
| **Phase 3** | Nettoyage du fonds (marquage `vérifiée`/`non vérifiée`, corrections qualité, retrait des liens Drive, clôture motivée des revues ouvertes, choix de licence) | À lancer |
| **Phase 4** | Refonte du portail GitHub Pages (affichage sélectif, vue chantiers A/B, suivi couverture & portes) | Planifiée |
| **Phase 5** | Rodage opérationnel & bascule compte machine (Étape B : jeton classic `public_repo`, PR sur chemins sensibles via `CODEOWNERS`, mesure qualité mensuelle) | Planifiée |

---

## Détail des phases

### Phase 0 — Inventaire & verrouillage sécurité *(Terminée — 26/12/2026)*
- [x] Audit complet du dépôt, des workflows GitHub Actions, des droits et des routines actives des 5 bots.
- [x] Épinglage des actions GitHub par commit SHA et permissions minimales.

### Phase 1 — Sauvegarde & préparation *(Terminée — 26/12/2026)*
- [x] Sauvegarde des fichiers de travail en cours sans perte d'historique.
- [x] Activation des premières protections de branche sur `main` (Étape A).

### Phase 2 — Organisation, routines & collecte sans LLM *(Terminée — 27/12/2026)*
- [x] Réécriture de `AGENTS.md`, `governance/RACI.md`, `governance/PLANNING.md` et `governance/VALIDATION.md` :
  - Chantiers **A** (Physique, temps, conscience), **B** (Intelligence et machines, prioritaire aux tests) et **Transversal**.
  - Circuit d'une idée en **5 portes** (Collecte → Antériorité → Critique indépendante → Expérimentation / Porte 4 → Synthèse & décision Fabien).
  - Retrait de Thelgaar, ChatGPT, Gemini et LaRuche des rôles actifs (historique conservé).
- [x] Création de `.github/CODEOWNERS` (`/scripts/`, `/.github/`, `/mcp/`, `/AGENTS.md` → `@infinition`).
- [x] Création des 3 formulaires d'Issues (`proposition.yml`, `question-fabien.yml`, `projet-fabien.yml`) et des 11 labels (`etape:*`, `chantier:A`, `chantier:B`, `question`, `projet`).
- [x] Bascule et alignement des routines sur les 5 bots actifs (**Singularity**, **Curiosity**, **Guacamole**, **Architect**, **Neuneu**).
- [x] Initialisation de `data/sources.yml` (28 sources : arXiv, bioRxiv, Crossref, OSF, OpenReview, collaborations CERN/LVK/DESI/Euclid/JWST) et `data/coverage.json`.
- [x] Écriture et test en conditions réelles du script de collecte 100 % sans LLM `scripts/collect.py` (dédoublonnage DOI/arXiv/URL, écriture `data/inbox/YYYY-MM-DD.json`, suivi `pending_failures` dans `data/coverage.json`).

### Phase 3 — Nettoyage du fonds *(Prochaine étape)*
- [ ] Marquage explicite de toutes les fiches : `non vérifiée` par défaut ; `vérifiée` uniquement si la source primaire a été ouverte et les chiffres/résumés comparés (avec date et bot).
- [ ] Corrections techniques du fonds sans altérer la substance scientifique : correction de « J-space d'entité », compteurs du `README.md`, suppression des `#REF!` résiduels.
- [ ] Retrait des liens Google Drive des fiches et du site (après validation de l'inventaire par Fabien).
- [ ] Clôture motivée, une par une (jamais en lot), de chaque revue ouverte.
- [ ] Proposition de licence open-source soumise au choix de Fabien.
- [ ] Rapport final de répartition : nombre de fiches vérifiées, non vérifiées et fausses (zéro suppression).

### Phase 4 — Refonte du site GitHub Pages *(Planifiée)*
- [ ] Affichage sélectif orienté décision : vue claire par chantier (**A** / **B** / **Transversal**), filtres par étape du circuit et statut de vérification.
- [ ] Tableau de bord de couverture alimenté par `data/coverage.json` (sources actives, volumes collectés/lus/retenus, `pending_failures`, `routines_status`).
- [ ] Mise en avant des idées retenues (`etape:retenu`), des expérimentations (Porte 4, résultats négatifs inclus) et des décisions attendues (`etape:attente-fabien`).
- [ ] Graphe interactif des corrélations et flux RSS/Atom automatisé.

### Phase 5 — Rodage & bascule compte machine *(Planifiée)*
- [ ] **Étape B sécurité** : bascule des bots sur un compte machine dédié avec jeton classic `public_repo`, et approbation exigée uniquement sur les chemins sensibles via `.github/CODEOWNERS` (pas sur toutes les PR).
- [ ] Rodage sur 1 mois complet du cycle complet (collecte quotidienne → veille & propositions → antériorité & critique → expérimentation chantier B → synthèse hebdo Neuneu → audit mensuel par sondage Curiosity → bilan mensuel & chasse aux oublis Singularity).
- [ ] Mesure du taux d'erreur sur l'audit par sondage (10 entrées anciennes/mois) et ajustement des seuils de collecte.

---

## Archive — Roadmap initiale (23/12/2026)

> Conservée intégralement pour mémoire cumulative. Ne reflète plus la gouvernance active.

### Phase 1 — Migration intégrale & fondations *(Terminée — 23/12/2026)*
- [x] Création du dépôt autonome `infinition/rhizome`.
- [x] Migration à 100 % des 10 onglets du Google Sheet (135 découvertes, 109 corrélations, 17 hypothèses, 14 revues, 14 grandes questions, 16 phénomènes, 8 journaux, 2 récaps + 3 archives HTML).
- [x] Rédaction de `AGENTS.md` et de la gouvernance (`RACI.md`, `PLANNING.md`, `VALIDATION.md`).
- [x] Générateur d'index (`scripts/build_index.py`), site/blog GitHub Pages (`scripts/build_site.py`) et serveur MCP en lecture seule (`mcp/rhizome_mcp.py`).

### Phase 2 — Boucle multi-agents sur Git *(Archive — remplacée par la Phase 2 ci-dessus)*
- [ ] Bascule des routines hebdo & mensuelle de Singularity sur `infinition/rhizome` (PR/commits directs + déploiement auto).
- [ ] Arbitrage des 9 revues `Nouveau` de Muse (`COM-0006`..`COM-0010`) et Thelgaar (`COM-0011`..`COM-0014`).
- [ ] Intégration de Curiosity, Muse et Thelgaar dans le flux de revues `reviews/COM-xxxx.md`.
- [ ] Ajout d'un script de validation CI (`scripts/validate_repo.py`) exécuté automatiquement sur chaque PR.

### Phase 3 — Bot Expérimentateur & bancs de test *(Archive — intégrée à Guacamole / Chantier B)*
- [ ] Création et activation du bot **Expérimentateur** dédié à `experiments/`.
- [ ] Premières expériences numériques reproductibles (`EXP-0001`, `EXP-0002`, `EXP-0003`).
- [ ] Pipeline d'export automatique `.xlsx` depuis `data/*.json`.

### Phase 4 — Portail scientifique public & graphe interactif *(Archive — reprise en Phase 4 ci-dessus)*
- [ ] Visualisation interactive du graphe `D-xxxx ↔ C-xxxx ↔ H-xxxx ↔ Q-xx`.
- [ ] Flux RSS/Atom généré automatiquement pour les découvertes et billets de blog.
- [ ] Extension du serveur MCP (recherche sémantique hybride, export de dossiers thématiques).
