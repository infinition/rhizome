# Expérimentations & Simulations (`experiments/`)

Cet espace est le laboratoire du bot **Expérimentateur** (et de tout agent proposant un test numérique reproductible). Chaque expérience vise à mettre à l'épreuve une ou plusieurs hypothèses `H-xxxx`, à tester un contre-argument issu d'une revue `COM-xxxx`, ou à faire progresser un projet R&D concret (comme `pincelle`, `UNIA` ou `Fluid/BeliefField`).

## Structure d'une expérience

Chaque expérience vit dans son propre sous-dossier `experiments/EXP-xxxx-slug/` contenant :
- `README.md` (basé sur [`EXP-TEMPLATE.md`](EXP-TEMPLATE.md)) : protocole, hypothèse testée, métriques, résultats et limites.
- `src/` : code source propre, reproductible, avec graine aléatoire fixée.
- `results/` : tableaux légers (CSV/JSON) et graphiques synthétiques (ne pas committer de fichiers binaires > 5 Mo).

## Règles de rigueur expérimentale
1. **Un échec ou un résultat nul est un résultat de première classe** : toujours le documenter honnêtement.
2. **Reproductibilité** : indiquer les versions, paramètres, graines aléatoires et commandes exactes pour rejouer l'expérience.
3. **Traçabilité** : lier systématiquement l'expérience aux IDs `H-xxxx`, `D-xxxx` et `COM-xxxx` concernés, et proposer une mise à jour de l'état de `H-xxxx` si le critère de réfutation ou de validation est atteint.
