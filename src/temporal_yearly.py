"""Yearly keyword and semantic subgraphs for the temporal structural analysis.

Each year's keyword graph links papers of that year by Jaccard keyword
overlap, exactly as in the full-corpus layer. Each year's semantic graph is a
symmetric k-NN graph rebuilt from the embeddings of that year's papers only,
so that neighbors are never lost to other years.

For every yearly graph the script reports:
1. raw metrics: average degree (keyword only), T, mean local clustering,
   and weighted Louvain Q and community counts over seeds 0-9;
2. size-matched metrics: the same metrics on random subsamples of the
   smallest year's size, rebuilt from scratch, over 20 repetitions;
3. Erdos-Renyi ratios: T, mean local clustering, and unweighted Louvain Q
   divided by the mean of 20 G(N, M) graphs of the same size.

Semantic density is fixed by k and is not interpreted.

Usage:
    python src/temporal_yearly.py
"""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx
import numpy as np

from analyze import COMMUNITY_SEEDS, NULL_RUNS, RNG_SEED, _clustering_metrics, _louvain, _r
from corpus import load_corpus
from graphs import build_keyword_graph, build_semantic_graph, embedding_similarity

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
OUTPUT_PATH = RESULTS_DIR / "temporal_yearly.json"
REFERENCE_PATH = RESULTS_DIR / "temporal.json"

YEARS: tuple[int, ...] | None = None  # None = every year in the corpus.
SEMANTIC_K = 10
SUBSAMPLE_RUNS = NULL_RUNS  # 20 repetitions, seeds 42-61.
ER_RUNS = NULL_RUNS  # 20 G(N, M) graphs, seeds 42-61.
LAYERS = ("keyword", "semantic")


# ---------------------------------------------------------------- step 1 ---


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


def build_layers(papers: list[dict], indices: list[int], similarity: np.ndarray, k: int) -> dict:
    """Build the keyword and semantic graphs for the papers at ``indices``."""
    subset = [papers[i] for i in indices]
    return {
        "keyword": build_keyword_graph(subset),
        "semantic": build_semantic_graph(subset, k, similarity[np.ix_(indices, indices)]),
    }


def year_indices(papers: list[dict], years) -> dict[int, list[int]]:
    return {
        year: [i for i, paper in enumerate(papers) if paper["year"] == year]
        for year in years
    }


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


# ---------------------------------------------------------------- step 2 ---


def structure(graph: nx.Graph, seeds) -> dict:
    """Degree, clustering, and weighted Louvain metrics over the given seeds."""
    n = graph.number_of_nodes()
    transitivity, avg_clustering = _clustering_metrics(graph)
    qualities, counts, counts_2 = [], [], []
    for seed in seeds:
        partition, quality = _louvain(graph, "weight", seed)
        qualities.append(quality)
        counts.append(len(partition))
        counts_2.append(sum(1 for community in partition if len(community) >= 2))
    return {
        "avg_degree": 2 * graph.number_of_edges() / n,
        "transitivity": transitivity,
        "avg_local_clustering": avg_clustering,
        "louvain_q": float(np.mean(qualities)),
        "louvain_q_std": float(np.std(qualities, ddof=1)) if len(seeds) > 1 else 0.0,
        "n_communities": float(np.mean(counts)),
        "n_communities_std": float(np.std(counts, ddof=1)) if len(seeds) > 1 else 0.0,
        "n_communities_min2": float(np.mean(counts_2)),
        "n_communities_min2_std": float(np.std(counts_2, ddof=1)) if len(seeds) > 1 else 0.0,
    }


def _rounded(values: dict) -> dict:
    return {key: _r(value) for key, value in values.items()}


def _mean_std(rows: list[dict]) -> dict:
    """Mean and sample standard deviation of each metric across repetitions."""
    summary = {}
    for key in ("avg_degree", "transitivity", "avg_local_clustering",
                "louvain_q", "n_communities", "n_communities_min2"):
        values = np.array([row[key] for row in rows], dtype=np.float64)
        summary[key] = _r(values.mean())
        summary[f"{key}_std"] = _r(values.std(ddof=1)) if len(values) > 1 else 0.0
    return summary


