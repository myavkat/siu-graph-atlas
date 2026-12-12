"""Network metrics, null models, communities, centrality, and temporal analysis."""

from __future__ import annotations

from collections import Counter

import networkx as nx
import numpy as np
from scipy.optimize import brentq
from scipy.sparse import csr_array
from scipy.sparse.csgraph import dijkstra
from scipy.special import zeta
from scipy.stats import skew, spearmanr
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

RNG_SEED = 42
NULL_RUNS = 50
NULL_PATH_SOURCES = 256
CONFIG_SWAP_FACTOR = 2
COMMUNITY_SEEDS = range(10)
MIN_TAIL = 50
MIN_TAIL_FALLBACK = 20


def _r(value, digits: int = 6):
    """Round a scalar for JSON and turn non-finite values into None."""
    if value is None:
        return None
    value = float(value)
    return round(value, digits) if np.isfinite(value) else None


def _clustering_metrics(graph: nx.Graph) -> tuple[float, float]:
    """Global transitivity and mean local clustering via sparse triangle counts."""
    nodes = list(graph)
    n = len(nodes)
    if not n:
        return 0.0, 0.0
    index = {node: i for i, node in enumerate(nodes)}
    m = graph.number_of_edges()
    rows = np.empty(2 * m, dtype=np.int32)
    cols = np.empty(2 * m, dtype=np.int32)
    for edge_index, (left, right) in enumerate(graph.edges()):
        rows[2 * edge_index] = index[left]
        rows[2 * edge_index + 1] = index[right]
        cols[2 * edge_index] = index[right]
        cols[2 * edge_index + 1] = index[left]
    adjacency = csr_array(
        (np.ones(2 * m), (rows, cols)), shape=(n, n), dtype=np.float64
    )
    square = adjacency @ adjacency
    triangles = np.asarray(adjacency.multiply(square).sum(axis=1)).ravel() / 2.0
    degree = np.asarray(adjacency.sum(axis=1)).ravel()
    triads = degree * (degree - 1) / 2.0
    transitivity = float(triangles.sum() / triads.sum()) if triads.sum() else 0.0
    local = np.divide(
        2.0 * triangles,
        degree * (degree - 1),
        out=np.zeros_like(triangles),
        where=degree > 1,
    )
    return transitivity, float(local.mean())


def _louvain(graph: nx.Graph, weight: str | None, seed: int):
    partition = nx.community.louvain_communities(graph, weight=weight, seed=seed)
    quality = nx.community.modularity(graph, partition, weight=weight)
    return partition, float(quality)


def _path_stats(graph: nx.Graph, nodes=None, sources: int | None = None) -> tuple[float, int, int]:
    """Exact unit-weight shortest paths, optionally from evenly spaced sources."""
    if nodes is None:
        nodes = max(nx.connected_components(graph), key=len)
    subgraph = graph.subgraph(nodes)
    n = subgraph.number_of_nodes()
    if n < 2:
        return 0.0, 0, n
    index = {node: i for i, node in enumerate(subgraph)}
    m = subgraph.number_of_edges()
    rows = np.empty(2 * m, dtype=np.int32)
    cols = np.empty(2 * m, dtype=np.int32)
    for edge_index, (left, right) in enumerate(subgraph.edges()):
        rows[2 * edge_index] = index[left]
        rows[2 * edge_index + 1] = index[right]
        cols[2 * edge_index] = index[right]
        cols[2 * edge_index + 1] = index[left]
    adjacency = csr_array(
        (np.ones(2 * m), (rows, cols)), shape=(n, n), dtype=np.int8
    )
    if sources is None or sources >= n:
        indices = np.arange(n)
    else:
        indices = np.unique(np.linspace(0, n - 1, num=sources).astype(int))
    distances = dijkstra(
        adjacency,
        directed=False,
        unweighted=True,
        indices=indices,
    )
    if not np.isfinite(distances).all():
        raise AssertionError("largest component is not connected")
    average = float(distances.sum(axis=1).mean() / (n - 1))
    return average, int(distances.max()), n


