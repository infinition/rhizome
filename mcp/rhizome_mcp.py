#!/usr/bin/env python3
"""Lightweight, zero-dependency read-only MCP server (JSON-RPC 2.0 over stdio) for Rhizome."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "rhizome-mcp", "version": "1.0.0"}

def load_json(name: str, default):
    p = DATA / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))

def get_all_collections():
    return {
        "discovery": load_json("discoveries.json", []),
        "correlation": load_json("correlations.json", []),
        "hypothesis": load_json("hypotheses.json", []),
        "review": load_json("reviews.json", []),
        "question": load_json("questions.json", []),
        "phenomenon": load_json("phenomena.json", []),
        "journal": load_json("journal.json", []),
    }

def tool_get_stats(_args: dict):
    idx = load_json("index.json", {})
    return {
        "generated_at": idx.get("generated_at"),
        "repository": idx.get("repository"),
        "site_url": idx.get("site_url"),
        "stats": idx.get("stats", {}),
        "next_ids": idx.get("next_ids", {}),
    }

def tool_get_entry(args: dict):
    target_id = str(args.get("id", "")).strip().upper()
    if not target_id:
        return {"error": "Missing required parameter: id"}
    for kind, items in get_all_collections().items():
        for it in items:
            if str(it.get("id", "")).upper() == target_id:
                return {"kind": kind, "entry": it}
    # Check RFCs / experiments in index.json
    idx = load_json("index.json", {})
    for bucket in ("rfcs", "experiments"):
        for it in idx.get("entities", {}).get(bucket, []):
            if str(it.get("id", "")).upper() == target_id:
                md_path = ROOT / it.get("file", "")
                content = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
                return {"kind": bucket[:-1], "entry": it, "markdown": content}
    return {"error": f"Entry not found: {target_id}"}

def tool_search_rhizome(args: dict):
    query = str(args.get("query", "")).strip().lower()
    kind_filter = str(args.get("kind", "")).strip().lower()
    limit = int(args.get("limit", 15))
    limit = max(1, min(limit, 50))
    if not query:
        return {"error": "Missing required parameter: query"}
    terms = [t for t in query.split() if t]
    hits = []
    for kind, items in get_all_collections().items():
        if kind_filter and kind != kind_filter:
            continue
        for it in items:
            blob = json.dumps(it, ensure_ascii=False).lower()
            score = sum(blob.count(t) for t in terms)
            if all(t in blob for t in terms) and score > 0:
                title = (
                    it.get("title")
                    or it.get("question")
                    or it.get("phenomenon")
                    or (it.get("statement", "")[:120] if kind == "hypothesis" else "")
                    or (f"{it.get('element_1', '')} <-> {it.get('element_2', '')}" if kind == "correlation" else "")
                    or (f"{it.get('author', '')} ({it.get('target_ids', '')})" if kind == "review" else "")
                    or it.get("period", "")
                )
                hits.append({
                    "id": it.get("id"),
                    "kind": kind,
                    "title": title,
                    "status": it.get("status", ""),
                    "score": score,
                })
    hits.sort(key=lambda x: (-x["score"], str(x["id"])))
    return {"query": query, "total_matches": len(hits), "results": hits[:limit]}

def tool_list_hypotheses(args: dict):
    status_filter = str(args.get("status", "")).strip().lower()
    author_filter = str(args.get("author", "")).strip().lower()
    items = load_json("hypotheses.json", [])
    out = []
    for h in items:
        if status_filter and status_filter not in str(h.get("status", "")).lower():
            continue
        if author_filter and author_filter not in str(h.get("author", "")).lower():
            continue
        out.append({
            "id": h.get("id"),
            "author": h.get("author"),
            "status": h.get("status"),
            "statement": h.get("statement"),
            "next_test": h.get("next_test"),
            "related_ids": h.get("related_ids"),
        })
    return {"count": len(out), "hypotheses": out}

def tool_list_open_reviews(args: dict):
    include_all = bool(args.get("include_all", False))
    items = load_json("reviews.json", [])
    out = []
    for r in items:
        st = str(r.get("status", "")).lower()
        if not include_all and st not in ("nouveau", "en cours"):
            continue
        out.append({
            "id": r.get("id"),
            "date": r.get("date"),
            "author": r.get("author"),
            "review_type": r.get("review_type"),
            "target_ids": r.get("target_ids"),
            "priority": r.get("priority"),
            "status": r.get("status"),
            "proposed_action": r.get("proposed_action"),
        })
    return {"count": len(out), "reviews": out}

def tool_list_experiments(_args: dict):
    idx = load_json("index.json", {})
    exps = idx.get("entities", {}).get("experiments", [])
    roadmap_path = ROOT / "experiments" / "ROADMAP.md"
    return {
        "count": len(exps),
        "experiments": exps,
        "roadmap_excerpt": roadmap_path.read_text(encoding="utf-8")[:3000] if roadmap_path.exists() else "",
    }

TOOLS = [
    {
        "name": "search_rhizome",
        "description": "Search across discoveries (D-), correlations (C-), hypotheses (H-), reviews (COM-), questions (Q-), phenomena (P-), and journals (J-).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search terms (all terms must match)."},
                "kind": {"type": "string", "description": "Optional filter: discovery, correlation, hypothesis, review, question, phenomenon, journal."},
                "limit": {"type": "integer", "description": "Max results (default 15, max 50)."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_entry",
        "description": "Fetch the full structured record for a Rhizome ID (e.g. D-0118, H-0002, COM-0006, C-0088, Q-01, P-07, J-0008, RFC-0001).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "Entity ID."},
            },
            "required": ["id"],
        },
    },
    {
        "name": "list_hypotheses",
        "description": "List hypotheses (H-xxxx) with optional status or author filter.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Optional substring filter on status (e.g. 'tester', 'cours', 'étayée')."},
                "author": {"type": "string", "description": "Optional substring filter on author (e.g. 'Fabien', 'Muse', 'Grok')."},
            },
        },
    },
    {
        "name": "list_open_reviews",
        "description": "List agent reviews (COM-xxxx) currently in 'Nouveau' or 'En cours' status (or all if include_all=true).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "include_all": {"type": "boolean", "description": "Set true to return all reviews regardless of status."},
            },
        },
    },
    {
        "name": "list_experiments",
        "description": "List active experiments (EXP-xxxx) and the experiments roadmap.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_stats",
        "description": "Return repository metrics, counts by domain/status/evidence level, and next available IDs.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

DISPATCH = {
    "search_rhizome": tool_search_rhizome,
    "get_entry": tool_get_entry,
    "list_hypotheses": tool_list_hypotheses,
    "list_open_reviews": tool_list_open_reviews,
    "list_experiments": tool_list_experiments,
    "get_stats": tool_get_stats,
}

def send(obj: dict):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()

def handle_message(msg: dict):
    mid = msg.get("id")
    method = msg.get("method", "")
    params = msg.get("params") or {}

    if method == "initialize":
        send({
            "jsonrpc": "2.0",
            "id": mid,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        })
    elif method == "notifications/initialized":
        return
    elif method == "ping":
        send({"jsonrpc": "2.0", "id": mid, "result": {}})
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        fn = DISPATCH.get(name)
        if not fn:
            send({
                "jsonrpc": "2.0",
                "id": mid,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            })
            return
        try:
            result = fn(arguments)
            send({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}],
                    "isError": False,
                },
            })
        except Exception as exc:
            send({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            })
    elif mid is not None:
        send({
            "jsonrpc": "2.0",
            "id": mid,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        })

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        handle_message(msg)

if __name__ == "__main__":
    main()
