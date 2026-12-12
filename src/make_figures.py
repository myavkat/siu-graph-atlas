"""Generate publication-grade figures (PDF + PNG) from results/*.json using matplotlib."""

from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib-siu")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FIG_DIR = ROOT / "report" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

INK = "#1F2933"
SLATE = "#334E68"
ACCENT = "#B45309"
TEAL = "#0F766E"
MUTED = "#6B7280"
LIGHT = "#E5E7EB"

plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.size": 8.5,
        "axes.edgecolor": MUTED,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "axes.grid": True,
        "grid.color": LIGHT,
        "grid.linestyle": ":",
        "grid.linewidth": 0.7,
        "figure.dpi": 180,
    }
)


def _save(fig, stem: str) -> None:
    fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(FIG_DIR / f"{stem}.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def fig_degree_diagnostics(ext: dict) -> None:
    kw2 = ext["step2_topology_and_spectral"]["keyword"]
    sem2 = ext["step2_topology_and_spectral"]["semantic"]

    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.2))

    # (a) Log-log CCDF
    ax = axes[0, 0]
    for label, data, col, mk in (
        ("Keyword ($G_{\\mathrm{kw}}$)", kw2["degree_distribution"]["ccdf"], SLATE, "o"),
        ("Semantic ($G_{\\mathrm{sem}}$)", sem2["degree_distribution"]["ccdf"], ACCENT, "s"),
    ):
        ks = [r["k"] for r in data]
        ps = [r["ccdf"] for r in data]
        ax.loglog(ks, ps, marker=mk, markersize=2.2, linewidth=1.2, color=col, label=label, alpha=0.9)
    ax.axvline(10, color=ACCENT, linestyle="--", linewidth=0.8, alpha=0.6)
    ax.text(10.8, 0.015, "$k \\geq 10$ floor", fontsize=7, color=ACCENT)
    ax.set_title("(a) Degree CCDF $P(K \\geq k)$", fontsize=9, fontweight="bold")
    ax.set_xlabel("Degree $k$")
    ax.set_ylabel("$P(K \\geq k)$")
    ax.legend(frameon=False, fontsize=7.5)

    # (b) k_nn(k)
    ax = axes[0, 1]
    for label, data, col in (
        ("$G_{\\mathrm{kw}}$", kw2["degree_dependent"]["knn_of_k"], SLATE),
        ("$G_{\\mathrm{sem}}$", sem2["degree_dependent"]["knn_of_k"], ACCENT),
    ):
        ks = [r["k"] for r in data if r["count"] >= 2]
        ys = [r["mean_knn"] for r in data if r["count"] >= 2]
        ax.scatter(ks, ys, s=9, alpha=0.65, color=col, label=label)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_title("(b) Avg. Neighbor Degree $k_{nn}(k)$", fontsize=9, fontweight="bold")
    ax.set_xlabel("Degree $k$")
    ax.set_ylabel("$k_{nn}(k)$")
    ax.legend(frameon=False, fontsize=7.5)

    # (c) C(k)
    ax = axes[1, 0]
    for label, data, col in (
        ("$G_{\\mathrm{kw}}$", kw2["degree_dependent"]["c_of_k"], SLATE),
        ("$G_{\\mathrm{sem}}$", sem2["degree_dependent"]["c_of_k"], ACCENT),
    ):
        ks = [r["k"] for r in data if r["count"] >= 2]
        ys = [r["mean_c"] for r in data if r["count"] >= 2]
        ax.scatter(ks, ys, s=9, alpha=0.65, color=col, label=label)
    ax.set_xscale("log")
    ax.set_ylim(-0.02, 1.05)
    ax.set_title("(c) Local Clustering $C(k)$ vs. Degree", fontsize=9, fontweight="bold")
    ax.set_xlabel("Degree $k$")
    ax.set_ylabel("Mean $C(k)$")
    ax.legend(frameon=False, fontsize=7.5)

    # (d) Normalized Rich-Club
    ax = axes[1, 1]
    for label, data, col, mk in (
        ("$G_{\\mathrm{kw}}$", kw2["rich_club_and_kcore"]["rich_club"], SLATE, "o"),
        ("$G_{\\mathrm{sem}}$", sem2["rich_club_and_kcore"]["rich_club"], ACCENT, "s"),
    ):
        if data:
            qs = np.linspace(50, 99, len(data))
            ys = [r["phi_norm"] for r in data]
            ax.plot(qs, ys, marker=mk, markersize=4, linewidth=1.4, color=col, label=label)
    ax.axhline(1.0, color=MUTED, linestyle="--", linewidth=0.9)
    ax.set_title("(d) Normalized Rich-Club $\\phi_{\\mathrm{norm}}(k)$", fontsize=9, fontweight="bold")
    ax.set_xlabel("Degree Percentile")
    ax.set_ylabel("$\\phi_{\\mathrm{obs}} / \\phi_{\\mathrm{config}}$")
    ax.legend(frameon=False, fontsize=7.5)

    fig.tight_layout()
    _save(fig, "fig_degree_diagnostics")


