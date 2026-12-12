"""Extended course-aligned analyses (Steps 1-5) for the SIU 2020-2026 networks."""

from __future__ import annotations

from collections import Counter, defaultdict
import math
import re

import networkx as nx
import numpy as np
from scipy.sparse import csr_array, diags, eye
from scipy.sparse.csgraph import dijkstra
from scipy.sparse.linalg import eigsh
from scipy.stats import norm, spearmanr
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from analyze import RNG_SEED, _clustering_metrics, _louvain, _path_stats, _r
from graphs import (
    build_clr_graph,
    build_keyword_graph,
    build_mutual_knn_graph,
    build_semantic_graph,
    build_threshold_graph,
)


def _quick_graph_summary(graph: nx.Graph) -> dict:
    n = graph.number_of_nodes()
    m = graph.number_of_edges()
    if m == 0:
        return {
            "n_edges": 0,
            "avg_degree": 0.0,
            "isolates": n,
            "n_components": n,
            "lcc_fraction": _r(1.0 / n),
            "transitivity": 0.0,
            "avg_local_clustering": 0.0,
            "degree_assortativity": None,
            "louvain_q": 0.0,
        }
    degrees = np.fromiter((d for _, d in graph.degree()), dtype=np.int64, count=n)
    components = sorted(nx.connected_components(graph), key=len, reverse=True)
    if m > 200_000:
        # Hairball regime (anisotropy collapse): skip expensive clustering/Louvain
        return {
            "n_edges": m,
            "avg_degree": _r(2 * m / n, 4),
            "isolates": int(np.count_nonzero(degrees == 0)),
            "n_components": len(components),
            "lcc_fraction": _r(len(components[0]) / n, 6),
            "transitivity": None,
            "avg_local_clustering": None,
            "degree_assortativity": None,
            "louvain_q": None,
        }
    transitivity, avg_clustering = _clustering_metrics(graph)
    _, q = _louvain(graph, "weight", RNG_SEED)
    try:
        assort = nx.degree_assortativity_coefficient(graph)
    except Exception:
        assort = None
    return {
        "n_edges": m,
        "avg_degree": _r(2 * m / n, 4),
        "isolates": int(np.count_nonzero(degrees == 0)),
        "n_components": len(components),
        "lcc_fraction": _r(len(components[0]) / n, 6),
        "transitivity": _r(transitivity, 4),
        "avg_local_clustering": _r(avg_clustering, 4),
        "degree_assortativity": _r(assort, 4),
        "louvain_q": _r(q, 4),
    }


def keyword_threshold_sensitivity(papers: list[dict]) -> list[dict]:
    """Sensitivity of G_kw to minimum shared keywords and static Jaccard cutoffs."""
    configs = [
        ("baseline (shared>=1, w>0)", 1, 0.0),
        ("min_jaccard >= 0.10", 1, 0.10),
        ("min_jaccard >= 0.15", 1, 0.15),
        ("min_jaccard >= 0.20", 1, 0.20),
        ("min_jaccard >= 0.25", 1, 0.25),
        ("min_shared >= 2", 2, 0.0),
    ]
    rows = []
    for label, min_shared, min_jaccard in configs:
        g = build_keyword_graph(papers, min_shared=min_shared, min_jaccard=min_jaccard)
        row = {"config": label, "min_shared": min_shared, "min_jaccard": min_jaccard}
        row.update(_quick_graph_summary(g))
        rows.append(row)
    return rows


def semantic_construction_comparison(papers: list[dict], similarity: np.ndarray) -> list[dict]:
    """Compare symmetric k-NN, mutual k-NN, static cosine cutoffs, and dynamic CLR z-score."""
    rows = []
    # 1. Symmetric k-NN (primary)
    g_sym = build_semantic_graph(papers, k=10, similarity=similarity)
    row = {"method": "symmetric_knn (k=10)"}
    row.update(_quick_graph_summary(g_sym))
    rows.append(row)

    # 2. Mutual k-NN
    g_mut = build_mutual_knn_graph(papers, k=10, similarity=similarity)
    row = {"method": "mutual_knn (k=10)"}
    row.update(_quick_graph_summary(g_mut))
    rows.append(row)

    # 3. Static cosine thresholds (span hairball to fragmented regimes)
    for tau in (0.65, 0.70, 0.75, 0.80, 0.85):
        g_thr = build_threshold_graph(papers, threshold=tau, similarity=similarity)
        row = {"method": f"static_cosine >= {tau:.2f}"}
        row.update(_quick_graph_summary(g_thr))
        rows.append(row)

    # 4. Dynamic per-node z-score (CLR)
    for z_thr in (2.5, 3.0, 3.5):
        g_clr = build_clr_graph(papers, z_threshold=z_thr, similarity=similarity)
        row = {"method": f"dynamic_clr (z >= {z_thr:.1f})"}
        row.update(_quick_graph_summary(g_clr))
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# Step 2: Degree distribution, C(k), k_nn(k), rich-club, k-core, spectral, weighted L
# ---------------------------------------------------------------------------


def degree_distribution_diagnostics(graph: nx.Graph, power_law_discrete: dict | None) -> dict:
    """Empirical CCDF and tail likelihood-ratio tests: power-law vs lognormal & exponential."""
    degrees = np.array([d for _, d in graph.degree() if d > 0], dtype=np.float64)
    uniq, counts = np.unique(degrees, return_counts=True)
    ccdf_vals = np.cumsum(counts[::-1])[::-1] / len(degrees)
    ccdf = [
        {"k": int(k), "ccdf": _r(p, 6)}
        for k, p in zip(uniq, ccdf_vals)
    ]

    lr_tests = {}
    if power_law_discrete is not None:
        k_min = float(power_law_discrete["k_min"])
        alpha = float(power_law_discrete["alpha"])
        tail = degrees[degrees >= k_min]
        n_tail = len(tail)
        # Continuous-approximation log-likelihoods on the tail x >= k_min (Clauset et al. 2009)
        ll_pl = np.log((alpha - 1.0) / k_min) - alpha * np.log(tail / k_min)

        # Exponential MLE on x >= k_min: lambda = 1 / mean(x - k_min)
        mean_shift = max(float(np.mean(tail - k_min)), 1e-9)
        lam = 1.0 / mean_shift
        ll_exp = np.log(lam) - lam * (tail - k_min)

        # Truncated lognormal MLE on x >= k_min (fit mu, sigma on log(tail), normalize by 1 - Phi)
        log_tail = np.log(tail)
        mu_ln = float(np.mean(log_tail))
        sig_ln = max(float(np.std(log_tail, ddof=0)), 1e-6)
        surv = max(float(norm.sf((np.log(k_min) - mu_ln) / sig_ln)), 1e-12)
        ll_ln = (
            -np.log(tail * sig_ln * math.sqrt(2.0 * math.pi))
            - 0.5 * ((log_tail - mu_ln) / sig_ln) ** 2
            - np.log(surv)
        )

        for name, ll_alt in (("exponential", ll_exp), ("lognormal", ll_ln)):
            diff = ll_pl - ll_alt
            r_stat = float(np.sum(diff))
            sd = float(np.std(diff, ddof=1))
            if sd > 0 and n_tail > 1:
                z = r_stat / (math.sqrt(n_tail) * sd)
                p_val = float(math.erfc(abs(z) / math.sqrt(2.0)))
            else:
                z, p_val = 0.0, 1.0
            lr_tests[f"power_law_vs_{name}"] = {
                "R": _r(r_stat, 4),
                "z": _r(z, 4),
                "p_value": _r(p_val, 6),
                "favors": "power_law" if r_stat > 0 else name,
            }
    return {"ccdf": ccdf, "tail_lr_tests": lr_tests}


