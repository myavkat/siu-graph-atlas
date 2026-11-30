"""Export a compact 2D atlas for the interactive keyword and semantic paper graphs.

The script rebuilds the two layers with the project pipeline (``corpus.py`` and
``graphs.py``), detects weighted Louvain communities, and computes one 2D
layout per layer:

1. The eight largest communities of each layer are pinned to fixed anchor
   centers on a circle around the canvas centre. Matching keyword and semantic
   tracks use the same anchor, so a cluster stays in place when the deck morphs
   between layers.
2. Inside each anchor disk, a normalized-Laplacian spectral layout (SVD spread)
   plus a short Fruchterman-Reingold refinement and Gaussian jitter place the
   papers.
3. Smaller communities that fall outside the top eight sit on an outer ring of
   low-radius disks.

Each layer keeps a 3,500-edge backbone: every non-isolated node contributes its
strongest edge, a union-find pass reconnects the fragments, then the strongest
remaining edges fill the budget.

Outputs ``results/viz_data.json`` and, when a deck is present, injects the same
payload into the deck's ``<script id="viz-data">`` block so the HTML file opens
from ``file://`` without a server.

Run with ``.venv-embeddings/bin/python src/export_viz_data.py``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parent))

from corpus import load_corpus  # noqa: E402
from graphs import build_keyword_graph, build_semantic_graph, embedding_similarity  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DECK = ROOT / "presentation" / "index.html"

SEED = 42
N_MAIN = 8
TITLE_LIMIT = 70
N_BACKBONE = 3500
SHIFT_LIMIT = 10
LAYOUT_ASPECT = 1.68  # width / height of the canvas the layout is drawn into
ANCHOR_CENTER = 0.5
ANCHOR_RADIUS = 0.34
CLUSTER_RADIUS_MAX = 0.105
SATELLITE_RADIUS = 0.468
SATELLITE_MAX = 0.018

YEARS = list(range(2020, 2027))
KEY_TERMS = [
    "large language models",
    "convolutional neural networks",
    "vision transformer",
    "5g",
    "6g",
    "xgboost",
    "transfer learning",
    "class imbalance",
    "bit error rate",
]

COMMUNITY_NAMES = {
    "keyword": [
        "Classical ML and Tabular",
        "Deep Vision and Augmentation",
        "Turkish NLP and LLMs",
        "Edge IoT and Anomaly Detection",
        "Wireless and Optical Comms",
        "Reinforcement Learning",
        "Antennas and 5G Radio",
        "Object Detection and UAV",
    ],
    "semantic": [
        "Object Detection and CNN",
        "Radar, EW and SDR",
        "Turkish NLP and LLMs",
        "Deep Vision and Segmentation",
        "Classical ML and Forecasting",
        "Wireless and Optical Comms",
        "5G, WSN and IoT",
        "Reinforcement Learning and Robotics",
    ],
}

# Anchor slots, clockwise from the top: classical ML, vision, NLP, anomaly/IoT,
# wireless, RL, RF/radar, and UAV/object detection. The two mapping arrays pair
# each layer's size-ordered community id with the same topic slot.
ANCHOR_OF = {
    "keyword": [0, 1, 2, 3, 4, 5, 6, 7],
    "semantic": [7, 6, 2, 1, 0, 4, 3, 5],
}


DASHES = re.compile(r"[\u2013\u2014]")


def clean(text: str) -> str:
    """Fold en and em dashes to hyphens so no slide text carries them."""
    return DASHES.sub("-", text)


def short_title(title: str, limit: int = TITLE_LIMIT) -> str:
    text = clean(re.sub(r"\s+", " ", title).strip())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    if space > limit - 18:
        cut = cut[:space]
    return cut.rstrip(" ,;:.-") + "..."


def community_labels(graph, order: dict[str, int]) -> tuple[np.ndarray, np.ndarray]:
    """Return Louvain labels ordered by size and the 0..7 / 8 display mapping."""
    partition = nx.community.louvain_communities(graph, weight="weight", seed=SEED)
    ordered = sorted(partition, key=lambda members: (-len(members), min(members)))
    full = np.full(len(order), -1, dtype=np.int16)
    for community_id, members in enumerate(ordered):
        for node in members:
            full[order[node]] = community_id
    display = np.full(len(order), N_MAIN, dtype=np.int16)
    for community_id in range(min(N_MAIN, len(ordered))):
        display[full == community_id] = community_id
    return full, display


def spectral_unit_disk(adjacency: sp.csr_matrix, rng: np.random.Generator) -> np.ndarray:
    """2D normalized-Laplacian eigenmap of one community, packed in a unit disk."""
    m = adjacency.shape[0]
    if m == 0:
        return np.zeros((0, 2))
    if m <= 2:
        return rng.normal(0.0, 0.25, size=(m, 2))

    degree = np.asarray(adjacency.sum(axis=1)).ravel()
    isolated = degree <= 0
    coords = rng.normal(0.0, 0.18, size=(m, 2))
    if (~isolated).sum() >= 3:
        block = adjacency[~isolated][:, ~isolated]
        strength = np.maximum(np.asarray(block.sum(axis=1)).ravel(), 1e-12)
        inv_root = sp.diags(1.0 / np.sqrt(strength))
        laplacian = sp.eye(block.shape[0]) - inv_root @ block @ inv_root
        dense = np.asarray(laplacian.todense(), dtype=np.float64)
        eigenvalues, eigenvectors = np.linalg.eigh(dense)
        usable = (~isolated).sum()
        coords[~isolated, 0] = eigenvectors[:, 1]
        coords[~isolated, 1] = eigenvectors[:, 2] if usable > 2 else 0.0

    coords *= 1.0 / scale_to_unit(coords)
    radius = np.linalg.norm(coords, axis=1)
    inward = np.where(radius > 1e-9, radius**0.78, 0.0)
    coords *= (inward / np.maximum(radius, 1e-9))[:, None]
    # Equal-area radial spacing keeps each cluster disk full and round instead
    # of leaving long spectral filaments between lobes.
    order = np.argsort(radius, kind="stable")
    rank = np.empty(m, dtype=np.float64)
    rank[order] = (np.arange(m) + 0.5) / m
    angle = np.arctan2(coords[:, 1], coords[:, 0])
    fill = np.sqrt(rank)
    coords = np.stack([fill * np.cos(angle), fill * np.sin(angle)], axis=1)
    coords += rng.normal(0.0, 0.012, size=(m, 2))
    return coords


def scale_to_unit(coords: np.ndarray) -> float:
    radius = np.linalg.norm(coords, axis=1)
    positive = radius[radius > 0]
    scale = float(np.percentile(positive, 96)) if positive.size else 1.0
    return scale if scale > 1e-9 else 1.0


def force_refine(
    coords: np.ndarray,
    edges: np.ndarray,
    weights: np.ndarray,
    iterations: int,
    rng: np.random.Generator,
) -> np.ndarray:
    """Bounded Fruchterman-Reingold pass on a unit disk."""
    m = coords.shape[0]
    if m < 3 or edges.shape[0] == 0:
        return coords
    positions = coords.copy()
    positions *= 0.55 / max(np.linalg.norm(positions, axis=1).max(), 1e-9)
    k = 0.75 / np.sqrt(m)
    temperature = 0.13
    left, right = edges[:, 0], edges[:, 1]
    weight = np.sqrt(np.clip(weights, 1e-6, 1.0))
    for _ in range(iterations):
        delta = positions[:, None, :] - positions[None, :, :]
        distance = np.sqrt((delta * delta).sum(axis=2)) + 1e-6
        repulsion = (k * k / distance)[:, :, None] * delta / distance[:, :, None]
        displacement = repulsion.sum(axis=1)
        gap = positions[left] - positions[right]
        length = np.sqrt((gap * gap).sum(axis=1)) + 1e-9
        attraction = ((length * length / k) * weight)[:, None] * gap / length[:, None]
        np.add.at(displacement, left, -attraction)
        np.add.at(displacement, right, attraction)
        displacement -= positions * 0.055
        norm = np.linalg.norm(displacement, axis=1)
        cap = np.minimum(norm, temperature)
        positions += displacement * (cap / np.maximum(norm, 1e-9))[:, None]
        radius = np.linalg.norm(positions, axis=1)
        rim = np.percentile(radius, 96)
        if rim > 0.92:
            positions *= 0.92 / rim
        temperature *= 0.965
    return positions


def anchor_centers() -> np.ndarray:
    """Eight fixed centers on a circle around the canvas centre."""
    angles = -0.5 * np.pi + 2.0 * np.pi * np.arange(N_MAIN) / N_MAIN
    return np.stack(
        [
            ANCHOR_CENTER + ANCHOR_RADIUS * np.cos(angles),
            ANCHOR_CENTER + ANCHOR_RADIUS * np.sin(angles),
        ],
        axis=1,
    )


def community_local(
    adjacency: sp.csr_matrix, rng: np.random.Generator, iterations: int
) -> np.ndarray:
    """Zero-mean spectral layout of one community, fitted to a unit disk."""
    local = spectral_unit_disk(adjacency, rng)
    if adjacency.shape[0] >= 3 and adjacency.nnz:
        edge_index = np.column_stack(sp.triu(adjacency, k=1).nonzero()).astype(np.int64)
        weights = np.asarray(adjacency[edge_index[:, 0], edge_index[:, 1]]).ravel()
        local = force_refine(local, edge_index, weights, iterations, rng)
    local = local - local.mean(axis=0) if local.size else local
    extent = float(np.linalg.norm(local, axis=1).max()) if local.size else 0.0
    if extent > 0.98:
        local *= 0.98 / extent
    return local


def anchored_layout(
    adjacency: sp.csr_matrix,
    full: np.ndarray,
    display: np.ndarray,
    layer: str,
    rng: np.random.Generator,
) -> np.ndarray:
    """Pin the top communities to shared anchors and pack satellites outside."""
    n = adjacency.shape[0]
    coords = np.zeros((n, 2))
    centers = anchor_centers()
    slots = ANCHOR_OF[layer]
    sizes = {c: int((display == c).sum()) for c in range(N_MAIN)}
    max_size = max(sizes.values(), default=1)

    for community in range(N_MAIN):
        members = np.flatnonzero(display == community)
        if members.size == 0:
            continue
        local = community_local(
            adjacency[members][:, members],
            rng,
            iterations=70 if members.size > 60 else 24,
        )
        radius = CLUSTER_RADIUS_MAX * np.sqrt(members.size / max_size)
        coords[members] = centers[slots[community]] + local * radius

    satellites = [int(c) for c in np.unique(full) if c >= N_MAIN]
    satellites.sort(key=lambda c: (-int((full == c).sum()), c))
    count = max(len(satellites), 1)
    for index, community in enumerate(satellites):
        members = np.flatnonzero(full == community)
        angle = -0.5 * np.pi + 2.0 * np.pi * index / count
        center = np.array(
            [
                ANCHOR_CENTER + SATELLITE_RADIUS * np.cos(angle),
                ANCHOR_CENTER + SATELLITE_RADIUS * np.sin(angle),
            ]
        )
        local = community_local(
            adjacency[members][:, members], rng, iterations=24 if members.size > 2 else 0
        )
        radius = min(SATELLITE_MAX, 0.0045 * np.sqrt(members.size))
        coords[members] = center + local * radius

    return np.clip(coords, 0.0, 1.0)


def _connect_components(
    picked: set[tuple[int, int]],
    candidates: list[tuple[float, int, int]],
    n_nodes: int,
) -> None:
    """Add the strongest remaining edges that merge backbone components."""
    parent = list(range(n_nodes))
    rank = [0] * n_nodes

    def find(node: int) -> int:
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left == root_right:
            return
        if rank[root_left] < rank[root_right]:
            root_left, root_right = root_right, root_left
        parent[root_right] = root_left
        if rank[root_left] == rank[root_right]:
            rank[root_left] += 1

    for left, right in picked:
        union(left, right)
    for _, left, right in candidates:
        if find(left) != find(right):
            picked.add((left, right))
            union(left, right)


def backbone_edges(
    graph: nx.Graph,
    order: dict[str, int],
    n_nodes: int,
    n_edges: int = N_BACKBONE,
) -> list[list[int]]:
    """Strongest-edge backbone plus the strongest remaining edges."""
    candidates: list[tuple[float, int, int]] = []
    for u, v, data in graph.edges(data=True):
        left, right = order[u], order[v]
        if left > right:
            left, right = right, left
        candidates.append((-float(data["weight"]), left, right))
    candidates.sort()

    picked: set[tuple[int, int]] = set()
    strongest: dict[int, tuple[int, int]] = {}
    for _, left, right in candidates:
        strongest.setdefault(left, (left, right))
        strongest.setdefault(right, (left, right))
    picked.update(strongest.values())
    covered = {node for edge in picked for node in edge}
    non_isolated = {order[node] for node, degree in graph.degree() if degree > 0}
    if covered != non_isolated:
        raise AssertionError("backbone first pass missed a non-isolated node")

    _connect_components(picked, candidates, n_nodes)
    for _, left, right in candidates:
        if len(picked) >= n_edges:
            break
        picked.add((left, right))
    if len(picked) != n_edges:
        raise AssertionError(f"expected {n_edges} backbone edges, got {len(picked)}")
    return sorted([left, right] for left, right in picked)


def keyword_highlights(papers: list[dict], frequency: Counter[str], limit: int = 3) -> list[list[str]]:
    """Per paper, the rarest (most specific) keywords, shortest form included."""
    result = []
    for paper in papers:
        keywords = sorted(
            paper["keywords"], key=lambda word: (frequency[word], len(word), word)
        )
        picked: list[str] = []
        for word in keywords:
            word = clean(word)
            if len(word) > 44:
                word = word[:41].rstrip() + "..."
            picked.append(word)
            if len(picked) == limit:
                break
        result.append(picked)
    return result


def keyword_index(papers: list[dict], min_papers: int = 4) -> dict[str, list[int]]:
    index: dict[str, list[int]] = {}
    for position, paper in enumerate(papers):
        for word in paper["keywords"]:
            if 3 <= len(word) <= 40:
                index.setdefault(word, []).append(position)
    filtered = {word: rows for word, rows in index.items() if len(rows) >= min_papers}
    return dict(sorted(filtered.items(), key=lambda item: (-len(item[1]), item[0])))


def keyword_yearly_shares(papers: list[dict], terms: list[str] = KEY_TERMS) -> dict[str, list[float]]:
    """Share of each year's papers that carry each term, in percent (2020..2026)."""
    totals = {year: 0 for year in YEARS}
    counts = {term: {year: 0 for year in YEARS} for term in terms}
    for paper in papers:
        year = paper["year"]
        if year not in totals:
            continue
        totals[year] += 1
        keywords = set(paper["keywords"])
        for term in terms:
            if term in keywords:
                counts[term][year] += 1
    return {
        term: [
            round(100.0 * counts[term][year] / totals[year], 2) if totals[year] else 0.0
            for year in YEARS
        ]
        for term in terms
    }


