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


def build_keyword_graph(papers: list[dict]) -> nx.Graph:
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

    graph = nx.Graph(layer="keyword")
    _add_nodes(graph, papers)
    for (left, right), n_shared in sorted(shared.items()):
        union = len(keyword_sets[left] | keyword_sets[right])
        graph.add_edge(
            papers[left]["paper_id"],
            papers[right]["paper_id"],
            weight=n_shared / union,
            shared_kw=n_shared,
        )
    _validate(graph)
    return graph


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
