---
theme: default
title: SIU 2020-2026 Paper Networks
aspectRatio: 16/9
canvasWidth: 980
colorSchema: light
routerMode: hash
twoslash: false
highlighter: shiki
transition: fade-out
mdc: true
class: cover-slide
---

# Structural, Semantic, and Multilayer Paper Networks

<div class="text-[16px] text-[#6B7280] mt-2">
IEEE Signal Processing and Communications Applications Conference (SIU, 2020-2026)
</div>

<div class="grid grid-cols-3 gap-3 mt-8 max-w-[680px]">
  <div class="soft-card">
    <div class="kpi-val">2,628</div>
    <div class="kpi-lbl">Deduplicated OpenAlex papers</div>
  </div>
  <div class="soft-card">
    <div class="kpi-val">2 Layers</div>
    <div class="kpi-lbl">Keyword Jaccard + EmbeddingGemma 2</div>
  </div>
  <div class="soft-card">
    <div class="kpi-val">50 Runs</div>
    <div class="kpi-lbl">Null models and temporal controls</div>
  </div>
</div>

<div class="text-[13px] text-[#6B7280] mt-8">
Mehmet Yavuz Katranci and Samil Bilal Ozaydin | Complex Networks Project
</div>

<!--
[Presenter 1 | 0:00-0:45]
Welcome. Over the next 18-20 minutes, we present our complex network study of 2,628 papers from seven editions of IEEE SIU (2020-2026).
We built two aligned paper-paper networks over the exact same nodes: one from cleaned keywords, one from dense EmbeddingGemma 2 abstract embeddings, and validated every finding against 50-run null models and temporal controls.
-->

---

# Overview

<div class="grid grid-cols-4 gap-3.5 mt-6 h-[290px]">
  <div class="soft-card flex flex-col justify-between">
    <div>
      <div class="text-[11px] font-bold uppercase tracking-wider text-[#B45309]">Part 1 (Slides 3-6)</div>
      <div class="text-[15px] font-bold text-[#1F2933] mt-1">Corpus and Graph Construction</div>
      <ul class="text-[12px] text-[#1F2933] mt-2.5 pl-4 space-y-1.5 list-disc">
        <li>OpenAlex deduplication and keyword synonym cleaning</li>
        <li>Two-mode bipartite projection mechanism</li>
        <li>Alternative semantic rules: k-NN, mutual, CLR, cosine</li>
        <li>Live 2,628-node WebGL atlas</li>
      </ul>
    </div>
    <div class="text-[10.5px] text-[#6B7280]">Presenter 1</div>
  </div>
  <div class="soft-card flex flex-col justify-between">
    <div>
      <div class="text-[11px] font-bold uppercase tracking-wider text-[#B45309]">Part 2 (Slides 7-10)</div>
      <div class="text-[15px] font-bold text-[#1F2933] mt-1">Topology and Null Models</div>
      <ul class="text-[12px] text-[#1F2933] mt-2.5 pl-4 space-y-1.5 list-disc">
        <li>Opposing weight-degree regimes and weighted paths</li>
        <li>Degree tails, assortativity, k-core, rich-club</li>
        <li>Side-by-side observed vs. ER and configuration graphs</li>
        <li>50-run validation and small-world quotients</li>
      </ul>
    </div>
    <div class="text-[10.5px] text-[#6B7280]">Presenter 1</div>
  </div>
  <div class="soft-card flex flex-col justify-between">
    <div>
      <div class="text-[11px] font-bold uppercase tracking-wider text-[#B45309]">Part 3 (Slides 11-16)</div>
      <div class="text-[15px] font-bold text-[#1F2933] mt-1">Communities and Multilayer</div>
      <ul class="text-[12px] text-[#1F2933] mt-2.5 pl-4 space-y-1.5 list-disc">
        <li>15 c-TF-IDF semantic tracks and subfield drill-down</li>
        <li>Diagonal alignment matrix and cross-layer flow</li>
        <li>8 centralities and Guimera-Amaral node roles</li>
        <li>2.5D stacked multiplex and PageRank versatility</li>
      </ul>
    </div>
    <div class="text-[10.5px] text-[#6B7280]">Presenter 2</div>
  </div>
  <div class="soft-card flex flex-col justify-between">
    <div>
      <div class="text-[11px] font-bold uppercase tracking-wider text-[#B45309]">Part 4 (Slides 17-21)</div>
      <div class="text-[15px] font-bold text-[#1F2933] mt-1">Temporal Evolution</div>
      <ul class="text-[12px] text-[#1F2933] mt-2.5 pl-4 space-y-1.5 list-disc">
        <li>Edition-size control at N = 259 (50 subsamples)</li>
        <li>50-run random-start and period-shuffle controls</li>
        <li>Holm-corrected keyword and community weight shifts</li>
        <li>2025-2026 semantic drift and writing-style shift</li>
      </ul>
    </div>
    <div class="text-[10.5px] text-[#6B7280]">Presenter 2</div>
  </div>
</div>