def community_payload(
    layer: str,
    full: np.ndarray,
    display: np.ndarray,
    papers: list[dict],
    frequency: Counter[str],
    years: np.ndarray,
) -> list[dict]:
    payload = []
    for community_id in range(N_MAIN):
        members = np.flatnonzero(display == community_id)
        if members.size == 0:
            continue
        counter: Counter[str] = Counter()
        for position in members:
            counter.update(papers[position]["keywords"])
        top = [
            {"keyword": word, "papers": count}
            for word, count in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:6]
        ]
        examples = sorted(
            (papers[position]["title"] for position in members),
            key=lambda text: (-len(text), text),
        )[:2]
        payload.append(
            {
                "id": community_id,
                "name": COMMUNITY_NAMES[layer][community_id],
                "size": int(members.size),
                "kw": [{"keyword": clean(k["keyword"]), "papers": k["papers"]} for k in top],
                "year": round(float(years[members].mean()), 1),
                "ex": [short_title(text, 60) for text in examples],
            }
        )
    return payload


def cross_flow(ck: np.ndarray, cs: np.ndarray) -> list[list[int]]:
    matrix = [[0] * (N_MAIN + 1) for _ in range(N_MAIN + 1)]
    for left, right in zip(ck.tolist(), cs.tolist()):
        matrix[left][right] += 1
    return matrix