def _power_law_fit(degrees: np.ndarray, discrete: bool) -> dict | None:
    """Fit alpha and k_min by minimizing KS distance over candidate thresholds."""
    values = np.sort(np.asarray(degrees, dtype=np.float64))
    candidates = [
        k for k in np.unique(values) if k >= 2 and np.count_nonzero(values >= k) >= MIN_TAIL
    ]
    if not candidates:
        candidates = [
            k
            for k in np.unique(values)
            if k >= 2 and np.count_nonzero(values >= k) >= MIN_TAIL_FALLBACK
        ]
    if not candidates:
        return None

    best = None
    for k_min in candidates:
        tail = values[values >= k_min]
        n_tail = len(tail)
        mean_log = float(np.mean(np.log(tail)))
        if discrete:
            def objective(alpha):
                step = 1e-6
                norm = zeta(alpha, k_min)
                derivative = (
                    zeta(alpha + step, k_min) - zeta(alpha - step, k_min)
                ) / (2.0 * step)
                return float(derivative / norm + mean_log)

            try:
                alpha = float(brentq(objective, 1.0001, 20.0))
            except ValueError:
                alpha = 1.0 + n_tail / float(np.sum(np.log(tail / (k_min - 0.5))))
        else:
            alpha = 1.0 + n_tail / float(np.sum(np.log(tail / k_min)))

        observed, counts = np.unique(tail, return_counts=True)
        empirical = np.cumsum(counts) / n_tail
        if discrete:
            model = 1.0 - zeta(alpha, observed + 1.0) / zeta(alpha, k_min)
        else:
            model = 1.0 - (observed / k_min) ** (1.0 - alpha)
        ks = float(np.max(np.abs(empirical - model)))

        if best is None or ks < best["ks"]:
            best = {
                "k_min": float(k_min),
                "alpha": alpha,
                "ks": ks,
                "n_tail": n_tail,
            }
    return {
        "k_min": best["k_min"],
        "alpha": _r(best["alpha"]),
        "ks_distance": _r(best["ks"]),
        "n_tail": best["n_tail"],
    }


def structure_metrics(graph: nx.Graph) -> dict:
    """Topology, heavy-tail diagnostics, small-world, and assortativity."""
    n = graph.number_of_nodes()
    m = graph.number_of_edges()
    degrees = np.fromiter(
        (degree for _, degree in graph.degree()), dtype=np.int64, count=n
    )
    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    lcc_size = len(components[0])
    transitivity, avg_clustering = _clustering_metrics(graph)
    path_length, diameter, _ = _path_stats(graph, components[0])
    return {
        "n_nodes": n,
        "n_edges": m,
        "density": _r(nx.density(graph)),
        "degree": {
            "mean": _r(degrees.mean()),
            "median": _r(np.median(degrees)),
            "min": int(degrees.min()),
            "max": int(degrees.max()),
            "skewness": _r(skew(degrees)),
            "p90": _r(np.percentile(degrees, 90)),
            "p99": _r(np.percentile(degrees, 99)),
        },
        "isolates": int(np.count_nonzero(degrees == 0)),
        "n_components": len(components),
        "lcc_size": lcc_size,
        "lcc_fraction": _r(lcc_size / n),
        "transitivity": _r(transitivity),
        "avg_local_clustering": _r(avg_clustering),
        "lcc_avg_path_length": _r(path_length),
        "lcc_diameter": diameter,
        "degree_assortativity": _r(nx.degree_assortativity_coefficient(graph)),
        "year_assortativity": _r(
            nx.numeric_assortativity_coefficient(graph, "year")
        ),
        "power_law": {
            "discrete": _power_law_fit(degrees, discrete=True),
            "continuous": _power_law_fit(degrees, discrete=False),
        },
    }


def sensitivity_metrics(graph: nx.Graph) -> dict:
    """Compact metrics for the semantic k-NN sweep."""
    n = graph.number_of_nodes()
    m = graph.number_of_edges()
    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    _, avg_clustering = _clustering_metrics(graph)
    _, quality = _louvain(graph, "weight", RNG_SEED)
    return {
        "n_nodes": n,
        "n_edges": m,
        "avg_degree": _r(2 * m / n),
        "lcc_size": len(components[0]),
        "lcc_fraction": _r(len(components[0]) / n),
        "avg_local_clustering": _r(avg_clustering),
        "louvain_q": _r(quality),
    }