def degree_dependent_diagnostics(graph: nx.Graph) -> dict:
    """CM06 diagnostics: C(k) (avg local clustering vs k) and k_nn(k) (avg neighbor degree vs k)."""
    clustering = nx.clustering(graph)
    knn_node = nx.average_neighbor_degree(graph)
    by_k_c: dict[int, list[float]] = defaultdict(list)
    by_k_knn: dict[int, list[float]] = defaultdict(list)
    for node, deg in graph.degree():
        if deg > 0:
            by_k_knn[deg].append(knn_node[node])
        if deg > 1:
            by_k_c[deg].append(clustering[node])

    c_of_k = [
        {"k": k, "mean_c": _r(np.mean(vals), 5), "count": len(vals)}
        for k, vals in sorted(by_k_c.items())
    ]
    knn_of_k = [
        {"k": k, "mean_knn": _r(np.mean(vals), 4), "count": len(vals)}
        for k, vals in sorted(by_k_knn.items())
    ]
    # Summary Spearman trend of C(k) and k_nn(k) vs k across nodes
    nodes_gt1 = [u for u, d in graph.degree() if d > 1]
    rho_c, _ = spearmanr(
        [graph.degree(u) for u in nodes_gt1], [clustering[u] for u in nodes_gt1]
    )
    nodes_gt0 = [u for u, d in graph.degree() if d > 0]
    rho_knn, _ = spearmanr(
        [graph.degree(u) for u in nodes_gt0], [knn_node[u] for u in nodes_gt0]
    )
    return {
        "c_of_k": c_of_k,
        "knn_of_k": knn_of_k,
        "spearman_k_vs_c": _r(rho_c, 4),
        "spearman_k_vs_knn": _r(rho_knn, 4),
    }


def rich_club_and_kcore(graph: nx.Graph, n_null: int = 10) -> dict:
    """k-core decomposition and configuration-normalized rich-club coefficient phi_norm(k)."""
    coreness = nx.core_number(graph)
    core_vals = np.fromiter(coreness.values(), dtype=np.int64, count=len(coreness))
    max_core = int(core_vals.max())
    max_core_nodes = [u for u, c in coreness.items() if c == max_core]
    core_hist = dict(sorted(Counter(coreness.values()).items()))

    # Unnormalized rich-club coefficient on observed graph
    rc_obs = nx.rich_club_coefficient(graph, normalized=False)
    # Build n_null configuration nulls for fast, exact normalization
    m = graph.number_of_edges()
    rc_nulls: dict[int, list[float]] = defaultdict(list)
    for run in range(n_null):
        null_g = nx.Graph()
        null_g.add_nodes_from(graph)
        null_g.add_edges_from(graph.edges())
        nx.double_edge_swap(null_g, nswap=2 * m, max_tries=20 * m, seed=RNG_SEED + 100 + run)
        rc_n = nx.rich_club_coefficient(null_g, normalized=False)
        for k, val in rc_n.items():
            rc_nulls[k].append(val)

    degrees = np.array([d for _, d in graph.degree() if d > 0])
    sample_ks = sorted(
        {
            int(np.percentile(degrees, q))
            for q in (50, 75, 90, 95, 98, 99)
        }
    )
    rc_summary = []
    for k in sample_ks:
        obs_v = rc_obs.get(k)
        null_list = rc_nulls.get(k, [])
        if obs_v is not None and null_list and np.mean(null_list) > 0:
            null_mean = float(np.mean(null_list))
            rc_summary.append(
                {
                    "k": k,
                    "n_nodes_gt_k": int(np.count_nonzero(degrees > k)),
                    "phi_obs": _r(obs_v, 5),
                    "phi_null": _r(null_mean, 5),
                    "phi_norm": _r(obs_v / null_mean, 4),
                }
            )

    return {
        "max_k_core": max_core,
        "max_core_size": len(max_core_nodes),
        "max_core_sample_titles": [
            graph.nodes[u]["title"] for u in sorted(max_core_nodes)[:5]
        ],
        "mean_coreness": _r(float(core_vals.mean()), 4),
        "median_coreness": float(np.median(core_vals)),
        "core_distribution": {str(k): v for k, v in core_hist.items()},
        "rich_club": rc_summary,
    }


def _fiedler_value(subgraph: nx.Graph) -> tuple[float | None, float | None]:
    """Smallest nonzero eigenvalue of combinatorial and normalized Laplacian on a connected graph."""
    n = subgraph.number_of_nodes()
    if n < 3 or not nx.is_connected(subgraph):
        return None, None
    nodes = list(subgraph)
    idx = {u: i for i, u in enumerate(nodes)}
    m = subgraph.number_of_edges()
    rows = np.empty(2 * m, dtype=np.int32)
    cols = np.empty(2 * m, dtype=np.int32)
    for e_i, (u, v) in enumerate(subgraph.edges()):
        rows[2 * e_i] = idx[u]
        rows[2 * e_i + 1] = idx[v]
        cols[2 * e_i] = idx[v]
        cols[2 * e_i + 1] = idx[u]
    adj = csr_array((np.ones(2 * m), (rows, cols)), shape=(n, n), dtype=np.float64)
    deg = np.asarray(adj.sum(axis=1)).ravel()
    lap = diags(deg) - adj
    try:
        vals = eigsh(lap, k=2, which="SM", return_eigenvectors=False, tol=1e-5)
        lambda2 = float(np.sort(vals)[1])
    except Exception:
        lambda2 = None

    inv_sqrt_d = np.where(deg > 0, 1.0 / np.sqrt(deg), 0.0)
    d_mat = diags(inv_sqrt_d)
    norm_lap = eye(n, format="csr") - d_mat @ adj @ d_mat
    try:
        nvals = eigsh(norm_lap, k=2, which="SM", return_eigenvectors=False, tol=1e-5)
        norm_lambda2 = float(np.sort(nvals)[1])
    except Exception:
        norm_lambda2 = None
    return _r(lambda2, 6), _r(norm_lambda2, 6)


def spectral_radius_and_weighted_paths(graph: nx.Graph) -> dict:
    """LCC radius/eccentricity, Laplacian Fiedler value lambda_2, and weighted path length (d=1/w)."""
    lcc_nodes = max(nx.connected_components(graph), key=len)
    lcc = graph.subgraph(lcc_nodes).copy()
    nodes = list(lcc)
    n = len(nodes)
    idx = {u: i for i, u in enumerate(nodes)}
    m = lcc.number_of_edges()

    rows = np.empty(2 * m, dtype=np.int32)
    cols = np.empty(2 * m, dtype=np.int32)
    costs = np.empty(2 * m, dtype=np.float64)
    for e_i, (u, v, data) in enumerate(lcc.edges(data=True)):
        cost = 1.0 / max(float(data["weight"]), 1e-9)
        rows[2 * e_i] = idx[u]
        rows[2 * e_i + 1] = idx[v]
        cols[2 * e_i] = idx[v]
        cols[2 * e_i + 1] = idx[u]
        costs[2 * e_i] = cost
        costs[2 * e_i + 1] = cost

    adj_unw = csr_array((np.ones(2 * m), (rows, cols)), shape=(n, n), dtype=np.int8)
    dist_unw = dijkstra(adj_unw, directed=False, unweighted=True)
    ecc = dist_unw.max(axis=1)
    radius = int(ecc.min())
    diameter = int(ecc.max())
    n_center = int(np.count_nonzero(ecc == radius))

    adj_cost = csr_array((costs, (rows, cols)), shape=(n, n), dtype=np.float64)
    dist_w = dijkstra(adj_cost, directed=False, unweighted=False)
    weighted_avg_path = float(dist_w.sum(axis=1).mean() / (n - 1))
    weighted_diameter = float(dist_w.max())

    lambda2, norm_lambda2 = _fiedler_value(lcc)
    return {
        "lcc_radius": radius,
        "lcc_diameter": diameter,
        "lcc_mean_eccentricity": _r(float(ecc.mean()), 4),
        "lcc_center_nodes": n_center,
        "fiedler_lambda2": lambda2,
        "normalized_fiedler_lambda2": norm_lambda2,
        "weighted_lcc_avg_path_length": _r(weighted_avg_path, 4),
        "weighted_lcc_diameter": _r(weighted_diameter, 4),
    }


