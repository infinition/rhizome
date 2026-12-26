#!/usr/bin/env python3
"""
scripts/collect.py — Collecte scientifique 100 % sans LLM pour Rhizome.

Lit les sources définies dans data/sources.yml, interroge leurs API ou flux
publics avec pagination complète sur la fenêtre demandée (par défaut 3 jours),
dédoublonne par DOI / identifiant arXiv / URL (inter-sources et contre
data/discoveries.json + data/inbox/*.json précédents), écrit la collecte du jour
dans data/inbox/YYYY-MM-DD.json et met à jour data/coverage.json (total_available,
fetched, new, read, retained, status ok/partiel/error, error, pending_failures).

Aucune dépendance externe requise (Python 3.10+ stdlib ; utilise PyYAML si présent).
"""

from __future__ import annotations

import argparse
import dataclasses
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

CONTACT_EMAIL = "infinition@users.noreply.github.com"
USER_AGENT = f"RhizomeBot/1.1 (https://github.com/infinition/rhizome; mailto:{CONTACT_EMAIL})"

ARXIV_DELAY_S = 3.0
CROSSREF_DELAY_S = 1.0
BIORXIV_DELAY_S = 0.5
OSF_DELAY_S = 0.5
OPENREVIEW_DELAY_S = 0.5


@dataclasses.dataclass
class CollectResult:
    items: list[dict[str, Any]]
    total_available: int
    partial: bool = False
    error: str = ""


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
    r"(?:arxiv\.org/(?:abs|pdf)/|arxiv:)?(\d{4}\.\d{4,5}|[a-z\-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?",
    re.IGNORECASE,
)


def normalize_doi(raw: str | None) -> str:
    if not raw:
        return ""
    m = DOI_RE.search(str(raw).strip())
    if not m:
        return ""
    return m.group(1).rstrip(".,;)").lower()


def normalize_arxiv_id(raw: str | None) -> str:
    if not raw:
        return ""
    m = ARXIV_ID_RE.search(str(raw).strip())
    if not m:
        return ""
    return m.group(1).lower()


def normalize_url(raw: str | None) -> str:
    if not raw:
        return ""
    u = str(raw).strip()
    u = re.sub(r"#.*$", "", u)
    return u.rstrip("/").lower()


def clean_text(raw: str | None, max_len: int | None = None) -> str:
    if not raw:
        return ""
    txt = html.unescape(str(raw))
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if max_len and len(txt) > max_len:
        return txt[: max_len - 1].rstrip() + "…"
    return txt


def load_seen_keys(exclude_inbox_date: str | None = None) -> tuple[set[str], set[str], set[str]]:
    seen_dois: set[str] = set()
    seen_arxiv: set[str] = set()
    seen_urls: set[str] = set()

    if DISCOVERIES_PATH.exists():
        try:
            discoveries = json.loads(DISCOVERIES_PATH.read_text(encoding="utf-8"))
            if isinstance(discoveries, list):
                for d in discoveries:
                    if not isinstance(d, dict):
                        continue
                    url = d.get("url") or d.get("source_url") or d.get("source") or ""
                    if url:
                        seen_urls.add(normalize_url(url))
                    for field in ("doi", "url", "source_url", "source"):
                        val = d.get(field)
                        if val:
                            doi = normalize_doi(str(val))
                            if doi:
                                seen_dois.add(doi)
                    if "arxiv.org" in str(url).lower():
                        aid = normalize_arxiv_id(str(url))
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
# HTTP helper with polite backoff on 429/5xx
# ---------------------------------------------------------------------------