def community_analysis(graph: nx.Graph) -> tuple[dict, np.ndarray]:
    """Weighted Louvain seed stability, top communities, and unweighted Q seed42."""
    nodes = list(graph)
    index = {node: i for i, node in enumerate(nodes)}

    def labels_for(weight, seed):
        partition, quality = _louvain(graph, weight, seed)
        labels = np.empty(len(nodes), dtype=np.int32)
        for community_id, community in enumerate(partition):
            for node in community:
                labels[index[node]] = community_id
        return partition, labels, quality

    quality_values = []
    counts = []
    label_runs = []
    for seed in COMMUNITY_SEEDS:
        partition, labels, quality = labels_for("weight", seed)
        quality_values.append(quality)
        counts.append(len(partition))
        label_runs.append(labels)
    pairwise_nmi = [
        normalized_mutual_info_score(label_runs[i], label_runs[j])
        for i in range(len(label_runs))
        for j in range(i + 1, len(label_runs))
    ]
    partition_42, labels_42, quality_42 = labels_for("weight", 42)
    _, _, unweighted_q_42 = labels_for(None, 42)

    result = {
        "weighted": {
            "q_mean": _r(np.mean(quality_values)),
            "q_std": _r(np.std(quality_values, ddof=1)),
            "n_communities_mean": _r(np.mean(counts)),
            "n_communities_std": _r(np.std(counts, ddof=1)),
            "mean_pairwise_nmi": _r(np.mean(pairwise_nmi)),
            "q_values": [_r(value) for value in quality_values],
            "n_communities_values": counts,
            "q_seed42": _r(quality_42),
            "n_communities_seed42": len(partition_42),
        },
        "unweighted": {"q_seed42": _r(unweighted_q_42)},
    }

    ranked = sorted(
        partition_42,
        key=lambda community: (-len(community), min(community)),
    )
    top_communities = []
    for rank, community in enumerate(ranked[:8], start=1):
        keywords = Counter()
        for node in community:
            keywords.update(graph.nodes[node]["keywords"])
        top_keywords = sorted(
            keywords.items(), key=lambda item: (-item[1], item[0])
        )[:5]
        top_communities.append(
            {
                "community": rank,
                "size": len(community),
                "top_keywords": [
                    {"keyword": keyword, "papers": count}
                    for keyword, count in top_keywords
                ],
            }
        )
    result["top_communities"] = top_communities
    return result, labels_42


def centrality_scores(graph: nx.Graph, k: int = 400, seed: int = RNG_SEED) -> dict:
    """Degree, PageRank, and sampled betweenness with top-five paper lists."""
    nodes = list(graph)
    scores = {
        "degree": {node: float(graph.degree(node)) for node in nodes},
        "pagerank": nx.pagerank(graph, weight="weight"),
        "betweenness": nx.betweenness_centrality(
            graph, k=min(k, len(nodes)), seed=seed, normalized=True, weight=None
        ),
    }
    top = {}
    for metric, values in scores.items():
        ranked = sorted(values.items(), key=lambda item: (-item[1], item[0]))[:5]
        top[metric] = [
            {
                "paper_id": node,
                "title": graph.nodes[node]["title"],
                "year": graph.nodes[node]["year"],
                "score": _r(score),
            }
            for node, score in ranked
        ]
    return {"scores": scores, "top": top}


def _null_measure(graph: nx.Graph, with_assortativity: bool) -> dict:
    transitivity, avg_clustering = _clustering_metrics(graph)
    path_length, _, _ = _path_stats(graph, sources=NULL_PATH_SOURCES)
    _, quality = _louvain(graph, None, RNG_SEED)
    values = {
        "transitivity": transitivity,
        "avg_local_clustering": avg_clustering,
        "lcc_avg_path_length": path_length,
        "louvain_q": quality,
    }
    if with_assortativity:
        values["degree_assortativity"] = nx.degree_assortativity_coefficient(graph)
    return values


def null_run(graph: nx.Graph, model: str, seed: int) -> dict:
    """Generate one ER or degree-preserving null graph and measure it."""
    n = graph.number_of_nodes()
    m = graph.number_of_edges()
    if model == "er":
        null_graph = nx.gnm_random_graph(n, m, seed=seed)
        return _null_measure(null_graph, with_assortativity=False)
    if model == "configuration":
        null_graph = nx.Graph()
        null_graph.add_nodes_from(graph)
        null_graph.add_edges_from(graph.edges())
        nx.double_edge_swap(
            null_graph,
            nswap=CONFIG_SWAP_FACTOR * m,
            max_tries=40 * m,
            seed=seed,
        )
        return _null_measure(null_graph, with_assortativity=True)
    raise ValueError(f"unknown null model: {model}")


def summarize_null_models(results: dict, observed: dict, n_edges: int) -> dict:
    """Collect null run dictionaries and compute observed mean, sd, z, and small-world sigma."""
    summary = {}
    for model, model_results in results.items():
        summary[model] = {"runs": len(model_results), "metrics": {}}
        if model == "configuration":
            summary[model].update(
                {"nswap": CONFIG_SWAP_FACTOR * n_edges, "max_tries": 40 * n_edges}
            )
        for metric in model_results[0]:
            array = np.asarray(
                [result[metric] for result in model_results], dtype=np.float64
            )
            mean = float(array.mean())
            std = float(array.std(ddof=1))
            observed_value = float(observed[metric])
            z_score = (observed_value - mean) / std if std > 0 else None
            summary[model]["metrics"][metric] = {
                "observed": _r(observed_value),
                "mean": _r(mean),
                "std": _r(std),
                "z": _r(z_score),
            }
    er = summary.get("er", {}).get("metrics", {})
    if "avg_local_clustering" in er and "lcc_avg_path_length" in er:
        clustering = er["avg_local_clustering"]
        path = er["lcc_avg_path_length"]
        gamma = clustering["observed"] / clustering["mean"]
        lam = path["observed"] / path["mean"]
        summary["small_world"] = {
            "reference": "er",
            "gamma": _r(gamma),
            "lambda": _r(lam),
            "sigma": _r(gamma / lam),
        }
    return summary