<!--
[Presenter 1 | 0:45-1:30]
Our talk follows four parts aligned with our three research questions. I will cover corpus hygiene, alternative graph constructions, the live WebGL atlas, and RQ1 null-model validation. Then Samil will take over at Slide 11 for RQ2 communities, subfields, centralities, the multilayer analysis, and RQ3 temporal evolution.
-->

---

# Corpus and Keyword Cleaning

<div class="grid grid-cols-4 gap-2.5 mb-3">
  <div class="soft-card py-2">
    <div class="kpi-val">2,628</div>
    <div class="kpi-lbl">Unique papers (2 duplicates dropped)</div>
  </div>
  <div class="soft-card py-2">
    <div class="kpi-val">10,097</div>
    <div class="kpi-lbl">Cleaned unique keywords (7.05/paper)</div>
  </div>
  <div class="soft-card py-2">
    <div class="kpi-val">46 merges</div>
    <div class="kpi-lbl">7 verified acronym synonym pairs</div>
  </div>
  <div class="soft-card py-2">
    <div class="kpi-val">62,371</div>
    <div class="kpi-lbl">Cleaned G_kw edges (+796 vs. raw)</div>
  </div>
</div>

<div class="grid grid-cols-12 gap-3.5 h-[285px]">
  <div class="col-span-7 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="corpus-years" />
    </div>
    <div class="fig-cap">Annual Paper Volume</div>
    <div class="src-note">Source: OpenAlex source S4363607818 (2020-2026), N = 2,628 conference papers (13 title-only).</div>
  </div>
  <div class="col-span-5 soft-card flex flex-col justify-between text-[11.5px]">
    <div>
      <div class="text-[11px] font-bold uppercase tracking-wider text-[#B45309]">Hygiene Impact</div>
      <ul class="mt-2 pl-4 space-y-1.5 list-disc leading-snug">
        <li>Kept only <code>conference-paper</code> entries, dropping paratext, covers, errata, and two exact-title duplicates.</li>
        <li>Merged 7 acronym pairs (LSTM, GRU, ECG, SVM, MLP, NOMA, MIMO), reconnecting split method cliques.</li>
        <li>Dropped geographic venue tag <b>turkey</b> (16 unrelated papers spanning ionosphere, 6G, flood, and politics), breaking a false 120-edge clique.</li>
      </ul>
    </div>
    <div class="bg-white border border-[#E5DFD5] rounded p-2 text-[10.5px] text-[#6B7280]">
      Edition size varies 2.1x (259 in 2023 to 540 in 2026), motivating strict size-matched controls in RQ3.
    </div>
  </div>
</div>

<!--
[Presenter 1 | 1:30-2:25]
We retrieved 2,630 OpenAlex conference papers across SIU 2020-2026 and dropped two exact normalized-title indexing duplicates, yielding N = 2,628 unique papers.
Notice two critical data facts: first, cleaning 7 acronym pairs and dropping the geographic noise tag "turkey" broke a false 120-edge clique while reconnecting split acronym cliques; second, annual volume varies by more than 2x, from 259 papers in 2023 to 540 in 2026.
-->

---

# Bipartite Keyword Projection

<div class="grid grid-cols-12 gap-3.5 h-[372px]">
  <div class="col-span-8 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <BipartiteDemo />
    </div>
    <div class="fig-cap">Paper-Keyword Bipartite Projection</div>
    <div class="src-note">Real 14-paper SIU subset. Full 2-mode graph: 2,628 papers, 10,097 keywords, 18,522 links (density 0.00070; 73.8% single-paper terms).</div>
  </div>
  <div class="col-span-4 flex flex-col gap-2.5 justify-between">
    <div class="soft-card text-[11.5px] space-y-2">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">Projection Mechanism</div>
      <p class="leading-snug">Any keyword attached to <i>k</i> papers induces a complete clique of <i>k(k-1)/2</i> edges in the 1-mode projection.</p>
      <ul class="pl-4 list-disc space-y-1">
        <li><b>CNN</b> (126 papers) creates 7,875 edges alone.</li>
        <li><b>SVM</b> (80 papers) creates 3,160 edges.</li>
        <li>Jaccard weighting <code>|A cap B| / |A cup B|</code> penalizes weak single-tag links.</li>
      </ul>
    </div>
    <div class="soft-card text-[11.5px] space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Why Pruning Fails</div>
      <p class="leading-snug">Requiring &ge;2 shared keywords or Jaccard &ge;0.15 raises Q to 0.78-0.89 but fragments the giant component below 50% (over 1,000 isolates).</p>
    </div>
  </div>
</div>

<!--
[Presenter 1 | 2:25-3:30]
LIVE DEMO CUE:
1. Start in "2-Mode Bipartite" + "Raw (Keep turkey)" showing 14 real SIU papers on the left and 6 keywords on the right. Point out the red "turkey" tag linking three completely unrelated papers.
2. Click "1-Mode Jaccard Projection" to show how shared keywords turn into paper-paper cliques.
3. Click "Cleaned (Drop turkey)" to watch the artificial red clique disappear cleanly.
Explain that 73.8% of all keywords appear on just one paper, while broad method tags like CNN generate massive cliques.
-->