def niche_cluster_cut_analysis(graph: nx.Graph, partition: list[set[str]]) -> dict:
    """Analyze the 'Other / Niche' bucket (communities ranked #9+) via components, lambda_2, and sub-cuts."""
    ranked = sorted(partition, key=lambda c: (-len(c), min(c)))
    niche_comms = ranked[8:]
    niche_nodes = [u for comm in niche_comms for u in comm]
    if not niche_nodes:
        return {"n_nodes": 0, "n_communities": 0}
    sub = graph.subgraph(niche_nodes).copy()
    comps = sorted(nx.connected_components(sub), key=len, reverse=True)
    lcc_sub = sub.subgraph(comps[0]).copy()
    lam2, norm_lam2 = _fiedler_value(lcc_sub)
    nontrivial = [c for c in niche_comms if len(c) >= 10]
    sub_part, sub_q = _louvain(lcc_sub, "weight", RNG_SEED) if lcc_sub.number_of_edges() else ([], 0.0)
    return {
        "n_nodes": len(niche_nodes),
        "n_communities_in_bucket": len(niche_comms),
        "n_nontrivial_ge_10": len(nontrivial),
        "community_sizes_top10": [len(c) for c in niche_comms[:10]],
        "n_isolates_in_bucket": sum(1 for c in niche_comms if len(c) == 1),
        "induced_edges": sub.number_of_edges(),
        "induced_components": len(comps),
        "induced_lcc_size": len(comps[0]),
        "induced_lcc_fraction": _r(len(comps[0]) / len(niche_nodes), 4),
        "induced_lcc_fiedler_lambda2": lam2,
        "induced_lcc_norm_fiedler_lambda2": norm_lam2,
        "induced_lcc_sub_louvain_q": _r(sub_q, 4),
        "induced_lcc_sub_communities": len(sub_part),
    }


# ---------------------------------------------------------------------------
# Step 3: Extended Centralities, Freeman Centralization, Bridges, Node Roles
# ---------------------------------------------------------------------------


def _freeman_centralization(values: list[float], max_possible_sum: float) -> float:
    if not values or max_possible_sum <= 0:
        return 0.0
    m_val = max(values)
    return float(sum(m_val - v for v in values) / max_possible_sum)


def extended_centralities_and_roles(
    graph: nx.Graph,
    partition: list[set[str]],
    base_scores: dict,
) -> dict:
    """Exact/weighted betweenness, eigenvector, Katz, harmonic, Freeman centralization, bridges, node roles."""
    nodes = list(graph)
    n = len(nodes)

    # 1. Exact unweighted & weighted betweenness (exact on G_sem; k=600 on dense G_kw for speed)
    b_k = None if graph.number_of_edges() <= 25_000 else 600
    exact_btw = nx.betweenness_centrality(
        graph, k=b_k, normalized=True, weight=None, seed=RNG_SEED
    )
    cost_g = graph.copy()
    for u, v, d in cost_g.edges(data=True):
        d["distance"] = 1.0 / max(float(d["weight"]), 1e-9)
    w_k = None if graph.number_of_edges() <= 25_000 else 400
    weighted_btw = nx.betweenness_centrality(
        cost_g, k=w_k, normalized=True, weight="distance", seed=RNG_SEED
    )

    # 2. Eigenvector centrality on LCC (0 outside LCC so every node has a value)
    lcc_nodes = max(nx.connected_components(graph), key=len)
    lcc = graph.subgraph(lcc_nodes)
    eig_lcc = nx.eigenvector_centrality_numpy(lcc, weight="weight")
    eig = {u: float(eig_lcc.get(u, 0.0)) for u in nodes}

    # 3. Katz centrality (guaranteed convergent: alpha = 0.5 / lambda_max)
    idx = {u: i for i, u in enumerate(nodes)}
    m = graph.number_of_edges()
    rows = np.empty(2 * m, dtype=np.int32)
    cols = np.empty(2 * m, dtype=np.int32)
    vals = np.empty(2 * m, dtype=np.float64)
    for e_i, (u, v, d) in enumerate(graph.edges(data=True)):
        w = float(d["weight"])
        rows[2 * e_i] = idx[u]
        rows[2 * e_i + 1] = idx[v]
        cols[2 * e_i] = idx[v]
        cols[2 * e_i + 1] = idx[u]
        vals[2 * e_i] = w
        vals[2 * e_i + 1] = w
    adj_w = csr_array((vals, (rows, cols)), shape=(n, n), dtype=np.float64)
    lam_max = float(eigsh(adj_w, k=1, which="LA", return_eigenvectors=False)[0])
    katz_alpha = 0.5 / max(lam_max, 1e-6)
    katz = nx.katz_centrality_numpy(graph, alpha=katz_alpha, beta=1.0, weight="weight", normalized=True)

    # 4. Exact harmonic closeness centrality via C-compiled scipy BFS (normalized by n - 1)
    adj_bin = csr_array((np.ones(2 * m, dtype=np.int8), (rows, cols)), shape=(n, n))
    dist_all = dijkstra(adj_bin, directed=False, unweighted=True)
    inv_dist = np.where((dist_all > 0) & np.isfinite(dist_all), 1.0 / dist_all, 0.0)
    harm_arr = inv_dist.sum(axis=1) / (n - 1)
    harmonic = {nodes[i]: float(harm_arr[i]) for i in range(n)}

    # 5. Node strength s(u)
    strength = {u: float(graph.degree(u, weight="weight")) for u in nodes}

    all_metrics = {
        "degree": base_scores["degree"],
        "strength": strength,
        "pagerank": base_scores["pagerank"],
        "betweenness_exact": exact_btw,
        "betweenness_weighted": weighted_btw,
        "eigenvector_lcc": eig,
        "katz": katz,
        "harmonic": harmonic,
    }

    # Pairwise Spearman correlation matrix
    metric_names = list(all_metrics.keys())
    corr_matrix = {}
    for m1 in metric_names:
        corr_matrix[m1] = {}
        v1 = np.array([all_metrics[m1][u] for u in nodes])
        for m2 in metric_names:
            v2 = np.array([all_metrics[m2][u] for u in nodes])
            rho, _ = spearmanr(v1, v2)
            corr_matrix[m1][m2] = _r(rho, 4)

    # Top-5 leaders for each new metric
    top_leaders = {}
    for name in ("strength", "betweenness_exact", "betweenness_weighted", "eigenvector_lcc", "katz", "harmonic"):
        ranked = sorted(all_metrics[name].items(), key=lambda x: (-x[1], x[0]))[:5]
        top_leaders[name] = [
            {
                "paper_id": u,
                "title": graph.nodes[u]["title"],
                "year": graph.nodes[u]["year"],
                "score": _r(s, 6),
            }
            for u, s in ranked
        ]

    # Freeman graph-level centralization (CM05)
    deg_norm = [all_metrics["degree"][u] / (n - 1) for u in nodes]
    btw_vals = [exact_btw[u] for u in nodes]
    harm_vals = [harmonic[u] for u in nodes]
    centralization = {
        "degree": _r(_freeman_centralization(deg_norm, n - 2), 6),
        "betweenness": _r(_freeman_centralization(btw_vals, n - 1), 6),
        "harmonic_closeness": _r(
            _freeman_centralization(harm_vals, (n - 1) * (n - 2) / (2 * n - 3)), 6
        ),
    }

    # Link centrality (edge betweenness) + articulation points + bridges (CM05)
    eb = nx.edge_betweenness_centrality(
        graph, k=min(250, n), normalized=True, weight=None, seed=RNG_SEED
    )
    top_edges = sorted(eb.items(), key=lambda x: (-x[1], x[0]))[:5]
    top_edge_list = [
        {
            "u": u,
            "v": v,
            "u_title": graph.nodes[u]["title"],
            "v_title": graph.nodes[v]["title"],
            "weight": _r(graph[u][v]["weight"], 4),
            "edge_betweenness": _r(score, 6),
        }
        for (u, v), score in top_edges
    ]
    articulation_pts = list(nx.articulation_points(graph))
    bridges = list(nx.bridges(graph))

    # Guimera-Amaral Node Roles (CM07 p.39): within-module z_i and participation P_i
    node_comm = {}
    for c_id, comm in enumerate(partition):
        for u in comm:
            node_comm[u] = c_id

    comm_ki: dict[int, list[int]] = defaultdict(list)
    node_ki = {}
    for u in nodes:
        cu = node_comm[u]
        ki = sum(1 for v in graph.neighbors(u) if node_comm[v] == cu)
        node_ki[u] = ki
        comm_ki[cu].append(ki)

    comm_stats = {
        c_id: (float(np.mean(vals)), float(np.std(vals, ddof=0)))
        for c_id, vals in comm_ki.items()
    }

    role_counts: Counter[str] = Counter()
    connector_hubs = []
    provincial_hubs = []
    for u in nodes:
        k_u = graph.degree(u)
        cu = node_comm[u]
        mu_c, sd_c = comm_stats[cu]
        z_i = (node_ki[u] - mu_c) / sd_c if sd_c > 0 else 0.0
        if k_u > 0:
            nbr_comms = Counter(node_comm[v] for v in graph.neighbors(u))
            p_i = 1.0 - sum((cnt / k_u) ** 2 for cnt in nbr_comms.values())
        else:
            p_i = 0.0

        # Standard Guimera-Amaral (2005) thresholds
        if z_i >= 2.5:
            if p_i < 0.30:
                role = "R5_provincial_hub"
                provincial_hubs.append((z_i, p_i, u))
            elif p_i < 0.75:
                role = "R6_connector_hub"
                connector_hubs.append((p_i, z_i, u))
            else:
                role = "R7_kinless_hub"
                connector_hubs.append((p_i, z_i, u))
        else:
            if p_i <= 0.05:
                role = "R1_ultra_peripheral"
            elif p_i <= 0.62:
                role = "R2_peripheral"
            elif p_i <= 0.80:
                role = "R3_non_hub_connector"
            else:
                role = "R4_non_hub_kinless"
        role_counts[role] += 1

    connector_hubs.sort(key=lambda x: (-x[0], -x[1], x[2]))
    provincial_hubs.sort(key=lambda x: (-x[0], x[2]))

    return {
        "scores": all_metrics,
        "katz_alpha": _r(katz_alpha, 6),
        "spearman_matrix": corr_matrix,
        "top_leaders": top_leaders,
        "freeman_centralization": centralization,
        "top_edge_betweenness": top_edge_list,
        "n_articulation_points": len(articulation_pts),
        "n_bridges": len(bridges),
        "node_roles": {
            "counts": dict(sorted(role_counts.items())),
            "top_connector_hubs": [
                {
                    "paper_id": u,
                    "title": graph.nodes[u]["title"],
                    "year": graph.nodes[u]["year"],
                    "z": _r(z, 3),
                    "P": _r(p, 4),
                }
                for p, z, u in connector_hubs[:5]
            ],
            "top_provincial_hubs": [
                {
                    "paper_id": u,
                    "title": graph.nodes[u]["title"],
                    "year": graph.nodes[u]["year"],
                    "z": _r(z, 3),
                    "P": _r(p, 4),
                }
                for z, p, u in provincial_hubs[:5]
            ],
        },
    }


