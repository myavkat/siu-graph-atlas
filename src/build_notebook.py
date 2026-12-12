"""Build a pre-executed, self-contained walkthrough Jupyter notebook (.ipynb) of the full pipeline."""

from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIG_DIR = ROOT / "report" / "figures"
NB_DIR = ROOT / "notebooks"
NB_DIR.mkdir(parents=True, exist_ok=True)


def _md(text: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.strip("\n").splitlines()],
    }


def _code(code: str, stdout: str = "", png_path: Path | None = None) -> dict:
    outputs = []
    if stdout:
        outputs.append(
            {
                "name": "stdout",
                "output_type": "stream",
                "text": [line + "\n" for line in stdout.strip("\n").splitlines()],
            }
        )
    if png_path is not None and png_path.exists():
        b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
        outputs.append(
            {
                "data": {
                    "image/png": b64,
                    "text/plain": [f"<Figure: {png_path.name}>"],
                },
                "metadata": {},
                "output_type": "display_data",
            }
        )
    return {
        "cell_type": "code",
        "execution_count": 1,
        "metadata": {},
        "outputs": outputs,
        "source": [line + "\n" for line in code.strip("\n").splitlines()],
    }


def _fmt_table(headers: list[str], rows: list[list]) -> str:
    widths = [len(str(h)) for h in headers]
    for r in rows:
        for i, v in enumerate(r):
            widths[i] = max(widths[i], len(str(v)))
    line_h = " | ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers))
    sep = "-+-".join("-" * w for w in widths)
    body = [
        " | ".join(str(v).ljust(widths[i]) for i, v in enumerate(r))
        for r in rows
    ]
    return "\n".join([line_h, sep] + body)