---

# Semantic Graph Construction

<div class="h-[378px] flex flex-col">
  <div class="flex-1 min-h-0">
    <SigmaAtlas mode="construction" />
  </div>
  <div class="flex items-center justify-between">
    <div class="src-note">768-d L2-normalized EmbeddingGemma 2 vectors (title + abstract, N = 2,628). Static cosine &ge;0.75 collapses into a 1.51M-edge hairball (&lt;k&gt; = 1,151).</div>
    <div class="fig-cap !mt-0.5">Construction Regime Comparison</div>
  </div>
</div>

<!--
[Presenter 1 | 3:30-4:45]
LIVE DEMO CUE:
Click through the 5 construction pills live on all 2,628 papers!
1. "Static Cosine >= 0.85": point out the dense central hairball (123,493 edges) that still leaves 51 red isolated papers on the rim due to embedding anisotropy.
2. "Mutual k-NN": sharp communities (Q = 0.880), but 141 isolated papers on the rim.
3. "Dynamic CLR (z >= 2.5)": removes the k >= 10 floor and recovers strong assortativity (r = +0.659), yet leaves 30 isolates and shatters yearly 2023 (N=259) to 27.4% LCC.
4. "Sym k-NN (k=10)": our primary semantic layer: 0 isolates, 100% LCC, balanced modularity Q = 0.755, stable across all 7 editions.
-->

---

# Interactive Network Atlas

<div class="h-[378px] flex flex-col">
  <div class="flex-1 min-h-0">
    <SigmaAtlas mode="atlas" />
  </div>
  <div class="flex items-center justify-between">
    <div class="src-note">Click any paper to inspect 1-4 hop neighborhoods; toggle Keyword, Semantic, Shared Edges (6,244), or Kivela P_norm. Scroll to zoom, drag to pan.</div>
    <div class="fig-cap !mt-0.5">SIU Paper Atlas</div>
  </div>
</div>

<!--
[Presenter 1 | 4:45-6:15]
LIVE DEMO CUE:
This is the full 2,628-paper WebGL atlas.
1. Start on "Semantic": 15 clean application tracks arranged around the canvas.
2. Click "Keyword": watch the nodes smoothly morph into 10 broader method clusters plus 52 isolates on the rim.
3. Click "Shared Edges (6,244)": highlight the exact intersection (only 8.2% Jaccard, 31.7% of semantic edges).
4. Click "Multiplex P_norm": show that 68.2% of papers are truly multiplex (amber).
5. Optionally type "turkish" or click a paper and raise Hops 1 -> 3 to show small-world reachability live, or hit Play on the Year slider.
-->

---

# Topology and Edge Weights

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-6 flex flex-col justify-between">
    <table class="clean-table">
      <thead>
        <tr><th>Metric (N = 2,628)</th><th class="num">Keyword G_kw</th><th class="num">Semantic G_sem</th></tr>
      </thead>
      <tbody>
        <tr><td>Edges M / Avg. degree</td><td class="num">62,371 / 47.47</td><td class="num">19,692 / 14.99</td></tr>
        <tr><td>Isolates / LCC (%)</td><td class="num">52 / 97.95%</td><td class="num">0 / 100.00%</td></tr>
        <tr><td>Transitivity T / Avg. C</td><td class="num">0.518 / 0.517</td><td class="num">0.308 / 0.351</td></tr>
        <tr><td>Unweighted path L / Dia.</td><td class="num">2.94 / 10</td><td class="num">4.54 / 9</td></tr>
        <tr><td><b>Weighted path L_w (1/w)</b></td><td class="num"><b>34.25</b></td><td class="num"><b>5.12</b></td></tr>
        <tr><td>Median edge weight w</td><td class="num">0.071</td><td class="num">0.892</td></tr>
        <tr><td>Degree assortativity r_deg</td><td class="num">+0.4008</td><td class="num">+0.0117</td></tr>
        <tr><td>Norm. Fiedler lambda_2</td><td class="num">0.0881</td><td class="num">0.0313</td></tr>
        <tr><td>Weighted Louvain Q (10 seeds)</td><td class="num">0.575</td><td class="num">0.755</td></tr>
      </tbody>
    </table>
    <div class="soft-card py-2 text-[11px] leading-snug">
      Unweighted paths look shorter in G_kw (2.94 vs. 4.54), but accounting for tie strength flips reachability: G_kw inflates 11.6x to L_w = 34.25 because shortcuts cross weak single-tag ties.
    </div>
  </div>
  <div class="col-span-6 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="weight-vs-degree" />
    </div>
    <div class="fig-cap">Weight Versus Degree</div>
    <div class="src-note">18 equal-count degree bins over non-isolated papers (G_kw: 2,576; G_sem: 2,628). Hubs weaken in G_kw (rho = -0.299) and strengthen in G_sem (rho = +0.450).</div>
  </div>
