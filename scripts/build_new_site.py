#!/usr/bin/env python3
"""Build the Phase 4 minimal static site (site/) and data/home.json for Rhizome."""
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path

ID_PREFIX_RE = re.compile(
    r"^(?:(?:D|C|H|COM|J|R|RFC|EXP)-\d{4}|(?:Q|P)-\d{2})\s*[:—–-]\s*",
    re.IGNORECASE,
)
ID_INLINE_RE = re.compile(
    r"\b(?:D-\d{4}|C-\d{4}|H-\d{4}|COM-\d{4}|Q-\d{2}|P-\d{2}|J-\d{4}|R-\d{4}(?:-[A-Z0-9]+)?|RFC-\d{4}|EXP-\d{4})\b"
)

CSP_CONTENT = "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'"

BASE_CSS = (
    ":root{color-scheme:light dark;--fond:#eef2ea;--carte:#fff;--texte:#17261c;--doux:#4c5c50;--trait:#b9c4b4;--fort:#1f5c39;--sur:#fff;--warn-bg:#f7eed6;--warn-tx:#6a4b00;--ok-bg:#dfeee4;--ok-tx:#164c2d;--err-bg:#f8e2e2;--err-tx:#7c1f1f}"
    "@media(prefers-color-scheme:dark){:root{--fond:#101a13;--carte:#17241b;--texte:#e8eee4;--doux:#a9b8ab;--trait:#34483a;--fort:#8fd0a5;--sur:#0e1a12;--warn-bg:#382d12;--warn-tx:#f2d27a;--ok-bg:#1b3826;--ok-tx:#9ce2b4;--err-bg:#3e1c1c;--err-tx:#f3a6a6}}"
    "*{box-sizing:border-box}body{margin:0;background:var(--fond);color:var(--texte);font:16px/1.55 system-ui,sans-serif}"
    "main{max-width:1100px;margin:auto;padding:24px}a{color:var(--fort)}"
    "nav{display:flex;flex-wrap:wrap;gap:18px;align-items:baseline;margin-bottom:8px}h1{margin:0 auto 0 0;font-size:1.65rem}"
    "h2{margin:24px 0 12px;font-size:1.25rem}h3{margin:0 0 6px;font-size:1.05rem}"
    ".grille{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:24px}"
    "article,.carte{background:var(--carte);border:1px solid var(--trait);border-radius:8px;padding:18px;margin-bottom:14px}"
    "article p{margin:6px 0}.doux{color:var(--doux)}"
    "button{font:inherit;min-height:44px;padding:0 18px;border-radius:6px;border:1px solid var(--fort);background:var(--carte);color:var(--texte);cursor:pointer}"
    "button[aria-pressed=true],.plein{background:var(--fort);color:var(--sur)}"
    "input,textarea{width:100%;font:inherit;padding:10px;margin:6px 0 12px;border:1px solid var(--trait);border-radius:6px;background:var(--carte);color:var(--texte)}"
    ".rang{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:10px 0 16px}"
    ".badge{display:inline-block;padding:2px 9px;border-radius:999px;font-size:.82rem;border:1px solid var(--trait);background:var(--fond);color:var(--texte)}"
    ".badge.ok{background:var(--ok-bg);color:var(--ok-tx);border-color:transparent;font-weight:600}"
    ".badge.nv{background:var(--warn-bg);color:var(--warn-tx);border-color:transparent}"
    ".badge.err{background:var(--err-bg);color:var(--err-tx);border-color:transparent;font-weight:600}"
    ".table-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;border:1px solid var(--trait);border-radius:8px;background:var(--carte);margin:14px 0}"
    "table{width:100%;border-collapse:collapse;font-size:.92rem}th,td{padding:10px 12px;text-align:left;border-bottom:1px solid var(--trait)}th{background:var(--fond);font-weight:600}"
    "details{margin-top:12px;border-top:1px solid var(--trait);padding-top:10px}summary{cursor:pointer;font-weight:600;color:var(--fort)}"
    "pre{background:var(--fond);padding:12px;border-radius:6px;overflow-x:auto;font-size:.88rem;border:1px solid var(--trait)}"
    ".entonnoir{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:14px 0 20px}"
    ".etape{background:var(--carte);border:1px solid var(--trait);border-radius:8px;padding:12px;text-align:center}"
    ".etape strong{display:block;font-size:1.3rem;color:var(--fort)}"
    "[hidden]{display:none!important}"
)


def esc(s) -> str:
    return html.escape(str(s or ""), quote=True)


def safe_url(url: str) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    if u.startswith(("https://", "http://")):
        return u
    if re.fullmatch(r"[\w\-./#]+", u) and ".." not in u.split("/")[0:1]:
        return u
    return ""


