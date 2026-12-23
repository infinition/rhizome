#!/usr/bin/env python3
"""Generate the static scientific portal & blog for Rhizome into site/."""
import html
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE = ROOT / "site"

def load_json(name: str, default):
    p = DATA / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default

def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)

def linkify_urls(text: str) -> str:
    s = esc(text)
    def repl(m):
        url = m.group(0)
        return f'<a href="{url}" target="_blank" rel="noopener noreferrer">{url}</a>'
    return re.sub(r"https?://[^\s<>&\)\]]+", repl, s)

def md_to_html(md_text: str) -> str:
    """Minimal, clean Markdown-to-HTML renderer (headings, tables, lists, code, blockquotes, links, bold/code)."""
    # Strip YAML frontmatter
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

    def inline_fmt(txt: str) -> str:
        t = esc(txt)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)
        t = re.sub(r"\[([^\]]+)\]\(([^\)]+)\)", r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', t)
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
            for row in table_rows[2:] if len(table_rows) > 1 and all(set(c.strip()) <= set("-: ") for c in table_rows[1]) else table_rows[1:]:
                out.append("<tr>" + "".join(f"<td>{inline_fmt(c)}</td>" for c in row) + "</tr>")
            out.append("</tbody></table></div>")
        in_table = False
        table_rows = []

    for line in lines:
        if line.strip().startswith("```"):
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
            lvl = len(m.group(1))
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
            item = re.sub(r"^[-*]\s+", "", stripped)
            item = item.replace("[x] ", "✓ ").replace("[ ] ", "☐ ")
            out.append(f"<li>{inline_fmt(item)}</li>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            item = re.sub(r"^\d+\.\s+", "", stripped)
            out.append(f"<li>{inline_fmt(item)}</li>")
            continue

        flush_lists()
        out.append(f"<p>{inline_fmt(stripped)}</p>")

    flush_lists()
    flush_table()
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)

CSS = """
:root {
  --bg: #080d1a;
  --bg-elev: #10182b;
  --bg-card: #131d35;
  --border: rgba(148, 163, 184, 0.16);
  --text: #e6edf7;
  --muted: #94a3b8;
  --accent: #38bdf8;
  --accent-2: #a78bfa;
  --good: #34d399;
  --warn: #fbbf24;
  --bad: #f87171;
  --shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
}
[data-theme="light"] {
  --bg: #f5f7fb;
  --bg-elev: #ffffff;
  --bg-card: #ffffff;
  --border: rgba(15, 23, 42, 0.11);
  --text: #0f172a;
  --muted: #475569;
  --accent: #0284c7;
  --accent-2: #7c3aed;
  --good: #059669;
  --warn: #d97706;
  --bad: #dc2626;
  --shadow: 0 8px 24px rgba(15, 23, 42, 0.08);
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
header.topbar {
  position: sticky; top: 0; z-index: 50;
  background: color-mix(in srgb, var(--bg-elev) 88%, transparent);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
}
.topbar-inner {
  max-width: 1260px; margin: 0 auto; padding: 0.75rem 1.25rem;
  display: flex; align-items: center; justify-content: space-between; gap: 1rem; flex-wrap: wrap;
}
.brand { display: flex; align-items: center; gap: 0.55rem; font-weight: 700; font-size: 1.05rem; color: var(--text); letter-spacing: -0.01em; }
.brand span.dot { width: 10px; height: 10px; border-radius: 50%; background: linear-gradient(135deg, var(--accent), var(--accent-2)); display: inline-block; }
nav.nav { display: flex; gap: 0.25rem; flex-wrap: wrap; align-items: center; }
nav.nav a {
  padding: 0.35rem 0.65rem; border-radius: 8px; font-size: 0.88rem; color: var(--muted); font-weight: 500;
  transition: background 0.15s, color 0.15s;
}
nav.nav a:hover, nav.nav a.active { background: rgba(56, 189, 248, 0.12); color: var(--text); text-decoration: none; }
.theme-btn {
  border: 1px solid var(--border); background: var(--bg-card); color: var(--text);
  border-radius: 8px; padding: 0.35rem 0.65rem; cursor: pointer; font-size: 0.85rem;
}
main.container { max-width: 1260px; margin: 0 auto; padding: 2rem 1.25rem 4rem; }
.hero {
  background: radial-gradient(circle at top right, rgba(56,189,248,0.16), transparent 50%),
              radial-gradient(circle at bottom left, rgba(167,139,250,0.14), transparent 50%),
              var(--bg-elev);
  border: 1px solid var(--border); border-radius: 18px; padding: 2.25rem; box-shadow: var(--shadow); margin-bottom: 2rem;
}
.hero h1 { margin: 0 0 0.6rem; font-size: clamp(1.7rem, 3.2vw, 2.5rem); line-height: 1.15; letter-spacing: -0.02em; }
.hero p.lead { margin: 0 0 1.25rem; color: var(--muted); max-width: 78ch; font-size: 1.03rem; }
.cta-row { display: flex; gap: 0.7rem; flex-wrap: wrap; }
.btn {
  display: inline-flex; align-items: center; gap: 0.4rem;
  padding: 0.55rem 1rem; border-radius: 10px; font-weight: 600; font-size: 0.9rem;
  border: 1px solid var(--border); background: var(--bg-card); color: var(--text);
}
.btn.primary { background: linear-gradient(135deg, var(--accent), var(--accent-2)); color: #06101f; border: none; }
.btn:hover { text-decoration: none; opacity: 0.92; }
.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0.9rem; margin-bottom: 2rem; }
.stat-card {
  background: var(--bg-card); border: 1px solid var(--border); border-radius: 14px; padding: 1.1rem 1.2rem;
}
.stat-card .num { font-size: 1.85rem; font-weight: 800; letter-spacing: -0.03em; background: linear-gradient(135deg, var(--accent), var(--accent-2)); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.stat-card .lbl { font-size: 0.84rem; color: var(--muted); margin-top: 0.15rem; }
.section-title { font-size: 1.35rem; margin: 2rem 0 1rem; letter-spacing: -0.01em; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 0.5rem; }
.grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr)); gap: 1rem; }
.grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 1rem; }
.card {
  background: var(--bg-card); border: 1px solid var(--border); border-radius: 14px; padding: 1.2rem 1.3rem;
  display: flex; flex-direction: column; gap: 0.55rem;
}
.card h3 { margin: 0; font-size: 1.03rem; line-height: 1.35; }
.card p { margin: 0; color: var(--muted); font-size: 0.93rem; }
.meta-row { display: flex; flex-wrap: wrap; gap: 0.4rem; align-items: center; font-size: 0.78rem; }
.badge {
  display: inline-block; padding: 0.18rem 0.55rem; border-radius: 999px; font-weight: 600; font-size: 0.75rem;
  border: 1px solid var(--border); background: rgba(148,163,184,0.1); color: var(--text);
}
.badge.id { background: rgba(56,189,248,0.15); color: var(--accent); border-color: rgba(56,189,248,0.35); font-family: ui-monospace, SFMono-Regular, monospace; }
.badge.good { background: rgba(52,211,153,0.14); color: var(--good); border-color: rgba(52,211,153,0.35); }
.badge.warn { background: rgba(251,191,36,0.14); color: var(--warn); border-color: rgba(251,191,36,0.35); }
.badge.bad { background: rgba(248,113,113,0.14); color: var(--bad); border-color: rgba(248,113,113,0.35); }
.badge.purple { background: rgba(167,139,250,0.15); color: var(--accent-2); border-color: rgba(167,139,250,0.35); }
.filters {
  display: flex; flex-wrap: wrap; gap: 0.65rem; margin-bottom: 1.25rem;
  background: var(--bg-elev); border: 1px solid var(--border); border-radius: 12px; padding: 0.85rem;
}
.filters input, .filters select {
  background: var(--bg-card); color: var(--text); border: 1px solid var(--border);
  border-radius: 8px; padding: 0.5rem 0.75rem; font-size: 0.9rem;
}
.filters input { flex: 1 1 240px; }
.count-pill { font-size: 0.85rem; color: var(--muted); align-self: center; margin-left: auto; }
details.expand { margin-top: 0.35rem; border-top: 1px solid var(--border); padding-top: 0.55rem; }
details.expand summary { cursor: pointer; font-size: 0.86rem; font-weight: 600; color: var(--accent); }
.kv { margin: 0.45rem 0; font-size: 0.88rem; }
.kv strong { color: var(--text); }
.prose { background: var(--bg-card); border: 1px solid var(--border); border-radius: 14px; padding: 1.6rem; margin-bottom: 1.5rem; }
.prose h1, .prose h2, .prose h3 { margin-top: 1.3rem; }
.prose h1:first-child, .prose h2:first-child { margin-top: 0; }
.prose pre { background: var(--bg); border: 1px solid var(--border); padding: 0.9rem; border-radius: 10px; overflow-x: auto; font-size: 0.85rem; }
.prose code { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 0.86em; background: rgba(148,163,184,0.14); padding: 0.1rem 0.32rem; border-radius: 4px; }
.prose pre code { background: none; padding: 0; }
.prose blockquote { border-left: 3px solid var(--accent); margin: 0.8rem 0; padding: 0.2rem 1rem; color: var(--muted); }
.table-wrap { overflow-x: auto; margin: 1rem 0; }
table { width: 100%; border-collapse: collapse; font-size: 0.88rem; }
th, td { border-bottom: 1px solid var(--border); padding: 0.6rem 0.7rem; text-align: left; vertical-align: top; }
th { color: var(--muted); font-weight: 600; background: rgba(148,163,184,0.05); }
footer { border-top: 1px solid var(--border); color: var(--muted); font-size: 0.84rem; padding: 1.5rem 1.25rem; text-align: center; }
.hidden { display: none !important; }
"""

JS = r"""
(function() {
  const root = document.documentElement;
  const saved = localStorage.getItem('rhizome-theme');
  if (saved) root.setAttribute('data-theme', saved);
  const btn = document.getElementById('theme-toggle');
  if (btn) {
    const sync = () => {
      const isLight = root.getAttribute('data-theme') === 'light';
      btn.textContent = isLight ? '🌙 Sombre' : '☀️ Clair';
    };
    sync();
    btn.addEventListener('click', () => {
      const next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      root.setAttribute('data-theme', next);
      localStorage.setItem('rhizome-theme', next);
      sync();
    });
  }

  // Generic instant filter handler for any page with [data-filter-list]
  const list = document.querySelector('[data-filter-list]');
  if (!list) return;
  const items = Array.from(list.querySelectorAll('[data-item]'));
  const searchInput = document.getElementById('q');
  const selects = Array.from(document.querySelectorAll('select[data-filter-key]'));
  const counter = document.getElementById('visible-count');

  function applyFilters() {
    const q = (searchInput ? searchInput.value : '').trim().toLowerCase();
    const terms = q ? q.split(/\s+/) : [];
    let visible = 0;
    for (const el of items) {
      let ok = true;
      for (const sel of selects) {
        const val = sel.value;
        if (val) {
          const key = sel.getAttribute('data-filter-key');
          const actual = (el.getAttribute('data-' + key) || '');
          if (actual !== val) { ok = false; break; }
        }
      }
      if (ok && terms.length) {
        const hay = (el.getAttribute('data-search') || '').toLowerCase();
        for (const t of terms) {
          if (!hay.includes(t)) { ok = false; break; }
        }
      }
      el.classList.toggle('hidden', !ok);
      if (ok) visible++;
    }
    if (counter) counter.textContent = visible + ' / ' + items.length + ' affichés';
  }

  if (searchInput) searchInput.addEventListener('input', applyFilters);
  for (const sel of selects) sel.addEventListener('change', applyFilters);
  applyFilters();
})();
"""

NAV = [
    ("home", "Accueil", "index.html"),
    ("blog", "Blog & Récaps", "blog/index.html"),
    ("discoveries", "Découvertes", "discoveries/index.html"),
    ("hypotheses", "Hypothèses", "hypotheses/index.html"),
    ("correlations", "Corrélations", "correlations/index.html"),
    ("questions", "Questions", "questions/index.html"),
    ("phenomena", "Phénomènes", "phenomena/index.html"),
    ("experiments", "Expériences", "experiments/index.html"),
    ("brainstorm", "Brainstorm", "brainstorm/index.html"),
    ("governance", "Gouvernance", "governance/index.html"),
]

def badge_cls(status: str) -> str:
    s = (status or "").lower()
    if any(k in s for k in ("confirmé", "étayée", "accepté", "envoyé", "répliqué")):
        return "good"
    if any(k in s for k in ("contesté", "réfutée", "écartée", "fragilisée", "rejeté")):
        return "bad"
    if any(k in s for k in ("en cours", "nouveau", "spéculatif", "tester")):
        return "warn"
    return ""

def render_page(title: str, active: str, depth: int, body_html: str) -> str:
    prefix = "../" * depth
    nav_links = []
    for key, label, href in NAV:
        cls = ' class="active"' if key == active else ""
        nav_links.append(f'<a href="{prefix}{href}"{cls}>{esc(label)}</a>')
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} — Rhizome</title>
  <link rel="stylesheet" href="{prefix}assets/style.css">
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <a class="brand" href="{prefix}index.html"><span class="dot"></span> Rhizome</a>
      <nav class="nav">{''.join(nav_links)}</nav>
      <button id="theme-toggle" class="theme-btn" type="button">☀️ Clair</button>
    </div>
  </header>
  <main class="container">
    {body_html}
  </main>
  <footer>
    Rhizome — Recherche collective &amp; autonome · Physique, Temps &amp; Conscience ·
    <a href="https://github.com/infinition/rhizome" target="_blank" rel="noopener noreferrer">GitHub</a> ·
    <a href="{prefix}data/index.json">index.json</a> · Généré le {now_str}
  </footer>
  <script src="{prefix}assets/app.js"></script>
