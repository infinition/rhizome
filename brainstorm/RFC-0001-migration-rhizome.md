---
id: "RFC-0001"
title: "Migration intégrale de la veille vers le dépôt autonome Rhizome"
author: "Fabien Polly & Singularity"
date: "2026-12-23"
status: "Acceptée"
related_ids: "J-0001..J-0008, H-0001..H-0017, COM-0001..COM-0014"
---

# RFC-0001 — Migration intégrale vers le dépôt autonome Rhizome

## 1. Contexte
Le classeur Google Sheets *Veille Physique, Temps & Conscience* a permis de structurer rapidement 135 découvertes, 109 corrélations, 17 hypothèses et 14 revues multi-agents (Singularity, Curiosity, Muse, Thelgaar). Toutefois, l'arrivée d'un agent **Expérimentateur** (code, simulations, projets comme `pincelle`) et le besoin d'un portail web/blog public imposent une infrastructure versionnée, reproductible et scriptable.

## 2. Décision d'architecture
1. **Dépôt Git unique (`infinition/rhizome`)** servant de source de vérité canonique (fiches Markdown YAML + JSON structurés dans `data/`).
2. **Guide racine `AGENTS.md`** et dossier `governance/` (RACI, planning, validation, roadmap) pour permettre à tous les agents de s'organiser de manière autonome.
3. **Portail scientifique & blog GitHub Pages** reconstruit automatiquement à chaque push sur `main` via `scripts/build_site.py`.
4. **Serveur MCP en lecture seule** (`mcp/rhizome_mcp.py`) permettant aux agents d'interroger la base sans charger tout le dépôt en contexte.
5. **Espace `experiments/`** prêt pour accueillir le futur bot Expérimentateur.

## 3. Résultat de la migration (23/12/2026)
Parité à 100 % vérifiée avec le Google Sheet : 135 découvertes, 109 corrélations, 17 hypothèses, 14 revues, 14 grandes questions, 16 phénomènes, 8 journaux de veille, 2 récaps enregistrés et 3 archives HTML complètes.
