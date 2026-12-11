"""Yearly keyword and semantic subgraphs for the temporal structural analysis.

Each year's keyword graph links papers of that year by Jaccard keyword
overlap, exactly as in the full-corpus layer. Each year's semantic graph is a
symmetric k-NN graph rebuilt from the embeddings of that year's papers only,
so that neighbors are never lost to other years.

Usage:
    python src/temporal_yearly.py
"""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx
import numpy as np

from analyze import _r
from corpus import load_corpus
from graphs import build_keyword_graph, build_semantic_graph, embedding_similarity

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
OUTPUT_PATH = RESULTS_DIR / "temporal_yearly.json"
REFERENCE_PATH = RESULTS_DIR / "temporal.json"

YEARS: tuple[int, ...] | None = None  # None = every year in the corpus.
SEMANTIC_K = 10


def graph_counts(graph: nx.Graph) -> dict:
    """Node, edge, degree, and connectivity counts for one yearly graph."""
    n = graph.number_of_nodes()
    m = graph.number_of_edges()
    degrees = np.fromiter((d for _, d in graph.degree()), dtype=np.int64, count=n)
    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    lcc_size = len(components[0]) if components else 0
    return {
        "n_nodes": n,
        "n_edges": m,
        "avg_degree": _r(2 * m / n) if n else 0.0,
        "min_degree": int(degrees.min()) if n else 0,
        "isolates": int(np.count_nonzero(degrees == 0)),
        "n_components": len(components),
        "lcc_size": lcc_size,
        "lcc_fraction": _r(lcc_size / n) if n else 0.0,
    }


def build_yearly_graphs(papers: list[dict], years, similarity: np.ndarray, k: int):
    """Return {year: {"keyword": graph, "semantic": graph}}."""
    graphs = {}
    for year in years:
        indices = [i for i, paper in enumerate(papers) if paper["year"] == year]
        year_papers = [papers[i] for i in indices]
        year_similarity = similarity[np.ix_(indices, indices)]
        graphs[year] = {
            "keyword": build_keyword_graph(year_papers),
            "semantic": build_semantic_graph(year_papers, k, year_similarity),
        }
    return graphs


def _validate(yearly: dict, k: int) -> dict:
    """Compare keyword counts with temporal.json and check semantic min degree."""
    checks = {}
    reference = {}
    if REFERENCE_PATH.exists():
        reference = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))["years"]
    for year, layers in yearly.items():
        ref = reference.get(str(year), {}).get("keyword")
        if ref is not None:
            checks[f"{year} keyword matches temporal.json"] = (
                layers["keyword"]["n_nodes"] == ref["n_nodes"]
                and layers["keyword"]["n_edges"] == ref["n_edges"]
            )
        checks[f"{year} semantic min degree >= k"] = layers["semantic"]["min_degree"] >= k
    return checks


def main() -> None:
    papers, _ = load_corpus()
    years = YEARS or tuple(sorted({paper["year"] for paper in papers}))
    similarity = embedding_similarity(papers)
    graphs = build_yearly_graphs(papers, years, similarity, SEMANTIC_K)

    yearly = {
        year: {layer: graph_counts(graph) for layer, graph in layers.items()}
        for year, layers in graphs.items()
    }
    checks = _validate(yearly, SEMANTIC_K)

    output = {
        "parameters": {
            "years": list(years),
            "semantic_k": SEMANTIC_K,
            "keyword_construction": "Jaccard edges among papers of the same year",
            "semantic_construction": "symmetric k-NN rebuilt within each year",
            "note": "Semantic density is fixed by k and is not interpreted.",
        },
        "years": {str(year): layers for year, layers in yearly.items()},
        "checks": checks,
    }
    OUTPUT_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")

    header = f"{'Year':>4} {'Layer':<9} {'N':>4} {'M':>6} {'<k>':>6} {'Iso':>4} {'Comp':>5} {'LCC %':>7}"
    print(header)
    print("-" * len(header))
    for year, layers in yearly.items():
        for layer, row in layers.items():
            print(
                f"{year:>4} {layer:<9} {row['n_nodes']:>4} {row['n_edges']:>6} "
                f"{row['avg_degree']:>6.2f} {row['isolates']:>4} "
                f"{row['n_components']:>5} {100 * row['lcc_fraction']:>6.2f}%"
            )
    failed = [name for name, ok in checks.items() if not ok]
    print(f"\nChecks: {len(checks) - len(failed)}/{len(checks)} passed")
    for name in failed:
        print(f"  FAILED: {name}")
    print(f"Wrote {OUTPUT_PATH.relative_to(RESULTS_DIR.parent)}")


if __name__ == "__main__":
    main()
