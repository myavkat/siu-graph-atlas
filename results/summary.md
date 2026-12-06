# SIU 2020-2026 paper networks

Runtime: **49.0 s** | Null runs: 20 | Louvain stability seeds: 0-9 | Report seed: 42

## Corpus

- Raw records: 2630; **N = 2628** papers after dropping 2 normalized-title duplicates.
- Years: 2020: 492, 2021: 296, 2022: 333, 2023: 259, 2024: 344, 2025: 364, 2026: 540.
- Empty abstracts (title-only text): 13; keyword vocabulary: 10,105; mean keywords/paper: 7.06.
- Dropped duplicates: `W4237384303` (kept `W3193849115`); `W4386214818` (kept `W4245789326`).

## Semantic embedding

- Model `google/embeddinggemma-2` (768-d), cpu (float32), batch 32, max 512 tokens, L2-normalized; one vector per paper's title + abstract.
- Encoding device: **cpu**; encode time **1143.9 s** for 2,628 documents; matrix `results/embeddinggemma2.npy` (2628, 768).

## Layer overview

| Metric | Keyword | Semantic |
|---|---:|---:|
| N | 2628 | 2628 |
| M | 61,575 | 19,692 |
| Density | 0.01784 | 0.00571 |
| Average degree | 46.86 | 14.99 |
| Median degree | 28.0 | 13.0 |
| Max degree | 305 | 82 |
| Isolated nodes | 52 | 0 |
| Components | 54 | 1 |
| LCC size | 2574 (97.95%) | 2628 (100.00%) |
| Transitivity | 0.5189 | 0.3081 |
| Avg local clustering | 0.5144 | 0.3507 |
| LCC avg path length | 2.9455 | 4.5352 |
| LCC diameter | 10 | 9 |
| Degree assortativity | +0.4113 | +0.0117 |
| Year assortativity | +0.1242 | +0.1340 |

## Heavy-tail diagnostics

| Layer | Skew | p90 | p99 | Discrete alpha (k_min, KS, n_tail) | Continuous alpha (k_min, KS, n_tail) |
|---|---:|---:|---:|---|---|
| Keyword | 1.595 | 117.00 | 217.73 | 4.814 (124, 0.067, 245) | 4.718 (122, 0.061, 250) |
| Semantic | 2.618 | 22.00 | 36.00 | 4.849 (18, 0.036, 603) | 6.474 (27, 0.112, 134) |

## Communities (Louvain)

| Layer | Mode | Q mean ± sd | Communities mean ± sd | Pairwise NMI |
|---|---|---:|---:|---:|
| Keyword | weighted | 0.5766 ± 0.0020 | 64.9 ± 0.9 | 0.7450 |
| Semantic | weighted | 0.7546 ± 0.0024 | 15.2 ± 0.8 | 0.8468 |

Weighted Louvain is the primary partition. Unweighted Q at seed 42: keyword 0.5536, semantic 0.7532.

### Keyword largest communities (weighted, seed 42)

| # | Size | Top keywords (papers) |
|---:|---:|---|
| 1 | 383 | support vector machine (64), random forest (51), artificial neural networks (50), feature selection (43), k-nearest neighbors (39) |
| 2 | 363 | transfer learning (51), u-net (30), class imbalance (29), generative adversarial networks (28), data augmentation (24) |
| 3 | 273 | turkish language (70), large language models (57), bert (35), fine-tuning (19), transformer models (18) |
| 4 | 268 | anomaly detection (33), fpga implementation (26), internet of things (21), energy efficiency (19), federated learning (17) |
| 5 | 256 | bit error rate (69), visible light communication (33), reconfigurable intelligent surface (29), non-orthogonal multiple access (27), rayleigh fading (24) |
| 6 | 224 | deep reinforcement learning (16), reinforcement learning (14), vision-language models (12), k-means clustering (11), clustering (8) |
| 7 | 201 | 5g (39), microstrip patch antenna (14), turkey (14), antenna gain (13), x-band (11) |
| 8 | 191 | object detection (58), deep learning (41), unmanned aerial vehicles (30), kalman filter (10), faster r-cnn (9) |

### Semantic largest communities (weighted, seed 42)

| # | Size | Top keywords (papers) |
|---:|---:|---|
| 1 | 350 | object detection (42), convolutional neural networks (33), transfer learning (17), semantic segmentation (14), image classification (13) |
| 2 | 282 | reconfigurable intelligent surface (21), electronic warfare (19), software-defined radio (17), convolutional neural networks (16), direction of arrival estimation (12) |
| 3 | 239 | turkish language (69), large language models (45), bert (32), text classification (19), sentiment analysis (18) |
| 4 | 221 | convolutional neural networks (36), u-net (28), transfer learning (21), vision transformer (19), computer-aided diagnosis (15) |
| 5 | 211 | xgboost (17), lstm (16), random forest (14), time series forecasting (11), predictive maintenance (10) |
| 6 | 200 | bit error rate (58), visible light communication (31), non-orthogonal multiple access (27), rayleigh fading (18), outage probability (17) |
| 7 | 183 | 5g (26), wireless sensor networks (16), 6g (15), unmanned aerial vehicles (11), energy efficiency (10) |
| 8 | 150 | deep reinforcement learning (15), autonomous vehicles (8), robotic manipulation (8), mobile robots (7), reinforcement learning (7) |