</div>

<!--
[Presenter 1 | 6:15-7:10]
Even on the exact same 2,628 nodes, the two layers sit in opposite weighted regimes.
In G_kw, higher-degree hubs have weaker average edges (rho = -0.299) because they accumulate weak single-tag overlaps, inflating inverse-weight shortest paths 11.6x to 34.25.
In G_sem, higher-degree hubs sit in dense, high-cosine topical cores (rho = +0.450), keeping weighted paths tight at 5.12.
-->

---

# Degree Tails and Core Structure

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-8 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="degree-diagnostics" />
    </div>
    <div class="fig-cap">Degree and Mesoscale Diagnostics</div>
    <div class="src-note">Clauset-Shalizi-Newman tail tests and 5-run configuration-normalized rich-club over N = 2,628 papers.</div>
  </div>
  <div class="col-span-4 flex flex-col gap-2.5 justify-between">
    <div class="soft-card text-[11.5px] space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">Not Scale-Free (BA)</div>
      <p class="leading-snug">Neither layer sits in the classic Barabasi-Albert range (2 &lt; alpha &lt; 3). Discrete tail exponents are steep: <b>alpha = 4.78</b> (G_kw) and <b>4.85</b> (G_sem).</p>
      <p class="leading-snug text-[#6B7280] text-[10.5px]">Likelihood-ratio tests favor an exponential tail in G_kw (R = -7.63, p = 0.0006) and show a hard k &ge; 10 truncation in G_sem.</p>
    </div>
    <div class="soft-card text-[11.5px] space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Core-Periphery Contrast</div>
      <ul class="pl-4 list-disc space-y-1">
        <li><b>G_kw max k-core: 125</b> (exactly the 126 CNN papers).</li>
        <li><b>G_sem max k-core: 10</b> (all 2,628 papers, flat k_nn).</li>
        <li>Qualitatively: Watts-Strogatz small worlds with mesoscale community bottlenecks.</li>
      </ul>
    </div>
  </div>
</div>

<!--
[Presenter 1 | 7:10-8:05]
LIVE DEMO CUE:
Click through the 4 ECharts tabs:
1. CCDF: show the steep cutoffs (alpha ~ 4.8) and the vertical dashed k >= 10 floor on G_sem.
2. k_nn(k): rising steeply in G_kw (hubs connect to hubs) vs. completely flat in G_sem.
3. C(k): high across degrees in G_kw; declining gently with degree in G_sem.
4. Rich-Club: both exceed 1.0 in the top percentiles (2.18 in G_kw, 1.90 in G_sem).
-->

---

# Observed vs Random Null Graphs

<div class="h-[378px] flex flex-col">
  <div class="flex-1 min-h-0">
    <NullGraphCompare />
  </div>
  <div class="src-note">Visual comparison of real SIU topologies against single realizations of ER G(N, M) and degree-preserving Configuration (2M double-edge swaps, seed 42).</div>
</div>

<!--
[Presenter 1 | 8:05-9:00]
LIVE DEMO CUE:
Before showing z-score bars, let's visually see what a null model does to the graph!
On the left is our real Semantic layer with 15 crisp modular tracks (Q = 0.753, C = 0.351). On the right is an ER random graph with the exact same 2,628 nodes and 19,692 edges: all topical structure vanishes into a uniform ball (C = 0.006, Q = 0.213).
Toggle to "Configuration (2M swaps)" and "Keyword (G_kw)" to show that preserving every paper's exact degree creates a hub-centered core, yet still destroys modular community structure.
-->

---

# Null Model Validation

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-8 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="null-validation" />
    </div>
    <div class="fig-cap">50-Run Null Model Validation</div>
    <div class="src-note">50 ER G(N, M) and 50 Configuration (2M swaps, max 40M tries, seeds 42-91) realizations per layer; unweighted metrics and 256-source null BFS.</div>
  </div>
  <div class="col-span-4 flex flex-col gap-2.5 justify-between">
    <div class="soft-card text-[11.5px] space-y-2">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">Small-World Quotient (sigma)</div>
      <div class="space-y-1.5 text-[11px] tabular-nums">
        <div>
          <div class="flex justify-between"><span>Semantic G_sem</span><b>sigma = 43.6</b></div>
          <div class="text-[10px] text-[#6B7280]">gamma = 61.91, lambda = 1.42</div>
        </div>
        <div>
          <div class="flex justify-between"><span>Keyword G_kw</span><b>sigma = 23.3</b></div>
          <div class="text-[10px] text-[#6B7280]">gamma = 28.59, lambda = 1.23</div>
        </div>
      </div>
    </div>
    <div class="soft-card text-[11.5px] space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Answer to RQ1</div>
      <p class="leading-snug">Clustering, path length, and unweighted modularity all exceed 50 configuration nulls by <b>z &gt; 88</b>. Only G_kw is assortative beyond its degree sequence (<b>z = 103.6</b> vs. <b>z = 2.0</b> in G_sem).</p>
    </div>
  </div>
</div>