def read_json(name: str) -> dict:
    path = RESULTS / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def build_meta(
    papers: list[dict],
    summary: dict,
    communities: dict[str, list[dict]],
    sizes: dict[str, list[int]],
    flow: list[list[int]],
) -> dict:
    temporal = read_json("temporal.json")
    sensitivity = read_json("sensitivity_knn.json")
    metrics = read_json("network_metrics.json")
    cross = read_json("cross_layer.json")

    nulls = {}
    for layer in ("keyword", "semantic"):
        model = (
            metrics.get("layers", {}).get(layer, {}).get("null_models", {}).get("configuration", {})
        )
        entries = model.get("metrics", {})
        nulls[layer] = {
            key: {
                "obs": round(entries[key]["observed"], 3),
                "mean": round(entries[key]["mean"], 3),
                "z": round(entries[key]["z"], 1),
            }
            for key in ("avg_local_clustering", "louvain_q", "lcc_avg_path_length")
            if key in entries
        }

    shift = temporal.get("keyword_shift", {})
    yearly = {}
    for year, layers in sorted(temporal.get("years", {}).items()):
        yearly[year] = {
            layer: {
                "lcc": round(layers[layer]["lcc_fraction"], 3),
                "q": round(layers[layer]["louvain_q"], 3),
                "m": layers[layer]["n_edges"],
            }
            for layer in ("keyword", "semantic")
        }

    return {
        "n": len(papers),
        "generated": time.strftime("%Y-%m-%d"),
        "layout_aspect": LAYOUT_ASPECT,
        "year_counts": {str(year): count for year, count in sorted(Counter(p["year"] for p in papers).items())},
        "hygiene": {
            "raw": summary["raw_records"],
            "dropped": summary["n_duplicates_dropped"],
            "empty_abstracts": summary["empty_abstracts"],
            "vocabulary": summary["keyword_vocabulary"],
            "mean_keywords": summary["mean_keywords_per_paper"],
        },
        "clusters": {"keyword": communities["keyword"], "semantic": communities["semantic"]},
        "kwidx": keyword_index(papers),
        "sizes": sizes,
        "flow": flow,
        "knn": sensitivity.get("rows", []),
        "cross": {
            "jaccard": round(cross.get("edge_jaccard", 0.0), 4),
            "overlap": round(cross.get("overlap_coefficient", 0.0), 4),
            "nmi": round(cross.get("community_nmi", 0.0), 4),
            "ari": round(cross.get("community_ari", 0.0), 4),
            "shared": cross.get("n_common_edges", 0),
            "rho_degree": round(cross.get("spearman", {}).get("degree", {}).get("rho", 0.0), 3),
            "rho_pagerank": round(cross.get("spearman", {}).get("pagerank", {}).get("rho", 0.0), 3),
            "rho_betweenness": round(cross.get("spearman", {}).get("betweenness", {}).get("rho", 0.0), 3),
        },
        "nulls": nulls,
        "shift": {
            "emerging": [
                {
                    "keyword": row["keyword"],
                    "delta": round(row["delta"] * 100, 2),
                    "late": row["late_count"],
                }
                for row in shift.get("emerging", [])[:SHIFT_LIMIT]
            ],
            "declining": [
                {
                    "keyword": row["keyword"],
                    "delta": round(row["delta"] * 100, 2),
                    "early": row["early_count"],
                }
                for row in shift.get("declining", [])[:SHIFT_LIMIT]
            ],
            "early_papers": shift.get("early_papers", 0),
            "late_papers": shift.get("late_papers", 0),
        },
        "yearly": yearly,
        "kw_yearly": keyword_yearly_shares(papers),
    }


