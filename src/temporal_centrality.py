"""Temporal centrality shifts of keywords and papers.

Keyword part (keyword data only):
    For each period, build a keyword co-occurrence network (two keywords are
    linked when they appear in the same paper) and estimate betweenness from
    sampled sources. A paper-keyword swap null keeps every paper's keyword
    count and every keyword's paper count, so z_w measures how much more a
    keyword bridges other keywords than its frequency alone explains. The
    change dz_w = z_w(late) - z_w(early) is compared across two period splits.

Paper part (both layers):
    Build cumulative graphs from the early-period papers and from all
    papers (semantic k-NN rebuilt within each set). For every early paper,
    compare its percentile rank in degree, weighted PageRank, and sampled
    betweenness between the two graphs. A rise means the paper moved toward
    the center as later papers joined; part of a rise can reflect growth of
    the paper's topic rather than a purely structural shift.

Usage:
    python src/temporal_centrality.py [keywords|papers]
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

import networkx as nx
import numpy as np
from scipy.stats import spearmanr

from analyze import NULL_RUNS, RNG_SEED, _r
from corpus import load_corpus

# Paper part only.
from scipy.stats import rankdata

from analyze import centrality_scores
from graphs import embedding_similarity
from temporal_yearly import SEMANTIC_K, build_layers

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
OUTPUT_PATH = RESULTS_DIR / "temporal_centrality.json"

SPLITS = {
    "A": {"early": (2020, 2021, 2022, 2023), "late": (2024, 2025, 2026)},
    "B": {"early": (2020, 2021, 2022), "late": (2023, 2024, 2025, 2026)},
}
MAIN_SPLIT = "A"
MIN_PAPERS = 5  # A keyword enters when it is in >= 5 papers in both periods.
BETWEENNESS_SOURCES = 400
SWAP_RUNS = NULL_RUNS  # 20 null runs, seeds 42-61.
SWAP_MAX_TRIES = 20  # Attempts per required swap, as in the configuration null.


# ------------------------------------------------------------- keywords ---


def keyword_sets(papers: list[dict], years) -> list[frozenset[str]]:
    return [frozenset(paper["keywords"]) for paper in papers if paper["year"] in years]


def cooccurrence_graph(sets: list[frozenset[str]]) -> nx.Graph:
    """Keywords are nodes; two keywords are linked if they share a paper."""
    graph = nx.Graph()
    graph.add_nodes_from(sorted({word for words in sets for word in words}))
    for words in sets:
        graph.add_edges_from(combinations(sorted(words), 2))
    return graph


def betweenness(graph: nx.Graph) -> dict[str, float]:
    """Unweighted normalized betweenness from sampled sources, seed 42."""
    return nx.betweenness_centrality(
        graph,
        k=min(BETWEENNESS_SOURCES, graph.number_of_nodes()),
        normalized=True,
        seed=RNG_SEED,
    )


def swap_null(sets: list[frozenset[str]], seed: int) -> list[frozenset[str]]:
    """Randomize paper-keyword pairs while keeping both marginals.

    Each swap picks (p1, w1) and (p2, w2) and replaces them with (p1, w2)
    and (p2, w1) when neither paper already has the incoming keyword.
    """
    rng = np.random.default_rng(seed)
    papers = [set(words) for words in sets]
    pairs = [(p, w) for p, words in enumerate(papers) for w in sorted(words)]
    n_pairs = len(pairs)
    done = tries = 0
    while done < n_pairs and tries < SWAP_MAX_TRIES * n_pairs:
        tries += 1
        i, j = rng.integers(n_pairs, size=2)
        (p1, w1), (p2, w2) = pairs[i], pairs[j]
        if p1 == p2 or w1 == w2 or w2 in papers[p1] or w1 in papers[p2]:
            continue
        papers[p1].remove(w1)
        papers[p1].add(w2)
        papers[p2].remove(w2)
        papers[p2].add(w1)
        pairs[i], pairs[j] = (p1, w2), (p2, w1)
        done += 1
    if done < n_pairs:
        raise RuntimeError(f"only {done}/{n_pairs} swaps after {tries} tries")
    return [frozenset(words) for words in papers]


def period_scores(sets: list[frozenset[str]], words: list[str]) -> dict:
    """Observed betweenness, swap-null mean and sd, and z for each keyword."""
    observed = betweenness(cooccurrence_graph(sets))
    null = {word: [] for word in words}
    for run in range(SWAP_RUNS):
        scores = betweenness(cooccurrence_graph(swap_null(sets, RNG_SEED + run)))
        for word in words:
            null[word].append(scores.get(word, 0.0))
    result = {}
    for word in words:
        values = np.asarray(null[word], dtype=np.float64)
        mean, std = values.mean(), values.std(ddof=1)
        result[word] = {
            "betweenness": _r(observed.get(word, 0.0), 8),
            "null_mean": _r(mean, 8),
            "null_std": _r(std, 8),
            "z": _r((observed.get(word, 0.0) - mean) / std) if std > 0 else None,
        }
    return result


def keyword_centrality(papers: list[dict]) -> dict:
    splits = {}
    for name, periods in SPLITS.items():
        early_sets = keyword_sets(papers, periods["early"])
        late_sets = keyword_sets(papers, periods["late"])
        early_counts = Counter(word for words in early_sets for word in words)
        late_counts = Counter(word for words in late_sets for word in words)
        words = sorted(
            word for word in early_counts
            if early_counts[word] >= MIN_PAPERS and late_counts[word] >= MIN_PAPERS
        )
        print(f"Split {name}: {len(early_sets)} / {len(late_sets)} papers, {len(words)} keywords", flush=True)
        early = period_scores(early_sets, words)
        late = period_scores(late_sets, words)
        rows = {}
        for word in words:
            z_early, z_late = early[word]["z"], late[word]["z"]
            rows[word] = {
                "papers_early": early_counts[word],
                "papers_late": late_counts[word],
                "early": early[word],
                "late": late[word],
                "dz": _r(z_late - z_early) if z_early is not None and z_late is not None else None,
            }
        splits[name] = {
            "early_years": list(periods["early"]),
            "late_years": list(periods["late"]),
            "early_papers": len(early_sets),
            "late_papers": len(late_sets),
            "early_network": _network_size(early_sets),
            "late_network": _network_size(late_sets),
            "keywords": rows,
        }

    main, other = splits[MAIN_SPLIT]["keywords"], splits["B"]["keywords"]
    common = [w for w in main if w in other and main[w]["dz"] is not None and other[w]["dz"] is not None]
    rho = spearmanr([main[w]["dz"] for w in common], [other[w]["dz"] for w in common])[0]
    for word, row in main.items():
        row["robust"] = bool(
            word in common and np.sign(row["dz"]) == np.sign(other[word]["dz"]) and row["dz"] != 0
        )
    return {
        "parameters": {
            "splits": {name: {k: list(v) for k, v in p.items()} for name, p in SPLITS.items()},
            "main_split": MAIN_SPLIT,
            "min_papers_per_period": MIN_PAPERS,
            "network": "keyword co-occurrence within a paper, unweighted",
            "betweenness_sources": BETWEENNESS_SOURCES,
            "betweenness_seed": RNG_SEED,
            "null": "paper-keyword swaps keeping paper and keyword marginals",
            "null_runs": SWAP_RUNS,
            "null_seeds": f"{RNG_SEED}-{RNG_SEED + SWAP_RUNS - 1}",
            "swaps_per_run": "number of paper-keyword pairs",
            "swap_max_tries": f"{SWAP_MAX_TRIES} x pairs",
        },
        "splits": splits,
        "robustness": {
            "common_keywords": len(common),
            "spearman_dz_A_vs_B": _r(rho),
            "same_sign_fraction": _r(np.mean([
                np.sign(main[w]["dz"]) == np.sign(other[w]["dz"]) for w in common
            ])),
        },
    }


def _network_size(sets: list[frozenset[str]]) -> dict:
    graph = cooccurrence_graph(sets)
    return {"nodes": graph.number_of_nodes(), "edges": graph.number_of_edges()}


def print_keywords(result: dict, top: int = 10) -> None:
    rows = result["splits"][MAIN_SPLIT]["keywords"]
    other = result["splits"]["B"]["keywords"]
    robust = [(w, r) for w, r in rows.items() if r["robust"]]
    rob = result["robustness"]
    print(
        f"\nRobustness: {rob['common_keywords']} keywords, Spearman dz A vs B = "
        f"{rob['spearman_dz_A_vs_B']:.3f}, same sign = {rob['same_sign_fraction']:.2f}, "
        f"robust = {len(robust)}"
    )
    head = f"{'Keyword':<38} {'n_e':>4} {'n_l':>4} {'z_early':>8} {'z_late':>8} {'dz A':>8} {'dz B':>8}"
    for title, reverse in (("Gain centrality (robust)", True), ("Lose centrality (robust)", False)):
        print(f"\n{title}, split {MAIN_SPLIT}")
        print(head)
        print("-" * len(head))
        for word, row in sorted(robust, key=lambda item: item[1]["dz"], reverse=reverse)[:top]:
            print(
                f"{word[:38]:<38} {row['papers_early']:>4} {row['papers_late']:>4} "
                f"{row['early']['z']:>8.2f} {row['late']['z']:>8.2f} "
                f"{row['dz']:>8.2f} {other[word]['dz']:>8.2f}"
            )


# --------------------------------------------------------------- papers ---

PAPER_METRICS = ("degree", "pagerank", "betweenness")
PAPER_LAYERS = ("keyword", "semantic")
PAPER_TOP = 20  # Papers kept per list in the JSON output.
CENTRAL_PERCENTILE = 0.75  # Central = above this percentile in all three metrics.


def _percentiles(scores: dict[str, float]) -> dict[str, float]:
    """Percentile rank in (0, 1]; 1 = most central, ties share the average rank."""
    nodes = list(scores)
    ranks = rankdata([scores[node] for node in nodes], method="average")
    return {node: rank / len(nodes) for node, rank in zip(nodes, ranks)}


def _layer_percentiles(graphs: dict) -> dict:
    """{layer: {metric: {paper_id: percentile}}} for a set of layer graphs."""
    result = {}
    for layer in PAPER_LAYERS:
        scores = centrality_scores(graphs[layer])["scores"]
        result[layer] = {metric: _percentiles(scores[metric]) for metric in PAPER_METRICS}
    return result


def _weakest(percentiles: dict, pid: str) -> float:
    """Lowest of the three percentiles; central papers exceed the cutoff here."""
    return min(percentiles[metric][pid] for metric in PAPER_METRICS)


def _core_groups(early: dict, full: dict) -> dict[str, str]:
    """Label each early paper by its move in or out of the central group."""
    labels = {
        (True, True): "stayed", (False, True): "entered",
        (True, False): "left", (False, False): "never",
    }
    return {
        pid: labels[
            _weakest(early, pid) > CENTRAL_PERCENTILE,
            _weakest(full, pid) > CENTRAL_PERCENTILE,
        ]
        for pid in early["degree"]
    }


def core_transitions(shifts: dict, full: dict, meta: dict) -> dict:
    """Papers that kept, gained, or lost a central position, per layer."""
    result = {}
    for layer in PAPER_LAYERS:
        groups = {name: _core_groups(shifts[name]["_early"][layer], full[layer]) for name in SPLITS}
        early = shifts[MAIN_SPLIT]["_early"][layer]
        main, other = groups[MAIN_SPLIT], groups["B"]
        rows = {"stayed": [], "entered": [], "left": []}
        for pid, group in main.items():
            if group == "never":
                continue
            before, after = _weakest(early, pid), _weakest(full[layer], pid)
            rows[group].append({
                "paper_id": pid,
                "title": meta[pid]["title"],
                "year": meta[pid]["year"],
                "weakest_early": _r(before, 4),
                "weakest_full": _r(after, 4),
                "change": _r(after - before, 4),
                "group_B": other.get(pid),
            })
        for group in rows.values():
            group.sort(key=lambda row: (-abs(row["change"]), row["paper_id"]))
        central = [p for p in full[layer]["degree"] if _weakest(full[layer], p) > CENTRAL_PERCENTILE]
        result[layer] = {
            "counts": {name: dict(Counter(labels.values())) for name, labels in groups.items()},
            "full_graph_central": len(central),
            "full_graph_central_early_period": sum(p in main for p in central),
            "papers": rows,
        }
    return result


def paper_centrality(papers: list[dict]) -> dict:
    similarity = embedding_similarity(papers)
    meta = {paper["paper_id"]: paper for paper in papers}
    print("Full graphs (all papers)", flush=True)
    full = _layer_percentiles(build_layers(papers, list(range(len(papers))), similarity, SEMANTIC_K))

    shifts = {}
    for name, periods in SPLITS.items():
        indices = [i for i, paper in enumerate(papers) if paper["year"] in periods["early"]]
        print(f"Split {name}: early graphs ({len(indices)} papers)", flush=True)
        early = _layer_percentiles(build_layers(papers, indices, similarity, SEMANTIC_K))
        shifts[name] = {
            layer: {
                metric: {
                    pid: full[layer][metric][pid] - pct
                    for pid, pct in early[layer][metric].items()
                }
                for metric in PAPER_METRICS
            }
            for layer in PAPER_LAYERS
        }
        shifts[name]["_early"] = early

    result = {
        "parameters": {
            "splits": {name: {k: list(v) for k, v in p.items()} for name, p in SPLITS.items()},
            "main_split": MAIN_SPLIT,
            "graphs": "early-period papers vs all papers; semantic k-NN rebuilt in each",
            "semantic_k": SEMANTIC_K,
            "metrics": "degree, weighted PageRank, betweenness (400 sources, seed 42)",
            "percentile": "rank among all nodes of each graph, 1 = most central",
            "shift": "percentile in full graph minus percentile in early graph",
            "robust": "same sign of shift in splits A and B (papers early in both)",
            "top_kept": PAPER_TOP,
            "central": f"percentile > {CENTRAL_PERCENTILE} in all three metrics",
            "weakest": "lowest of the three percentiles of a paper",
        },
        "layers": {},
        "core_transitions": core_transitions(shifts, full, meta),
    }
    main, other = shifts[MAIN_SPLIT], shifts["B"]
    for layer in PAPER_LAYERS:
        result["layers"][layer] = {}
        for metric in PAPER_METRICS:
            a, b = main[layer][metric], other[layer][metric]
            common = sorted(set(a) & set(b))
            rho = spearmanr([a[p] for p in common], [b[p] for p in common])[0]
            robust = [p for p in a if p in b and a[p] != 0 and np.sign(a[p]) == np.sign(b[p])]

            def entry(pid):
                return {
                    "paper_id": pid,
                    "title": meta[pid]["title"],
                    "year": meta[pid]["year"],
                    "percentile_early": _r(main["_early"][layer][metric][pid], 4),
                    "percentile_full": _r(full[layer][metric][pid], 4),
                    "shift_A": _r(a[pid], 4),
                    "shift_B": _r(b[pid], 4),
                }

            ranked = sorted(robust, key=lambda p: (-a[p], p))
            result["layers"][layer][metric] = {
                "early_papers": len(a),
                "common_papers": len(common),
                "spearman_shift_A_vs_B": _r(rho),
                "same_sign_fraction": _r(np.mean([np.sign(a[p]) == np.sign(b[p]) for p in common])),
                "robust_papers": len(robust),
                "mean_shift_A": _r(np.mean(list(a.values())), 4),
                "gainers": [entry(p) for p in ranked[:PAPER_TOP]],
                "losers": [entry(p) for p in ranked[::-1][:PAPER_TOP]],
            }
    return result


def print_papers(result: dict, top: int = 5) -> None:
    for layer, data in result["core_transitions"].items():
        print(f"\n{layer}: central = percentile > {CENTRAL_PERCENTILE} in all three metrics")
        for name, counts in data["counts"].items():
            print(f"  split {name}: " + ", ".join(
                f"{group} {counts.get(group, 0)}" for group in ("stayed", "entered", "left", "never")
            ))
        print(
            f"  full graph: {data['full_graph_central']} central papers, "
            f"{data['full_graph_central_early_period']} from the early period (split {MAIN_SPLIT})"
        )
        for group in ("entered", "left"):
            for row in data["papers"][group][:top]:
                print(
                    f"  {group:<7} {row['year']} {row['weakest_early']:.2f}->"
                    f"{row['weakest_full']:.2f} (B: {row['group_B']}) {row['title'][:60]}"
                )


# ---------------------------------------------------------------- main ---


def main() -> None:
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    if part not in {"all", "keywords", "papers"}:
        raise SystemExit("usage: python src/temporal_centrality.py [keywords|papers]")
    papers, _ = load_corpus()
    output = (
        json.loads(OUTPUT_PATH.read_text(encoding="utf-8")) if OUTPUT_PATH.exists() else {}
    )
    if part in {"all", "keywords"}:
        output["keywords"] = keyword_centrality(papers)
        print_keywords(output["keywords"])
    if part in {"all", "papers"}:
        output["papers"] = paper_centrality(papers)
        print_papers(output["papers"])
    OUTPUT_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nWrote {OUTPUT_PATH.relative_to(RESULTS_DIR.parent)}")


if __name__ == "__main__":
    main()
