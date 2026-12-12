"""Run all extended course-aligned analyses (Steps 1-5) and write results/extended_metrics.json."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import networkx as nx

from analyze import RNG_SEED, centrality_scores, community_analysis, structure_metrics
from corpus import load_corpus
from extended_analyze import (
    _quick_graph_summary,
    community_extended_analysis,
    degree_dependent_diagnostics,
    degree_distribution_diagnostics,
    extended_centralities_and_roles,
    hierarchical_subfields_analysis,
    keyword_threshold_sensitivity,
    multilayer_kivela_analysis,
    niche_cluster_cut_analysis,
    rich_club_and_kcore,
    semantic_construction_comparison,
    spectral_radius_and_weighted_paths,
    track_confusion_matrix,
    upgraded_temporal_analysis,
)
from graphs import (
    bipartite_keyword_stats,
    build_keyword_graph,
    build_semantic_graph,
    edge_weight_and_strength_stats,
    embedding_similarity,
    load_embeddings,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def _assert_finite(value, path: str = "root") -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            _assert_finite(v, f"{path}.{k}")
    elif isinstance(value, list):
        for i, v in enumerate(value):
            _assert_finite(v, f"{path}[{i}]")
    elif isinstance(value, float) and not math.isfinite(value):
        raise AssertionError(f"non-finite value at {path}")


def main() -> None:
    t0 = time.perf_counter()
    print("[1/6] Loading cleaned and raw corpora + embeddings...")
    papers, corpus_clean = load_corpus(clean_keywords=True)
    papers_raw, corpus_raw = load_corpus(clean_keywords=False)
    embeddings = load_embeddings(papers)
    similarity = embedding_similarity(papers)

    kw_graph = build_keyword_graph(papers)
    kw_graph_raw = build_keyword_graph(papers_raw)
    sem_graph = build_semantic_graph(papers, k=10, similarity=similarity)

    # Step 1: Keyword cleaning diff, bipartite stats, weight/strength stats, construction sensitivity
    print("[2/6] Step 1 diagnostics (cleaning diff, bipartite, weights/strength, thresholds, CLR)...")
    cleaning_diff = {
        "raw": {
            "vocabulary": corpus_raw["keyword_vocabulary"],
            "mean_keywords_per_paper": corpus_raw["mean_keywords_per_paper"],
            **_quick_graph_summary(kw_graph_raw),
        },
        "cleaned": {
            "vocabulary": corpus_clean["keyword_vocabulary"],
            "mean_keywords_per_paper": corpus_clean["mean_keywords_per_paper"],
            "synonyms_mapped": corpus_clean["synonyms_mapped"],
            "stopwords_dropped": corpus_clean["stopwords_dropped"],
            **_quick_graph_summary(kw_graph),
        },
    }
    step1 = {
        "keyword_cleaning_diff": cleaning_diff,
        "bipartite_keyword_stats": bipartite_keyword_stats(papers),
        "edge_weight_and_strength": {
            "keyword": edge_weight_and_strength_stats(kw_graph),
            "semantic": edge_weight_and_strength_stats(sem_graph),
        },
        "keyword_threshold_sensitivity": keyword_threshold_sensitivity(papers),
        "semantic_construction_comparison": semantic_construction_comparison(papers, similarity),
    }

    # Base structures, seed-42 weighted Louvain partitions, base centrality
    print("[3/6] Step 2 diagnostics (CCDF, C(k), k_nn(k), rich-club, k-core, spectral, niche cut)...")
    kw_struct = structure_metrics(kw_graph)
    sem_struct = structure_metrics(sem_graph)
    kw_part = list(nx.community.louvain_communities(kw_graph, weight="weight", seed=RNG_SEED))
    sem_part = list(nx.community.louvain_communities(sem_graph, weight="weight", seed=RNG_SEED))
    _, kw_labels = community_analysis(kw_graph)
    _, sem_labels = community_analysis(sem_graph)
    kw_base_cent = centrality_scores(kw_graph)
    sem_base_cent = centrality_scores(sem_graph)

    step2 = {}
    for name, g, st, part in (
        ("keyword", kw_graph, kw_struct, kw_part),
        ("semantic", sem_graph, sem_struct, sem_part),
    ):
        step2[name] = {
            "degree_distribution": degree_distribution_diagnostics(g, st["power_law"]["discrete"]),
            "degree_dependent": degree_dependent_diagnostics(g),
            "rich_club_and_kcore": rich_club_and_kcore(g, n_null=5),
            "spectral_and_weighted_paths": spectral_radius_and_weighted_paths(g),
            "niche_cluster_cut": niche_cluster_cut_analysis(g, part),
        }

    # Step 3: Extended centralities, Freeman centralization, bridges, Guimera-Amaral roles + Kivela multilayer
    print("[4/6] Step 3 & Multilayer (exact/weighted btw, eig, Katz, harmonic, roles, Kivela)...")
    kw_ext_cent = extended_centralities_and_roles(kw_graph, kw_part, kw_base_cent["scores"])
    sem_ext_cent = extended_centralities_and_roles(sem_graph, sem_part, sem_base_cent["scores"])
    # Strip raw per-node score dicts before JSON export (keep summary stats/matrices/top lists)
    kw_ext_cent_out = {k: v for k, v in kw_ext_cent.items() if k != "scores"}
    sem_ext_cent_out = {k: v for k, v in sem_ext_cent.items() if k != "scores"}

    multilayer = multilayer_kivela_analysis(
        kw_graph,
        sem_graph,
        kw_base_cent["scores"]["pagerank"],
        sem_base_cent["scores"]["pagerank"],
    )

    # Cross-layer Spearman for new centralities too
    from scipy.stats import spearmanr
    import numpy as np

    nodes = list(kw_graph)
    cross_ext_spearman = {}
    for m in ("strength", "betweenness_exact", "betweenness_weighted", "eigenvector_lcc", "katz", "harmonic"):
        rho, pval = spearmanr(
            [kw_ext_cent["scores"][m][u] for u in nodes],
            [sem_ext_cent["scores"][m][u] for u in nodes],
        )
        cross_ext_spearman[m] = {"rho": round(float(rho), 4), "p_value": round(float(pval), 6)}

    step3 = {
        "keyword": kw_ext_cent_out,
        "semantic": sem_ext_cent_out,
        "cross_layer_spearman_extended": cross_ext_spearman,
        "multilayer_kivela": multilayer,
    }

    # Step 4: Communities cross-check (Leiden-refined, LPA), resolution sweep, c-TF-IDF + centroids, overlap
    print("[5/6] Step 4 communities (LPA, Leiden-refined, resolution sweep, c-TF-IDF, centroids, overlap)...")
    kw_comm_ext = community_extended_analysis(
        kw_graph, kw_part, kw_labels, papers, embeddings, run_clique_percolation=False
    )
    sem_comm_ext = community_extended_analysis(
        sem_graph, sem_part, sem_labels, papers, embeddings, run_clique_percolation=True
    )
    confusion = track_confusion_matrix(
        kw_part,
        sem_part,
        kw_comm_ext["nontrivial_communities"],
        sem_comm_ext["nontrivial_communities"],
    )
    subfields_top5 = hierarchical_subfields_analysis(
        sem_graph, sem_part, papers, embeddings, top_k_comms=5
    )
    step4 = {
        "keyword": kw_comm_ext,
        "semantic": sem_comm_ext,
        "track_confusion_matrix": confusion,
        "semantic_top5_hierarchical_subfields": subfields_top5,
    }

    # Step 5: Upgraded RQ3 temporal analysis
    print("[6/6] Step 5 upgraded RQ3 temporal analysis (per-year/rolling k-NN, track shifts, drift)...")
    step5 = upgraded_temporal_analysis(
        papers,
        embeddings,
        similarity,
        sem_part,
        sem_comm_ext["nontrivial_communities"],
    )

    elapsed = time.perf_counter() - t0
    payload = {
        "runtime_seconds": round(elapsed, 2),
        "step1_data_and_graphs": step1,
        "step2_topology_and_spectral": step2,
        "step3_centrality_and_multilayer": step3,
        "step4_communities_and_topics": step4,
        "step5_temporal_upgraded": step5,
    }
    _assert_finite(payload)
    out_path = RESULTS / "extended_metrics.json"
    with out_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")
    print(f"Done! Wrote {out_path} in {elapsed:.1f} s")


if __name__ == "__main__":
    main()
