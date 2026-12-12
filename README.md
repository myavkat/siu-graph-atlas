# SIU Graph Atlas

Two aligned, weighted paper networks for 2,628 papers from the IEEE SIU
conference (Signal Processing and Communications Applications, 2020-2026). The
keyword layer (`G_kw`) links papers that share synonym-cleaned keywords,
weighted by Jaccard index. The semantic layer (`G_sem`) links each paper to its
symmetric k-nearest neighbors in `google/embeddinggemma-2` embedding space
(`k = 10`, cosine similarity).

The project compares both layers on global and weighted topology, null-model
deviation, community and topic structure, centrality and functional roles,
multiplex versatility, and controlled temporal change across 2020-2026.

Not affiliated with SIU or IEEE.

## Key results

| Metric | Keyword (`G_kw`) | Semantic (`G_sem`) |
|---|---:|---:|
| Nodes | 2,628 | 2,628 |
| Edges | 62,371 | 19,692 |
| Average degree | 47.47 | 14.99 |
| Transitivity | 0.5177 | 0.3081 |
| Average local clustering | 0.5166 | 0.3507 |
| Unweighted LCC path length | 2.94 | 4.54 |
| Weighted LCC path length (`d = 1/w`) | 34.25 | 5.12 |
| Largest component | 97.95% | 100.00% |
| Degree assortativity | +0.4008 | +0.0117 |
| Weighted Louvain Q (mean, 10 seeds) | 0.5754 ± 0.0016 | 0.7546 ± 0.0024 |
| Weighted communities (mean, 10 seeds) | 64.4 ± 0.8 | 15.2 ± 0.8 |
| Small-world quotient (`sigma` vs. ER) | 23.3 | 43.6 |
| Clustering `z` vs. configuration null | 468.5 | 1,453.7 |

- **Corpus and cleaning**: 2,630 OpenAlex conference-paper records; 2
  normalized-title duplicates removed (`N = 2,628`). 13 records lack an
  abstract and use title text only. Keyword cleaning merges 7 exact acronym
  pairs and drops the geographic tag `turkey`, leaving 10,097 unique keywords
  (mean 7.05 per paper).
- **Null models (RQ1)**: 50 Erdos-Renyi and 50 degree-preserving configuration
  graphs (`2M` swaps) per layer. Both layers show strong small-world clustering
  and community modularity (`z > 88`) without scale-free power-law degree tails.
  Semantic degree assortativity is the sole metric near its null (`z = 2.0`),
  while keyword assortativity is strongly positive (`z = 103.6`).
- **Cross-layer and multilayer structure (RQ2)**: 6,244 shared edges (Jaccard
  `0.0824`, overlap coefficient `0.3171`), community NMI `0.2890`, ARI `0.1752`,
  and zero shared top-5 central papers. `G_kw` has 10 non-trivial communities
  (`>= 20` papers), 52 isolates, 79 articulation points, and 27 connector hubs
  vs. 8 provincial hubs. `G_sem` forms 15 coherent c-TF-IDF research tracks
  (100% coverage), 0 articulation points, and 81 provincial hubs vs. 2 connector
  hubs. Multiplex PageRank versatility (`omega = 1.0`) bridges single-layer
  PageRank disagreement (`rho = +0.2483`) with `rho = 0.731` (`G_kw`) and
  `rho = 0.790` (`G_sem`).
- **Temporal change, 2020-2023 vs. 2024-2026 (RQ3)**: Controlling for edition
  size (`N = 259`, 50 subsamples) and testing against 50-run controls without
  time order shows stable yearly structure, central-paper retention, overall
  keyword mobility, and community persistence. Topic shares shift clearly: four
  cleaned keywords rise significantly after Holm correction (large language
  models `+4.73 pp`, vision transformer `+1.56 pp`, retrieval-augmented
  generation `+1.44 pp`, vision-language models `+1.12 pp`), while wireless and
  optical communications contracts significantly across both layers (`-5.18 pp`
  in semantic Track #6; radar/EW `+3.06 pp`, Turkish NLP/LLMs `+2.52 pp`,
  medical segmentation `+2.30 pp`). Dense embeddings also show a corpus-wide
  2025-2026 centroid drift (`2.8x` jump in 2025, aligned across all 12 largest
  tracks) matching rising academic writing markers.

