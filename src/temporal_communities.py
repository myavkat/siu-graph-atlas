"""Community change between the early period and the full corpus.

Both layers (G_kw and G_sem) are built for the 2020-2023 papers and for all
papers, with semantic k-NN rebuilt in each set. Weighted Louvain communities
are compared in two ways:

Structure: where do the early papers of each early community end up in the
    full graph? A community can continue, split, or merge with others. The
    same measures are computed for random starting papers of equal size, so
    the gap to that control reflects time order rather than graph growth.

Trend: does a community of the full graph hold more or fewer late-period
    papers than expected from the corpus? Communities cannot vanish here,
    because early papers stay in the full graph; a low late share marks a
    fading topic instead.

Usage:
    python src/temporal_communities.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import hypergeom
from sklearn.metrics import normalized_mutual_info_score

from analyze import COMMUNITY_SEEDS, NULL_RUNS, RNG_SEED, _louvain, _r
from corpus import load_corpus
from graphs import embedding_similarity
from temporal_yearly import LAYERS, SEMANTIC_K, build_layers

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"
OUTPUT_PATH = RESULTS_DIR / "temporal_communities.json"

EARLY_YEARS = (2020, 2021, 2022, 2023)
MIN_SIZE = 20  # Smaller communities are not tracked.
CONTINUE_SHARE = 0.50  # Share of an early community found in one full community.
SPLIT_SHARE = 0.25  # A split needs two full communities that each hold this share.
NEW_SHARE = 0.75  # Late-period share that marks a new community.
ALPHA = 0.05  # Holm-corrected level for growing and fading communities.
RANDOM_RUNS = NULL_RUNS  # 20 random starting sets, seeds 42-61.
STRUCTURE_KEYS = ("tracked", "continued", "split", "merged", "nmi")


def communities(graph, seed: int) -> list[set[str]]:
    """Weighted Louvain communities, largest first."""
    partition, _ = _louvain(graph, "weight", seed)
    return sorted((set(c) for c in partition), key=lambda c: (-len(c), min(c)))


def transitions(start: list[set[str]], full: list[set[str]]) -> dict:
    """Follow the papers of each tracked starting community into the full graph."""
    label = {pid: i for i, community in enumerate(full) for pid in community}
    flows = []
    for community in start:
        if len(community) < MIN_SIZE:
            continue
        counts = Counter(label[pid] for pid in community)
        ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        shares = [(target, count / len(community)) for target, count in ranked]
        flows.append({
            "size": len(community),
            "targets": shares,
            "continued": shares[0][1] >= CONTINUE_SHARE,
            "split": sum(share >= SPLIT_SHARE for _, share in shares) >= 2,
        })
    main = Counter(flow["targets"][0][0] for flow in flows if flow["continued"])
    for flow in flows:
        flow["merged"] = flow["continued"] and main[flow["targets"][0][0]] >= 2
    start_label = {pid: i for i, community in enumerate(start) for pid in community}
    pids = sorted(start_label)
    nmi = normalized_mutual_info_score(
        [start_label[pid] for pid in pids], [label[pid] for pid in pids]
    )
    n = len(flows)
    return {
        "flows": flows,
        "summary": {
            "tracked": n,
            "continued": sum(flow["continued"] for flow in flows) / n,
            "split": sum(flow["split"] for flow in flows) / n,
            "merged": sum(flow["merged"] for flow in flows) / n,
            "nmi": float(nmi),
        },
    }


def seed_mean(graph, full_by_seed: dict) -> tuple[dict, dict]:
    """Mean and sd over Louvain seeds 0-9 of the structure measures."""
    rows = [
        transitions(communities(graph, seed), full_by_seed[seed])["summary"]
        for seed in COMMUNITY_SEEDS
    ]
    mean = {key: float(np.mean([row[key] for row in rows])) for key in STRUCTURE_KEYS}
    std = {key: float(np.std([row[key] for row in rows], ddof=1)) for key in STRUCTURE_KEYS}
    return mean, std


def top_keywords(community: set[str], meta: dict, n: int = 5) -> list[str]:
    counts = Counter(word for pid in community for word in set(meta[pid]["keywords"]))
    return [word for word, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:n]]


def trends(full_42, full_by_seed, meta, early: set[str]) -> dict:
    """Late-period share of each full-graph community against the corpus share."""
    total, n_early = len(meta), len(early)
    n_late = total - n_early
    rows = []
    for index, community in enumerate(full_42):
        if len(community) < MIN_SIZE:
            continue
        size, late = len(community), len(community - early)
        low = hypergeom.cdf(late, total, n_late, size)
        high = hypergeom.sf(late - 1, total, n_late, size)
        # Late share of the best-matching community under the other seeds.
        matched, overlaps = [], []
        for partition in full_by_seed.values():
            best = max(partition, key=lambda c: len(c & community) / len(c | community))
            matched.append(len(best - early) / len(best))
            overlaps.append(len(best & community) / len(best | community))
        early_count = size - late
        rows.append({
            "community": index,
            "top_keywords": top_keywords(community, meta),
            "size": size,
            "papers_early": early_count,
            "papers_late": late,
            "late_share": _r(late / size, 4),
            "share_ratio": _r((late / n_late) / (early_count / n_early), 4) if early_count else None,
            "p": float(min(1.0, 2 * min(low, high))),
            "late_share_seeds_min": _r(min(matched), 4),
            "late_share_seeds_max": _r(max(matched), 4),
            "mean_seed_overlap": _r(np.mean(overlaps), 4),
        })
    expected = n_late / total
    running = 0.0
    for rank, row in enumerate(sorted(rows, key=lambda row: row["p"])):
        running = max(running, min(1.0, row["p"] * (len(rows) - rank)))
        row["p_holm"] = running
        if row["late_share"] >= NEW_SHARE:
            row["trend"] = "new"
        elif running < ALPHA:
            row["trend"] = "growing" if row["late_share"] > expected else "fading"
        else:
            row["trend"] = "as expected"
    return {"expected_late_share": _r(expected, 4), "communities": rows}


def run(papers: list[dict]) -> dict:
    similarity = embedding_similarity(papers)
    meta = {paper["paper_id"]: paper for paper in papers}
    early_indices = [i for i, paper in enumerate(papers) if paper["year"] in EARLY_YEARS]
    early = {papers[i]["paper_id"] for i in early_indices}
    full_graphs = build_layers(papers, list(range(len(papers))), similarity, SEMANTIC_K)
    early_graphs = build_layers(papers, early_indices, similarity, SEMANTIC_K)
    full_by_seed = {
        layer: {seed: communities(full_graphs[layer], seed) for seed in COMMUNITY_SEEDS}
        for layer in LAYERS
    }
    print(f"Early graph: {len(early_indices)} papers, full graph: {len(papers)} papers", flush=True)

    random_rows = {layer: [] for layer in LAYERS}
    for run_index in range(RANDOM_RUNS):
        rng = np.random.default_rng(RNG_SEED + run_index)
        indices = sorted(rng.choice(len(papers), size=len(early_indices), replace=False).tolist())
        graphs = build_layers(papers, indices, similarity, SEMANTIC_K)
        for layer in LAYERS:
            random_rows[layer].append(seed_mean(graphs[layer], full_by_seed[layer])[0])
        print(f"Random start {run_index + 1}/{RANDOM_RUNS}", flush=True)

    layers = {}
    for layer in LAYERS:
        observed, seed_std = seed_mean(early_graphs[layer], full_by_seed[layer])
        structure = {}
        for key in STRUCTURE_KEYS:
            values = np.asarray([row[key] for row in random_rows[layer]])
            std = values.std(ddof=1)
            structure[key] = {
                "observed": _r(observed[key]),
                "observed_seed_std": _r(seed_std[key]),
                "random_mean": _r(values.mean()),
                "random_std": _r(std),
                "random_min": _r(values.min()),
                "random_max": _r(values.max()),
                "z": _r((observed[key] - values.mean()) / std) if std > 0 else None,
            }
        start_42 = communities(early_graphs[layer], RNG_SEED)
        full_42 = communities(full_graphs[layer], RNG_SEED)
        example = transitions(start_42, full_42)
        tracked = [c for c in start_42 if len(c) >= MIN_SIZE]
        flows = [
            {
                "early_community": i,
                "top_keywords": top_keywords(community, meta),
                "size": flow["size"],
                "continued": flow["continued"],
                "split": flow["split"],
                "merged": flow["merged"],
                "targets": [
                    {"community": target, "share": _r(share, 4)}
                    for target, share in flow["targets"] if share >= 0.10
                ],
            }
            for i, (community, flow) in enumerate(zip(tracked, example["flows"]))
        ]
        layers[layer] = {
            "coverage_seed42": {
                "early_communities": len(start_42),
                "early_tracked": len(tracked),
                "early_papers_tracked": sum(map(len, tracked)),
                "full_communities": len(full_42),
                "full_tracked": sum(len(c) >= MIN_SIZE for c in full_42),
                "full_papers_tracked": sum(len(c) for c in full_42 if len(c) >= MIN_SIZE),
            },
            "structure": structure,
            "transitions_seed42": flows,
            "trends_seed42": trends(full_42, full_by_seed[layer], meta, early),
        }
    return {
        "parameters": {
            "early_years": list(EARLY_YEARS),
            "early_papers": len(early_indices),
            "full_papers": len(papers),
            "semantic_k": SEMANTIC_K,
            "min_community_size": MIN_SIZE,
            "continue_share": CONTINUE_SHARE,
            "split_share": SPLIT_SHARE,
            "new_share": NEW_SHARE,
            "structure": "shares of tracked early communities, mean over Louvain seeds 0-9; "
                         "events can overlap",
            "control": "random starting papers from all years, same size as the early period",
            "control_runs": RANDOM_RUNS,
            "control_seeds": f"{RNG_SEED}-{RNG_SEED + RANDOM_RUNS - 1}",
            "trend_test": f"two-sided hypergeometric, Holm-corrected per layer, level {ALPHA}",
        },
        "layers": layers,
    }


def print_results(result: dict) -> None:
    for layer, data in result["layers"].items():
        cover = data["coverage_seed42"]
        print(
            f"\n=== {layer} ===\nseed 42: early {cover['early_tracked']} of {cover['early_communities']} "
            f"communities tracked ({cover['early_papers_tracked']} papers), full {cover['full_tracked']} "
            f"of {cover['full_communities']} ({cover['full_papers_tracked']} papers)"
        )
        print(f"Structure (10 Louvain seeds) vs {RANDOM_RUNS} random starts")
        for key, row in data["structure"].items():
            z = "n/a" if row["z"] is None else f"{row['z']:+.2f}"
            print(
                f"  {key:<10} real {row['observed']:.3f}  random {row['random_mean']:.3f} +- "
                f"{row['random_std']:.3f} [{row['random_min']:.3f}, {row['random_max']:.3f}]  z {z}"
            )
        print("Early communities (seed 42)")
        for flow in data["transitions_seed42"]:
            events = ",".join(k for k in ("continued", "split", "merged") if flow[k]) or "dispersed"
            targets = " ".join(f"F{t['community']}:{t['share']:.0%}" for t in flow["targets"])
            print(
                f"  E{flow['early_community']} n={flow['size']:<4} {events:<18} -> {targets}  "
                f"[{', '.join(flow['top_keywords'][:3])}]"
            )
        trend = data["trends_seed42"]
        print(f"Trends (seed 42), expected late share {trend['expected_late_share']:.3f}")
        for row in sorted(trend["communities"], key=lambda row: -row["late_share"]):
            print(
                f"  F{row['community']:<2} {row['papers_early']:>3}+{row['papers_late']:<3} late "
                f"{row['late_share']:.2f} (seeds {row['late_share_seeds_min']:.2f}-"
                f"{row['late_share_seeds_max']:.2f}, overlap {row['mean_seed_overlap']:.2f}) "
                f"x{row['share_ratio'] or float('nan'):.2f} p {row['p_holm']:.1e} {row['trend']:<11} "
                f"[{', '.join(row['top_keywords'][:4])}]"
            )


def main() -> None:
    papers, _ = load_corpus()
    result = run(papers)
    OUTPUT_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print_results(result)
    print(f"\nWrote {OUTPUT_PATH.relative_to(RESULTS_DIR.parent)}")


if __name__ == "__main__":
    main()