<!--
[Presenter 1 | 9:00-9:50]
LIVE DEMO CUE:
Start on "Observed vs. Null Mean" so the professor sees raw effect sizes (not just huge z-scores), then click "50-Run z-Scores" to show z > 88 across all topological metrics except semantic assortativity (z = 2.0).
HANDOFF: That completes RQ1. I now hand over to Samil for communities, subfields, centralities, multilayer analysis, and temporal evolution.
-->

---

# Research Tracks and Overlap

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-7 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="tracks-15" />
    </div>
    <div class="fig-cap">All 15 Semantic Tracks</div>
    <div class="src-note">Weighted Louvain (seed 42) named by plural-normalized title+abstract c-TF-IDF (not keywords). Values show size and centroid cosine cohesion.</div>
  </div>
  <div class="col-span-5 flex flex-col gap-2 justify-between text-[11.2px]">
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">Why 64 vs. 15 Communities?</div>
      <p class="leading-snug">G_kw's 64.4 communities include 52 singleton isolates, leaving <b>10 non-trivial tracks</b> (&ge;20 papers). All <b>15 G_sem communities</b> are non-trivial (69-350 papers, centroid cosine &ge; 0.880).</p>
    </div>
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Algorithmic Cross-Checks</div>
      <ul class="pl-4 list-disc space-y-0.5">
        <li><b>Leiden refinement:</b> 0 disconnected G_sem clusters (NMI = 1.000); 1 split in G_kw (0.997).</li>
        <li><b>Label Propagation (LPA):</b> corroborates G_sem (NMI = 0.712) but degrades on G_kw cliques (0.514).</li>
        <li><b>Resolution sweep (gamma 0.5-2.0):</b> G_sem splits smoothly 9 to 24 tracks (Q &ge; 0.738).</li>
      </ul>
    </div>
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#0F766E]">Interdisciplinary Overlap</div>
      <p class="leading-snug">~18-20% of papers have &ge;25% neighbors in two or more tracks (517 in G_kw; 467 in G_sem; 431 overlapping nodes via k=4 clique percolation).</p>
    </div>
  </div>
</div>

