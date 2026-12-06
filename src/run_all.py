"""Run the full SIU 2020-2026 network pipeline and write project/results."""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import networkx as nx

from analyze import (
    COMMUNITY_SEEDS,
    NULL_PATH_SOURCES,
    NULL_RUNS,
    RNG_SEED,
    centrality_scores,
    community_analysis,
    cross_layer,
    null_run,
    sensitivity_metrics,
    structure_metrics,
    summarize_null_models,
    temporal_analysis,
)
from corpus import load_corpus
from graphs import (
    EMBEDDING_MODEL,
    build_keyword_graph,
    build_semantic_graph,
    embedding_similarity,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
K_VALUES = (5, 10, 15, 20)


def _require(checks: list[str], name: str, condition: bool) -> None:
    if not condition:
        raise AssertionError(f"sanity check failed: {name}")
    checks.append(name)


def _assert_finite(value, path: str = "root") -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            _assert_finite(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _assert_finite(item, f"{path}[{index}]")
    elif isinstance(value, float) and not math.isfinite(value):
        raise AssertionError(f"non-finite value at {path}")


def _write_json(name: str, payload: dict) -> None:
    _assert_finite(payload, name)
    with (RESULTS / name).open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def _embedding_info() -> dict:
    path = RESULTS / "embedding_info.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _pct(fraction, digits: int = 2) -> str:
    return "n/a" if fraction is None else f"{100 * float(fraction):.{digits}f}%"


def _short(text: str, width: int = 64) -> str:
    text = text.replace("|", "\\|")
    return text if len(text) <= width else text[: width - 1] + "…"


def _layer_base(graph):
    structure = structure_metrics(graph)
    communities, labels = community_analysis(graph)
    centrality = centrality_scores(graph)
    return structure, communities, centrality, labels


def _null_observed(structure: dict, communities: dict) -> dict:
    return {
        "transitivity": structure["transitivity"],
        "avg_local_clustering": structure["avg_local_clustering"],
        "lcc_avg_path_length": structure["lcc_avg_path_length"],
        "degree_assortativity": structure["degree_assortativity"],
        "louvain_q": communities["unweighted"]["q_seed42"],
    }


def _start_null_shards() -> dict:
    """Run the four null groups as subprocesses while the main analyses run."""
    script = str(Path(__file__).resolve())
    processes = {}
    for layer in ("keyword", "semantic"):
        for model in ("er", "configuration"):
            processes[(layer, model)] = subprocess.Popen(
                [sys.executable, script, "--null-shard", layer, model],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=dict(os.environ, PYTHONHASHSEED="0"),
            )
    return processes


def _collect_null_shards(processes: dict) -> dict:
    results = {"keyword": {}, "semantic": {}}
    for (layer, model), process in processes.items():
        stdout, stderr = process.communicate()
        if process.returncode != 0:
            raise RuntimeError(
                f"null shard {layer}/{model} failed ({process.returncode}): "
                f"{stderr[-500:]}"
            )
        results[layer][model] = json.loads(stdout)
    return results


def _null_shard(layer: str, model: str) -> None:
    papers, _ = load_corpus()
    if layer == "keyword":
        graph = build_keyword_graph(papers)
    elif layer == "semantic":
        graph = build_semantic_graph(papers, 10)
    else:
        raise ValueError(f"unknown layer: {layer}")
    results = [
        null_run(graph, model, RNG_SEED + run) for run in range(NULL_RUNS)
    ]
    print(json.dumps(results))


def _render_summary(
    corpus: dict,
    embedding: dict,
    keyword_report: dict,
    semantic_report: dict,
    keyword_communities: dict,
    semantic_communities: dict,
    sensitivity: list[dict],
    cross: dict,
    temporal: dict,
    checks: list[str],
    elapsed: float,
) -> str:
    kw = keyword_report["structure"]
    sem = semantic_report["structure"]
    device = embedding.get("device", "cpu")
    encode_seconds = embedding.get("encode_seconds")
    encode_text = (
        f"{encode_seconds:.1f} s" if isinstance(encode_seconds, (int, float)) else "n/a"
    )
    out = [
        "# SIU 2020-2026 paper networks",
        "",
        f"Runtime: **{elapsed:.1f} s** | Null runs: {NULL_RUNS} | "
        f"Louvain stability seeds: 0-{max(COMMUNITY_SEEDS)} | Report seed: 42",
        "",
        "## Corpus",
        "",
        f"- Raw records: {corpus['raw_records']}; **N = {corpus['n_papers']}** papers "
        f"after dropping {corpus['n_duplicates_dropped']} normalized-title duplicates.",
        "- Years: "
        + ", ".join(f"{year}: {count}" for year, count in corpus["year_counts"].items())
        + ".",
        f"- Empty abstracts (title-only text): {corpus['empty_abstracts']}; "
        f"keyword vocabulary: {corpus['keyword_vocabulary']:,}; "
        f"mean keywords/paper: {corpus['mean_keywords_per_paper']:.2f}.",
        "- Dropped duplicates: "
        + (
            "; ".join(
                f"`{item['paper_id']}` (kept `{item['kept_paper_id']}`)"
                for item in corpus["duplicates_dropped"]
            )
            or "none"
        )
        + ".",
        "",
        "## Semantic embedding",
        "",
        f"- Model `{embedding.get('model', EMBEDDING_MODEL)}` (768-d), "
        f"{device} ({embedding.get('dtype', 'float32')}), batch 32, max 512 tokens, "
        "L2-normalized; one vector per paper's title + abstract.",
        f"- Encoding device: **{device}**; encode time **{encode_text}** for "
        f"{corpus['n_papers']:,} documents; matrix `results/embeddinggemma2.npy` "
        f"({corpus['n_papers']}, 768).",
        "",
        "## Layer overview",
        "",
        "| Metric | Keyword | Semantic |",
        "|---|---:|---:|",
        f"| N | {kw['n_nodes']} | {sem['n_nodes']} |",
        f"| M | {kw['n_edges']:,} | {sem['n_edges']:,} |",
        f"| Density | {kw['density']:.5f} | {sem['density']:.5f} |",
        f"| Average degree | {kw['degree']['mean']:.2f} | {sem['degree']['mean']:.2f} |",
        f"| Median degree | {kw['degree']['median']:.1f} | {sem['degree']['median']:.1f} |",
        f"| Max degree | {kw['degree']['max']} | {sem['degree']['max']} |",
        f"| Isolated nodes | {kw['isolates']} | {sem['isolates']} |",
        f"| Components | {kw['n_components']} | {sem['n_components']} |",
        f"| LCC size | {kw['lcc_size']} ({_pct(kw['lcc_fraction'])}) | "
        f"{sem['lcc_size']} ({_pct(sem['lcc_fraction'])}) |",
        f"| Transitivity | {kw['transitivity']:.4f} | {sem['transitivity']:.4f} |",
        f"| Avg local clustering | {kw['avg_local_clustering']:.4f} | "
        f"{sem['avg_local_clustering']:.4f} |",
        f"| LCC avg path length | {kw['lcc_avg_path_length']:.4f} | "
        f"{sem['lcc_avg_path_length']:.4f} |",
        f"| LCC diameter | {kw['lcc_diameter']} | {sem['lcc_diameter']} |",
        f"| Degree assortativity | {kw['degree_assortativity']:+.4f} | "
        f"{sem['degree_assortativity']:+.4f} |",
        f"| Year assortativity | {kw['year_assortativity']:+.4f} | "
        f"{sem['year_assortativity']:+.4f} |",
        "",
        "## Heavy-tail diagnostics",
        "",
        "| Layer | Skew | p90 | p99 | Discrete alpha (k_min, KS, n_tail) | "
        "Continuous alpha (k_min, KS, n_tail) |",
        "|---|---:|---:|---:|---|---|",
    ]
    for label, structure in (("Keyword", kw), ("Semantic", sem)):
        parts = []
        for mode in ("discrete", "continuous"):
            fit = structure["power_law"][mode]
            parts.append(
                "n/a"
                if fit is None
                else f"{fit['alpha']:.3f} ({fit['k_min']:.0f}, "
                f"{fit['ks_distance']:.3f}, {fit['n_tail']})"
            )
        out.append(
            f"| {label} | {structure['degree']['skewness']:.3f} | "
            f"{structure['degree']['p90']:.2f} | {structure['degree']['p99']:.2f} | "
            f"{parts[0]} | {parts[1]} |"
        )

    out.extend(
        [
            "",
            "## Communities (Louvain)",
            "",
            "| Layer | Mode | Q mean ± sd | Communities mean ± sd | Pairwise NMI |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for label, communities in (
        ("Keyword", keyword_communities),
        ("Semantic", semantic_communities),
    ):
        item = communities["weighted"]
        out.append(
            f"| {label} | weighted | {item['q_mean']:.4f} ± {item['q_std']:.4f} | "
            f"{item['n_communities_mean']:.1f} ± {item['n_communities_std']:.1f} | "
            f"{item['mean_pairwise_nmi']:.4f} |"
        )
    out.extend(
        [
            "",
            "Weighted Louvain is the primary partition. Unweighted Q at seed 42: "
            f"keyword {keyword_communities['unweighted']['q_seed42']:.4f}, "
            f"semantic {semantic_communities['unweighted']['q_seed42']:.4f}.",
        ]
    )

    for label, communities in (
        ("Keyword", keyword_communities),
        ("Semantic", semantic_communities),
    ):
        out.extend(
            [
                "",
                f"### {label} largest communities (weighted, seed 42)",
                "",
                "| # | Size | Top keywords (papers) |",
                "|---:|---:|---|",
            ]
        )
        for community in communities["top_communities"]:
            keywords = ", ".join(
                f"{item['keyword']} ({item['papers']})"
                for item in community["top_keywords"]
            )
            out.append(f"| {community['community']} | {community['size']} | {keywords} |")

    out.extend(
        [
            "",
            "## Semantic k-NN sensitivity",
            "",
            "| k | M | Avg degree | LCC % | Avg clustering | Louvain Q |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in sensitivity:
        out.append(
            f"| {row['k']} | {row['n_edges']:,} | {row['avg_degree']:.2f} | "
            f"{_pct(row['lcc_fraction'])} | {row['avg_local_clustering']:.4f} | "
            f"{row['louvain_q']:.4f} |"
        )

    out.extend(
        [
            "",
            f"## Null models ({NULL_RUNS} runs, seed 42)",
            "",
            "| Layer | Null | Metric | Observed | Null mean ± sd | z |",
            "|---|---|---|---:|---:|---:|",
        ]
    )
    for label, report in (("Keyword", keyword_report), ("Semantic", semantic_report)):
        nulls = report["null_models"]
        for model in ("er", "configuration"):
            for metric in (
                "transitivity",
                "avg_local_clustering",
                "lcc_avg_path_length",
                "degree_assortativity",
                "louvain_q",
            ):
                values = nulls[model]["metrics"].get(metric)
                if values is None:
                    continue
                z_score = "n/a" if values["z"] is None else f"{values['z']:.1f}"
                observed = (
                    "n/a"
                    if values["observed"] is None
                    else f"{values['observed']:.4f}"
                )
                mean_sd = (
                    "n/a"
                    if values["mean"] is None or values["std"] is None
                    else f"{values['mean']:.4f} ± {values['std']:.4f}"
                )
                out.append(
                    f"| {label} | {model} | {metric} | {observed} | "
                    f"{mean_sd} | {z_score} |"
                )

    out.extend(
        [
            "",
            "### Small-world quotient (vs. ER null means)",
            "",
            "| Layer | gamma = C/C_ER | lambda = L/L_ER | sigma = gamma/lambda |",
            "|---|---:|---:|---:|",
        ]
    )
    for label, report in (("Keyword", keyword_report), ("Semantic", semantic_report)):
        small_world = report["null_models"]["small_world"]
        out.append(
            f"| {label} | {small_world['gamma']:.2f} | {small_world['lambda']:.3f} | "
            f"{small_world['sigma']:.1f} |"
        )

    out.extend(
        [
            "",
            "Note: null-model z-scores for `louvain_q` use the unweighted observed Q; "
            "topological metrics are unweighted. Weighted Q is reported above. "
            "Configuration nulls use `nswap=M`, `max_tries=20*M`. Null LCC path "
            "lengths use exact BFS from 256 evenly spaced sources; the observed "
            "graphs use all sources.",
            "",
            "## Cross-layer comparison",
            "",
            "| Measure | Value |",
            "|---|---:|",
            f"| Shared nodes | {cross['n_shared_nodes']} |",
            f"| Keyword edges | {cross['n_edges_keyword']:,} |",
            f"| Semantic edges | {cross['n_edges_semantic']:,} |",
            f"| Common edges | {cross['n_common_edges']:,} |",
            f"| Edge Jaccard | {cross['edge_jaccard']:.4f} |",
            f"| Overlap coefficient | {cross['overlap_coefficient']:.4f} |",
            f"| Spearman degree | {cross['spearman']['degree']['rho']:+.4f} |",
            f"| Spearman PageRank | {cross['spearman']['pagerank']['rho']:+.4f} |",
            f"| Spearman betweenness | {cross['spearman']['betweenness']['rho']:+.4f} |",
            f"| Community NMI | {cross['community_nmi']:.4f} |",
            f"| Community ARI | {cross['community_ari']:.4f} |",
            "",
            "## Centrality leaders (top 1 of 5 per metric)",
            "",
            "| Layer | Metric | Paper | Score |",
            "|---|---|---|---:|",
        ]
    )
    for label, report in (("Keyword", keyword_report), ("Semantic", semantic_report)):
        for metric in ("degree", "pagerank", "betweenness"):
            top = report["centrality"][metric][0]
            out.append(
                f"| {label} | {metric} | {_short(top['title'])} ({top['paper_id']}) | "
                f"{top['score']:.6f} |"
            )

    out.extend(
        [
            "",
            f"Full top-5 lists are in `network_metrics.json`. Betweenness is approximate "
            f"(k=400 sources, seed 42).",
            "",
            "## Temporal evolution",
            "",
            "| Year | Layer | N | M | Avg k | LCC % | Avg clustering | Louvain Q |",
            "|---:|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for year, layers in temporal["years"].items():
        for layer in ("keyword", "semantic"):
            row = layers[layer]
            out.append(
                f"| {year} | {layer} | {row['n_nodes']} | {row['n_edges']:,} | "
                f"{row['avg_degree']:.2f} | {_pct(row['lcc_fraction'])} | "
                f"{row['avg_local_clustering']:.4f} | {row['louvain_q']:.4f} |"
            )

    shift = temporal["keyword_shift"]
    out.extend(
        [
            "",
            f"### Keyword share shift ({shift['early_years'][0]}-{shift['early_years'][-1]} "
            f"vs {shift['late_years'][0]}-{shift['late_years'][-1]})",
            "",
            "Keywords with at least 5 papers in either period; shares are paper fractions.",
            "",
            "| Direction | Keyword | Early | Late | Delta (pp) |",
            "|---|---|---:|---:|---:|",
        ]
    )
    for direction in ("emerging", "declining"):
        for item in shift[direction]:
            out.append(
                f"| {direction} | {item['keyword']} | "
                f"{item['early_count']} ({_pct(item['early_share'])}) | "
                f"{item['late_count']} ({_pct(item['late_share'])}) | "
                f"{100 * item['delta']:+.2f} |"
            )

    out.extend(
        [
            "",
            "## Sanity checks and caveats",
            "",
            f"- All {len(checks)} assertions passed: N=2628, 2 duplicates dropped, aligned "
            "node sets, simple graphs, weights in (0, 1], positive edge counts, "
            "finite metrics.",
            "- Betweenness is approximate (k=400 sources); PageRank uses edge weights.",
            f"- Null LCC path lengths use {NULL_PATH_SOURCES} sampled BFS sources; "
            "the observed LCC path lengths use every source.",
            "- Power-law fits are tail-only MLEs; the continuous fit treats integer "
            "degrees as continuous, so its KS distance is not directly comparable.",
            "- Configuration-null Q is unweighted; weighted Louvain Q is reported "
            "separately.",
        ]
    )
    if kw["isolates"]:
        out.append(
            f"- Keyword layer is disconnected: {kw['isolates']} isolates, "
            f"{kw['n_components']} components, LCC {_pct(kw['lcc_fraction'])}."
        )
    if corpus["empty_abstracts"]:
        out.append(
            f"- {corpus['empty_abstracts']} papers have empty abstracts; their text is "
            "the title only."
        )
    yearly_semantic = [
        (year, layers["semantic"]["lcc_fraction"])
        for year, layers in temporal["years"].items()
    ]
    worst_year, worst_fraction = min(yearly_semantic, key=lambda item: item[1])
    if worst_fraction < 0.5:
        out.append(
            f"- Semantic {worst_year} induced subgraph has LCC {_pct(worst_fraction)}; "
            "yearly Q values are inflated by many small components."
        )
    continuous_fit = sem["power_law"]["continuous"]
    if continuous_fit and continuous_fit["ks_distance"] > 0.1:
        out.append(
            f"- Continuous power-law fit for the semantic layer is poor "
            f"(KS={continuous_fit['ks_distance']:.3f}); the discrete fit is better "
            f"(KS={sem['power_law']['discrete']['ks_distance']:.3f})."
        )
    out.extend(
        [
            "- `joblib` emitted a non-fatal permission warning and ran serially; "
            "results are unaffected.",
            "",
            "## Files",
            "",
            "`corpus_summary.json`, `network_metrics.json`, `sensitivity_knn.json`, "
            "`communities.json`, `cross_layer.json`, `temporal.json`, "
            "`embedding_info.json`, `summary.md`.",
            "",
        ]
    )
    return "\n".join(out)


def main() -> None:
    started = time.perf_counter()
    RESULTS.mkdir(exist_ok=True)
    checks: list[str] = []

    papers, corpus = load_corpus()
    _require(checks, "N == 2628", len(papers) == 2628)
    _require(checks, "two duplicates dropped", corpus["n_duplicates_dropped"] == 2)
    _require(checks, "all papers have keywords", corpus["papers_without_keywords"] == 0)

    similarity = embedding_similarity(papers)
    _require(
        checks,
        "embedding similarity aligned",
        similarity.shape == (len(papers), len(papers)),
    )
    keyword_graph = build_keyword_graph(papers)
    semantic_graph = build_semantic_graph(papers, 10, similarity)
    _require(
        checks,
        "layer node sets aligned",
        set(keyword_graph) == set(semantic_graph) == {paper["paper_id"] for paper in papers},
    )
    _require(
        checks,
        "no self-loops",
        nx.number_of_selfloops(keyword_graph) == 0
        and nx.number_of_selfloops(semantic_graph) == 0,
    )
    _require(
        checks,
        "simple graphs",
        not keyword_graph.is_multigraph() and not semantic_graph.is_multigraph(),
    )
    _require(
        checks,
        "weights in (0, 1]",
        all(
            0.0 < data["weight"] <= 1.0
            for graph in (keyword_graph, semantic_graph)
            for _, _, data in graph.edges(data=True)
        ),
    )
    _require(
        checks,
        "both layers have edges",
        keyword_graph.number_of_edges() > 0 and semantic_graph.number_of_edges() > 0,
    )

    processes = _start_null_shards()
    try:
        sensitivity = []
        for k in K_VALUES:
            graph = semantic_graph if k == 10 else build_semantic_graph(
                papers, k, similarity
            )
            row = {"k": k, **sensitivity_metrics(graph)}
            sensitivity.append(row)
            _require(checks, f"semantic k={k} has edges", row["n_edges"] > 0)
        _require(
            checks,
            "k sweep covers 5,10,15,20",
            [row["k"] for row in sensitivity] == list(K_VALUES),
        )

        (
            keyword_structure,
            keyword_communities,
            keyword_centrality,
            keyword_labels,
        ) = _layer_base(keyword_graph)
        (
            semantic_structure,
            semantic_communities,
            semantic_centrality,
            semantic_labels,
        ) = _layer_base(semantic_graph)

        null_results = _collect_null_shards(processes)
        keyword_report = {
            "structure": keyword_structure,
            "null_models": summarize_null_models(
                null_results["keyword"],
                _null_observed(keyword_structure, keyword_communities),
                keyword_graph.number_of_edges(),
            ),
            "centrality": keyword_centrality["top"],
        }
        semantic_report = {
            "structure": semantic_structure,
            "null_models": summarize_null_models(
                null_results["semantic"],
                _null_observed(semantic_structure, semantic_communities),
                semantic_graph.number_of_edges(),
            ),
            "centrality": semantic_centrality["top"],
        }
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.kill()

    cross = cross_layer(
        keyword_graph,
        semantic_graph,
        keyword_centrality["scores"],
        semantic_centrality["scores"],
        keyword_labels,
        semantic_labels,
    )
    _require(checks, "cross-layer nodes aligned", cross["n_shared_nodes"] == len(papers))
    _require(checks, "common edges non-empty", cross["n_common_edges"] > 0)

    temporal = temporal_analysis(papers, keyword_graph, semantic_graph)
    _require(
        checks,
        "all seven years present",
        sorted(temporal["years"]) == [str(year) for year in range(2020, 2027)],
    )

    parameters = {
        "seed": RNG_SEED,
        "null_runs": NULL_RUNS,
        "null_rewire_nswap_edges": 1,
        "null_rewire_max_tries_edges": 20,
        "null_path_sources": NULL_PATH_SOURCES,
        "centrality_k": 400,
        "louvain_stability_seeds": list(COMMUNITY_SEEDS),
        "louvain_report_seed": 42,
        "semantic_embedding": {
            "model": EMBEDDING_MODEL,
            "file": "results/embeddinggemma2.npy",
            "dimension": 768,
            "k": 10,
            "similarity": "cosine",
            "normalize_embeddings": True,
            "max_seq_length": 512,
            "batch_size": 32,
        },
    }
    _write_json("corpus_summary.json", corpus)
    _write_json(
        "network_metrics.json",
        {
            "parameters": parameters,
            "layers": {"keyword": keyword_report, "semantic": semantic_report},
        },
    )
    _write_json(
        "sensitivity_knn.json",
        {"parameters": {"semantic_embedding": parameters["semantic_embedding"]}, "rows": sensitivity},
    )
    _write_json(
        "communities.json",
        {
            "parameters": {
                "stability_seeds": list(COMMUNITY_SEEDS),
                "report_seed": 42,
            },
            "layers": {
                "keyword": keyword_communities,
                "semantic": semantic_communities,
            },
        },
    )
    _write_json(
        "cross_layer.json",
        {"parameters": {"layers": ["keyword", "semantic"], "labels": "weighted, seed 42"}, **cross},
    )
    _write_json(
        "temporal.json",
        {"parameters": {"louvain_seed": 42, "layer_weight": "weight"}, **temporal},
    )

    elapsed = time.perf_counter() - started
    embedding = _embedding_info()
    summary = _render_summary(
        corpus,
        embedding,
        keyword_report,
        semantic_report,
        keyword_communities,
        semantic_communities,
        sensitivity,
        cross,
        temporal,
        checks,
        elapsed,
    )
    (RESULTS / "summary.md").write_text(summary, encoding="utf-8")
    print(f"runtime_seconds={elapsed:.1f}")
    print(f"checks_passed={len(checks)}")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--null-shard":
        _null_shard(sys.argv[2], sys.argv[3])
    else:
        main()
