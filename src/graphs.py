"""Build the keyword-cooccurrence and EmbeddingGemma 2 semantic paper graphs."""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import networkx as nx
import numpy as np

EMBEDDING_MODEL = "google/embeddinggemma-2"
EMBEDDING_DIM = 768
EMBEDDING_PATH = Path(__file__).resolve().parents[1] / "results" / "embeddinggemma2.npy"


def _add_nodes(graph: nx.Graph, papers: list[dict]) -> None:
    for paper in papers:
        graph.add_node(
            paper["paper_id"],
            title=paper["title"],
            year=paper["year"],
            keywords=paper["keywords"],
        )


def _validate(graph: nx.Graph) -> None:
    assert not graph.is_multigraph()
    assert nx.number_of_selfloops(graph) == 0
    weights = [data["weight"] for _, _, data in graph.edges(data=True)]
    assert weights and all(0.0 < weight <= 1.0 for weight in weights)


def build_keyword_graph(
    papers: list[dict],
    min_shared: int = 1,
    min_jaccard: float = 0.0,
) -> nx.Graph:
    """Edge weight is the Jaccard similarity of two papers' keyword sets."""
    inverted: dict[str, list[int]] = defaultdict(list)
    keyword_sets = [set(paper["keywords"]) for paper in papers]
    for index, keywords in enumerate(keyword_sets):
        for keyword in keywords:
            inverted[keyword].append(index)

    shared: Counter[tuple[int, int]] = Counter()
    for members in inverted.values():
        for left, right in combinations(members, 2):
            shared[(left, right) if left < right else (right, left)] += 1

    graph = nx.Graph(layer="keyword", min_shared=min_shared, min_jaccard=min_jaccard)
    _add_nodes(graph, papers)
    for (left, right), n_shared in sorted(shared.items()):
        if n_shared < min_shared:
            continue
        union = len(keyword_sets[left] | keyword_sets[right])
        weight = n_shared / union
        if weight < min_jaccard:
            continue
        graph.add_edge(
            papers[left]["paper_id"],
            papers[right]["paper_id"],
            weight=weight,
            shared_kw=n_shared,
        )
    if graph.number_of_edges() > 0:
        _validate(graph)
    return graph


