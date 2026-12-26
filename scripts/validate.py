#!/usr/bin/env python3
"""Automated technical integrity validator for Rhizome (stdlib-only, CI-ready)."""
import argparse
import html
import json
import posixpath
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SITE = ROOT / "site"

ID_TOKEN_RE = re.compile(
    r"\b(D-\d{4}|C-\d{4}|H-\d{4}|COM-\d{4}|Q-\d{2}|P-\d{2}|J-\d{4}|R-\d{4}(?:-[A-Z0-9]+)?|RFC-\d{4}|EXP-\d{4})\b"
)

COLLECTIONS = [
    ("discoveries", "research/discoveries", "discoveries.json", "D", 4, ["id", "type", "title", "domain", "status"]),
    ("correlations", "research/correlations", "correlations.json", "C", 4, ["id", "type", "element_1", "element_2", "link_type", "confidence"]),
    ("questions", "research/questions", "questions.json", "Q", 2, ["id", "type", "question"]),
    ("phenomena", "research/phenomena", "phenomena.json", "P", 2, ["id", "type", "phenomenon", "domain", "status"]),
    ("hypotheses", "hypotheses", "hypotheses.json", "H", 4, ["id", "type", "author", "status"]),
    ("reviews", "reviews", "reviews.json", "COM", 4, ["id", "type", "author", "status"]),
    ("journal", "journal", "journal.json", "J", 4, ["id", "type", "date", "period"]),
]


