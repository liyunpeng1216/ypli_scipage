#!/usr/bin/env python3
"""
同步论文数据到 data/publications.json

数据源（按配置启用）：
  - ORCID 公共 API
  - Web of Science Starter API（需要 WOS_API_KEY）
  - ResearchGate 本地导入（BibTeX / RIS / JSON / DOI 列表）
  - OpenAlex（用于补全作者、期刊、开放获取 PDF 等信息）
  - data/manual-publications.json（人工置顶、覆盖、排除、手动条目）

用法：
  python tools/sync_publications.py
  python tools/sync_publications.py --config data/sync-config.json
  python tools/sync_publications.py --dry-run

脚本只使用 Python 标准库，不需要安装第三方包。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "data" / "sync-config.json"
DEFAULT_OUTPUT = ROOT / "data" / "publications.json"
DEFAULT_MANUAL = ROOT / "data" / "manual-publications.json"
CACHE_PATH = ROOT / "data" / "cache" / "openalex.json"

ORCID_BASE = "https://pub.orcid.org/v3.0"
WOS_BASE = "https://api.clarivate.com/apis/wos-starter/v1/documents"
OPENALEX_BASE = "https://api.openalex.org"
USER_AGENT = "research-homepage-sync/1.1"


class SourceError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# 基础 IO 与通用工具
# ---------------------------------------------------------------------------


def log(message: str) -> None:
    print(message, flush=True)


def warn(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def load_json(path: Path, default: Any) -> Any:
    try:
        with path.open("r", encoding="utf-8-sig") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return default
    except json.JSONDecodeError as exc:
        warn(f"[警告] 无法解析 {path}：{exc}")
        return default


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    tmp.replace(path)


def load_dotenv(path: Path) -> None:
    """读取项目根目录 .env，不覆盖已经存在的环境变量。"""
    if not path.exists():
        return
    try:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


def parse_int(value: Any, fallback: int | None = None) -> int | None:
    if isinstance(value, bool):
        return fallback
    if isinstance(value, (int, float)):
        return int(value)
    match = re.search(r"\d{4}", str(value or ""))
    return int(match.group(0)) if match else fallback


def clean_text(value: Any, max_length: int = 2000) -> str:
    if value is None:
        return ""
    text = html.unescape(str(value))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_length]


def clean_doi(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip().lower()
    text = urllib.parse.unquote(text)
    text = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", text)
    text = re.sub(r"[\s,;]+$", "", text)
    if not text.startswith("10."):
        return ""
    return text


def normalize_title(value: Any) -> str:
    text = clean_text(value).lower()
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def make_id(record: dict[str, Any]) -> str:
    doi = clean_doi(record.get("doi"))
    if doi:
        return "doi:" + doi
    if record.get("wosUid"):
        return "wos:" + str(record["wosUid"]).lower()
    return "title:" + normalize_title(record.get("title"))[:120]


def dedupe_key(record: dict[str, Any]) -> str:
    doi = clean_doi(record.get("doi"))
    if doi:
        return "doi:" + doi
    return "title:" + normalize_title(record.get("title")) + "|" + str(record.get("year") or "")


def normalize_type(value: Any) -> str:
    text = str(value or "").strip().lower().replace("_", "-")
    mapping = {
        "article": "journal-article",
        "journal article": "journal-article",
        "journal-article": "journal-article",
        "review": "review",
        "preprint": "preprint",
        "proceedings-article": "conference-paper",
        "proceedings paper": "conference-paper",
        "conference-paper": "conference-paper",
        "conference paper": "conference-paper",
        "conference-abstract": "conference-abstract",
        "book-chapter": "book-chapter",
        "book chapter": "book-chapter",
        "book": "book",
        "dataset": "dataset",
        "software": "software",
        "patent": "patent",
        "dissertation": "dissertation",
        "other": "other",
        "jour": "journal-article",
        "conf": "conference-paper",
        "cpaper": "conference-paper",
        "chap": "book-chapter",
        "incollection": "book-chapter",
        "thes": "dissertation",
        "rprt": "other",
    }
    return mapping.get(text, text or "other")


def normalize_topics(value: Any) -> list[str]:
    if isinstance(value, str):
        items = re.split(r"[,;]+", value)
    elif isinstance(value, (list, tuple)):
        items = [str(item) for item in value]
    else:
        items = []
    return [item.strip() for item in items if item.strip()]


def normalize_authors(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, (list, tuple)):
        names: list[str] = []
        for item in value:
            if isinstance(item, dict):
                name = item.get("displayName") or item.get("display_name") or item.get("name") or ""
                mark = "*" if item.get("is_corresponding") or item.get("corresponding") else ""
                if name:
                    names.append(clean_text(name) + mark)
            elif item:
                names.append(clean_text(item))
        return ", ".join(names)
    return clean_text(value)


def normalize_publication(item: dict[str, Any], default_source: str) -> dict[str, Any] | None:
    title = clean_text(item.get("title") or item.get("name"))
    if not title:
        return None

    authors = normalize_authors(item.get("authors") or item.get("author"))
    venue = clean_text(
        item.get("venue")
        or item.get("journal")
        or item.get("sourceTitle")
        or item.get("container-title")
        or item.get("publisher")
    )
    year = parse_int(item.get("year") or item.get("publicationYear") or item.get("date"))
    doi = clean_doi(item.get("doi") or item.get("DOI"))
    url = clean_text(item.get("url") or item.get("link") or item.get("URL"))
    pdf = clean_text(item.get("pdf") or item.get("pdf_url") or item.get("fulltext"))
    image = clean_text(item.get("image") or item.get("figure") or item.get("thumb"))
    image_alt = clean_text(item.get("imageAlt") or item.get("image_alt")) or (title if image else "")
    pub_type = normalize_type(item.get("type") or item.get("documentType") or "journal-article")
    topics = normalize_topics(item.get("topics") or item.get("topic"))
    keywords_value = item.get("keywords") or item.get("authorKeywords") or []

    source_value = item.get("source")
    if isinstance(source_value, str):
        sources = [source_value]
    elif isinstance(source_value, list):
        sources = [str(item) for item in source_value if item]
    else:
        sources = [default_source]

    record: dict[str, Any] = {
        "title": title,
        "authors": authors,
        "venue": venue,
        "year": year,
        "type": pub_type,
        "doi": doi,
        "url": url or (f"https://doi.org/{doi}" if doi else ""),
        "pdf": pdf,
        "image": image,
        "imageAlt": image_alt,
        "topics": topics,
        "source": sources,
    }
    if item.get("wosUid"):
        record["wosUid"] = str(item["wosUid"])
    if keywords_value:
        if isinstance(keywords_value, str):
            keywords_value = re.split(r"[,;]+", keywords_value)
        if isinstance(keywords_value, (list, tuple)):
            record["keywords"] = [clean_text(keyword) for keyword in keywords_value if clean_text(keyword)]
    if item.get("placeholder"):
        record["placeholder"] = True
    record["id"] = make_id(record)
    return record


def merge_record(store: dict[str, dict[str, Any]], record: dict[str, Any]) -> None:
    key = dedupe_key(record)
    existing_key = key if key in store else None

    # 不同数据源可能一边有 DOI、一边只有标题；尝试按标题 + 年份合并。
    if existing_key is None:
        title_key = normalize_title(record.get("title"))
        year = parse_int(record.get("year"))
        for candidate_key, candidate in store.items():
            if normalize_title(candidate.get("title")) != title_key:
                continue
            candidate_year = parse_int(candidate.get("year"))
            if year and candidate_year and year != candidate_year:
                continue
            existing_key = candidate_key
            break

    if existing_key is None:
        store[key] = record
        return

    existing = store[existing_key]
    for field in ("authors", "venue", "year", "type", "doi", "url", "pdf", "image", "imageAlt", "wosUid"):
        if not existing.get(field) and record.get(field):
            existing[field] = record[field]

    # 作者信息中带有通讯作者标记的版本优先，方便在页面上展示 *。
    if record.get("authors") and "*" in record["authors"] and "*" not in (existing.get("authors") or ""):
        existing["authors"] = record["authors"]

    existing_sources = existing.get("source") or []
    for source in record.get("source") or []:
        if source not in existing_sources:
            existing_sources.append(source)
    existing["source"] = existing_sources

    existing_topics = existing.get("topics") or []
    for topic in record.get("topics") or []:
        if topic not in existing_topics:
            existing_topics.append(topic)
    existing["topics"] = existing_topics

    existing_keywords = existing.get("keywords") or []
    for keyword in record.get("keywords") or []:
        if keyword not in existing_keywords:
            existing_keywords.append(keyword)
    if existing_keywords:
        existing["keywords"] = existing_keywords

    if record.get("placeholder") is False:
        existing.pop("placeholder", None)

    # 如果合并后补上了 DOI，把记录放到更稳定的 DOI 键下。
    new_key = dedupe_key(existing)
    if new_key != existing_key:
        store.pop(existing_key, None)
        store[new_key] = existing


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------


def http_json(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    retries: int = 3,
    retry_statuses: tuple[int, ...] = (429, 500, 502, 503, 504),
) -> Any:
    request_headers = {
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    if headers:
        request_headers.update(headers)

    last_error: Exception | None = None
    for attempt in range(retries + 1):
        request = urllib.request.Request(url, headers=request_headers)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
                charset = response.headers.get_content_charset() or "utf-8"
                return json.loads(raw.decode(charset, errors="replace"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:400]
            last_error = SourceError(f"HTTP {exc.code}: {body}")
            if exc.code in retry_statuses and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise last_error from exc
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise SourceError(str(exc)) from exc
    raise SourceError(str(last_error) if last_error else "unknown network error")


# ---------------------------------------------------------------------------
# BibTeX / RIS 解析（用于 ResearchGate 导入）
# ---------------------------------------------------------------------------


ACCENT_MAP = {
    "'": {"a": "á", "e": "é", "i": "í", "o": "ó", "u": "ú", "y": "ý", "A": "Á", "E": "É", "I": "Í", "O": "Ó", "U": "Ú", "Y": "Ý"},
    "`": {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù", "A": "À", "E": "È", "I": "Ì", "O": "Ò", "U": "Ù"},
    "^": {"a": "â", "e": "ê", "i": "î", "o": "ô", "u": "û", "A": "Â", "E": "Ê", "I": "Î", "O": "Ô", "U": "Û"},
    '"': {"a": "ä", "e": "ë", "i": "ï", "o": "ö", "u": "ü", "y": "ÿ", "A": "Ä", "E": "Ë", "I": "Ï", "O": "Ö", "U": "Ü"},
    "~": {"a": "ã", "n": "ñ", "o": "õ", "A": "Ã", "N": "Ñ", "O": "Õ"},
}


def latex_to_text(value: str) -> str:
    text = value.replace("\\&", "&").replace("\\%", "%").replace("\\_", "_").replace("\\#", "#").replace("\\$", "$")

    def accent_replace(match: re.Match[str]) -> str:
        accent, letter = match.group(1), match.group(2)
        return ACCENT_MAP.get(accent, {}).get(letter, letter)

    text = re.sub(r"\{\\([\"'`^~])\{?([A-Za-z])\}?\}", accent_replace, text)
    text = re.sub(r"\\([\"'`^~])\{?([A-Za-z])\}?", accent_replace, text)
    text = re.sub(r"\\[A-Za-z]+\s*", "", text)
    text = text.replace("{", "").replace("}", "").replace("~", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _read_braced(text: str, start: int) -> tuple[str, int]:
    """从 text[start] == '{' 开始读取成对花括号中的内容。"""
    depth = 0
    out: list[str] = []
    i = start
    while i < len(text):
        ch = text[i]
        if ch == "{":
            depth += 1
            if depth > 1:
                out.append(ch)
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return "".join(out), i + 1
            out.append(ch)
        else:
            out.append(ch)
        i += 1
    return "".join(out), i


def _split_bib_fields(body: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    in_quote = False
    escaped = False
    start = 0
    for i, ch in enumerate(body):
        if escaped:
            escaped = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == '"' and depth == 0:
            in_quote = not in_quote
        elif not in_quote:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth = max(0, depth - 1)
            elif ch == "," and depth == 0:
                parts.append(body[start:i])
                start = i + 1
    parts.append(body[start:])
    return parts


def _parse_bib_value(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    if value.startswith("{"):
        content, _ = _read_braced(value, 0)
        return content
    if value.startswith('"'):
        out: list[str] = []
        escaped = False
        for ch in value[1:]:
            if escaped:
                out.append(ch)
                escaped = False
            elif ch == "\\":
                escaped = True
                out.append(ch)
            elif ch == '"':
                break
            else:
                out.append(ch)
        return "".join(out).replace('\\"', '"')
    return value.split("#", 1)[0].strip()


def format_person_name(value: str) -> str:
    """把 "Last, First" 统一成 "First Last"；已经是 "First Last" 的原样返回。"""
    name = clean_text(value)
    if not name:
        return ""
    if "," not in name:
        return name
    pieces = [piece.strip() for piece in name.split(",") if piece.strip()]
    if len(pieces) < 2:
        return name
    last = pieces[0]
    first = " ".join(pieces[1:])
    return f"{first} {last}".strip()


def _parse_bib_authors(value: str) -> str:
    if not value:
        return ""
    names: list[str] = []
    for part in re.split(r"\s+and\s+", value, flags=re.IGNORECASE):
        part = latex_to_text(part.strip())
        if not part:
            continue
        if part.lower() == "others":
            names.append("et al.")
            continue
        names.append(format_person_name(part))
    return ", ".join(names)


def parse_bibtex(text: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    i = 0
    while True:
        match = re.search(r"@([A-Za-z]+)\s*\{", text[i:])
        if not match:
            break
        entry_type = match.group(1).lower()
        open_brace = i + match.end() - 1
        body, end = _read_braced(text, open_brace)
        i = end

        fields: dict[str, str] = {}
        for part in _split_bib_fields(body)[1:]:
            if "=" not in part:
                continue
            key, raw_value = part.split("=", 1)
            fields[key.strip().lower()] = _parse_bib_value(raw_value)

        title = latex_to_text(fields.get("title", ""))
        if not title:
            continue

        bib_type = {
            "article": "journal-article",
            "inproceedings": "conference-paper",
            "conference": "conference-paper",
            "incollection": "book-chapter",
            "book": "book",
            "misc": "other",
            "phdthesis": "dissertation",
            "mastersthesis": "dissertation",
        }.get(entry_type, "other")

        record = normalize_publication(
            {
                "title": title,
                "authors": _parse_bib_authors(fields.get("author", "")),
                "venue": latex_to_text(fields.get("journal") or fields.get("booktitle") or fields.get("publisher") or ""),
                "year": fields.get("year") or fields.get("date"),
                "type": bib_type,
                "doi": fields.get("doi", ""),
                "url": latex_to_text(fields.get("url", "")),
                "pdf": latex_to_text(fields.get("file", "")),
                "keywords": fields.get("keywords", ""),
                "source": "researchgate",
            },
            "researchgate",
        )
        if record:
            records.append(record)
    return records


def parse_ris(text: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    current: dict[str, Any] = {}
    authors: list[str] = []

    def finish() -> None:
        nonlocal current, authors
        if not current:
            authors = []
            return
        data = dict(current)
        data["authors"] = ", ".join(authors)
        data["source"] = "researchgate"
        record = normalize_publication(data, "researchgate")
        if record:
            records.append(record)
        current = {}
        authors = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        match = re.match(r"^([A-Z0-9]{2})\s*-\s?(.*)$", line)
        if not match:
            continue
        tag, value = match.group(1), match.group(2).strip()
        if tag == "TY":
            finish()
            current["type"] = value
        elif tag == "ER":
            finish()
        elif tag in ("TI", "T1"):
            current["title"] = value
        elif tag in ("AU", "A1"):
            if value:
                authors.append(format_person_name(value))
        elif tag in ("PY", "Y1", "DA"):
            current["year"] = value
        elif tag in ("JO", "JF", "T2", "BT"):
            current["venue"] = value
        elif tag == "DO":
            current["doi"] = value
        elif tag == "UR":
            current["url"] = value
        elif tag == "KW":
            current.setdefault("keywords", []).append(value)
    finish()
    return records


def load_json_import(path: Path) -> list[dict[str, Any]]:
    payload = load_json(path, None)
    if payload is None:
        return []
    if isinstance(payload, dict):
        items = payload.get("publications") or payload.get("entries") or payload.get("items") or []
    elif isinstance(payload, list):
        items = payload
    else:
        return []
    records: list[dict[str, Any]] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        record = normalize_publication(item, "researchgate")
        if record:
            record["source"] = ["researchgate"]
            records.append(record)
    return records


# ---------------------------------------------------------------------------
# OpenAlex
# ---------------------------------------------------------------------------


class OpenAlex:
    def __init__(self, config: dict[str, Any]):
        self.enabled = bool(config.get("enabled", True))
        self.mailto = clean_text(config.get("mailto"))
        self.max_pages = max(1, int(config.get("maxPages", 3) or 3))
        self.cache: dict[str, dict[str, Any]] = load_json(CACHE_PATH, {})
        if not isinstance(self.cache, dict):
            self.cache = {}
        self.dirty = False

    def _url(self, path: str, params: dict[str, Any] | None = None) -> str:
        query = dict(params or {})
        if self.mailto:
            query.setdefault("mailto", self.mailto)
        url = OPENALEX_BASE + path
        if query:
            url += "?" + urllib.parse.urlencode(query, doseq=True)
        return url

    def _parse_work(self, work: dict[str, Any]) -> dict[str, Any] | None:
        title = clean_text(work.get("title") or work.get("display_name"))
        if not title:
            return None
        primary = work.get("primary_location") or {}
        source = primary.get("source") or {}
        venue = clean_text(source.get("display_name") or work.get("venue"))
        year = parse_int(work.get("publication_year") or work.get("publication_date"))
        doi = clean_doi((work.get("ids") or {}).get("doi") or work.get("doi"))
        pub_type = normalize_type(work.get("type"))

        authors: list[str] = []
        for authorship in work.get("authorships") or []:
            author = authorship.get("author") or {}
            name = clean_text(author.get("display_name") or authorship.get("raw_author_name"))
            if not name:
                continue
            corresponding = bool(authorship.get("is_corresponding"))
            authors.append(name + ("*" if corresponding else ""))

        return {
            "title": title,
            "authors": ", ".join(authors),
            "venue": venue,
            "year": year,
            "type": pub_type,
            "doi": doi,
            "url": f"https://doi.org/{doi}" if doi else clean_text(primary.get("landing_page_url")),
            "pdf": clean_text(primary.get("pdf_url")),
            "topics": [],
            "source": ["openalex"],
            "cited_by": work.get("cited_by_count"),
        }

    def get_by_doi(self, doi: str) -> dict[str, Any] | None:
        if not self.enabled:
            return None
        key = clean_doi(doi)
        if not key:
            return None
        if key in self.cache:
            return self.cache[key]
        encoded = urllib.parse.quote("https://doi.org/" + key, safe=":/")
        try:
            work = http_json(self._url(f"/works/{encoded}"), timeout=20, retries=1)
        except SourceError as exc:
            warn(f"[警告] OpenAlex 查询 {key} 失败：{exc}")
            return None
        record = self._parse_work(work)
        if record:
            self.cache[key] = record
            self.dirty = True
        return record

    def prefetch_orcid(self, orcid: str) -> dict[str, dict[str, Any]]:
        """按 ORCID 批量缓存 OpenAlex 记录，键为 DOI。"""
        if not self.enabled or not orcid:
            return {}
        result: dict[str, dict[str, Any]] = {}
        cursor = "*"
        for _ in range(self.max_pages):
            params = {
                "filter": f"author.orcid:https://orcid.org/{orcid}",
                "per-page": 100,
                "cursor": cursor,
                "select": "id,doi,title,publication_year,type,primary_location,authorships,cited_by_count,ids",
            }
            try:
                payload = http_json(self._url("/works", params), timeout=25, retries=1)
            except SourceError as exc:
                warn(f"[警告] OpenAlex 按 ORCID 预取失败：{exc}")
                break
            for work in payload.get("results") or []:
                record = self._parse_work(work)
                if not record:
                    continue
                doi = clean_doi(record.get("doi"))
                if doi:
                    self.cache[doi] = record
                    result[doi] = record
                    self.dirty = True
            cursor = ((payload.get("meta") or {}).get("next_cursor")) or ""
            if not cursor:
                break
            time.sleep(0.15)
        return result

    def save(self) -> None:
        if not self.dirty:
            return
        try:
            save_json(CACHE_PATH, self.cache)
        except OSError as exc:
            warn(f"[警告] 写入 OpenAlex 缓存失败：{exc}")


# ---------------------------------------------------------------------------
# ORCID
# ---------------------------------------------------------------------------


def _orcid_year(summary: dict[str, Any]) -> int | None:
    date = summary.get("publication-date") or {}
    year = (date.get("year") or {}).get("value") if isinstance(date, dict) else None
    return parse_int(year)


def _orcid_doi(summary: dict[str, Any]) -> str:
    external_ids = ((summary.get("external-ids") or {}).get("external-id") or [])
    candidates: list[str] = []
    for item in external_ids:
        if str(item.get("external-id-type") or "").lower() != "doi":
            continue
        doi = clean_doi(item.get("external-id-value"))
        if not doi:
            continue
        if item.get("external-id-relationship") == "self":
            return doi
        candidates.append(doi)
    return candidates[0] if candidates else ""


def _orcid_url(summary: dict[str, Any]) -> str:
    url = summary.get("url")
    if isinstance(url, dict):
        return clean_text(url.get("value"))
    return clean_text(url)


def _orcid_title(summary: dict[str, Any]) -> str:
    title = summary.get("title") or {}
    main = ((title.get("title") or {}).get("value")) if isinstance(title, dict) else ""
    if main:
        return clean_text(main)
    return clean_text(title if isinstance(title, str) else "")


def _fetch_orcid_detail(orcid: str, put_code: Any) -> dict[str, Any]:
    if not put_code:
        return {}
    try:
        return http_json(f"{ORCID_BASE}/{orcid}/work/{put_code}", timeout=25)
    except SourceError as exc:
        warn(f"[警告] ORCID 详情 {put_code} 获取失败：{exc}")
        return {}


def _metadata_from_orcid_detail(detail: dict[str, Any]) -> dict[str, Any]:
    metadata: dict[str, Any] = {"authors": "", "venue": "", "year": None}

    citation = detail.get("citation") or {}
    citation_value = citation.get("citation-value") if isinstance(citation, dict) else ""
    if citation_value:
        parsed = parse_bibtex(str(citation_value))
        if parsed:
            metadata["authors"] = parsed[0].get("authors") or ""
            metadata["venue"] = parsed[0].get("venue") or ""
            metadata["year"] = parsed[0].get("year")

    contributors = (detail.get("contributors") or {}).get("contributor") or []
    names: list[str] = []
    for contributor in contributors:
        name = ((contributor.get("credit-name") or {}).get("value")) if isinstance(contributor.get("credit-name"), dict) else ""
        if name:
            names.append(clean_text(name))
    if names:
        metadata["authors"] = ", ".join(names)

    return metadata


def fetch_orcid(orcid: str, openalex: OpenAlex) -> list[dict[str, Any]]:
    if not orcid:
        return []

    payload = http_json(f"{ORCID_BASE}/{orcid}/works", timeout=30)
    groups = payload.get("group") or []
    summaries: list[dict[str, Any]] = []

    for group in groups:
        candidates = group.get("work-summary") or []
        if not candidates:
            continue

        def score(summary: dict[str, Any]) -> tuple[int, int, int]:
            doi = _orcid_doi(summary)
            pub_type = normalize_type(summary.get("type"))
            return (1 if doi else 0, 1 if pub_type in ("journal-article", "review") else 0, len(_orcid_title(summary)))

        summary = max(candidates, key=score)
        if _orcid_title(summary):
            summaries.append(summary)

    # 只有本地缓存缺少某些 DOI 时才批量请求 OpenAlex，避免每次同步都重复拉取。
    if openalex.enabled:
        missing = any(
            (doi and doi not in openalex.cache)
            for doi in (_orcid_doi(summary) for summary in summaries)
        )
        if missing:
            log("[OpenAlex] 正在补全 ORCID 作品的作者与期刊信息……")
            openalex.prefetch_orcid(orcid)

    records: list[dict[str, Any]] = []
    for summary in summaries:
        title = _orcid_title(summary)
        put_code = summary.get("put-code")
        doi = _orcid_doi(summary)
        year = _orcid_year(summary)
        venue = clean_text((summary.get("journal-title") or {}).get("value")) if isinstance(summary.get("journal-title"), dict) else ""
        pub_type = normalize_type(summary.get("type"))
        url = _orcid_url(summary)

        oa = openalex.get_by_doi(doi) if doi else None

        authors = (oa or {}).get("authors") or ""
        if not authors:
            detail_meta = _metadata_from_orcid_detail(_fetch_orcid_detail(orcid, put_code))
            authors = detail_meta.get("authors") or ""
            venue = venue or detail_meta.get("venue") or ""
            year = year or detail_meta.get("year")

        if oa:
            venue = venue or oa.get("venue") or ""
            year = year or oa.get("year")
            url = url or oa.get("url") or ""
            pub_type = pub_type if pub_type != "other" else (oa.get("type") or pub_type)

        record = normalize_publication(
            {
                "title": title,
                "authors": authors,
                "venue": venue,
                "year": year,
                "type": pub_type,
                "doi": doi,
                "url": url,
                "pdf": (oa or {}).get("pdf") or "",
                "topics": [],
                "source": "orcid",
                "wosUid": "",
            },
            "orcid",
        )
        if record:
            # 同一组内保留一条；不同组之间后面会按 DOI / 标题去重。
            records.append(record)

    return records


# ---------------------------------------------------------------------------
# Web of Science
# ---------------------------------------------------------------------------


def fetch_wos(config: dict[str, Any], orcid: str) -> list[dict[str, Any]]:
    wos = config.get("wos") or {}
    api_key_env = clean_text(wos.get("apiKeyEnv") or "WOS_API_KEY")
    api_key = os.environ.get(api_key_env, "").strip()
    if not api_key:
        log(f"[跳过] Web of Science：未设置环境变量 {api_key_env}")
        return []

    query = clean_text(wos.get("query"))
    researcher_id = clean_text(wos.get("researcherId"))
    if not query:
        if orcid:
            query = f"AI=({orcid})"
        elif researcher_id:
            query = f"AI=({researcher_id})"
    if not query:
        log("[跳过] Web of Science：未配置 query，且没有 ORCID / ResearcherID")
        return []

    database = clean_text(wos.get("database") or "WOS")
    max_results = max(1, min(int(wos.get("maxResults") or 100), 500))
    page = 1
    records: list[dict[str, Any]] = []
    total: int | None = None

    while len(records) < max_results:
        params = {
            "db": database,
            "q": query,
            "limit": 50,
            "page": page,
            "sortField": "PY",
        }
        url = WOS_BASE + "?" + urllib.parse.urlencode(params)
        try:
            payload = http_json(url, headers={"X-ApiKey": api_key}, timeout=40)
        except SourceError as exc:
            warn(f"[警告] Web of Science 请求失败：{exc}")
            break
        hits = payload.get("hits") or []
        if total is None:
            total = parse_int(payload.get("total") or payload.get("totalHits"), 0) or 0
        if not hits:
            break

        for document in hits:
            if len(records) >= max_results:
                break
            title = clean_text(document.get("title"))
            if not title:
                continue
            names = document.get("names") or {}
            authors: list[str] = []
            for author in names.get("authors") or []:
                if isinstance(author, dict):
                    name = clean_text(author.get("displayName") or author.get("wosStandard"))
                else:
                    name = clean_text(author)
                if name:
                    authors.append(format_person_name(name))
            source = document.get("source") or {}
            identifiers = document.get("identifiers") or {}
            types = document.get("types") or document.get("sourceTypes") or []
            if isinstance(types, str):
                types = [types]
            doc_type = normalize_type(types[0] if types else "article")
            doi = clean_doi(identifiers.get("doi"))
            year = parse_int(source.get("publishYear"))
            venue = clean_text(source.get("sourceTitle"))
            links = document.get("links") or {}
            record_url = clean_text(links.get("record")) or (f"https://doi.org/{doi}" if doi else "")

            record = normalize_publication(
                {
                    "title": title,
                    "authors": ", ".join(authors),
                    "venue": venue,
                    "year": year,
                    "type": doc_type,
                    "doi": doi,
                    "url": record_url,
                    "topics": [],
                    "keywords": ((document.get("keywords") or {}).get("authorKeywords") or []),
                    "source": "webofscience",
                    "wosUid": document.get("uid") or "",
                },
                "webofscience",
            )
            if record:
                records.append(record)

        if total and page * 50 >= total:
            break
        if len(hits) < 50:
            break
        page += 1
        time.sleep(0.25)

    return records


# ---------------------------------------------------------------------------
# ResearchGate 本地导入
# ---------------------------------------------------------------------------


def load_researchgate_imports(config: dict[str, Any], openalex: OpenAlex) -> list[dict[str, Any]]:
    settings = config.get("researchGate") or {}
    paths = settings.get("importFiles") or []
    records: list[dict[str, Any]] = []

    for raw_path in paths:
        path = (ROOT / str(raw_path)).resolve()
        if not path.exists() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            warn(f"[警告] 无法读取 {path}：{exc}")
            continue

        suffix = path.suffix.lower()
        imported: list[dict[str, Any]] = []
        if suffix == ".bib":
            imported = parse_bibtex(text)
        elif suffix == ".ris":
            imported = parse_ris(text)
        elif suffix == ".json":
            imported = load_json_import(path)
        elif suffix == ".txt":
            for line in text.splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                doi = clean_doi(line)
                if not doi:
                    continue
                oa = openalex.get_by_doi(doi)
                if oa:
                    record = dict(oa)
                    record["source"] = ["researchgate", "openalex"]
                    records.append(record)
                else:
                    warn(f"[警告] ResearchGate DOI 列表：无法获取 {doi} 的元数据")
        else:
            warn(f"[警告] 不支持的 ResearchGate 导入格式：{path.name}")
            continue

        for record in imported:
            record["source"] = ["researchgate"]
            records.append(record)

        if imported or suffix == ".txt":
            log(f"[导入] ResearchGate：{path.name} → {len(imported) if imported else 'DOI 列表已处理'}")

    return records


# ---------------------------------------------------------------------------
# 合并、筛选、排序
# ---------------------------------------------------------------------------


def apply_overrides(store: dict[str, dict[str, Any]], overrides: dict[str, Any]) -> None:
    if not isinstance(overrides, dict):
        return
    for raw_key, patch in overrides.items():
        if not isinstance(patch, dict):
            continue
        key = clean_doi(raw_key)
        if key:
            target = store.get("doi:" + key)
        else:
            target_key = str(raw_key).lower()
            target = next((value for k, value in store.items() if k.lower() == target_key), None)
        if not target:
            continue
        normalized_patch = normalize_publication({**target, **patch}, "manual")
        if not normalized_patch:
            continue
        normalized_patch["source"] = target.get("source") or ["manual"]
        normalized_patch["id"] = target.get("id") or make_id(normalized_patch)
        store[dedupe_key(target)] = normalized_patch


def add_manual_entries(store: dict[str, dict[str, Any]], manual: dict[str, Any]) -> None:
    entries = manual.get("entries") or []
    if not isinstance(entries, list):
        return
    for item in entries:
        if not isinstance(item, dict):
            continue
        record = normalize_publication(item, "manual")
        if not record:
            continue
        record["source"] = ["manual"]
        merge_record(store, record)


def apply_exclusions(store: dict[str, dict[str, Any]], exclude: Any) -> None:
    if not isinstance(exclude, list):
        return
    excluded: set[str] = set()
    for raw in exclude:
        doi = clean_doi(raw)
        if doi:
            excluded.add("doi:" + doi)
        else:
            excluded.add("title:" + normalize_title(raw))
    for key in list(store.keys()):
        record = store[key]
        title_key = "title:" + normalize_title(record.get("title"))
        if key in excluded or title_key in excluded:
            del store[key]


def assign_topics(record: dict[str, Any], rules: dict[str, Any]) -> list[str]:
    if record.get("topics"):
        return list(record["topics"])
    haystack = " ".join(
        [
            str(record.get("title") or ""),
            str(record.get("venue") or ""),
            " ".join(str(keyword) for keyword in record.get("keywords") or []),
        ]
    ).lower()
    topics: list[str] = []
    if isinstance(rules, dict):
        for topic, keywords in rules.items():
            if not isinstance(keywords, list):
                keywords = [keywords]
            if any(str(keyword).lower() in haystack for keyword in keywords if keyword):
                topics.append(str(topic))
    return topics


def finalize(
    store: dict[str, dict[str, Any]],
    config: dict[str, Any],
    manual: dict[str, Any],
) -> list[dict[str, Any]]:
    overrides = manual.get("overrides") or {}
    apply_overrides(store, overrides)
    apply_exclusions(store, manual.get("exclude") or [])

    include_types = {normalize_type(item) for item in (config.get("includeTypes") or [])}
    rules = config.get("topicRules") or {}
    records: list[dict[str, Any]] = []
    for record in store.values():
        record_type = normalize_type(record.get("type"))
        # 人工条目与导入条目默认全部保留；自动源按 includeTypes 过滤。
        if include_types and record_type not in include_types:
            sources = record.get("source") or []
            if not ("manual" in sources or "researchgate" in sources):
                continue
        record["type"] = record_type
        record["topics"] = assign_topics(record, rules)
        record["id"] = record.get("id") or make_id(record)
        records.append(record)

    featured = manual.get("featured") or []
    if not isinstance(featured, list):
        featured = []
    featured_keys: dict[str, int] = {}
    for index, raw in enumerate(featured):
        doi = clean_doi(raw)
        featured_keys["doi:" + doi if doi else "title:" + normalize_title(raw)] = index

    sort_mode = str((config.get("display") or {}).get("sort") or "year_desc")
    reverse = sort_mode != "year_asc"

    def sort_key(record: dict[str, Any]):
        doi = clean_doi(record.get("doi"))
        candidates = [dedupe_key(record), record.get("id") or ""]
        if doi:
            candidates.append("doi:" + doi)
        candidates.append("title:" + normalize_title(record.get("title")))
        rank = next((featured_keys[key] for key in candidates if key in featured_keys), 10**9)
        manual_rank = 0 if "manual" in (record.get("source") or []) and rank == 10**9 else 1
        return (rank, manual_rank, -(record.get("year") or 0) if reverse else (record.get("year") or 0), normalize_title(record.get("title")))

    records.sort(key=sort_key)

    display = config.get("display") or {}
    limit = parse_int(display.get("maxPublications"), 8)
    if limit is None:
        limit = 8
    if limit > 0:
        records = records[:limit]

    # 清理内部字段，保证输出稳定。
    cleaned: list[dict[str, Any]] = []
    for record in records:
        item = {
            "id": record.get("id") or make_id(record),
            "title": record.get("title") or "",
            "authors": record.get("authors") or "",
            "venue": record.get("venue") or "",
            "year": record.get("year"),
            "type": record.get("type") or "other",
            "doi": record.get("doi") or "",
            "url": record.get("url") or "",
            "pdf": record.get("pdf") or "",
            "image": record.get("image") or "",
            "imageAlt": record.get("imageAlt") or "",
            "topics": record.get("topics") or [],
            "source": record.get("source") or [],
            "placeholder": bool(record.get("placeholder", False)),
        }
        if record.get("wosUid"):
            item["wosUid"] = record["wosUid"]
        cleaned.append(item)
    return cleaned


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------


def build(config: dict[str, Any], manual: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, int], list[str], dict[str, str]]:
    openalex = OpenAlex(config.get("openAlex") or {})
    store: dict[str, dict[str, Any]] = {}
    counts: dict[str, int] = {}
    active_sources: list[str] = []
    profile = config.get("profile") or {}
    orcid = clean_text(profile.get("orcid"))

    if orcid:
        try:
            records = fetch_orcid(orcid, openalex)
            for record in records:
                merge_record(store, record)
            counts["orcid"] = len(records)
            if records:
                active_sources.append("orcid")
            log(f"[ORCID] 获取 {len(records)} 条作品")
        except SourceError as exc:
            warn(f"[警告] ORCID 获取失败：{exc}")
    else:
        log("[跳过] ORCID：未配置 profile.orcid")

    try:
        wos_records = fetch_wos(config, orcid)
        for record in wos_records:
            merge_record(store, record)
        counts["webofscience"] = len(wos_records)
        if wos_records:
            active_sources.append("webofscience")
        if wos_records:
            log(f"[Web of Science] 获取 {len(wos_records)} 条记录")
    except SourceError as exc:
        warn(f"[警告] Web of Science 获取失败：{exc}")

    try:
        rg_records = load_researchgate_imports(config, openalex)
        for record in rg_records:
            merge_record(store, record)
        counts["researchgate"] = len(rg_records)
        if rg_records:
            active_sources.append("researchgate")
        if rg_records:
            log(f"[ResearchGate 导入] 获取 {len(rg_records)} 条记录")
    except SourceError as exc:
        warn(f"[警告] ResearchGate 导入失败：{exc}")

    # OpenAlex 既用于补全，也可能来自 ResearchGate DOI 列表。
    if openalex.enabled:
        active_sources.append("openalex")

    add_manual_entries(store, manual)
    manual_count = len(manual.get("entries") or []) if isinstance(manual.get("entries"), list) else 0
    if manual_count:
        counts["manual"] = manual_count
        log(f"[人工条目] {manual_count} 条")

    openalex.save()

    published = finalize(store, config, manual)
    if not published:
        raise RuntimeError("没有生成任何论文条目（请检查 ORCID / WoS / 导入文件，或填写 data/manual-publications.json）")

    sources = []
    for record in published:
        for source in record.get("source") or []:
            if source not in sources:
                sources.append(source)
    if not sources:
        sources = active_sources

    profile_links = {
        "orcid": f"https://orcid.org/{orcid}" if orcid else "",
        "googleScholar": clean_text(profile.get("googleScholar")),
        "researchgate": clean_text(profile.get("researchgate")),
        "webOfScience": clean_text(profile.get("webOfScience")),
    }

    return published, counts, sources, profile_links


def has_configured_sources(config: dict[str, Any], manual: dict[str, Any]) -> bool:
    profile = config.get("profile") or {}
    if clean_text(profile.get("orcid")):
        return True
    wos = config.get("wos") or {}
    if clean_text(wos.get("query")) or clean_text(wos.get("researcherId")):
        return True
    imports = (config.get("researchGate") or {}).get("importFiles") or []
    for raw_path in imports:
        if (ROOT / str(raw_path)).exists():
            return True
    if manual.get("entries") or manual.get("overrides") or manual.get("featured") or manual.get("exclude"):
        return True
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description="同步 ORCID / Web of Science / ResearchGate 导入数据到个人主页。")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG), help="同步配置文件")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="输出 JSON 文件")
    parser.add_argument("--manual", default=str(DEFAULT_MANUAL), help="人工条目与覆盖配置")
    parser.add_argument("--dry-run", action="store_true", help="只打印结果，不写入文件")
    args = parser.parse_args()

    load_dotenv(ROOT / ".env")

    config_path = Path(args.config).resolve()
    output_path = Path(args.output).resolve()
    manual_path = Path(args.manual).resolve()

    config = load_json(config_path, None)
    if not isinstance(config, dict):
        warn(f"[错误] 主配置文件不存在或格式错误：{config_path}")
        return 1
    manual = load_json(manual_path, {})
    if not isinstance(manual, dict):
        manual = {}

    if not has_configured_sources(config, manual):
        log("[跳过] 未配置论文数据源。请在 data/sync-config.json 填写 ORCID，或配置 Web of Science / ResearchGate 导入 / 人工条目。")
        return 0

    try:
        published, counts, sources, profile_links = build(config, manual)
    except RuntimeError as exc:
        warn(f"[错误] {exc}")
        return 2

    log("\n同步结果：")
    for name, count in counts.items():
        log(f"  {name}: {count}")
    log(f"  输出: {len(published)} 篇")
    if args.dry_run:
        for item in published:
            log(f"  - [{item.get('year') or '----'}] {item.get('title')} / {item.get('venue')}")
        return 0

    existing = load_json(output_path, {})
    unchanged = (
        isinstance(existing, dict)
        and existing.get("publications") == published
        and existing.get("sources") == sources
        and existing.get("profileLinks") == profile_links
    )
    if unchanged:
        log("\n论文数据没有变化，未重写文件。")
        return 0

    output = {
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sources": sources,
        "profileLinks": profile_links,
        "publications": published,
    }
    save_json(output_path, output)
    log(f"\n已写入 {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