## Data

- 2,630 records from OpenAlex conference source `S4363607818`, snapshot
  2026-11-12.
- Fields: OpenAlex work ID, DOI, year, title, abstract, keywords.
- OpenAlex data is CC0. If you use it, cite OpenAlex: Priem, J., Piwowar, H., &
  Orr, R. (2022). *OpenAlex: A fully-open index of scholarly works, authors,
  venues, institutions, and concepts*. [arXiv:2205.01833](https://arxiv.org/abs/2205.01833).

## Repository structure

| Path | Contents |
|---|---|
| `data/siu_papers_2020_2026.csv` | OpenAlex corpus snapshot, 2,630 records |
| `src/collect_siu.py` | OpenAlex collector that rebuilds the CSV |
| `src/corpus.py` | Load, normalize, clean keywords, and deduplicate the corpus |
| `src/graphs.py` | Keyword Jaccard and semantic k-NN graph builders |
| `src/analyze.py` | Core topology, 50-run null models, communities, centrality |
| `src/run_all.py` | Core pipeline; writes base `results/` files and `summary.md` |
| `src/extended_analyze.py`, `src/run_extended.py` | Weighted, spectral, role, multilayer, c-TF-IDF, and drift analyses (`results/extended_metrics.json`) |
| `src/temporal_yearly.py`, `src/temporal_centrality.py`, `src/temporal_communities.py`, `src/temporal_keywords.py` | Unified 50-run controlled temporal analyses (`results/temporal_*.json`) |
| `src/make_figures.py` | Generates publication figures in `report/figures/` |
| `src/build_notebook.py` | Builds the pre-executed walkthrough notebook |
| `src/export_viz_data.py`, `src/build_presentation.py` | Atlas layout export and interactive deck generator |
| `results/` | Verified JSON metrics, `summary.md`, `embedding_info.json`, and cached `embeddinggemma2.npy` |
| `report/main.tex`, `report/main.pdf`, `report/figures/` | 13-page IEEE two-column conference report and figures |
| `notebooks/siu_network_walkthrough.ipynb` | Pre-executed interactive walkthrough notebook |
| `presentation/index.html` | Self-contained interactive 16:9 deck |

## Run the pipeline

```sh
python src/run_all.py
python src/run_extended.py
python src/temporal_yearly.py
python src/temporal_centrality.py
python src/temporal_communities.py
python src/temporal_keywords.py
python src/make_figures.py
```

`src/run_all.py` rebuilds both layers and writes the core JSON metrics and
`summary.md` to `results/` (recorded runtime: `204.5 s` with 50 null runs). The
extended and temporal scripts produce `results/extended_metrics.json` and
`results/temporal_{yearly,centrality,communities,keywords}.json`.

The scripts require Python 3 with `networkx`, `numpy`, `scipy`, `scikit-learn`,
and `matplotlib` (for `make_figures.py`). The cached embedding matrix
`results/embeddinggemma2.npy` (`2,628 x 768`, `float32`, L2-normalized) is
tracked in the repository; `results/embedding_info.json` records the model and
encoding settings used to build it (CPU encoding took `1,143.9 s`).

## Report, notebook, and presentation

- `report/main.pdf` is the 13-page IEEE two-column conference report (5 figures,
  8 tables); the LaTeX source is `report/main.tex`.
- `notebooks/siu_network_walkthrough.ipynb` walks through the full pipeline with
  pre-executed outputs.
- Open `presentation/index.html` in a browser. The file embeds its own 2D
  layouts and a 3,500-edge backbone per layer, so it runs from `file://` with no
  server and no network access.

## Authors

Mehmet Yavuz Katrancı and Şamil Bilal Özaydın.

## License

- Code: MIT, see [LICENSE](LICENSE).
- Report, figures, and derived data: CC BY 4.0.
- Source data: OpenAlex, CC0.
