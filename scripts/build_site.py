#!/usr/bin/env python3
"""Generate the static scientific portal & blog (v2) for Rhizome into site/."""
import html
import json
import posixpath
import re
import shutil
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from build_new_site import build_new_site

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE = ROOT / "site"
ARCHIVE = SITE / "archive"
ASSETS_SRC = ROOT / "scripts" / "site_assets"
REPO_BLOB_BASE = "https://github.com/infinition/rhizome/blob/main/"
SITE_BASE = "https://infinition.github.io/rhizome/"

ID_TOKEN_RE = re.compile(
    r"\b(D-\d{4}|C-\d{4}|H-\d{4}|COM-\d{4}|Q-\d{2}|P-\d{2}|J-\d{4}|R-\d{4}(?:-[A-Z0-9]+)?|RFC-\d{4}|EXP-\d{4})\b"
)

NAV = [
    ("home", "Accueil", "index.html"),
    ("blog", "Blog & Récaps", "blog/index.html"),
    ("discoveries", "Découvertes", "discoveries/index.html"),
    ("correlations", "Corrélations", "correlations/index.html"),
    ("graph", "Graphe", "graph/index.html"),
    ("hypotheses", "Hypothèses", "hypotheses/index.html"),
    ("questions", "Questions", "questions/index.html"),
    ("phenomena", "Phénomènes", "phenomena/index.html"),
    ("experiments", "Expériences", "experiments/index.html"),
    ("brainstorm", "Brainstorm", "brainstorm/index.html"),
    ("governance", "Gouvernance", "governance/index.html"),
]


def load_json(name: str, default):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def safe_url(url: str) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    low = u.lower()
    if low.startswith(("https://", "http://", "mailto:", "#")):
        return u
    if ":" in u.split("/", 1)[0]:
        return ""
    if re.fullmatch(r"[\w\-./#?=&%]+", u):
        return u
    return ""


def verification_kind(item: dict) -> str:
    st = str(item.get("verification_status", "") or "").strip().lower()
    if st == "vérifiée":
        return "vérifiée"
    if st == "fausse":
        return "fausse"
    return "non vérifiée"


def render_verification_badge(item: dict) -> str:
    kind = verification_kind(item)
    v_at = str(item.get("verified_at", "") or "").strip()
    v_by = str(item.get("verified_by", "") or "").strip()
    detail = " · ".join(x for x in (v_at, v_by) if x)
    if kind == "vérifiée":
        label = f"✓ vérifiée ({detail})" if detail else "✓ vérifiée"
        return f'<span class="badge good" data-verif="vérifiée">{esc(label)}</span>'
    if kind == "fausse":
        label = f"fausse ({detail})" if detail else "fausse"
        return f'<span class="badge bad" data-verif="fausse">{esc(label)}</span>'
    return '<span class="badge warn" data-verif="non vérifiée">non vérifiée</span>'


def render_verification_note(item: dict) -> str:
    if verification_kind(item) != "fausse":
        return ""
    note = str(item.get("verification_note", "") or "").strip()
    if not note:
        return ""
    return f'<p class="verif-note"><strong>Note de vérification :</strong> {esc(note)}</p>'


def norm_search(s: str) -> str:
    d = unicodedata.normalize("NFD", str(s or ""))
    return "".join(ch for ch in d if unicodedata.category(ch) != "Mn").lower()


def clean_excerpt(text: str, max_len: int = 200) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def id_to_rel_url(rid: str) -> str:
    u = str(rid or "").strip().upper()
    if u.startswith("D-"):
        return f"discoveries/index.html#{u}"
    if u.startswith("C-"):
        return f"correlations/index.html#{u}"
    if u.startswith("H-"):
        return f"hypotheses/index.html#{u}"
    if u.startswith("COM-"):
        return f"governance/index.html#{u}"
    if u.startswith("Q-"):
        return f"questions/index.html#{u}"
    if u.startswith("P-"):
        return f"phenomena/index.html#{u}"
    if u.startswith("J-") or u.startswith("R-"):
        return f"blog/index.html#{u}"
    if u.startswith("RFC-"):
        return f"brainstorm/index.html#{u}"
    if u.startswith("EXP-"):
        return f"experiments/index.html#{u}"
    return ""


def badge_cls(status: str) -> str:
    s = norm_search(status)
    if any(k in s for k in ("confirme", "etayee", "accepte", "envoye", "replique", "elevee", "fort")):
        return "good"
    if any(k in s for k in ("conteste", "refutee", "ecartee", "fragilisee", "rejete", "faible")):
        return "bad"
    if any(k in s for k in ("en cours", "nouveau", "speculatif", "tester", "moyen", "ouvert")):
        return "warn"
    return ""


def linkify_urls_and_ids(text: str, valid_ids: set[str], prefix: str) -> str:
    """Escape text, then linkify HTTP(S) URLs and known Rhizome IDs safely."""
    raw = str(text or "")
    parts = re.split(r"(https?://[^\s<>&\)\]]+)", raw)
    out = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            u = esc(part)
            out.append(f'<a href="{u}" target="_blank" rel="noopener noreferrer">{u}</a>')
        else:
            escaped = esc(part)
            def repl_id(m):
                rid = m.group(1)
                if rid in valid_ids:
                    rel = id_to_rel_url(rid)
                    if rel:
                        return f'<a class="inline-id" href="{prefix}{rel}">{rid}</a>'
                return rid
            out.append(ID_TOKEN_RE.sub(repl_id, escaped))
    return "".join(out)


def render_id_badge(rid: str, valid_ids: set[str], prefix: str) -> str:
    u = str(rid or "").strip()
    if not u:
        return ""
    if u.upper() in valid_ids:
        rel = id_to_rel_url(u.upper())
        if rel:
            return f'<a class="badge id id-link" href="{prefix}{rel}">{esc(u.upper())}</a>'
    return f'<span class="badge muted">{esc(u)}</span>'


def render_related_chips(text: str, valid_ids: set[str], prefix: str) -> str:
    raw = str(text or "").strip()
    if not raw or raw in ("—", "-"):
        return ""
    tokens = [t.strip() for t in re.split(r"[,;]+", raw) if t.strip()]
    if not tokens:
        return ""
    chips = []
    for tok in tokens:
        if tok.upper() in valid_ids:
            chips.append(render_id_badge(tok.upper(), valid_ids, prefix))
        elif ID_TOKEN_RE.search(tok):
            chips.append(f'<span class="badge muted">{linkify_urls_and_ids(tok, valid_ids, prefix)}</span>')
        else:
            chips.append(f'<span class="badge muted">{esc(tok)}</span>')
    return '<span class="related-chips">' + "".join(chips) + "</span>"


def render_tags_row(tags: list[str]) -> str:
    clean = []
    seen = set()
    for t in tags:
        s = str(t or "").strip()
        if not s or s in ("—", "-", "#REF!"):
            continue
        k = norm_search(s)
        if k not in seen:
            seen.add(k)
            clean.append(s)
    if not clean:
        return ""
    btns = "".join(
        f'<button type="button" class="tag-btn" data-tag="{esc(t)}" title="Filtrer par {esc(t)}">#{esc(t)}</button>'
        for t in clean
    )
    return f'<div class="tag-row" aria-label="Tags">{btns}</div>'


def copy_btn(rid: str) -> str:
    return (
        f'<button type="button" class="copy-link" data-copy-id="{esc(rid)}" '
        f'aria-label="Copier le lien direct vers {esc(rid)}" title="Copier le lien direct">#</button>'
    )


def rewrite_md_href(href: str, source_rel_dir: str) -> str:
    """Rewrite relative .md repository links to GitHub blob URLs and neutralize unsafe schemes."""
    h = href.strip()
    if h.startswith(("http://", "https://", "mailto:", "#")):
        return safe_url(h)
    path_part, _, frag = h.partition("#")
    if path_part.endswith(".md") and ":" not in path_part.split("/", 1)[0]:
        joined = posixpath.normpath(posixpath.join(source_rel_dir, path_part)) if source_rel_dir else posixpath.normpath(path_part)
        joined = joined.lstrip("./")
        url = REPO_BLOB_BASE + joined
        if frag:
            url += "#" + frag
        return safe_url(url)
    return safe_url(h)


