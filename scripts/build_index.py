#!/usr/bin/env python3
"""Build data/index.json from canonical JSON files, brainstorm RFCs, and experiments."""
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ID_RE = re.compile(r"\b(?:D-\d{4}|C-\d{4}|H-\d{4}|COM-\d{4}|Q-\d{2}|P-\d{2}|J-\d{4}|R-\d{4}(?:-[A-Z0-9]+)?|RFC-\d{4}|EXP-\d{4})\b")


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


def clean_excerpt(text: str, max_len: int = 200) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def extract_ids(text: str) -> list[str]:
    seen = []
    for m in ID_RE.findall(str(text or "")):
        if m not in seen:
            seen.append(m)
    return seen


def dedup_tags(values) -> list[str]:
    out = []
    seen = set()
    for val in values:
        t = str(val or "").strip()
        if not t or t in ("—", "-", "#REF!"):
            continue
        key = t.lower()
        if key not in seen:
            seen.add(key)
            out.append(t)
    return out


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
        rid = fm.get("id", p.stem)
        rfcs.append({
            "id": rid,
            "title": fm.get("title", p.stem),
            "description": clean_excerpt(fm.get("summary") or fm.get("title", p.stem), 200),
            "category": "RFC",
            "tags": dedup_tags(["RFC", fm.get("status", ""), fm.get("author", "")] + extract_ids(fm.get("related_ids", ""))),
            "author": fm.get("author", ""),
            "date": fm.get("date", ""),
            "status": fm.get("status", ""),
            "related_ids": fm.get("related_ids", ""),
            "url": f"brainstorm/index.html#{rid}",
            "file": str(p.relative_to(ROOT)),
        })

    experiments = []
    exp_dir = ROOT / "experiments"
    if exp_dir.exists():
        for p in sorted(exp_dir.glob("EXP-*/README.md")):
            fm = parse_frontmatter(p)
            eid = fm.get("id", p.parent.name)
            experiments.append({
                "id": eid,
                "title": fm.get("title", p.parent.name),
                "description": clean_excerpt(fm.get("summary") or fm.get("title", p.parent.name), 200),
                "category": "Expérience",
                "tags": dedup_tags(["Expérience", fm.get("status", ""), fm.get("author", ""), fm.get("compute_target", "")] + extract_ids(fm.get("hypotheses", ""))),
                "author": fm.get("author", ""),
                "date": fm.get("date", ""),
                "status": fm.get("status", ""),
                "hypotheses": fm.get("hypotheses", ""),
                "related_ids": fm.get("related_ids", ""),
                "compute_target": fm.get("compute_target", ""),
                "url": f"experiments/index.html#{eid}",
                "file": str(p.relative_to(ROOT)),
            })

    domain_counts = Counter(d.get("domain", "Autre") for d in discoveries)
    status_counts = Counter(d.get("status", "") for d in discoveries)
    evidence_counts = Counter(d.get("evidence_level", "") for d in discoveries)
    hyp_status_counts = Counter(h.get("status", "") for h in hypotheses)
    open_reviews = [r for r in reviews if r.get("status", "").lower() in ("nouveau", "en cours")]

    discovery_entities = [
        {
            "id": d["id"],
            "date": d.get("date", ""),
            "domain": d.get("domain", ""),
            "title": d.get("title", ""),
            "description": clean_excerpt(d.get("summary", ""), 220),
            "category": "Découverte",
            "tags": dedup_tags(
                [d.get("domain", ""), d.get("status", ""), d.get("evidence_level", "")]
                + extract_ids(d.get("questions", ""))
                + extract_ids(d.get("phenomena", ""))
            ),
            "status": d.get("status", ""),
            "evidence_level": d.get("evidence_level", ""),
            "questions": d.get("questions", ""),
            "phenomena": d.get("phenomena", ""),
            "related_ids": d.get("related_ids", ""),
            "source_url": d.get("source_url", ""),
            "url": f"discoveries/index.html#{d['id']}",
            "file": f"research/discoveries/{d['id']}.md",
        }
        for d in discoveries
    ]

    correlation_entities = [
        {
            "id": c["id"],
            "title": f"{c.get('element_1', '')} ↔ {c.get('element_2', '')}",
            "description": clean_excerpt(c.get("reasoning", ""), 220),
            "category": "Corrélation",
            "tags": dedup_tags(
                [c.get("link_type", ""), c.get("confidence", "")]
                + extract_ids(c.get("questions", ""))
            ),
            "element_1": c.get("element_1", ""),
            "element_2": c.get("element_2", ""),
            "link_type": c.get("link_type", ""),
            "confidence": c.get("confidence", ""),
            "questions": c.get("questions", ""),
            "date": c.get("date", ""),
            "url": f"correlations/index.html#{c['id']}",
            "file": f"research/correlations/{c['id']}.md",
        }
        for c in correlations
    ]

    hypothesis_entities = [
        {
            "id": h["id"],
            "title": clean_excerpt(h.get("statement", ""), 120),
            "description": clean_excerpt(h.get("statement", ""), 220),
            "category": "Hypothèse",
            "tags": dedup_tags(
                [h.get("status", ""), h.get("author", "")]
                + [x for x in extract_ids(h.get("related_ids", "")) if x.startswith(("Q-", "P-"))]
            ),
            "author": h.get("author", ""),
            "status": h.get("status", ""),
            "created_at": h.get("created_at", ""),
            "statement_preview": (h.get("statement", "") or "")[:180],
            "related_ids": h.get("related_ids", ""),
            "url": f"hypotheses/index.html#{h['id']}",
            "file": f"hypotheses/{h['id']}.md",
        }
        for h in hypotheses
    ]

    review_entities = [
        {
            "id": r["id"],
            "title": clean_excerpt(r.get("proposed_action") or r.get("review_type", ""), 120),
            "description": clean_excerpt(r.get("comment", ""), 220),
            "category": "Revue",
            "tags": dedup_tags([r.get("status", ""), r.get("priority", ""), r.get("author", ""), r.get("review_type", "")]),
            "date": r.get("date", ""),
            "author": r.get("author", ""),
            "review_type": r.get("review_type", ""),
            "target_ids": r.get("target_ids", ""),
            "priority": r.get("priority", ""),
            "status": r.get("status", ""),
            "url": f"governance/index.html#{r['id']}",
            "file": f"reviews/{r['id']}.md",
        }
        for r in reviews
    ]

    question_entities = [
        {
            "id": q["id"],
            "title": q.get("question", ""),
            "question": q.get("question", ""),
            "description": clean_excerpt(q.get("consensus") or q.get("description", ""), 220),
            "category": "Question",
            "tags": dedup_tags([f"Convergence : {q.get('convergence_index', '')}" if q.get("convergence_index") else ""]),
            "convergence_index": q.get("convergence_index", ""),
            "url": f"questions/index.html#{q['id']}",
            "file": f"research/questions/{q['id']}.md",
        }
        for q in questions
    ]

    phenomenon_entities = [
        {
            "id": p["id"],
            "title": p.get("phenomenon", ""),
            "phenomenon": p.get("phenomenon", ""),
            "description": clean_excerpt(p.get("description", ""), 220),
            "category": "Phénomène",
            "tags": dedup_tags([p.get("domain", ""), p.get("status", "")] + extract_ids(p.get("questions", ""))),
            "domain": p.get("domain", ""),
            "status": p.get("status", ""),
            "url": f"phenomena/index.html#{p['id']}",
            "file": f"research/phenomena/{p['id']}.md",
        }
        for p in phenomena
    ]

    journal_entities = [
        {
            "id": j["id"],
            "title": j.get("period", ""),
            "description": clean_excerpt(j.get("highlights", ""), 220),
            "category": "Journal",
            "tags": dedup_tags(["Veille", j.get("date", "")]),
            "date": j.get("date", ""),
            "period": j.get("period", ""),
            "new_discoveries": j.get("new_discoveries", ""),
            "new_correlations": j.get("new_correlations", ""),
            "url": f"blog/index.html#{j['id']}",
            "file": f"journal/{j['id']}.md",
        }
        for j in journal
    ]

    recap_archives = []
    for a in recaps.get("archives", []):
        rec = dict(a)
        rec["category"] = "Récap"
        rec["url"] = f"blog/index.html#{a.get('id', '')}"
        recap_archives.append(rec)

    tag_counter = Counter()
    for bucket in (
        discovery_entities,
        correlation_entities,
        hypothesis_entities,
        review_entities,
        question_entities,
        phenomenon_entities,
        journal_entities,
        rfcs,
        experiments,
    ):
        for ent in bucket:
            for tag in ent.get("tags", []):
                tag_counter[tag] += 1

    index = {
        "schema_version": "1.1",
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
            "recap_archives": len(recap_archives),
            "articles_pending": len(articles),
            "rfcs": len(rfcs),
            "experiments": len(experiments),
            "by_domain": dict(domain_counts),
            "by_status": dict(status_counts),
            "by_evidence_level": dict(evidence_counts),
            "hypotheses_by_status": dict(hyp_status_counts),
            "top_tags": dict(tag_counter.most_common(30)),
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
            "discoveries": discovery_entities,
            "correlations": correlation_entities,
            "hypotheses": hypothesis_entities,
            "reviews": review_entities,
            "questions": question_entities,
            "phenomena": phenomenon_entities,
            "journal": journal_entities,
            "rfcs": rfcs,
            "experiments": experiments,
            "recap_archives": recap_archives,
        },
    }

    out = DATA / "index.json"
    out.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote {out} — {index['stats']['discoveries']}D, {index['stats']['correlations']}C, "
        f"{index['stats']['hypotheses']}H, {index['stats']['reviews']}COM ({index['stats']['open_reviews']} open)"
    )


if __name__ == "__main__":
    main()