def http_get(
    url: str,
    timeout: int = 20,
    accept: str | None = None,
    retries: int = 3,
    retry_delay: float = 3.0,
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
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                wait_s = retry_delay * (2 ** attempt)
                if retry_after and retry_after.isdigit():
                    wait_s = max(wait_s, float(retry_after))
                time.sleep(min(wait_s, 30.0))
                continue
            raise
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(retry_delay * (attempt + 1))
                continue
            raise
    assert last_exc is not None
    raise last_exc


# ---------------------------------------------------------------------------
# Date parsing helper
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


# ---------------------------------------------------------------------------
# Source collectors (full pagination)
# ---------------------------------------------------------------------------

def collect_arxiv(
    source: dict[str, Any],
    start_date: dt.date,
    timeout: int,
    last_call_ts: list[float],
) -> CollectResult:
    """Paginate arXiv Atom API with start=0,100,200... until published < start_date."""
    query = str(source.get("requete") or "").strip()
    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "arxiv": "http://arxiv.org/schemas/atom",
        "opensearch": "http://a9.com/-/spec/opensearch/1.1/",
    }
    page_size = 100
    max_pages = 30
    start = 0
    items: list[dict[str, Any]] = []
    seen_aids: set[str] = set()
    total_results_api = 0
    reached_window_end = False
    partial = False
    err_msg = ""

    for page_idx in range(max_pages):
        elapsed = time.monotonic() - last_call_ts[0]
        if last_call_ts[0] > 0 and elapsed < ARXIV_DELAY_S:
            time.sleep(ARXIV_DELAY_S - elapsed)

        params = urllib.parse.urlencode(
            {
                "search_query": query,
                "sortBy": "submittedDate",
                "sortOrder": "descending",
                "start": start,
                "max_results": page_size,
            }
        )
        url = f"{source['endpoint']}?{params}"
        try:
            raw, _ = http_get(url, timeout=timeout, accept="application/atom+xml", retries=3, retry_delay=4.0)
            last_call_ts[0] = time.monotonic()
        except Exception as exc:
            last_call_ts[0] = time.monotonic()
            if page_idx == 0:
                raise
            partial = True
            err_msg = clean_text(f"arXiv page start={start}: {type(exc).__name__}: {exc}", max_len=200)
            break

        root = ET.fromstring(raw)
        tr_text = root.findtext("opensearch:totalResults", default="", namespaces=ns) or ""
        if tr_text.strip().isdigit():
            total_results_api = int(tr_text.strip())

        entries = root.findall("atom:entry", ns)
        if not entries:
            reached_window_end = True
            break

        for entry in entries:
            entry_id = (entry.findtext("atom:id", default="", namespaces=ns) or "").strip()
            published_raw = (entry.findtext("atom:published", default="", namespaces=ns) or "").strip()
            pub_date = parse_iso_date(published_raw)

            if pub_date is not None and pub_date < start_date:
                reached_window_end = True
                break

            aid = normalize_arxiv_id(entry_id)
            if not aid or aid in seen_aids:
                continue
            seen_aids.add(aid)

            title = clean_text(entry.findtext("atom:title", default="", namespaces=ns) or "")
            summary = clean_text(entry.findtext("atom:summary", default="", namespaces=ns) or "", max_len=500)
            doi_raw = (entry.findtext("arxiv:doi", default="", namespaces=ns) or "").strip()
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

        start += len(entries)
        if reached_window_end:
            break
        if total_results_api > 0 and start >= total_results_api:
            reached_window_end = True
            break

    if not reached_window_end:
        partial = True
        if not err_msg:
            err_msg = f"Pagination arXiv interrompue après {max_pages} pages (start={start})"
        total_available = max(len(items) + 1, total_results_api)
    else:
        total_available = len(items)

    return CollectResult(items=items, total_available=total_available, partial=partial, error=err_msg)