<!--
[Presenter 2 | 9:50-10:45]
Thanks Yavuz. Moving into RQ2, we named all 15 semantic communities independently using title-and-abstract c-TF-IDF to avoid circularity with keywords.
Notice that the 7 amber bars at the bottom (Tracks #9-15, 792 papers) are not a leftover dump; every single one has centroid cosine above 0.88. Hover a bar to inspect its prototype paper.
-->

---

# Cross-Layer Track Alignment

<div class="h-[378px] flex flex-col">
  <div class="flex-1 min-h-0">
    <ChartSlidePanel kind="cross-alignment" />
  </div>
  <div class="flex items-center justify-between">
    <div class="src-note">Kuhn-Munkres diagonal matching of top 10 cleaned G_kw tracks vs. top 12 G_sem tracks (N = 2,628). Dashed line separates extra semantic tracks S#7 and S#10.</div>
    <div class="fig-cap !mt-0.5">Cross-Layer Track Mapping</div>
  </div>
</div>

<!--
[Presenter 2 | 10:45-11:40]
LIVE DEMO CUE:
1. Start on "Diagonal Alignment Matrix": show crisp identity matches top-left (Turkish NLP, Wireless/Optical, Antennas) vs. broad keyword rows (SVM/RF, Transfer/CNN) smearing horizontally across multiple application columns.
2. Click "Cross-Layer Sankey Flow": visually trace how generic keyword method cliques split into distinct application domains like Medical Imaging, Radar/EW, ECG, and EEG.
Because cross-layer NMI (0.289) sits far below within-layer seed stability (0.739 / 0.847), the gap reflects real representational complementarity.
-->

---

# Sub-Community Drill-Down

<div class="h-[378px] flex flex-col">
  <div class="flex-1 min-h-0">
    <SubfieldExplorer />
  </div>
  <div class="src-note">Hierarchical weighted Louvain inside the 5 largest G_sem communities (internal Q = 0.467-0.671) and spectral cut of Tracks #9-15 (Q = 0.815, norm. Fiedler 0.0092).</div>
</div>

<!--
[Presenter 2 | 11:40-12:45]
LIVE DEMO CUE:
Click through the buttons to inspect real sub-communities inside our macro tracks!
1. "S#4 (221)" (Medical Imaging): splits cleanly into 6 clinical modalities (breast cancer, MRI, brain tumor, skin lesion, dental X-ray, retinal).
2. "S#3 (239)" (Turkish NLP): splits into social media stance, Turkish NER, legal RAG, LLM architectures, and customer chatbots.
3. "Tracks #9-15 (792)": proves the "niche" bucket has norm. Fiedler 0.0092 and Q = 0.815: seven genuine subfields (Antennas, ECG, EEG, Hardware/FPGA, Remote Sensing, Recommender/Federated, Speech/Sign Language). Click any subfield card on the right to isolate it on the WebGL graph!
-->

---

# Centrality Metrics Across Layers

<div class="grid grid-cols-12 gap-3.5 h-[372px]">
  <div class="col-span-7 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <SigmaAtlas mode="centrality" />
    </div>
    <div class="fig-cap">Centrality Distribution Graph</div>
  </div>
  <div class="col-span-5 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="centrality-heatmap" />
    </div>
    <div class="fig-cap">Within-Layer Spearman Matrix</div>
    <div class="src-note">Cross-layer agreement: degree +0.281, PageRank +0.248, betweenness +0.110 (0 shared top-5 papers).</div>
  </div>
</div>

<!--
[Presenter 2 | 12:45-13:45]
LIVE DEMO CUE:
1. On the left WebGL graph (G_sem), click "PageRank" -> "Betweenness" -> "Eigenvector": watch Eigenvector collapse onto one single dense cluster!
2. Point to the right 8x8 heatmap for G_sem: Deg/Str/PR/Katz align tightly (rho >= 0.85), while Eigenvector decouples (rho <= 0.17) due to community localization.
3. Toggle the heatmap to G_kw: all spectral and reachability metrics align tightly (rho >= 0.78) because CNN/method cliques dominate every score at once.
-->

---

# Functional Roles and Resilience

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-8 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="ga-roles" />
    </div>
    <div class="fig-cap">Guimera-Amaral Role Cartography</div>
    <div class="src-note">Within-module degree z_i vs. participation P_i (N = 2,628). Hubs (z_i &ge; 2.5): provincial (P &le; 0.30) vs. connector (0.30 &lt; P &le; 0.75).</div>
  </div>
  <div class="col-span-4 flex flex-col gap-2 justify-between text-[11.2px]">
    <div class="soft-card space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Keyword Layer G_kw</div>
      <ul class="pl-4 list-disc space-y-1">
        <li><b>27 connector hubs</b> vs. 8 provincial hubs (generic tags bridge tracks).</li>
        <li>Freeman degree centralization: <b>0.1038</b> (4x higher).</li>
        <li><b>79 articulation points</b> and <b>79 bridges</b>: fragile periphery.</li>
      </ul>
    </div>
    <div class="soft-card space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">Semantic Layer G_sem</div>
      <ul class="pl-4 list-disc space-y-1">
        <li><b>81 provincial hubs</b> vs. only 2 connector hubs (deep subfield anchors).</li>
        <li>Freeman degree centralization: <b>0.0255</b>.</li>
        <li><b>0 articulation points</b> and <b>0 bridges</b>: resilient k-NN mesh.</li>
      </ul>
    </div>
  </div>
</div>

<!--
[Presenter 2 | 13:45-14:35]
LIVE DEMO CUE:
Toggle between "Keyword G_kw (27 Connector Hubs)" and "Semantic G_sem (81 Provincial Hubs)"!
Notice the exact opposite hub architecture: keyword hubs sit to the right of P = 0.30 (e.g., an FPGA-based CNN paper bridging hardware and vision), whereas semantic hubs stack to the left of P = 0.30 (led by Comparison of Object Tracking Methods at z = 9.25, P = 0.14).
-->

---

# Stacked Two-Layer Multiplex View

<div class="h-[358px] flex flex-col">
  <div class="flex-1 min-h-0">
    <MultiplexStack />
  </div>
  <div class="src-note">Kivela et al. density-normalized participation P_norm (mean 0.734; 68.2% truly multiplex) and 2N x 2N supra-adjacency multiplex PageRank across coupling omega.</div>
</div>

<!--
[Presenter 2 | 14:35-15:40]
LIVE DEMO CUE:
Here we inspect the real two-layer multiplex structure directly: upper plane is G_kw, lower plane is G_sem, dashed vertical lines connect the exact same paper across both layers.
1. Click "Object Tracking" and "Visual Place Rec." (P_norm = 0.987): well anchored in both planes.
2. Click "YouTube Sentiment (#1 KW Degree)": massive keyword clique upstairs, sparse overlap downstairs.
3. Click coupling omega = 0.1 -> 1.0 -> 10.0 on the top-right to watch Multiplex PageRank shift from keyword-weighted (0.864 / 0.648) to balanced (0.731 / 0.790) to semantic-weighted (0.620 / 0.859), solving the low single-layer agreement (rho = +0.248).
-->

---

# Yearly Structure and Size Control

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-8 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="rq3-yearly" />
    </div>
    <div class="fig-cap">Yearly Structure Versus Size Control</div>
    <div class="src-note">50 random subsamples of N = 259 papers per edition (seeds 42-91) and 50 ER graphs for Q/Q_ER. Per-year semantic k-NN eliminates the 2023 induced 13.5% LCC collapse.</div>
  </div>
  <div class="col-span-4 flex flex-col gap-2.5 justify-between text-[11.2px]">
    <div class="soft-card space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Edition-Size Illusion</div>
      <p class="leading-snug">At full size, G_kw average degree swings from 9.11 (2020) down to 5.20 (2023) and up to 10.74 (2026), tracking paper count (259 to 540).</p>
    </div>
    <div class="soft-card space-y-1.5">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">True Annual Stability</div>
      <p class="leading-snug">Subsampled to 259 papers, the monotonic trend disappears: G_sem holds clustering 0.41-0.44, modularity 0.60-0.64, and Q/Q_ER 2.71-2.88 every single year.</p>
    </div>
  </div>
</div>

<!--
[Presenter 2 | 15:40-16:25]
LIVE DEMO CUE:
Toggle "Full Edition Illusion" first to show how G_kw degree mimics the grey edition-size bars.
Then click "Size-Matched (N = 259, 50 draws)" to show that once edition size is controlled, yearly modularity and Q/Q_ER stay remarkably flat across all seven editions.
-->

---

# Structural Persistence Controls

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-7 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="rq3-controls" />
    </div>
    <div class="fig-cap">Observed vs. 50-Run Time Controls</div>
    <div class="src-note">Early (2020-2023, N = 1,380) vs. Late (2024-2026, N = 1,248) against 50 random-start and period-shuffle controls (shaded band: |z| &le; 2).</div>
  </div>
  <div class="col-span-5 flex flex-col gap-2 justify-between text-[11.2px]">
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">No Structural Reorganization</div>
      <p class="leading-snug">Central-paper retention (81.9% in G_kw, 71.1% in G_sem) and community continuation (73.2% / 89.3%), splits, mergers, and NMI all stay inside 50-run controls without time order.</p>
    </div>
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">One Breakout Keyword</div>
      <p class="leading-snug">In G_sem, <b>class imbalance</b> (18 to 41 papers) rises from 0.28 to 0.58 (<b>z = +4.74</b>, exceeding the 50-shuffle maximum of 4.36). <b>FPGA implementation</b> slides outward in both layers.</p>
    </div>
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#0F766E]">Popularity Coupling Contrast</div>
      <p class="leading-snug">Keyword position gain tracks paper-share growth in G_kw (<b>rho = +0.53</b>), but nearly vanishes in G_sem (<b>rho = +0.12</b>).</p>
    </div>
  </div>
</div>

<!--
[Presenter 2 | 16:25-17:15]
Adding 1,248 late papers shifts ranks even in a stationary corpus. Our 50-run controls remove time order to isolate real temporal change.
Every aggregate structural metric sits within the shaded control band: the 81.9% vs. 71.1% retention gap between layers is a construction effect (new papers displace top-10 semantic neighbors), not faster semantic turnover.
-->

---

# Topic and Community Weight Shifts

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-7 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="rq3-shifts" />
    </div>
    <div class="fig-cap">Keyword and Track Share Shifts</div>
    <div class="src-note">Asterisks (*) mark Fisher exact p_Holm &lt; 0.05 across 326 tested keywords. Vision-language models (0 to 14, +1.12 pp, p = 0.009) is the 4th significant riser.</div>
  </div>
  <div class="col-span-5 flex flex-col justify-between gap-2 text-[11px]">
    <div>
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309] mb-1">Holm Community Trends (Exp. 47.5% Late)</div>
      <table class="clean-table">
        <thead>
          <tr><th>Community</th><th>Layer</th><th class="num">Late %</th><th class="num">Ratio</th><th class="num">p_Holm</th></tr>
        </thead>
        <tbody>
          <tr><td>Wireless/Optical</td><td>G_kw</td><td class="num">38.5</td><td class="num">0.69</td><td class="num">0.012</td></tr>
          <tr><td><b>Wireless/Optical</b></td><td><b>G_sem</b></td><td class="num"><b>30.5</b></td><td class="num"><b>0.49</b></td><td class="num"><b>8.6e-6</b></td></tr>
          <tr><td><b>Turkish NLP/LLMs</b></td><td><b>G_kw</b></td><td class="num"><b>60.2</b></td><td class="num"><b>1.68</b></td><td class="num"><b>2.5e-4</b></td></tr>
          <tr><td>Turkish NLP/LLMs</td><td>G_sem</td><td class="num">54.4</td><td class="num">1.32</td><td class="num">0.357</td></tr>
        </tbody>
      </table>
    </div>
    <div class="soft-card space-y-1.5 leading-snug">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Integration Into Existing Tracks</div>
      <p>No community crosses 75% late share to form an isolated new island: <b>58 of 59 LLM papers</b> attach to the existing Turkish NLP track in G_kw (45 of 59 in G_sem).</p>
    </div>
  </div>