def subsample_metrics(papers, indices_by_year, similarity, size, k) -> dict:
    """Metrics on random size-matched subsamples, rebuilt within each sample."""
    result = {}
    for year, indices in indices_by_year.items():
        runs = {layer: [] for layer in LAYERS}
        for run in range(SUBSAMPLE_RUNS):
            rng = np.random.default_rng(RNG_SEED + run)
            sample = sorted(rng.choice(indices, size=size, replace=False).tolist())
            graphs = build_layers(papers, sample, similarity, k)
            for layer in LAYERS:
                runs[layer].append(structure(graphs[layer], [RNG_SEED]))
        result[str(year)] = {layer: _mean_std(runs[layer]) for layer in LAYERS}
    return result


def er_ratios(graph: nx.Graph) -> dict:
    """Observed T, mean clustering, and unweighted Q against G(N, M) means."""
    n = graph.number_of_nodes()
    m = graph.number_of_edges()
    observed_t, observed_c = _clustering_metrics(graph)
    _, observed_q = _louvain(graph, None, RNG_SEED)
    samples = {"transitivity": [], "avg_local_clustering": [], "louvain_q": []}
    for run in range(ER_RUNS):
        null = nx.gnm_random_graph(n, m, seed=RNG_SEED + run)
        t, c = _clustering_metrics(null)
        _, q = _louvain(null, None, RNG_SEED)
        samples["transitivity"].append(t)
        samples["avg_local_clustering"].append(c)
        samples["louvain_q"].append(q)
    observed = {
        "transitivity": observed_t,
        "avg_local_clustering": observed_c,
        "louvain_q": observed_q,
    }
    result = {}
    for metric, values in samples.items():
        values = np.asarray(values, dtype=np.float64)
        mean = values.mean()
        result[metric] = {
            "observed": _r(observed[metric]),
            "er_mean": _r(mean),
            "er_std": _r(values.std(ddof=1)),
            "ratio": _r(observed[metric] / mean) if mean > 0 else None,
        }
    return result


# ---------------------------------------------------------------- output ---


def _fmt(value, digits: int) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def print_tables(counts: dict, raw: dict, subsample: dict, er: dict, size: int) -> None:
    header = f"{'Year':>4} {'Layer':<9} {'N':>4} {'M':>6} {'<k>':>6} {'Iso':>4} {'Comp':>5} {'LCC %':>7}"
    print("Step 1: yearly graphs")
    print(header)
    print("-" * len(header))
    for year, layers in counts.items():
        for layer, row in layers.items():
            print(
                f"{year:>4} {layer:<9} {row['n_nodes']:>4} {row['n_edges']:>6} "
                f"{row['avg_degree']:>6.2f} {row['isolates']:>4} "
                f"{row['n_components']:>5} {100 * row['lcc_fraction']:>6.2f}%"
            )

    def metric_table(title: str, data: dict) -> None:
        print(f"\n{title}")
        head = (
            f"{'Year':>4} {'Layer':<9} {'<k>':>13} {'C':>15} {'T':>15} "
            f"{'Q':>15} {'Comm':>12} {'Comm>=2':>12}"
        )
        print(head)
        print("-" * len(head))
        for year, layers in data.items():
            for layer, row in layers.items():
                degree = (
                    "-" if layer == "semantic"
                    else f"{row['avg_degree']:.2f}+-{row['avg_degree_std']:.2f}"
                )
                print(
                    f"{year:>4} {layer:<9} {degree:>13} "
                    f"{row['avg_local_clustering']:.4f}+-{row['avg_local_clustering_std']:.4f} "
                    f"{row['transitivity']:.4f}+-{row['transitivity_std']:.4f} "
                    f"{row['louvain_q']:.4f}+-{row['louvain_q_std']:.4f} "
                    f"{row['n_communities']:>5.1f}+-{row['n_communities_std']:<5.1f} "
                    f"{row['n_communities_min2']:>5.1f}+-{row['n_communities_min2_std']:<5.1f}"
                )

    metric_table("Step 2a: raw metrics (weighted Louvain, seeds 0-9)", raw)
    metric_table(
        f"Step 2b: size-matched metrics ({size} papers, {SUBSAMPLE_RUNS} subsamples, Louvain seed 42)",
        subsample,
    )

    print(f"\nStep 2c: ratios to Erdos-Renyi means ({ER_RUNS} G(N, M) graphs, unweighted Q)")
    head = f"{'Year':>4} {'Layer':<9} {'C/C_ER':>8} {'T/T_ER':>8} {'Q/Q_ER':>8}"
    print(head)
    print("-" * len(head))
    for year, layers in er.items():
        for layer, row in layers.items():
            print(
                f"{year:>4} {layer:<9} "
                f"{_fmt(row['avg_local_clustering']['ratio'], 2):>8} "
                f"{_fmt(row['transitivity']['ratio'], 2):>8} "
                f"{_fmt(row['louvain_q']['ratio'], 2):>8}"
            )