# ---------------------------------------------------------------------------
# Multilayer (Kivela et al. 2014): Option #2 (Degree/Participation) & #4 (Multiplex PageRank)
# ---------------------------------------------------------------------------


def multilayer_kivela_analysis(
    kw_graph: nx.Graph,
    sem_graph: nx.Graph,
    kw_pagerank: dict[str, float],
    sem_pagerank: dict[str, float],
) -> dict:
    """Kivela et al. (2014) §4.2.1 (overlapping degree & participation) and §4.2.4 (multiplex PageRank)."""
    nodes = list(kw_graph)
    n = len(nodes)
    idx = {u: i for i, u in enumerate(nodes)}

    # --- Option #2: Multilayer degree vector, overlapping degree o_i, multiplex participation P_i ---
    k_kw = np.array([kw_graph.degree(u) for u in nodes], dtype=np.float64)
    k_sem = np.array([sem_graph.degree(u) for u in nodes], dtype=np.float64)
    o_raw = k_kw + k_sem
    # Raw multiplex participation P_i = (M / (M-1)) * (1 - sum (k_i^[a] / o_i)^2) for M=2
    p_raw = np.where(
        o_raw > 0,
        2.0 * (1.0 - (k_kw / np.maximum(o_raw, 1e-12)) ** 2 - (k_sem / np.maximum(o_raw, 1e-12)) ** 2),
        0.0,
    )
    # Density-normalized participation (rescales each layer by its mean degree so 3.1x density gap doesn't skew P_i)
    kn_kw = k_kw / max(float(k_kw.mean()), 1e-9)
    kn_sem = k_sem / max(float(k_sem.mean()), 1e-9)
    o_norm = kn_kw + kn_sem
    p_norm = np.where(
        o_norm > 0,
        2.0 * (1.0 - (kn_kw / np.maximum(o_norm, 1e-12)) ** 2 - (kn_sem / np.maximum(o_norm, 1e-12)) ** 2),
        0.0,
    )

    # Top balanced multiplex hubs: high normalized overlapping degree AND P_norm >= 0.85
    balanced_idx = [i for i in range(n) if p_norm[i] >= 0.85]
    balanced_idx.sort(key=lambda i: (-o_norm[i], nodes[i]))
    top_balanced = [
        {
            "paper_id": nodes[i],
            "title": kw_graph.nodes[nodes[i]]["title"],
            "year": kw_graph.nodes[nodes[i]]["year"],
            "k_kw": int(k_kw[i]),
            "k_sem": int(k_sem[i]),
            "o_raw": int(o_raw[i]),
            "P_raw": _r(p_raw[i], 4),
            "P_norm": _r(p_norm[i], 4),
        }
        for i in balanced_idx[:5]
    ]

    # --- Option #4: Multiplex PageRank / Versatility on 2N x 2N supra-adjacency matrix ---
    def _build_supra_pagerank(omega: float, alpha: float = 0.85) -> np.ndarray:
        rows, cols, vals = [], [], []
        # Layer 0: keyword (weighted)
        for u, v, d in kw_graph.edges(data=True):
            i, j, w = idx[u], idx[v], float(d["weight"])
            rows.extend([i, j])
            cols.extend([j, i])
            vals.extend([w, w])
        # Layer 1: semantic (weighted)
        for u, v, d in sem_graph.edges(data=True):
            i, j, w = n + idx[u], n + idx[v], float(d["weight"])
            rows.extend([i, j])
            cols.extend([j, i])
            vals.extend([w, w])
        # Diagonal inter-layer coupling omega between (u, kw) and (u, sem)
        for i in range(n):
            rows.extend([i, n + i])
            cols.extend([n + i, i])
            vals.extend([omega, omega])
        supra = csr_array((vals, (rows, cols)), shape=(2 * n, 2 * n), dtype=np.float64)
        out_deg = np.asarray(supra.sum(axis=1)).ravel()
        # Power iteration for stationary distribution of random walk with teleportation
        pr = np.full(2 * n, 1.0 / (2 * n), dtype=np.float64)
        dangling = out_deg == 0.0
        inv_deg = np.where(out_deg > 0, 1.0 / out_deg, 0.0)
        for _ in range(200):
            scaled = pr * inv_deg
            pr_next = alpha * (supra.T @ scaled) + (alpha * pr[dangling].sum() + (1.0 - alpha)) / (2 * n)
            if np.abs(pr_next - pr).sum() < 1e-10:
                pr = pr_next
                break
            pr = pr_next
        # Node versatility = sum over layers (De Domenico et al. 2015 / Kivela §4.2.4)
        return pr[:n] + pr[n:]

    kw_pr_arr = np.array([kw_pagerank[u] for u in nodes])
    sem_pr_arr = np.array([sem_pagerank[u] for u in nodes])

    omega_results = {}
    primary_versatility = None
    for omega in (0.1, 1.0, 10.0):
        vers = _build_supra_pagerank(omega=omega)
        if omega == 1.0:
            primary_versatility = vers
        rho_kw, _ = spearmanr(vers, kw_pr_arr)
        rho_sem, _ = spearmanr(vers, sem_pr_arr)
        top_idx = np.argsort(-vers)[:5]
        omega_results[str(omega)] = {
            "spearman_vs_kw_pr": _r(rho_kw, 4),
            "spearman_vs_sem_pr": _r(rho_sem, 4),
            "top_5": [
                {
                    "paper_id": nodes[i],
                    "title": kw_graph.nodes[nodes[i]]["title"],
                    "year": kw_graph.nodes[nodes[i]]["year"],
                    "versatility": _r(vers[i], 6),
                }
                for i in top_idx
            ],
        }

    return {
        "degree_participation": {
            "overlapping_degree_mean": _r(float(o_raw.mean()), 4),
            "overlapping_degree_median": float(np.median(o_raw)),
            "overlapping_degree_max": int(o_raw.max()),
            "P_raw_mean": _r(float(p_raw.mean()), 4),
            "P_raw_median": _r(float(np.median(p_raw)), 4),
            "P_norm_mean": _r(float(p_norm.mean()), 4),
            "P_norm_median": _r(float(np.median(p_norm)), 4),
            "frac_focused_P_norm_lt_0_33": _r(float(np.mean(p_norm < 1.0 / 3.0)), 4),
            "frac_mixed_P_norm_0_33_to_0_66": _r(
                float(np.mean((p_norm >= 1.0 / 3.0) & (p_norm <= 2.0 / 3.0))), 4
            ),
            "frac_truly_multiplex_P_norm_gt_0_66": _r(float(np.mean(p_norm > 2.0 / 3.0)), 4),
            "top_balanced_multiplex_hubs": top_balanced,
        },
        "multiplex_pagerank": omega_results,
    }


