"""Keyword share shifts between 2020-2023 and 2024-2026.

This is a frequency result and uses no graph. A keyword's share is the
fraction of a period's papers that carry it. The method matches the keyword
shift in analyze.temporal_analysis, but 2023 now belongs to the early period
so that the periods match the structural temporal analyses. Fisher's exact
test with Holm correction marks shifts that chance does not explain.

Usage:
    python src/temporal_keywords.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from scipy.stats import fisher_exact

from analyze import _r
from corpus import load_corpus

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
OUTPUT_PATH = RESULTS_DIR / "temporal_keywords.json"

EARLY_YEARS = (2020, 2021, 2022, 2023)
LATE_YEARS = (2024, 2025, 2026)
MIN_COUNT = 5  # Papers needed in at least one period.
ALPHA = 0.05  # Holm-corrected level.
TOP = 10


def keyword_shares(papers: list[dict], early_years, late_years) -> dict:
    early = [paper for paper in papers if paper["year"] in early_years]
    late = [paper for paper in papers if paper["year"] in late_years]
    early_counts = Counter(word for paper in early for word in set(paper["keywords"]))
    late_counts = Counter(word for paper in late for word in set(paper["keywords"]))
    rows = []
    for word in set(early_counts) | set(late_counts):
        a, b = early_counts[word], late_counts[word]
        if max(a, b) < MIN_COUNT:
            continue
        early_share, late_share = a / len(early), b / len(late)
        rows.append({
            "keyword": word,
            "early_count": a,
            "late_count": b,
            "early_share": _r(early_share),
            "late_share": _r(late_share),
            "delta": _r(late_share - early_share),
            "p": float(fisher_exact([[a, len(early) - a], [b, len(late) - b]])[1]),
        })
    running = 0.0
    for rank, row in enumerate(sorted(rows, key=lambda row: (row["p"], row["keyword"]))):
        running = max(running, min(1.0, row["p"] * (len(rows) - rank)))
        row["p_holm"] = running
        row["significant"] = running < ALPHA
    return {
        "early_years": list(early_years),
        "late_years": list(late_years),
        "early_papers": len(early),
        "late_papers": len(late),
        "min_count": MIN_COUNT,
        "test": f"two-sided Fisher exact, Holm-corrected, level {ALPHA}",
        "keywords_tested": len(rows),
        "significant_up": sum(row["significant"] and row["delta"] > 0 for row in rows),
        "significant_down": sum(row["significant"] and row["delta"] < 0 for row in rows),
        "emerging": sorted(rows, key=lambda row: (-row["delta"], row["keyword"]))[:TOP],
        "declining": sorted(rows, key=lambda row: (row["delta"], row["keyword"]))[:TOP],
        "keywords": sorted(rows, key=lambda row: row["keyword"]),
    }


def print_table(result: dict) -> None:
    print(
        f"{result['early_papers']} early and {result['late_papers']} late papers, "
        f"{result['keywords_tested']} keywords tested, significant: "
        f"{result['significant_up']} up, {result['significant_down']} down"
    )
    for title in ("emerging", "declining"):
        print(f"\n{title}")
        for row in result[title]:
            print(
                f"  {row['keyword'][:38]:<38} {row['early_count']:>3} -> {row['late_count']:<3} "
                f"{row['early_share']:.2%} -> {row['late_share']:.2%} ({row['delta'] * 100:+.2f} pp) "
                f"p {row['p_holm']:.1e}{' *' if row['significant'] else ''}"
            )


def main() -> None:
    papers, _ = load_corpus()
    result = keyword_shares(papers, EARLY_YEARS, LATE_YEARS)
    OUTPUT_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print_table(result)
    print(f"\nWrote {OUTPUT_PATH.relative_to(RESULTS_DIR.parent)}")


if __name__ == "__main__":
    main()