def fig_centrality_corr(ext: dict) -> None:
    order = ["degree", "strength", "pagerank", "eigenvector_lcc", "katz", "harmonic", "betweenness_exact", "betweenness_weighted"]
    labels = ["Deg", "Str", "PR", "Eig", "Katz", "Harm", "Btw", "WBtw"]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1))
    for ax, layer, title in (
        (axes[0], "keyword", "(a) Keyword Layer ($G_{\\mathrm{kw}}$)"),
        (axes[1], "semantic", "(b) Semantic Layer ($G_{\\mathrm{sem}}$)"),
    ):
        mat_dict = ext["step3_centrality_and_multilayer"][layer]["spearman_matrix"]
        mat = np.array([[mat_dict[r][c] for c in order] for r in order], dtype=float)
        im = ax.imshow(mat, vmin=0.0, vmax=1.0, cmap="YlOrBr")
        ax.set_xticks(range(len(labels)))
        ax.set_yticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=40, ha="right", fontsize=7.5)
        ax.set_yticklabels(labels, fontsize=7.5)
        ax.set_title(title, fontsize=9, fontweight="bold")
        ax.grid(False)
        for i in range(len(labels)):
            for j in range(len(labels)):
                val = mat[i, j]
                txt_col = "white" if val > 0.65 else INK
                ax.text(j, i, f"{val:.2f}", ha="center", va="center", fontsize=6.2, color=txt_col)
    fig.colorbar(im, ax=axes.ravel().tolist(), shrink=0.82, label="Spearman $\\rho$")
    _save(fig, "fig_centrality_corr")


def _optimal_diagonal_order(score_mat: np.ndarray) -> tuple[list[int], list[int]]:
    """Find optimal 1-to-1 row-to-column matching maximizing diagonal sum (Kuhn-Munkres)."""
    n_rows, n_cols = score_mat.shape
    # Pad to square cost matrix for minimization (max_val - score)
    size = max(n_rows, n_cols)
    max_v = float(score_mat.max()) if score_mat.size else 1.0
    cost = np.full((size, size), max_v, dtype=np.float64)
    cost[:n_rows, :n_cols] = max_v - score_mat

    # Exact Hungarian algorithm (O(n^3), instant for 12x12)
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
    matched_cols = set()
    for j in range(1, size + 1):
        i = p[j] - 1
        col = j - 1
        if i < n_rows and col < n_cols:
            pairs.append((float(score_mat[i, col]), i, col))
            matched_cols.add(col)
    # Sort matched pairs by descending diagonal score so strongest identity matches lead top-left
    pairs.sort(key=lambda x: -x[0])
    # Separate strong 1-to-1 diagonal matches from leftover rows whose real peak is owned by another row
    strong_pairs = [(s, r, c) for s, r, c in pairs if s >= 0.18]
    weak_pairs = [(s, r, c) for s, r, c in pairs if s < 0.18]

    row_order = [r for _, r, _ in strong_pairs]
    col_order = [c for _, _, c in strong_pairs]
    col_pos = {c: pos for pos, c in enumerate(col_order)}

    # Insert any weak-diagonal row right after the row that owns its true strongest column
    for _, r, leftover_c in weak_pairs:
        best_c = int(np.argmax(score_mat[r]))
        if best_c in col_pos:
            insert_at = col_pos[best_c] + 1
            row_order.insert(insert_at, r)
            # Shift recorded positions for subsequent insertions
            col_pos = {c: (p + 1 if p >= insert_at else p) for c, p in col_pos.items()}
        else:
            row_order.append(r)
        if leftover_c not in col_order:
            col_order.append(leftover_c)

    # Append any remaining unmatched semantic columns on the far right (sorted by total overlap)
    unmatched = [c for c in range(n_cols) if c not in col_order]
    unmatched.sort(key=lambda c: -float(score_mat[:, c].sum()))
    col_order.extend(unmatched)
    return row_order, col_order, len(strong_pairs)


