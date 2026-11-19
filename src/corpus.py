"""Load, normalize, and deduplicate the SIU paper corpus."""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "siu_papers_2020_2026.csv"
SOURCE_LABEL = "project/data/siu_papers_2020_2026.csv"


def normalize_title(title: str) -> str:
    """Casefold, strip punctuation, and collapse whitespace."""
    text = unicodedata.normalize("NFKC", title).casefold()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_keywords(raw: str) -> list[str]:
    """Parse the JSON keyword list, normalize entries, and drop duplicates."""
    try:
        values = json.loads(raw)
    except json.JSONDecodeError:
        values = [raw]
    if not isinstance(values, list):
        values = [values]
    keywords: list[str] = []
    seen: set[str] = set()
    for value in values:
        keyword = re.sub(r"\s+", " ", str(value).strip().casefold())
        if keyword and keyword not in seen:
            seen.add(keyword)
            keywords.append(keyword)
    return keywords


def _deduplicate(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keep one record per normalized title, with deterministic tie-breaking."""
    groups: dict[str, list[dict]] = {}
    for record in records:
        groups.setdefault(normalize_title(record["title"]), []).append(record)

    kept: list[dict] = []
    dropped: list[dict] = []
    for group in groups.values():
        group.sort(
            key=lambda record: (
                not bool(record["abstract"].strip()),
                record["year"],
                record["paper_id"],
            )
        )
        kept.append(group[0])
        for record in group[1:]:
            dropped.append(
                {
                    "paper_id": record["paper_id"],
                    "kept_paper_id": group[0]["paper_id"],
                    "year": record["year"],
                    "normalized_title": normalize_title(record["title"]),
                    "reason": "duplicate_normalized_title",
                }
            )
    kept.sort(key=lambda record: record["paper_id"])
    dropped.sort(key=lambda record: record["paper_id"])
    return kept, dropped


def load_corpus(path: Path = DATA_PATH) -> tuple[list[dict], dict]:
    """Return normalized papers and a corpus summary."""
    with path.open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))

    normalized = []
    for record in records:
        title = record["title"].strip()
        abstract = record["abstract"].strip()
        keywords = parse_keywords(record["keywords"])
        normalized.append(
            {
                "paper_id": record["paper_id"].strip(),
                "year": int(record["year"]),
                "title": title,
                "abstract": abstract,
                "keywords": keywords,
                "text": title if not abstract else f"{title} {abstract}",
            }
        )

    papers, dropped = _deduplicate(normalized)
    year_counts = Counter(paper["year"] for paper in papers)
    vocab = {keyword for paper in papers for keyword in paper["keywords"]}
    keyword_counts = [len(paper["keywords"]) for paper in papers]
    summary = {
        "source": SOURCE_LABEL,
        "raw_records": len(records),
        "n_papers": len(papers),
        "n_duplicates_dropped": len(dropped),
        "duplicates_dropped": dropped,
        "year_counts": {str(year): year_counts[year] for year in sorted(year_counts)},
        "empty_abstracts": sum(not paper["abstract"] for paper in papers),
        "keyword_vocabulary": len(vocab),
        "mean_keywords_per_paper": round(sum(keyword_counts) / len(papers), 4),
        "papers_without_keywords": sum(not paper["keywords"] for paper in papers),
        "mean_text_chars": round(
            sum(len(paper["text"]) for paper in papers) / len(papers), 1
        ),
    }
    return papers, summary