## Semantic k-NN sensitivity

| k | M | Avg degree | LCC % | Avg clustering | Louvain Q |
|---:|---:|---:|---:|---:|---:|
| 5 | 10,013 | 7.62 | 100.00% | 0.3303 | 0.8011 |
| 10 | 19,692 | 14.99 | 100.00% | 0.3507 | 0.7530 |
| 15 | 29,340 | 22.33 | 100.00% | 0.3592 | 0.7311 |
| 20 | 38,808 | 29.53 | 100.00% | 0.3670 | 0.7093 |

## Null models (20 runs, seed 42)

| Layer | Null | Metric | Observed | Null mean ± sd | z |
|---|---|---|---:|---:|---:|
| Keyword | er | transitivity | 0.5189 | 0.0178 ± 0.0001 | 3712.5 |
| Keyword | er | avg_local_clustering | 0.5144 | 0.0178 ± 0.0001 | 3581.7 |
| Keyword | er | lcc_avg_path_length | 2.9455 | 2.4077 ± 0.0037 | 144.0 |
| Keyword | er | louvain_q | 0.5536 | 0.1281 ± 0.0023 | 182.4 |
| Keyword | configuration | transitivity | 0.5189 | 0.0796 ± 0.0003 | 1279.4 |
| Keyword | configuration | avg_local_clustering | 0.5144 | 0.0726 ± 0.0009 | 482.0 |
| Keyword | configuration | lcc_avg_path_length | 2.9455 | 2.5187 ± 0.0046 | 92.6 |
| Keyword | configuration | degree_assortativity | 0.4113 | 0.0160 ± 0.0027 | 147.3 |
| Keyword | configuration | louvain_q | 0.5536 | 0.1073 ± 0.0013 | 346.3 |
| Semantic | er | transitivity | 0.3081 | 0.0056 ± 0.0002 | 1482.6 |
| Semantic | er | avg_local_clustering | 0.3507 | 0.0056 ± 0.0002 | 1875.1 |
| Semantic | er | lcc_avg_path_length | 4.5352 | 3.1913 ± 0.0055 | 242.5 |
| Semantic | er | louvain_q | 0.7532 | 0.2134 ± 0.0023 | 231.5 |
| Semantic | configuration | transitivity | 0.3081 | 0.0075 ± 0.0003 | 1125.5 |
| Semantic | configuration | avg_local_clustering | 0.3507 | 0.0076 ± 0.0003 | 1097.9 |
| Semantic | configuration | lcc_avg_path_length | 4.5352 | 3.1572 ± 0.0029 | 471.8 |
| Semantic | configuration | degree_assortativity | 0.0117 | -0.0016 ± 0.0068 | 1.9 |
| Semantic | configuration | louvain_q | 0.7532 | 0.2183 ± 0.0076 | 70.1 |

### Small-world quotient (vs. ER null means)

| Layer | gamma = C/C_ER | lambda = L/L_ER | sigma = gamma/lambda |
|---|---:|---:|---:|
| Keyword | 28.90 | 1.223 | 23.6 |
| Semantic | 62.67 | 1.421 | 44.1 |

Note: null-model z-scores for `louvain_q` use the unweighted observed Q; topological metrics are unweighted. Weighted Q is reported above. Configuration nulls use `nswap=M`, `max_tries=20*M`. Null LCC path lengths use exact BFS from 256 evenly spaced sources; the observed graphs use all sources.

## Cross-layer comparison

| Measure | Value |
|---|---:|
| Shared nodes | 2628 |
| Keyword edges | 61,575 |
| Semantic edges | 19,692 |
| Common edges | 6,228 |
| Edge Jaccard | 0.0830 |
| Overlap coefficient | 0.3163 |
| Spearman degree | +0.2798 |
| Spearman PageRank | +0.2480 |
| Spearman betweenness | +0.1112 |
| Community NMI | 0.3030 |
| Community ARI | 0.1894 |

## Centrality leaders (top 1 of 5 per metric)

| Layer | Metric | Paper | Score |
|---|---|---|---:|
| Keyword | degree | Sentiment Analysis with Five Emotion Categories on YouTube Usin… (W4413462467) | 305.000000 |
| Keyword | pagerank | Hand-Gun Detection in Images with Transfer Learning-Based Convo… (W3135818718) | 0.001652 |
| Keyword | betweenness | Handover Method Based on Time Series Analysis (W4386212602) | 0.013477 |
| Semantic | degree | Comparison of Object Tracking Methods and Performance Analysis … (W3183436883) | 82.000000 |
| Semantic | pagerank | Comparison of Object Tracking Methods and Performance Analysis … (W3183436883) | 0.001814 |
| Semantic | betweenness | Comparison of Object Tracking Methods and Performance Analysis … (W3183436883) | 0.023334 |

Full top-5 lists are in `network_metrics.json`. Betweenness is approximate (k=400 sources, seed 42).

