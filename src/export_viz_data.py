"""Export full, pre-computed graph and chart data for the Slidev portfolio presentation.

Rebuilds the cleaned keyword layer, EmbeddingGemma 2 semantic layer (k=10),
alternative semantic constructions (mutual k-NN, CLR z>=2.5, static cosine>=0.85),
real ER and Configuration (2M swaps) null realizations, bipartite mini-graph,
2.5D stacked multiplex ego neighborhoods, and top-5 + niche (#9-15) subfield graphs.

Writes ``results/viz_data.json`` and ``presentation/public/viz_data.json``.
Run with ``.venv-embeddings/bin/python src/export_viz_data.py``.
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
import scipy.sparse as sp

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyze import RNG_SEED, centrality_scores  # noqa: E402
from corpus import load_corpus  # noqa: E402
from extended_analyze import (  # noqa: E402
    extended_centralities_and_roles,
    multilayer_kivela_analysis,
)
from graphs import (  # noqa: E402
    build_clr_graph,
    build_keyword_graph,
    build_mutual_knn_graph,
    build_semantic_graph,
    build_threshold_graph,
    embedding_similarity,
    load_embeddings,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
PUBLIC_DIR = ROOT / "presentation" / "public"
SEED = RNG_SEED

DASHES = re.compile(r"[\u2013\u2014]")


def clean(text: str) -> str:
    """Fold en and em dashes to ASCII hyphens to comply with presentation rules."""
    return DASHES.sub("-", text)


def short_title(title: str, limit: int = 66) -> str:
    text = clean(re.sub(r"\s+", " ", title).strip())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    space = cut.rfind(" ")
    if space > limit - 16:
        cut = cut[:space]
    return cut.rstrip(" ,;:.-") + "..."


def read_json(name: str) -> dict:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def _r(val: float | None, digits: int = 4) -> float | None:
    if val is None or (isinstance(val, float) and not math.isfinite(val)):
        return None
    return round(float(val), digits)


def _community_labels_all(graph: nx.Graph, order: dict[str, int]) -> tuple[np.ndarray, list[set[str]]]:
    partition = list(nx.community.louvain_communities(graph, weight="weight", seed=SEED))
    ordered = sorted(partition, key=lambda c: (-len(c), min(c)))
    labels = np.full(len(order), -1, dtype=np.int16)
    for cid, members in enumerate(ordered):
        for u in members:
            labels[order[u]] = cid
    return labels, ordered


def _local_disk_layout(
    adjacency: sp.csr_matrix, rng: np.random.Generator, iterations: int = 45
) -> np.ndarray:
    """Fast spectral + bounded force-directed unit-disk layout for one community."""
    m = adjacency.shape[0]
    if m == 0:
        return np.zeros((0, 2))
    if m <= 2:
        return rng.normal(0.0, 0.22, size=(m, 2))

    deg = np.asarray(adjacency.sum(axis=1)).ravel()
    iso = deg <= 0
    coords = rng.normal(0.0, 0.25, size=(m, 2))
    if (~iso).sum() >= 3:
        block = adjacency[~iso][:, ~iso]
        s = np.maximum(np.asarray(block.sum(axis=1)).ravel(), 1e-12)
        inv_root = sp.diags(1.0 / np.sqrt(s))
        lap = sp.eye(block.shape[0]) - inv_root @ block @ inv_root
        try:
            _, vecs = np.linalg.eigh(np.asarray(lap.todense(), dtype=np.float64))
            coords[~iso, 0] = vecs[:, 1]
            coords[~iso, 1] = vecs[:, 2] if (~iso).sum() > 2 else 0.0
        except np.linalg.LinAlgError:
            pass

    rad = np.linalg.norm(coords, axis=1)
    order_r = np.argsort(rad, kind="stable")
    rank = np.empty(m, dtype=np.float64)
    rank[order_r] = (np.arange(m) + 0.5) / m
    ang = np.arctan2(coords[:, 1], coords[:, 0])
    fill = np.sqrt(rank)
    coords = np.stack([fill * np.cos(ang), fill * np.sin(ang)], axis=1)
    coords += rng.normal(0.0, 0.015, size=(m, 2))

    if m >= 3 and adjacency.nnz and iterations > 0 and m <= 450:
        edge_idx = np.column_stack(sp.triu(adjacency, k=1).nonzero()).astype(np.int64)
        if edge_idx.shape[0] > 0:
            w = np.sqrt(np.clip(np.asarray(adjacency[edge_idx[:, 0], edge_idx[:, 1]]).ravel(), 1e-6, 1.0))
            pos = coords * 0.65
            k_opt = 0.78 / np.sqrt(m)
            temp = 0.12
            l_idx, r_idx = edge_idx[:, 0], edge_idx[:, 1]
            for _ in range(iterations):
                delta = pos[:, None, :] - pos[None, :, :]
                dist = np.sqrt((delta * delta).sum(axis=2)) + 1e-5
                disp = ((k_opt * k_opt / dist)[:, :, None] * delta / dist[:, :, None]).sum(axis=1)
                gap = pos[l_idx] - pos[r_idx]
                gl = np.sqrt((gap * gap).sum(axis=1)) + 1e-6
                att = ((gl * gl / k_opt) * w)[:, None] * gap / gl[:, None]
                np.add.at(disp, l_idx, -att)
                np.add.at(disp, r_idx, att)
                disp -= pos * 0.06
                norm = np.linalg.norm(disp, axis=1)
                step = np.minimum(norm, temp)
                pos += disp * (step / np.maximum(norm, 1e-9))[:, None]
                rim = float(np.percentile(np.linalg.norm(pos, axis=1), 96))
                if rim > 0.94:
                    pos *= 0.94 / rim
                temp *= 0.96
            coords = pos

    coords -= coords.mean(axis=0)
    ext = float(np.linalg.norm(coords, axis=1).max())
    if ext > 0.96:
        coords *= 0.96 / ext
    return coords


def _ring_community_layout(
    graph: nx.Graph,
    order: dict[str, int],
    labels: np.ndarray,
    n_main: int,
    slot_angles: list[float] | None,
    rng: np.random.Generator,
    ring_r: float = 0.35,
    max_disk_r: float = 0.102,
    sat_r: float = 0.475,
) -> np.ndarray:
    """Place main communities around a clean circle and satellites/isolates on an outer rim."""
    nodes = [u for u, _ in sorted(order.items(), key=lambda kv: kv[1])]
    adj = nx.to_scipy_sparse_array(graph, nodelist=nodes, weight="weight", format="csr")
    n = len(nodes)
    coords = np.zeros((n, 2), dtype=np.float64)

    sizes = [int((labels == c).sum()) for c in range(n_main)]
    max_sz = max(sizes, default=1)
    if slot_angles is None:
        slot_angles = [-0.5 * np.pi + 2.0 * np.pi * i / max(n_main, 1) for i in range(n_main)]

    for c in range(n_main):
        members = np.flatnonzero(labels == c)
        if members.size == 0:
            continue
        ang = slot_angles[c]
        center = np.array([0.5 + ring_r * np.cos(ang), 0.5 + ring_r * np.sin(ang)])
        local = _local_disk_layout(adj[members][:, members], rng, iterations=35 if members.size > 40 else 18)
        rad = max_disk_r * np.sqrt(members.size / max_sz)
        coords[members] = center + local * rad

    sats = [int(c) for c in np.unique(labels) if c >= n_main]
    sats.sort(key=lambda c: (-int((labels == c).sum()), c))
    n_sat = max(len(sats), 1)
    for idx, c in enumerate(sats):
        members = np.flatnonzero(labels == c)
        ang = -0.5 * np.pi + 2.0 * np.pi * idx / n_sat
        center = np.array([0.5 + sat_r * np.cos(ang), 0.5 + sat_r * np.sin(ang)])
        if members.size == 1:
            coords[members] = center + rng.normal(0.0, 0.004, size=(1, 2))
        else:
            local = _local_disk_layout(adj[members][:, members], rng, iterations=12)
            rad = min(0.022, 0.0045 * np.sqrt(members.size))
            coords[members] = center + local * rad

    return np.clip(coords, 0.015, 0.985)


def _hairball_or_null_layout(
    graph: nx.Graph, order: dict[str, int], rng: np.random.Generator, kind: str = "er"
) -> np.ndarray:
    """Real visual 2D layout for ER null, Configuration null, or dense Cosine>=0.85 hairball."""
    nodes = [u for u, _ in sorted(order.items(), key=lambda kv: kv[1])]
    n = len(nodes)
    degs = np.array([graph.degree(u) for u in nodes], dtype=np.float64)
    iso = degs == 0
    coords = np.zeros((n, 2), dtype=np.float64)

    non_iso = np.flatnonzero(~iso)
    m = len(non_iso)
    if kind == "er":
        # Uniform random graph: nodes spread evenly across a single featureless ball
        ang = rng.uniform(0.0, 2.0 * np.pi, size=m)
        rad = 0.39 * np.sqrt(rng.uniform(0.0, 1.0, size=m))
        coords[non_iso, 0] = 0.5 + rad * np.cos(ang)
        coords[non_iso, 1] = 0.5 + rad * np.sin(ang)
    else:
        # Configuration null or Cosine>=0.85 hairball: hubs pulled toward center, no separated clusters
        d_sub = degs[non_iso]
        d_rank = np.argsort(np.argsort(-d_sub, kind="stable")) / max(m - 1, 1)
        # Higher degree -> smaller radius (core), lower degree -> outer halo
        rad = 0.03 + 0.37 * (d_rank ** 0.62) + rng.normal(0.0, 0.014, size=m)
        rad = np.clip(rad, 0.015, 0.415)
        ang = rng.uniform(0.0, 2.0 * np.pi, size=m)
        coords[non_iso, 0] = 0.5 + rad * np.cos(ang)
        coords[non_iso, 1] = 0.5 + rad * np.sin(ang)

    # Put isolates cleanly around the outer perimeter
    iso_idx = np.flatnonzero(iso)
    if len(iso_idx) > 0:
        ang_i = -0.5 * np.pi + 2.0 * np.pi * np.arange(len(iso_idx)) / len(iso_idx)
        coords[iso_idx, 0] = 0.5 + 0.475 * np.cos(ang_i)
        coords[iso_idx, 1] = 0.5 + 0.475 * np.sin(ang_i)

    return np.clip(coords, 0.015, 0.985)


def _backbone_edges(
    graph: nx.Graph, order: dict[str, int], max_edges: int = 3800
) -> list[list[int]]:
    """Select strongest edge per node + spanning reconnection + strongest remaining edges."""
    cands: list[tuple[float, int, int]] = []
    for u, v, data in graph.edges(data=True):
        a, b = order[u], order[v]
        if a > b:
            a, b = b, a
        cands.append((-float(data.get("weight", 1.0)), a, b))
    cands.sort()
    if len(cands) <= max_edges:
        return [[a, b] for _, a, b in cands]

    picked: set[tuple[int, int]] = set()
    best: dict[int, tuple[int, int]] = {}
    for _, a, b in cands:
        best.setdefault(a, (a, b))
        best.setdefault(b, (a, b))
    picked.update(best.values())

    # Union-find to reconnect components
    parent = list(range(len(order)))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in picked:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra
    for _, a, b in cands:
        ra, rb = find(a), find(b)
        if ra != rb:
            picked.add((a, b))
            parent[rb] = ra

    for _, a, b in cands:
        if len(picked) >= max_edges:
            break
        picked.add((a, b))
    return sorted([a, b] for a, b in picked)


def _sample_edges(
    graph: nx.Graph, order: dict[str, int], max_edges: int, rng: np.random.Generator
) -> list[list[int]]:
    edges = [
        [order[u], order[v]] if order[u] < order[v] else [order[v], order[u]]
        for u, v in graph.edges()
    ]
    if len(edges) <= max_edges:
        return edges
    idx = rng.choice(len(edges), size=max_edges, replace=False)
    return [edges[int(i)] for i in sorted(idx.tolist())]


def _optimal_diagonal_order(score_mat: np.ndarray) -> tuple[list[int], list[int]]:
    """Exact Kuhn-Munkres diagonal ordering matching make_figures.py."""
    n_rows, n_cols = score_mat.shape
    size = max(n_rows, n_cols)
    max_v = float(score_mat.max()) if score_mat.size else 1.0
    cost = np.full((size, size), max_v, dtype=np.float64)
    cost[:n_rows, :n_cols] = max_v - score_mat
    u = np.zeros(size + 1)
    v = np.zeros(size + 1)
    p = np.zeros(size + 1, dtype=int)
    way = np.zeros(size + 1, dtype=int)
    for i in range(1, size + 1):
        p[0] = i
        j0 = 0
        minv = np.full(size + 1, np.inf)
        used = np.zeros(size + 1, dtype=bool)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = np.inf
            j1 = 0
            for j in range(1, size + 1):
                if not used[j]:
                    cur = cost[i0 - 1, j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(size + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    pairs = []
    for j in range(1, size + 1):
        i = p[j] - 1
        col = j - 1
        if i < n_rows and col < n_cols:
            pairs.append((float(score_mat[i, col]), i, col))
    pairs.sort(key=lambda x: -x[0])
    strong = [(s, r, c) for s, r, c in pairs if s >= 0.18]
    weak = [(s, r, c) for s, r, c in pairs if s < 0.18]
    row_order = [r for _, r, _ in strong]
    col_order = [c for _, _, c in strong]
    col_pos = {c: pos for pos, c in enumerate(col_order)}
    for _, r, lc in weak:
        best_c = int(np.argmax(score_mat[r]))
        if best_c in col_pos:
            ins = col_pos[best_c] + 1
            row_order.insert(ins, r)
            col_pos = {c: (pos + 1 if pos >= ins else pos) for c, pos in col_pos.items()}
        else:
            row_order.append(r)
        if lc not in col_order:
            col_order.append(lc)
    unmatched = sorted(
        [c for c in range(n_cols) if c not in col_order],
        key=lambda c: -float(score_mat[:, c].sum()),
    )
    col_order.extend(unmatched)
    return row_order, col_order


def build_bipartite_demo(papers_raw: list[dict]) -> dict:
    """Real SIU 2-mode paper-keyword mini-graph showcasing clique projection + turkey stopword."""
    target_kws = [
        "convolutional neural networks",
        "transfer learning",
        "u-net",
        "turkish language",
        "bit error rate",
        "turkey",
    ]
    picked_papers: list[dict] = []
    seen_ids: set[str] = set()

    def _pick(predicate, count: int) -> None:
        for p in papers_raw:
            if len(picked_papers) >= 14:
                return
            if p["paper_id"] in seen_ids:
                continue
            kws = set(p["keywords"])
            if predicate(kws):
                picked_papers.append(p)
                seen_ids.add(p["paper_id"])
                count -= 1
                if count <= 0:
                    return

    # 3 CNN + transfer learning (or U-Net) bridge papers
    _pick(lambda k: "convolutional neural networks" in k and "transfer learning" in k, 3)
    # 2 U-Net + CNN medical papers
    _pick(lambda k: "u-net" in k and "convolutional neural networks" in k, 2)
    # 3 Turkish NLP papers (1 also carrying transfer learning to show a cross-track bridge)
    _pick(lambda k: "turkish language" in k and "transfer learning" in k, 1)
    _pick(lambda k: "turkish language" in k and "bit error rate" not in k, 2)
    # 3 Wireless bit error rate papers
    _pick(lambda k: "bit error rate" in k and "convolutional neural networks" not in k, 3)
    # 3 Unrelated 'turkey' venue-noise papers (removed by cleaning!)
    _pick(lambda k: "turkey" in k and "turkish language" not in k, 3)

    paper_nodes = []
    for i, p in enumerate(picked_papers):
        kws = [w for w in target_kws if w in set(p["keywords"])]
        paper_nodes.append(
            {
                "id": f"P{i+1}",
                "paper_id": p["paper_id"],
                "title": clean(re.sub(r"\s+", " ", p["title"]).strip()),
                "year": p["year"],
                "n_kw_total": len(set(p["keywords"])),
                "kws": kws,
                "has_turkey": "turkey" in set(p["keywords"]),
            }
        )

    kw_nodes = [
        {"id": f"K{i+1}", "label": kw, "is_stopword": kw == "turkey"}
        for i, kw in enumerate(target_kws)
    ]
    kw_id_of = {kw: f"K{i+1}" for i, kw in enumerate(target_kws)}

    bi_edges = []
    for pn in paper_nodes:
        for kw in pn["kws"]:
            bi_edges.append({"source": pn["id"], "target": kw_id_of[kw], "is_stopword": kw == "turkey"})

    proj_edges = []
    for i in range(len(picked_papers)):
        ki = set(picked_papers[i]["keywords"])
        for j in range(i + 1, len(picked_papers)):
            kj = set(picked_papers[j]["keywords"])
            shared = sorted((ki & kj) & set(target_kws))
            if not shared:
                continue
            only_turkey = shared == ["turkey"]
            w_raw = len(ki & kj) / len(ki | kj)
            proj_edges.append(
                {
                    "source": f"P{i+1}",
                    "target": f"P{j+1}",
                    "shared": shared,
                    "weight": round(w_raw, 3),
                    "only_turkey": only_turkey,
                }
            )
    return {
        "papers": paper_nodes,
        "keywords": kw_nodes,
        "bipartite_edges": bi_edges,
        "projected_edges": proj_edges,
    }


def build_multiplex_ego_demos(
    papers: list[dict],
    kw_graph: nx.Graph,
    sem_graph: nx.Graph,
    kw_labels: np.ndarray,
    sem_labels: np.ndarray,
    order: dict[str, int],
    p_norm_map: dict[str, float],
    mpr_maps: dict[str, dict[str, float]],
) -> list[dict]:
    """Build real 2.5D stacked two-layer multiplex ego-nets for 5 landmark SIU papers."""
    by_id = {p["paper_id"]: p for p in papers}
    featured = [
        ("W3183436883", "Object Tracking (#1 Sem & Multiplex)", "Top semantic & multiplex anchor"),
        ("W3119787157", "Visual Place Rec. (Balanced Hub)", "P_norm = 0.987 across both layers"),
        ("W3185315586", "Turkish Dialogs (#3 Multiplex)", "Strong NLP anchor in both views"),
        ("W4413462467", "YouTube Sentiment (#1 KW Degree)", "320 keyword links via generic tags"),
        ("W3185363859", "FPGA-Based CNN (#1 KW Connector)", "Bridges hardware & vision cliques"),
    ]
    demos = []
    for pid, short_name, caption in featured:
        if pid not in by_id:
            continue
        # Top 10 strongest neighbors in each layer
        kw_nbrs = sorted(
            [(kw_graph[pid][v]["weight"], v) for v in kw_graph.neighbors(pid)],
            key=lambda x: (-x[0], x[1]),
        )[:10]
        sem_nbrs = sorted(
            [(sem_graph[pid][v]["weight"], v) for v in sem_graph.neighbors(pid)],
            key=lambda x: (-x[0], x[1]),
        )[:10]
        kw_set = {pid} | {v for _, v in kw_nbrs}
        sem_set = {pid} | {v for _, v in sem_nbrs}
        all_ids = [pid] + sorted((kw_set | sem_set) - {pid})

        # Place ego at center (0, 0), shared neighbors on left/front arc, kw-only upper-right, sem-only lower-right
        shared_only = sorted((kw_set & sem_set) - {pid})
        kw_only = sorted(kw_set - sem_set)
        sem_only = sorted(sem_set - kw_set)

        pos_map = {pid: (0.0, 0.0)}
        # Arrange around ring deterministically
        ring_ids = shared_only + kw_only + sem_only
        n_ring = max(len(ring_ids), 1)
        for idx, u in enumerate(ring_ids):
            ang = -0.5 * np.pi + 2.0 * np.pi * idx / n_ring
            pos_map[u] = (round(float(np.cos(ang)), 4), round(float(np.sin(ang)), 4))

        nodes_out = []
        for u in all_ids:
            i_u = order[u]
            nodes_out.append(
                {
                    "id": u,
                    "title": short_title(by_id[u]["title"], 44),
                    "year": by_id[u]["year"],
                    "is_ego": u == pid,
                    "in_kw": u in kw_set,
                    "in_sem": u in sem_set,
                    "ck": int(kw_labels[i_u]),
                    "cs": int(sem_labels[i_u]),
                    "dk": int(kw_graph.degree(u)),
                    "ds": int(sem_graph.degree(u)),
                    "pnorm": _r(p_norm_map.get(u, 0.0), 3),
                    "x": pos_map[u][0],
                    "y": pos_map[u][1],
                }
            )

        kw_edges = []
        for u in sorted(kw_set):
            for v in sorted(kw_set):
                if u < v and kw_graph.has_edge(u, v):
                    kw_edges.append({"source": u, "target": v, "w": round(float(kw_graph[u][v]["weight"]), 3)})
        sem_edges = []
        for u in sorted(sem_set):
            for v in sorted(sem_set):
                if u < v and sem_graph.has_edge(u, v):
                    sem_edges.append({"source": u, "target": v, "w": round(float(sem_graph[u][v]["weight"]), 3)})

        demos.append(
            {
                "id": pid,
                "label": clean(short_name),
                "full_title": clean(re.sub(r"\s+", " ", by_id[pid]["title"]).strip()),
                "caption": clean(caption),
                "year": by_id[pid]["year"],
                "dk": int(kw_graph.degree(pid)),
                "ds": int(sem_graph.degree(pid)),
                "shared_neighbors": len(shared_only),
                "pnorm": _r(p_norm_map.get(pid, 0.0), 3),
                "mpr": {
                    "0.1": _r(mpr_maps["0.1"][pid] * 10000, 2),
                    "1.0": _r(mpr_maps["1.0"][pid] * 10000, 2),
                    "10.0": _r(mpr_maps["10.0"][pid] * 10000, 2),
                },
                "nodes": nodes_out,
                "kw_edges": kw_edges,
                "sem_edges": sem_edges,
            }
        )
    return demos


def build_subfields_drilldown(
    papers: list[dict],
    sem_graph: nx.Graph,
    sem_ordered: list[set[str]],
    ext: dict,
    rng: np.random.Generator,
) -> list[dict]:
    """Pre-computed real Sigma.js subgraphs for top-5 semantic tracks + #9-15 niche bucket."""
    by_id = {p["paper_id"]: p for p in papers}
    top5_meta = ext["step4_communities_and_topics"]["semantic_top5_hierarchical_subfields"]
    sem_tracks = ext["step4_communities_and_topics"]["semantic"]["nontrivial_communities"]
    drilldowns = []

    track_names = {
        1: "Computer Vision and Detection",
        2: "Radar, EW, and Estimation",
        3: "Turkish NLP and LLMs",
        4: "Medical Image Segmentation",
        5: "Predictive and Time-Series ML",
    }

    # 1. Top-5 hierarchical subfields
    for item in top5_meta:
        cid = item["parent_community"]
        members = sorted(sem_ordered[cid - 1])
        subg = sem_graph.subgraph(members).copy()
        sub_part = sorted(
            nx.community.louvain_communities(subg, weight="weight", seed=SEED),
            key=lambda c: (-len(c), min(c)),
        )
        local_order = {u: i for i, u in enumerate(members)}
        sub_lbl = np.full(len(members), 0, dtype=np.int16)
        for sidx, sc in enumerate(sub_part):
            for u in sc:
                sub_lbl[local_order[u]] = sidx

        n_sf = min(len(item["subfields"]), len(sub_part))
        coords = _ring_community_layout(
            subg,
            local_order,
            sub_lbl,
            n_main=n_sf,
            slot_angles=None,
            rng=rng,
            ring_r=0.33,
            max_disk_r=0.145,
            sat_r=0.47,
        )
        nodes_out = [
            {
                "id": u,
                "t": clean(re.sub(r"\s+", " ", by_id[u]["title"]).strip()),
                "y": by_id[u]["year"],
                "sf": int(sub_lbl[i]) if int(sub_lbl[i]) < n_sf else n_sf,
                "d": int(subg.degree(u)),
                "x": round(float(coords[i, 0]), 4),
                "y_pos": round(float(coords[i, 1]), 4),
            }
            for i, u in enumerate(members)
        ]
        edges_out = _backbone_edges(subg, local_order, max_edges=1200)
        sf_meta = [
            {
                "id": i,
                "sub_id": sf["sub_id"],
                "size": sf["size"],
                "terms": clean(", ".join(sf["ctfidf_terms"][:3])),
                "proto": short_title(sf["prototype_title"], 52),
            }
            for i, sf in enumerate(item["subfields"][:n_sf])
        ]
        drilldowns.append(
            {
                "key": f"S{cid}",
                "title": f"S#{cid}: {track_names.get(cid, 'Semantic Track')}",
                "size": len(members),
                "internal_q": item["internal_louvain_q"],
                "norm_fiedler": item["internal_norm_fiedler"],
                "n_subfields": n_sf,
                "subfields": sf_meta,
                "nodes": nodes_out,
                "edges": edges_out,
            }
        )

    # 2. The #9-#15 "Niche" bucket (792 papers, 7 real distinct tracks!)
    niche_members: list[str] = []
    niche_lbl_list: list[int] = []
    niche_sf_meta = []
    for idx_n, cid in enumerate(range(9, 16)):
        comm_members = sorted(sem_ordered[cid - 1])
        info = sem_tracks[cid - 1]
        niche_sf_meta.append(
            {
                "id": idx_n,
                "sub_id": f"S#{cid}",
                "size": info["size"],
                "terms": clean(", ".join(info["ctfidf_terms"][:3])),
                "proto": short_title(info["prototype_papers"][0]["title"], 52),
            }
        )
        for u in comm_members:
            niche_members.append(u)
            niche_lbl_list.append(idx_n)

    niche_g = sem_graph.subgraph(niche_members).copy()
    local_order = {u: i for i, u in enumerate(niche_members)}
    niche_lbl = np.array(niche_lbl_list, dtype=np.int16)
    coords = _ring_community_layout(
        niche_g,
        local_order,
        niche_lbl,
        n_main=7,
        slot_angles=None,
        rng=rng,
        ring_r=0.34,
        max_disk_r=0.135,
        sat_r=0.47,
    )
    niche_cut = ext["step2_topology_and_spectral"]["semantic"]["niche_cluster_cut"]
    drilldowns.append(
        {
            "key": "NICHE",
            "title": "Tracks #9-15: Seven Distinct Subfields",
            "size": len(niche_members),
            "internal_q": niche_cut["induced_lcc_sub_louvain_q"],
            "norm_fiedler": niche_cut["induced_lcc_norm_fiedler_lambda2"],
            "n_subfields": 7,
            "subfields": niche_sf_meta,
            "nodes": [
                {
                    "id": u,
                    "t": clean(re.sub(r"\s+", " ", by_id[u]["title"]).strip()),
                    "y": by_id[u]["year"],
                    "sf": int(niche_lbl[i]),
                    "d": int(niche_g.degree(u)),
                    "x": round(float(coords[i, 0]), 4),
                    "y_pos": round(float(coords[i, 1]), 4),
                }
                for i, u in enumerate(niche_members)
            ],
            "edges": _backbone_edges(niche_g, local_order, max_edges=1800),
        }
    )
    return drilldowns


