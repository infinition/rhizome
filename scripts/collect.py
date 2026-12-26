#!/usr/bin/env python3
"""
scripts/collect.py — Collecte scientifique 100 % sans LLM pour Rhizome.

Lit les sources définies dans data/sources.yml, interroge leurs API ou flux
publics, dédoublonne par DOI / identifiant arXiv / URL (inter-sources et contre
data/discoveries.json + data/inbox/*.json précédents), écrit la collecte du jour
dans data/inbox/YYYY-MM-DD.json et met à jour data/coverage.json (y compris
pending_failures).

Aucune dépendance externe requise (Python 3.10+ stdlib ; utilise PyYAML si présent).
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCES_PATH = ROOT / "data" / "sources.yml"
COVERAGE_PATH = ROOT / "data" / "coverage.json"
DISCOVERIES_PATH = ROOT / "data" / "discoveries.json"
INBOX_DIR = ROOT / "data" / "inbox"

USER_AGENT = "RhizomeBot/1.0 (https://github.com/infinition/rhizome; mailto:infinition@users.noreply.github.com)"
ARXIV_DELAY_S = 1.5
CROSSREF_DELAY_S = 1.0


# ---------------------------------------------------------------------------
# Minimal YAML parser for data/sources.yml (fallback when PyYAML is absent)
# ---------------------------------------------------------------------------

def _parse_yaml_scalar(raw: str) -> Any:
    val = raw.strip()
    if not val:
        return ""
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        return [_parse_yaml_scalar(part) for part in inner.split(",")]
    if val.lower() == "true":
        return True
    if val.lower() == "false":
        return False
    return val


def load_sources_yml(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text)
        return [s for s in (data.get("sources") or []) if isinstance(s, dict)]
    except Exception:
        pass

    sources: list[dict[str, Any]] = []
    in_sources = False
    current: dict[str, Any] | None = None

    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent == 0:
            if stripped.startswith("sources:"):
                in_sources = True
                continue
            elif in_sources:
                break
            continue

        if not in_sources:
            continue

        if stripped.startswith("- "):
            if current is not None:
                sources.append(current)
            current = {}
            rest = stripped[2:].strip()
            if ":" in rest:
                k, v = rest.split(":", 1)
                current[k.strip()] = _parse_yaml_scalar(v)
        elif current is not None and ":" in stripped:
            k, v = stripped.split(":", 1)
            current[k.strip()] = _parse_yaml_scalar(v)

    if current is not None:
        sources.append(current)
    return sources


# ---------------------------------------------------------------------------
# Normalization & Deduplication helpers
# ---------------------------------------------------------------------------

DOI_RE = re.compile(r"(10\.\d{4,9}/[-._;()/:A-Za-z0-9]+)", re.IGNORECASE)
ARXIV_ID_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf)/|arxiv:)?(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?",
    re.IGNORECASE,
)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def clean_text(text: str, max_len: int = 0) -> str:
    if not text:
        return ""
    s = html.unescape(TAG_RE.sub(" ", text))
    s = WS_RE.sub(" ", s).strip()
    if max_len > 0 and len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def normalize_doi(raw: str | None) -> str:
    if not raw:
        return ""
    s = raw.strip()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^doi:\s*", "", s, flags=re.IGNORECASE)
    s = s.strip().rstrip(".,;)")
    return s.lower()


def normalize_arxiv_id(raw: str | None) -> str:
    if not raw:
        return ""
    m = ARXIV_ID_RE.search(raw.strip())
    if not m:
        return ""
    return m.group(1).lower()


def normalize_url(raw: str | None) -> str:
    if not raw:
        return ""
    try:
        p = urllib.parse.urlsplit(raw.strip())
        scheme = (p.scheme or "https").lower()
        netloc = p.netloc.lower()
        path = p.path.rstrip("/")
        query = p.query
        return urllib.parse.urlunsplit((scheme, netloc, path, query, ""))
    except Exception:
        return raw.strip().rstrip("/").lower()


def load_existing_keys(exclude_inbox_date: str | None = None) -> tuple[set[str], set[str], set[str]]:
    seen_dois: set[str] = set()
    seen_arxiv: set[str] = set()
    seen_urls: set[str] = set()

    if DISCOVERIES_PATH.exists():
        try:
            discoveries = json.loads(DISCOVERIES_PATH.read_text(encoding="utf-8"))
            for d in discoveries:
                url = str(d.get("source_url") or "")
                if url:
                    seen_urls.add(normalize_url(url))
                    m_doi = DOI_RE.search(url)
                    if m_doi:
                        seen_dois.add(normalize_doi(m_doi.group(1)))
                    if "arxiv.org" in url.lower():
                        aid = normalize_arxiv_id(url)
                        if aid:
                            seen_arxiv.add(aid)
        except Exception:
            pass

    if INBOX_DIR.exists():
        for fp in sorted(INBOX_DIR.glob("*.json")):
            if exclude_inbox_date and fp.stem == exclude_inbox_date:
                continue
            try:
                payload = json.loads(fp.read_text(encoding="utf-8"))
                for it in payload.get("items") or []:
                    if it.get("doi"):
                        seen_dois.add(normalize_doi(it["doi"]))
                    if it.get("arxiv_id"):
                        seen_arxiv.add(normalize_arxiv_id(it["arxiv_id"]))
                    if it.get("url"):
                        seen_urls.add(normalize_url(it["url"]))
            except Exception:
                continue

    seen_dois.discard("")
    seen_arxiv.discard("")
    seen_urls.discard("")
    return seen_dois, seen_arxiv, seen_urls


# ---------------------------------------------------------------------------
# HTTP helper
# ---------------------------------------------------------------------------

def http_get(
    url: str,
    timeout: int = 15,
    accept: str | None = None,
    retries: int = 1,
    retry_delay: float = 2.0,
) -> tuple[bytes, str]:
    headers = {"User-Agent": USER_AGENT}
    if accept:
        headers["Accept"] = accept
    req = urllib.request.Request(url, headers=headers)
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                ctype = resp.headers.get("Content-Type", "")
                return data, ctype
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(retry_delay * (attempt + 1))
                continue
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(retry_delay)
                continue
            raise
    assert last_exc is not None
    raise last_exc


# ---------------------------------------------------------------------------
# Source collectors
# ---------------------------------------------------------------------------

def parse_iso_date(val: str | None) -> dt.date | None:
    if not val:
        return None
    s = val.strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        try:
            return dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S %Z", "%d %b %Y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def collect_arxiv(source: dict[str, Any], start_date: dt.date, timeout: int) -> list[dict[str, Any]]:
    query = str(source.get("requete") or "").strip()
    params = urllib.parse.urlencode(
        {
            "search_query": query,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
            "max_results": 25,
        }
    )
    url = f"{source['endpoint']}?{params}"
    raw, _ = http_get(url, timeout=timeout, accept="application/atom+xml", retries=2, retry_delay=3.0)
    root = ET.fromstring(raw)
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}

    items: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns):
        entry_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
        published_raw = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
        pub_date = parse_iso_date(published_raw)
        if pub_date and pub_date < start_date:
            continue

        aid = normalize_arxiv_id(entry_id)
        if not aid:
            continue
        doi_raw = entry.findtext("arxiv:doi", default="", namespaces=ns) or ""
        title = clean_text(entry.findtext("atom:title", default="", namespaces=ns) or "")
        summary = clean_text(entry.findtext("atom:summary", default="", namespaces=ns) or "", max_len=500)
        authors = [
            clean_text(a.findtext("atom:name", default="", namespaces=ns) or "")
            for a in entry.findall("atom:author", ns)
        ]
        authors = [a for a in authors if a][:8]

        items.append(
            {
                "source_id": source["id"],
                "track": source.get("chantiers") or [],
                "title": title,
                "authors": authors,
                "published": pub_date.isoformat() if pub_date else published_raw[:10],
                "doi": normalize_doi(doi_raw),
                "arxiv_id": aid,
                "url": f"https://arxiv.org/abs/{aid}",
                "abstract": summary,
            }
        )
    return items


def collect_biorxiv(source: dict[str, Any], start_date: dt.date, end_date: dt.date, timeout: int) -> list[dict[str, Any]]:
    endpoint = str(source["endpoint"]).rstrip("/")
    req = str(source.get("requete") or "")
    cat_filter = ""
    if "category:" in req:
        cat_filter = req.split("category:", 1)[1].strip().lower()

    items: list[dict[str, Any]] = []
    cursor = 0
    max_pages = 3
    for _ in range(max_pages):
        url = f"{endpoint}/{start_date.isoformat()}/{end_date.isoformat()}/{cursor}"
        if cat_filter:
            url += f"?category={urllib.parse.quote(cat_filter)}"
        raw, _ = http_get(url, timeout=timeout, accept="application/json", retries=2, retry_delay=3.0)
        payload = json.loads(raw.decode("utf-8"))
        collection = payload.get("collection") or []
        if not collection:
            break
        for rec in collection:
            rec_cat = str(rec.get("category") or "").strip().lower()
            if cat_filter and cat_filter not in rec_cat:
                continue
            doi = normalize_doi(rec.get("doi"))
            title = clean_text(str(rec.get("title") or ""))
            authors_raw = str(rec.get("authors") or "")
            authors = [a.strip() for a in authors_raw.split(";") if a.strip()][:8]
            pub = str(rec.get("date") or "")[:10]
            abstract = clean_text(str(rec.get("abstract") or ""), max_len=500)
            url_item = f"https://doi.org/{doi}" if doi else ""
            items.append(
                {
                    "source_id": source["id"],
                    "track": source.get("chantiers") or [],
                    "title": title,
                    "authors": authors,
                    "published": pub,
                    "doi": doi,
                    "arxiv_id": "",
                    "url": url_item,
                    "abstract": abstract,
                }
            )
        messages = payload.get("messages") or []
        total = int(messages[0].get("total", 0)) if messages and isinstance(messages[0], dict) else 0
        cursor += len(collection)
        if cursor >= total or len(collection) < 100:
            break
    return items


def _crossref_date(item: dict[str, Any]) -> str:
    for key in ("published-online", "published-print", "published", "issued", "created"):
        part = item.get(key)
        if isinstance(part, dict):
            dp = part.get("date-parts")
            if isinstance(dp, list) and dp and isinstance(dp[0], list) and dp[0]:
                parts = dp[0]
                if len(parts) >= 3:
                    return f"{parts[0]:04d}-{parts[1]:02d}-{parts[2]:02d}"
                if len(parts) == 2:
                    return f"{parts[0]:04d}-{parts[1]:02d}-01"
                if len(parts) == 1:
                    return f"{parts[0]:04d}-01-01"
    return ""


def collect_crossref(source: dict[str, Any], start_date: dt.date, timeout: int) -> list[dict[str, Any]]:
    endpoint = str(source["endpoint"]).rstrip("/")
    params = urllib.parse.urlencode(
        {
            "filter": f"from-pub-date:{start_date.isoformat()}",
            "rows": 20,
            "sort": "published",
            "order": "desc",
        }
    )
    url = f"{endpoint}?{params}"
    raw, _ = http_get(url, timeout=timeout, accept="application/json", retries=2, retry_delay=3.0)
    payload = json.loads(raw.decode("utf-8"))
    works = (payload.get("message") or {}).get("items") or []

    items: list[dict[str, Any]] = []
    for w in works:
        doi = normalize_doi(w.get("DOI"))
        titles = w.get("title") or []
        title = clean_text(str(titles[0])) if titles else ""
        if not title:
            continue
        authors = []
        for a in (w.get("author") or [])[:8]:
            name = " ".join(p for p in [a.get("given", ""), a.get("family", "")] if p).strip()
            if name:
                authors.append(name)
        pub = _crossref_date(w)
        abstract = clean_text(str(w.get("abstract") or ""), max_len=500)
        item_url = str(w.get("URL") or (f"https://doi.org/{doi}" if doi else ""))
        items.append(
            {
                "source_id": source["id"],
                "track": source.get("chantiers") or [],
                "title": title,
                "authors": authors,
                "published": pub,
                "doi": doi,
                "arxiv_id": "",
                "url": item_url,
                "abstract": abstract,
            }
        )
    return items


def collect_osf(source: dict[str, Any], start_date: dt.date, timeout: int) -> list[dict[str, Any]]:
    endpoint = str(source["endpoint"]).rstrip("/") + "/"
    params = urllib.parse.urlencode({"sort": "-date_published", "page[size]": 20})
    url = f"{endpoint}?{params}"
    raw, _ = http_get(url, timeout=timeout, accept="application/vnd.api+json", retries=1)
    payload = json.loads(raw.decode("utf-8"))

    items: list[dict[str, Any]] = []
    for entry in payload.get("data") or []:
        attrs = entry.get("attributes") or {}
        links = entry.get("links") or {}
        pub_raw = str(attrs.get("date_published") or attrs.get("date_created") or "")
        pub_date = parse_iso_date(pub_raw)
        if pub_date and pub_date < start_date:
            continue
        title = clean_text(str(attrs.get("title") or ""))
        if not title:
            continue
        doi = normalize_doi(attrs.get("doi") or links.get("preprint_doi"))
        item_url = str(links.get("html") or links.get("preprint_doi") or "")
        abstract = clean_text(str(attrs.get("description") or ""), max_len=500)
        items.append(
            {
                "source_id": source["id"],
                "track": source.get("chantiers") or [],
                "title": title,
                "authors": [],
                "published": pub_date.isoformat() if pub_date else pub_raw[:10],
                "doi": doi,
                "arxiv_id": "",
                "url": item_url,
                "abstract": abstract,
            }
        )
    return items


def _or_val(field: Any) -> Any:
    if isinstance(field, dict) and "value" in field:
        return field["value"]
    return field


def collect_openreview(source: dict[str, Any], start_date: dt.date, timeout: int) -> list[dict[str, Any]]:
    endpoint = str(source["endpoint"])
    queries = ["world models", "continual learning", "neuromorphic", "transformer alternative"]
    start_ms = int(dt.datetime.combine(start_date, dt.time.min, tzinfo=dt.timezone.utc).timestamp() * 1000)

    seen_ids: set[str] = set()
    items: list[dict[str, Any]] = []
    last_err: Exception | None = None
    any_ok = False

    for q in queries:
        params = urllib.parse.urlencode({"term": q, "limit": 15})
        url = f"{endpoint}?{params}"
        try:
            raw, _ = http_get(url, timeout=timeout, accept="application/json", retries=2, retry_delay=3.0)
            payload = json.loads(raw.decode("utf-8"))
            any_ok = True
        except Exception as exc:
            last_err = exc
            continue

        for note in payload.get("notes") or []:
            nid = str(note.get("forum") or note.get("id") or "")
            if not nid or nid in seen_ids:
                continue
            cdate = note.get("cdate") or note.get("tcdate") or 0
            if isinstance(cdate, (int, float)) and cdate > 0 and cdate < start_ms:
                continue
            content = note.get("content") or {}
            title = clean_text(str(_or_val(content.get("title")) or ""))
            if not title:
                continue
            seen_ids.add(nid)
            authors_val = _or_val(content.get("authors")) or []
            authors = [str(a) for a in authors_val][:8] if isinstance(authors_val, list) else []
            abstract = clean_text(str(_or_val(content.get("abstract")) or ""), max_len=500)
            pub = (
                dt.datetime.fromtimestamp(cdate / 1000, tz=dt.timezone.utc).date().isoformat()
                if isinstance(cdate, (int, float)) and cdate > 0
                else ""
            )
            items.append(
                {
                    "source_id": source["id"],
                    "track": source.get("chantiers") or [],
                    "title": title,
                    "authors": authors,
                    "published": pub,
                    "doi": "",
                    "arxiv_id": "",
                    "url": f"https://openreview.net/forum?id={nid}",
                    "abstract": abstract,
                }
            )

    if not any_ok and last_err is not None:
        raise last_err
    return items


class _SimpleLinkParser(HTMLParser):
    """Extract alternate RSS/Atom feeds and recent headline links from an HTML page."""

    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.feeds: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._in_a = False
        self._href = ""
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        if t == "link":
            rel = attr_map.get("rel", "").lower()
            ltype = attr_map.get("type", "").lower()
            href = attr_map.get("href", "").strip()
            if "alternate" in rel and ("rss" in ltype or "atom" in ltype or "xml" in ltype) and href:
                self.feeds.append(urllib.parse.urljoin(self.base_url, href))
        elif t == "a":
            href = attr_map.get("href", "").strip()
            if href and not href.startswith(("#", "javascript:", "mailto:")):
                self._in_a = True
                self._href = urllib.parse.urljoin(self.base_url, href)
                self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._in_a:
            text = clean_text("".join(self._buf))
            if text and len(text) >= 20:
                self.links.append((self._href, text))
            self._in_a = False
            self._href = ""
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._in_a:
            self._buf.append(data)


def _parse_rss_or_atom(raw: bytes, source: dict[str, Any], start_date: dt.date) -> list[dict[str, Any]]:
    root = ET.fromstring(raw)
    tag_local = root.tag.split("}")[-1].lower()
    items: list[dict[str, Any]] = []

    if tag_local == "rss" or root.find("channel") is not None:
        ch = root.find("channel")
        channel = ch if ch is not None else root
        for it in channel.findall("item")[:25]:
            title = clean_text(it.findtext("title") or "")
            link = (it.findtext("link") or "").strip()
            pub_raw = (it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date") or "").strip()
            pub_date = parse_iso_date(pub_raw)
            if pub_date and pub_date < start_date:
                continue
            desc = clean_text(it.findtext("description") or "", max_len=500)
            if not title or not link:
                continue
            m_doi = DOI_RE.search(link + " " + desc)
            aid = normalize_arxiv_id(link + " " + desc) if "arxiv" in (link + " " + desc).lower() else ""
            items.append(
                {
                    "source_id": source["id"],
                    "track": source.get("chantiers") or [],
                    "title": title,
                    "authors": [],
                    "published": pub_date.isoformat() if pub_date else "",
                    "doi": normalize_doi(m_doi.group(1)) if m_doi else "",
                    "arxiv_id": aid,
                    "url": link,
                    "abstract": desc,
                }
            )
    elif tag_local == "feed":
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall("atom:entry", ns)[:25]:
            title = clean_text(entry.findtext("atom:title", default="", namespaces=ns) or "")
            link_el = entry.find("atom:link", ns)
            link = (link_el.attrib.get("href", "") if link_el is not None else "").strip()
            pub_raw = (
                entry.findtext("atom:published", default="", namespaces=ns)
                or entry.findtext("atom:updated", default="", namespaces=ns)
                or ""
            ).strip()
            pub_date = parse_iso_date(pub_raw)
            if pub_date and pub_date < start_date:
                continue
            desc = clean_text(
                entry.findtext("atom:summary", default="", namespaces=ns)
                or entry.findtext("atom:content", default="", namespaces=ns)
                or "",
                max_len=500,
            )
            if not title or not link:
                continue
            items.append(
                {
                    "source_id": source["id"],
                    "track": source.get("chantiers") or [],
                    "title": title,
                    "authors": [],
                    "published": pub_date.isoformat() if pub_date else "",
                    "doi": "",
                    "arxiv_id": "",
                    "url": link,
                    "abstract": desc,
                }
            )
    return items


def collect_collaboration(source: dict[str, Any], start_date: dt.date, timeout: int) -> list[dict[str, Any]]:
    endpoint = str(source["endpoint"])
    raw, ctype = http_get(endpoint, timeout=timeout, retries=1)

    if "xml" in ctype.lower() or raw.lstrip().startswith(b"<?xml") or b"<rss" in raw[:300] or b"<feed" in raw[:300]:
        return _parse_rss_or_atom(raw, source, start_date)

    html_text = raw.decode("utf-8", errors="replace")
    parser = _SimpleLinkParser(endpoint)
    parser.feed(html_text)

    for feed_url in parser.feeds[:2]:
        try:
            f_raw, _ = http_get(feed_url, timeout=timeout, retries=0)
            rss_items = _parse_rss_or_atom(f_raw, source, start_date)
            if rss_items:
                return rss_items
        except Exception:
            continue

    base_host = urllib.parse.urlsplit(endpoint).netloc.lower()
    items: list[dict[str, Any]] = []
    seen_u: set[str] = set()
    for href, title in parser.links:
        p = urllib.parse.urlsplit(href)
        if p.netloc.lower() != base_host:
            continue
        if len(p.path.strip("/").split("/")) < 2:
            continue
        nu = normalize_url(href)
        if nu in seen_u:
            continue
        seen_u.add(nu)
        m_date = re.search(r"/(20\d{2})[/-](\d{2})[/-](\d{2})/", href)
        pub = f"{m_date.group(1)}-{m_date.group(2)}-{m_date.group(3)}" if m_date else ""
        if pub:
            d = parse_iso_date(pub)
            if d and d < start_date:
                continue
        items.append(
            {
                "source_id": source["id"],
                "track": source.get("chantiers") or [],
                "title": title[:240],
                "authors": [],
                "published": pub,
                "doi": "",
                "arxiv_id": "",
                "url": href,
                "abstract": "",
            }
        )
        if len(items) >= 15:
            break
    return items


# ---------------------------------------------------------------------------
# Coverage update
# ---------------------------------------------------------------------------

def load_coverage() -> dict[str, Any]:
    if COVERAGE_PATH.exists():
        return json.loads(COVERAGE_PATH.read_text(encoding="utf-8"))
    return {
        "schema_version": "1.0",
        "updated_at": "",
        "description": (
            "Couverture de la collecte : par jour et par source, nombre récupéré, lu, retenu, "
            "et échecs. Un échec reste dans pending_failures tant qu'il n'est pas rattrapé. "
            "routines_status suit l'exécution des routines de l'équipe."
        ),
        "days": [],
        "pending_failures": [],
        "routines_status": {},
    }


def update_pending_failures(
    pending: list[dict[str, Any]],
    source_results: dict[str, dict[str, Any]],
    now_iso: str,
) -> list[dict[str, Any]]:
    by_id: dict[str, dict[str, Any]] = {
        str(p["source_id"]): dict(p) for p in pending if isinstance(p, dict) and p.get("source_id")
    }
    for sid, res in source_results.items():
        if res["status"] == "ok":
            by_id.pop(sid, None)
        else:
            prev = by_id.get(sid)
            if prev:
                prev["last_failed_at"] = now_iso
                prev["attempts"] = int(prev.get("attempts", 1)) + 1
                prev["error"] = res.get("error", "unknown error")
            else:
                by_id[sid] = {
                    "source_id": sid,
                    "first_failed_at": now_iso,
                    "last_failed_at": now_iso,
                    "attempts": 1,
                    "error": res.get("error", "unknown error"),
                }
    return [by_id[k] for k in sorted(by_id.keys())]


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="Rhizome non-LLM scientific collector.")
    parser.add_argument("--days", type=int, default=7, help="Lookback window in days (default: 7).")
    parser.add_argument("--date", type=str, default="", help="Override collection date YYYY-MM-DD (default: today).")
    parser.add_argument("--retry-failures", action="store_true", help="Only re-run sources in pending_failures.")
    parser.add_argument("--source", action="append", default=[], help="Filter specific source ID(s).")
    parser.add_argument("--timeout", type=int, default=15, help="HTTP timeout in seconds (default: 15).")
    args = parser.parse_args()

    now_local = dt.datetime.now().astimezone()
    now_iso = now_local.isoformat(timespec="seconds")
    today_str = args.date or now_local.date().isoformat()
    end_date = dt.date.fromisoformat(today_str)
    start_date = end_date - dt.timedelta(days=max(1, args.days))

    sources = [s for s in load_sources_yml(SOURCES_PATH) if s.get("actif", True) is not False]
    coverage = load_coverage()

    if args.retry_failures:
        failing_ids = {p["source_id"] for p in (coverage.get("pending_failures") or []) if isinstance(p, dict)}
        sources = [s for s in sources if s["id"] in failing_ids]
        if not sources:
            print("No pending failures to retry.")
            return 0
    elif args.source:
        wanted = set(args.source)
        sources = [s for s in sources if s["id"] in wanted]

    preserve_today = args.retry_failures or bool(args.source)
    seen_dois, seen_arxiv, seen_urls = load_existing_keys(
        exclude_inbox_date=None if preserve_today else today_str
    )

    inbox_path = INBOX_DIR / f"{today_str}.json"
    existing_today_items: list[dict[str, Any]] = []
    if preserve_today and inbox_path.exists():
        try:
            existing_today_items = json.loads(inbox_path.read_text(encoding="utf-8")).get("items") or []
        except Exception:
            existing_today_items = []

    new_items: list[dict[str, Any]] = []
    source_stats: dict[str, dict[str, Any]] = {}
    last_arxiv_ts = 0.0
    last_crossref_ts = 0.0

    for src in sources:
        sid = str(src["id"])
        stype = str(src.get("type") or "").lower()

        if stype == "arxiv" and last_arxiv_ts > 0:
            elapsed = time.monotonic() - last_arxiv_ts
            if elapsed < ARXIV_DELAY_S:
                time.sleep(ARXIV_DELAY_S - elapsed)
        elif stype == "crossref" and last_crossref_ts > 0:
            elapsed = time.monotonic() - last_crossref_ts
            if elapsed < CROSSREF_DELAY_S:
                time.sleep(CROSSREF_DELAY_S - elapsed)

        try:
            if stype == "arxiv":
                fetched_items = collect_arxiv(src, start_date, args.timeout)
                last_arxiv_ts = time.monotonic()
            elif stype == "biorxiv":
                fetched_items = collect_biorxiv(src, start_date, end_date, args.timeout)
            elif stype == "crossref":
                fetched_items = collect_crossref(src, start_date, args.timeout)
                last_crossref_ts = time.monotonic()
            elif stype == "osf":
                fetched_items = collect_osf(src, start_date, args.timeout)
            elif stype == "openreview":
                fetched_items = collect_openreview(src, start_date, args.timeout)
            elif stype == "collaboration":
                fetched_items = collect_collaboration(src, start_date, args.timeout)
            else:
                raise ValueError(f"Unsupported source type: {stype}")

            kept_count = 0
            for it in fetched_items:
                doi = normalize_doi(it.get("doi"))
                aid = normalize_arxiv_id(it.get("arxiv_id"))
                nurl = normalize_url(it.get("url"))

                is_dup = False
                if doi and doi in seen_dois:
                    is_dup = True
                elif aid and aid in seen_arxiv:
                    is_dup = True
                elif not doi and not aid and nurl and nurl in seen_urls:
                    is_dup = True

                if is_dup:
                    continue

                if doi:
                    seen_dois.add(doi)
                if aid:
                    seen_arxiv.add(aid)
                if nurl:
                    seen_urls.add(nurl)

                it["doi"] = doi
                it["arxiv_id"] = aid
                new_items.append(it)
                kept_count += 1

            source_stats[sid] = {
                "fetched": len(fetched_items),
                "new": kept_count,
                "read": 0,
                "retained": 0,
                "status": "ok",
            }
            print(f"[OK]  {sid:35s} fetched={len(fetched_items):3d}  new={kept_count:3d}")

        except Exception as exc:
            err_msg = clean_text(f"{type(exc).__name__}: {exc}", max_len=200)
            source_stats[sid] = {
                "fetched": 0,
                "new": 0,
                "read": 0,
                "retained": 0,
                "status": "error",
                "error": err_msg,
            }
            print(f"[ERR] {sid:35s} {err_msg}")

    days = coverage.get("days") or []
    existing_day = next((d for d in days if d.get("date") == today_str), None)
    if preserve_today and existing_day and isinstance(existing_day.get("sources"), dict):
        merged_sources = dict(existing_day["sources"])
        merged_sources.update(source_stats)
    else:
        merged_sources = source_stats

    total_fetched = sum(s.get("fetched", 0) for s in merged_sources.values())
    total_new = sum(s.get("new", 0) for s in merged_sources.values())
    sources_ok = sum(1 for s in merged_sources.values() if s.get("status") == "ok")
    sources_error = sum(1 for s in merged_sources.values() if s.get("status") != "ok")

    all_today_items = existing_today_items + new_items
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    inbox_payload = {
        "schema_version": "1.0",
        "date": today_str,
        "generated_at": now_iso,
        "window_days": args.days,
        "totals": {
            "fetched": total_fetched,
            "new": len(all_today_items),
            "duplicates": max(0, total_fetched - total_new),
            "sources_ok": sources_ok,
            "sources_error": sources_error,
        },
        "items": all_today_items,
    }
    inbox_path.write_text(json.dumps(inbox_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    day_entry = {
        "date": today_str,
        "window_days": args.days,
        "totals": {
            "fetched": total_fetched,
            "new": total_new,
            "read": sum(s.get("read", 0) for s in merged_sources.values()),
            "retained": sum(s.get("retained", 0) for s in merged_sources.values()),
            "sources_ok": sources_ok,
            "sources_error": sources_error,
        },
        "sources": merged_sources,
    }
    days = [d for d in days if d.get("date") != today_str]
    days.append(day_entry)
    days.sort(key=lambda d: str(d.get("date") or ""))

    coverage["updated_at"] = now_iso
    coverage["days"] = days
    coverage["pending_failures"] = update_pending_failures(
        coverage.get("pending_failures") or [], source_stats, now_iso
    )
    COVERAGE_PATH.write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("-" * 72)
    print(
        f"Done ({today_str}, window={args.days}d): "
        f"fetched={total_fetched}, new={total_new}, duplicates={max(0, total_fetched - total_new)}, "
        f"ok={sources_ok}, error={sources_error}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