def fig_track_confusion(ext: dict) -> None:
    s4 = ext["step4_communities_and_topics"]
    cm = s4["track_confusion_matrix"]
    counts = np.array(cm["counts"], dtype=float)
    kw_meta = s4["keyword"]["nontrivial_communities"][: counts.shape[0]]
    sem_meta = s4["semantic"]["nontrivial_communities"][: counts.shape[1]]

    kw_keys = [
        f"{m['ctfidf_terms'][0]}/{m['ctfidf_terms'][1]} (KW#{m['community']})"
        for m in kw_meta
    ]
    sem_keys = [
        f"{m['ctfidf_terms'][0]}/{m['ctfidf_terms'][1]} (S#{m['community']})"
        for m in sem_meta
    ]

    # Diagonalize via optimal 1-to-1 matching on row share (identity-like alignment)
    raw_row_frac = counts / np.maximum(counts.sum(axis=1, keepdims=True), 1.0)
    row_order, col_order, n_strong = _optimal_diagonal_order(raw_row_frac)

    counts = counts[np.ix_(row_order, col_order)]
    kw_labels = [kw_keys[i] for i in row_order]
    sem_labels = [sem_keys[j] for j in col_order]

    # Row-normalize for color intensity while showing exact paper counts
    row_frac = counts / np.maximum(counts.sum(axis=1, keepdims=True), 1.0)
    fig, ax = plt.subplots(figsize=(7.4, 4.4))
    im = ax.imshow(row_frac, vmin=0.0, vmax=0.85, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(sem_labels)))
    ax.set_yticks(range(len(kw_labels)))
    ax.set_xticklabels(sem_labels, rotation=38, ha="right", fontsize=7.2)
    ax.set_yticklabels(kw_labels, fontsize=7.4)
    ax.set_title("Cross-Layer Track Alignment (Diagonal-Matched by Row Share; Counts)", fontsize=9.1, fontweight="bold")
    ax.grid(False)
    for i in range(counts.shape[0]):
        for j in range(counts.shape[1]):
            c = int(counts[i, j])
            if c > 0:
                txt_col = "white" if row_frac[i, j] > 0.45 else INK
                ax.text(j, i, str(c), ha="center", va="center", fontsize=6.8, color=txt_col)
            else:
                ax.text(j, i, "0", ha="center", va="center", fontsize=6.4, color="#9CA3AF")
    # Subtle divider separating the 10x10 primary block from the 2 extra semantic-only columns
    if counts.shape[1] > counts.shape[0]:
        ax.axvline(counts.shape[0] - 0.5, color=ACCENT, linestyle="--", linewidth=1.0, alpha=0.75)
    fig.colorbar(im, ax=ax, shrink=0.85, label="Row Share")
    fig.tight_layout()
    _save(fig, "fig_track_confusion")


