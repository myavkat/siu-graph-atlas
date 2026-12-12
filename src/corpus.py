"""Load, normalize, and deduplicate the SIU paper corpus."""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[1] / "data" / "siu_papers_2020_2026.csv"
SOURCE_LABEL = "data/siu_papers_2020_2026.csv"

# Verified exact acronym/full-form synonyms present in the SIU OpenAlex vocabulary.
KEYWORD_SYNONYMS: dict[str, str] = {
    "lstm": "long short-term memory",
    "gru": "gated recurrent unit",
    "ecg": "electrocardiogram",
    "svm": "support vector machine",
    "mlp": "multilayer perceptron",
    "noma": "non-orthogonal multiple access",
    "multiple-input multiple-output": "mimo",
}

# Pure venue-country geographic noise auto-extracted by OpenAlex (not author-assigned).
# Note: re-enable / revisit when replacing OpenAlex keyphrases with IEEE Xplore author keywords.
KEYWORD_STOPWORDS: frozenset[str] = frozenset({"turkey"})


def normalize_title(title: str) -> str:
    """Casefold, strip punctuation, and collapse whitespace."""
    text = unicodedata.normalize("NFKC", title).casefold()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def parse_keywords(
    raw: str,
    clean: bool = True,
    stats: dict | None = None,
) -> list[str]:
    """Parse the JSON keyword list, normalize entries, optionally clean synonyms/noise."""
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
        if not keyword:
            continue
        if clean:
            if keyword in KEYWORD_STOPWORDS:
                if stats is not None:
                    stats["stopwords_dropped"] += 1
                continue
            if keyword in KEYWORD_SYNONYMS:
                keyword = KEYWORD_SYNONYMS[keyword]
                if stats is not None:
                    stats["synonyms_mapped"] += 1
        if keyword not in seen:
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


def load_corpus(
    path: Path = DATA_PATH, clean_keywords: bool = True
) -> tuple[list[dict], dict]:
    """Return normalized papers and a corpus summary with keyword diagnostics."""
    with path.open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))

    cleaning_stats = {"synonyms_mapped": 0, "stopwords_dropped": 0}
    normalized = []
    for record in records:
        title = record["title"].strip()
        abstract = record["abstract"].strip()
        keywords = parse_keywords(
            record["keywords"], clean=clean_keywords, stats=cleaning_stats
        )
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
    kw_freq = Counter(keyword for paper in papers for keyword in paper["keywords"])
    keyword_counts = [len(paper["keywords"]) for paper in papers]
    top_keywords = [
        {
            "keyword": kw,
            "papers": count,
            "clique_edges": count * (count - 1) // 2,
        }
        for kw, count in sorted(kw_freq.items(), key=lambda x: (-x[1], x[0]))[:20]
    ]
    summary = {
        "source": SOURCE_LABEL,
        "raw_records": len(records),
        "n_papers": len(papers),
        "n_duplicates_dropped": len(dropped),
        "duplicates_dropped": dropped,
        "year_counts": {str(year): year_counts[year] for year in sorted(year_counts)},
        "empty_abstracts": sum(not paper["abstract"] for paper in papers),
        "keywords_cleaned": clean_keywords,
        "synonyms_mapped": cleaning_stats["synonyms_mapped"],
        "stopwords_dropped": cleaning_stats["stopwords_dropped"],
        "synonym_map": dict(KEYWORD_SYNONYMS) if clean_keywords else {},
        "stopword_list": sorted(KEYWORD_STOPWORDS) if clean_keywords else [],
        "keyword_vocabulary": len(kw_freq),
        "mean_keywords_per_paper": round(sum(keyword_counts) / len(papers), 4),
        "papers_without_keywords": sum(not paper["keywords"] for paper in papers),
        "single_paper_keywords": sum(1 for c in kw_freq.values() if c == 1),
        "keywords_ge_10_papers": sum(1 for c in kw_freq.values() if c >= 10),
        "top_20_keywords": top_keywords,
        "mean_text_chars": round(
            sum(len(paper["text"]) for paper in papers) / len(papers), 1
        ),
    }
    return papers, summary
