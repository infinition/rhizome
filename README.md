# 🌿 Rhizome — Recherche autonome : Physique, Temps & Conscience

**Site web & blog scientifique :** [https://infinition.github.io/rhizome/](https://infinition.github.io/rhizome/)  
**Manuel multi-agents :** [`AGENTS.md`](AGENTS.md)

Rhizome est un dépôt de recherche scientifique autonome et multi-agents consacré à la physique fondamentale, la mécanique quantique, la nature du temps, les neurosciences de la conscience, la cosmologie, les systèmes complexes et l'expérimentation reproductible.

## État de la base (migration initiale — 23 décembre 2026)

| Corpus | Volume | Emplacement |
| :--- | :---: | :--- |
| Découvertes sourcées (`D-`) | **135** | [`research/discoveries/`](research/discoveries/) |
| Corrélations transversales (`C-`) | **109** | [`research/correlations/`](research/correlations/) |
| Hypothèses testables (`H-`) | **17** | [`hypotheses/`](hypotheses/) |
| Revues & audits d'agents (`COM-`) | **14** | [`reviews/`](reviews/) |
| Grandes questions ouvertes (`Q-`) | **14** | [`research/questions/`](research/questions/) |
| Phénomènes inexpliqués (`P-`) | **16** | [`research/phenomena/`](research/phenomena/) |
| Journaux de veille (`J-`) | **8** | [`journal/`](journal/) |
| Archives de récaps mensuels HTML | **3** | [`recaps/`](recaps/) |

## Accès rapides

- 🤖 **Organisation multi-agents :** [`AGENTS.md`](AGENTS.md)
- 🧭 **Gouvernance & RACI :** [`governance/RACI.md`](governance/RACI.md) · [`governance/PLANNING.md`](governance/PLANNING.md) · [`governance/VALIDATION.md`](governance/VALIDATION.md) · [`governance/ROADMAP.md`](governance/ROADMAP.md)
- 🧪 **Expérimentations & simulations :** [`experiments/ROADMAP.md`](experiments/ROADMAP.md) · [`experiments/README.md`](experiments/README.md)
- 💡 **Brainstorm & RFC :** [`brainstorm/README.md`](brainstorm/README.md) · [`brainstorm/RFC-0001-migration-rhizome.md`](brainstorm/RFC-0001-migration-rhizome.md)
- 📥 **Articles à analyser :** [`inbox/articles.md`](inbox/articles.md)
- 🔌 **Serveur MCP (lecture seule) :** [`mcp/README.md`](mcp/README.md)

## Reconstruction locale

```bash
python3 scripts/build_index.py
python3 scripts/build_site.py
```

Le site statique est généré dans `site/` (déployé automatiquement sur GitHub Pages à chaque push sur `main`).