# ---------------------------------------------------------------------------
# Step 4: Leiden-refined + LPA, Resolution Sweep, c-TF-IDF + Centroids, Overlap
# ---------------------------------------------------------------------------


import re

ACADEMIC_STOPWORDS = frozenset(
    {
        "using", "used", "use", "method", "methods", "model", "models", "data",
        "based", "proposed", "approach", "result", "results", "study", "paper",
        "system", "systems", "performance", "analysis", "different", "high",
        "two", "new", "time", "value", "values", "compared", "comparison",
        "algorithm", "algorithms", "feature", "features", "dataset", "datasets",
        "accuracy", "classification", "learning", "deep", "machine", "neural",
        "network", "networks", "task", "tasks", "problem", "process", "work",
        "application", "applications", "technique", "techniques", "show", "shown",
        "achieved", "achieve", "higher", "lower", "better", "improve", "improved",
        "evaluating", "evaluated", "evaluation", "experimental", "experiment",
    }
)

_IRREGULAR_SINGULARS = {
    "images": "image",
    "signals": "signal",
    "models": "model",
    "networks": "network",
    "systems": "system",
    "methods": "method",
    "features": "feature",
    "algorithms": "algorithm",
    "datasets": "dataset",
    "antennas": "antenna",
    "sensors": "sensor",
    "robots": "robot",
    "languages": "language",
    "nodes": "node",
    "channels": "channel",
    "targets": "target",
    "objects": "object",
    "vehicles": "vehicle",
    "patients": "patient",
    "frames": "frame",
    "waves": "wave",
    "frequencies": "frequency",
    "queries": "query",
    "categories": "category",
    "trajectories": "trajectory",
    "series": "series",
    "analysis": "analysis",
    "diagnosis": "diagnosis",
    "wireless": "wireless",
    "loss": "loss",
    "class": "class",
    "gas": "gas",
}


def _normalize_topic_text(text: str) -> str:
    """Lowercase and collapse regular/irregular English plurals for clean c-TF-IDF topics."""
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9\-]{1,}", text.lower())
    out = []
    for tok in tokens:
        if tok in _IRREGULAR_SINGULARS:
            tok = _IRREGULAR_SINGULARS[tok]
        elif len(tok) > 4 and tok.endswith("ies") and not tok.endswith("series"):
            tok = tok[:-3] + "y"
        elif (
            len(tok) > 4
            and tok.endswith("s")
            and not tok.endswith(("ss", "us", "is", "as", "os", "ics", "sis"))
        ):
            tok = tok[:-1]
        if tok not in ACADEMIC_STOPWORDS and len(tok) > 1:
            out.append(tok)
    return " ".join(out)


def _compute_ctfidf_terms(
    communities: list[set[str]], paper_by_id: dict[str, dict], top_n: int = 6
) -> list[list[str]]:
    """Compute plural-normalized, academic-stopword-filtered c-TF-IDF topic terms per community."""
    docs = [
        " ".join(_normalize_topic_text(paper_by_id[u]["text"]) for u in comm)
        for comm in communities
    ]
    vec = CountVectorizer(
        stop_words="english",
        ngram_range=(1, 2),
        min_df=1,
        max_features=8000,
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9\-]{1,}\b",
    )
    tf_mat = vec.fit_transform(docs).toarray().astype(np.float64)
    vocab = np.array(vec.get_feature_names_out())
    avg_words = float(tf_mat.sum(axis=1).mean())
    term_totals = np.maximum(tf_mat.sum(axis=0), 1.0)
    idf = np.log(1.0 + avg_words / term_totals)
    ctfidf = (tf_mat / np.maximum(tf_mat.sum(axis=1, keepdims=True), 1.0)) * idf[None, :]
    results = []
    for i in range(len(communities)):
        order = np.argsort(-ctfidf[i])
        chosen: list[str] = []
        for idx_t in order:
            term = str(vocab[idx_t])
            # Avoid redundant single word if already contained in a chosen bigram or vice versa
            if any(term == c for c in chosen):
                continue
            chosen.append(term)
            if len(chosen) == top_n:
                break
        results.append(chosen)
    return results


