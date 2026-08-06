#!/usr/bin/env python3
"""Fetch recent, unseen arXiv metadata using only the Python standard library."""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


API_URLS = (
    "https://export.arxiv.org/api/query",
    "http://export.arxiv.org/api/query",
)
USER_AGENT = "arxiv-research-tracker/1.0 (local Codex skill)"
ATOM = "http://www.w3.org/2005/Atom"
ARXIV = "http://arxiv.org/schemas/atom"
NAMESPACES = {"atom": ATOM, "arxiv": ARXIV}
ARXIV_ID_RE = re.compile(r"(?:abs/|pdf/)?([^/?#]+?)(?:\.pdf)?$")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(path)


def clean_text(value: str | None) -> str:
    return " ".join((value or "").split())


def parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def extract_arxiv_id(entry_url: str) -> str:
    match = ARXIV_ID_RE.search(entry_url.strip())
    if not match:
        raise ValueError(f"Unable to parse arXiv id from {entry_url!r}")
    return re.sub(r"v\d+$", "", match.group(1))


def split_values(values: list[str] | None) -> list[str]:
    result: list[str] = []
    for value in values or []:
        result.extend(part.strip() for part in value.split(",") if part.strip())
    return result


def load_config(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    payload = read_json(path, {})
    if not isinstance(payload, dict):
        raise ValueError("Configuration must be a JSON object")
    return payload


def quote_term(term: str) -> str:
    return term.replace("\\", " ").replace('"', " ").strip()


def build_query(categories: list[str], keywords: list[str]) -> str:
    if not categories:
        raise ValueError("At least one arXiv category is required")
    category_query = " OR ".join(f"cat:{quote_term(item)}" for item in categories)
    category_query = f"({category_query})"
    if not keywords:
        return category_query
    keyword_query = " OR ".join(
        f'all:"{quote_term(item)}"' for item in keywords if quote_term(item)
    )
    if not keyword_query:
        return category_query
    return f"{category_query} AND ({keyword_query})"


def request_feed(query: str, max_results: int, retries: int = 3) -> bytes:
    params = urllib.parse.urlencode(
        {
            "search_query": query,
            "start": 0,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    errors: list[str] = []
    for base_url in API_URLS:
        for attempt in range(1, retries + 1):
            request = urllib.request.Request(
                f"{base_url}?{params}",
                headers={"User-Agent": USER_AGENT, "Accept": "application/atom+xml"},
            )
            try:
                with urllib.request.urlopen(request, timeout=45) as response:
                    return response.read()
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                errors.append(f"{base_url} attempt {attempt}: {exc}")
                if attempt < retries:
                    time.sleep(2**attempt)
    raise RuntimeError("arXiv request failed; " + " | ".join(errors))


def child_text(entry: ET.Element, path: str) -> str:
    node = entry.find(path, NAMESPACES)
    return clean_text(node.text if node is not None else "")


def parse_feed(feed: bytes) -> list[dict[str, Any]]:
    root = ET.fromstring(feed)
    papers: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", NAMESPACES):
        entry_url = child_text(entry, "atom:id")
        if not entry_url:
            continue
        links: dict[str, str] = {}
        pdf_url = ""
        for link in entry.findall("atom:link", NAMESPACES):
            href = link.attrib.get("href", "")
            rel = link.attrib.get("rel", "")
            link_type = link.attrib.get("type", "")
            if rel and href:
                links[rel] = href
            if link_type == "application/pdf" or link.attrib.get("title") == "pdf":
                pdf_url = href
        authors = [
            clean_text(author.findtext(f"{{{ATOM}}}name"))
            for author in entry.findall("atom:author", NAMESPACES)
        ]
        categories = [
            node.attrib.get("term", "")
            for node in entry.findall("atom:category", NAMESPACES)
            if node.attrib.get("term")
        ]
        primary = entry.find("arxiv:primary_category", NAMESPACES)
        primary_category = primary.attrib.get("term", "") if primary is not None else ""
        papers.append(
            {
                "id": extract_arxiv_id(entry_url),
                "title": child_text(entry, "atom:title"),
                "authors": [author for author in authors if author],
                "abstract": child_text(entry, "atom:summary"),
                "categories": categories,
                "primary_category": primary_category or (categories[0] if categories else ""),
                "published": child_text(entry, "atom:published"),
                "updated": child_text(entry, "atom:updated"),
                "entry_url": links.get("alternate", entry_url),
                "pdf_url": pdf_url or entry_url.replace("/abs/", "/pdf/") + ".pdf",
                "comment": child_text(entry, "arxiv:comment") or None,
                "journal_ref": child_text(entry, "arxiv:journal_ref") or None,
                "doi": child_text(entry, "arxiv:doi") or None,
            }
        )
    return papers


def render_candidates(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# arXiv candidate papers",
        "",
        f"- Fetched: {payload['fetched_at']}",
        f"- Query: `{payload['query']}`",
        f"- Unseen candidates: {payload['candidate_count']}",
        "",
    ]
    for index, paper in enumerate(payload["papers"], 1):
        authors = ", ".join(paper["authors"])
        categories = ", ".join(paper["categories"])
        lines.extend(
            [
                f"## {index}. {paper['title']}",
                "",
                f"- arXiv ID: `{paper['id']}`",
                f"- Published: {paper['published']}",
                f"- Authors: {authors}",
                f"- Categories: {categories}",
                f"- Abstract page: {paper['entry_url']}",
                f"- PDF: {paper['pdf_url']}",
                "",
                paper["abstract"],
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="JSON configuration file")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--category", action="append", help="Repeat or comma-separate categories")
    parser.add_argument("--keyword", action="append", help="Repeat or comma-separate keywords")
    parser.add_argument("--lookback-days", type=int)
    parser.add_argument("--max-results", type=int)
    parser.add_argument("--fixture", type=Path, help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config = load_config(args.config)
    categories = split_values(args.category) or list(config.get("categories", ["cs.AI"]))
    keywords = split_values(args.keyword) if args.keyword else list(config.get("keywords", []))
    lookback_days = (
        args.lookback_days
        if args.lookback_days is not None
        else int(config.get("lookback_days", 4))
    )
    max_results = (
        args.max_results if args.max_results is not None else int(config.get("max_results", 60))
    )
    if lookback_days < 1:
        raise ValueError("lookback-days must be at least 1")
    if not 1 <= max_results <= 200:
        raise ValueError("max-results must be between 1 and 200")

    query = build_query(categories, keywords)
    feed = args.fixture.read_bytes() if args.fixture else request_feed(query, max_results)
    papers = parse_feed(feed)
    cutoff = utc_now() - timedelta(days=lookback_days)
    recent = [
        paper
        for paper in papers
        if paper.get("published") and parse_datetime(paper["published"]) >= cutoff
    ]
    state = read_json(args.state, {"version": 1, "seen": {}})
    seen = state.get("seen", {}) if isinstance(state, dict) else {}
    unseen = [paper for paper in recent if paper["id"] not in seen]

    now = utc_now()
    stamp = now.strftime("%Y-%m-%d_%H%M%S")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_path = args.output_dir / f"candidates-{stamp}.json"
    markdown_path = args.output_dir / f"candidates-{stamp}.md"
    payload = {
        "schema_version": 1,
        "fetched_at": now.isoformat(),
        "query": query,
        "categories": categories,
        "keywords": keywords,
        "lookback_days": lookback_days,
        "max_results": max_results,
        "fetched_count": len(papers),
        "recent_count": len(recent),
        "candidate_count": len(unseen),
        "research_topic": config.get("research_topic", ""),
        "max_selected": int(config.get("max_selected", 20)),
        "papers": unseen,
    }
    write_json(json_path, payload)
    render_candidates(markdown_path, payload)
    write_json(args.output_dir / "latest-candidates.json", payload)

    result = {
        "candidate_json": str(json_path.resolve()),
        "candidate_markdown": str(markdown_path.resolve()),
        "candidate_count": len(unseen),
        "fetched_count": len(papers),
        "recent_count": len(recent),
    }
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)