def cross_layer(
    keyword_graph: nx.Graph,
    semantic_graph: nx.Graph,
    keyword_scores: dict,
    semantic_scores: dict,
    keyword_labels: np.ndarray,
    semantic_labels: np.ndarray,
) -> dict:
    """Compare edge sets, centralities, and communities across layers."""
    nodes = list(keyword_graph)
    if nodes != list(semantic_graph):
        raise AssertionError("layer node order differs")
    keyword_edges = {tuple(sorted(edge)) for edge in keyword_graph.edges()}
    semantic_edges = {tuple(sorted(edge)) for edge in semantic_graph.edges()}
    common = keyword_edges & semantic_edges
    union = keyword_edges | semantic_edges

    correlations = {}
    for metric in ("degree", "pagerank", "betweenness"):
        left = np.array([keyword_scores[metric][node] for node in nodes])
        right = np.array([semantic_scores[metric][node] for node in nodes])
        rho, p_value = spearmanr(left, right)
        correlations[metric] = {"rho": _r(rho), "p_value": _r(p_value)}

    return {
        "n_shared_nodes": len(nodes),
        "n_edges_keyword": len(keyword_edges),
        "n_edges_semantic": len(semantic_edges),
        "n_common_edges": len(common),
        "edge_jaccard": _r(len(common) / len(union)),
        "overlap_coefficient": _r(len(common) / min(len(keyword_edges), len(semantic_edges))),
        "spearman": correlations,
        "community_nmi": _r(normalized_mutual_info_score(keyword_labels, semantic_labels)),
        "community_ari": _r(adjusted_rand_score(keyword_labels, semantic_labels)),
    }


def _temporal_layer(graph: nx.Graph, nodes: list[str]) -> dict:
    subgraph = graph.subgraph(nodes).copy()
    n = subgraph.number_of_nodes()
    m = subgraph.number_of_edges()
    components = sorted(nx.connected_components(subgraph), key=len, reverse=True)
    result = {
        "n_nodes": n,
        "n_edges": m,
        "avg_degree": _r(2 * m / n) if n else 0.0,
        "lcc_fraction": _r(len(components[0]) / n) if n else 0.0,
    }
    if m:
        transitivity, avg_clustering = _clustering_metrics(subgraph)
        _, quality = _louvain(subgraph, "weight", RNG_SEED)
        result.update(
            {
                "transitivity": _r(transitivity),
                "avg_local_clustering": _r(avg_clustering),
                "louvain_q": _r(quality),
            }
        )
    else:
        result.update(
            {"transitivity": 0.0, "avg_local_clustering": 0.0, "louvain_q": 0.0}
        )
    return result


def temporal_analysis(
    papers: list[dict],
    keyword_graph: nx.Graph,
    semantic_graph: nx.Graph,
) -> dict:
    """Yearly induced subgraphs and early-versus-late keyword shares."""
    years = sorted({paper["year"] for paper in papers})
    yearly = {}
    for year in years:
        nodes = [paper["paper_id"] for paper in papers if paper["year"] == year]
        yearly[str(year)] = {
            "keyword": _temporal_layer(keyword_graph, nodes),
            "semantic": _temporal_layer(semantic_graph, nodes),
        }

    early_years = {2020, 2021, 2022}
    late_years = {2024, 2025, 2026}
    early = [paper for paper in papers if paper["year"] in early_years]
    late = [paper for paper in papers if paper["year"] in late_years]
    early_counts = Counter(
        keyword for paper in early for keyword in paper["keywords"]
    )
    late_counts = Counter(keyword for paper in late for keyword in paper["keywords"])

    shifts = []
    for keyword in set(early_counts) | set(late_counts):
        if max(early_counts[keyword], late_counts[keyword]) < 5:
            continue
        early_share = early_counts[keyword] / len(early)
        late_share = late_counts[keyword] / len(late)
        shifts.append(
            {
                "keyword": keyword,
                "early_count": early_counts[keyword],
                "late_count": late_counts[keyword],
                "early_share": _r(early_share),
                "late_share": _r(late_share),
                "delta": _r(late_share - early_share),
            }
        )

    return {
        "years": yearly,
        "keyword_shift": {
            "early_years": sorted(early_years),
            "late_years": sorted(late_years),
            "early_papers": len(early),
            "late_papers": len(late),
            "min_count": 5,
            "emerging": sorted(
                shifts, key=lambda item: (-item["delta"], item["keyword"])
            )[:10],
            "declining": sorted(
                shifts, key=lambda item: (item["delta"], item["keyword"])
            )[:10],
        },
    }