def collect_biorxiv(
    source: dict[str, Any],
    start_date: dt.date,
    end_date: dt.date,
    timeout: int,
) -> CollectResult:
    """Paginate /details/biorxiv/{start}/{end}/{cursor} by raw collection length until cursor >= total."""
    endpoint = str(source["endpoint"]).rstrip("/")
    req = str(source.get("requete") or "")
    cat_filter = ""
    if "category:" in req:
        cat_filter = req.split("category:", 1)[1].strip().lower()

    items: list[dict[str, Any]] = []
    seen_dois: set[str] = set()
    cursor = 0
    total_raw = 0
    max_pages = 100
    completed = False
    partial = False
    err_msg = ""

    for page_idx in range(max_pages):
        if page_idx > 0:
            time.sleep(BIORXIV_DELAY_S)
        url = f"{endpoint}/{start_date.isoformat()}/{end_date.isoformat()}/{cursor}"
        try:
            raw, _ = http_get(url, timeout=timeout, accept="application/json", retries=3, retry_delay=3.0)
            payload = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            if page_idx == 0:
                raise
            partial = True
            err_msg = clean_text(f"bioRxiv cursor={cursor}: {type(exc).__name__}: {exc}", max_len=200)
            break

        messages = payload.get("messages") or []
        if messages and isinstance(messages[0], dict):
            raw_tot = messages[0].get("total", 0)
            try:
                total_raw = int(raw_tot)
            except (TypeError, ValueError):
                total_raw = 0

        collection = payload.get("collection") or []
        if not collection:
            completed = True
            break

        for rec in collection:
            rec_cat = str(rec.get("category") or "").strip().lower()
            if cat_filter and rec_cat != cat_filter:
                continue
            doi = normalize_doi(rec.get("doi"))
            if doi and doi in seen_dois:
                continue
            if doi:
                seen_dois.add(doi)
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

        cursor += len(collection)
        if total_raw <= 0 or cursor >= total_raw:
            completed = True
            break

    if not completed:
        partial = True
        if not err_msg:
            err_msg = f"Pagination bioRxiv interrompue à cursor={cursor}/{total_raw}"
        total_available = max(len(items) + 1, total_raw)
    else:
        total_available = len(items)

    return CollectResult(items=items, total_available=total_available, partial=partial, error=err_msg)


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


def collect_crossref(
    source: dict[str, Any],
    start_date: dt.date,
    end_date: dt.date,
    timeout: int,
    last_call_ts: list[float],
) -> CollectResult:
    """Paginate Crossref journal works with cursor=* and next-cursor until exhausted."""
    endpoint = str(source["endpoint"]).rstrip("/")
    cursor = "*"
    items: list[dict[str, Any]] = []
    seen_dois: set[str] = set()
    total_results = 0
    max_pages = 50
    partial = False
    err_msg = ""

    for page_idx in range(max_pages):
        elapsed = time.monotonic() - last_call_ts[0]
        if last_call_ts[0] > 0 and elapsed < CROSSREF_DELAY_S:
            time.sleep(CROSSREF_DELAY_S - elapsed)

        params = urllib.parse.urlencode(
            {
                "filter": f"from-pub-date:{start_date.isoformat()},until-pub-date:{end_date.isoformat()}",
                "rows": 100,
                "cursor": cursor,
                "mailto": CONTACT_EMAIL,
            }
        )
        url = f"{endpoint}?{params}"
        try:
            raw, _ = http_get(url, timeout=timeout, accept="application/json", retries=3, retry_delay=2.5)
            last_call_ts[0] = time.monotonic()
            payload = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            last_call_ts[0] = time.monotonic()
            if page_idx == 0:
                raise
            partial = True
            err_msg = clean_text(f"Crossref page {page_idx}: {type(exc).__name__}: {exc}", max_len=200)
            break

        msg = payload.get("message") or {}
        if page_idx == 0:
            try:
                total_results = int(msg.get("total-results", 0))
            except (TypeError, ValueError):
                total_results = 0

        works = msg.get("items") or []
        if not works:
            break

        for w in works:
            doi = normalize_doi(w.get("DOI"))
            if doi and doi in seen_dois:
                continue
            if doi:
                seen_dois.add(doi)
            titles = w.get("title") or []
            title = clean_text(titles[0] if isinstance(titles, list) and titles else str(titles))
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

        next_cursor = msg.get("next-cursor")
        if len(items) >= total_results or not next_cursor or next_cursor == cursor:
            break
        cursor = str(next_cursor)

    if len(items) < total_results:
        partial = True
        if not err_msg:
            err_msg = f"Crossref partiel: {len(items)}/{total_results}"

    return CollectResult(items=items, total_available=total_results, partial=partial, error=err_msg)