def main() -> None:
    t0 = time.perf_counter()
    rng = np.random.default_rng(SEED)
    print("[1/5] Loading cleaned & raw corpora, embeddings, and result JSONs...")
    papers, _ = load_corpus(clean_keywords=True)
    papers_raw, _ = load_corpus(clean_keywords=False)
    order = {p["paper_id"]: i for i, p in enumerate(papers)}
    sim = embedding_similarity(papers)

    corpus_sum = read_json("corpus_summary.json")
    net_metrics = read_json("network_metrics.json")
    comms_json = read_json("communities.json")
    cross_json = read_json("cross_layer.json")
    ext = read_json("extended_metrics.json")
    t_yearly = read_json("temporal_yearly.json")
    t_cent = read_json("temporal_centrality.json")
    t_comm = read_json("temporal_communities.json")
    t_kw = read_json("temporal_keywords.json")

    print("[2/5] Building primary, alternative, and null graphs...")
    kw_graph = build_keyword_graph(papers)
    sem_graph = build_semantic_graph(papers, k=10, similarity=sim)
    clr_graph = build_clr_graph(papers, z_threshold=2.50, similarity=sim)
    mut_graph = build_mutual_knn_graph(papers, k=10, similarity=sim)
    cos_graph = build_threshold_graph(papers, threshold=0.85, similarity=sim)

    # Real ER and Configuration (2M swaps) null graphs for visual comparison
    er_sem = nx.gnm_random_graph(len(papers), sem_graph.number_of_edges(), seed=SEED)
    er_sem = nx.relabel_nodes(er_sem, {i: papers[i]["paper_id"] for i in range(len(papers))})
    cfg_sem = sem_graph.copy()
    nx.double_edge_swap(cfg_sem, nswap=2 * cfg_sem.number_of_edges(), max_tries=40 * cfg_sem.number_of_edges(), seed=SEED)

    er_kw = nx.gnm_random_graph(len(papers), kw_graph.number_of_edges(), seed=SEED)
    er_kw = nx.relabel_nodes(er_kw, {i: papers[i]["paper_id"] for i in range(len(papers))})
    cfg_kw = kw_graph.copy()
    nx.double_edge_swap(cfg_kw, nswap=2 * cfg_kw.number_of_edges(), max_tries=40 * cfg_kw.number_of_edges(), seed=SEED)

    print("[3/5] Computing per-node centralities, roles, and Kivela multiplex scores...")
    kw_lbl, kw_ordered = _community_labels_all(kw_graph, order)
    sem_lbl, sem_ordered = _community_labels_all(sem_graph, order)
    clr_lbl, clr_ordered = _community_labels_all(clr_graph, order)
    mut_lbl, mut_ordered = _community_labels_all(mut_graph, order)

    kw_base = centrality_scores(kw_graph)
    sem_base = centrality_scores(sem_graph)
    kw_ext = extended_centralities_and_roles(kw_graph, kw_ordered, kw_base["scores"])
    sem_ext = extended_centralities_and_roles(sem_graph, sem_ordered, sem_base["scores"])

    # Compute exact per-node P_norm and multiplex PageRank for omega = 0.1, 1.0, 10.0
    n_nodes = len(papers)
    k_kw_arr = np.array([kw_graph.degree(p["paper_id"]) for p in papers], dtype=np.float64)
    k_sem_arr = np.array([sem_graph.degree(p["paper_id"]) for p in papers], dtype=np.float64)
    tk_kw = k_kw_arr / max(float(k_kw_arr.mean()), 1e-12)
    tk_sem = k_sem_arr / max(float(k_sem_arr.mean()), 1e-12)
    to = np.maximum(tk_kw + tk_sem, 1e-12)
    p_norm_arr = 2.0 * (1.0 - (tk_kw / to) ** 2 - (tk_sem / to) ** 2)
    p_norm_map = {papers[i]["paper_id"]: float(p_norm_arr[i]) for i in range(n_nodes)}

    # Supra-adjacency multiplex PageRank
    node_list = [p["paper_id"] for p in papers]
    W_kw = nx.to_scipy_sparse_array(kw_graph, nodelist=node_list, weight="weight", format="csr")
    W_sem = nx.to_scipy_sparse_array(sem_graph, nodelist=node_list, weight="weight", format="csr")
    mpr_maps: dict[str, dict[str, float]] = {}
    for omega in (0.1, 1.0, 10.0):
        I_n = sp.eye(n_nodes, format="csr") * omega
        supra = sp.bmat([[W_kw, I_n], [I_n, W_sem]], format="csr")
        out_s = np.asarray(supra.sum(axis=1)).ravel()
        inv_s = np.divide(1.0, out_s, out=np.zeros_like(out_s), where=out_s > 0)
        P_t = (sp.diags(inv_s) @ supra).T.tocsr()
        alpha = 0.85
        v = np.full(2 * n_nodes, 1.0 / (2 * n_nodes), dtype=np.float64)
        teleport = (1.0 - alpha) / (2 * n_nodes)
        for _ in range(80):
            v_new = alpha * (P_t @ v) + teleport
            if np.abs(v_new - v).sum() < 1e-10:
                v = v_new
                break
            v = v_new
        vers = v[:n_nodes] + v[n_nodes:]
        mpr_maps[str(omega)] = {node_list[i]: float(vers[i]) for i in range(n_nodes)}

    # Exact Guimera-Amaral (z_i, P_i, role) per node for both layers
    def _ga_per_node(graph: nx.Graph, ordered_comms: list[set[str]]) -> dict[str, tuple[float, float, str]]:
        node_c = {u: cid for cid, c in enumerate(ordered_comms) for u in c}
        ki_in = {}
        by_c: dict[int, list[float]] = {}
        for u in graph:
            cu = node_c[u]
            cnt = sum(1 for v in graph.neighbors(u) if node_c[v] == cu)
            ki_in[u] = float(cnt)
            by_c.setdefault(cu, []).append(float(cnt))
        c_stats = {c: (float(np.mean(vals)), float(np.std(vals))) for c, vals in by_c.items()}
        out = {}
        for u in graph:
            deg = graph.degree(u)
            mu, sd = c_stats[node_c[u]]
            z_val = (ki_in[u] - mu) / sd if sd > 1e-12 else 0.0
            if deg == 0:
                p_val = 0.0
            else:
                nbr_c = Counter(node_c[v] for v in graph.neighbors(u))
                p_val = 1.0 - sum((cnt / deg) ** 2 for cnt in nbr_c.values())
            if z_val >= 2.5:
                role = "R5" if p_val <= 0.30 else ("R6" if p_val <= 0.75 else "R7")
            else:
                if p_val <= 0.05:
                    role = "R1"
                elif p_val <= 0.62:
                    role = "R2"
                elif p_val <= 0.80:
                    role = "R3"
                else:
                    role = "R4"
            out[u] = (z_val, p_val, role)
        return out

    ga_kw = _ga_per_node(kw_graph, kw_ordered)
    ga_sem = _ga_per_node(sem_graph, sem_ordered)

    print("[4/5] Computing aligned 2D layouts for all graph regimes & drilldowns...")
    # Align KW (10 tracks) and SEM (15 tracks) angular slots using Kuhn-Munkres confusion order
    cm_data = ext["step4_communities_and_topics"]["track_confusion_matrix"]
    raw_counts = np.array(cm_data["counts"], dtype=float)
    row_frac = raw_counts / np.maximum(raw_counts.sum(axis=1, keepdims=True), 1.0)
    row_ord, col_ord = _optimal_diagonal_order(row_frac)

    # Assign angular slots to KW#0..9 based on their diagonal-matched position
    kw_angles = [0.0] * 10
    for pos, r_idx in enumerate(row_ord):
        kw_angles[r_idx] = -0.5 * np.pi + 2.0 * np.pi * pos / 10.0

    # Assign angular slots to SEM#0..14: top-12 matched to col_ord, remaining 3 spaced cleanly
    sem_angles = [0.0] * 15
    for pos, c_idx in enumerate(col_ord):
        sem_angles[c_idx] = -0.5 * np.pi + 2.0 * np.pi * pos / 15.0
    for extra_pos, c_idx in enumerate((12, 13, 14)):
        sem_angles[c_idx] = -0.5 * np.pi + 2.0 * np.pi * (12 + extra_pos) / 15.0

    coords_kw = _ring_community_layout(kw_graph, order, kw_lbl, n_main=10, slot_angles=kw_angles, rng=rng, ring_r=0.35, max_disk_r=0.105)
    coords_sem = _ring_community_layout(sem_graph, order, sem_lbl, n_main=15, slot_angles=sem_angles, rng=rng, ring_r=0.365, max_disk_r=0.088)
    n_clr_nt = sum(1 for c in clr_ordered if len(c) >= 20)
    coords_clr = _ring_community_layout(clr_graph, order, clr_lbl, n_main=n_clr_nt, slot_angles=None, rng=rng, ring_r=0.355, max_disk_r=0.095)
    n_mut_nt = sum(1 for c in mut_ordered if len(c) >= 20)
    coords_mut = _ring_community_layout(mut_graph, order, mut_lbl, n_main=min(n_mut_nt, 18), slot_angles=None, rng=rng, ring_r=0.355, max_disk_r=0.085)
    coords_cos = _hairball_or_null_layout(cos_graph, order, rng, kind="cfg")
    coords_er = _hairball_or_null_layout(er_sem, order, rng, kind="er")
    coords_cfg = _hairball_or_null_layout(cfg_sem, order, rng, kind="cfg")

    # Frequency map for top specific paper keywords
    kw_freq = Counter(w for p in papers for w in p["keywords"])

    nodes_payload = []
    for i, p in enumerate(papers):
        pid = p["paper_id"]
        spec_kws = [
            clean(w[:36])
            for w in sorted(p["keywords"], key=lambda w: (kw_freq[w], len(w), w))[:3]
        ]
        zk, pk, rk = ga_kw[pid]
        zs, ps, rs = ga_sem[pid]
        nodes_payload.append(
            {
                "id": pid,
                "t": clean(re.sub(r"\s+", " ", p["title"]).strip()),
                "y": p["year"],
                "kw": spec_kws,
                "ck": int(kw_lbl[i]) if int(kw_lbl[i]) < 10 else 10,
                "cs": int(sem_lbl[i]) if int(sem_lbl[i]) < 15 else 15,
                "cclr": int(clr_lbl[i]) if int(clr_lbl[i]) < n_clr_nt else n_clr_nt,
                "cmut": int(mut_lbl[i]) if int(mut_lbl[i]) < min(n_mut_nt, 18) else min(n_mut_nt, 18),
                "dk": int(kw_graph.degree(pid)),
                "ds": int(sem_graph.degree(pid)),
                "dclr": int(clr_graph.degree(pid)),
                "dmut": int(mut_graph.degree(pid)),
                "dcos": int(cos_graph.degree(pid)),
                "prk": _r(kw_base["scores"]["pagerank"][pid] * 10000, 2),
                "prs": _r(sem_base["scores"]["pagerank"][pid] * 10000, 2),
                "btk": _r(kw_ext["scores"]["betweenness_exact"][pid] * 10000, 2),
                "bts": _r(sem_ext["scores"]["betweenness_exact"][pid] * 10000, 2),
                "egk": _r(kw_ext["scores"]["eigenvector_lcc"][pid] * 1000, 2),
                "egs": _r(sem_ext["scores"]["eigenvector_lcc"][pid] * 1000, 2),
                "mpr01": _r(mpr_maps["0.1"][pid] * 10000, 2),
                "mpr1": _r(mpr_maps["1.0"][pid] * 10000, 2),
                "mpr10": _r(mpr_maps["10.0"][pid] * 10000, 2),
                "pnorm": _r(p_norm_arr[i], 3),
                "zk": _r(zk, 2),
                "pk": _r(pk, 3),
                "rk": rk,
                "zs": _r(zs, 2),
                "ps": _r(ps, 3),
                "rs": rs,
                "xk": _r(coords_kw[i, 0], 4),
                "yk": _r(coords_kw[i, 1], 4),
                "xs": _r(coords_sem[i, 0], 4),
                "ys": _r(coords_sem[i, 1], 4),
                "xclr": _r(coords_clr[i, 0], 4),
                "yclr": _r(coords_clr[i, 1], 4),
                "xmut": _r(coords_mut[i, 0], 4),
                "ymut": _r(coords_mut[i, 1], 4),
                "xcos": _r(coords_cos[i, 0], 4),
                "ycos": _r(coords_cos[i, 1], 4),
                "xer": _r(coords_er[i, 0], 4),
                "yer": _r(coords_er[i, 1], 4),
                "xcfg": _r(coords_cfg[i, 0], 4),
                "ycfg": _r(coords_cfg[i, 1], 4),
            }
        )

    # Shared edges between cleaned G_kw and G_sem
    kw_edge_set = {
        (order[u], order[v]) if order[u] < order[v] else (order[v], order[u])
        for u, v in kw_graph.edges()
    }
    sem_edge_set = {
        (order[u], order[v]) if order[u] < order[v] else (order[v], order[u])
        for u, v in sem_graph.edges()
    }
    shared_all = sorted([a, b] for a, b in (kw_edge_set & sem_edge_set))

    edges_payload = {
        "keyword": _backbone_edges(kw_graph, order, 3600),
        "semantic": _backbone_edges(sem_graph, order, 3600),
        "shared": shared_all[:3600],
        "clr": _backbone_edges(clr_graph, order, 3600),
        "mutual": _backbone_edges(mut_graph, order, 3400),
        "cosine85": _sample_edges(cos_graph, order, 5000, rng),
        "er_sem": _sample_edges(er_sem, order, 2800, rng),
        "cfg_sem": _sample_edges(cfg_sem, order, 2800, rng),
        "er_kw": _sample_edges(er_kw, order, 3200, rng),
        "cfg_kw": _sample_edges(cfg_kw, order, 3200, rng),
    }

    print("[5/5] Assembling bipartite, multiplex ego, subfield drilldowns, and chart metadata...")
    bipartite_demo = build_bipartite_demo(papers_raw)
    multiplex_ego = build_multiplex_ego_demos(
        papers, kw_graph, sem_graph, kw_lbl, sem_lbl, order, p_norm_map, mpr_maps
    )
    subfields = build_subfields_drilldown(papers, sem_graph, sem_ordered, ext, rng)

    # Prepare diagonal-ordered confusion matrix + Sankey links
    kw_meta_10 = ext["step4_communities_and_topics"]["keyword"]["nontrivial_communities"][:10]
    sem_meta_12 = ext["step4_communities_and_topics"]["semantic"]["nontrivial_communities"][:12]
    kw_short_names = [clean(f"{m['ctfidf_terms'][0]}/{m['ctfidf_terms'][1]} (KW#{m['community']})") for m in kw_meta_10]
    sem_short_names = [clean(f"{m['ctfidf_terms'][0]}/{m['ctfidf_terms'][1]} (S#{m['community']})") for m in sem_meta_12]

    diag_counts = raw_counts[np.ix_(row_ord, col_ord)].astype(int).tolist()
    diag_kw_labels = [kw_short_names[i] for i in row_ord]
    diag_sem_labels = [sem_short_names[j] for j in col_ord]
    sankey_links = []
    for r_i, kw_name in enumerate(diag_kw_labels):
        for c_j, sem_name in enumerate(diag_sem_labels):
            val = diag_counts[r_i][c_j]
            if val >= 10:
                sankey_links.append({"source": kw_name, "target": sem_name, "value": val})

    # All-15 semantic tracks with unified 2020-2023 vs 2024-2026 shift
    shifts_by_c = {r["community"]: r for r in ext["step5_temporal_upgraded"]["semantic_track_shifts"]}
    sem_tracks_15 = []
    for m in ext["step4_communities_and_topics"]["semantic"]["nontrivial_communities"]:
        sh = shifts_by_c[m["community"]]
        sem_tracks_15.append(
            {
                "id": m["community"],
                "size": m["size"],
                "cos": _r(m["mean_centroid_cosine"], 3),
                "terms": clean(", ".join(m["ctfidf_terms"][:4])),
                "short": clean(f"S#{m['community']}: {m['ctfidf_terms'][0]}, {m['ctfidf_terms'][1]}"),
                "proto": short_title(m["prototype_papers"][0]["title"], 54),
                "early": sh["early_count"],
                "late": sh["late_count"],
                "delta_pp": sh["delta_pp"],
            }
        )

    kw_tracks_10 = [
        {
            "id": m["community"],
            "size": m["size"],
            "terms": clean(", ".join(m["ctfidf_terms"][:4])),
            "short": clean(f"KW#{m['community']}: {m['ctfidf_terms'][0]}, {m['ctfidf_terms'][1]}"),
        }
        for m in kw_meta_10
    ]

    # Sampled weight-vs-degree binned summary for Slide 7 ECharts visual
    def _weight_vs_deg_bins(graph: nx.Graph) -> list[list[float]]:
        pts = []
        for u in graph:
            d = graph.degree(u)
            if d > 0:
                s = graph.degree(u, weight="weight")
                pts.append((d, s / d))
        pts.sort()
        if not pts:
            return []
        bins = np.array_split(pts, 18)
        return [[round(float(np.mean([p[0] for p in b])), 1), round(float(np.mean([p[1] for p in b])), 4)] for b in bins if len(b)]

    meta = {
        "n": len(papers),
        "generated": time.strftime("%Y-%m-%d"),
        "corpus": {
            "raw_records": corpus_sum["raw_records"],
            "n_papers": corpus_sum["n_papers"],
            "duplicates_dropped": corpus_sum["n_duplicates_dropped"],
            "empty_abstracts": corpus_sum["empty_abstracts"],
            "vocab_raw": ext["step1_data_and_graphs"]["keyword_cleaning_diff"]["raw"]["vocabulary"],
            "vocab_clean": corpus_sum["keyword_vocabulary"],
            "mean_kw": corpus_sum["mean_keywords_per_paper"],
            "synonyms_mapped": corpus_sum["synonyms_mapped"],
            "stopwords_dropped": corpus_sum["stopwords_dropped"],
            "edges_raw": ext["step1_data_and_graphs"]["keyword_cleaning_diff"]["raw"]["n_edges"],
            "edges_clean": ext["step1_data_and_graphs"]["keyword_cleaning_diff"]["cleaned"]["n_edges"],
            "year_counts": corpus_sum["year_counts"],
            "top_keywords": corpus_sum["top_20_keywords"][:8],
            "bipartite": ext["step1_data_and_graphs"]["bipartite_keyword_stats"],
        },
        "construction": {
            "keyword": ext["step1_data_and_graphs"]["keyword_threshold_sensitivity"],
            "semantic": ext["step1_data_and_graphs"]["semantic_construction_comparison"],
            "knn_sweep": read_json("sensitivity_knn.json")["rows"],
        },
        "topology": {
            "keyword": {
                **net_metrics["layers"]["keyword"]["structure"],
                "weighted": ext["step1_data_and_graphs"]["edge_weight_and_strength"]["keyword"],
                "spectral": ext["step2_topology_and_spectral"]["keyword"]["spectral_and_weighted_paths"],
                "kcore": {
                    "max_k": ext["step2_topology_and_spectral"]["keyword"]["rich_club_and_kcore"]["max_k_core"],
                    "size": ext["step2_topology_and_spectral"]["keyword"]["rich_club_and_kcore"]["max_core_size"],
                },
                "q_mean": comms_json["layers"]["keyword"]["weighted"]["q_mean"],
                "q_std": comms_json["layers"]["keyword"]["weighted"]["q_std"],
                "nmi_stab": comms_json["layers"]["keyword"]["weighted"]["mean_pairwise_nmi"],
                "weight_bins": _weight_vs_deg_bins(kw_graph),
            },
            "semantic": {
                **net_metrics["layers"]["semantic"]["structure"],
                "weighted": ext["step1_data_and_graphs"]["edge_weight_and_strength"]["semantic"],
                "spectral": ext["step2_topology_and_spectral"]["semantic"]["spectral_and_weighted_paths"],
                "kcore": {
                    "max_k": ext["step2_topology_and_spectral"]["semantic"]["rich_club_and_kcore"]["max_k_core"],
                    "size": ext["step2_topology_and_spectral"]["semantic"]["rich_club_and_kcore"]["max_core_size"],
                },
                "q_mean": comms_json["layers"]["semantic"]["weighted"]["q_mean"],
                "q_std": comms_json["layers"]["semantic"]["weighted"]["q_std"],
                "nmi_stab": comms_json["layers"]["semantic"]["weighted"]["mean_pairwise_nmi"],
                "weight_bins": _weight_vs_deg_bins(sem_graph),
            },
        },
        "degree_diagnostics": {
            "keyword": {
                "ccdf": ext["step2_topology_and_spectral"]["keyword"]["degree_distribution"]["ccdf"],
                "lr": ext["step2_topology_and_spectral"]["keyword"]["degree_distribution"]["tail_lr_tests"],
                "knn_of_k": ext["step2_topology_and_spectral"]["keyword"]["degree_dependent"]["knn_of_k"],
                "c_of_k": ext["step2_topology_and_spectral"]["keyword"]["degree_dependent"]["c_of_k"],
                "rich_club": ext["step2_topology_and_spectral"]["keyword"]["rich_club_and_kcore"]["rich_club"],
            },
            "semantic": {
                "ccdf": ext["step2_topology_and_spectral"]["semantic"]["degree_distribution"]["ccdf"],
                "lr": ext["step2_topology_and_spectral"]["semantic"]["degree_distribution"]["tail_lr_tests"],
                "knn_of_k": ext["step2_topology_and_spectral"]["semantic"]["degree_dependent"]["knn_of_k"],
                "c_of_k": ext["step2_topology_and_spectral"]["semantic"]["degree_dependent"]["c_of_k"],
                "rich_club": ext["step2_topology_and_spectral"]["semantic"]["rich_club_and_kcore"]["rich_club"],
            },
        },
        "nulls": {
            "keyword": net_metrics["layers"]["keyword"]["null_models"],
            "semantic": net_metrics["layers"]["semantic"]["null_models"],
        },
        "tracks": {
            "keyword_10": kw_tracks_10,
            "semantic_15": sem_tracks_15,
            "method_checks": {
                "keyword": ext["step4_communities_and_topics"]["keyword"]["method_comparison"],
                "semantic": ext["step4_communities_and_topics"]["semantic"]["method_comparison"],
            },
            "res_sweep": {
                "keyword": ext["step4_communities_and_topics"]["keyword"]["resolution_sweep"],
                "semantic": ext["step4_communities_and_topics"]["semantic"]["resolution_sweep"],
            },
            "overlap": {
                "keyword": ext["step4_communities_and_topics"]["keyword"]["overlapping_papers"],
                "semantic": ext["step4_communities_and_topics"]["semantic"]["overlapping_papers"],
            },
        },
        "cross_layer": {
            **cross_json,
            "diag_kw_labels": diag_kw_labels,
            "diag_sem_labels": diag_sem_labels,
            "diag_counts": diag_counts,
            "sankey_links": sankey_links,
        },
        "centrality_and_roles": {
            "keyword": {
                "spearman": ext["step3_centrality_and_multilayer"]["keyword"]["spearman_matrix"],
                "freeman": ext["step3_centrality_and_multilayer"]["keyword"]["freeman_centralization"],
                "articulation_points": ext["step3_centrality_and_multilayer"]["keyword"]["n_articulation_points"],
                "bridges": ext["step3_centrality_and_multilayer"]["keyword"]["n_bridges"],
                "role_counts": ext["step3_centrality_and_multilayer"]["keyword"]["node_roles"]["counts"],
                "top_connector_hubs": ext["step3_centrality_and_multilayer"]["keyword"]["node_roles"]["top_connector_hubs"][:3],
            },
            "semantic": {
                "spearman": ext["step3_centrality_and_multilayer"]["semantic"]["spearman_matrix"],
                "freeman": ext["step3_centrality_and_multilayer"]["semantic"]["freeman_centralization"],
                "articulation_points": ext["step3_centrality_and_multilayer"]["semantic"]["n_articulation_points"],
                "bridges": ext["step3_centrality_and_multilayer"]["semantic"]["n_bridges"],
                "role_counts": ext["step3_centrality_and_multilayer"]["semantic"]["node_roles"]["counts"],
                "top_provincial_hubs": ext["step3_centrality_and_multilayer"]["semantic"]["node_roles"]["top_provincial_hubs"][:3],
            },
            "multilayer": ext["step3_centrality_and_multilayer"]["multilayer_kivela"],
        },
        "rq3": {
            "yearly_full": t_yearly["years"],
            "yearly_size_matched": t_yearly["size_matched_metrics"],
            "yearly_er_ratios": t_yearly["er_ratios"],
            "rolling_2yr": ext["step5_temporal_upgraded"]["rolling_2yr_semantic_knn"],
            "controls": {
                "keyword": {
                    "retention": t_cent["papers"]["random_start_control"]["keyword"]["retention"],
                    "kw_shift": t_cent["keywords"]["layers"]["keyword"]["mean_abs_change"],
                    "kw_share_rho": t_cent["keywords"]["layers"]["keyword"]["spearman_change_vs_share_change"],
                    "communities": t_comm["layers"]["keyword"]["structure"],
                },
                "semantic": {
                    "retention": t_cent["papers"]["random_start_control"]["semantic"]["retention"],
                    "kw_shift": t_cent["keywords"]["layers"]["semantic"]["mean_abs_change"],
                    "kw_share_rho": t_cent["keywords"]["layers"]["semantic"]["spearman_change_vs_share_change"],
                    "communities": t_comm["layers"]["semantic"]["structure"],
                },
                "kw_vs_sem_rho": t_cent["keywords"]["spearman_keyword_vs_semantic_change"],
                "class_imbalance_sem": t_cent["keywords"]["layers"]["semantic"]["keywords"].get("class imbalance"),
                "max_abs_z_sem": t_cent["keywords"]["layers"]["semantic"]["max_abs_z"],
            },
            "community_trends": [
                {"name": "Wireless/Optical (G_kw)", "layer": "G_kw", "early": 179, "late": 112, "late_pct": 38.5, "ratio": 0.69, "p": 0.012},
                {"name": "Wireless/Optical (G_sem)", "layer": "G_sem", "early": 139, "late": 61, "late_pct": 30.5, "ratio": 0.49, "p": 8.6e-6},
                {"name": "Turkish NLP, LLMs (G_kw)", "layer": "G_kw", "early": 101, "late": 153, "late_pct": 60.2, "ratio": 1.68, "p": 2.5e-4},
                {"name": "Turkish NLP, LLMs (G_sem)", "layer": "G_sem", "early": 109, "late": 130, "late_pct": 54.4, "ratio": 1.32, "p": 0.357},
            ],
            "keywords_emerging": t_kw["emerging"][:6],
            "keywords_declining": t_kw["declining"][:6],
            "keywords_significant": [r for r in t_kw["keywords"] if r["significant"]],
            "drift_yearly": ext["step5_temporal_upgraded"]["embedding_drift_and_novelty"],
            "cross_track_drift": ext["step5_temporal_upgraded"]["cross_track_drift_alignment"],
            "mccreery_markers": ext["step5_temporal_upgraded"]["mccreery_naser_2026_markers"],
        },
    }

    payload = {
        "meta": meta,
        "nodes": nodes_payload,
        "edges": edges_payload,
        "bipartite_demo": bipartite_demo,
        "multiplex_ego": multiplex_ego,
        "subfields": subfields,
    }
    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    RESULTS.mkdir(parents=True, exist_ok=True)
    PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS / "viz_data.json").write_text(serialized, encoding="utf-8")
    (PUBLIC_DIR / "viz_data.json").write_text(serialized, encoding="utf-8")
    size_kb = len(serialized.encode("utf-8")) / 1024
    print(f"Done in {time.perf_counter() - t0:.1f}s! Wrote viz_data.json ({size_kb:.0f} KiB) to results/ and presentation/public/")


if __name__ == "__main__":
    main()
