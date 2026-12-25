# Serveur MCP Rhizome (lecture seule)

`mcp/rhizome_mcp.py` est un serveur **Model Context Protocol (MCP)** léger, **sans aucune dépendance externe** (Python 3 standard uniquement, JSON-RPC 2.0 sur `stdio`). Il permet à n'importe quel agent compatible MCP (Cursor, Claude Desktop, Grok Bot, agent local) d'interroger la base Rhizome sans charger des centaines de fichiers dans son contexte.

## Outils exposés

| Outil | Description |
| :--- | :--- |
| `search_rhizome` | Recherche plein texte **insensible aux accents** sur toute la base (filtrable par type : `discovery`, `correlation`, `hypothesis`, `review`, `question`, `phenomenon`, `journal`, `recap`, `rfc`, `experiment`, avec paramètre `limit` entier entre 1 et 50). |
| `get_entry` | Récupère la fiche complète d'un ID précis (`D-0118`, `H-0002`, `COM-0006`, `C-0088`, `Q-01`, `P-07`, `J-0008`, `R-0002`, `R-0001-NOV`, `RFC-0001`, etc.). |
| `list_hypotheses` | Liste les hypothèses `H-xxxx` avec filtres optionnels (insensibles aux accents) par `status` ou `author`. |
| `list_open_reviews` | Liste les revues d'agents `COM-xxxx` en statut `Nouveau` ou `En cours` (ou toutes avec `include_all: true`). |
| `list_experiments` | Liste les expériences `EXP-xxxx` et la roadmap expérimentale. |
| `get_stats` | Retourne les compteurs globaux, la répartition par domaine/statut/niveau de preuve et les prochains IDs libres. |

## Configuration (Cursor / Claude Desktop / client MCP local)

Ajoutez l'entrée suivante à votre configuration MCP (en remplaçant `/chemin/vers/rhizome` par le chemin local du dépôt cloné) :

```json
{
  "mcpServers": {
    "rhizome": {
      "command": "python3",
      "args": ["/chemin/vers/rhizome/mcp/rhizome_mcp.py"]
    }
  }
}
```

## Test rapide en ligne de commande

```bash
printf '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"get_stats","arguments":{}}}\n' | python3 mcp/rhizome_mcp.py
```
