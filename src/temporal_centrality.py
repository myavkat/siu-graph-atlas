"""Temporal centrality shifts of papers and keywords in G_kw and G_sem.

Both parts use the two paper-paper layers only, with semantic k-NN rebuilt
for every set of papers. A paper's percentile rank in degree, weighted
PageRank, and sampled betweenness describes its position in a graph.

Paper part:
    Papers belong to one year, so the early-period graph is compared with
    the graph of all papers. Early papers are grouped by whether they kept,
    gained, or lost a central position. Random starting sets of the same
    size separate time order from graph growth.

Keyword part:
    Keywords recur, so the early-period graph is compared with the separate
    late-period graph. A keyword's position is the mean position of the
    papers that use it, so it describes those papers, not the keyword as a
    node. Shuffled period labels show how large changes get without time.

Usage:
    python src/temporal_centrality.py [papers|keywords]
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr

from analyze import NULL_RUNS, RNG_SEED, _r, centrality_scores
from corpus import load_corpus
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
SHUFFLE_RUNS = NULL_RUNS  # 20 shuffles of the period labels, seeds 42-61.


# --------------------------------------------------------------- papers ---

PAPER_METRICS = ("degree", "pagerank", "betweenness")
PAPER_LAYERS = ("keyword", "semantic")
PAPER_TOP = 20  # Papers kept per list in the JSON output.
CENTRAL_PERCENTILE = 0.75  # Central = above this percentile in all three metrics.
RANDOM_START_RUNS = NULL_RUNS  # 20 random starting sets, seeds 42-61.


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


def _turnover(groups: dict[str, str]) -> dict[str, float]:
    """Size of the starting core, share that stayed, and share of newcomers."""
    counts = Counter(groups.values())
    start = counts["stayed"] + counts["left"]
    end = counts["stayed"] + counts["entered"]
    return {
        "start_central": start,
        "retention": counts["stayed"] / start,
        "entered_share": counts["entered"] / end,
    }


def random_start_control(papers: list[dict], similarity, full: dict, shifts: dict) -> dict:
    """Core turnover when the starting papers ignore publication year.

    Each run draws as many papers as the early period holds, from all years,
    and compares that graph with the full graph. The same number of papers is
    added as in the real split, so the gap between the real and the random
    values reflects time order rather than graph growth.
    """
    early = shifts[MAIN_SPLIT]["_early"]
    size = len(early["keyword"]["degree"])
    runs = {layer: [] for layer in PAPER_LAYERS}
    for run in range(RANDOM_START_RUNS):
        rng = np.random.default_rng(RNG_SEED + run)
        indices = sorted(rng.choice(len(papers), size=size, replace=False).tolist())
        start = _layer_percentiles(build_layers(papers, indices, similarity, SEMANTIC_K))
        for layer in PAPER_LAYERS:
            runs[layer].append(_turnover(_core_groups(start[layer], full[layer])))
        print(f"Random start {run + 1}/{RANDOM_START_RUNS}", flush=True)
    result = {}
    for layer in PAPER_LAYERS:
        observed = _turnover(_core_groups(early[layer], full[layer]))
        result[layer] = {}
        for key, value in observed.items():
            values = np.asarray([row[key] for row in runs[layer]], dtype=np.float64)
            mean, std = values.mean(), values.std(ddof=1)
            result[layer][key] = {
                "observed": _r(value),
                "random_mean": _r(mean),
                "random_std": _r(std),
                "random_min": _r(values.min()),
                "random_max": _r(values.max()),
                "z": _r((value - mean) / std) if std > 0 else None,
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
            "random_start": "starting papers drawn from all years, same size as the early period",
            "random_start_runs": RANDOM_START_RUNS,
            "random_start_seeds": f"{RNG_SEED}-{RNG_SEED + RANDOM_START_RUNS - 1}",
        },
        "layers": {},
        "core_transitions": core_transitions(shifts, full, meta),
        "random_start_control": random_start_control(papers, similarity, full, shifts),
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
    print(f"\nReal early period vs random starting papers (split {MAIN_SPLIT})")
    for layer, measures in result["random_start_control"].items():
        for key, row in measures.items():
            print(
                f"  {layer:<9} {key:<14} real {row['observed']:.3f}  random {row['random_mean']:.3f} "
                f"+- {row['random_std']:.3f} [{row['random_min']:.3f}, {row['random_max']:.3f}]  z {row['z']:.2f}"
            )


# ------------------------------------------------------------- keywords ---


def _period_positions(papers: list[dict], indices: list[int], similarity) -> dict:
    """{layer: {paper_id: {metric: percentile, "position": mean of the three}}}."""
    percentiles = _layer_percentiles(build_layers(papers, indices, similarity, SEMANTIC_K))
    result = {}
    for layer in PAPER_LAYERS:
        result[layer] = {}
        for pid in percentiles[layer]["degree"]:
            row = {metric: percentiles[layer][metric][pid] for metric in PAPER_METRICS}
            row["position"] = float(np.mean(list(row.values())))
            result[layer][pid] = row
    return result


def _keyword_means(positions: dict, members: dict[str, set[str]], key: str) -> dict[str, float]:
    """Mean position of the papers that use each keyword in one period graph."""
    result = {}
    for word, pids in members.items():
        values = [positions[pid][key] for pid in pids if pid in positions]
        result[word] = float(np.mean(values)) if values else float("nan")
    return result


def _keyword_changes(papers, early_indices, similarity, members, keys) -> dict:
    """{layer: {key: {word: (early mean, late mean)}}} for one labelling."""
    chosen = set(early_indices)
    late_indices = [i for i in range(len(papers)) if i not in chosen]
    early = _period_positions(papers, early_indices, similarity)
    late = _period_positions(papers, late_indices, similarity)
    result = {}
    for layer in PAPER_LAYERS:
        result[layer] = {}
        for key in keys:
            before = _keyword_means(early[layer], members, key)
            after = _keyword_means(late[layer], members, key)
            result[layer][key] = {word: (before[word], after[word]) for word in members}
    return result


def keyword_centrality(papers: list[dict]) -> dict:
    similarity = embedding_similarity(papers)
    early_of = {
        name: [i for i, paper in enumerate(papers) if paper["year"] in periods["early"]]
        for name, periods in SPLITS.items()
    }

    def eligible(name):
        early_set = set(early_of[name])
        early_counts, late_counts = Counter(), Counter()
        for i, paper in enumerate(papers):
            (early_counts if i in early_set else late_counts).update(set(paper["keywords"]))
        words = sorted(
            w for w in early_counts
            if early_counts[w] >= MIN_PAPERS and late_counts[w] >= MIN_PAPERS
        )
        return words, early_counts, late_counts

    words, early_counts, late_counts = eligible(MAIN_SPLIT)
    words_b = set(eligible("B")[0])
    members = {
        word: {paper["paper_id"] for paper in papers if word in paper["keywords"]}
        for word in words
    }
    keys = ("position", *PAPER_METRICS)
    n_early = len(early_of[MAIN_SPLIT])
    n_late = len(papers) - n_early
    print(f"Keywords: {len(words)} in >= {MIN_PAPERS} papers in both periods", flush=True)
    real = _keyword_changes(papers, early_of[MAIN_SPLIT], similarity, members, keys)
    check = _keyword_changes(papers, early_of["B"], similarity, members, ("position",))

    shuffled = {layer: [] for layer in PAPER_LAYERS}
    for run in range(SHUFFLE_RUNS):
        rng = np.random.default_rng(RNG_SEED + run)
        indices = sorted(rng.choice(len(papers), size=n_early, replace=False).tolist())
        changes = _keyword_changes(papers, indices, similarity, members, ("position",))
        for layer in PAPER_LAYERS:
            pairs = changes[layer]["position"]
            shuffled[layer].append([pairs[w][1] - pairs[w][0] for w in words])
        print(f"Shuffle {run + 1}/{SHUFFLE_RUNS}", flush=True)

    share_change = [late_counts[w] / n_late - early_counts[w] / n_early for w in words]
    layers = {}
    for layer in PAPER_LAYERS:
        null = np.asarray(shuffled[layer], dtype=np.float64)  # runs x keywords
        pairs = real[layer]["position"]
        change = np.asarray([pairs[w][1] - pairs[w][0] for w in words])
        mean, std = np.nanmean(null, axis=0), np.nanstd(null, axis=0, ddof=1)
        z = (change - mean) / std
        # Score every shuffle against the other shuffles, as the real split is.
        null_z = np.empty_like(null)
        for run in range(SHUFFLE_RUNS):
            rest = np.delete(null, run, axis=0)
            null_z[run] = (null[run] - np.nanmean(rest, axis=0)) / np.nanstd(rest, axis=0, ddof=1)
        null_mean_abs = np.nanmean(np.abs(null), axis=1)
        null_max_z = np.nanmax(np.abs(null_z), axis=1)
        rows = {}
        for i, word in enumerate(words):
            change_b = check[layer]["position"][word][1] - check[layer]["position"][word][0]
            rows[word] = {
                "papers_early": early_counts[word],
                "papers_late": late_counts[word],
                "position_early": _r(pairs[word][0], 4),
                "position_late": _r(pairs[word][1], 4),
                "change": _r(change[i], 4),
                "change_by_metric": {
                    m: _r(real[layer][m][word][1] - real[layer][m][word][0], 4)
                    for m in PAPER_METRICS
                },
                "shuffle_mean": _r(mean[i], 4),
                "shuffle_std": _r(std[i], 4),
                "z": _r(z[i]),
                "change_B": _r(change_b, 4) if word in words_b else None,
                "beyond_all_shuffles": bool(abs(z[i]) > null_max_z.max()),
            }
        layers[layer] = {
            "mean_abs_change": {
                "observed": _r(np.mean(np.abs(change))),
                "shuffle_mean": _r(null_mean_abs.mean()),
                "shuffle_std": _r(null_mean_abs.std(ddof=1)),
                "shuffle_max": _r(null_mean_abs.max()),
                "z": _r((np.mean(np.abs(change)) - null_mean_abs.mean()) / null_mean_abs.std(ddof=1)),
            },
            "max_abs_z": {
                "observed": _r(np.max(np.abs(z))),
                "shuffle_mean": _r(null_max_z.mean()),
                "shuffle_max": _r(null_max_z.max()),
            },
            "spearman_change_vs_share_change": _r(spearmanr(change, share_change)[0]),
            "keywords": rows,
        }
    both = [[layers[layer]["keywords"][w]["change"] for w in words] for layer in PAPER_LAYERS]
    return {
        "parameters": {
            "split": {k: list(v) for k, v in SPLITS[MAIN_SPLIT].items()},
            "check_split": {k: list(v) for k, v in SPLITS["B"].items()},
            "min_papers_per_period": MIN_PAPERS,
            "graphs": "separate early and late graphs; semantic k-NN rebuilt in each",
            "position": "mean over the keyword's papers of the mean percentile in "
                        "degree, weighted PageRank, and betweenness",
            "control": "period labels shuffled over papers, period sizes kept",
            "control_runs": SHUFFLE_RUNS,
            "control_seeds": f"{RNG_SEED}-{RNG_SEED + SHUFFLE_RUNS - 1}",
        },
        "n_keywords": len(words),
        "spearman_keyword_vs_semantic_change": _r(spearmanr(*both)[0]),
        "layers": layers,
    }


def print_keywords(result: dict, top: int = 8) -> None:
    print(f"\nSpearman of changes, G_kw vs G_sem: {result['spearman_keyword_vs_semantic_change']:.3f}")
    for layer, data in result["layers"].items():
        size, peak = data["mean_abs_change"], data["max_abs_z"]
        print(
            f"\n{layer}: mean |change| real {size['observed']:.4f}, shuffled "
            f"{size['shuffle_mean']:.4f} +- {size['shuffle_std']:.4f} (max {size['shuffle_max']:.4f}), "
            f"z {size['z']:.2f}\n  largest |z| real {peak['observed']:.2f}, shuffled mean "
            f"{peak['shuffle_mean']:.2f}, max {peak['shuffle_max']:.2f}\n"
            f"  Spearman of change vs change in paper share: {data['spearman_change_vs_share_change']:.3f}"
        )
        ranked = sorted(data["keywords"].items(), key=lambda item: -item[1]["z"])
        for title, rows in (("rise", ranked[:top]), ("fall", ranked[::-1][:top])):
            for word, row in rows:
                change_b = "   n/a" if row["change_B"] is None else f"{row['change_B']:+.2f}"
                mark = " *" if row["beyond_all_shuffles"] else ""
                print(
                    f"  {title} {word[:34]:<34} {row['papers_early']:>3} {row['papers_late']:>3} "
                    f"{row['position_early']:.2f}->{row['position_late']:.2f} "
                    f"({row['change']:+.2f}, B {change_b})  z {row['z']:+.2f}{mark}"
                )


# ---------------------------------------------------------------- main ---


def main() -> None:
    part = sys.argv[1] if len(sys.argv) > 1 else "all"
    if part not in {"all", "keywords", "papers"}:
        raise SystemExit("usage: python src/temporal_centrality.py [papers|keywords]")
    papers, _ = load_corpus()
    output = (
        json.loads(OUTPUT_PATH.read_text(encoding="utf-8")) if OUTPUT_PATH.exists() else {}
    )
    if part in {"all", "papers"}:
        output["papers"] = paper_centrality(papers)
        print_papers(output["papers"])
    if part in {"all", "keywords"}:
        output["keywords"] = keyword_centrality(papers)
        print_keywords(output["keywords"])
    OUTPUT_PATH.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nWrote {OUTPUT_PATH.relative_to(RESULTS_DIR.parent)}")


if __name__ == "__main__":
    main()