def md_to_html(md_text: str, source_rel_dir: str = "") -> str:
    """Clean Markdown-to-HTML renderer with relative .md link rewriting."""
    if md_text.startswith("---"):
        parts = md_text.split("---", 2)
        if len(parts) >= 3:
            md_text = parts[2].lstrip("\n")

    lines = md_text.splitlines()
    out = []
    in_code = False
    in_ul = False
    in_ol = False
    in_table = False
    table_rows = []
    fence = chr(96) * 3
    code_re = re.compile(r"\x60([^\x60]+)\x60")

    def inline_fmt(txt: str) -> str:
        t = esc(txt)
        t = code_re.sub(r"<code>\1</code>", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)

        def repl_link(m):
            label = m.group(1)
            raw_href = html.unescape(m.group(2))
            fixed = rewrite_md_href(raw_href, source_rel_dir)
            if not fixed:
                return label
            ext = ' target="_blank" rel="noopener noreferrer"' if fixed.startswith(("http://", "https://")) else ""
            return f'<a href="{esc(fixed)}"{ext}>{label}</a>'

        t = re.sub(r"\[([^\]]+)\]\(([^\)]+)\)", repl_link, t)
        return t

    def flush_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def flush_table():
        nonlocal in_table, table_rows
        if not in_table:
            return
        if table_rows:
            out.append('<div class="table-wrap"><table>')
            header = table_rows[0]
            out.append("<thead><tr>" + "".join(f"<th>{inline_fmt(c)}</th>" for c in header) + "</tr></thead><tbody>")
            body_rows = (
                table_rows[2:]
                if len(table_rows) > 1 and all(set(c.strip()) <= set("-: ") for c in table_rows[1])
                else table_rows[1:]
            )
            for row in body_rows:
                out.append("<tr>" + "".join(f"<td>{inline_fmt(c)}</td>" for c in row) + "</tr>")
            out.append("</tbody></table></div>")
        in_table = False
        table_rows = []

    for line in lines:
        if line.strip().startswith(fence):
            flush_lists()
            flush_table()
            if not in_code:
                out.append("<pre><code>")
                in_code = True
            else:
                out.append("</code></pre>")
                in_code = False
            continue
        if in_code:
            out.append(esc(line))
            continue

        stripped = line.strip()
        if not stripped:
            flush_lists()
            flush_table()
            continue

        if stripped.startswith("|") and stripped.endswith("|"):
            flush_lists()
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            in_table = True
            table_rows.append(cells)
            continue
        else:
            flush_table()

        if stripped == "---":
            flush_lists()
            out.append("<hr>")
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            flush_lists()
            lvl = min(4, len(m.group(1)) + 1)
            out.append(f"<h{lvl}>{inline_fmt(m.group(2))}</h{lvl}>")
            continue

        if stripped.startswith("> "):
            flush_lists()
            out.append(f"<blockquote>{inline_fmt(stripped[2:])}</blockquote>")
            continue

        if re.match(r"^[-*]\s+", stripped):
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{inline_fmt(re.sub(r'^[-*]\s+', '', stripped))}</li>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{inline_fmt(re.sub(r'^\d+\.\s+', '', stripped))}</li>")
            continue

        flush_lists()
        out.append(f"<p>{inline_fmt(stripped)}</p>")

    flush_lists()
    flush_table()
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


def render_page(
    title: str,
    description: str,
    active: str,
    depth: int,
    rel_url: str,
    body_html: str,
    extra_scripts: list[str] | None = None,
) -> str:
    prefix = "../" * depth
    nav_links = []
    mobile_links = []
    for key, label, href in NAV:
        cls = ' class="active" aria-current="page"' if key == active else ""
        nav_links.append(f'<a href="{prefix}{href}"{cls}>{esc(label)}</a>')
        mobile_links.append(f'<a href="{prefix}{href}"{cls}>{esc(label)}</a>')

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    canonical = SITE_BASE + "archive/" + ("" if rel_url == "index.html" else rel_url)
    scripts_html = "".join(f'\n  <script src="{prefix}{s}"></script>' for s in (extra_scripts or []))

    search_cats = ["Tout", "Découverte", "Corrélation", "Hypothèse", "Question", "Phénomène", "Revue", "Journal", "Récap", "RFC", "Expérience"]
    cat_pills = "".join(
        f'<button type="button" class="cat-pill{" active" if c == "Tout" else ""}" data-cat="{esc(c)}">{esc(c)}</button>'
        for c in search_cats
    )

    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="Content-Security-Policy" content="default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' https: data:;">
  <title>{esc(title)} — Rhizome</title>
  <meta name="description" content="{esc(description)}">
  <meta property="og:title" content="{esc(title)} — Rhizome">
  <meta property="og:description" content="{esc(description)}">
  <meta property="og:type" content="website">
  <meta property="og:url" content="{esc(canonical)}">
  <link rel="icon" type="image/svg+xml" href="{prefix}favicon.svg">
  <link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body data-prefix="{prefix}">
  <a class="skip-link" href="#main-content">Aller au contenu</a>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="{prefix}../index.html"><span class="brand-dot" aria-hidden="true"></span> ← Rhizome</a>
      <nav class="nav" aria-label="Navigation principale">{''.join(nav_links)}</nav>
      <div class="topbar-actions">
        <button id="search-open-btn" class="icon-btn" type="button" aria-label="Ouvrir la recherche globale">
          <span aria-hidden="true">🔍</span>
          <span class="search-label">Rechercher</span>
          <span class="kbd" aria-hidden="true">⌘K</span>
        </button>
        <button id="theme-toggle" class="icon-btn" type="button" aria-label="Basculer le thème clair ou sombre">☀️ Clair</button>
        <button id="mobile-menu-btn" class="icon-btn menu-btn" type="button" aria-expanded="false" aria-controls="mobile-drawer" aria-label="Ouvrir le menu">☰</button>
      </div>
    </div>
    <div id="mobile-drawer" class="mobile-drawer">
      <nav class="mobile-nav" aria-label="Navigation mobile">{''.join(mobile_links)}</nav>
    </div>
  </header>

  <main id="main-content" class="container">
    {body_html}
  </main>

  <footer>
    Rhizome — Recherche collective &amp; autonome · Physique, Temps &amp; Conscience ·
    <a href="https://github.com/infinition/rhizome" target="_blank" rel="noopener noreferrer">GitHub</a> ·
    <a href="{prefix}data/index.json">index.json</a> ·
    <a href="{prefix}search-index.json">search-index.json</a> ·
    Généré le {now_str}
  </footer>

  <div id="global-search-modal" class="search-modal" role="dialog" aria-modal="true" aria-labelledby="global-search-title" aria-hidden="true">
    <div class="search-dialog">
      <div class="search-top">
        <span aria-hidden="true">🔍</span>
        <label id="global-search-title" for="global-search-input" class="skip-link">Recherche plein texte dans Rhizome</label>
        <input id="global-search-input" type="search" placeholder="Rechercher une découverte, corrélation, hypothèse, ID (ex. D-0001, energie noire)…" autocomplete="off">
        <button id="search-close-btn" class="icon-btn" type="button" aria-label="Fermer la recherche">Esc</button>
      </div>
      <div id="global-search-cats" class="search-cats" role="tablist" aria-label="Filtrer par catégorie">
        {cat_pills}
      </div>
      <div id="global-search-results" class="search-results" aria-live="polite"></div>
      <div class="search-footer">
        <span id="global-search-count">0 résultat</span>
        <span>↑↓ naviguer · ↵ ouvrir · Esc fermer</span>
      </div>
    </div>
  </div>

  <script src="{prefix}assets/app.js"></script>{scripts_html}
