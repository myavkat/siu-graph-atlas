# SIU Graph Atlas

Two aligned paper networks for 2,628 papers from the IEEE SIU conference
(Signal Processing and Communications Applications, 2020-2026). The keyword
layer links papers that share normalized keywords, weighted by Jaccard index.
The semantic layer links each paper to its symmetric k-nearest neighbours in
`google/embeddinggemma-2` embedding space (k = 10, cosine similarity).

The project compares the two layers on topology, null-model deviation,
community structure, cross-layer agreement, and topical change over time.

Not affiliated with SIU or IEEE.

## Key results

| Metric | Keyword | Semantic |
|---|---:|---:|
| Nodes | 2,628 | 2,628 |
| Edges | 61,575 | 19,692 |
| Average degree | 46.86 | 14.99 |
| Transitivity | 0.5189 | 0.3081 |
| Average local clustering | 0.5144 | 0.3507 |
| Largest component | 97.95% | 100.00% |
| Weighted Louvain Q (mean, 10 seeds) | 0.5766 | 0.7546 |
| Weighted communities (mean, 10 seeds) | 64.9 ± 0.9 | 15.2 ± 0.8 |
| Clustering z vs. configuration null | 482.0 | 1,097.9 |

- Corpus: 2,630 OpenAlex records; 2 normalized-title duplicates removed; N =
  2,628 papers. 13 records lack an abstract and use the title text only.
- Null models: 20 Erdos-Renyi and 20 degree-preserving configuration graphs per
  layer. Semantic degree assortativity is the one metric close to its null
  (z = 1.9); all clustering, path-length, and modularity scores are far above it.
- Cross-layer: edge Jaccard 0.0830, overlap coefficient 0.3163, community NMI
  0.3030, ARI 0.1894. Keyword and semantic structure are complementary.
- Topic shift, 2020-2022 to 2024-2026 (paper share): large language models
  +4.73 pp, vision transformers +1.92 pp, 6G +1.51 pp; CNNs -2.63 pp, 5G -1.45 pp.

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
| `src/corpus.py` | Load, normalize, and deduplicate the corpus |
| `src/graphs.py` | Keyword Jaccard and semantic k-NN graph builders |
| `src/analyze.py` | Topology, null models, communities, centrality, temporal |
| `src/run_all.py` | Full pipeline; writes `results/` |
| `src/export_viz_data.py` | Atlas layout export for the deck |
| `src/build_presentation.py` | Deck generator |
| `results/` | Verified metrics, `summary.md`, and `embedding_info.json` |
| `report/main.tex`, `report/main.pdf` | IEEE two-column conference report |
| `presentation/index.html` | Self-contained interactive 16:9 deck |

## Run the pipeline

```sh
python src/run_all.py
```

The script rebuilds both layers and writes the JSON metrics and `summary.md` to
`results/`. It needs Python 3 with `networkx`, `numpy`, `scipy`, and
`scikit-learn`, plus the cached embedding matrix `results/embeddinggemma2.npy`
(2,628 x 768, float32, L2-normalized). The matrix is git-ignored because of its
7.8 MB size; `results/embedding_info.json` records the model and encoding
settings used to build it. The recorded analysis run took 49.0 s; encoding the
2,628 documents on CPU took 1,143.9 s.

## Report and presentation

- `report/main.pdf` is the two-page IEEE two-column report; the LaTeX source is
  `report/main.tex`.
- Open `presentation/index.html` in a browser. The file embeds its own 2D
  layouts and a 3,500-edge backbone per layer, so it runs from `file://` with no
  server and no network access.

## Authors

Mehmet Yavuz Katrancı and Şamil Bilal Özaydın.

## License

- Code: MIT, see [LICENSE](LICENSE).
- Report, figures, and derived data: CC BY 4.0.
- Source data: OpenAlex, CC0.