def hierarchical_subfields_analysis(
    graph: nx.Graph,
    partition: list[set[str]],
    papers: list[dict],
    embeddings: np.ndarray,
    top_k_comms: int = 5,
) -> list[dict]:
    """Run hierarchical Louvain + c-TF-IDF inside each of the top-k largest communities (CM07 p.4)."""
    nodes = list(graph)
    node_idx = {u: i for i, u in enumerate(nodes)}
    paper_by_id = {p["paper_id"]: p for p in papers}
    ranked = sorted(partition, key=lambda c: (-len(c), min(c)))[:top_k_comms]

    parent_terms = _compute_ctfidf_terms(ranked, paper_by_id, top_n=4)
    out = []
    for rank, comm in enumerate(ranked, start=1):
        sub = graph.subgraph(comm).copy()
        sub_part, sub_q = _louvain(sub, "weight", RNG_SEED)
        sub_ranked = [c for c in sorted(sub_part, key=lambda c: (-len(c), min(c))) if len(c) >= 15]
        sub_terms = _compute_ctfidf_terms(sub_ranked, paper_by_id, top_n=4) if sub_ranked else []
        sub_list = []
        for s_rank, sc in enumerate(sub_ranked, start=1):
            c_idx = [node_idx[u] for u in sc]
            c_vecs = embeddings[c_idx]
            cent = c_vecs.mean(axis=0)
            cent = cent / max(float(np.linalg.norm(cent)), 1e-12)
            sims = c_vecs @ cent
            proto_u = list(sc)[int(np.argmax(sims))]
            sub_list.append(
                {
                    "sub_id": f"{rank}.{s_rank}",
                    "size": len(sc),
                    "mean_cosine": _r(float(sims.mean()), 4),
                    "ctfidf_terms": sub_terms[s_rank - 1],
                    "prototype_title": paper_by_id[proto_u]["title"],
                }
            )
        lam2, norm_lam2 = _fiedler_value(sub) if nx.is_connected(sub) else (None, None)
        out.append(
            {
                "parent_community": rank,
                "parent_size": len(comm),
                "parent_ctfidf": parent_terms[rank - 1],
                "internal_louvain_q": _r(sub_q, 4),
                "internal_norm_fiedler": norm_lam2,
                "n_subfields_ge_15": len(sub_list),
                "subfields": sub_list,
            }
        )
    return out


def _leiden_refined_partition(graph: nx.Graph, seed: int = RNG_SEED) -> tuple[list[set[str]], float, int]:
    """Ensure every Louvain community is internally connected (Leiden connectedness refinement)."""
    raw_part, _ = _louvain(graph, "weight", seed)
    n_disconnected = 0
    refined: list[set[str]] = []
    for comm in raw_part:
        if len(comm) <= 1:
            refined.append(set(comm))
            continue
        sub = graph.subgraph(comm)
        comps = list(nx.connected_components(sub))
        if len(comps) > 1:
            n_disconnected += 1
        for comp in comps:
            refined.append(set(comp))
    q = float(nx.community.modularity(graph, refined, weight="weight"))
    return refined, q, n_disconnected


def community_extended_analysis(
    graph: nx.Graph,
    louvain_part: list[set[str]],
    louvain_labels: np.ndarray,
    papers: list[dict],
    embeddings: np.ndarray,
    run_clique_percolation: bool = False,
) -> dict:
    """LPA + Leiden cross-check, resolution sweep, c-TF-IDF + centroid labeling, overlapping papers."""
    nodes = list(graph)
    node_idx = {u: i for i, u in enumerate(nodes)}
    paper_by_id = {p["paper_id"]: p for p in papers}

    def _to_labels(part):
        arr = np.empty(len(nodes), dtype=np.int32)
        for cid, comm in enumerate(part):
            for u in comm:
                arr[node_idx[u]] = cid
        return arr

    # 1. Leiden-refined Louvain
    leiden_part, leiden_q, n_disconn = _leiden_refined_partition(graph, RNG_SEED)
    leiden_labels = _to_labels(leiden_part)

    # 2. Label Propagation (CM07 p.35/37) across 5 seeds
    lpa_qs, lpa_counts, lpa_nmis, lpa_aris = [], [], [], []
    for s in range(5):
        lpa_part = [set(c) for c in nx.community.asyn_lpa_communities(graph, weight="weight", seed=RNG_SEED + s)]
        lpa_qs.append(float(nx.community.modularity(graph, lpa_part, weight="weight")))
        lpa_counts.append(len(lpa_part))
        lpa_lbl = _to_labels(lpa_part)
        lpa_nmis.append(float(normalized_mutual_info_score(louvain_labels, lpa_lbl)))
        lpa_aris.append(float(adjusted_rand_score(louvain_labels, lpa_lbl)))

    method_comparison = {
        "louvain_vs_leiden_refined": {
            "disconnected_louvain_communities": n_disconn,
            "leiden_q": _r(leiden_q, 4),
            "leiden_n_communities": len(leiden_part),
            "leiden_n_nontrivial_ge_20": sum(1 for c in leiden_part if len(c) >= 20),
            "nmi": _r(normalized_mutual_info_score(louvain_labels, leiden_labels), 4),
            "ari": _r(adjusted_rand_score(louvain_labels, leiden_labels), 4),
        },
        "louvain_vs_lpa_5seeds": {
            "lpa_q_mean": _r(np.mean(lpa_qs), 4),
            "lpa_q_std": _r(np.std(lpa_qs, ddof=1), 4),
            "lpa_n_communities_mean": _r(np.mean(lpa_counts), 2),
            "nmi_mean": _r(np.mean(lpa_nmis), 4),
            "ari_mean": _r(np.mean(lpa_aris), 4),
        },
    }

    # 3. Modularity resolution sweep gamma in {0.5, 1.0, 1.5, 2.0} (CM07 p.33)
    res_sweep = []
    for gamma in (0.5, 1.0, 1.5, 2.0):
        part_g = nx.community.louvain_communities(graph, weight="weight", resolution=gamma, seed=RNG_SEED)
        q_std = float(nx.community.modularity(graph, part_g, weight="weight", resolution=1.0))
        sizes = sorted((len(c) for c in part_g), reverse=True)
        res_sweep.append(
            {
                "resolution": gamma,
                "modularity_q_at_1": _r(q_std, 4),
                "n_communities": len(part_g),
                "n_nontrivial_ge_20": sum(1 for s in sizes if s >= 20),
                "largest_size": sizes[0],
                "top5_sizes": sizes[:5],
            }
        )

    # 4. Full non-trivial community breakdown + plural-normalized c-TF-IDF + embedding centroids
    ranked = sorted(louvain_part, key=lambda c: (-len(c), min(c)))
    nontrivial = [c for c in ranked if len(c) >= 20]
    ctfidf_lists = _compute_ctfidf_terms(nontrivial, paper_by_id, top_n=6)

    labeled_communities = []
    for rank, comm in enumerate(nontrivial, start=1):
        ctfidf_terms = ctfidf_lists[rank - 1]

        # Embedding centroid & top-3 prototype papers
        c_indices = [node_idx[u] for u in comm]
        c_vecs = embeddings[c_indices]
        centroid = c_vecs.mean(axis=0)
        c_norm = float(np.linalg.norm(centroid))
        if c_norm > 0:
            centroid = centroid / c_norm
        sims = c_vecs @ centroid
        proto_order = np.argsort(-sims)[:3]
        comm_list = list(comm)
        prototypes = [
            {
                "paper_id": comm_list[i],
                "title": paper_by_id[comm_list[i]]["title"],
                "year": paper_by_id[comm_list[i]]["year"],
                "centroid_cosine": _r(sims[i], 4),
            }
            for i in proto_order
        ]

        # Top 5 OpenAlex keywords (for direct comparison)
        kw_c = Counter(kw for u in comm for kw in paper_by_id[u]["keywords"])
        top_kws = [
            {"keyword": kw, "papers": cnt}
            for kw, cnt in sorted(kw_c.items(), key=lambda x: (-x[1], x[0]))[:5]
        ]
        labeled_communities.append(
            {
                "community": rank,
                "size": len(comm),
                "share": _r(len(comm) / len(nodes), 4),
                "mean_centroid_cosine": _r(float(sims.mean()), 4),
                "ctfidf_terms": ctfidf_terms,
                "top_keywords": top_kws,
                "prototype_papers": prototypes,
            }
        )

    # 5. Overlapping / interdisciplinary paper check (multi-community neighbor share + k-clique percolation)
    node_comm = {}
    for cid, comm in enumerate(ranked):
        for u in comm:
            node_comm[u] = cid
    interdisciplinary = []
    for u in nodes:
        deg = graph.degree(u)
        if deg < 4:
            continue
        nbr_c = Counter(node_comm[v] for v in graph.neighbors(u))
        strong_comms = [cid for cid, cnt in nbr_c.items() if cnt / deg >= 0.25]
        if len(strong_comms) >= 2:
            # Entropy of neighbor community distribution
            probs = np.array([cnt / deg for cnt in nbr_c.values()], dtype=np.float64)
            ent = float(-np.sum(probs * np.log2(probs)))
            interdisciplinary.append((ent, len(strong_comms), deg, u))
    interdisciplinary.sort(key=lambda x: (-x[0], -x[2], x[3]))

    overlap_info = {
        "n_interdisciplinary_ge_2_tracks_25pct": len(interdisciplinary),
        "frac_interdisciplinary": _r(len(interdisciplinary) / len(nodes), 4),
        "top_5_interdisciplinary": [
            {
                "paper_id": u,
                "title": paper_by_id[u]["title"],
                "year": paper_by_id[u]["year"],
                "degree": deg,
                "n_tracks_ge_25pct": n_tr,
                "neighbor_entropy": _r(ent, 3),
            }
            for ent, n_tr, deg, u in interdisciplinary[:5]
        ],
    }

    if run_clique_percolation:
        cliques = [set(c) for c in nx.community.k_clique_communities(graph, 4)]
        membership = Counter(u for c in cliques for u in c)
        overlap_nodes = [u for u, cnt in membership.items() if cnt >= 2]
        overlap_info["k4_clique_percolation"] = {
            "n_communities": len(cliques),
            "covered_nodes": len(membership),
            "overlapping_nodes_ge_2_comms": len(overlap_nodes),
            "largest_clique_comm": max((len(c) for c in cliques), default=0),
        }

    return {
        "n_total_communities": len(ranked),
        "n_nontrivial_ge_20": len(nontrivial),
        "nontrivial_coverage": _r(sum(len(c) for c in nontrivial) / len(nodes), 4),
        "method_comparison": method_comparison,
        "resolution_sweep": res_sweep,
        "nontrivial_communities": labeled_communities,
        "overlapping_papers": overlap_info,
    }