</body>
</html>
"""

def write_page(rel: str, content: str):
    p = SITE / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")

def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    (SITE / "recaps").mkdir(parents=True, exist_ok=True)
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    (SITE / ".nojekyll").write_text("", encoding="utf-8")
    (SITE / "assets" / "style.css").write_text(CSS.strip() + "\n", encoding="utf-8")
    (SITE / "assets" / "app.js").write_text(JS.strip() + "\n", encoding="utf-8")

    # Copy recaps & index.json
    for f in (ROOT / "recaps").glob("*.html"):
        shutil.copy2(f, SITE / "recaps" / f.name)
    if (DATA / "index.json").exists():
        shutil.copy2(DATA / "index.json", SITE / "data" / "index.json")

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

    # 1. HOME PAGE
    latest_journals = list(reversed(journal))[:2]
    journal_cards = []
    for j in latest_journals:
        journal_cards.append(f"""
        <article class="card">
          <div class="meta-row">
            <span class="badge id">{esc(j['id'])}</span>
            <span class="badge">{esc(j['date'])}</span>
            <span class="badge good">+{esc(j['new_discoveries'])} déc.</span>
            <span class="badge purple">+{esc(j['new_correlations'])} corr.</span>
          </div>
          <h3>{esc(j['period'])}</h3>
          <p>{esc((j['highlights'] or '')[:320])}{'…' if len(j.get('highlights','')) > 320 else ''}</p>
        </article>""")

    spotlight_hyps = hypotheses[:4]
    hyp_cards = []
    for h in spotlight_hyps:
        hyp_cards.append(f"""
        <article class="card">
          <div class="meta-row">
            <span class="badge id">{esc(h['id'])}</span>
            <span class="badge {badge_cls(h['status'])}">{esc(h['status'])}</span>
            <span class="badge">{esc(h['author'])}</span>
          </div>
          <p>{esc((h['statement'] or '')[:220])}{'…' if len(h.get('statement','')) > 220 else ''}</p>
        </article>""")

    home_body = f"""
    <section class="hero">
      <h1>🌿 Rhizome — Physique, Temps &amp; Conscience</h1>
      <p class="lead">
        Base de recherche scientifique collective et autonome : découvertes sourcées sur articles primaires,
        corrélations transversales, hypothèses réfutables, audits multi-agents (Singularity, Curiosity, Muse, Thelgaar)
        et futur laboratoire d'expérimentations numériques.
      </p>
      <div class="cta-row">
        <a class="btn primary" href="discoveries/index.html">Explorer les {len(discoveries)} découvertes</a>
        <a class="btn" href="recaps/recap-mensuel-physique-conscience-2026-12.html" target="_blank">🌌 Récap mensuel Décembre 2026</a>
        <a class="btn" href="hypotheses/index.html">Hypothèses ({len(hypotheses)})</a>
        <a class="btn" href="governance/index.html">AGENTS.md &amp; Gouvernance</a>
      </div>
    </section>

    <section class="stats-grid">
      <div class="stat-card"><div class="num">{len(discoveries)}</div><div class="lbl">Découvertes sourcées</div></div>
      <div class="stat-card"><div class="num">{len(correlations)}</div><div class="lbl">Corrélations transversales</div></div>
      <div class="stat-card"><div class="num">{len(hypotheses)}</div><div class="lbl">Hypothèses testables</div></div>
      <div class="stat-card"><div class="num">{len(reviews)}</div><div class="lbl">Revues d'agents ({stats.get('open_reviews', 0)} ouvertes)</div></div>
      <div class="stat-card"><div class="num">{len(questions)}</div><div class="lbl">Grandes questions</div></div>
      <div class="stat-card"><div class="num">{len(phenomena)}</div><div class="lbl">Phénomènes inexpliqués</div></div>
    </section>

    <h2 class="section-title">Derniers journaux de veille <a href="blog/index.html" style="font-size:0.9rem;">Tout voir →</a></h2>
    <section class="grid-2">{''.join(journal_cards)}</section>

    <h2 class="section-title">Hypothèses à la une <a href="hypotheses/index.html" style="font-size:0.9rem;">Voir les {len(hypotheses)} hypothèses →</a></h2>
    <section class="grid-2">{''.join(hyp_cards)}</section>
    """
    write_page("index.html", render_page("Accueil", "home", 0, home_body))

    # 2. BLOG & RECAPS
    recap_cards = []
    for arc in recaps.get("archives", []):
        fname = Path(arc["file"]).name
        recap_cards.append(f"""
        <article class="card">
          <div class="meta-row">
            <span class="badge id">{esc(arc['id'])}</span>
            <span class="badge">{esc(arc['date'])}</span>
          </div>
          <h3>{esc(arc['title'])}</h3>
          <p>{esc(arc['period'])}</p>
          <div><a class="btn primary" href="../recaps/{esc(fname)}" target="_blank">Ouvrir le récap HTML complet ↗</a></div>
        </article>""")

    all_journal_cards = []
    for j in reversed(journal):
        all_journal_cards.append(f"""
        <article class="card">
          <div class="meta-row">
            <span class="badge id">{esc(j['id'])}</span>
            <span class="badge">{esc(j['date'])}</span>
            <span class="badge good">+{esc(j['new_discoveries'])} découvertes</span>
            <span class="badge purple">+{esc(j['new_correlations'])} corrélations</span>
          </div>
          <h3>{esc(j['period'])}</h3>
          <div class="kv"><strong>Thèmes &amp; requêtes :</strong> {esc(j['topics'])}</div>
          <div class="kv"><strong>Faits marquants :</strong> {esc(j['highlights'])}</div>
          <div class="kv"><strong>À suivre :</strong> {esc(j['notes'])}</div>
        </article>""")

    blog_body = f"""
    <h1 style="margin-top:0;">🌌 Blog &amp; Récaps mensuels</h1>
    <p style="color:var(--muted);">Archives intégrales des récaps mensuels HTML et dépêches hebdomadaires de la veille scientifique.</p>
    <h2 class="section-title">Récaps mensuels HTML</h2>
    <section class="grid-3">{''.join(recap_cards)}</section>
    <h2 class="section-title">Journal des recherches ({len(journal)} éditions)</h2>
    <section class="grid-2">{''.join(all_journal_cards)}</section>
    """
    write_page("blog/index.html", render_page("Blog & Récaps", "blog", 1, blog_body))

    # 3. DISCOVERIES
    domains = sorted({d.get("domain", "") for d in discoveries if d.get("domain")})
    statuses = sorted({d.get("status", "") for d in discoveries if d.get("status")})
    levels = sorted({d.get("evidence_level", "") for d in discoveries if d.get("evidence_level")})

    disc_cards = []
    for d in reversed(discoveries):
        search_blob = " ".join([d.get("id",""), d.get("title",""), d.get("summary",""), d.get("domain",""), d.get("questions",""), d.get("phenomena",""), d.get("origin","")])
        src_link = f'<a href="{esc(d["source_url"])}" target="_blank" rel="noopener noreferrer">Source primaire ↗</a>' if d.get("source_url","").startswith("http") else esc(d.get("source_url",""))
        disc_cards.append(f"""
        <article class="card" data-item data-domain="{esc(d.get('domain',''))}" data-status="{esc(d.get('status',''))}" data-level="{esc(d.get('evidence_level',''))}" data-search="{esc(search_blob)}">
          <div class="meta-row">
            <span class="badge id">{esc(d['id'])}</span>
            <span class="badge">{esc(d['date'])}</span>
            <span class="badge purple">{esc(d['domain'])}</span>
            <span class="badge {badge_cls(d['status'])}">{esc(d['status'])}</span>
            <span class="badge">{esc(d['evidence_level'])}</span>
          </div>
          <h3>{esc(d['title'])}</h3>
          <p>{esc(d['summary'])}</p>
          <div class="meta-row" style="margin-top:auto;padding-top:0.4rem;">
            {src_link}
            {f'<span class="badge">Questions: {esc(d["questions"])}</span>' if d.get("questions") else ''}
            {f'<span class="badge">Phénomènes: {esc(d["phenomena"])}</span>' if d.get("phenomena") else ''}
          </div>
        </article>""")

    disc_body = f"""
    <h1 style="margin-top:0;">🔭 Découvertes scientifiques ({len(discoveries)})</h1>
    <div class="filters">
      <input id="q" type="search" placeholder="Rechercher par ID, titre, mot-clé, question (ex: GWTC, temps négatif, Q-01)…">
      <select data-filter-key="domain">
        <option value="">Tous les domaines</option>
        {''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in domains)}
      </select>
      <select data-filter-key="status">
        <option value="">Tous les statuts</option>
        {''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in statuses)}
      </select>
      <select data-filter-key="level">
        <option value="">Tous les niveaux</option>
        {''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in levels)}
      </select>
      <span id="visible-count" class="count-pill"></span>
    </div>
    <section class="grid-2" data-filter-list>{''.join(disc_cards)}</section>
    """
    write_page("discoveries/index.html", render_page("Découvertes", "discoveries", 1, disc_body))

    # 4. HYPOTHESES
    h_statuses = sorted({h.get("status", "") for h in hypotheses if h.get("status")})
    h_authors = sorted({h.get("author", "") for h in hypotheses if h.get("author")})
    h_cards = []
    for h in hypotheses:
        search_blob = " ".join([h.get("id",""), h.get("author",""), h.get("statement",""), h.get("prediction",""), h.get("related_ids","")])
        h_cards.append(f"""
        <article class="card" data-item data-status="{esc(h.get('status',''))}" data-author="{esc(h.get('author',''))}" data-search="{esc(search_blob)}">
          <div class="meta-row">
            <span class="badge id">{esc(h['id'])}</span>
            <span class="badge {badge_cls(h['status'])}">{esc(h['status'])}</span>
            <span class="badge purple">{esc(h['author'])}</span>
            <span class="badge">{esc(h['created_at'])}</span>
          </div>
          <h3>{esc(h['statement'])}</h3>
          <div class="kv"><strong>Prédiction mesurable :</strong> {esc(h['prediction'])}</div>
          <div class="kv"><strong>Critère de réfutation :</strong> {esc(h['falsification'])}</div>
          <details class="expand">
            <summary>Détails, contre-explication, preuves &amp; historique</summary>
            <div class="kv"><strong>Explication concurrente :</strong> {esc(h['competing_explanation'])}</div>
            <div class="kv"><strong>Éléments favorables :</strong> {esc(h['supporting_evidence'])}</div>
            <div class="kv"><strong>Éléments défavorables :</strong> {esc(h['against_evidence'])}</div>
            <div class="kv"><strong>Prochain test :</strong> {esc(h['next_test'])}</div>
            <div class="kv"><strong>ID liés :</strong> {esc(h['related_ids'])}</div>
            <div class="kv"><strong>Sources :</strong> {linkify_urls(h['sources'])}</div>
            <div class="kv"><strong>Historique daté :</strong> {esc(h['history'])}</div>
          </details>
        </article>""")

    hyp_body = f"""
    <h1 style="margin-top:0;">🧪 Hypothèses testables ({len(hypotheses)})</h1>
    <div class="filters">
      <input id="q" type="search" placeholder="Rechercher une hypothèse (ex: hétérogénéité, magie, UNIA, LVS, H-0003)…">
      <select data-filter-key="status">
        <option value="">Tous les états</option>
        {''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in h_statuses)}
      </select>
      <select data-filter-key="author">
        <option value="">Tous les auteurs</option>
        {''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in h_authors)}
      </select>
      <span id="visible-count" class="count-pill"></span>
    </div>
    <section class="grid-2" data-filter-list>{''.join(h_cards)}</section>
    """
    write_page("hypotheses/index.html", render_page("Hypothèses", "hypotheses", 1, hyp_body))

    # 5. CORRELATIONS
    link_types = sorted({c.get("link_type", "") for c in correlations if c.get("link_type")})
    confs = sorted({c.get("confidence", "") for c in correlations if c.get("confidence")})
    c_cards = []
    for c in reversed(correlations):
        search_blob = " ".join([c.get("id",""), c.get("element_1",""), c.get("element_2",""), c.get("link_type",""), c.get("reasoning",""), c.get("questions","")])
        c_cards.append(f"""
        <article class="card" data-item data-linktype="{esc(c.get('link_type',''))}" data-conf="{esc(c.get('confidence',''))}" data-search="{esc(search_blob)}">
          <div class="meta-row">
            <span class="badge id">{esc(c['id'])}</span>
            <span class="badge purple">{esc(c['element_1'])} ↔ {esc(c['element_2'])}</span>
            <span class="badge">{esc(c['link_type'])}</span>
            <span class="badge">{esc(c['confidence'])}</span>
            <span class="badge">{esc(c['date'])}</span>
          </div>
          <p>{esc(c['reasoning'])}</p>
          {f'<div class="kv" style="font-size:0.8rem;"><strong>Sources :</strong> {linkify_urls(c["sources"])}</div>' if c.get("sources") else ''}
        </article>""")

    corr_body = f"""
    <h1 style="margin-top:0;">🔗 Corrélations transversales ({len(correlations)})</h1>
    <div class="filters">
      <input id="q" type="search" placeholder="Rechercher par ID (D-0042, C-0088) ou mot-clé…">
      <select data-filter-key="linktype">
        <option value="">Tous les types de lien</option>
        {''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in link_types)}
      </select>
      <select data-filter-key="conf">
        <option value="">Toutes les confiances</option>
        {''.join(f'<option value="{esc(x)}">{esc(x)}</option>' for x in confs)}
      </select>
      <span id="visible-count" class="count-pill"></span>
    </div>
    <section class="grid-2" data-filter-list>{''.join(c_cards)}</section>
    """
    write_page("correlations/index.html", render_page("Corrélations", "correlations", 1, corr_body))

    # 6. GRANDES QUESTIONS
    q_cards = []
    for q in questions:
        q_cards.append(f"""
        <article class="card">
          <div class="meta-row">
            <span class="badge id">{esc(q['id'])}</span>
            <span class="badge purple">Convergence : {esc(q['convergence_index'])}</span>
            <span class="badge">{esc(q['discoveries_count'])} déc. · {esc(q['correlations_count'])} corr.</span>
          </div>
          <h3>{esc(q['question'])}</h3>
          <div class="kv"><strong>État du consensus :</strong> {esc(q['consensus'])}</div>
          <div class="kv"><strong>Hypothèses principales :</strong> {esc(q['main_hypotheses'])}</div>
          <details class="expand">
            <summary>Preuves pour &amp; contre</summary>
            <div class="kv"><strong>Preuves pour :</strong> {esc(q['evidence_for'])}</div>
            <div class="kv"><strong>Preuves contre :</strong> {esc(q['evidence_against'])}</div>
          </details>
        </article>""")
    write_page("questions/index.html", render_page("Grandes Questions", "questions", 1, f'<h1 style="margin-top:0;">❓ Grandes Questions ({len(questions)})</h1><section class="grid-2">{"".join(q_cards)}</section>'))

    # 7. PHENOMENA
    p_cards = []
    for p in phenomena:
        src = f'<a href="{esc(p["source_url"])}" target="_blank" rel="noopener noreferrer">Référence ↗</a>' if p.get("source_url","").startswith("http") else ""
        p_cards.append(f"""
        <article class="card">
          <div class="meta-row">
            <span class="badge id">{esc(p['id'])}</span>
            <span class="badge purple">{esc(p['domain'])}</span>
            <span class="badge {badge_cls(p['status'])}">{esc(p['status'])}</span>
          </div>
          <h3>{esc(p['phenomenon'])}</h3>
          <p>{esc(p['description'])}</p>
          <div class="kv"><strong>Pistes d'explication :</strong> {esc(p['explanations'])}</div>
          <div class="meta-row">{src} {f'<span class="badge">Questions: {esc(p["questions"])}</span>' if p.get("questions") else ''}</div>
        </article>""")
    write_page("phenomena/index.html", render_page("Phénomènes inexpliqués", "phenomena", 1, f'<h1 style="margin-top:0;">✨ Phénomènes inexpliqués ({len(phenomena)})</h1><section class="grid-2">{"".join(p_cards)}</section>'))

    # 8. EXPERIMENTS
    exp_html = (
        '<h1 style="margin-top:0;">⚙️ Laboratoire &amp; Expérimentations</h1>'
        + f'<section class="prose">{md_to_html((ROOT / "experiments" / "ROADMAP.md").read_text(encoding="utf-8"))}</section>'
        + f'<section class="prose">{md_to_html((ROOT / "experiments" / "README.md").read_text(encoding="utf-8"))}</section>'
    )
    write_page("experiments/index.html", render_page("Expériences", "experiments", 1, exp_html))

    # 9. BRAINSTORM
    rfc_blocks = []
    for rfc in sorted((ROOT / "brainstorm").glob("RFC-*.md")):
        if rfc.name == "RFC-TEMPLATE.md":
            continue
        rfc_blocks.append(f'<section class="prose">{md_to_html(rfc.read_text(encoding="utf-8"))}</section>')
    bs_html = (
        '<h1 style="margin-top:0;">💡 Brainstorm &amp; RFC</h1>'
        + f'<section class="prose">{md_to_html((ROOT / "brainstorm" / "README.md").read_text(encoding="utf-8"))}</section>'
        + "".join(rfc_blocks)
    )
    write_page("brainstorm/index.html", render_page("Brainstorm", "brainstorm", 1, bs_html))

    # 10. GOVERNANCE & AGENT REVIEWS
    rev_cards = []
    for r in reversed(reviews):
        rev_cards.append(f"""
        <article class="card">
          <div class="meta-row">
            <span class="badge id">{esc(r['id'])}</span>
            <span class="badge {badge_cls(r['status'])}">{esc(r['status'])}</span>
            <span class="badge purple">{esc(r['author'])}</span>
            <span class="badge">{esc(r['date'])}</span>
            <span class="badge">Cibles : {esc(r['target_ids'])}</span>
          </div>
          <h3>{esc(r['proposed_action'] or r['review_type'])}</h3>
          <p>{esc(r['comment'])}</p>
          {f'<div class="kv"><strong>Arbitrage :</strong> {esc(r["response"])}</div>' if r.get("response") else ''}
        </article>""")

    gov_html = (
        '<h1 style="margin-top:0;">🧭 Gouvernance, AGENTS.md &amp; Revues multi-agents</h1>'
        + f'<section class="prose">{md_to_html((ROOT / "AGENTS.md").read_text(encoding="utf-8"))}</section>'
        + f'<section class="prose">{md_to_html((ROOT / "governance" / "RACI.md").read_text(encoding="utf-8"))}</section>'
        + f'<section class="prose">{md_to_html((ROOT / "governance" / "PLANNING.md").read_text(encoding="utf-8"))}</section>'
        + f'<section class="prose">{md_to_html((ROOT / "governance" / "VALIDATION.md").read_text(encoding="utf-8"))}</section>'
        + f'<section class="prose">{md_to_html((ROOT / "governance" / "ROADMAP.md").read_text(encoding="utf-8"))}</section>'
        + f'<h2 class="section-title">Revues &amp; audits des agents ({len(reviews)})</h2>'
        + f'<section class="grid-2">{"".join(rev_cards)}</section>'
    )
    write_page("governance/index.html", render_page("Gouvernance", "governance", 1, gov_html))

    print(f"Built static site in {SITE} ({len(list(SITE.rglob('*.html')))} HTML pages including recaps).")

if __name__ == "__main__":
    main()
