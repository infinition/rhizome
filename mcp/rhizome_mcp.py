#!/usr/bin/env python3
"""Lightweight, zero-dependency read-only MCP server (JSON-RPC 2.0 over stdio) for Rhizome."""
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "rhizome-mcp", "version": "1.1.0"}


def normalize_text(value) -> str:
    """Lowercase and strip Unicode diacritics for accent-insensitive matching."""
    text = str(value or "")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.lower()


def load_json(name: str, default):
    p = DATA / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def get_recap_records():
    """Return unified recap records (entries + archive-only records such as R-0001-NOV)."""
    recaps = load_json("recaps.json", {"entries": [], "archives": []})
    by_id = {}
    order = []
    for entry in recaps.get("entries", []):
        rid = str(entry.get("id", "")).strip().upper()
        if not rid:
            continue
        rec = dict(entry)
        by_id[rid] = rec
        order.append(rid)
    for arch in recaps.get("archives", []):
        rid = str(arch.get("id", "")).strip().upper()
        if not rid:
            continue
        if rid in by_id:
            by_id[rid].setdefault("title", arch.get("title", ""))
            by_id[rid].setdefault("period", arch.get("period", ""))
            by_id[rid].setdefault("file", arch.get("file", ""))
            by_id[rid].setdefault("archive_date", arch.get("date", ""))
        else:
            rec = dict(arch)
            by_id[rid] = rec
            order.append(rid)
    return [by_id[rid] for rid in order]


def get_all_collections():
    return {
        "discovery": load_json("discoveries.json", []),
        "correlation": load_json("correlations.json", []),
        "hypothesis": load_json("hypotheses.json", []),
        "review": load_json("reviews.json", []),
        "question": load_json("questions.json", []),
        "phenomenon": load_json("phenomena.json", []),
        "journal": load_json("journal.json", []),
        "recap": get_recap_records(),
    }


def parse_limit(raw_limit, default: int = 15, min_val: int = 1, max_val: int = 50):
    """Validate and clamp the 'limit' parameter, returning (limit, error_message)."""
    if raw_limit is None or raw_limit == "":
        return default, None
    if isinstance(raw_limit, bool):
        return None, f"Invalid parameter 'limit': expected an integer between {min_val} and {max_val}, got boolean."
    if isinstance(raw_limit, int):
        val = raw_limit
    elif isinstance(raw_limit, float):
        if not raw_limit.is_integer():
            return None, f"Invalid parameter 'limit': expected an integer between {min_val} and {max_val}, got float {raw_limit}."
        val = int(raw_limit)
    elif isinstance(raw_limit, str):
        s = raw_limit.strip()
        if not s or not (s.isdigit() or (s.startswith("-") and s[1:].isdigit())):
            return None, f"Invalid parameter 'limit': expected an integer between {min_val} and {max_val}, got {raw_limit!r}."
        val = int(s)
    else:
        return None, f"Invalid parameter 'limit': expected an integer between {min_val} and {max_val}."
    if val < min_val:
        return None, f"Invalid parameter 'limit': must be >= {min_val}, got {val}."
    return min(val, max_val), None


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
            if str(it.get("id", "")).strip().upper() == target_id:
                return {"kind": kind, "entry": it}
    # Check RFCs / experiments in index.json
    idx = load_json("index.json", {})
    for bucket in ("rfcs", "experiments"):
        for it in idx.get("entities", {}).get(bucket, []):
            if str(it.get("id", "")).strip().upper() == target_id:
                md_path = ROOT / it.get("file", "")
                content = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
                return {"kind": bucket[:-1], "entry": it, "markdown": content}
    return {"error": f"Entry not found: {target_id}"}