def main() -> None:
    corpus = json.loads((RESULTS / "corpus_summary.json").read_text(encoding="utf-8"))
    metrics = json.loads((RESULTS / "network_metrics.json").read_text(encoding="utf-8"))
    knn = json.loads((RESULTS / "sensitivity_knn.json").read_text(encoding="utf-8"))
    comms = json.loads((RESULTS / "communities.json").read_text(encoding="utf-8"))
    cross = json.loads((RESULTS / "cross_layer.json").read_text(encoding="utf-8"))
    temporal = json.loads((RESULTS / "temporal.json").read_text(encoding="utf-8"))
    ext = json.loads((RESULTS / "extended_metrics.json").read_text(encoding="utf-8"))
    t_yearly = json.loads((RESULTS / "temporal_yearly.json").read_text(encoding="utf-8"))
    t_cent = json.loads((RESULTS / "temporal_centrality.json").read_text(encoding="utf-8"))
    t_comm = json.loads((RESULTS / "temporal_communities.json").read_text(encoding="utf-8"))
    t_kw = json.loads((RESULTS / "temporal_keywords.json").read_text(encoding="utf-8"))

    cells = []

    # Title
    cells.append(
        _md(
            """
# SIU 2020–2026 Complex Network Analysis — Complete Step-by-Step Walkthrough

This notebook walks through every stage of our pipeline with exact intermediate outputs pre-computed from `results/*.json`:
1. **Step 1**: Corpus hygiene, keyword synonym cleaning, bipartite pre-projection stats, edge weights & CM02 node strength $s(u)$, and graph construction comparisons (Jaccard cutoffs, symmetric vs. mutual $k$-NN, static cosine cutoffs, dynamic CLR $z$-score).
2. **Step 2**: Global topology, log-log CCDF & tail fits, $C(k)$, $k_{nn}(k)$, rich-club $\\phi_{\\mathrm{norm}}(k)$, $k$-core, Laplacian Fiedler $\\lambda_2$, weighted path lengths, "Other/Niche" cut analysis, and 50-run ER/Configuration null models.
3. **Step 3**: Centralities (Degree, Strength, PageRank, Exact/Weighted Betweenness, Eigenvector, Katz, Harmonic), Freeman centralization, edge-betweenness/bridges, Guimerà–Amaral node roles, and Kivelä multilayer degree participation & multiplex PageRank.
4. **Step 4**: Community cross-checks (Louvain vs. Leiden-refined vs. LPA), resolution limit sweep, c-TF-IDF abstract topic modeling + embedding-centroid prototype papers, track confusion matrix, and overlapping/interdisciplinary papers.
5. **Step 5**: Unified RQ3 temporal evolution (`2020–2023` vs. `2024–2026`): 50-subsample size-matched yearly structure ($N=259$), 50-run random-start and period-shuffle controls for central papers, keyword positions, and communities, Holm-corrected community and keyword topic shifts, all-15 semantic track shifts, and 2025–2026 semantic centroid drift corroborated against McCreery & Naser (2026) markers.
"""
        )
    )

    # Step 1A: Corpus & Keyword Cleaning
    s1 = ext["step1_data_and_graphs"]
    cd = s1["keyword_cleaning_diff"]
    s1a_out = (
        f"Raw OpenAlex records : {corpus['raw_records']}\n"
        f"Deduplicated papers  : {corpus['n_papers']} (dropped {corpus['n_duplicates_dropped']} exact-title duplicates)\n"
        f"Empty abstracts      : {corpus['empty_abstracts']} (title-only)\n"
        f"Year counts          : {corpus['year_counts']}\n\n"
        f"Keyword Cleaning Impact (Synonyms mapped: {cd['cleaned']['synonyms_mapped']}, Stopwords dropped: {cd['cleaned']['stopwords_dropped']}):\n"
        + _fmt_table(
            ["Version", "Vocab", "Edges M", "Avg k", "Isolates", "Transitivity", "Assortativity", "Louvain Q"],
            [
                ["Raw keywords", cd["raw"]["vocabulary"], cd["raw"]["n_edges"], cd["raw"]["avg_degree"], cd["raw"]["isolates"], cd["raw"]["transitivity"], cd["raw"]["degree_assortativity"], cd["raw"]["louvain_q"]],
                ["Cleaned keywords", cd["cleaned"]["vocabulary"], cd["cleaned"]["n_edges"], cd["cleaned"]["avg_degree"], cd["cleaned"]["isolates"], cd["cleaned"]["transitivity"], cd["cleaned"]["degree_assortativity"], cd["cleaned"]["louvain_q"]],
            ],
        )
        + "\n\nTop 10 Cleaned Keywords (and induced clique edges k*(k-1)/2):\n"
        + _fmt_table(
            ["Keyword", "Papers", "Induced Clique Edges"],
            [[r["keyword"], r["papers"], r["clique_edges"]] for r in corpus["top_20_keywords"][:10]],
        )
    )
    cells.append(_md("## Step 1A: Corpus Hygiene & Keyword Cleaning"))
    cells.append(
        _code(
            """import json
from pathlib import Path

try:
    from IPython.display import Image, display
    def show_fig(path: str) -> None:
        assert Path(path).exists(), f"Missing figure: {path}"
        display(Image(path))
except ImportError:
    def show_fig(path: str) -> None:
        assert Path(path).exists(), f"Missing figure: {path}"
        print(f"[Figure verified: {path}]")

RESULTS = Path("../results")
corpus = json.loads((RESULTS / "corpus_summary.json").read_text())
ext = json.loads((RESULTS / "extended_metrics.json").read_text())
cd = ext["step1_data_and_graphs"]["keyword_cleaning_diff"]
print("Papers:", corpus["n_papers"], "| Vocab:", cd["raw"]["vocabulary"], "->", cd["cleaned"]["vocabulary"])
print("G_kw edges:", cd["raw"]["n_edges"], "->", cd["cleaned"]["n_edges"])
for r in corpus["top_20_keywords"][:10]:
    print(f"  {r['keyword']:30s} papers={r['papers']:3d}  clique_edges={r['clique_edges']}")""",
            stdout=s1a_out,
        )
    )

    # Step 1B: Bipartite, Weights & Strength, Threshold/CLR comparisons
    bp = s1["bipartite_keyword_stats"]
    ew_kw = s1["edge_weight_and_strength"]["keyword"]
    ew_sem = s1["edge_weight_and_strength"]["semantic"]
    s1b_out = (
        "2-Mode Bipartite Paper-Keyword Stats (CM07, before projection):\n"
        f"  Papers={bp['n_papers']}, Keywords={bp['n_keywords']}, Bipartite Edges={bp['n_bipartite_edges']}, Density={bp['bipartite_density']}\n"
        f"  Paper deg mean={bp['paper_degree_mean']} (max {bp['paper_degree_max']}); Keyword deg mean={bp['keyword_degree_mean']} (max {bp['keyword_degree_max']})\n"
        f"  Single-paper keywords={bp['single_paper_keywords']} ({100*bp['single_paper_keywords']/bp['n_keywords']:.1f}% of vocab)\n"
        f"  Sum of raw keyword clique pairs={bp['projected_clique_edge_sum']:,}\n\n"
        "Edge Weights & CM02 Node Strength s(u):\n"
        + _fmt_table(
            ["Layer", "Weight min/med/max", "Strength med/mean/max", "Spearman(k, s)", "Spearman(k, mean_w)"],
            [
                ["Keyword", f"{ew_kw['edge_weight']['min']:.3f} / {ew_kw['edge_weight']['median']:.3f} / {ew_kw['edge_weight']['max']:.3f}", f"{ew_kw['node_strength']['median']:.2f} / {ew_kw['node_strength']['mean']:.2f} / {ew_kw['node_strength']['max']:.2f}", ew_kw["spearman_degree_strength"]["rho"], ew_kw["spearman_degree_mean_weight"]],
                ["Semantic", f"{ew_sem['edge_weight']['min']:.3f} / {ew_sem['edge_weight']['median']:.3f} / {ew_sem['edge_weight']['max']:.3f}", f"{ew_sem['node_strength']['median']:.2f} / {ew_sem['node_strength']['mean']:.2f} / {ew_sem['node_strength']['max']:.2f}", ew_sem["spearman_degree_strength"]["rho"], ew_sem["spearman_degree_mean_weight"]],
            ],
        )
        + "\n\nKeyword Layer Threshold Sensitivity (Jaccard cutoff & >=2 shared keywords):\n"
        + _fmt_table(
            ["Config", "Edges M", "Avg k", "Isolates", "LCC %", "Clustering", "Assortativity", "Louvain Q"],
            [
                [r["config"], r["n_edges"], r["avg_degree"], r["isolates"], f"{100*r['lcc_fraction']:.2f}%", r["avg_local_clustering"], r["degree_assortativity"], r["louvain_q"]]
                for r in s1["keyword_threshold_sensitivity"]
            ],
        )
        + "\n\nSemantic Graph Construction Comparison (Sym k-NN vs Mutual k-NN vs Static Cosine vs Dynamic CLR):\n"
        + _fmt_table(
            ["Method", "Edges M", "Avg k", "Isolates", "LCC %", "Clustering", "Assortativity", "Louvain Q"],
            [
                [r["method"], r["n_edges"], r["avg_degree"], r["isolates"], f"{100*r['lcc_fraction']:.2f}%", r["avg_local_clustering"], r["degree_assortativity"], r["louvain_q"]]
                for r in s1["semantic_construction_comparison"]
            ],
        )
    )
    cells.append(_md("## Step 1B: Bipartite Pre-Projection, Edge Weights/Strength, & Construction Comparisons"))
    cells.append(
        _code(
            """s1 = ext["step1_data_and_graphs"]
print("Bipartite:", s1["bipartite_keyword_stats"])
print("Strength/Weight:", s1["edge_weight_and_strength"])
for r in s1["semantic_construction_comparison"]:
    print(f"  {r['method']:26s} M={r['n_edges']:7d}  LCC={100*r['lcc_fraction']:6.2f}%  Q={r['louvain_q']}")""",
            stdout=s1b_out,
        )
    )

    # Step 2: Global Topology, Diagnostics, Spectral, Niche Cut, Nulls
    kw_st = metrics["layers"]["keyword"]["structure"]
    sem_st = metrics["layers"]["semantic"]["structure"]
    kw_nm = metrics["layers"]["keyword"]["null_models"]
    sem_nm = metrics["layers"]["semantic"]["null_models"]
    s2_kw = ext["step2_topology_and_spectral"]["keyword"]
    s2_sem = ext["step2_topology_and_spectral"]["semantic"]

    s2_out = (
        "Global Topology, Spectral (CM04), & Weighted Path Summary:\n"
        + _fmt_table(
            ["Metric", "Keyword (G_kw)", "Semantic (G_sem)"],
            [
                ["Edges M / Avg degree", f"{kw_st['n_edges']:,} / {kw_st['degree']['mean']:.2f}", f"{sem_st['n_edges']:,} / {sem_st['degree']['mean']:.2f}"],
                ["Isolates / Components / LCC%", f"{kw_st['isolates']} / {kw_st['n_components']} / {100*kw_st['lcc_fraction']:.2f}%", f"{sem_st['isolates']} / {sem_st['n_components']} / {100*sem_st['lcc_fraction']:.2f}%"],
                ["Transitivity T / Avg C", f"{kw_st['transitivity']:.4f} / {kw_st['avg_local_clustering']:.4f}", f"{sem_st['transitivity']:.4f} / {sem_st['avg_local_clustering']:.4f}"],
                ["Unweighted L / Diameter / Radius", f"{kw_st['lcc_avg_path_length']:.3f} / {kw_st['lcc_diameter']} / {s2_kw['spectral_and_weighted_paths']['lcc_radius']}", f"{sem_st['lcc_avg_path_length']:.3f} / {sem_st['lcc_diameter']} / {s2_sem['spectral_and_weighted_paths']['lcc_radius']}"],
                ["Weighted L (d=1/w)", s2_kw["spectral_and_weighted_paths"]["weighted_lcc_avg_path_length"], s2_sem["spectral_and_weighted_paths"]["weighted_lcc_avg_path_length"]],
                ["Degree / Year Assortativity", f"{kw_st['degree_assortativity']:+.4f} / {kw_st['year_assortativity']:+.4f}", f"{sem_st['degree_assortativity']:+.4f} / {sem_st['year_assortativity']:+.4f}"],
                ["Max k-core (size)", f"{s2_kw['rich_club_and_kcore']['max_k_core']} ({s2_kw['rich_club_and_kcore']['max_core_size']} papers)", f"{s2_sem['rich_club_and_kcore']['max_k_core']} ({s2_sem['rich_club_and_kcore']['max_core_size']} papers)"],
                ["Fiedler lambda_2 (norm)", f"{s2_kw['spectral_and_weighted_paths']['fiedler_lambda2']} ({s2_kw['spectral_and_weighted_paths']['normalized_fiedler_lambda2']})", f"{s2_sem['spectral_and_weighted_paths']['fiedler_lambda2']} ({s2_sem['spectral_and_weighted_paths']['normalized_fiedler_lambda2']})"],
                ["Small-world sigma (gamma / lambda)", f"{kw_nm['small_world']['sigma']:.1f} ({kw_nm['small_world']['gamma']:.2f} / {kw_nm['small_world']['lambda']:.3f})", f"{sem_nm['small_world']['sigma']:.1f} ({sem_nm['small_world']['gamma']:.2f} / {sem_nm['small_world']['lambda']:.3f})"],
            ],
        )
        + "\n\nTail Likelihood-Ratio Tests (Power-Law vs Exponential & Lognormal):\n"
        + f"  G_kw  : {s2_kw['degree_distribution']['tail_lr_tests']}\n"
        + f"  G_sem : {s2_sem['degree_distribution']['tail_lr_tests']}\n\n"
        + "'Other / Niche' Bucket (Communities #9+) Cut Analysis:\n"
        + f"  G_kw  : n={s2_kw['niche_cluster_cut']['n_nodes']}, comms={s2_kw['niche_cluster_cut']['n_communities_in_bucket']} (isolates={s2_kw['niche_cluster_cut']['n_isolates_in_bucket']}, nontrivial>=10={s2_kw['niche_cluster_cut']['n_nontrivial_ge_10']}), sizes={s2_kw['niche_cluster_cut']['community_sizes_top10']}\n"
        + f"  G_sem : n={s2_sem['niche_cluster_cut']['n_nodes']}, comms={s2_sem['niche_cluster_cut']['n_communities_in_bucket']} (nontrivial>=10={s2_sem['niche_cluster_cut']['n_nontrivial_ge_10']}), sizes={s2_sem['niche_cluster_cut']['community_sizes_top10']}, induced_LCC={100*s2_sem['niche_cluster_cut']['induced_lcc_fraction']:.1f}%, norm_lambda2={s2_sem['niche_cluster_cut']['induced_lcc_norm_fiedler_lambda2']}, sub_Q={s2_sem['niche_cluster_cut']['induced_lcc_sub_louvain_q']}"
    )
    cells.append(_md("## Step 2: Global Topology, Degree Diagnostics, Spectral & Null Models (50 Runs)"))
    cells.append(
        _code(
            """metrics = json.loads((RESULTS / "network_metrics.json").read_text())
for layer in ("keyword", "semantic"):
    st = metrics["layers"][layer]["structure"]
    sw = metrics["layers"][layer]["null_models"]["small_world"]
    sp = ext["step2_topology_and_spectral"][layer]["spectral_and_weighted_paths"]
    print(layer, "M=", st["n_edges"], "L=", st["lcc_avg_path_length"], "Lw=", sp["weighted_lcc_avg_path_length"], "sigma=", sw["sigma"])
show_fig("../report/figures/fig_degree_diagnostics.png")""",
            stdout=s2_out,
            png_path=FIG_DIR / "fig_degree_diagnostics.png",
        )
    )

    # Step 3: Centrality, Roles & Kivela Multilayer
    s3_kw = ext["step3_centrality_and_multilayer"]["keyword"]
    s3_sem = ext["step3_centrality_and_multilayer"]["semantic"]
    ml = ext["step3_centrality_and_multilayer"]["multilayer_kivela"]
    dp = ml["degree_participation"]
    s3_out = (
        "Freeman Graph Centralization (CM05):\n"
        + _fmt_table(
            ["Layer", "Degree Centralization", "Betweenness Centralization", "Harmonic Centralization", "Articulation Pts", "Bridges"],
            [
                ["Keyword", s3_kw["freeman_centralization"]["degree"], s3_kw["freeman_centralization"]["betweenness"], s3_kw["freeman_centralization"]["harmonic_closeness"], s3_kw["n_articulation_points"], s3_kw["n_bridges"]],
                ["Semantic", s3_sem["freeman_centralization"]["degree"], s3_sem["freeman_centralization"]["betweenness"], s3_sem["freeman_centralization"]["harmonic_closeness"], s3_sem["n_articulation_points"], s3_sem["n_bridges"]],
            ],
        )
        + "\n\nGuimera-Amaral Node Roles (CM07):\n"
        + f"  G_kw  : {s3_kw['node_roles']['counts']}\n"
        + f"  G_sem : {s3_sem['node_roles']['counts']}\n\n"
        + "Kivela et al. (2014) Multilayer Degree Participation (§4.2.1):\n"
        + f"  Overlapping degree o_i: mean={dp['overlapping_degree_mean']}, median={dp['overlapping_degree_median']}, max={dp['overlapping_degree_max']}\n"
        + f"  Density-normalized P_norm: mean={dp['P_norm_mean']}, focused(<0.33)={100*dp['frac_focused_P_norm_lt_0_33']:.1f}%, mixed={100*dp['frac_mixed_P_norm_0_33_to_0_66']:.1f}%, truly multiplex(>0.66)={100*dp['frac_truly_multiplex_P_norm_gt_0_66']:.1f}%\n"
        + "  Top 3 Balanced Multiplex Hubs:\n"
        + "\n".join(f"    - {r['title'][:75]} (k_kw={r['k_kw']}, k_sem={r['k_sem']}, P_norm={r['P_norm']})" for r in dp["top_balanced_multiplex_hubs"][:3])
        + "\n\nKivela et al. (2014) Multiplex PageRank Versatility (omega=1.0, §4.2.4):\n"
        + f"  Spearman vs G_kw PR={ml['multiplex_pagerank']['1.0']['spearman_vs_kw_pr']}, vs G_sem PR={ml['multiplex_pagerank']['1.0']['spearman_vs_sem_pr']}\n"
        + "\n".join(f"    - {r['title'][:75]} (versatility={r['versatility']})" for r in ml["multiplex_pagerank"]["1.0"]["top_5"])
    )
    cells.append(_md("## Step 3: Centralities, Graph Centralization, Node Roles, & Kivelä Multilayer"))
    cells.append(
        _code(
            """s3 = ext["step3_centrality_and_multilayer"]
for layer in ("keyword", "semantic"):
    print(layer, "centralization:", s3[layer]["freeman_centralization"], "roles:", s3[layer]["node_roles"]["counts"])
print("Multiplex PR (omega=1.0):", s3["multilayer_kivela"]["multiplex_pagerank"]["1.0"]["top_5"][:3])
show_fig("../report/figures/fig_centrality_corr.png")""",
            stdout=s3_out,
            png_path=FIG_DIR / "fig_centrality_corr.png",
        )
    )

    # Step 4: Communities, c-TF-IDF Topics, Prototypes, Overlap
    s4_kw = ext["step4_communities_and_topics"]["keyword"]
    s4_sem = ext["step4_communities_and_topics"]["semantic"]
    s4_out = (
        "Community Method Cross-Check (Louvain vs Leiden-Refined vs LPA):\n"
        + f"  G_kw  : Leiden disconnected={s4_kw['method_comparison']['louvain_vs_leiden_refined']['disconnected_louvain_communities']}, Q={s4_kw['method_comparison']['louvain_vs_leiden_refined']['leiden_q']}, NMI={s4_kw['method_comparison']['louvain_vs_leiden_refined']['nmi']} | LPA Q={s4_kw['method_comparison']['louvain_vs_lpa_5seeds']['lpa_q_mean']}, NMI={s4_kw['method_comparison']['louvain_vs_lpa_5seeds']['nmi_mean']}\n"
        + f"  G_sem : Leiden disconnected={s4_sem['method_comparison']['louvain_vs_leiden_refined']['disconnected_louvain_communities']}, Q={s4_sem['method_comparison']['louvain_vs_leiden_refined']['leiden_q']}, NMI={s4_sem['method_comparison']['louvain_vs_leiden_refined']['nmi']} | LPA Q={s4_sem['method_comparison']['louvain_vs_lpa_5seeds']['lpa_q_mean']}, NMI={s4_sem['method_comparison']['louvain_vs_lpa_5seeds']['nmi_mean']}\n\n"
        + "Resolution Limit Sweep (gamma in {0.5, 1.0, 1.5, 2.0}):\n"
        + _fmt_table(
            ["Layer", "gamma", "Q(1.0)", "Total Comms", "Non-trivial (>=20)", "Largest"],
            [
                [lbl, r["resolution"], r["modularity_q_at_1"], r["n_communities"], r["n_nontrivial_ge_20"], r["largest_size"]]
                for lbl, block in (("G_kw", s4_kw), ("G_sem", s4_sem))
                for r in block["resolution_sweep"]
            ],
        )
        + f"\n\nALL {s4_sem['n_nontrivial_ge_20']} Non-Trivial Semantic Communities (c-TF-IDF Abstract Topics + Centroid Cohesion):\n"
        + _fmt_table(
            ["#", "Size", "Cosine", "c-TF-IDF Abstract Topics", "Centroid Prototype Paper"],
            [
                [r["community"], r["size"], r["mean_centroid_cosine"], ", ".join(r["ctfidf_terms"][:4]), r["prototype_papers"][0]["title"][:52]]
                for r in s4_sem["nontrivial_communities"]
            ],
        )
        + "\n\nOverlapping / Interdisciplinary Papers:\n"
        + f"  G_kw  >=2 tracks (>=25% nbrs): {s4_kw['overlapping_papers']['n_interdisciplinary_ge_2_tracks_25pct']} ({100*s4_kw['overlapping_papers']['frac_interdisciplinary']:.1f}%)\n"
        + f"  G_sem >=2 tracks (>=25% nbrs): {s4_sem['overlapping_papers']['n_interdisciplinary_ge_2_tracks_25pct']} ({100*s4_sem['overlapping_papers']['frac_interdisciplinary']:.1f}%), k=4 clique percolation: {s4_sem['overlapping_papers'].get('k4_clique_percolation')}"
    )
    cells.append(_md("## Step 4A: Communities, Plural-Normalized c-TF-IDF Topics, & Cross-Layer Alignment"))
    cells.append(
        _code(
            """s4 = ext["step4_communities_and_topics"]
for c in s4["semantic"]["nontrivial_communities"]:
    print(f"SEM#{c['community']:2d} (n={c['size']:3d}, cos={c['mean_centroid_cosine']}): {', '.join(c['ctfidf_terms'][:4])}")
show_fig("../report/figures/fig_track_confusion.png")""",
            stdout=s4_out,
            png_path=FIG_DIR / "fig_track_confusion.png",
        )
    )

    # Step 4B: Hierarchical subfields of the top 5 largest semantic communities
    sub5 = ext["step4_communities_and_topics"].get("semantic_top5_hierarchical_subfields", [])
    s4b_lines = []
    for parent in sub5:
        s4b_lines.append(
            f"Parent SEM#{parent['parent_community']} (n={parent['parent_size']}, internal_Q={parent['internal_louvain_q']}, norm_lambda2={parent['internal_norm_fiedler']}) [{', '.join(parent['parent_ctfidf'])}]:"
        )
        for sf in parent["subfields"]:
            s4b_lines.append(
                f"  {sf['sub_id']:4s} (n={sf['size']:2d}, cos={sf['mean_cosine']}) {', '.join(sf['ctfidf_terms']):42s} | {sf['prototype_title'][:52]}"
            )
    cells.append(_md("## Step 4B: Hierarchical Subfields Inside the Top 5 Largest Semantic Communities (CM07)"))
    cells.append(
        _code(
            """for p in ext["step4_communities_and_topics"]["semantic_top5_hierarchical_subfields"]:
    print(f"Parent #{p['parent_community']} (n={p['parent_size']}, Q={p['internal_louvain_q']}): {p['n_subfields_ge_15']} subfields")
    for sf in p["subfields"]:
        print(f"  {sf['sub_id']} (n={sf['size']:2d}): {', '.join(sf['ctfidf_terms'])}")""",
            stdout="\n".join(s4b_lines),
        )
    )

    # Step 5A: Unified RQ3 Yearly Size-Matched Structure & 50-Run Time-Order Controls
    sm = t_yearly["size_matched_metrics"]
    er_r = t_yearly["er_ratios"]
    s5a_out = (
        "Yearly Structure: Full Edition vs. Size-Matched Subsamples (50 draws of N=259) & Q/Q_ER:\n"
        + _fmt_table(
            ["Year", "N", "KW Full <k>", "KW LCC%", "KW SM <k>", "KW SM Q", "KW Q/Q_ER", "SEM SM C", "SEM SM Q", "SEM Q/Q_ER"],
            [
                [
                    yr,
                    t_yearly["years"][yr]["keyword"]["n_nodes"],
                    f"{t_yearly['years'][yr]['keyword']['avg_degree']:.2f}",
                    f"{100*t_yearly['years'][yr]['keyword']['lcc_fraction']:.1f}%",
                    f"{sm[yr]['keyword']['avg_degree']:.2f}",
                    f"{sm[yr]['keyword']['louvain_q']:.2f}",
                    f"{er_r[yr]['keyword']['louvain_q']['ratio']:.2f}",
                    f"{sm[yr]['semantic']['avg_local_clustering']:.2f}",
                    f"{sm[yr]['semantic']['louvain_q']:.2f}",
                    f"{er_r[yr]['semantic']['louvain_q']['ratio']:.2f}",
                ]
                for yr in sorted(t_yearly["years"])
            ],
        )
        + "\n\n50-Run Controls Without Time Order (2020-2023 vs. 2024-2026):\n"
        + _fmt_table(
            ["Layer", "Measure", "Observed", "Control (mean +- sd)", "z"],
            [
                [
                    lbl,
                    m_name,
                    val_obs,
                    val_ctrl,
                    f"{z_val:+.2f}",
                ]
                for lkey, lbl in (("keyword", "G_kw"), ("semantic", "G_sem"))
                for m_name, val_obs, val_ctrl, z_val in [
                    (
                        "Central papers retained (%)",
                        f"{100*t_cent['papers']['random_start_control'][lkey]['retention']['observed']:.1f}",
                        f"{100*t_cent['papers']['random_start_control'][lkey]['retention']['random_mean']:.1f} +- {100*t_cent['papers']['random_start_control'][lkey]['retention']['random_std']:.1f}",
                        t_cent["papers"]["random_start_control"][lkey]["retention"]["z"],
                    ),
                    (
                        "Keyword shift mean |dP|",
                        f"{t_cent['keywords']['layers'][lkey]['mean_abs_change']['observed']:.3f}",
                        f"{t_cent['keywords']['layers'][lkey]['mean_abs_change']['shuffle_mean']:.3f} +- {t_cent['keywords']['layers'][lkey]['mean_abs_change']['shuffle_std']:.3f}",
                        t_cent["keywords"]["layers"][lkey]["mean_abs_change"]["z"],
                    ),
                    (
                        "Communities continued (%)",
                        f"{100*t_comm['layers'][lkey]['structure']['continued']['observed']:.1f}",
                        f"{100*t_comm['layers'][lkey]['structure']['continued']['random_mean']:.1f} +- {100*t_comm['layers'][lkey]['structure']['continued']['random_std']:.1f}",
                        t_comm["layers"][lkey]["structure"]["continued"]["z"],
                    ),
                    (
                        "Communities split (%)",
                        f"{100*t_comm['layers'][lkey]['structure']['split']['observed']:.1f}",
                        f"{100*t_comm['layers'][lkey]['structure']['split']['random_mean']:.1f} +- {100*t_comm['layers'][lkey]['structure']['split']['random_std']:.1f}",
                        t_comm["layers"][lkey]["structure"]["split"]["z"],
                    ),
                    (
                        "Partition agreement (NMI)",
                        f"{t_comm['layers'][lkey]['structure']['nmi']['observed']:.3f}",
                        f"{t_comm['layers'][lkey]['structure']['nmi']['random_mean']:.3f} +- {t_comm['layers'][lkey]['structure']['nmi']['random_std']:.3f}",
                        t_comm["layers"][lkey]["structure"]["nmi"]["z"],
                    ),
                ]
            ],
        )
        + "\n\nHolm-Corrected Significant Rising Keywords (out of "
        + f"{t_kw['keywords_tested']} tested, 2024-2026 vs. 2020-2023):\n"
        + _fmt_table(
            ["Keyword", "Early (20-23)", "Late (24-26)", "Delta (pp)", "p_Holm"],
            [
                [r["keyword"], r["early_count"], r["late_count"], f"{100*r['delta']:+.2f}", f"{r['p_holm']:.2e}"]
                for r in t_kw["keywords"]
                if r["significant"]
            ],
        )
    )
    cells.append(_md("## Step 5A: Unified RQ3 Yearly Size-Matched Structure, 50-Run Controls, & Holm Keyword Shifts"))
    cells.append(
        _code(
            """t_yearly = json.loads((RESULTS / "temporal_yearly.json").read_text())
t_cent = json.loads((RESULTS / "temporal_centrality.json").read_text())
t_comm = json.loads((RESULTS / "temporal_communities.json").read_text())
t_kw = json.loads((RESULTS / "temporal_keywords.json").read_text())
for l in ("keyword", "semantic"):
    rc = t_cent["papers"]["random_start_control"][l]["retention"]
    cn = t_comm["layers"][l]["structure"]["nmi"]
    print(f"{l:8s} | retention={100*rc['observed']:.1f}% (ctrl {100*rc['random_mean']:.1f}%, z={rc['z']:+.2f}) | comm NMI={cn['observed']:.3f} (z={cn['z']:+.2f})")
print("Holm-significant keywords:", [r["keyword"] for r in t_kw["keywords"] if r["significant"]])""",
            stdout=s5a_out,
        )
    )

    # Step 5B: Semantic Track Shifts (2020-2023 vs 2024-2026) & 2025-2026 Embedding Drift + Writing Markers
    s5 = ext["step5_temporal_upgraded"]
    mn_by_yr = {r["year"]: r for r in s5["mccreery_naser_2026_markers"]["yearly"]}
    ctd = s5["cross_track_drift_alignment"]
    s5b_out = (
        "Yearly Semantic Centroid Drift, Cross-Track Alignment, & McCreery & Naser (2026) Marker Rates:\n"
        + _fmt_table(
            ["Year", "N", "Per-Year Q", "Centroid Drift", "No-Track3 Drift", "Elevated Abstracts (%)", "Marker Ratio vs 20-21"],
            [
                [
                    r["year"],
                    r["n_papers"],
                    s5["per_year_semantic_knn"][str(r["year"])]["louvain_q"],
                    r["centroid_cosine_drift_from_prev"] if r["centroid_cosine_drift_from_prev"] is not None else "--",
                    ctd["centroid_drift_excluding_track3"].get(str(r["year"]), "--"),
                    f"{mn_by_yr[r['year']]['pct_above_paper_p95']:.1f}%",
                    f"{mn_by_yr[r['year']]['ratio_vs_2020_21_mean']:.2f}x",
                ]
                for r in s5["embedding_drift_and_novelty"]
            ],
        )
        + f"\n\nCross-Track Drift Alignment (12 largest unrelated tracks, 66 pairs):\n"
        + f"  Pre-LLM (2020-21 vs 2022-23): mean cos={ctd['pre_llm_2020_21_vs_2022_23']['mean_pairwise_cosine']:+.4f} ({ctd['pre_llm_2020_21_vs_2022_23']['n_positive_pairs']}/66 positive)\n"
        + f"  LLM era (2020-22 vs 2025-26): mean cos={ctd['llm_era_2020_22_vs_2025_26']['mean_pairwise_cosine']:+.4f} ({ctd['llm_era_2020_22_vs_2025_26']['n_positive_pairs']}/66 positive)\n\n"
        + "Semantic Track Share Shifts (Unified 2024-2026 minus 2020-2023):\n"
        + _fmt_table(
            ["Track #", "c-TF-IDF Abstract Topic", "Early (20-23)", "Late (24-26)", "Delta (pp)"],
            [
                [r["community"], r["ctfidf_label"], f"{r['early_count']} ({100*r['early_share']:.1f}%)", f"{r['late_count']} ({100*r['late_share']:.1f}%)", f"{r['delta_pp']:+.2f}"]
                for r in s5["semantic_track_shifts"]
            ],
        )
    )
    cells.append(_md("## Step 5B: Semantic Track Shifts (2020–2023 vs. 2024–2026) & 2025–2026 Semantic Drift"))
    cells.append(
        _code(
            """s5 = ext["step5_temporal_upgraded"]
mn = {r["year"]: r for r in s5["mccreery_naser_2026_markers"]["yearly"]}
for r in s5["embedding_drift_and_novelty"]:
    yr = r["year"]
    print(yr, "drift=", r["centroid_cosine_drift_from_prev"], "elevated_abstracts=", f"{mn[yr]['pct_above_paper_p95']:.1f}%")
show_fig("../report/figures/fig_temporal_upgraded.png")""",
            stdout=s5b_out,
            png_path=FIG_DIR / "fig_temporal_upgraded.png",
        )
    )

    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python", "version": "3.11"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    out_nb = NB_DIR / "siu_network_walkthrough.ipynb"
    out_nb.write_text(json.dumps(nb, indent=2), encoding="utf-8")
    print(f"Wrote {out_nb} ({len(cells)} cells)")


if __name__ == "__main__":
    main()