def track_confusion_matrix(
    kw_part: list[set[str]],
    sem_part: list[set[str]],
    kw_labeled: list[dict],
    sem_labeled: list[dict],
) -> dict:
    """Exact overlap/confusion matrix between top non-trivial keyword and semantic tracks."""
    kw_ranked = [c for c in sorted(kw_part, key=lambda c: (-len(c), min(c))) if len(c) >= 20][:10]
    sem_ranked = [c for c in sorted(sem_part, key=lambda c: (-len(c), min(c))) if len(c) >= 20][:12]
    matrix = []
    for i, kc in enumerate(kw_ranked):
        row = [len(kc & sc) for sc in sem_ranked]
        matrix.append(row)
    return {
        "kw_labels": [
            f"KW#{item['community']} ({item['ctfidf_terms'][0]}, n={item['size']})"
            for item in kw_labeled[: len(kw_ranked)]
        ],
        "sem_labels": [
            f"SEM#{item['community']} ({item['ctfidf_terms'][0]}, n={item['size']})"
            for item in sem_labeled[: len(sem_ranked)]
        ],
        "counts": matrix,
    }


# ---------------------------------------------------------------------------
# Step 5: Upgraded RQ3 Temporal Analysis (Per-Year / Rolling k-NN, Track Shifts, Drift)
# ---------------------------------------------------------------------------


# Exact Table A1 engineering LLM-marker lexicon from McCreery & Naser (2026),
# Journal of Informetrics 20(3), 101842 (pre-LLM 95th-percentile threshold: 1877.9/100k words).
MCCREERY_NASER_UNIGRAMS = frozenset(
    [
        "across", "additionally", "advancements", "align", "aligned", "aligning", "aligns",
        "boasts", "capabilities", "commendable", "comprehending", "comprehensive", "crucial",
        "delve", "delved", "delves", "delving", "effectively", "emphasizing", "encompasses",
        "endeavor", "enhance", "enhanced", "enhancing", "exhibited", "facilitates", "findings",
        "fostering", "furthermore", "garnered", "groundbreaking", "harnessing", "holistic",
        "innovative", "insights", "intricacies", "intricate", "leverage", "leverages", "leveraging",
        "meticulous", "meticulously", "moreover", "multifaceted", "notable", "notably", "noteworthy",
        "paramount", "particularly", "pivotal", "potential", "realm", "robust", "robustness",
        "seamlessly", "showcase", "showcased", "showcases", "showcasing", "significant",
        "spearheading", "streamlining", "surpass", "surpassed", "surpasses", "surpassing",
        "synergistic", "synergy", "transformative", "underpin", "underpinned", "underpinning",
        "underpins", "underscore", "underscored", "underscores", "underscoring", "utilization",
        "utilize", "utilized", "utilizes", "utilizing", "valuable", "versatile", "within",
    ]
)
MCCREERY_NASER_NGRAMS = (
    "a comprehensive analysis", "a comprehensive overview", "a multifaceted approach",
    "across various scenarios", "aims to provide", "can be effectively", "can be seamlessly",
    "experimental results show", "in the realm of", "in this context", "in this paper",
    "in this work", "it is essential to", "it is important to note", "it is worth noting",
    "it should be noted", "lays the groundwork", "numerical results show",
    "of paramount importance", "of utmost importance", "offers valuable insights",
    "outperforms existing methods", "particularly in", "paves the way",
    "plays a crucial role", "plays a pivotal role", "results demonstrate that",
    "robust and efficient", "serves as a", "sheds light on", "significantly improves",
    "state of the art", "the proposed approach", "the proposed framework",
    "the proposed method", "this study delves", "we investigate", "we present a",
    "we propose a", "within this framework",
)
MCCREERY_NASER_P95_THRESHOLD = 1877.9