def main() -> None:
    papers, _ = load_corpus()
    years = YEARS or tuple(sorted({paper["year"] for paper in papers}))
    similarity = embedding_similarity(papers)
    indices_by_year = year_indices(papers, years)
    graphs = {
        year: build_layers(papers, indices, similarity, SEMANTIC_K)
        for year, indices in indices_by_year.items()
    }

    # Step 1: yearly graphs.
    counts = {
        year: {layer: graph_counts(graph) for layer, graph in layers.items()}
        for year, layers in graphs.items()
    }
    checks = _validate(counts, SEMANTIC_K)

    # Step 2a: raw metrics.
    raw = {}
    for year, layers in graphs.items():
        raw[str(year)] = {}
        for layer, graph in layers.items():
            row = structure(graph, list(COMMUNITY_SEEDS))
            row["avg_degree_std"] = 0.0
            row["transitivity_std"] = 0.0
            row["avg_local_clustering_std"] = 0.0
            raw[str(year)][layer] = _rounded(row)

    # Step 2b: size-matched subsamples.
    size = min(len(indices) for indices in indices_by_year.values())
    subsample = subsample_metrics(papers, indices_by_year, similarity, size, SEMANTIC_K)

    # Step 2c: Erdos-Renyi ratios.
    er = {
        str(year): {layer: er_ratios(graph) for layer, graph in layers.items()}
        for year, layers in graphs.items()
    }

    output = {
        "parameters": {
            "years": list(years),
            "semantic_k": SEMANTIC_K,
            "keyword_construction": "Jaccard edges among papers of the same year",
            "semantic_construction": "symmetric k-NN rebuilt within each year",
            "raw_louvain": "weighted, seeds 0-9 (mean and sample sd)",
            "subsample_size": size,
            "subsample_runs": SUBSAMPLE_RUNS,
            "subsample_seeds": f"{RNG_SEED}-{RNG_SEED + SUBSAMPLE_RUNS - 1}",
            "subsample_louvain": "weighted, seed 42 per subsample",
            "er_runs": ER_RUNS,
            "er_seeds": f"{RNG_SEED}-{RNG_SEED + ER_RUNS - 1}",
            "er_louvain": "unweighted, seed 42, on observed and null graphs",
            "note": "Semantic density is fixed by k and is not interpreted.",
        },
        "years": {str(year): layers for year, layers in counts.items()},
        "raw_metrics": raw,
        "size_matched_metrics": subsample,
        "er_ratios": er,
        "checks": checks,
    }
    OUTPUT_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")

    print_tables(counts, raw, subsample, er, size)
    failed = [name for name, ok in checks.items() if not ok]
    print(f"\nChecks: {len(checks) - len(failed)}/{len(checks)} passed")
    for name in failed:
        print(f"  FAILED: {name}")
    print(f"Wrote {OUTPUT_PATH.relative_to(RESULTS_DIR.parent)}")


if __name__ == "__main__":
    main()