def fig_temporal_upgraded(ext: dict, temporal_core: dict) -> None:
    step5 = ext["step5_temporal_upgraded"]
    drift_rows = step5["embedding_drift_and_novelty"]
    marker_rows = step5["mccreery_naser_2026_markers"]["yearly"]
    years = [str(r["year"]) for r in marker_rows]
    drift_vals = [r["centroid_cosine_drift_from_prev"] for r in drift_rows]
    marker_pct = [r["pct_above_paper_p95"] for r in marker_rows]

    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.35))

    # (a) Yearly semantic centroid drift + McCreery & Naser (2026) elevated-abstract rate
    ax = axes[0]
    x = np.arange(len(years))
    valid_x = [i for i, v in enumerate(drift_vals) if v is not None]
    valid_d = [drift_vals[i] * 1000.0 for i in valid_x]  # x10^-3 for readable ticks
    ax.plot(valid_x, valid_d, "o-", color=SLATE, linewidth=1.7, markersize=5, label="Centroid drift ($\\times 10^{-3}$)")
    ax.set_xticks(x)
    ax.set_xticklabels(years, fontsize=7.8)
    ax.set_ylim(0, 4.4)
    ax.set_ylabel("Yearly Centroid Drift ($1 - \\cos$, $\\times 10^{-3}$)", color=SLATE)
    ax.tick_params(axis="y", colors=SLATE)
    ax.set_title("(a) Semantic Drift & Writing-Marker Rate", fontsize=9, fontweight="bold")

    ax2 = ax.twinx()
    ax2.bar(x, marker_pct, width=0.46, color=ACCENT, alpha=0.26, edgecolor=ACCENT, linewidth=0.9, label="Elevated abstracts (%)")
    ax2.plot(x, marker_pct, "s--", color=ACCENT, linewidth=1.3, markersize=4.2)
    ax2.set_ylim(0, 48)
    ax2.set_ylabel("Abstracts $\\geq$ Pre-LLM 95th Pct. (%)", color=ACCENT)
    ax2.tick_params(axis="y", colors=ACCENT)
    ax2.grid(False)

    # Annotate the 2025 peak cleanly away from legend and markers
    ax.annotate("2025 peak\n(3.54)", xy=(4.95, valid_d[4]), xytext=(2.45, 2.85),
                arrowprops=dict(arrowstyle="->", color=SLATE, lw=0.9), fontsize=6.6, color=SLATE)
    ax2.text(5, marker_pct[5] + 1.2, f"{marker_pct[5]:.1f}%", ha="center", va="bottom", fontsize=6.6, color=ACCENT, fontweight="bold")
    ax2.text(6, marker_pct[6] - 2.2, f"{marker_pct[6]:.1f}%", ha="center", va="top", fontsize=6.5, color=ACCENT, fontweight="bold")

    lines1, lbl1 = ax.get_legend_handles_labels()
    lines2, lbl2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, lbl1 + lbl2, loc="upper left", frameon=True, facecolor="white", framealpha=0.92, fontsize=6.5)

    # (b) Semantic track share shifts (top 5 emerging + top 5 declining, unified 2020-23 vs 2024-26)
    ax = axes[1]
    shifts = step5["semantic_track_shifts"]
    top_up = shifts[:5]
    top_dn = shifts[-5:]
    combined = list(reversed(top_dn)) + list(reversed(top_up))
    y_pos = np.arange(len(combined))
    vals = [r["delta_pp"] for r in combined]
    lbls = [f"S{r['community']}: {', '.join(r['ctfidf_label'].split(', ')[:2])}" for r in combined]
    cols = [ACCENT if v > 0 else SLATE for v in vals]
    ax.barh(y_pos, vals, color=cols, height=0.68)
    ax.axvline(0, color=INK, linewidth=0.8)
    ax.set_xlim(-6.8, 4.5)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(lbls, fontsize=7.0)
    ax.set_xlabel("Share Shift, 2024\u20132026 minus 2020\u20132023 (pp)")
    ax.set_title("(b) Semantic Track Share Shifts", fontsize=9, fontweight="bold")
    for i, v in enumerate(vals):
        ha = "left" if v >= 0 else "right"
        offset = 0.14 if v >= 0 else -0.14
        ax.text(v + offset, i, f"{v:+.2f}", va="center", ha=ha, fontsize=6.6)

    fig.tight_layout()
    _save(fig, "fig_temporal_upgraded")


def main() -> None:
    ext = json.loads((RESULTS / "extended_metrics.json").read_text(encoding="utf-8"))
    temporal_core = json.loads((RESULTS / "temporal.json").read_text(encoding="utf-8"))
    fig_degree_diagnostics(ext)
    fig_centrality_corr(ext)
    fig_track_confusion(ext)
    fig_temporal_upgraded(ext, temporal_core)
    print("Generated 4 figures in", FIG_DIR)


if __name__ == "__main__":
    main()