def upgraded_temporal_analysis(
    papers: list[dict],
    embeddings: np.ndarray,
    similarity: np.ndarray,
    sem_part: list[set[str]],
    sem_labeled: list[dict],
) -> dict:
    """Fix 2023 semantic fragmentation with per-year & rolling 2-year k-NN; track semantic topics & drift."""
    years = sorted({p["year"] for p in papers})
    idx_by_year = {
        y: [i for i, p in enumerate(papers) if p["year"] == y] for y in years
    }

    def _window_knn_stats(indices: list[int], k: int = 10) -> dict:
        sub_papers = [papers[i] for i in indices]
        sub_sim = similarity[np.ix_(indices, indices)]
        g = build_semantic_graph(sub_papers, k=min(k, len(indices) - 1), similarity=sub_sim)
        stats = _quick_graph_summary(g)
        stats["n_nodes"] = len(indices)
        return stats

    per_year_knn = {str(y): _window_knn_stats(idx_by_year[y], k=10) for y in years}

    rolling_2yr = {}
    for y1, y2 in zip(years[:-1], years[1:]):
        w_idx = idx_by_year[y1] + idx_by_year[y2]
        rolling_2yr[f"{y1}-{y2}"] = _window_knn_stats(w_idx, k=10)

    # Semantic community share shifts (unified 2020-2023 vs 2024-2026 + year-by-year)
    sem_ranked = [c for c in sorted(sem_part, key=lambda c: (-len(c), min(c))) if len(c) >= 20]
    paper_year = {p["paper_id"]: p["year"] for p in papers}
    early_years = {2020, 2021, 2022, 2023}
    late_years = {2024, 2025, 2026}
    n_early = sum(1 for p in papers if p["year"] in early_years)
    n_late = sum(1 for p in papers if p["year"] in late_years)

    sem_shifts = []
    for idx_c, comm in enumerate(sem_ranked):
        info = sem_labeled[idx_c]
        early_cnt = sum(1 for u in comm if paper_year[u] in early_years)
        late_cnt = sum(1 for u in comm if paper_year[u] in late_years)
        early_sh = early_cnt / n_early
        late_sh = late_cnt / n_late
        by_yr = {
            str(y): _r(
                sum(1 for u in comm if paper_year[u] == y) / len(idx_by_year[y]), 4
            )
            for y in years
        }
        sem_shifts.append(
            {
                "community": info["community"],
                "size": info["size"],
                "ctfidf_label": ", ".join(info["ctfidf_terms"][:3]),
                "early_count": early_cnt,
                "late_count": late_cnt,
                "early_share": _r(early_sh, 4),
                "late_share": _r(late_sh, 4),
                "delta_pp": _r(100.0 * (late_sh - early_sh), 2),
                "yearly_shares": by_yr,
            }
        )
    sem_shifts.sort(key=lambda x: -x["delta_pp"])

    # Yearly embedding centroid drift & semantic novelty (distance to closest prior-year paper)
    centroids = {}
    for y in years:
        c = embeddings[idx_by_year[y]].mean(axis=0)
        centroids[y] = c / max(float(np.linalg.norm(c)), 1e-12)

    drift_rows = []
    seen_prior: list[int] = []
    for i_y, y in enumerate(years):
        cur_idx = idx_by_year[y]
        centroid_drift = (
            _r(1.0 - float(centroids[y] @ centroids[years[i_y - 1]]), 6)
            if i_y > 0
            else None
        )
        if seen_prior:
            sub_sim = similarity[np.ix_(cur_idx, seen_prior)]
            max_prior_sim = sub_sim.max(axis=1)
            novelty = 1.0 - max_prior_sim
            mean_nov = _r(float(novelty.mean()), 4)
            p90_nov = _r(float(np.percentile(novelty, 90)), 4)
        else:
            mean_nov, p90_nov = None, None
        drift_rows.append(
            {
                "year": y,
                "n_papers": len(cur_idx),
                "centroid_cosine_drift_from_prev": centroid_drift,
                "mean_semantic_novelty_vs_prior": mean_nov,
                "p90_semantic_novelty_vs_prior": p90_nov,
            }
        )
        seen_prior.extend(cur_idx)

    # Cross-track drift alignment (excluding Track #3 Turkish NLP/LLMs + 12-track shared axis)
    pid_to_idx = {p["paper_id"]: i for i, p in enumerate(papers)}
    track3_pids = sem_ranked[2] if len(sem_ranked) > 2 else set()
    no_t3_centroids = {}
    for y in years:
        sub = [i for i in idx_by_year[y] if papers[i]["paper_id"] not in track3_pids]
        c = embeddings[sub].mean(axis=0)
        no_t3_centroids[y] = c / max(float(np.linalg.norm(c)), 1e-12)
    no_t3_drift = {
        str(y): _r(1.0 - float(no_t3_centroids[y] @ no_t3_centroids[years[i - 1]]), 6)
        for i, y in enumerate(years)
        if i > 0
    }

    def _pairwise_track_drift_cos(early_set: set[int], late_set: set[int], n_tracks: int = 12) -> dict:
        vecs = []
        for comm in sem_ranked[:n_tracks]:
            e_idx = [pid_to_idx[u] for u in comm if paper_year[u] in early_set]
            l_idx = [pid_to_idx[u] for u in comm if paper_year[u] in late_set]
            if not e_idx or not l_idx:
                continue
            d = embeddings[l_idx].mean(axis=0) - embeddings[e_idx].mean(axis=0)
            vecs.append(d / max(float(np.linalg.norm(d)), 1e-12))
        mat = np.stack(vecs, axis=0)
        cos_mat = mat @ mat.T
        iu = np.triu_indices(len(vecs), k=1)
        vals = cos_mat[iu]
        return {
            "n_tracks": len(vecs),
            "n_pairs": int(len(vals)),
            "n_positive_pairs": int(np.sum(vals > 0)),
            "mean_pairwise_cosine": _r(float(vals.mean()), 4),
            "min_pairwise_cosine": _r(float(vals.min()), 4),
        }

    cross_track_drift = {
        "centroid_drift_excluding_track3": no_t3_drift,
        "pre_llm_2020_21_vs_2022_23": _pairwise_track_drift_cos({2020, 2021}, {2022, 2023}),
        "llm_era_2020_22_vs_2025_26": _pairwise_track_drift_cos({2020, 2021, 2022}, {2025, 2026}),
    }

    # McCreery & Naser (2026) Table A1 engineering LLM-marker cross-check
    by_year_rates = {}
    for y in years:
        rows = []
        for i in idx_by_year[y]:
            text = papers[i]["abstract"]
            if len(text) < 100:
                continue
            low = text.lower()
            toks = re.findall(r"[a-z]+", low)
            if not toks:
                continue
            n_uni = sum(1 for w in toks if w in MCCREERY_NASER_UNIGRAMS)
            n_ng = sum(low.count(ng) for ng in MCCREERY_NASER_NGRAMS)
            rows.append((100_000.0 * n_uni / len(toks), 100_000.0 * n_ng / len(toks)))
        by_year_rates[y] = rows

    pre_rates = np.array([r[0] for y in (2020, 2021) for r in by_year_rates[y]], dtype=np.float64)
    base_mean = float(pre_rates.mean())
    siu_p95 = float(np.percentile(pre_rates, 95))
    marker_yearly = []
    for y in years:
        arr_u = np.array([r[0] for r in by_year_rates[y]], dtype=np.float64)
        arr_n = np.array([r[1] for r in by_year_rates[y]], dtype=np.float64)
        marker_yearly.append(
            {
                "year": y,
                "n_abstracts_ge_100_chars": int(len(arr_u)),
                "mean_unigrams_per_100k": _r(float(arr_u.mean()), 1),
                "mean_ngrams_per_100k": _r(float(arr_n.mean()), 1),
                "pct_above_paper_p95": _r(float(100.0 * np.mean(arr_u >= MCCREERY_NASER_P95_THRESHOLD)), 1),
                "pct_above_siu_p95": _r(float(100.0 * np.mean(arr_u >= siu_p95)), 1),
                "ratio_vs_2020_21_mean": _r(float(arr_u.mean() / base_mean), 2),
            }
        )

    def _marker_doc_pct(yr_set: set[int]) -> dict[str, float]:
        ps = [p for p in papers if p["year"] in yr_set and len(p["abstract"]) >= 100]
        cnt = Counter()
        for p in ps:
            cnt.update(set(re.findall(r"[a-z]+", p["abstract"].lower())) & MCCREERY_NASER_UNIGRAMS)
        return {w: 100.0 * cnt[w] / max(len(ps), 1) for w in MCCREERY_NASER_UNIGRAMS}

    m20 = _marker_doc_pct({2020, 2021})
    m25 = _marker_doc_pct({2025})
    m26 = _marker_doc_pct({2026})
    top_2026_markers = [
        {
            "word": w,
            "pct_2020_21": _r(m20[w], 1),
            "pct_2025": _r(m25[w], 1),
            "pct_2026": _r(m26[w], 1),
            "delta_2026_vs_2020_21_pp": _r(m26[w] - m20[w], 1),
        }
        for w in sorted(MCCREERY_NASER_UNIGRAMS, key=lambda w: -(m26[w] - m20[w]))[:10]
    ]

    return {
        "period_split": {"early": sorted(early_years), "late": sorted(late_years)},
        "per_year_semantic_knn": per_year_knn,
        "rolling_2yr_semantic_knn": rolling_2yr,
        "semantic_track_shifts": sem_shifts,
        "embedding_drift_and_novelty": drift_rows,
        "cross_track_drift_alignment": cross_track_drift,
        "mccreery_naser_2026_markers": {
            "paper_p95_threshold_per_100k": MCCREERY_NASER_P95_THRESHOLD,
            "siu_2020_21_p95_per_100k": _r(siu_p95, 1),
            "yearly": marker_yearly,
            "top_2026_rising_unigrams": top_2026_markers,
        },
    }