</div>

<!--
[Presenter 2 | 17:15-18:05]
LIVE DEMO CUE:
Toggle between "Holm-Corrected Keywords" (4 statistically significant risers: LLMs, Vision Transformer, RAG, VLMs) and "All 15 Semantic Tracks" (showing Optical/Physical-Layer Comms dropping -5.18 pp while Radar/EW +3.06 pp, Turkish NLP +2.52 pp, and Medical Segmentation +2.30 pp expand).
Point out that LLMs integrated directly into the existing Turkish NLP community rather than spawning an isolated cluster.
-->

---

# Semantic Drift and Writing Style

<div class="grid grid-cols-12 gap-3.5 h-[368px]">
  <div class="col-span-8 flex flex-col min-h-0">
    <div class="flex-1 min-h-0">
      <ChartSlidePanel kind="rq3-drift" />
    </div>
    <div class="fig-cap">Centroid Drift and Marker Rate</div>
    <div class="src-note">Yearly L2 centroid drift (1 - cos) vs. share of SIU abstracts (&ge;100 chars) above the McCreery and Naser (2026) pre-LLM p95 threshold (1,877.9/100k words; SIU 2020-21 p95 = 1,796.2).</div>
  </div>
  <div class="col-span-4 flex flex-col gap-2 justify-between text-[11.2px]">
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">Synchronized Cross-Track Shift</div>
      <p class="leading-snug">Centroid drift spikes <b>2.8x in 2025</b> (0.00354) and persists even after removing Track #3 completely (0.00316).</p>
      <p class="leading-snug">Pairwise drift cosine across 12 unrelated tracks jumps from <b>+0.064</b> (2020-23) to <b>+0.374</b> (2025-26, 66/66 pairs positive).</p>
    </div>
    <div class="soft-card space-y-1">
      <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">Writing-Style Coevolution</div>
      <p class="leading-snug">Elevated abstracts surge from <b>4.7%</b> (2020) to <b>31.0%</b> (2025, 3.70x baseline) before shifting to <b>18.5%</b> in 2026 as overt cliches recede while subtler markers (<i>across, findings, within</i>) keep rising.</p>
    </div>
  </div>
