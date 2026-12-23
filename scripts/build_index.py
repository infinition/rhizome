#!/usr/bin/env python3
"""Build data/index.json from canonical JSON files, brainstorm RFCs, and experiments."""
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

def load_json(name: str, default):
    p = DATA / name
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))

def parse_frontmatter(md_path: Path) -> dict:
    text = md_path.read_text(encoding="utf-8")
    meta = {}
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            for line in parts[1].splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    k = k.strip()
                    v = v.strip()
                    if v.startswith('"') and v.endswith('"'):
                        try:
                            v = json.loads(v)
                        except Exception:
                            v = v.strip('"')
                    meta[k] = v
    return meta

def next_id(items, prefix: str, pad: int) -> str:
    max_n = 0
    pat = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
    for it in items:
        rid = it.get("id", "") if isinstance(it, dict) else str(it)
        m = pat.match(rid)
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f"{prefix}-{max_n + 1:0{pad}d}"

def main():
    discoveries = load_json("discoveries.json", [])
    correlations = load_json("correlations.json", [])
    questions = load_json("questions.json", [])
    phenomena = load_json("phenomena.json", [])
    hypotheses = load_json("hypotheses.json", [])
    reviews = load_json("reviews.json", [])
    journal = load_json("journal.json", [])
    articles = load_json("articles.json", [])
    recaps = load_json("recaps.json", {"entries": [], "archives": []})

    rfcs = []
    for p in sorted((ROOT / "brainstorm").glob("RFC-*.md")):
        if p.name == "RFC-TEMPLATE.md":
            continue
        fm = parse_frontmatter(p)
        rfcs.append({
            "id": fm.get("id", p.stem),
            "title": fm.get("title", p.stem),
            "author": fm.get("author", ""),
            "date": fm.get("date", ""),
            "status": fm.get("status", ""),
            "related_ids": fm.get("related_ids", ""),
            "file": str(p.relative_to(ROOT)),
        })

    experiments = []
    exp_dir = ROOT / "experiments"
    if exp_dir.exists():
        for p in sorted(exp_dir.glob("EXP-*/README.md")):
            fm = parse_frontmatter(p)
            experiments.append({
                "id": fm.get("id", p.parent.name),
                "title": fm.get("title", p.parent.name),
                "author": fm.get("author", ""),
                "date": fm.get("date", ""),
                "status": fm.get("status", ""),
                "hypotheses": fm.get("hypotheses", ""),
                "related_ids": fm.get("related_ids", ""),
                "compute_target": fm.get("compute_target", ""),
                "file": str(p.relative_to(ROOT)),
            })

    domain_counts = Counter(d.get("domain", "Autre") for d in discoveries)
    status_counts = Counter(d.get("status", "") for d in discoveries)
    evidence_counts = Counter(d.get("evidence_level", "") for d in discoveries)
    hyp_status_counts = Counter(h.get("status", "") for h in hypotheses)
    open_reviews = [r for r in reviews if r.get("status", "").lower() in ("nouveau", "en cours")]

    index = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "repository": "https://github.com/infinition/rhizome",
        "site_url": "https://infinition.github.io/rhizome/",
        "stats": {
            "discoveries": len(discoveries),
            "correlations": len(correlations),
            "hypotheses": len(hypotheses),
            "reviews": len(reviews),
            "open_reviews": len(open_reviews),
            "questions": len(questions),
            "phenomena": len(phenomena),
            "journal": len(journal),
            "recaps": len(recaps.get("entries", [])),
            "recap_archives": len(recaps.get("archives", [])),
            "articles_pending": len(articles),
            "rfcs": len(rfcs),
            "experiments": len(experiments),
            "by_domain": dict(domain_counts),
            "by_status": dict(status_counts),
            "by_evidence_level": dict(evidence_counts),
            "hypotheses_by_status": dict(hyp_status_counts),
        },
        "next_ids": {
            "discovery": next_id(discoveries, "D", 4),
            "correlation": next_id(correlations, "C", 4),
            "hypothesis": next_id(hypotheses, "H", 4),
            "review": next_id(reviews, "COM", 4),
            "journal": next_id(journal, "J", 4),
            "question": next_id(questions, "Q", 2),
            "phenomenon": next_id(phenomena, "P", 2),
            "rfc": next_id(rfcs, "RFC", 4),
            "experiment": next_id(experiments, "EXP", 4),
            "article": next_id(articles, "A", 4),
        },
        "entities": {
            "discoveries": [
                {
                    "id": d["id"],
                    "date": d.get("date", ""),
                    "domain": d.get("domain", ""),
                    "title": d.get("title", ""),
                    "status": d.get("status", ""),
                    "evidence_level": d.get("evidence_level", ""),
                    "questions": d.get("questions", ""),
                    "phenomena": d.get("phenomena", ""),
                    "source_url": d.get("source_url", ""),
                    "file": f"research/discoveries/{d['id']}.md",
                }
                for d in discoveries
            ],
            "correlations": [
                {
                    "id": c["id"],
                    "element_1": c.get("element_1", ""),
                    "element_2": c.get("element_2", ""),
                    "link_type": c.get("link_type", ""),
                    "confidence": c.get("confidence", ""),
                    "date": c.get("date", ""),
                    "file": f"research/correlations/{c['id']}.md",
                }
                for c in correlations
            ],
            "hypotheses": [
                {
                    "id": h["id"],
                    "author": h.get("author", ""),
                    "status": h.get("status", ""),
                    "created_at": h.get("created_at", ""),
                    "statement_preview": (h.get("statement", "") or "")[:180],
                    "related_ids": h.get("related_ids", ""),
                    "file": f"hypotheses/{h['id']}.md",
                }
                for h in hypotheses
            ],
            "reviews": [
                {
                    "id": r["id"],
                    "date": r.get("date", ""),
                    "author": r.get("author", ""),
                    "review_type": r.get("review_type", ""),
                    "target_ids": r.get("target_ids", ""),
                    "priority": r.get("priority", ""),
                    "status": r.get("status", ""),
                    "file": f"reviews/{r['id']}.md",
                }
                for r in reviews
            ],
            "questions": [
                {
                    "id": q["id"],
                    "question": q.get("question", ""),
                    "convergence_index": q.get("convergence_index", ""),
                    "file": f"research/questions/{q['id']}.md",
                }
                for q in questions
            ],
            "phenomena": [
                {
                    "id": p["id"],
                    "phenomenon": p.get("phenomenon", ""),
                    "domain": p.get("domain", ""),
                    "status": p.get("status", ""),
                    "file": f"research/phenomena/{p['id']}.md",
                }
                for p in phenomena
            ],
            "journal": [
                {
                    "id": j["id"],
                    "date": j.get("date", ""),
                    "period": j.get("period", ""),
                    "new_discoveries": j.get("new_discoveries", ""),
                    "new_correlations": j.get("new_correlations", ""),
                    "file": f"journal/{j['id']}.md",
                }
                for j in journal
            ],
            "rfcs": rfcs,
            "experiments": experiments,
            "recap_archives": recaps.get("archives", []),
        },
    }

    out = DATA / "index.json"
    out.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out} — {index['stats']['discoveries']}D, {index['stats']['correlations']}C, {index['stats']['hypotheses']}H, {index['stats']['reviews']}COM ({index['stats']['open_reviews']} open)")

if __name__ == "__main__":
    main()