def collect_osf(source: dict[str, Any], start_date: dt.date, timeout: int) -> CollectResult:
    """Follow links.next on OSF Preprints until date_published < start_date."""
    endpoint = str(source["endpoint"]).rstrip("/") + "/"
    params = urllib.parse.urlencode({"sort": "-date_published", "page[size]": 100})
    next_url: str | None = f"{endpoint}?{params}"

    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    max_pages = 30
    reached_window_end = False
    partial = False
    err_msg = ""
    meta_total = 0

    for page_idx in range(max_pages):
        if not next_url:
            reached_window_end = True
            break
        if page_idx > 0:
            time.sleep(OSF_DELAY_S)
        try:
            raw, _ = http_get(next_url, timeout=timeout, accept="application/vnd.api+json", retries=2, retry_delay=2.5)
            payload = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            if page_idx == 0:
                raise
            partial = True
            err_msg = clean_text(f"OSF page {page_idx}: {type(exc).__name__}: {exc}", max_len=200)
            break

        meta = payload.get("meta") or {}
        if isinstance(meta.get("total"), int):
            meta_total = meta["total"]

        entries = payload.get("data") or []
        if not entries:
            reached_window_end = True
            break

        for entry in entries:
            eid = str(entry.get("id") or "")
            if eid and eid in seen_ids:
                continue
            attrs = entry.get("attributes") or {}
            links = entry.get("links") or {}
            pub_raw = str(attrs.get("date_published") or attrs.get("date_created") or "")
            pub_date = parse_iso_date(pub_raw)
            if pub_date is not None and pub_date < start_date:
                reached_window_end = True
                break
            title = clean_text(str(attrs.get("title") or ""))
            if not title:
                continue
            if eid:
                seen_ids.add(eid)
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

        if reached_window_end:
            break
        links_top = payload.get("links") or {}
        next_url = links_top.get("next") or None
        if not next_url:
            reached_window_end = True
            break

    if not reached_window_end:
        partial = True
        if not err_msg:
            err_msg = f"Pagination OSF interrompue après {max_pages} pages"
        total_available = max(len(items) + 1, meta_total)
    else:
        total_available = len(items)

    return CollectResult(items=items, total_available=total_available, partial=partial, error=err_msg)


def _or_val(field: Any) -> Any:
    if isinstance(field, dict) and "value" in field:
        return field["value"]
    return field


def collect_openreview(source: dict[str, Any], start_date: dt.date, timeout: int) -> CollectResult:
    """Paginate OpenReview /notes/search with offset and limit=100 (filtered by cdate >= start_date)."""
    endpoint = str(source["endpoint"])
    queries = ["world models", "continual learning", "neuromorphic", "transformer alternative"]
    start_ms = int(dt.datetime.combine(start_date, dt.time.min, tzinfo=dt.timezone.utc).timestamp() * 1000)

    seen_ids: set[str] = set()
    items: list[dict[str, Any]] = []
    last_err: Exception | None = None
    any_ok = False
    partial = False
    err_msgs: list[str] = []
    limit = 100
    max_pages_per_query = 5

    for q in queries:
        offset = 0
        for page_idx in range(max_pages_per_query):
            if page_idx > 0:
                time.sleep(OPENREVIEW_DELAY_S)
            params = urllib.parse.urlencode(
                {"term": q, "limit": limit, "offset": offset, "sort": "cdate:desc"}
            )
            url = f"{endpoint}?{params}"
            try:
                raw, _ = http_get(url, timeout=timeout, accept="application/json", retries=2, retry_delay=3.0)
                payload = json.loads(raw.decode("utf-8"))
                any_ok = True
            except Exception as exc:
                last_err = exc
                err_msgs.append(f"q={q} offset={offset}: {type(exc).__name__}")
                if page_idx > 0:
                    partial = True
                break

            notes = payload.get("notes") or []
            if not notes:
                break

            older_reached = False
            for note in notes:
                nid = str(note.get("forum") or note.get("id") or "")
                cdate = note.get("cdate") or note.get("tcdate") or 0
                if isinstance(cdate, (int, float)) and cdate > 0 and cdate < start_ms:
                    older_reached = True
                    continue
                if not nid or nid in seen_ids:
                    continue
                content = note.get("content") or {}
                title = clean_text(str(_or_val(content.get("title")) or ""))
                if not title:
                    continue
                seen_ids.add(nid)
                authors_raw = _or_val(content.get("authors")) or []
                authors = [str(a) for a in authors_raw[:8]] if isinstance(authors_raw, list) else []
                abstract = clean_text(str(_or_val(content.get("abstract")) or ""), max_len=500)
                pub_str = ""
                if isinstance(cdate, (int, float)) and cdate > 0:
                    pub_str = dt.datetime.fromtimestamp(cdate / 1000.0, tz=dt.timezone.utc).date().isoformat()
                items.append(
                    {
                        "source_id": source["id"],
                        "track": source.get("chantiers") or [],
                        "title": title,
                        "authors": authors,
                        "published": pub_str,
                        "doi": "",
                        "arxiv_id": "",
                        "url": f"https://openreview.net/forum?id={nid}",
                        "abstract": abstract,
                    }
                )

            offset += len(notes)
            if len(notes) < limit or older_reached:
                break
        time.sleep(OPENREVIEW_DELAY_S)

    if not any_ok and last_err is not None:
        raise last_err

    if err_msgs and any_ok:
        partial = True

    total_available = len(items) + (1 if partial else 0)
    return CollectResult(
        items=items,
        total_available=total_available,
        partial=partial,
        error="; ".join(err_msgs[:3]),
    )