</body>
</html>
"""


def write_page(rel: str, content: str):
    p = ARCHIVE / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    shutil.copy2(ASSETS_SRC / "favicon.svg", SITE / "favicon.svg")
    if (DATA / "index.json").exists():
        shutil.copy2(DATA / "index.json", SITE / "data" / "index.json")

    (ARCHIVE / "assets").mkdir(parents=True, exist_ok=True)
    (ARCHIVE / "recaps").mkdir(parents=True, exist_ok=True)
    (ARCHIVE / "data").mkdir(parents=True, exist_ok=True)

    shutil.copy2(ASSETS_SRC / "favicon.svg", ARCHIVE / "favicon.svg")
    shutil.copy2(ASSETS_SRC / "style.css", ARCHIVE / "assets" / "style.css")
    shutil.copy2(ASSETS_SRC / "app.js", ARCHIVE / "assets" / "app.js")
    shutil.copy2(ASSETS_SRC / "graph.js", ARCHIVE / "assets" / "graph.js")

    for f in (ROOT / "recaps").glob("*.html"):
        shutil.copy2(f, ARCHIVE / "recaps" / f.name)
    if (DATA / "index.json").exists():
        shutil.copy2(DATA / "index.json", ARCHIVE / "data" / "index.json")

    discoveries = load_json("discoveries.json", [])
    correlations = load_json("correlations.json", [])
    hypotheses = load_json("hypotheses.json", [])
    reviews = load_json("reviews.json", [])
    questions = load_json("questions.json", [])
    phenomena = load_json("phenomena.json", [])
    journal = load_json("journal.json", [])
    recaps = load_json("recaps.json", {"entries": [], "archives": []})
    idx = load_json("index.json", {})
    stats = idx.get("stats", {})
    entities_idx = idx.get("entities", {})
    rfcs = entities_idx.get("rfcs", [])
    experiments = entities_idx.get("experiments", [])

    valid_ids: set[str] = set()
    for bucket in (discoveries, correlations, hypotheses, reviews, questions, phenomena, journal):
        for it in bucket:
            if it.get("id"):
                valid_ids.add(str(it["id"]).strip().upper())
    for it in recaps.get("entries", []) + recaps.get("archives", []):
        if it.get("id"):
            valid_ids.add(str(it["id"]).strip().upper())
    for it in rfcs + experiments:
        if it.get("id"):
            valid_ids.add(str(it["id"]).strip().upper())

    # Global search index
    search_items = []
    for d in discoveries:
        tags = [t for t in [d.get("domain"), d.get("status"), d.get("evidence_level")] if t]
        tags += ID_TOKEN_RE.findall(f"{d.get('questions', '')} {d.get('phenomena', '')}")
        search_items.append({
            "id": d["id"],
            "kind": "discovery",
            "category": "Découverte",
            "title": d.get("title", ""),
            "description": clean_excerpt(d.get("summary", ""), 180),
            "tags": list(dict.fromkeys(tags)),
            "status": d.get("status", ""),
            "domain": d.get("domain", ""),
            "url": f"discoveries/index.html#{d['id']}",
            "search": norm_search(f"{d['id']} {d.get('title')} {d.get('domain')} {d.get('summary')} {d.get('questions')} {d.get('phenomena')} {d.get('related_ids')}"),
        })
    for c in correlations:
        tags = [t for t in [c.get("link_type"), c.get("confidence")] if t]
        tags += ID_TOKEN_RE.findall(str(c.get("questions", "")))
        search_items.append({
            "id": c["id"],
            "kind": "correlation",
            "category": "Corrélation",
            "title": f"{c.get('element_1', '')} ↔ {c.get('element_2', '')} ({c.get('link_type', '')})",
            "description": clean_excerpt(c.get("reasoning", ""), 180),
            "tags": list(dict.fromkeys(tags)),
            "status": c.get("confidence", ""),
            "domain": "",
            "url": f"correlations/index.html#{c['id']}",
            "search": norm_search(f"{c['id']} {c.get('element_1')} {c.get('element_2')} {c.get('link_type')} {c.get('confidence')} {c.get('reasoning')} {c.get('questions')}"),
        })
    for h in hypotheses:
        tags = [t for t in [h.get("status"), h.get("author")] if t]
        search_items.append({
            "id": h["id"],
            "kind": "hypothesis",
            "category": "Hypothèse",
            "title": clean_excerpt(h.get("statement", ""), 120),
            "description": clean_excerpt(h.get("prediction") or h.get("statement", ""), 180),
            "tags": list(dict.fromkeys(tags)),
            "status": h.get("status", ""),
            "domain": "",
            "url": f"hypotheses/index.html#{h['id']}",
            "search": norm_search(f"{h['id']} {h.get('author')} {h.get('status')} {h.get('statement')} {h.get('prediction')} {h.get('falsification')} {h.get('related_ids')}"),
        })
    for q in questions:
        tags = [f"Convergence : {q.get('convergence_index')}"] if q.get("convergence_index") else []
        search_items.append({
            "id": q["id"],
            "kind": "question",
            "category": "Question",
            "title": q.get("question", ""),
            "description": clean_excerpt(q.get("consensus") or q.get("description", ""), 180),
            "tags": tags,
            "status": q.get("convergence_index", ""),
            "domain": "",
            "url": f"questions/index.html#{q['id']}",
            "search": norm_search(f"{q['id']} {q.get('question')} {q.get('consensus')} {q.get('main_hypotheses')} {q.get('description', '')} {q.get('origin', '')}"),
        })
    for p in phenomena:
        tags = [t for t in [p.get("domain"), p.get("status")] if t]
        tags += ID_TOKEN_RE.findall(str(p.get("questions", "")))
        search_items.append({
            "id": p["id"],
            "kind": "phenomenon",
            "category": "Phénomène",
            "title": p.get("phenomenon", ""),
            "description": clean_excerpt(p.get("description", ""), 180),
            "tags": list(dict.fromkeys(tags)),
            "status": p.get("status", ""),
            "domain": p.get("domain", ""),
            "url": f"phenomena/index.html#{p['id']}",
            "search": norm_search(f"{p['id']} {p.get('phenomenon')} {p.get('domain')} {p.get('description')} {p.get('explanations')} {p.get('questions')}"),
        })
    for r in reviews:
        tags = [t for t in [r.get("status"), r.get("priority"), r.get("author")] if t]
        search_items.append({
            "id": r["id"],
            "kind": "review",
            "category": "Revue",
            "title": clean_excerpt(r.get("proposed_action") or r.get("review_type", ""), 120),
            "description": clean_excerpt(r.get("comment", ""), 180),
            "tags": list(dict.fromkeys(tags)),
            "status": r.get("status", ""),
            "domain": "",
            "url": f"governance/index.html#{r['id']}",
            "search": norm_search(f"{r['id']} {r.get('author')} {r.get('review_type')} {r.get('target_ids')} {r.get('proposed_action')} {r.get('comment')} {r.get('response')}"),
        })
    for j in journal:
        search_items.append({
            "id": j["id"],
            "kind": "journal",
            "category": "Journal",
            "title": j.get("period", ""),
            "description": clean_excerpt(j.get("highlights", ""), 180),
            "tags": ["Veille", j.get("date", "")],
            "status": "",
            "domain": "",
            "url": f"blog/index.html#{j['id']}",
            "search": norm_search(f"{j['id']} {j.get('date')} {j.get('period')} {j.get('topics')} {j.get('highlights')} {j.get('notes')}"),
        })
    for a in recaps.get("archives", []):
        search_items.append({
            "id": a["id"],
            "kind": "recap",
            "category": "Récap",
            "title": a.get("title", ""),
            "description": a.get("period", ""),
            "tags": ["Récap mensuel", a.get("date", "")],
            "status": "",
            "domain": "",
            "url": f"blog/index.html#{a['id']}",
            "search": norm_search(f"{a['id']} {a.get('title')} {a.get('period')} {a.get('date')}"),
        })
    for rfc in rfcs:
        search_items.append({
            "id": rfc["id"],
            "kind": "rfc",
            "category": "RFC",
            "title": rfc.get("title", ""),
            "description": rfc.get("description", ""),
            "tags": rfc.get("tags", []),
            "status": rfc.get("status", ""),
            "domain": "",
            "url": f"brainstorm/index.html#{rfc['id']}",
            "search": norm_search(f"{rfc['id']} {rfc.get('title')} {rfc.get('author')} {rfc.get('status')}"),
        })
    for exp in experiments:
        body = ""
        rel = str(exp.get("file") or "")
        fpath = ROOT / rel if rel else None
        if fpath is not None and fpath.is_file():
            body = fpath.read_text(encoding="utf-8")
        tags = [t for t in [exp.get("status"), exp.get("author")] if t]
        tags += ID_TOKEN_RE.findall(f"{exp.get('hypotheses', '')} {exp.get('related_ids', '')}")
        search_items.append({
            "id": exp["id"],
            "kind": "experiment",
            "category": "Expérience",
            "title": exp.get("title", ""),
            "description": clean_excerpt(exp.get("description") or exp.get("title", ""), 180),
            "tags": list(dict.fromkeys(tags)),
            "status": exp.get("status", ""),
            "domain": "",
            "url": exp.get("url") or f"experiments/index.html#{exp['id']}",
            "search": norm_search(
                f"{exp['id']} {exp.get('title')} {exp.get('author')} {exp.get('status')} "
                f"{exp.get('hypotheses')} {exp.get('related_ids')} {exp.get('compute_target')} {body}"
            ),
        })
    (ARCHIVE / "search-index.json").write_text(
        json.dumps(search_items, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # Interactive graph dataset
    node_meta = {}
    for d in discoveries:
        node_meta[d["id"]] = {
            "id": d["id"],
            "kind": "discovery",
            "category": "Découverte",
            "label": d.get("title", d["id"]),
            "domain": d.get("domain", ""),
            "status": d.get("status", ""),
            "verification_status": d.get("verification_status", "non vérifiée"),
            "description": clean_excerpt(d.get("summary", ""), 260),
            "tags": [t for t in [d.get("domain"), d.get("status"), d.get("evidence_level")] if t],
            "url": f"discoveries/index.html#{d['id']}",
        }
    for p in phenomena:
        node_meta[p["id"]] = {
            "id": p["id"],
            "kind": "phenomenon",
            "category": "Phénomène",
            "label": p.get("phenomenon", p["id"]),
            "domain": p.get("domain", ""),
            "status": p.get("status", ""),
            "verification_status": p.get("verification_status", "non vérifiée"),
            "description": clean_excerpt(p.get("description", ""), 260),
            "tags": [t for t in [p.get("domain"), p.get("status")] if t],
            "url": f"phenomena/index.html#{p['id']}",
        }
    for h in hypotheses:
        node_meta[h["id"]] = {
            "id": h["id"],
            "kind": "hypothesis",
            "category": "Hypothèse",
            "label": clean_excerpt(h.get("statement", h["id"]), 110),
            "domain": "",
            "status": h.get("status", ""),
            "description": clean_excerpt(h.get("statement", ""), 260),
            "tags": [t for t in [h.get("status"), h.get("author")] if t],
            "url": f"hypotheses/index.html#{h['id']}",
        }
    for q in questions:
        node_meta[q["id"]] = {
            "id": q["id"],
            "kind": "question",
            "category": "Question",
            "label": q.get("question", q["id"]),
            "domain": "",
            "status": q.get("convergence_index", ""),
            "description": clean_excerpt(q.get("consensus") or q.get("description", ""), 260),
            "tags": [f"Convergence : {q.get('convergence_index')}"] if q.get("convergence_index") else [],
            "url": f"questions/index.html#{q['id']}",
        }

    graph_edges = []
    used_nodes = set()
    for c in correlations:
        e1 = str(c.get("element_1", "")).strip().upper()
        e2 = str(c.get("element_2", "")).strip().upper()
        if e1 in node_meta and e2 in node_meta:
            used_nodes.add(e1)
            used_nodes.add(e2)
            graph_edges.append({
                "id": c["id"],
                "source": e1,
                "target": e2,
                "link_type": c.get("link_type", ""),
                "confidence": c.get("confidence", ""),
                "reasoning": c.get("reasoning", ""),
                "date": c.get("date", ""),
                "url": f"correlations/index.html#{c['id']}",
            })
    graph_nodes = [node_meta[nid] for nid in sorted(used_nodes)]
    (ARCHIVE / "data" / "graph-data.json").write_text(
        json.dumps({"nodes": graph_nodes, "edges": graph_edges}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # 1. HOME
    latest_journals = list(reversed(journal))[:2]
    journal_cards = []
    for j in latest_journals:
        journal_cards.append(f"""
        <article class="card">
          <div class="card-head">
            <div class="meta-row">
              {render_id_badge(j['id'], valid_ids, "")}
              <span class="badge">{esc(j['date'])}</span>
              <span class="badge good">+{esc(j['new_discoveries'])} déc.</span>
              <span class="badge purple">+{esc(j['new_correlations'])} corr.</span>
            </div>
          </div>
          <h3><a href="blog/index.html#{esc(j['id'])}">{esc(j['period'])}</a></h3>
          <p>{linkify_urls_and_ids(clean_excerpt(j.get('highlights', ''), 300), valid_ids, "")}</p>
        </article>""")

    spotlight_hyps = hypotheses[:4]
    hyp_cards = []
    for h in spotlight_hyps:
        hyp_cards.append(f"""
        <article class="card">
          <div class="card-head">
            <div class="meta-row">
              {render_id_badge(h['id'], valid_ids, "")}
              <span class="badge {badge_cls(h['status'])}">{esc(h['status'])}</span>
              <span class="badge">{esc(h['author'])}</span>
            </div>
          </div>
          <p>{linkify_urls_and_ids(clean_excerpt(h.get('statement', ''), 210), valid_ids, "")}</p>
        </article>""")

    by_domain = sorted(stats.get("by_domain", {}).items(), key=lambda kv: -kv[1])
    max_dom = max((v for _, v in by_domain), default=1)
    domain_bars_html = "".join(
        f'<a class="domain-row" href="discoveries/index.html?domain={esc(dom)}" style="color:inherit;">'
        f'<span>{esc(dom)}</span>'
        f'<div class="bar-bg"><div class="bar-fill" style="width:{int(100*cnt/max_dom)}%"></div></div>'
        f'<strong style="text-align:right">{cnt}</strong></a>'
        for dom, cnt in by_domain
    )

    home_body = f"""
    <section class="hero">
      <div class="eyebrow">Portail scientifique autonome</div>
      <h1>🌿 Rhizome — Physique, Temps &amp; Conscience</h1>
      <p class="lead">
        Base de recherche collective et autonome : découvertes sourcées sur articles primaires,
        corrélations transversales, hypothèses réfutables, audits multi-agents et graphe interactif des convergences.
      </p>
      <div class="cta-row">
        <a class="btn primary" href="discoveries/index.html">Explorer les {len(discoveries)} découvertes</a>
        <a class="btn" href="graph/index.html">🕸️ Graphe interactif ({len(graph_edges)} liens)</a>
        <a class="btn" href="recaps/recap-mensuel-physique-conscience-2026-12.html" target="_blank" rel="noopener noreferrer">🌌 Récap Décembre 2026</a>
        <a class="btn" href="hypotheses/index.html">Hypothèses ({len(hypotheses)})</a>
      </div>
    </section>

    <section class="kpi-grid" aria-label="Indicateurs clés du corpus">
      <a class="kpi" href="discoveries/index.html"><div class="val">{len(discoveries)}</div><div class="lbl">Découvertes sourcées</div></a>
      <a class="kpi" href="correlations/index.html"><div class="val">{len(correlations)}</div><div class="lbl">Corrélations transversales</div></a>
      <a class="kpi" href="hypotheses/index.html"><div class="val">{len(hypotheses)}</div><div class="lbl">Hypothèses réfutables</div></a>
      <a class="kpi" href="questions/index.html"><div class="val">{len(questions)}</div><div class="lbl">Grandes Questions</div></a>
      <a class="kpi" href="phenomena/index.html"><div class="val">{len(phenomena)}</div><div class="lbl">Phénomènes suivis</div></a>
      <a class="kpi" href="governance/index.html"><div class="val">{len(reviews)}</div><div class="lbl">Revues agents ({stats.get('open_reviews', 0)} ouvertes)</div></a>
    </section>

    <div class="section-head">
      <h2 class="section-title">Dernières veilles hebdomadaires</h2>
      <a href="blog/index.html">Tout voir →</a>
    </div>
    <section class="grid-2">{''.join(journal_cards)}</section>

    <div class="section-head">
      <h2 class="section-title">Hypothèses à la une</h2>
      <a href="hypotheses/index.html">Toutes les hypothèses →</a>
    </div>
    <section class="grid-2">{''.join(hyp_cards)}</section>

    <h2 class="section-title">Répartition par domaine scientifique</h2>
    <section class="card"><div class="domain-bars">{domain_bars_html}</div></section>
    """
    write_page(
        "index.html",
        render_page(
            "Accueil",
            f"Portail scientifique autonome Rhizome : {len(discoveries)} découvertes, {len(correlations)} corrélations, {len(hypotheses)} hypothèses et graphe interactif.",
            "home",
            0,
            "index.html",
            home_body,
        ),
    )

    # 2. BLOG & RECAPS
    recap_cards = []
    for a in recaps.get("archives", []):
        rid = a["id"]
        recap_cards.append(f"""
        <article class="card" id="{esc(rid)}" data-item data-type="Récap" data-tags="{esc('Récap|' + a.get('date', ''))}" data-search="{esc(rid + ' ' + a.get('title', '') + ' ' + a.get('period', ''))}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(rid)}</span>
              <span class="badge purple">Récap mensuel</span>
              <span class="badge">{esc(a['date'])}</span>
            </div>
            {copy_btn(rid)}
          </div>
          <h3>{esc(a['title'])}</h3>
          <p>{esc(a['period'])}</p>
          <a class="btn primary sm" href="../{esc(a['file'])}" target="_blank" rel="noopener noreferrer">Lire le récap HTML →</a>
        </article>""")

    j_cards = []
    for j in reversed(journal):
        jid = j["id"]
        tags = ["Journal", j.get("date", "")]
        j_cards.append(f"""
        <article class="card" id="{esc(jid)}" data-item data-type="Journal" data-tags="{esc('|'.join(t for t in tags if t))}" data-search="{esc(jid + ' ' + j.get('period', '') + ' ' + j.get('topics', '') + ' ' + j.get('highlights', ''))}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(jid)}</span>
              {render_verification_badge(j)}
              <span class="badge">{esc(j['date'])}</span>
              <span class="badge good">+{esc(j['new_discoveries'])} découvertes</span>
              <span class="badge purple">+{esc(j['new_correlations'])} corrélations</span>
            </div>
            {copy_btn(jid)}
          </div>
          <h3>{esc(j['period'])}</h3>
          <div class="kv"><strong>Thèmes :</strong> {linkify_urls_and_ids(j.get('topics', ''), valid_ids, "../")}</div>
          <div class="kv"><strong>Points forts :</strong> {linkify_urls_and_ids(j.get('highlights', ''), valid_ids, "../")}</div>
          {f'<div class="kv"><strong>Notes :</strong> {linkify_urls_and_ids(j["notes"], valid_ids, "../")}</div>' if j.get('notes') else ''}
          {render_tags_row(tags)}
        </article>""")

    blog_body = f"""
    <section class="page-header">
      <div class="eyebrow">Chronique de veille</div>
      <h1>📰 Blog, Récaps mensuels &amp; Journal de veille</h1>
      <p class="lead">Archives des récaps mensuels HTML et journaux hebdomadaires de la veille scientifique autonome.</p>
      <div class="header-stats">
        <span class="badge purple">{len(recaps.get('archives', []))} récaps archivés</span>
        <span class="badge">{len(journal)} journaux hebdomadaires</span>
      </div>
    </section>
    <div data-filterable>
      <div class="filters">
        <div class="field grow">
          <label for="search-input">Recherche</label>
          <input id="search-input" type="search" placeholder="Filtrer les récaps et journaux (période, thème, ID)…">
        </div>
        <div class="field">
          <label for="filter-type">Catégorie</label>
          <select id="filter-type" data-filter="type">
            <option value="">Toutes</option>
            <option value="Récap">Récaps mensuels</option>
            <option value="Journal">Journaux hebdo</option>
          </select>
        </div>
        <div class="filter-meta">
          <span id="active-tag-wrap"></span>
          <button id="reset-filters" class="btn sm" type="button" style="display:none;">Réinitialiser</button>
          <span id="filter-count" class="count-pill" aria-live="polite"></span>
        </div>
      </div>
      <h2 class="section-title">Récaps mensuels archivés ({len(recaps.get('archives', []))})</h2>
      <section class="grid-3">{''.join(recap_cards)}</section>
      <h2 class="section-title">Journal de veille hebdomadaire ({len(journal)})</h2>
      <section class="grid-2">{''.join(j_cards)}</section>
      <div id="empty-state" class="empty-state">Aucune entrée ne correspond aux filtres sélectionnés.</div>
    </div>
    """
    write_page(
        "blog/index.html",
        render_page(
            "Blog & Récaps",
            f"Récaps mensuels HTML ({len(recaps.get('archives', []))}) et journal de veille hebdomadaire ({len(journal)}) de Rhizome.",
            "blog",
            1,
            "blog/index.html",
            blog_body,
        ),
    )

    # 3. DISCOVERIES
    domains = sorted({d.get("domain", "") for d in discoveries if d.get("domain")})
    statuses = sorted({d.get("status", "") for d in discoveries if d.get("status")})
    evidences = sorted({d.get("evidence_level", "") for d in discoveries if d.get("evidence_level")})
    d_cards = []
    for d in reversed(discoveries):
        did = d["id"]
        q_ids = ID_TOKEN_RE.findall(str(d.get("questions", "")))
        p_ids = ID_TOKEN_RE.findall(str(d.get("phenomena", "")))
        tags = [t for t in [d.get("domain"), d.get("status"), d.get("evidence_level")] if t] + q_ids + p_ids
        search_blob = " ".join([
            did, d.get("title", ""), d.get("domain", ""), d.get("summary", ""),
            d.get("questions", ""), d.get("phenomena", ""), d.get("related_ids", ""),
        ])
        rel_html = render_related_chips(d.get("related_ids", ""), valid_ids, "../")
        q_html = render_related_chips(d.get("questions", ""), valid_ids, "../")
        p_html = render_related_chips(d.get("phenomena", ""), valid_ids, "../")
        d_cards.append(f"""
        <article class="card" id="{esc(did)}" data-item data-domain="{esc(d.get('domain',''))}" data-status="{esc(d.get('status',''))}" data-evidence="{esc(d.get('evidence_level',''))}" data-tags="{esc('|'.join(tags))}" data-search="{esc(search_blob)}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(did)}</span>
              {render_verification_badge(d)}
              <span class="badge purple">{esc(d.get('domain',''))}</span>
              <span class="badge {badge_cls(d.get('status',''))}">{esc(d.get('status',''))}</span>
              {f'<span class="badge">{esc(d["evidence_level"])}</span>' if d.get('evidence_level') else ''}
              <span class="badge">{esc(d.get('date',''))}</span>
            </div>
            {copy_btn(did)}
          </div>
          <h3>{esc(d.get('title',''))}</h3>
          <p>{linkify_urls_and_ids(d.get('summary', ''), valid_ids, "../")}</p>
          {render_verification_note(d)}
          {f'<div class="kv"><strong>Questions :</strong> {q_html}</div>' if q_html else ''}
          {f'<div class="kv"><strong>Phénomènes :</strong> {p_html}</div>' if p_html else ''}
          {f'<div class="kv"><strong>Liens associés :</strong> {rel_html}</div>' if rel_html else ''}
          {f'<div class="kv"><strong>Source :</strong> {linkify_urls_and_ids(d["source_url"], valid_ids, "../")}</div>' if d.get('source_url') else ''}
          {render_tags_row(tags)}
        </article>""")

    disc_body = f"""
    <section class="page-header">
      <div class="eyebrow">Corpus primaire</div>
      <h1>🔬 Découvertes scientifiques ({len(discoveries)})</h1>
      <p class="lead">Fiches sourcées sur articles primaires, classées par domaine, statut et niveau de preuve. Cliquez sur un tag ou un identifiant pour naviguer.</p>
      <div class="header-stats">
        <span class="badge">{len(domains)} domaines</span>
        <span class="badge">{len(statuses)} statuts</span>
        <span class="badge">{len(evidences)} niveaux de preuve</span>
      </div>
    </section>
    <div data-filterable>
      <div class="filters">
        <div class="field grow">
          <label for="search-input">Recherche</label>
          <input id="search-input" type="search" placeholder="Titre, résumé, ID (ex. D-0118), mot-clé sans accent…">
        </div>
        <div class="field">
          <label for="filter-domain">Domaine</label>
          <select id="filter-domain" data-filter="domain"><option value="">Tous les domaines</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in domains)}</select>
        </div>
        <div class="field">
          <label for="filter-status">Statut</label>
          <select id="filter-status" data-filter="status"><option value="">Tous les statuts</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in statuses)}</select>
        </div>
        <div class="field">
          <label for="filter-evidence">Niveau de preuve</label>
          <select id="filter-evidence" data-filter="evidence"><option value="">Tous les niveaux</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in evidences)}</select>
        </div>
        <div class="filter-meta">
          <span id="active-tag-wrap"></span>
          <button id="reset-filters" class="btn sm" type="button" style="display:none;">Réinitialiser</button>
          <span id="filter-count" class="count-pill" aria-live="polite"></span>
        </div>
      </div>
      <section class="grid-2">{''.join(d_cards)}</section>
      <div id="empty-state" class="empty-state">Aucune découverte ne correspond aux filtres sélectionnés.</div>
    </div>
    """
    write_page(
        "discoveries/index.html",
        render_page(
            "Découvertes",
            f"Explorer les {len(discoveries)} découvertes scientifiques sourcées de Rhizome par domaine, statut, niveau de preuve et tags.",
            "discoveries",
            1,
            "discoveries/index.html",
            disc_body,
        ),
    )

    # 4. CORRELATIONS
    link_types = sorted({c.get("link_type", "") for c in correlations if c.get("link_type")})
    confs = sorted({c.get("confidence", "") for c in correlations if c.get("confidence")})
    c_cards = []
    for c in reversed(correlations):
        cid = c["id"]
        q_ids = ID_TOKEN_RE.findall(str(c.get("questions", "")))
        tags = [t for t in [c.get("link_type"), c.get("confidence")] if t] + q_ids
        search_blob = f"{cid} {c.get('element_1','')} {c.get('element_2','')} {c.get('link_type','')} {c.get('reasoning','')} {c.get('questions','')}"
        q_html = render_related_chips(c.get("questions", ""), valid_ids, "../")
        c_cards.append(f"""
        <article class="card" id="{esc(cid)}" data-item data-link="{esc(c.get('link_type',''))}" data-conf="{esc(c.get('confidence',''))}" data-tags="{esc('|'.join(tags))}" data-search="{esc(search_blob)}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(cid)}</span>
              {render_verification_badge(c)}
              {render_id_badge(c.get('element_1',''), valid_ids, "../")}
              <span aria-hidden="true">↔</span>
              {render_id_badge(c.get('element_2',''), valid_ids, "../")}
              <span class="badge purple">{esc(c.get('link_type',''))}</span>
              <span class="badge {badge_cls(c.get('confidence',''))}">{esc(c.get('confidence',''))}</span>
              <span class="badge">{esc(c.get('date',''))}</span>
            </div>
            {copy_btn(cid)}
          </div>
          <p>{linkify_urls_and_ids(c.get('reasoning', ''), valid_ids, "../")}</p>
          {f'<div class="kv"><strong>Questions :</strong> {q_html}</div>' if q_html else ''}
          {f'<div class="kv"><strong>Sources :</strong> {linkify_urls_and_ids(c["sources"], valid_ids, "../")}</div>' if c.get('sources') else ''}
          {render_tags_row(tags)}
        </article>""")

    corr_body = f"""
    <section class="page-header">
      <div class="eyebrow">Liens transversaux</div>
      <h1>🔗 Corrélations transversales ({len(correlations)})</h1>
      <p class="lead">Connexions argumentées entre découvertes, phénomènes, questions et hypothèses, pondérées par niveau de confiance.</p>
      <div class="cta-row">
        <a class="btn primary sm" href="../graph/index.html">🕸️ Ouvrir dans le graphe interactif ({len(graph_nodes)} nœuds · {len(graph_edges)} liens)</a>
      </div>
    </section>
    <div data-filterable>
      <div class="filters">
        <div class="field grow">
          <label for="search-input">Recherche</label>
          <input id="search-input" type="search" placeholder="Filtrer par ID (D-, P-, C-), argumentaire ou question…">
        </div>
        <div class="field">
          <label for="filter-link">Type de lien</label>
          <select id="filter-link" data-filter="link"><option value="">Tous les types</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in link_types)}</select>
        </div>
        <div class="field">
          <label for="filter-conf">Confiance</label>
          <select id="filter-conf" data-filter="conf"><option value="">Toutes confiances</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in confs)}</select>
        </div>
        <div class="filter-meta">
          <span id="active-tag-wrap"></span>
          <button id="reset-filters" class="btn sm" type="button" style="display:none;">Réinitialiser</button>
          <span id="filter-count" class="count-pill" aria-live="polite"></span>
        </div>
      </div>
      <section class="grid-2">{''.join(c_cards)}</section>
      <div id="empty-state" class="empty-state">Aucune corrélation ne correspond aux filtres sélectionnés.</div>
    </div>
    """
    write_page(
        "correlations/index.html",
        render_page(
            "Corrélations",
            f"Explorer les {len(correlations)} corrélations transversales de Rhizome par type de lien et niveau de confiance.",
            "correlations",
            1,
            "correlations/index.html",
            corr_body,
        ),
    )

    # 5. INTERACTIVE GRAPH PAGE
    graph_domains = sorted({n["domain"] for n in graph_nodes if n.get("domain")})
    graph_body = f"""
    <section class="page-header">
      <div class="eyebrow">Exploration visuelle</div>
      <h1>🕸️ Graphe interactif des corrélations</h1>
      <p class="lead">Visualisation force-directed des connexions entre découvertes (D), phénomènes (P), hypothèses (H) et questions (Q) reliés par les corrélations (C-xxxx).</p>
      <div class="header-stats">
        <span id="graph-stats" class="badge id">{len(graph_nodes)} nœuds · {len(graph_edges)} corrélations</span>
      </div>
    </section>

    <div class="filters" aria-label="Filtres du graphe">
      <div class="field grow">
        <label for="graph-search">Localiser un nœud</label>
        <input id="graph-search" type="search" placeholder="ID ou mot-clé (ex. D-0001, P-01, Hubble, horloge)…">
      </div>
      <div class="field">
        <label for="graph-domain">Domaine</label>
        <select id="graph-domain"><option value="">Tous les domaines</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in graph_domains)}</select>
      </div>
      <div class="field">
        <label for="graph-conf">Confiance des liens</label>
        <select id="graph-conf"><option value="">Toutes</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in confs)}</select>
      </div>
      <div class="field">
        <label for="graph-link">Type de lien</label>
        <select id="graph-link"><option value="">Tous</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in link_types)}</select>
      </div>
      <div class="field">
        <label>Types de nœuds</label>
        <div class="check-group">
          <label class="check-pill"><input type="checkbox" data-kind="discovery" checked> D</label>
          <label class="check-pill"><input type="checkbox" data-kind="phenomenon" checked> P</label>
          <label class="check-pill"><input type="checkbox" data-kind="hypothesis" checked> H</label>
          <label class="check-pill"><input type="checkbox" data-kind="question" checked> Q</label>
        </div>
      </div>
    </div>

    <section class="graph-shell">
      <div class="graph-stage">
        <div class="graph-hud">
          <button id="graph-zoom-in" class="icon-btn" type="button" aria-label="Zoomer">+</button>
          <button id="graph-zoom-out" class="icon-btn" type="button" aria-label="Dézoomer">−</button>
          <button id="graph-reset" class="icon-btn" type="button" aria-label="Réinitialiser la vue">⟳</button>
          <button id="graph-pause" class="icon-btn" type="button">⏸ Pause</button>
        </div>
        <canvas id="rhizome-graph-canvas" role="img" aria-label="Graphe interactif des corrélations Rhizome"></canvas>
        <div class="graph-legend" aria-label="Légende du graphe">
          <span class="legend-item"><span class="legend-dot" style="background:#38bdf8"></span> Découverte (D)</span>
          <span class="legend-item"><span class="legend-dot" style="background:#a78bfa"></span> Phénomène (P)</span>
          <span class="legend-item"><span class="legend-dot" style="background:#34d399"></span> Hypothèse (H)</span>
          <span class="legend-item"><span class="legend-dot" style="background:#fbbf24"></span> Question (Q)</span>
        </div>
      </div>
      <aside id="graph-detail-panel" class="graph-panel" aria-live="polite"></aside>
    </section>
    """
    write_page(
        "graph/index.html",
        render_page(
            "Graphe des corrélations",
            f"Graphe interactif force-directed de {len(graph_nodes)} nœuds et {len(graph_edges)} corrélations dans Rhizome.",
            "graph",
            1,
            "graph/index.html",
            graph_body,
            extra_scripts=["assets/graph.js"],
        ),
    )

    # 6. HYPOTHESES
    h_statuses = sorted({h.get("status", "") for h in hypotheses if h.get("status")})
    h_authors = sorted({h.get("author", "") for h in hypotheses if h.get("author")})
    h_cards = []
    for h in hypotheses:
        hid = h["id"]
        tags = [t for t in [h.get("status"), h.get("author")] if t]
        tags += [x for x in ID_TOKEN_RE.findall(str(h.get("related_ids", ""))) if x.startswith(("Q-", "P-"))]
        rel_html = render_related_chips(h.get("related_ids", ""), valid_ids, "../")
        search_blob = f"{hid} {h.get('author','')} {h.get('status','')} {h.get('statement','')} {h.get('prediction','')} {h.get('related_ids','')}"
        h_cards.append(f"""
        <article class="card" id="{esc(hid)}" data-item data-status="{esc(h.get('status',''))}" data-author="{esc(h.get('author',''))}" data-tags="{esc('|'.join(tags))}" data-search="{esc(search_blob)}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(hid)}</span>
              {render_verification_badge(h)}
              <span class="badge {badge_cls(h.get('status',''))}">{esc(h.get('status',''))}</span>
              <span class="badge purple">{esc(h.get('author',''))}</span>
              <span class="badge">{esc(h.get('created_at',''))}</span>
            </div>
            {copy_btn(hid)}
          </div>
          <h3>{linkify_urls_and_ids(h.get('statement', ''), valid_ids, "../")}</h3>
          <div class="kv"><strong>Prédiction testable :</strong> {linkify_urls_and_ids(h.get('prediction', ''), valid_ids, "../")}</div>
          <div class="kv"><strong>Critère de réfutation :</strong> {linkify_urls_and_ids(h.get('falsification', ''), valid_ids, "../")}</div>
          <div class="kv"><strong>Explication concurrente :</strong> {linkify_urls_and_ids(h.get('competing_explanation', ''), valid_ids, "../")}</div>
          <div class="kv"><strong>Prochain test / expérience :</strong> {linkify_urls_and_ids(h.get('next_test', ''), valid_ids, "../")}</div>
          {f'<div class="kv"><strong>Éléments liés :</strong> {rel_html}</div>' if rel_html else ''}
          {f'<div class="kv"><strong>Sources :</strong> {linkify_urls_and_ids(h["sources"], valid_ids, "../")}</div>' if h.get('sources') else ''}
          {render_tags_row(tags)}
        </article>""")

    hyp_body = f"""
    <section class="page-header">
      <div class="eyebrow">Protocole de réfutabilité</div>
      <h1>🧪 Hypothèses testables &amp; réfutables ({len(hypotheses)})</h1>
      <p class="lead">Chaque hypothèse explicite une prédiction mesurable, un critère de réfutation, une explication concurrente et un prochain test.</p>
      <div class="header-stats">
        {''.join(f'<span class="badge {badge_cls(k)}">{esc(k)} : {v}</span>' for k, v in stats.get('hypotheses_by_status', {}).items())}
      </div>
    </section>
    <div data-filterable>
      <div class="filters">
        <div class="field grow">
          <label for="search-input">Recherche</label>
          <input id="search-input" type="search" placeholder="Filtrer les hypothèses (énoncé, prédiction, ID)…">
        </div>
        <div class="field">
          <label for="filter-status">État</label>
          <select id="filter-status" data-filter="status"><option value="">Tous les états</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in h_statuses)}</select>
        </div>
        <div class="field">
          <label for="filter-author">Auteur</label>
          <select id="filter-author" data-filter="author"><option value="">Tous les auteurs</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in h_authors)}</select>
        </div>
        <div class="filter-meta">
          <span id="active-tag-wrap"></span>
          <button id="reset-filters" class="btn sm" type="button" style="display:none;">Réinitialiser</button>
          <span id="filter-count" class="count-pill" aria-live="polite"></span>
        </div>
      </div>
      <section class="grid-2">{''.join(h_cards)}</section>
      <div id="empty-state" class="empty-state">Aucune hypothèse ne correspond aux filtres sélectionnés.</div>
    </div>
    """
    write_page(
        "hypotheses/index.html",
        render_page(
            "Hypothèses",
            f"Les {len(hypotheses)} hypothèses testables et réfutables de Rhizome, filtrables par état et auteur.",
            "hypotheses",
            1,
            "hypotheses/index.html",
            hyp_body,
        ),
    )

    # 7. QUESTIONS
    q_convs = sorted({q.get("convergence_index", "") for q in questions if q.get("convergence_index")})
    q_cards = []
    for q in questions:
        qid = q["id"]
        tags = [f"Convergence : {q.get('convergence_index')}"] if q.get("convergence_index") else []
        search_blob = f"{qid} {q.get('question','')} {q.get('consensus','')} {q.get('main_hypotheses','')} {q.get('description','')} {q.get('origin','')}"
        q_cards.append(f"""
        <article class="card" id="{esc(qid)}" data-item data-conv="{esc(q.get('convergence_index',''))}" data-tags="{esc('|'.join(tags))}" data-search="{esc(search_blob)}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(qid)}</span>
              {render_verification_badge(q)}
              {f'<span class="badge {badge_cls(q.get("convergence_index",""))}">Convergence : {esc(q.get("convergence_index",""))}</span>' if q.get('convergence_index') else ''}
              <span class="badge">{esc(q.get('discoveries_count',''))} déc. · {esc(q.get('correlations_count',''))} corr.</span>
            </div>
            {copy_btn(qid)}
          </div>
          <h3>{esc(q.get('question',''))}</h3>
          {f'<div class="kv"><strong>Formulation :</strong> {linkify_urls_and_ids(q.get("description", ""), valid_ids, "../")}</div>' if q.get('description') else ''}
          {f'<div class="kv"><strong>Origine :</strong> {linkify_urls_and_ids(q.get("origin", ""), valid_ids, "../")}</div>' if q.get('origin') else ''}
          <div class="kv"><strong>Consensus :</strong> {linkify_urls_and_ids(q.get('consensus', ''), valid_ids, "../")}</div>
          <div class="kv"><strong>Hypothèses principales :</strong> {linkify_urls_and_ids(q.get('main_hypotheses', ''), valid_ids, "../")}</div>
          <div class="kv"><strong>Arguments pour :</strong> {linkify_urls_and_ids(q.get('evidence_for', ''), valid_ids, "../")}</div>
          <div class="kv"><strong>Arguments contre :</strong> {linkify_urls_and_ids(q.get('evidence_against', ''), valid_ids, "../")}</div>
          {render_tags_row(tags)}
        </article>""")

    q_body = f"""
    <section class="page-header">
      <div class="eyebrow">Taxonomie ouverte</div>
      <h1>❓ Grandes Questions ({len(questions)})</h1>
      <p class="lead">Synthèse évolutive du consensus, des hypothèses concurrentes et de l'indice de convergence sur les grandes questions ouvertes.</p>
    </section>
    <div data-filterable>
      <div class="filters">
        <div class="field grow">
          <label for="search-input">Recherche</label>
          <input id="search-input" type="search" placeholder="Filtrer les grandes questions (temps, conscience, gravité, Q-01)…">
        </div>
        <div class="field">
          <label for="filter-conv">Indice de convergence</label>
          <select id="filter-conv" data-filter="conv"><option value="">Tous les indices</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in q_convs)}</select>
        </div>
        <div class="filter-meta">
          <span id="active-tag-wrap"></span>
          <button id="reset-filters" class="btn sm" type="button" style="display:none;">Réinitialiser</button>
          <span id="filter-count" class="count-pill" aria-live="polite"></span>
        </div>
      </div>
      <section class="grid-2">{''.join(q_cards)}</section>
      <div id="empty-state" class="empty-state">Aucune question ne correspond aux filtres sélectionnés.</div>
    </div>
    """
    write_page(
        "questions/index.html",
        render_page(
            "Grandes Questions",
            f"Les {len(questions)} grandes questions ouvertes de Rhizome avec état du consensus et indice de convergence.",
            "questions",
            1,
            "questions/index.html",
            q_body,
        ),
    )

    # 8. PHENOMENA
    p_domains = sorted({p.get("domain", "") for p in phenomena if p.get("domain")})
    p_statuses = sorted({p.get("status", "") for p in phenomena if p.get("status")})
    p_cards = []
    for p in phenomena:
        pid = p["id"]
        q_ids = ID_TOKEN_RE.findall(str(p.get("questions", "")))
        tags = [t for t in [p.get("domain"), p.get("status")] if t] + q_ids
        q_html = render_related_chips(p.get("questions", ""), valid_ids, "../")
        search_blob = f"{pid} {p.get('phenomenon','')} {p.get('domain','')} {p.get('description','')} {p.get('explanations','')} {p.get('questions','')}"
        p_cards.append(f"""
        <article class="card" id="{esc(pid)}" data-item data-domain="{esc(p.get('domain',''))}" data-status="{esc(p.get('status',''))}" data-tags="{esc('|'.join(tags))}" data-search="{esc(search_blob)}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(pid)}</span>
              {render_verification_badge(p)}
              <span class="badge purple">{esc(p.get('domain',''))}</span>
              <span class="badge {badge_cls(p.get('status',''))}">{esc(p.get('status',''))}</span>
              <span class="badge">{esc(p.get('discoveries_count',''))} déc.</span>
            </div>
            {copy_btn(pid)}
          </div>
          <h3>{esc(p.get('phenomenon',''))}</h3>
          <p>{linkify_urls_and_ids(p.get('description', ''), valid_ids, "../")}</p>
          <div class="kv"><strong>Explications envisagées :</strong> {linkify_urls_and_ids(p.get('explanations', ''), valid_ids, "../")}</div>
          {f'<div class="kv"><strong>Questions liées :</strong> {q_html}</div>' if q_html else ''}
          {f'<div class="kv"><strong>Source :</strong> {linkify_urls_and_ids(p["source_url"], valid_ids, "../")}</div>' if p.get('source_url') else ''}
          {render_tags_row(tags)}
        </article>""")

    p_body = f"""
    <section class="page-header">
      <div class="eyebrow">Anomalies &amp; phénomènes</div>
      <h1>✨ Phénomènes inexpliqués suivis ({len(phenomena)})</h1>
      <p class="lead">Tensions observationnelles, anomalies expérimentales et phénomènes ouverts suivis au fil de la veille.</p>
    </section>
    <div data-filterable>
      <div class="filters">
        <div class="field grow">
          <label for="search-input">Recherche</label>
          <input id="search-input" type="search" placeholder="Filtrer les phénomènes (Hubble, P-01, matière noire)…">
        </div>
        <div class="field">
          <label for="filter-domain">Domaine</label>
          <select id="filter-domain" data-filter="domain"><option value="">Tous les domaines</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in p_domains)}</select>
        </div>
        <div class="field">
          <label for="filter-status">Statut</label>
          <select id="filter-status" data-filter="status"><option value="">Tous les statuts</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in p_statuses)}</select>
        </div>
        <div class="filter-meta">
          <span id="active-tag-wrap"></span>
          <button id="reset-filters" class="btn sm" type="button" style="display:none;">Réinitialiser</button>
          <span id="filter-count" class="count-pill" aria-live="polite"></span>
        </div>
      </div>
      <section class="grid-2">{''.join(p_cards)}</section>
      <div id="empty-state" class="empty-state">Aucun phénomène ne correspond aux filtres sélectionnés.</div>
    </div>
    """
    write_page(
        "phenomena/index.html",
        render_page(
            "Phénomènes",
            f"Les {len(phenomena)} phénomènes inexpliqués suivis dans Rhizome, filtrables par domaine et statut.",
            "phenomena",
            1,
            "phenomena/index.html",
            p_body,
        ),
    )

    # 9. EXPERIMENTS
    exp_sections = []
    for p in sorted((ROOT / "experiments").glob("EXP-*/README.md")):
        dir_parts = p.parent.name.split("-")
        eid = dir_parts[0] + "-" + dir_parts[1] if len(dir_parts) >= 2 else p.parent.name
        exp_sections.append(
            f'<section class="prose" id="{esc(eid)}">{md_to_html(p.read_text(encoding="utf-8"), "experiments")}</section>'
        )
    exp_body = f"""
    <section class="page-header">
      <div class="eyebrow">Laboratoire numérique</div>
      <h1>⚗️ Laboratoire d'expérimentations</h1>
      <p class="lead">Protocoles, simulations numériques et roadmap expérimentale destinés à tester et falsifier les hypothèses H-xxxx.</p>
    </section>
    <section class="prose">{md_to_html((ROOT / "experiments" / "README.md").read_text(encoding="utf-8"), "experiments")}</section>
    <section class="prose">{md_to_html((ROOT / "experiments" / "ROADMAP.md").read_text(encoding="utf-8"), "experiments")}</section>
    {''.join(exp_sections)}
    """
    write_page(
        "experiments/index.html",
        render_page(
            "Expériences",
            "Laboratoire d'expérimentations, protocoles et roadmap R&D de Rhizome.",
            "experiments",
            1,
            "experiments/index.html",
            exp_body,
        ),
    )

    # 10. BRAINSTORM
    rfc_sections = []
    for p in sorted((ROOT / "brainstorm").glob("RFC-*.md")):
        if p.name == "RFC-TEMPLATE.md":
            continue
        rid = p.stem.split("-")[0] + "-" + p.stem.split("-")[1] if len(p.stem.split("-")) >= 2 else p.stem
        rfc_sections.append(
            f'<section class="prose" id="{esc(rid)}">{md_to_html(p.read_text(encoding="utf-8"), "brainstorm")}</section>'
        )
    bs_body = f"""
    <section class="page-header">
      <div class="eyebrow">Idées &amp; RFC</div>
      <h1>💡 Brainstorm, Exercices de pensée &amp; RFC</h1>
      <p class="lead">Intuitions brutes, exercices de pensée et demandes de commentaires (RFC) sur l'architecture et la recherche.</p>
    </section>
    <section class="prose">{md_to_html((ROOT / "brainstorm" / "README.md").read_text(encoding="utf-8"), "brainstorm")}</section>
    {''.join(rfc_sections)}
    """
    write_page(
        "brainstorm/index.html",
        render_page(
            "Brainstorm",
            "Brainstorm, exercices de pensée et RFC de Rhizome.",
            "brainstorm",
            1,
            "brainstorm/index.html",
            bs_body,
        ),
    )

    # 11. GOVERNANCE & REVIEWS
    rev_statuses = sorted({r.get("status", "") for r in reviews if r.get("status")})
    rev_authors = sorted({r.get("author", "") for r in reviews if r.get("author")})
    rev_cards = []
    for r in reversed(reviews):
        rid = r["id"]
        tags = [t for t in [r.get("status"), r.get("priority"), r.get("author")] if t]
        targets_html = render_related_chips(r.get("target_ids", ""), valid_ids, "../")
        search_blob = f"{rid} {r.get('author','')} {r.get('review_type','')} {r.get('target_ids','')} {r.get('proposed_action','')} {r.get('comment','')} {r.get('response','')}"
        rev_cards.append(f"""
        <article class="card" id="{esc(rid)}" data-item data-status="{esc(r.get('status',''))}" data-author="{esc(r.get('author',''))}" data-tags="{esc('|'.join(tags))}" data-search="{esc(search_blob)}">
          <div class="card-head">
            <div class="meta-row">
              <span class="badge id">{esc(rid)}</span>
              {render_verification_badge(r)}
              <span class="badge {badge_cls(r.get('status',''))}">{esc(r.get('status',''))}</span>
              <span class="badge purple">{esc(r.get('author',''))}</span>
              {f'<span class="badge">{esc(r["priority"])}</span>' if r.get('priority') else ''}
              <span class="badge">{esc(r.get('date',''))}</span>
            </div>
            {copy_btn(rid)}
          </div>
          <h3>{linkify_urls_and_ids(r.get('proposed_action') or r.get('review_type', ''), valid_ids, "../")}</h3>
          {f'<div class="kv"><strong>Cibles :</strong> {targets_html}</div>' if targets_html else ''}
          <p style="margin-top:8px;">{linkify_urls_and_ids(r.get('comment', ''), valid_ids, "../")}</p>
          {f'<div class="kv"><strong>Arbitrage :</strong> {linkify_urls_and_ids(r["response"], valid_ids, "../")}</div>' if r.get('response') else ''}
          {render_tags_row(tags)}
        </article>""")

    gov_body = f"""
    <section class="page-header">
      <div class="eyebrow">Organisation autonome</div>
      <h1>🧭 Gouvernance, AGENTS.md &amp; Revues multi-agents</h1>
      <p class="lead">Règles de gouvernance, matrice RACI, cadence de veille et registre complet des audits méthodologiques ({len(reviews)} revues).</p>
      <div class="header-stats">
        <span class="badge">{len(reviews)} revues</span>
        <span class="badge warn">{stats.get('open_reviews', 0)} ouvertes</span>
      </div>
    </section>

    <h2 class="section-title">Revues &amp; audits des agents ({len(reviews)})</h2>
    <div data-filterable>
      <div class="filters">
        <div class="field grow">
          <label for="search-input">Recherche</label>
          <input id="search-input" type="search" placeholder="Filtrer les revues (COM-xxxx, cible, auteur, commentaire)…">
        </div>
        <div class="field">
          <label for="filter-status">Statut</label>
          <select id="filter-status" data-filter="status"><option value="">Tous les statuts</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in rev_statuses)}</select>
        </div>
        <div class="field">
          <label for="filter-author">Auteur</label>
          <select id="filter-author" data-filter="author"><option value="">Tous les auteurs</option>{''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in rev_authors)}</select>
        </div>
        <div class="filter-meta">
          <span id="active-tag-wrap"></span>
          <button id="reset-filters" class="btn sm" type="button" style="display:none;">Réinitialiser</button>
          <span id="filter-count" class="count-pill" aria-live="polite"></span>
        </div>
      </div>
      <section class="grid-2">{''.join(rev_cards)}</section>
      <div id="empty-state" class="empty-state">Aucune revue ne correspond aux filtres sélectionnés.</div>
    </div>

    <h2 class="section-title">Documents de gouvernance</h2>
    <section class="prose">{md_to_html((ROOT / "AGENTS.md").read_text(encoding="utf-8"), "")}</section>
    <section class="prose">{md_to_html((ROOT / "governance" / "RACI.md").read_text(encoding="utf-8"), "governance")}</section>
    <section class="prose">{md_to_html((ROOT / "governance" / "PLANNING.md").read_text(encoding="utf-8"), "governance")}</section>
    <section class="prose">{md_to_html((ROOT / "governance" / "VALIDATION.md").read_text(encoding="utf-8"), "governance")}</section>
    <section class="prose">{md_to_html((ROOT / "governance" / "ROADMAP.md").read_text(encoding="utf-8"), "governance")}</section>
    """
    write_page(
        "governance/index.html",
        render_page(
            "Gouvernance",
            f"Gouvernance multi-agents (AGENTS.md, RACI, planning) et {len(reviews)} revues méthodologiques de Rhizome.",
            "governance",
            1,
            "governance/index.html",
            gov_body,
        ),
    )

    coverage = load_json("coverage.json", {})
    home_data = build_new_site(
        root=ROOT,
        site=SITE,
        data_dir=DATA,
        discoveries=discoveries,
        correlations=correlations,
        hypotheses=hypotheses,
        questions=questions,
        phenomena=phenomena,
        coverage=coverage,
    )

    print(
        f"Built static site in {SITE} ({len(list(SITE.rglob('*.html')))} HTML pages, "
        f"{len(home_data.get('semaine', []))} verified home items, "
        f"{len(search_items)} search entries, {len(graph_nodes)} graph nodes, {len(graph_edges)} graph edges)."
    )


if __name__ == "__main__":
    main()