def bipartite_keyword_stats(papers: list[dict]) -> dict:
    """Two-mode paper-keyword bipartite graph diagnostics before projection (CM07)."""
    kw_deg: Counter[str] = Counter()
    paper_degs = []
    for paper in papers:
        kws = set(paper["keywords"])
        paper_degs.append(len(kws))
        kw_deg.update(kws)
    n_papers = len(papers)
    n_keywords = len(kw_deg)
    n_bipartite_edges = sum(paper_degs)
    kw_deg_arr = np.fromiter(kw_deg.values(), dtype=np.int64, count=n_keywords)
    paper_deg_arr = np.asarray(paper_degs, dtype=np.int64)
    # Sum of k*(k-1)/2 across keywords gives upper bound on projected pairs (before dedup)
    projected_pair_sum = int(np.sum(kw_deg_arr * (kw_deg_arr - 1) // 2))
    return {
        "n_papers": n_papers,
        "n_keywords": n_keywords,
        "n_bipartite_edges": n_bipartite_edges,
        "bipartite_density": round(n_bipartite_edges / (n_papers * n_keywords), 6),
        "paper_degree_mean": round(float(paper_deg_arr.mean()), 4),
        "paper_degree_median": float(np.median(paper_deg_arr)),
        "paper_degree_max": int(paper_deg_arr.max()),
        "keyword_degree_mean": round(float(kw_deg_arr.mean()), 4),
        "keyword_degree_median": float(np.median(kw_deg_arr)),
        "keyword_degree_p99": round(float(np.percentile(kw_deg_arr, 99)), 2),
        "keyword_degree_max": int(kw_deg_arr.max()),
        "single_paper_keywords": int(np.count_nonzero(kw_deg_arr == 1)),
        "projected_clique_edge_sum": projected_pair_sum,
    }


def edge_weight_and_strength_stats(graph: nx.Graph) -> dict:
    """Edge-weight distribution and CM02 weighted node strength s(u) vs. degree k."""
    from scipy.stats import spearmanr

    weights = np.fromiter(
        (data["weight"] for _, _, data in graph.edges(data=True)),
        dtype=np.float64,
        count=graph.number_of_edges(),
    )
    nodes = list(graph)
    degrees = np.fromiter((graph.degree(u) for u in nodes), dtype=np.float64, count=len(nodes))
    strengths = np.fromiter(
        (graph.degree(u, weight="weight") for u in nodes),
        dtype=np.float64,
        count=len(nodes),
    )
    rho, pval = spearmanr(degrees, strengths)
    mean_edge_w_per_node = np.divide(
        strengths, degrees, out=np.zeros_like(strengths), where=degrees > 0
    )
    rho_deg_meanw, _ = spearmanr(degrees[degrees > 0], mean_edge_w_per_node[degrees > 0])
    return {
        "edge_weight": {
            "min": round(float(weights.min()), 6),
            "p25": round(float(np.percentile(weights, 25)), 6),
            "median": round(float(np.median(weights)), 6),
            "mean": round(float(weights.mean()), 6),
            "p75": round(float(np.percentile(weights, 75)), 6),
            "p90": round(float(np.percentile(weights, 90)), 6),
            "max": round(float(weights.max()), 6),
        },
        "node_strength": {
            "min": round(float(strengths.min()), 4),
            "median": round(float(np.median(strengths)), 4),
            "mean": round(float(strengths.mean()), 4),
            "p90": round(float(np.percentile(strengths, 90)), 4),
            "max": round(float(strengths.max()), 4),
        },
        "spearman_degree_strength": {
            "rho": round(float(rho), 6),
            "p_value": round(float(pval), 6),
        },
        "spearman_degree_mean_weight": round(float(rho_deg_meanw), 6),
    }


def load_embeddings(papers: list[dict]) -> np.ndarray:
    """Load the cached document embeddings in corpus order and L2-normalize them."""
    embeddings = np.load(EMBEDDING_PATH).astype(np.float64)
    expected = (len(papers), EMBEDDING_DIM)
    if embeddings.shape != expected:
        raise ValueError(
            f"{EMBEDDING_PATH.name} has shape {embeddings.shape}, expected {expected}"
        )
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    if np.any(norms <= 0.0):
        raise ValueError("embedding matrix contains a zero vector")
    return embeddings / norms


def embedding_similarity(papers: list[dict]) -> np.ndarray:
    """Cosine similarity ``X @ X.T`` for the L2-normalized embeddings."""
    embeddings = load_embeddings(papers)
    similarity = embeddings @ embeddings.T
    np.fill_diagonal(similarity, 0.0)
    return np.clip(similarity, -1.0, 1.0)


def build_semantic_graph(papers: list[dict], k: int = 10, similarity=None) -> nx.Graph:
    """Symmetric cosine k-NN graph on the cached EmbeddingGemma 2 embeddings."""
    if similarity is None:
        similarity = embedding_similarity(papers)
    if k < 1 or k >= len(papers):
        raise ValueError(f"k must be in [1, {len(papers) - 1}], got {k}")

    n = len(papers)
    neighbors: list[set[int]] = [set() for _ in range(n)]
    for i in range(n):
        row = similarity[i]
        order = np.argsort(-row, kind="stable")
        selected = 0
        for j in order:
            if j == i or row[j] <= 0.0:
                continue
            neighbors[i].add(int(j))
            selected += 1
            if selected == k:
                break

    pairs = set()
    for i, adjacent in enumerate(neighbors):
        for j in adjacent:
            pairs.add((i, j) if i < j else (j, i))

    graph = nx.Graph(layer="semantic", k=k)
    _add_nodes(graph, papers)
    for left, right in sorted(pairs):
        graph.add_edge(
            papers[left]["paper_id"],
            papers[right]["paper_id"],
            weight=float(min(similarity[left, right], 1.0)),
        )
    _validate(graph)
    return graph


def build_mutual_knn_graph(papers: list[dict], k: int = 10, similarity=None) -> nx.Graph:
    """Mutual cosine k-NN graph: edge iff v in top-k(u) AND u in top-k(v)."""
    if similarity is None:
        similarity = embedding_similarity(papers)
    n = len(papers)
    neighbors: list[set[int]] = [set() for _ in range(n)]
    for i in range(n):
        row = similarity[i]
        order = np.argsort(-row, kind="stable")
        selected = 0
        for j in order:
            if j == i or row[j] <= 0.0:
                continue
            neighbors[i].add(int(j))
            selected += 1
            if selected == k:
                break

    graph = nx.Graph(layer="semantic_mutual_knn", k=k)
    _add_nodes(graph, papers)
    for i in range(n):
        for j in neighbors[i]:
            if i < j and i in neighbors[j]:
                graph.add_edge(
                    papers[i]["paper_id"],
                    papers[j]["paper_id"],
                    weight=float(min(similarity[i, j], 1.0)),
                )
    if graph.number_of_edges() > 0:
        _validate(graph)
    return graph


def build_threshold_graph(
    papers: list[dict], threshold: float, similarity=None
) -> nx.Graph:
    """Static cosine similarity cutoff graph: edge iff cos(u, v) >= threshold."""
    if similarity is None:
        similarity = embedding_similarity(papers)
    rows, cols = np.where(np.triu(similarity >= threshold, k=1))
    graph = nx.Graph(layer="semantic_threshold", threshold=threshold)
    _add_nodes(graph, papers)
    for left, right in zip(rows.tolist(), cols.tolist()):
        graph.add_edge(
            papers[left]["paper_id"],
            papers[right]["paper_id"],
            weight=float(min(similarity[left, right], 1.0)),
        )
    if graph.number_of_edges() > 0:
        _validate(graph)
    return graph


def build_clr_graph(
    papers: list[dict], z_threshold: float = 3.0, similarity=None
) -> nx.Graph:
    """Dynamic per-node z-score (CLR: Context Likelihood of Relatedness) graph.

    For each paper u, z_{u->v} = max(0, (s_{uv} - mu_u) / sigma_u) over v != u.
    Symmetrized CLR score = sqrt((z_{u->v}^2 + z_{v->u}^2) / 2); edge iff >= z_threshold.
    """
    if similarity is None:
        similarity = embedding_similarity(papers)
    n = len(papers)
    # Exclude self-similarity (diagonal is 0) when computing per-row mean/std
    sum_row = similarity.sum(axis=1)
    mean_row = sum_row / (n - 1)
    diff = similarity - mean_row[:, None]
    np.fill_diagonal(diff, 0.0)
    var_row = (diff ** 2).sum(axis=1) / (n - 1)
    std_row = np.sqrt(np.maximum(var_row, 1e-12))
    z_mat = np.maximum(0.0, diff / std_row[:, None])
    np.fill_diagonal(z_mat, 0.0)
    clr = np.sqrt(0.5 * (z_mat ** 2 + z_mat.T ** 2))
    rows, cols = np.where(np.triu((clr >= z_threshold) & (similarity > 0.0), k=1))
    graph = nx.Graph(layer="semantic_clr", z_threshold=z_threshold)
    _add_nodes(graph, papers)
    for left, right in zip(rows.tolist(), cols.tolist()):
        graph.add_edge(
            papers[left]["paper_id"],
            papers[right]["paper_id"],
            weight=float(min(similarity[left, right], 1.0)),
            clr_z=float(clr[left, right]),
        )
    if graph.number_of_edges() > 0:
        _validate(graph)
    return graph