def load_json(name: str):
    p = DATA / name
    if not p.exists():
        raise FileNotFoundError(f"Missing JSON file: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def parse_frontmatter(md_path: Path):
    text = md_path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None, "Missing opening '---' YAML frontmatter"
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, "Missing closing '---' YAML frontmatter"
    meta = {}
    for lineno, line in enumerate(parts[1].splitlines(), start=2):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if ":" not in line:
            return None, f"Invalid frontmatter line {lineno}: {line!r}"
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if v.startswith('"') and v.endswith('"') and len(v) >= 2:
            try:
                v = json.loads(v)
            except json.JSONDecodeError:
                v = v.strip('"')
        meta[k] = v
    return meta, None


class LinkCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        if "id" in attr_map and attr_map["id"]:
            self.ids.add(attr_map["id"])
        if tag == "a" and attr_map.get("href"):
            self.links.append(attr_map["href"])
        elif tag in ("link", "script", "img"):
            for k in ("href", "src"):
                if attr_map.get(k):
                    self.links.append(attr_map[k])


def check_mcp(errors: list[str]):
    mcp_script = ROOT / "mcp" / "rhizome_mcp.py"
    if not mcp_script.exists():
        errors.append("Missing mcp/rhizome_mcp.py")
        return

    payloads = [
        '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search_rhizome","arguments":{"query":"energie noire"}}}',
        '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"search_rhizome","arguments":{"query":"énergie noire"}}}',
        '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"get_entry","arguments":{"id":"R-0002"}}}',
        '{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"get_entry","arguments":{"id":"R-0001-NOV"}}}',
        '{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"search_rhizome","arguments":{"query":"temps","limit":"abc"}}}',
        '{"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"search_rhizome","arguments":{"query":"temps","limit":0}}}',
        '{invalid json line',
        '{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"get_stats","arguments":{}}}',
    ]
    proc = subprocess.run(
        [sys.executable, str(mcp_script)],
        input="\n".join(payloads) + "\n",
        capture_output=True,
        text=True,
        timeout=20,
    )
    if proc.returncode != 0:
        errors.append(f"MCP server exited with code {proc.returncode}: {proc.stderr.strip()}")
        return

    responses = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            responses.append(json.loads(line))
        except json.JSONDecodeError as exc:
            errors.append(f"MCP returned invalid JSON: {exc}")
            return

    if len(responses) != len(payloads):
        errors.append(f"MCP expected {len(payloads)} responses, got {len(responses)}")
        return

    by_id = {r.get("id"): r for r in responses if r.get("id") is not None}
    parse_errs = [r for r in responses if r.get("id") is None and r.get("error", {}).get("code") == -32700]
    if len(parse_errs) != 1:
        errors.append("MCP failed to return JSON-RPC -32700 Parse error for invalid JSON input")

    try:
        r1 = json.loads(by_id[1]["result"]["content"][0]["text"])
        r2 = json.loads(by_id[2]["result"]["content"][0]["text"])
        if r1.get("total_matches", 0) == 0 or r1.get("total_matches") != r2.get("total_matches"):
            errors.append(
                f"MCP accent-insensitive search mismatch: 'energie noire'={r1.get('total_matches')} vs 'énergie noire'={r2.get('total_matches')}"
            )
    except Exception as exc:
        errors.append(f"MCP search test failed: {exc}")

    for rid_test, req_id in (("R-0002", 3), ("R-0001-NOV", 4)):
        try:
            res = json.loads(by_id[req_id]["result"]["content"][0]["text"])
            if res.get("kind") != "recap" or "entry" not in res:
                errors.append(f"MCP get_entry({rid_test}) failed: {res}")
        except Exception as exc:
            errors.append(f"MCP get_entry({rid_test}) exception: {exc}")

    for req_id in (5, 6):
        try:
            is_err = by_id[req_id]["result"].get("isError")
            res = json.loads(by_id[req_id]["result"]["content"][0]["text"])
            if not is_err or "error" not in res:
                errors.append(f"MCP invalid limit (req {req_id}) did not return an error: {res}")
        except Exception as exc:
            errors.append(f"MCP invalid limit test (req {req_id}) exception: {exc}")

    try:
        st = json.loads(by_id[7]["result"]["content"][0]["text"])
        if not st.get("stats", {}).get("discoveries"):
            errors.append("MCP get_stats returned empty stats")
    except Exception as exc:
        errors.append(f"MCP get_stats failed: {exc}")


def main():
    parser = argparse.ArgumentParser(description="Validate Rhizome technical integrity.")
    parser.add_argument("--strict", action="store_true", help="Fail with non-zero exit code on warnings too.")
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    all_valid_ids: set[str] = set()
    json_data = {}

    # 1. Validate canonical JSON + Markdown frontmatter + ID uniqueness/sequence + MD<->JSON coherence
    for name, rel_dir, json_name, prefix, pad, req_fields in COLLECTIONS:
        try:
            items = load_json(json_name)
        except Exception as exc:
            errors.append(f"Failed to load data/{json_name}: {exc}")
            continue
        json_data[name] = items

        pat = re.compile(rf"^{re.escape(prefix)}-(\d{{{pad}}})$")
        json_ids = []
        seen_json = set()
        for it in items:
            rid = str(it.get("id", "")).strip()
            if not pat.match(rid):
                errors.append(f"data/{json_name}: invalid ID format {rid!r} (expected {prefix}-{'0'*pad})")
            if rid in seen_json:
                errors.append(f"data/{json_name}: duplicate ID {rid}")
            seen_json.add(rid)
            json_ids.append(rid)
            all_valid_ids.add(rid)

        # Sequence check
        nums = sorted(int(pat.match(r).group(1)) for r in seen_json if pat.match(r))
        if nums and nums != list(range(1, nums[-1] + 1)):
            missing = sorted(set(range(1, nums[-1] + 1)) - set(nums))
            warnings.append(f"data/{json_name}: non-contiguous ID sequence (missing: {missing[:10]})")

        # Markdown files check
        md_dir = ROOT / rel_dir
        if not md_dir.exists():
            errors.append(f"Missing directory: {rel_dir}")
            continue

        md_ids = set()
        for md_path in sorted(md_dir.glob("*.md")):
            if md_path.name == "README.md":
                continue
            fm, err = parse_frontmatter(md_path)
            if err:
                errors.append(f"{md_path.relative_to(ROOT)}: {err}")
                continue
            for f in req_fields:
                if f not in fm or str(fm[f]).strip() == "":
                    errors.append(f"{md_path.relative_to(ROOT)}: missing required frontmatter field '{f}'")
            rid = str(fm.get("id", "")).strip()
            if rid != md_path.stem:
                errors.append(f"{md_path.relative_to(ROOT)}: frontmatter id {rid!r} != filename stem {md_path.stem!r}")
            if rid in md_ids:
                errors.append(f"{rel_dir}: duplicate Markdown ID {rid}")
            md_ids.add(rid)

        if md_ids != seen_json:
            only_md = sorted(md_ids - seen_json)
            only_json = sorted(seen_json - md_ids)
            if only_md:
                errors.append(f"{name}: Markdown files missing from data/{json_name}: {only_md[:10]}")
            if only_json:
                errors.append(f"{name}: data/{json_name} IDs missing Markdown files: {only_json[:10]}")

    # RFCs, Experiments, Recaps
    for p in sorted((ROOT / "brainstorm").glob("RFC-*.md")):
        if p.name == "RFC-TEMPLATE.md":
            continue
        fm, err = parse_frontmatter(p)
        if err:
            errors.append(f"{p.relative_to(ROOT)}: {err}")
        elif fm.get("id"):
            all_valid_ids.add(str(fm["id"]).strip().upper())

    if (ROOT / "experiments").exists():
        for p in sorted((ROOT / "experiments").glob("EXP-*/README.md")):
            fm, err = parse_frontmatter(p)
            if err:
                errors.append(f"{p.relative_to(ROOT)}: {err}")
            elif fm.get("id"):
                all_valid_ids.add(str(fm["id"]).strip().upper())

    recaps = load_json("recaps.json")
    for it in recaps.get("entries", []) + recaps.get("archives", []):
        rid = str(it.get("id", "")).strip().upper()
        if rid:
            all_valid_ids.add(rid)
            if not re.match(r"^R-\d{4}$", rid):
                warnings.append(f"data/recaps.json: legacy recap archive ID outside R-xxxx format: {rid}")

    # 2. Cross-references & legacy migration warnings
    ref_preview_count = 0
    freetext_related = []
    for d in json_data.get("discoveries", []):
        did = d["id"]
        if str(d.get("preview", "")).strip() == "#REF!":
            ref_preview_count += 1
        for field in ("questions", "phenomena", "related_ids"):
            raw = str(d.get(field, "") or "").strip()
            if not raw or raw in ("—", "-"):
                continue
            for m in ID_TOKEN_RE.findall(raw):
                if m not in all_valid_ids:
                    errors.append(f"{did}.{field}: broken reference to unknown ID {m}")
            if field == "related_ids":
                tokens = [t.strip() for t in re.split(r"[,;]+", raw) if t.strip()]
                non_ids = [t for t in tokens if not ID_TOKEN_RE.fullmatch(t)]
                if non_ids:
                    freetext_related.append(f"{did}: {', '.join(non_ids)}")

    if ref_preview_count:
        warnings.append(f"data/discoveries.json: {ref_preview_count} entries contain legacy '#REF!' in preview")
    if freetext_related:
        warnings.append(f"data/discoveries.json: {len(freetext_related)} entries contain free-text labels in related_ids")

    for c in json_data.get("correlations", []):
        cid = c["id"]
        for field in ("element_1", "element_2", "questions"):
            raw = str(c.get(field, "") or "").strip()
            for m in ID_TOKEN_RE.findall(raw):
                if m not in all_valid_ids:
                    errors.append(f"{cid}.{field}: broken reference to unknown ID {m}")

    for h in json_data.get("hypotheses", []):
        hid = h["id"]
        for m in ID_TOKEN_RE.findall(str(h.get("related_ids", "") or "")):
            if m not in all_valid_ids:
                errors.append(f"{hid}.related_ids: broken reference to unknown ID {m}")

    for r in json_data.get("reviews", []):
        rid = r["id"]
        for field in ("target_ids", "produced_ids"):
            for m in ID_TOKEN_RE.findall(str(r.get(field, "") or "")):
                if m not in all_valid_ids:
                    errors.append(f"{rid}.{field}: broken reference to unknown ID {m}")

    # 3. data/index.json freshness
    try:
        idx = load_json("index.json")
        st = idx.get("stats", {})
        for key in ("discoveries", "correlations", "hypotheses", "reviews", "questions", "phenomena", "journal"):
            if st.get(key) != len(json_data.get(key, [])):
                errors.append(f"data/index.json stale: stats.{key}={st.get(key)} != {len(json_data.get(key, []))}")
    except Exception as exc:
        errors.append(f"Failed to validate data/index.json: {exc}")

    # 4. Internal HTML link & anchor verification in site/
    if not SITE.exists():
        errors.append("site/ directory does not exist (run scripts/build_site.py first)")
    else:
        required_assets = [
            SITE / "index.html",
            SITE / "favicon.svg",
            SITE / "data" / "index.json",
            SITE / "data" / "home.json",
            DATA / "home.json",
            SITE / "chantiers" / "index.html",
            SITE / "projets" / "index.html",
            SITE / "labo" / "index.html",
            SITE / "couverture" / "index.html",
            SITE / "archive" / "index.html",
            SITE / "archive" / "favicon.svg",
            SITE / "archive" / "search-index.json",
            SITE / "archive" / "data" / "index.json",
            SITE / "archive" / "data" / "graph-data.json",
            SITE / "archive" / "graph" / "index.html",
            SITE / "archive" / "assets" / "style.css",
            SITE / "archive" / "assets" / "app.js",
            SITE / "archive" / "assets" / "graph.js",
        ]
        for req in required_assets:
            if not req.exists():
                errors.append(f"Missing generated site asset: {req.relative_to(ROOT)}")

        html_files = [p for p in sorted(SITE.rglob("*.html")) if "recaps" not in p.relative_to(SITE).parts]
        page_ids = {}
        page_links = {}
        for hp in html_files:
            parser_html = LinkCollector()
            parser_html.feed(hp.read_text(encoding="utf-8"))
            rel_hp = hp.relative_to(SITE).as_posix()
            page_ids[rel_hp] = parser_html.ids
            page_links[rel_hp] = parser_html.links

        for rel_hp, links in page_links.items():
            base_dir = posixpath.dirname(rel_hp)
            for raw_href in links:
                href = html.unescape(raw_href).strip()
                if not href or href.startswith(("http://", "https://", "mailto:", "javascript:", "data:")):
                    continue
                path_part, _, frag = href.partition("#")
                path_part = path_part.split("?", 1)[0]
                if not path_part:
                    target_rel = rel_hp
                else:
                    target_rel = posixpath.normpath(posixpath.join(base_dir, unquote(path_part))).lstrip("/")
                target_fs = SITE / target_rel
                if target_fs.is_dir():
                    target_fs = target_fs / "index.html"
                    target_rel = posixpath.join(target_rel, "index.html")
                if not target_fs.exists():
                    errors.append(f"Broken internal link in site/{rel_hp}: {raw_href!r} -> site/{target_rel} not found")
                elif frag and target_rel in page_ids and frag not in page_ids[target_rel]:
                    errors.append(f"Broken anchor in site/{rel_hp}: {raw_href!r} (#{frag} not found in site/{target_rel})")

        # 4b. Security & Phase 4 checks: CSP on every generated HTML, zero innerHTML in JS, XSS escaping test, home.json verified-only
        for hp in html_files:
            raw_html = hp.read_text(encoding="utf-8")
            if 'http-equiv="Content-Security-Policy"' not in raw_html:
                errors.append(f"Missing CSP meta tag in site/{hp.relative_to(SITE).as_posix()}")

        for js_file in sorted(SITE.rglob("*.js")):
            js_txt = js_file.read_text(encoding="utf-8")
            if re.search(r"\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b", js_txt):
                errors.append(f"Unsafe DOM HTML sink found in site/{js_file.relative_to(SITE).as_posix()}")

        # Automated XSS payload escaping test against build_site.md_to_html & linkify_urls_and_ids
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_site as _bs
        xss_md = '<img src=x onerror=alert(1)>\n\n<script>alert(1)</script>\n\n[bad](javascript:alert(1))'
        xss_rendered = _bs.md_to_html(xss_md, "")
        if "<img" in xss_rendered or "<script" in xss_rendered or "javascript:" in xss_rendered.lower():
            errors.append("XSS test failed in build_site.md_to_html: unescaped HTML or javascript: URI survived")
        xss_linkified = _bs.linkify_urls_and_ids('<img src=x onerror=alert(1)> <script>alert(1)</script>', set(), "")
        if "<img" in xss_linkified or "<script" in xss_linkified:
            errors.append("XSS test failed in build_site.linkify_urls_and_ids: unescaped HTML survived")

        # home.json schema & 100% verified check
        try:
            home_obj = load_json("home.json")
            verified_slugs = set()
            for col_name in ("discoveries", "correlations", "hypotheses", "reviews", "questions", "phenomena", "journal"):
                for it in json_data.get(col_name, []):
                    if str(it.get("verification_status", "")).strip().lower() == "vérifiée":
                        verified_slugs.add(f"idees/{it['id'].lower()}.html")
            false_slugs = set()
            for col_name in ("discoveries", "correlations", "hypotheses", "reviews", "questions", "phenomena", "journal"):
                for it in json_data.get(col_name, []):
                    if str(it.get("verification_status", "")).strip().lower() == "fausse":
                        false_slugs.add(f"idees/{it['id'].lower()}.html")
                        false_slugs.add(str(it["id"]).lower())
            for entry in home_obj.get("semaine", []):
                url = str(entry.get("url") or "")
                if url not in verified_slugs:
                    errors.append(f"data/home.json semaine entry is not verified: {entry.get('url')!r}")
                if url in false_slugs or any(slug and slug in url.lower() for slug in false_slugs):
                    errors.append(f"data/home.json semaine entry is marked fausse and must be excluded: {entry.get('url')!r}")
            home_blob = json.dumps(home_obj, ensure_ascii=False).lower()
            for slug in sorted(false_slugs):
                if slug.startswith("idees/") and slug in home_blob:
                    errors.append(f"data/home.json contains a fausse entry: {slug}")
        except Exception as exc:
            errors.append(f"Failed to validate data/home.json: {exc}")

    # 5. MCP unit tests
    check_mcp(errors)

    # Summary
    print("=== Rhizome Technical Validation ===")
    print(f"Valid IDs indexed : {len(all_valid_ids)}")
    print(f"Errors            : {len(errors)}")
    print(f"Warnings          : {len(warnings)}")
    if warnings:
        print("\nWarnings (non-blocking):")
        for w in warnings:
            print(f"  [WARN] {w}")
    if errors:
        print("\nErrors (blocking):")
        for e in errors:
            print(f"  [ERR]  {e}")

    if errors or (args.strict and warnings):
        sys.exit(1)
    print("\nOK — all technical checks passed.")


if __name__ == "__main__":
    main()