## Temporal evolution

| Year | Layer | N | M | Avg k | LCC % | Avg clustering | Louvain Q |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2020 | keyword | 492 | 2,236 | 9.09 | 82.72% | 0.4287 | 0.6340 |
| 2020 | semantic | 492 | 831 | 3.38 | 85.77% | 0.2855 | 0.8463 |
| 2021 | keyword | 296 | 1,167 | 7.89 | 78.72% | 0.3779 | 0.6068 |
| 2021 | semantic | 296 | 323 | 2.18 | 43.24% | 0.2078 | 0.8740 |
| 2022 | keyword | 333 | 910 | 5.47 | 73.27% | 0.3614 | 0.6960 |
| 2022 | semantic | 333 | 375 | 2.25 | 58.56% | 0.2050 | 0.8901 |
| 2023 | keyword | 259 | 667 | 5.15 | 70.66% | 0.4293 | 0.7259 |
| 2023 | semantic | 259 | 210 | 1.62 | 13.51% | 0.1994 | 0.9367 |
| 2024 | keyword | 344 | 1,187 | 6.90 | 83.14% | 0.4231 | 0.6290 |
| 2024 | semantic | 344 | 361 | 2.10 | 45.35% | 0.2363 | 0.9102 |
| 2025 | keyword | 364 | 1,826 | 10.03 | 89.29% | 0.4329 | 0.5813 |
| 2025 | semantic | 364 | 487 | 2.68 | 57.69% | 0.2761 | 0.8854 |
| 2026 | keyword | 540 | 2,886 | 10.69 | 91.85% | 0.4405 | 0.6093 |
| 2026 | semantic | 540 | 1,095 | 4.06 | 91.67% | 0.3047 | 0.8235 |

### Keyword share shift (2020-2022 vs 2024-2026)

Keywords with at least 5 papers in either period; shares are paper fractions.

| Direction | Keyword | Early | Late | Delta (pp) |
|---|---|---:|---:|---:|
| emerging | large language models | 0 (0.00%) | 59 (4.73%) | +4.73 |
| emerging | class imbalance | 14 (1.25%) | 41 (3.29%) | +2.04 |
| emerging | vision transformer | 0 (0.00%) | 24 (1.92%) | +1.92 |
| emerging | xgboost | 8 (0.71%) | 29 (2.32%) | +1.61 |
| emerging | 6g | 1 (0.09%) | 20 (1.60%) | +1.51 |
| emerging | retrieval-augmented generation | 0 (0.00%) | 18 (1.44%) | +1.44 |
| emerging | shap | 2 (0.18%) | 19 (1.52%) | +1.34 |
| emerging | explainable ai | 3 (0.27%) | 20 (1.60%) | +1.33 |
| emerging | ensemble learning | 5 (0.45%) | 22 (1.76%) | +1.32 |
| emerging | random forest | 19 (1.69%) | 36 (2.88%) | +1.19 |
| declining | convolutional neural networks | 69 (6.16%) | 44 (3.53%) | -2.63 |
| declining | 5g | 27 (2.41%) | 12 (0.96%) | -1.45 |
| declining | transfer learning | 37 (3.30%) | 24 (1.92%) | -1.38 |
| declining | non-orthogonal multiple access | 19 (1.69%) | 4 (0.32%) | -1.37 |
| declining | bit error rate | 35 (3.12%) | 22 (1.76%) | -1.36 |
| declining | fpga implementation | 20 (1.78%) | 7 (0.56%) | -1.22 |
| declining | k-nearest neighbors | 25 (2.23%) | 13 (1.04%) | -1.19 |
| declining | recurrent neural networks | 16 (1.43%) | 3 (0.24%) | -1.19 |
| declining | support vector machine | 41 (3.66%) | 31 (2.48%) | -1.17 |
| declining | word embeddings | 14 (1.25%) | 2 (0.16%) | -1.09 |

## Sanity checks and caveats

- All 17 assertions passed: N=2628, 2 duplicates dropped, aligned node sets, simple graphs, weights in (0, 1], positive edge counts, finite metrics.
- Betweenness is approximate (k=400 sources); PageRank uses edge weights.
- Null LCC path lengths use 256 sampled BFS sources; the observed LCC path lengths use every source.
- Power-law fits are tail-only MLEs; the continuous fit treats integer degrees as continuous, so its KS distance is not directly comparable.
- Configuration-null Q is unweighted; weighted Louvain Q is reported separately.
- Keyword layer is disconnected: 52 isolates, 54 components, LCC 97.95%.
- 13 papers have empty abstracts; their text is the title only.
- Semantic 2023 induced subgraph has LCC 13.51%; yearly Q values are inflated by many small components.
- Continuous power-law fit for the semantic layer is poor (KS=0.112); the discrete fit is better (KS=0.036).
- `joblib` emitted a non-fatal permission warning and ran serially; results are unaffected.

## Files

`corpus_summary.json`, `network_metrics.json`, `sensitivity_knn.json`, `communities.json`, `cross_layer.json`, `temporal.json`, `embedding_info.json`, `summary.md`.