def embed(html_path: Path, payload: str) -> bool:
    if not html_path.exists():
        return False
    text = html_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r'(<script id="viz-data" type="application/json">)(.*?)(</script>)', re.DOTALL
    )
    if not pattern.search(text):
        return False
    safe = payload.replace("<", "\\u003c")
    html_path.write_text(pattern.sub(lambda m: m.group(1) + safe + m.group(3), text), encoding="utf-8")
    return True


def render_preview(nodes: list[dict], edges: dict[str, list], name: str, output: Path) -> None:
    """Debug PNG so the layout can be reviewed without a browser."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return
    palette = [
        (249, 115, 22),
        (250, 204, 21),
        (163, 230, 53),
        (52, 211, 153),
        (34, 211, 238),
        (96, 165, 250),
        (167, 139, 250),
        (244, 114, 182),
        (100, 116, 139),
    ]
    width, height = 1400, 824
    image = Image.new("RGB", (width, height), (15, 23, 42))
    draw = ImageDraw.Draw(image, "RGBA")
    xkey, ykey = ("xk", "yk") if name == "keyword" else ("xs", "ys")
    points = [(node[xkey] * width, node[ykey] * height) for node in nodes]
    for left, right in edges[name]:
        draw.line([points[left], points[right]], fill=(148, 163, 184, 40), width=1)
    for node, (x, y) in zip(nodes, points):
        color = palette[8] if node["ck" if name == "keyword" else "cs"] >= 8 else palette[
            node["ck" if name == "keyword" else "cs"]
        ]
        radius = 2.0 + min(2.2, node["dk" if name == "keyword" else "ds"] ** 0.5 / 8)
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], fill=color + (235,))
    image.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", type=Path, default=None, help="write debug PNGs here")
    parser.add_argument("--no-embed", action="store_true", help="skip deck injection")
    parser.add_argument(
        "--kw-yearly-only",
        action="store_true",
        help="refresh meta.kw_yearly in the existing viz_data.json without rebuilding the graphs",
    )
    args = parser.parse_args()

    if args.kw_yearly_only:
        target = RESULTS / "viz_data.json"
        payload = json.loads(target.read_text(encoding="utf-8"))
        papers, _ = load_corpus()
        payload["meta"]["kw_yearly"] = keyword_yearly_shares(papers)
        target.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        print(f"updated meta.kw_yearly for {len(KEY_TERMS)} terms in {target}")
        return

    started = time.time()
    papers, summary = load_corpus()
    order = {paper["paper_id"]: index for index, paper in enumerate(papers)}
    years = np.array([paper["year"] for paper in papers])

    keyword_graph = build_keyword_graph(papers)
    similarity = embedding_similarity(papers)
    semantic_graph = build_semantic_graph(papers, 10, similarity)

    keyword_adjacency = nx.to_scipy_sparse_array(
        keyword_graph, nodelist=[p["paper_id"] for p in papers], weight="weight", format="csr"
    )
    semantic_adjacency = nx.to_scipy_sparse_array(
        semantic_graph, nodelist=[p["paper_id"] for p in papers], weight="weight", format="csr"
    )

    full_kw, display_kw = community_labels(keyword_graph, order)
    full_sem, display_sem = community_labels(semantic_graph, order)

    rng = np.random.default_rng(SEED)
    coords_kw = anchored_layout(keyword_adjacency, full_kw, display_kw, "keyword", rng)
    coords_sem = anchored_layout(semantic_adjacency, full_sem, display_sem, "semantic", rng)

    frequency = Counter(word for paper in papers for word in paper["keywords"])
    highlights = keyword_highlights(papers, frequency)
    degree_kw = dict(keyword_graph.degree())
    degree_sem = dict(semantic_graph.degree())

    nodes = []
    for index, paper in enumerate(papers):
        nodes.append(
            {
                "id": paper["paper_id"],
                "t": short_title(paper["title"]),
                "y": paper["year"],
                "kw": highlights[index],
                "ck": int(display_kw[index]),
                "cs": int(display_sem[index]),
                "dk": int(degree_kw[paper["paper_id"]]),
                "ds": int(degree_sem[paper["paper_id"]]),
                "xk": round(float(coords_kw[index, 0]), 4),
                "yk": round(float(coords_kw[index, 1]), 4),
                "xs": round(float(coords_sem[index, 0]), 4),
                "ys": round(float(coords_sem[index, 1]), 4),
            }
        )

    edges = {
        "keyword": backbone_edges(keyword_graph, order, len(papers)),
        "semantic": backbone_edges(semantic_graph, order, len(papers)),
    }

    communities = {
        "keyword": community_payload("keyword", full_kw, display_kw, papers, frequency, years),
        "semantic": community_payload("semantic", full_sem, display_sem, papers, frequency, years),
    }
    sizes = {
        "keyword": sorted(Counter(full_kw.tolist()).values(), reverse=True),
        "semantic": sorted(Counter(full_sem.tolist()).values(), reverse=True),
    }

    payload = {
        "meta": build_meta(papers, summary, communities, sizes, cross_flow(display_kw, display_sem)),
        "nodes": nodes,
        "edges": edges,
    }

    RESULTS.mkdir(parents=True, exist_ok=True)
    target = RESULTS / "viz_data.json"
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    target.write_text(serialized, encoding="utf-8")
    embedded = not args.no_embed and embed(DECK, serialized)

    if args.preview:
        args.preview.mkdir(parents=True, exist_ok=True)
        render_preview(nodes, edges, "keyword", args.preview / "atlas_keyword.png")
        render_preview(nodes, edges, "semantic", args.preview / "atlas_semantic.png")

    print(f"nodes: {len(nodes)}  keyword communities: {len(sizes['keyword'])}  semantic: {len(sizes['semantic'])}")
    print(f"keyword clusters 0-7: {[c['size'] for c in communities['keyword']]}")
    print(f"semantic clusters 0-7: {[c['size'] for c in communities['semantic']]}")
    print(f"edges: keyword {len(edges['keyword'])}  semantic {len(edges['semantic'])}")
    print(f"coordinate range: x {min(n['xk'] for n in nodes):.3f}-{max(n['xk'] for n in nodes):.3f}")
    print(f"viz_data.json: {target.stat().st_size / 1024:.0f} KiB")
    print(f"deck embedded: {embedded} ({DECK.stat().st_size / 1024:.0f} KiB)" if embedded else "deck embedded: False")
    print(f"elapsed: {time.time() - started:.1f}s")


if __name__ == "__main__":
    main()