</div>

<!--
[Presenter 2 | 18:05-18:55]
Even though community topology stays stable, the embedding space itself shifts sharply in 2025-2026.
Crucially, the dashed teal line shows the exact same spike when Turkish NLP/LLMs are removed completely, and all 66 pairs of unrelated tracks move in the same direction (+0.374).
Cross-checking SIU abstracts against the McCreery and Naser (2026) engineering marker benchmark explains why: elevated abstracts surge from 4.7% in 2020 to 31.0% in 2025 before receding to 18.5% in 2026 as writing markers shift.
-->

---

# Summary and Limitations

<div class="grid grid-cols-3 gap-3 mb-3">
  <div class="soft-card text-[11.2px] space-y-1">
    <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#B45309]">RQ1: Topology and Nulls</div>
    <p class="leading-snug">Both layers are modular small worlds (sigma = 23.3 and 43.6; z &gt; 88 vs. 50 config nulls) with steep non-BA degree tails. Only G_kw is strongly assortative (+0.401).</p>
  </div>
  <div class="soft-card text-[11.2px] space-y-1">
    <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#334E68]">RQ2: Complementary Layers</div>
    <p class="leading-snug">G_kw forms method cliques with 27 connector hubs; G_sem forms 15 resilient tracks with 81 provincial hubs. Multiplex PageRank bridges both (rho = 0.731 / 0.790).</p>
  </div>
  <div class="soft-card text-[11.2px] space-y-1">
    <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#0F766E]">RQ3: Stable Structure, Shifting Content</div>
    <p class="leading-snug">Turnover stays within 50-run controls. Wireless comms halves as LLMs, radar/EW, and medical vision grow inside existing tracks alongside a 2025-2026 stylistic drift.</p>
  </div>
</div>

<div class="soft-card text-[11.2px]">
  <div class="text-[10.5px] font-bold uppercase tracking-wider text-[#6B7280] mb-1">Key Limitations and Next Steps</div>
  <div class="grid grid-cols-2 gap-3 leading-snug">
    <ul class="pl-4 list-disc space-y-1">
      <li>OpenAlex keyphrases proxy IEEE author index terms (re-evaluate the <i>turkey</i> filter once IEEE author keywords are merged).</li>
      <li>13 papers lack abstracts (title-only); embeddings use a 512-token CPU window.</li>
    </ul>
    <ul class="pl-4 list-disc space-y-1">
      <li>Symmetric k-NN imposes a k &ge; 10 degree floor (flattening assortativity), whereas fixed CLR breaks yearly N = 259 connectivity.</li>
      <li>Period comparisons retain early papers in G_full and test recurring keywords under fixed percentile cutoffs.</li>
    </ul>
  </div>
</div>

<!--
[Presenter 2 | 18:55-19:35]
To wrap up across our three research questions: both layers are strongly validated small worlds with complementary mesoscale roles reconciled by multiplex PageRank, and over seven years SIU's structural backbone stays stable while topic shares and abstract prose shift markedly.
-->

---
title: Closing
class: cover-slide items-center text-center
---

<div class="flex flex-col items-center justify-center h-full gap-4">
  <h1 class="!max-w-none">Thanks for Listening</h1>
  <div class="text-[22px] text-[#6B7280] font-medium">Any Questions?</div>
</div>

<!--
[Presenter 2 | 19:35-19:50]
Thank you for listening. We are happy to answer any questions.
-->