def tool_search_rhizome(args: dict):
    raw_query = str(args.get("query", "")).strip()
    query_norm = normalize_text(raw_query)
    kind_filter = normalize_text(args.get("kind", "")).strip()
    limit, err = parse_limit(args.get("limit", 15))
    if err:
        return {"error": err}
    if not query_norm:
        return {"error": "Missing required parameter: query"}
    terms = [t for t in query_norm.split() if t]
    hits = []
    for kind, items in get_all_collections().items():
        if kind_filter and kind != kind_filter:
            continue
        for it in items:
            blob = normalize_text(json.dumps(it, ensure_ascii=False))
            score = sum(blob.count(t) for t in terms)
            if all(t in blob for t in terms) and score > 0:
                title = (
                    it.get("title")
                    or it.get("subject")
                    or it.get("question")
                    or it.get("phenomenon")
                    or (it.get("statement", "")[:120] if kind == "hypothesis" else "")
                    or (f"{it.get('element_1', '')} <-> {it.get('element_2', '')}" if kind == "correlation" else "")
                    or (f"{it.get('author', '')} ({it.get('target_ids', '')})" if kind == "review" else "")
                    or it.get("period", "")
                    or it.get("month", "")
                )
                hits.append({
                    "id": it.get("id"),
                    "kind": kind,
                    "title": title,
                    "status": it.get("status", ""),
                    "score": score,
                })
    idx = load_json("index.json", {})
    for bucket, kind in (("rfcs", "rfc"), ("experiments", "experiment")):
        if kind_filter and kind != kind_filter:
            continue
        for it in idx.get("entities", {}).get(bucket, []):
            content = ""
            rel = str(it.get("file") or "")
            md_path = ROOT / rel if rel else None
            if md_path is not None and md_path.is_file():
                content = md_path.read_text(encoding="utf-8")
            blob = normalize_text(json.dumps(it, ensure_ascii=False) + "\n" + content)
            score = sum(blob.count(t) for t in terms)
            if all(t in blob for t in terms) and score > 0:
                hits.append({
                    "id": it.get("id"),
                    "kind": kind,
                    "title": it.get("title") or "",
                    "status": it.get("status", ""),
                    "score": score,
                })
    hits.sort(key=lambda x: (-x["score"], str(x["id"])))
    return {"query": raw_query, "total_matches": len(hits), "results": hits[:limit]}


def tool_list_hypotheses(args: dict):
    status_filter = normalize_text(args.get("status", "")).strip()
    author_filter = normalize_text(args.get("author", "")).strip()
    items = load_json("hypotheses.json", [])
    out = []
    for h in items:
        if status_filter and status_filter not in normalize_text(h.get("status", "")):
            continue
        if author_filter and author_filter not in normalize_text(h.get("author", "")):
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
        st = normalize_text(r.get("status", ""))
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
        "description": "Accent-insensitive full-text search across Rhizome discoveries, correlations, hypotheses, reviews, questions, phenomena, journal, recaps, RFCs, and experiments.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keywords (space-separated AND terms, accent-insensitive)."},
                "kind": {
                    "type": "string",
                    "description": "Optional filter: discovery | correlation | hypothesis | review | question | phenomenon | journal | recap | rfc | experiment",
                },
                "limit": {"type": "integer", "description": "Max results (integer, default 15, max 50)."},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_entry",
        "description": "Fetch the full structured record for a Rhizome ID (e.g. D-0118, H-0002, COM-0006, C-0088, Q-01, P-07, J-0008, R-0002, R-0001-NOV, RFC-0001).",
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
        "description": "List hypotheses (H-xxxx) with optional accent-insensitive status or author filter.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Optional substring filter on status (e.g. 'tester', 'cours', 'etayee')."},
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
    if not isinstance(msg, dict):
        send({
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "Invalid Request: expected JSON object"},
        })
        return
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
        if not isinstance(arguments, dict):
            send({
                "jsonrpc": "2.0",
                "id": mid,
                "error": {"code": -32602, "message": "Invalid params: arguments must be an object"},
            })
            return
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
            is_err = isinstance(result, dict) and "error" in result and len(result) == 1
            send({
                "jsonrpc": "2.0",
                "id": mid,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}],
                    "isError": is_err,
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
        except json.JSONDecodeError as exc:
            send({
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc.msg}"},
            })
            continue
        handle_message(msg)


if __name__ == "__main__":
    main()