class _SimpleLinkParser(HTMLParser):
    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.links: list[tuple[str, str]] = []
        self._in_a = False
        self._href = ""
        self._text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            href = dict(attrs).get("href") or ""
            if href:
                self._in_a = True
                self._href = urllib.parse.urljoin(self.base_url, href)
                self._text_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_a:
            self._text_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._in_a:
            text = clean_text("".join(self._text_parts))
            if len(text) >= 25 and self._href.startswith("http"):
                self.links.append((text, self._href))
            self._in_a = False
            self._href = ""
            self._text_parts = []


def _parse_rss_or_atom(raw: bytes, source: dict[str, Any], start_date: dt.date) -> list[dict[str, Any]]:
    root = ET.fromstring(raw)
    items: list[dict[str, Any]] = []

    rss_items = root.findall(".//item")
    if rss_items:
        for it in rss_items:
            title = clean_text(it.findtext("title") or "")
            link = (it.findtext("link") or "").strip()
            pub_raw = (it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date") or "").strip()
            pub_date = parse_iso_date(pub_raw)
            if pub_date and pub_date < start_date:
                continue
            desc = clean_text(it.findtext("description") or "", max_len=500)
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
    else:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall("atom:entry", ns):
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


def collect_collaboration(source: dict[str, Any], start_date: dt.date, timeout: int) -> CollectResult:
    endpoint = str(source["endpoint"])
    raw, ctype = http_get(endpoint, timeout=timeout, retries=2)

    if "xml" in ctype.lower() or raw.lstrip().startswith(b"<?xml") or b"<rss" in raw[:300] or b"<feed" in raw[:300]:
        items = _parse_rss_or_atom(raw, source, start_date)
        return CollectResult(items=items, total_available=len(items))

    html_text = raw.decode("utf-8", errors="replace")
    parser = _SimpleLinkParser(endpoint)
    parser.feed(html_text)

    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    date_in_url_re = re.compile(r"/(20\d{2})/(0[1-9]|1[0-2])(?:/(0[1-9]|[12]\d|3[01]))?/")
    for title, href in parser.links:
        nurl = normalize_url(href)
        if nurl in seen:
            continue
        if any(skip in nurl for skip in ("#", "mailto:", "twitter.com", "facebook.com", "youtube.com", "instagram.com", "linkedin.com", "privacy", "cookie")):
            continue
        m_date = date_in_url_re.search(href)
        pub_str = ""
        if m_date:
            y, mo, d = int(m_date.group(1)), int(m_date.group(2)), int(m_date.group(3) or 1)
            try:
                pub_d = dt.date(y, mo, d)
                if pub_d < start_date:
                    continue
                pub_str = pub_d.isoformat()
            except ValueError:
                pass
        seen.add(nurl)
        items.append(
            {
                "source_id": source["id"],
                "track": source.get("chantiers") or [],
                "title": title,
                "authors": [],
                "published": pub_str,
                "doi": "",
                "arxiv_id": "",
                "url": href,
                "abstract": "",
            }
        )
    return CollectResult(items=items, total_available=len(items))


# ---------------------------------------------------------------------------
# Coverage update
# ---------------------------------------------------------------------------

def load_coverage(path: Path) -> dict[str, Any]:
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {
        "schema_version": "1.1",
        "updated_at": None,
        "days": [],
        "pending_failures": [],
    }


def update_pending_failures(
    existing: list[dict[str, Any]],
    today_results: dict[str, dict[str, Any]],
    now_iso: str,
) -> list[dict[str, Any]]:
    by_sid: dict[str, dict[str, Any]] = {
        str(f.get("source_id")): dict(f) for f in existing if isinstance(f, dict) and f.get("source_id")
    }
    for sid, st in today_results.items():
        if st.get("status") == "ok":
            by_sid.pop(sid, None)
        else:
            prev = by_sid.get(sid)
            attempts = int(prev.get("attempts", 0)) + 1 if prev else 1
            by_sid[sid] = {
                "source_id": sid,
                "status": st.get("status", "error"),
                "first_failed_at": prev.get("first_failed_at", now_iso) if prev else now_iso,
                "last_failed_at": now_iso,
                "attempts": attempts,
                "last_error": st.get("error", "unknown error"),
            }
    return sorted(by_sid.values(), key=lambda x: x["source_id"])


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Collecte scientifique sans LLM pour Rhizome.")
    parser.add_argument("--days", type=int, default=3, help="Fenêtre de collecte en jours (défaut : 3).")
    parser.add_argument("--source", action="append", default=[], help="Limiter à une ou plusieurs source_id.")
    parser.add_argument("--timeout", type=int, default=20, help="Timeout HTTP en secondes par requête (défaut : 20).")
    parser.add_argument("--dry-run", action="store_true", help="Affiche les résultats sans écrire sur disque.")
    args = parser.parse_args(argv)

    today = dt.date.today()
    today_str = today.isoformat()
    start_date = today - dt.timedelta(days=max(1, args.days))
    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    sources = load_sources_yml(SOURCES_PATH)
    active_sources = [s for s in sources if s.get("actif", True)]
    if args.source:
        wanted = set(args.source)
        active_sources = [s for s in active_sources if s.get("id") in wanted]

    if not active_sources:
        print("Aucune source active trouvée.", file=sys.stderr)
        return 1

    # Full run replaces today's inbox cleanly; partial --source run merges with today's inbox
    full_run = not bool(args.source)
    seen_dois, seen_arxiv, seen_urls = load_seen_keys(exclude_inbox_date=today_str if full_run else None)

    new_items: list[dict[str, Any]] = []
    source_stats: dict[str, dict[str, Any]] = {}
    last_arxiv_ts = [0.0]
    last_crossref_ts = [0.0]

    print(f"Rhizome collector — {today_str} (fenêtre : {start_date.isoformat()} -> {today_str}, {args.days} j)")
    print(f"Sources actives : {len(active_sources)}")
    print("-" * 88)

    for src in active_sources:
        sid = str(src.get("id") or "unknown")
        stype = str(src.get("type") or "").strip().lower()
        try:
            if stype == "arxiv":
                res = collect_arxiv(src, start_date, args.timeout, last_arxiv_ts)
            elif stype == "biorxiv":
                res = collect_biorxiv(src, start_date, today, args.timeout)
            elif stype == "crossref":
                res = collect_crossref(src, start_date, today, args.timeout, last_crossref_ts)
            elif stype == "osf":
                res = collect_osf(src, start_date, args.timeout)
            elif stype == "openreview":
                res = collect_openreview(src, start_date, args.timeout)
            elif stype == "collaboration":
                res = collect_collaboration(src, start_date, args.timeout)
            else:
                raise ValueError(f"Unsupported source type: {stype}")

            kept_count = 0
            for it in res.items:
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

            fetched_n = len(res.items)
            avail_n = res.total_available
            if res.partial or fetched_n != avail_n:
                status = "partiel"
            else:
                status = "ok"

            source_stats[sid] = {
                "total_available": avail_n,
                "fetched": fetched_n,
                "new": kept_count,
                "read": 0,
                "retained": 0,
                "status": status,
                "error": res.error,
            }
            tag = "[OK]  " if status == "ok" else "[PART]"
            print(
                f"{tag} {sid:35s} avail={avail_n:4d}  fetched={fetched_n:4d}  new={kept_count:4d}"
                + (f"  ({res.error})" if res.error else "")
            )

        except Exception as exc:
            err_msg = clean_text(f"{type(exc).__name__}: {exc}", max_len=200)
            source_stats[sid] = {
                "total_available": 0,
                "fetched": 0,
                "new": 0,
                "read": 0,
                "retained": 0,
                "status": "error",
                "error": err_msg,
            }
            print(f"[ERR] {sid:35s} {err_msg}", file=sys.stderr)

    if args.dry_run:
        tot_avail = sum(s["total_available"] for s in source_stats.values())
        tot_fetched = sum(s["fetched"] for s in source_stats.values())
        tot_new = sum(s["new"] for s in source_stats.values())
        print("-" * 88)
        print(f"[DRY-RUN] avail={tot_avail}, fetched={tot_fetched}, new={tot_new}")
        return 0

    inbox_path = INBOX_DIR / f"{today_str}.json"
    existing_today_items: list[dict[str, Any]] = []
    if not full_run and inbox_path.exists():
        try:
            old_payload = json.loads(inbox_path.read_text(encoding="utf-8"))
            existing_today_items = list(old_payload.get("items") or [])
        except Exception:
            existing_today_items = []

    coverage = load_coverage(COVERAGE_PATH)
    days = [d for d in (coverage.get("days") or []) if isinstance(d, dict)]
    existing_day = next((d for d in days if d.get("date") == today_str), None)
    merged_sources: dict[str, dict[str, Any]] = {}
    if not full_run and existing_day and isinstance(existing_day.get("sources"), dict):
        merged_sources.update(existing_day["sources"])
    merged_sources.update(source_stats)

    total_available = sum(s.get("total_available", 0) for s in merged_sources.values())
    total_fetched = sum(s.get("fetched", 0) for s in merged_sources.values())
    total_new = sum(s.get("new", 0) for s in merged_sources.values())
    sources_ok = sum(1 for s in merged_sources.values() if s.get("status") == "ok")
    sources_partial = sum(1 for s in merged_sources.values() if s.get("status") == "partiel")
    sources_error = sum(1 for s in merged_sources.values() if s.get("status") == "error")

    all_today_items = existing_today_items + new_items
    INBOX_DIR.mkdir(parents=True, exist_ok=True)
    inbox_payload = {
        "schema_version": "1.1",
        "date": today_str,
        "generated_at": now_iso,
        "window_days": args.days,
        "totals": {
            "total_available": total_available,
            "fetched": total_fetched,
            "new": len(all_today_items),
            "duplicates": max(0, total_fetched - total_new),
            "sources_ok": sources_ok,
            "sources_partial": sources_partial,
            "sources_error": sources_error,
        },
        "items": all_today_items,
    }
    inbox_path.write_text(json.dumps(inbox_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    day_entry = {
        "date": today_str,
        "window_days": args.days,
        "totals": {
            "total_available": total_available,
            "fetched": total_fetched,
            "new": total_new,
            "read": sum(s.get("read", 0) for s in merged_sources.values()),
            "retained": sum(s.get("retained", 0) for s in merged_sources.values()),
            "sources_ok": sources_ok,
            "sources_partial": sources_partial,
            "sources_error": sources_error,
        },
        "sources": merged_sources,
    }
    days = [d for d in days if d.get("date") != today_str]
    days.append(day_entry)
    days.sort(key=lambda d: str(d.get("date") or ""))

    coverage["schema_version"] = "1.1"
    coverage["updated_at"] = now_iso
    coverage["days"] = days
    coverage["pending_failures"] = update_pending_failures(
        coverage.get("pending_failures") or [], source_stats, now_iso
    )
    COVERAGE_PATH.write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("-" * 88)
    print(
        f"Done ({today_str}, window={args.days}d): "
        f"avail={total_available}, fetched={total_fetched}, new={total_new}, "
        f"duplicates={max(0, total_fetched - total_new)}, "
        f"ok={sources_ok}, partial={sources_partial}, error={sources_error}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