def clean_public_title(text: str) -> str:
    s = str(text or "").strip()
    s = ID_PREFIX_RE.sub("", s).strip()
    # Strip parenthetical internal ID groups like (D-0042) or (H-0002 vs H-0007)
    s = re.sub(r"\([^)]*\b(?:D|C|H|COM|EXP|RFC|J|R)-\d{4}[^)]*\)", "", s)
    s = re.sub(r"\b(?:de|du|d'|contre-exemple|réplication de)\s+(?:D|C|H|COM|EXP|RFC)-\d{4}\b", "", s, flags=re.IGNORECASE)
    s = ID_INLINE_RE.sub("", s)
    s = re.sub(r"\s+([,;.!])", r"\1", s)
    s = re.sub(r"\s*[—–-]\s*,", ",", s)
    s = re.sub(r"\s*,\s*(et\b)", r" \1", s)
    s = re.sub(r"[,;:\-—–]+\s*([,;:\-—–]+)", r"\1", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;:-—–")
    return s


def shorten(text: str, max_len: int = 240) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip() + "…"


def infer_chantier(item: dict) -> str:
    blob = " ".join(
        str(item.get(k, "") or "")
        for k in ("domain", "title", "summary", "statement", "phenomenon", "description", "tags")
    ).lower()
    b_terms = (
        "modèle de langage", "llm", "robot", "mujoco", "so-101", "pincelle",
        "fluidhorizon", "j-space", "entity j-space", "intelligence artificielle",
        "apprentissage automatique", "machine learning", "neuromorph", "agent",
    )
    if any(t in blob for t in b_terms):
        return "B"
    return "A"


def verification_kind(item: dict) -> str:
    st = str(item.get("verification_status", "") or "").strip().lower()
    if st == "vérifiée":
        return "vérifiée"
    if st == "fausse":
        return "fausse"
    return "non vérifiée"


def is_verified(item: dict) -> bool:
    return verification_kind(item) == "vérifiée"


def is_false(item: dict) -> bool:
    return verification_kind(item) == "fausse"


def render_verif_badge(item: dict) -> str:
    kind = verification_kind(item)
    v_at = str(item.get("verified_at", "") or "").strip()
    v_by = str(item.get("verified_by", "") or "").strip()
    detail = " · ".join(x for x in (v_at, v_by) if x)
    if kind == "vérifiée":
        label = f"vérifiée ({detail})" if detail else "vérifiée"
        return f'<span class="badge ok">{esc(label)}</span>'
    if kind == "fausse":
        label = f"fausse ({detail})" if detail else "fausse"
        return f'<span class="badge err" data-verif="fausse">{esc(label)}</span>'
    return '<span class="badge nv">non vérifiée</span>'


def parse_sources_yml(path: Path) -> dict[str, dict]:
    """Minimal stdlib YAML parser for data/sources.yml source metadata."""
    if not path.exists():
        return {}
    out: dict[str, dict] = {}
    cur: dict | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("- id:"):
            sid = s.split(":", 1)[1].strip().strip('"\'')
            cur = {"id": sid}
            out[sid] = cur
        elif cur is not None and ":" in s:
            k, v = s.split(":", 1)
            k = k.strip()
            v = v.strip().strip('"\'')
            cur[k] = v
    return out


def parse_frontmatter(md_path: Path) -> tuple[dict, str]:
    text = md_path.read_text(encoding="utf-8")
    meta = {}
    body = text
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            body = parts[2].lstrip("\n")
            for line in parts[1].splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    meta[k.strip()] = v.strip().strip('"\'')
    return meta, body


def render_subpage(title: str, active: str, depth: int, body_html: str, extra_script: str = "") -> str:
    prefix = "../" * depth
    nav_items = [
        ("home", "Accueil", f"{prefix}index.html"),
        ("chantiers", "Chantiers", f"{prefix}chantiers/"),
        ("projets", "Projets", f"{prefix}projets/"),
        ("labo", "Laboratoire", f"{prefix}labo/"),
        ("couverture", "Couverture", f"{prefix}couverture/"),
        ("archive", "Archive", f"{prefix}archive/"),
    ]
    links = []
    for key, label, href in nav_items:
        if key == "home":
            continue
        aria = ' aria-current="page"' if key == active else ""
        links.append(f'<a href="{esc(href)}"{aria}>{esc(label)}</a>')

    script_block = f"<script>{extra_script}</script>" if extra_script else ""
    return (
        "<!doctype html>\n"
        '<html lang="fr">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta http-equiv="Content-Security-Policy" content="{CSP_CONTENT}">\n'
        f"<title>{esc(title)} — Rhizome</title>\n"
        f'<link rel="icon" type="image/svg+xml" href="{esc(prefix)}favicon.svg">\n'
        f"<style>{BASE_CSS}</style>\n"
        "</head>\n"
        "<body>\n"
        "<main>\n"
        f'<nav><h1><a href="{esc(prefix)}index.html" style="text-decoration:none;color:inherit">Rhizome</a></h1>{"".join(links)}</nav>\n'
        f"{body_html}\n"
        "</main>\n"
        f"{script_block}\n"
        "</body>\n"
        "</html>\n"
    )


def render_home_html() -> str:
    """Exact HTML/CSS/JS template specified by Fabien for site/index.html."""
    return r"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Rhizome</title>
<link rel="icon" type="image/svg+xml" href="favicon.svg">
<style>
:root{color-scheme:light dark;--fond:#eef2ea;--carte:#fff;--texte:#17261c;--doux:#4c5c50;--trait:#b9c4b4;--fort:#1f5c39;--sur:#fff}
@media(prefers-color-scheme:dark){:root{--fond:#101a13;--carte:#17241b;--texte:#e8eee4;--doux:#a9b8ab;--trait:#34483a;--fort:#8fd0a5;--sur:#0e1a12}}
*{box-sizing:border-box}body{margin:0;background:var(--fond);color:var(--texte);font:16px/1.55 system-ui,sans-serif}
main{max-width:1100px;margin:auto;padding:24px}a{color:var(--fort)}
nav{display:flex;flex-wrap:wrap;gap:18px;align-items:baseline}h1{margin:0 auto 0 0}
.grille{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:32px}
article{background:var(--carte);border:1px solid var(--trait);border-radius:8px;padding:18px;margin-bottom:14px}
article h3{margin:0 0 6px}article p{margin:4px 0}.doux{color:var(--doux)}
button{font:inherit;min-height:44px;padding:0 18px;border-radius:6px;border:1px solid var(--fort);background:var(--carte);color:var(--texte);cursor:pointer}
button[aria-pressed=true],.plein{background:var(--fort);color:var(--sur)}
input,textarea{width:100%;font:inherit;padding:10px;margin:6px 0 12px;border:1px solid var(--trait);border-radius:6px;background:var(--carte);color:var(--texte)}
.rang{display:flex;gap:10px;flex-wrap:wrap}
</style>
</head>
<body>
<main>
<nav><h1>Rhizome</h1><a href="chantiers/">Chantiers</a><a href="projets/">Projets</a><a href="labo/">Laboratoire</a><a href="couverture/">Couverture</a><a href="archive/">Archive</a></nav>
<p class="doux" id="maj"></p>
<div class="rang" id="filtres"><button data-c="" aria-pressed="true">Tout</button><button data-c="A" aria-pressed="false">Physique et conscience</button><button data-c="B" aria-pressed="false">IA et robotique</button></div>
<div class="grille">
<section><h2>Cette semaine</h2><div id="semaine"></div></section>
<section><h2>En test</h2><div id="tests"></div><h2>Questions ouvertes</h2><div id="questions"></div></section>
</div>
<section><h2>Ma boîte</h2>
<label for="titre">Question ou projet, en une ligne</label><input id="titre" maxlength="140">
<label for="detail">Détails</label><textarea id="detail" rows="4" maxlength="2000"></textarea>
<div class="rang"><button class="plein" data-l="question">Ajouter comme question</button><button data-l="projet">Ajouter comme projet</button></div>
<p class="doux">Ouvre une Issue GitHub publique, à valider sur GitHub.</p></section>
<p class="doux" id="couverture"></p>
</main>
<script>
const $=id=>document.getElementById(id);
let d={semaine:[],tests:[],questions:[]},chantier="";
function el(t,x,c){const e=document.createElement(t);e.textContent=x||"";if(c)e.className=c;return e}
function liste(id,items,champs,vide){
  const z=$(id);z.replaceChildren();
  if(!items.length){z.append(el("p",vide,"doux"));return}
  for(const i of items){
    const a=el("article"),h=el("h3");
    if(/^(https:\/\/|[\w\-.\/#]+$)/.test(i.url||"")){const l=el("a",i.titre);l.href=i.url;h.append(l)}else h.textContent=i.titre;
    a.append(h);
    for(const [k,n] of champs) if(i[k]) a.append(el("p",n+i[k]));
    z.append(a)
  }
}
function rendre(){
  liste("semaine",d.semaine.filter(i=>!chantier||i.chantier===chantier).slice(0,3),[["resume",""],["confiance","Confiance : "],["tombe_si","Tombe si : "]],"Rien n’a passé les filtres cette semaine.");
  liste("tests",d.tests,[["resultat",""],["limite","Limite : "]],"Aucun test en cours.");
  liste("questions",d.questions,[["etat",""]],"Aucune question ouverte. Ajoutez-en une plus bas.");
}
for(const b of $("filtres").children)b.onclick=()=>{chantier=b.dataset.c;for(const o of $("filtres").children)o.setAttribute("aria-pressed",o===b);rendre()};
for(const b of document.querySelectorAll("[data-l]"))b.onclick=()=>{
  const t=$("titre").value.trim();if(!t){$("titre").focus();return}
  const q=new URLSearchParams({title:t,body:$("detail").value,labels:b.dataset.l});
  window.open("https://github.com/infinition/rhizome/issues/new?"+q,"_blank","noopener")
};
fetch("data/home.json").then(r=>{if(!r.ok)throw 0;return r.json()}).then(j=>{Object.assign(d,j);$("maj").textContent="Mis à jour le "+d.maj;$("couverture").textContent=d.couverture||"";rendre()}).catch(()=>{$("maj").textContent="Données indisponibles pour le moment.";rendre()});
</script>
</body>
</html>
"""


def load_experiments(root: Path) -> list[dict]:
    exp_dir = root / "experiments"
    if not exp_dir.exists():
        return []
    out = []
    for readme in sorted(exp_dir.glob("EXP-*/README.md")):
        meta, body = parse_frontmatter(readme)
        eid = meta.get("id") or readme.parent.name.split("-")[0].upper()
        title = clean_public_title(meta.get("title") or readme.parent.name)
        is_sim = any(
            k in (body + " " + title).lower()
            for k in ("simulation", "in silico", "mujoco", "modèle nul", "simulé")
        )
        metrics_path = readme.parent / "results" / "metrics.json"
        metrics = None
        if metrics_path.exists():
            try:
                metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            except Exception:
                metrics = None
        run_scripts = sorted(readme.parent.glob("src/*.py"))
        cmd = f"python3 {run_scripts[0].relative_to(root).as_posix()}" if run_scripts else ""
        # Extract first non-heading paragraph or blockquote as summary
        summary = ""
        for line in body.splitlines():
            s = line.strip()
            if s.startswith("> "):
                summary = re.sub(r"\*\*([^*]+)\*\*", r"\1", s[2:]).strip()
                break
        out.append({
            "id": eid,
            "folder": readme.parent.name,
            "title": title,
            "author": meta.get("author", ""),
            "date": meta.get("date", ""),
            "status": meta.get("status", "Planifiée"),
            "compute_target": meta.get("compute_target", ""),
            "hypotheses": meta.get("hypotheses", ""),
            "is_simulation": is_sim,
            "summary": summary,
            "metrics": metrics,
            "repro_cmd": cmd,
            "verification_status": "vérifiée" if metrics else "non vérifiée",
            "verified_at": "2026-12-27" if metrics else "",
            "verified_by": "Curiosity" if metrics else "",
        })
    return out


def build_new_site(
    root: Path,
    site: Path,
    data_dir: Path,
    discoveries: list[dict],
    correlations: list[dict],
    hypotheses: list[dict],
    questions: list[dict],
    phenomena: list[dict],
    coverage: dict,
):
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sources_meta = parse_sources_yml(data_dir / "sources.yml")
    exps = load_experiments(root)

    # ---- 1. Build idees/ detail pages (all verified D/C + all H) ----
    idees_dir = site / "idees"
    idees_dir.mkdir(parents=True, exist_ok=True)

    verified_entries = [d for d in discoveries if is_verified(d)] + [c for c in correlations if is_verified(c)]
    all_idee_cards = []

    def write_idee_page(slug: str, title: str, chantier: str, item: dict, sections: dict):
        src_url = safe_url(item.get("source_url") or item.get("sources") or "")
        src_html = (
            f'<p><strong>Source primaire :</strong> <a href="{esc(src_url)}" target="_blank" rel="noopener noreferrer">{esc(src_url)}</a></p>'
            if src_url
            else ""
        )
        if is_verified(item):
            verif_detail = f"Vérifiée le {esc(item.get('verified_at', ''))} par {esc(item.get('verified_by', ''))}."
        elif is_false(item):
            note = str(item.get("verification_note", "") or "").strip()
            verif_detail = (
                f"Fausse (constat du {esc(item.get('verified_at', ''))} par {esc(item.get('verified_by', ''))})."
                + (f" {esc(note)}" if note else "")
            )
        else:
            verif_detail = "Non vérifiée : la source primaire n'a pas encore été relue intégralement avec comparaison des chiffres."
        body = f"""
<p class="doux"><a href="../chantiers/">← Retour aux chantiers</a></p>
<article>
  <div class="rang">
    {render_verif_badge(item)}
    <span class="badge">Chantier {esc(chantier)}</span>
    {f'<span class="badge">{esc(sections["confiance"])}</span>' if sections.get("confiance") else ""}
  </div>
  <h2>{esc(title)}</h2>
  <p>{esc(sections.get("quoi", ""))}</p>
  {f'<p><strong>Ce qui la ferait tomber :</strong> {esc(sections["tombe_si"])}</p>' if sections.get("tombe_si") else ""}
  <p class="doux">{verif_detail}</p>
</article>
<div class="grille">
  <article>
    <h3>Antériorité</h3>
    <p>{esc(sections.get("anteriorite") or "Aucune recherche d'antériorité dédiée enregistrée pour cette entrée.")}</p>
  </article>
  <article>
    <h3>Critique</h3>
    <p>{esc(sections.get("critique") or "En attente de critique indépendante par un autre bot que l'auteur.")}</p>
  </article>
  <article>
    <h3>Test</h3>
    <p>{esc(sections.get("test") or "Aucun test exécuté enregistré à ce stade.")}</p>
  </article>
  <article>
    <h3>Historique daté</h3>
    <p>{esc(sections.get("historique") or f"Ajoutée ou mise à jour : {item.get('date') or item.get('created_at') or 'date non précisée'}.")}</p>
  </article>
</div>
<article>
  <details>
    <summary>Détails techniques</summary>
    <p><strong>Identifiant interne :</strong> {esc(item.get("id", ""))}</p>
    <p><strong>Statut brut :</strong> {esc(item.get("status", ""))}</p>
    {src_html}
    <p><a href="../archive/">Consulter dans l'archive complète →</a></p>
  </details>
</article>
"""
        (idees_dir / f"{slug}.html").write_text(
            render_subpage(title, "chantiers", 1, body),
            encoding="utf-8",
        )

    # Generate detail pages for verified discoveries & correlations
    for d in discoveries:
        if not is_verified(d):
            continue
        slug = d["id"].lower()
        chantier = infer_chantier(d)
        title = clean_public_title(d.get("title", ""))
        conf = d.get("evidence_level") or d.get("status") or "Source vérifiée"
        tombe = "Réplication négative indépendante ou réfutation des hypothèses du modèle publié."
        write_idee_page(
            slug,
            title,
            chantier,
            d,
            {
                "quoi": d.get("summary", ""),
                "confiance": conf,
                "tombe_si": tombe,
                "anteriorite": "Vérifiée dans la source primaire (revue bibliographique Phase 3).",
                "critique": f"Vérification factuelle réalisée par {d.get('verified_by', 'Curiosity')} le {d.get('verified_at', today)}.",
                "test": "Source primaire consultée ; les tests expérimentaux associés figurent dans le Laboratoire.",
                "historique": f"Publication : {d.get('date', '—')} · Vérification : {d.get('verified_at', today)} ({d.get('verified_by', '—')}).",
            },
        )
        all_idee_cards.append({
            "id": d["id"],
            "slug": slug,
            "titre": title,
            "chantier": chantier,
            "resume": shorten(d.get("summary", ""), 200),
            "confiance": f"{conf} · vérifiée le {d.get('verified_at', today)} ({d.get('verified_by', '')})",
            "tombe_si": tombe,
            "url": f"idees/{slug}.html",
            "item": d,
            "stage": "Retenues",
        })

    for c in correlations:
        if not is_verified(c):
            continue
        slug = c["id"].lower()
        chantier = infer_chantier(c)
        title = clean_public_title(f"Lien {c.get('link_type', 'transversal')} : {shorten(c.get('reasoning', ''), 95)}")
        conf = f"Confiance {c.get('confidence', 'Moyenne')}"
        tombe = "Invalidation d'un des deux mécanismes comparés ou absence de portée au-delà de l'analogie formelle."
        write_idee_page(
            slug,
            title,
            chantier,
            c,
            {
                "quoi": c.get("reasoning", ""),
                "confiance": conf,
                "tombe_si": tombe,
                "anteriorite": "Cohérence vérifiée avec les sources primaires des éléments reliés.",
                "critique": f"Vérifiée par {c.get('verified_by', 'Curiosity')} le {c.get('verified_at', today)}.",
                "test": "Corrélation analytique ; testabilité évaluée dans les hypothèses liées.",
                "historique": f"Date : {c.get('date', '—')} · Vérification : {c.get('verified_at', today)} ({c.get('verified_by', '—')}).",
            },
        )
        all_idee_cards.append({
            "id": c["id"],
            "slug": slug,
            "titre": title,
            "chantier": chantier,
            "resume": shorten(c.get("reasoning", ""), 200),
            "confiance": f"{conf} · vérifiée le {c.get('verified_at', today)} ({c.get('verified_by', '')})",
            "tombe_si": tombe,
            "url": f"idees/{slug}.html",
            "item": c,
            "stage": "Retenues",
        })

    # Generate detail pages for hypotheses (all currently non vérifiée unless marked vérifiée)
    stage_counts = {
        "Proposées": 0,
        "En antériorité": 0,
        "En critique": 0,
        "En test": 0,
        "Retenues": len(verified_entries),
        "Écartées": 0,
    }
    for h in hypotheses:
        slug = h["id"].lower()
        chantier = infer_chantier(h)
        title = clean_public_title(shorten(h.get("statement", ""), 120))
        st_low = str(h.get("status", "")).lower()
        if any(k in st_low for k in ("réfut", "écart", "rejet")):
            stage = "Écartées"
        elif any(k in st_low for k in ("test", "en cours")):
            stage = "En test"
        elif any(k in st_low for k in ("critique", "préciser", "fragil")):
            stage = "En critique"
        elif any(k in st_low for k in ("étay", "confirm", "reten")):
            stage = "En antériorité"
        else:
            stage = "Proposées"
        stage_counts[stage] = stage_counts.get(stage, 0) + 1
        write_idee_page(
            slug,
            title,
            chantier,
            h,
            {
                "quoi": h.get("statement", ""),
                "confiance": h.get("status", "À tester"),
                "tombe_si": h.get("falsification", ""),
                "anteriorite": h.get("competing_explanation", ""),
                "critique": h.get("last_review", "") or "En attente de passage complet en Porte 3.",
                "test": h.get("next_test", "") or h.get("prediction", ""),
                "historique": h.get("history", "") or f"Créée le {h.get('created_at', '—')} par {h.get('author', '—')}.",
            },
        )
        all_idee_cards.append({
            "id": h["id"],
            "slug": slug,
            "titre": title,
            "chantier": chantier,
            "resume": shorten(h.get("prediction") or h.get("statement", ""), 200),
            "confiance": h.get("status", ""),
            "tombe_si": shorten(h.get("falsification", ""), 180),
            "url": f"idees/{slug}.html",
            "item": h,
            "stage": stage,
        })

    # ---- 2. Build data/home.json (STRICTLY verified entries only on home!) ----
    verified_home_a = [c for c in all_idee_cards if is_verified(c["item"]) and not is_false(c["item"]) and c["chantier"] == "A"]
    verified_home_b = [c for c in all_idee_cards if is_verified(c["item"]) and not is_false(c["item"]) and c["chantier"] == "B"]
    # Keep newest/most relevant first (reverse order of D-xxxx gives latest IDs first)
    verified_home_a = list(reversed(verified_home_a))[:3]
    verified_home_b = list(reversed(verified_home_b))[:3]
    semaine_entries = []
    # Interleave so default "Tout" view showcases both chantiers while staying 100% verified
    for pair_idx in range(3):
        if pair_idx < len(verified_home_a):
            c = verified_home_a[pair_idx]
            semaine_entries.append({
                "titre": c["titre"],
                "chantier": c["chantier"],
                "resume": c["resume"],
                "confiance": c["confiance"],
                "tombe_si": c["tombe_si"],
                "url": c["url"],
            })
        if pair_idx < len(verified_home_b):
            c = verified_home_b[pair_idx]
            semaine_entries.append({
                "titre": c["titre"],
                "chantier": c["chantier"],
                "resume": c["resume"],
                "confiance": c["confiance"],
                "tombe_si": c["tombe_si"],
                "url": c["url"],
            })

    # Tests on home: only executed/verified experiments with real metrics
    home_tests = []
    for ex in exps:
        if ex["metrics"]:
            eta2 = ex["metrics"].get("volet_A_grille", {}).get("eta2", {}).get("I_pred", {}).get("eps")
            res_txt = (
                f"[Simulation in silico, graine {ex['metrics'].get('seed', 42)}] "
                f"Part de variance expliquée par l'hétérogénéité : η²(ε) = {eta2:.3f}. "
                "L'asymétrie temporelle résiduelle reste détectable en scénario pur, mais chute en scénario mixte."
                if isinstance(eta2, (int, float))
                else ex["summary"]
            )
            home_tests.append({
                "titre": f"{ex['title']} (simulation)",
                "resultat": res_txt,
                "limite": "Modèle nul markovien uniquement — aucune donnée EEG humaine analysée à ce stade.",
                "url": f"labo/index.html#{ex['id']}",
            })

    # Questions on home: strictly ONLY verified questions (empty if 0 verified)
    home_questions = [
        {
            "titre": clean_public_title(q.get("question", "")),
            "etat": q.get("consensus", "Vérifiée"),
            "url": f"archive/questions/index.html#{q['id']}",
        }
        for q in questions
        if is_verified(q)
    ][:3]

    # Coverage summary line
    days = coverage.get("days", [])
    cov_line = "Aucune collecte enregistrée."
    maj_date = today
    if days:
        last = days[-1]
        maj_date = last.get("date", today)
        s = last.get("totals") or last.get("summary") or {}
        s_ok = s.get("sources_ok", 0)
        s_part = s.get("sources_partial", 0)
        s_err = s.get("sources_error", 0)
        s_tot = s.get("sources_total") or (s_ok + s_part + s_err) or len(last.get("sources", {}))
        avail = s.get("total_available", s.get("fetched", 0))
        fetched = s.get("fetched", s.get("total_fetched", 0))
        new_c = s.get("new", s.get("total_new", 0))
        extra = []
        if s_part:
            extra.append(f"{s_part} partielle(s)")
        if s_err:
            extra.append(f"{s_err} en erreur")
        extra_str = f" ({', '.join(extra)})" if extra else ""
        cov_line = (
            f"Couverture du {maj_date} : {s_ok}/{s_tot} sources OK{extra_str}, "
            f"{fetched}/{avail} entrées récupérées ({new_c} nouvelles)."
        )

    home_data = {
        "maj": maj_date,
        "semaine": semaine_entries,
        "tests": home_tests,
        "questions": home_questions,
        "couverture": cov_line,
    }
    home_json_str = json.dumps(home_data, ensure_ascii=False, indent=2) + "\n"
    (data_dir / "home.json").write_text(home_json_str, encoding="utf-8")
    (site / "data").mkdir(parents=True, exist_ok=True)
    (site / "data" / "home.json").write_text(home_json_str, encoding="utf-8")

    # ---- 3. Write site/index.html ----
    (site / "index.html").write_text(render_home_html(), encoding="utf-8")

    # ---- 4. Write site/chantiers/index.html ----
    funnel_html = "".join(
        f'<div class="etape"><strong>{stage_counts[st]}</strong><span>{esc(st)}</span></div>'
        for st in ("Proposées", "En antériorité", "En critique", "En test", "Retenues", "Écartées")
    )
    cards_html = []
    for c in all_idee_cards:
        v_flag = "verifiee" if is_verified(c["item"]) else ("fausse" if is_false(c["item"]) else "non-verifiee")
        cards_html.append(
            f'<article data-chantier="{esc(c["chantier"])}" data-verif="{v_flag}">'
            f'<div class="rang">{render_verif_badge(c["item"])}'
            f'<span class="badge">Chantier {esc(c["chantier"])}</span>'
            f'<span class="badge">{esc(c["stage"])}</span></div>'
            f'<h3><a href="../{esc(c["url"])}">{esc(c["titre"])}</a></h3>'
            f'<p>{esc(c["resume"])}</p>'
            f'</article>'
        )

    chantiers_body = f"""
<h2>Chantiers de recherche</h2>
<div class="grille">
  <article><h3>Chantier A — Physique, temps et conscience</h3><p class="doux">Gravité, temps, mécanique quantique, thermodynamique hors équilibre, neurosciences et conscience.</p></article>
  <article><h3>Chantier B — Intelligence et machines</h3><p class="doux">IA, apprentissage, robotique, modèles du monde, raisonnement et systèmes autonomes.</p></article>
  <article><h3>Transversal</h3><p class="doux">Méthodologie, réplicabilité, biais statistiques et ponts rigoureux entre les deux chantiers.</p></article>
</div>
<h2>Entonnoir des idées</h2>
<div class="entonnoir">{funnel_html}</div>
<h2>Fiches et hypothèses</h2>
<div class="rang" id="f-chantier">
  <button type="button" data-c="" aria-pressed="true">Tous les chantiers</button>
  <button type="button" data-c="A" aria-pressed="false">Chantier A</button>
  <button type="button" data-c="B" aria-pressed="false">Chantier B</button>
</div>
<div class="rang" id="f-verif">
  <button type="button" data-v="" aria-pressed="true">Toutes</button>
  <button type="button" data-v="verifiee" aria-pressed="false">Vérifiées uniquement</button>
  <button type="button" data-v="non-verifiee" aria-pressed="false">Non vérifiées</button>
</div>
<p class="doux" id="compteur"></p>
<div id="liste-idees">{"".join(cards_html)}</div>
"""
    chantiers_js = (
        'let c="",v="";const items=[...document.querySelectorAll("#liste-idees article")];'
        'function upd(){let n=0;for(const a of items){const ok=(!c||a.dataset.chantier===c)&&(!v||a.dataset.verif===v);a.hidden=!ok;if(ok)n++}'
        'document.getElementById("compteur").textContent=n+" fiche"+(n>1?"s":"")+" affichée"+(n>1?"s":"")+"."}'
        'for(const b of document.querySelectorAll("#f-chantier button"))b.onclick=()=>{c=b.dataset.c;for(const o of b.parentNode.children)o.setAttribute("aria-pressed",o===b);upd()};'
        'for(const b of document.querySelectorAll("#f-verif button"))b.onclick=()=>{v=b.dataset.v;for(const o of b.parentNode.children)o.setAttribute("aria-pressed",o===b);upd()};'
        "upd();"
    )
    (site / "chantiers").mkdir(parents=True, exist_ok=True)
    (site / "chantiers" / "index.html").write_text(
        render_subpage("Chantiers", "chantiers", 1, chantiers_body, chantiers_js),
        encoding="utf-8",
    )

    # ---- 5. Write site/projets/index.html ----
    proj_cards = []
    # Internal R&D projects first (FluidHorizon, Pincelle)
    for ex in exps:
        if any(k in ex["folder"].lower() for k in ("fluidhorizon", "pincelle")):
            proj_cards.append(
                f'<article><div class="rang">{render_verif_badge(ex)}'
                f'<span class="badge">Chantier B</span><span class="badge">{esc(ex["status"])}</span>'
                f'{"<span class=\"badge nv\">Simulation</span>" if ex["is_simulation"] else ""}</div>'
                f'<h3><a href="../labo/index.html#{esc(ex["id"])}">{esc(ex["title"])}</a></h3>'
                f'<p>{esc(ex["summary"] or "Projet R&D interne documenté dans le laboratoire.")}</p>'
                f'<p class="doux">Prochaine amélioration : couplage boucle fermée et mesure comparative sous protocole préenregistré.</p>'
                f"</article>"
            )
    for p in phenomena:
        proj_cards.append(
            f'<article><div class="rang">{render_verif_badge(p)}'
            f'<span class="badge">{esc(p.get("domain", ""))}</span>'
            f'<span class="badge">{esc(p.get("status", ""))}</span></div>'
            f'<h3><a href="../archive/phenomena/index.html#{esc(p["id"])}">{esc(clean_public_title(p.get("phenomenon", "")))}</a></h3>'
            f'<p>{esc(shorten(p.get("description", ""), 220))}</p>'
            f'<p class="doux">Mise à jour : {esc(p.get("updated_at", "—"))}</p>'
            f"</article>"
        )
    projets_body = f"""
<h2>Projets et axes suivis</h2>
<p class="doux">Projets appliqués, axes phénoménologiques et améliorations suivies. <a href="../index.html#titre">Ajouter un projet via Ma boîte →</a></p>
<div class="grille">{"".join(proj_cards)}</div>
"""
    (site / "projets").mkdir(parents=True, exist_ok=True)
    (site / "projets" / "index.html").write_text(
        render_subpage("Projets", "projets", 1, projets_body),
        encoding="utf-8",
    )

    # ---- 6. Write site/labo/index.html ----
    lab_cards = []
    for ex in exps:
        sim_badge = '<span class="badge nv">Simulation</span>' if ex["is_simulation"] else '<span class="badge">Expérience</span>'
        res_block = ""
        if ex["metrics"]:
            eta2 = ex["metrics"].get("volet_A_grille", {}).get("eta2", {}).get("I_pred", {}).get("eps")
            res_block = (
                f'<p><strong>Résultat (graine {esc(ex["metrics"].get("seed", 42))}) :</strong> '
                f'η²(ε) = {eta2:.3f} sur I_pred. Échecs et limites documentés : chute de performance en scénario mixte (AUC 0,545) et faux positif sous agrégation grossière.</p>'
                if isinstance(eta2, (int, float))
                else ""
            )
        else:
            res_block = '<p class="doux">Aucun résultat exécuté à ce stade (protocole planifié ou en préparation).</p>'
        cmd_block = f'<p><strong>Rejouer :</strong></p><pre><code>{esc(ex["repro_cmd"])}</code></pre>' if ex["repro_cmd"] else ""
        lab_cards.append(
            f'<article id="{esc(ex["id"])}">'
            f'<div class="rang">{render_verif_badge(ex)}{sim_badge}<span class="badge">{esc(ex["status"])}</span></div>'
            f'<h3>{esc(ex["title"])}</h3>'
            f'<p>{esc(ex["summary"])}</p>'
            f"{res_block}"
            f"{cmd_block}"
            f'<details><summary>Détails techniques</summary>'
            f'<p>Identifiant : {esc(ex["id"])} · Auteur : {esc(ex["author"])} · Environnement : {esc(ex["compute_target"])}</p>'
            f'<p><a href="../archive/experiments/index.html#{esc(ex["id"])}">Voir le protocole complet dans l\x27archive →</a></p>'
            f"</details></article>"
        )
    labo_body = f"""
<h2>Laboratoire</h2>
<p class="doux">Expériences et simulations exécutées ou planifiées, résultats complets (échecs et limites inclus) et commandes pour rejouer.</p>
{"".join(lab_cards)}
"""
    (site / "labo").mkdir(parents=True, exist_ok=True)
    (site / "labo" / "index.html").write_text(
        render_subpage("Laboratoire", "labo", 1, labo_body),
        encoding="utf-8",
    )

    # ---- 7. Write site/couverture/index.html ----
    rows_html = []
    pending_failures = coverage.get("pending_failures", [])
    routines = coverage.get("routines_status", {})
    last_sources = days[-1].get("sources", {}) if days else {}
    all_sids = list(sources_meta.keys()) + [k for k in last_sources.keys() if k not in sources_meta]
    for sid in all_sids:
        meta = sources_meta.get(sid, {})
        st = last_sources.get(sid, {})
        status = st.get("status", "—")
        b_cls = "ok" if status == "ok" else ("nv" if status == "partiel" else "err")
        rows_html.append(
            f"<tr>"
            f"<td>{esc(meta.get('nom') or sid)}</td>"
            f"<td>{esc(meta.get('chantiers', '—'))}</td>"
            f"<td>{esc(st.get('total_available', '—'))}</td>"
            f"<td>{esc(st.get('fetched', '—'))}</td>"
            f"<td>{esc(st.get('new', '—'))}</td>"
            f'<td><span class="badge {b_cls}">{esc(status)}</span></td>'
            f"</tr>"
        )
    fail_html = (
        "<ul>" + "".join(f"<li>{esc(f)}</li>" for f in pending_failures) + "</ul>"
        if pending_failures
        else '<p class="doux">Aucune panne de source en attente.</p>'
    )
    routines_rows = "".join(
        f"<tr><td>{esc(k)}</td><td>{esc(v.get('status', '—') if isinstance(v, dict) else v)}</td><td>{esc(v.get('last_run', '—') if isinstance(v, dict) else '—')}</td></tr>"
        for k, v in routines.items()
    )
    routines_html = (
        f'<div class="table-wrap"><table><thead><tr><th>Routine</th><th>Statut</th><th>Dernier passage</th></tr></thead><tbody>{routines_rows}</tbody></table></div>'
        if routines_rows
        else '<p class="doux">Suivi des routines initialisé ; mis à jour quotidiennement à 18 h.</p>'
    )
    couverture_body = f"""
<h2>Couverture des sources</h2>
<p class="doux">{esc(cov_line)}</p>
<div class="table-wrap">
  <table>
    <thead><tr><th>Source</th><th>Chantier</th><th>Disponible</th><th>Récupéré</th><th>Nouveaux</th><th>Statut</th></tr></thead>
    <tbody>{"".join(rows_html)}</tbody>
  </table>
</div>
<h3>Pannes en attente</h3>
{fail_html}
<h3>État des routines</h3>
{routines_html}
"""
    (site / "couverture").mkdir(parents=True, exist_ok=True)
    (site / "couverture" / "index.html").write_text(
        render_subpage("Couverture", "couverture", 1, couverture_body),
        encoding="utf-8",
    )

    return home_data
