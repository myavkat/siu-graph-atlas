"""Build self-contained interactive 16:9 HTML presentation from viz_data.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIZ_JSON = ROOT / "results" / "viz_data.json"
OUT_HTML = ROOT / "presentation" / "index.html"

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>SIU 2020-2026 Paper Networks</title>
<style>
  :root {
    --bg: #FFFFFF;
    --ink: #1F2933;
    --muted: #6B7280;
    --accent: #B45309;
    --soft: #F3EEE5;
    --border: #E5DFD5;
    --canvas-bg: #0F172A;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 100%; height: 100%;
    background: #111827;
    color: var(--ink);
    font-family: "Inter", "Segoe UI", system-ui, -apple-system, sans-serif;
    overflow: hidden;
    display: flex; align-items: center; justify-content: center;
  }
  .deck {
    position: relative;
    width: min(100vw, 177.78vh);
    height: min(100vh, 56.25vw);
    background: var(--bg);
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.45);
    overflow: hidden;
  }
  .slide {
    position: absolute; inset: 0;
    padding: 32px 48px 44px 48px;
    display: none;
    flex-direction: column;
    background: var(--bg);
  }
  .slide.active { display: flex; }
  .slide-title {
    font-size: clamp(20px, 2.2vw, 29px);
    font-weight: 700;
    color: var(--ink);
    line-height: 1.15;
    display: inline-block;
    padding-bottom: 6px;
    border-bottom: 3px solid var(--accent);
    align-self: flex-start;
    margin-bottom: 16px;
  }
  .content { flex: 1; display: flex; flex-direction: column; min-height: 0; }
  .cards { display: grid; gap: 14px; align-items: stretch; }
  .cards-2 { grid-template-columns: repeat(2, 1fr); }
  .cards-3 { grid-template-columns: repeat(3, 1fr); }
  .cards-4 { grid-template-columns: repeat(4, 1fr); }
  .card {
    background: var(--soft);
    border-radius: 10px;
    padding: 16px 18px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .card h3 { font-size: clamp(13.5px, 1.2vw, 16px); color: var(--ink); font-weight: 700; }
  .card .tag {
    font-size: 10.5px; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.06em;
    color: var(--accent);
  }
  .card ul { padding-left: 18px; font-size: clamp(11.5px, 1.02vw, 13.5px); line-height: 1.5; color: var(--ink); }
  .card p { font-size: clamp(11.5px, 1.02vw, 13.5px); line-height: 1.45; color: var(--ink); }
  .stat-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 14px; }
  .stat { background: var(--soft); border-radius: 10px; padding: 11px 15px; }
  .stat .val { font-size: clamp(19px, 2.1vw, 27px); font-weight: 800; color: var(--accent); line-height: 1.1; }
  .stat .lbl { font-size: 11.5px; color: var(--muted); margin-top: 3px; }
  .footline {
    position: absolute; left: 48px; right: 48px; bottom: 13px;
    display: flex; justify-content: space-between; align-items: center;
    font-size: 11px; color: var(--muted);
    border-top: 1px solid var(--border); padding-top: 5px;
    pointer-events: none;
  }
  .nav-controls { position: absolute; right: 48px; bottom: 11px; display: flex; gap: 6px; z-index: 20; }
  .nav-btn {
    background: var(--soft); border: 1px solid var(--border); color: var(--ink);
    font-size: 11px; font-weight: 600; padding: 3px 9px; border-radius: 5px; cursor: pointer;
  }
  .nav-btn:hover { background: var(--accent); color: #fff; border-color: var(--accent); }
  .progress { position: absolute; left: 0; bottom: 0; height: 3px; background: var(--accent); transition: width 0.25s ease; }
  .hero { justify-content: center; align-items: flex-start; position: relative; }
  .hero-bg { position: absolute; inset: 0; opacity: 0.14; pointer-events: none; }
  .hero h1 {
    font-size: clamp(28px, 3.5vw, 45px); font-weight: 800; color: var(--ink);
    max-width: 82%; line-height: 1.12; padding-bottom: 12px;
    border-bottom: 4px solid var(--accent); position: relative;
  }
  .hero .meta-line { margin-top: 18px; font-size: clamp(14px, 1.3vw, 18px); color: var(--muted); position: relative; }
  table { width: 100%; border-collapse: collapse; font-size: clamp(11px, 0.96vw, 13px); }
  th, td { padding: 6.5px 9px; text-align: left; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 700; font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.04em; }
  td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
  .atlas-toolbar {
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center;
    margin-bottom: 8px;
  }
  .tool-group {
    display: inline-flex; align-items: center; gap: 5px;
    background: var(--soft); padding: 3px 8px; border-radius: 999px;
    border: 1px solid var(--border);
  }
  .group-lbl { font-size: 10.5px; font-weight: 700; color: var(--muted); text-transform: uppercase; margin-right: 2px; }
  .pill {
    padding: 4px 10px; border-radius: 999px;
    border: 1px solid transparent; background: transparent;
    color: var(--ink); font-size: 11px; font-weight: 600; cursor: pointer; transition: all 0.15s;
  }
  .pill:hover { background: rgba(180, 83, 9, 0.12); }
  .pill.active { background: var(--accent); color: #fff; }
  .pill-standalone {
    padding: 5px 11px; border-radius: 999px;
    border: 1px solid var(--border); background: var(--soft);
    color: var(--ink); font-size: 11px; font-weight: 600; cursor: pointer;
  }
  .pill-standalone.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .search-box {
    padding: 4px 10px; border-radius: 999px; border: 1px solid var(--border);
    font-size: 11.5px; width: 175px; color: var(--ink);
  }
  .atlas-wrap {
    position: relative; flex: 1; background: var(--canvas-bg);
    border-radius: 12px; overflow: hidden; min-height: 0;
  }
  #atlasCanvas { width: 100%; height: 100%; display: block; cursor: grab; }
  #atlasCanvas:active { cursor: grabbing; }
  .atlas-legend {
    position: absolute; left: 12px; top: 12px;
    display: flex; flex-direction: column; gap: 3px;
    background: rgba(15, 23, 42, 0.86); backdrop-filter: blur(6px);
    padding: 8px 10px; border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.12); max-width: 255px;
  }
  .legend-item {
    display: flex; align-items: center; gap: 7px;
    font-size: 11px; color: #E2E8F0; cursor: pointer; padding: 2px 5px; border-radius: 4px;
  }
  .legend-item:hover, .legend-item.selected { background: rgba(255,255,255,0.16); }
  .legend-dot { width: 9px; height: 9px; border-radius: 50%; flex-shrink: 0; }
  .atlas-tooltip {
    position: absolute; pointer-events: none; display: none;
    background: rgba(15, 23, 42, 0.96); color: #F8FAFC;
    border: 1px solid rgba(180, 83, 9, 0.85); border-radius: 8px;
    padding: 9px 12px; max-width: 310px; font-size: 11.5px; line-height: 1.4;
    box-shadow: 0 10px 28px rgba(0,0,0,0.45); z-index: 15;
  }
  .atlas-badge {
    position: absolute; right: 12px; bottom: 10px;
    font-size: 10.5px; color: #94A3B8; background: rgba(15, 23, 42, 0.8);
    padding: 4px 9px; border-radius: 6px;
  }
  .bar-list { display: flex; flex-direction: column; gap: 7px; }
  .bar-row { display: grid; grid-template-columns: 165px 1fr 56px; align-items: center; gap: 8px; font-size: 11.5px; }
  .bar-track { height: 13px; background: #E5DFD5; border-radius: 4px; overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 4px; transition: width 0.35s ease; }
  .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; flex: 1; min-height: 0; align-items: stretch; }
  .v-center { display: flex; flex-direction: column; justify-content: center; }
  .source-note { font-size: 10px; color: var(--muted); margin-top: 7px; line-height: 1.35; }
  .heatmap { display: grid; gap: 2px; font-size: 9.5px; }
  .hm-cell { display: flex; align-items: center; justify-content: center; height: 24px; border-radius: 3px; font-weight: 600; }
  .hm-hdr { font-weight: 700; color: var(--muted); text-align: center; font-size: 9px; line-height: 1.15; padding: 2px; }
  .closing { justify-content: center; align-items: center; text-align: center; gap: 18px; }
  .closing h1 { font-size: clamp(32px, 4vw, 52px); color: var(--ink); border-bottom: 4px solid var(--accent); padding-bottom: 10px; }
  .closing p { font-size: clamp(18px, 2vw, 26px); color: var(--muted); font-weight: 500; }
</style>
</head>
<body>
<div class="deck" id="deck">

  <!-- Slide 1: Title -->
  <section class="slide hero active">
    <canvas class="hero-bg" id="heroCanvas"></canvas>
    <h1>Structural and Semantic Networks of SIU 2020-2026 Papers</h1>
    <div class="meta-line">Mehmet Yavuz Katrancı &amp; Şamil Bilal Özaydın &nbsp;|&nbsp; Complex Networks Project &nbsp;|&nbsp; N = 2,628 Papers</div>
  </section>

  <!-- Slide 2: Outline -->
  <section class="slide">
    <h2 class="slide-title">Outline</h2>
    <div class="content v-center">
      <div class="cards cards-4">
        <div class="card">
          <span class="tag">Part 1</span>
          <h3>Corpus and Layers</h3>
          <p>Clean 2,628 SIU papers and construct aligned keyword and semantic graphs.</p>
        </div>
        <div class="card">
          <span class="tag">Part 2</span>
          <h3>Interactive Atlas</h3>
          <p>Explore all 2,628 nodes, live layer morphing, cluster halos, and hop neighborhoods.</p>
        </div>
        <div class="card">
          <span class="tag">Part 3</span>
          <h3>Structure and Nulls</h3>
          <p>Validate clustering, path lengths, and modularity against ER random and configuration nulls.</p>
        </div>
        <div class="card">
          <span class="tag">Part 4</span>
          <h3>Communities and Time</h3>
          <p>Compare standardized research tracks across layers and measure 2020-2026 topic shifts.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- Slide 3: Corpus and Hygiene -->
  <section class="slide">
    <h2 class="slide-title">Corpus and Hygiene (2020-2026)</h2>
    <div class="content">
      <div class="stat-row">
        <div class="stat"><div class="val">2,628</div><div class="lbl">Unique papers (2 duplicates dropped)</div></div>
        <div class="stat"><div class="val">10,105</div><div class="lbl">Normalized unique keywords</div></div>
        <div class="stat"><div class="val">7.06</div><div class="lbl">Mean keywords per paper</div></div>
        <div class="stat"><div class="val">99.5%</div><div class="lbl">Abstract coverage (13 title-only)</div></div>
      </div>
      <div class="two-col">
        <div class="card v-center">
          <span class="tag">Volume by Edition</span>
          <h3>Annual SIU Paper Count (2020-2026)</h3>
          <div class="bar-list" id="yearBars" style="margin-top:6px;"></div>
        </div>
        <div class="card v-center">
          <span class="tag">Hygiene and Vocabulary</span>
          <h3>Cleaning Rules and Top Keywords</h3>
          <ul>
            <li>Raw OpenAlex corpus: 2,630 records; 2 exact normalized-title duplicates dropped deterministically.</li>
            <li>13 papers lack abstracts and use title text only; all 2,628 papers carry normalized keyword lists.</li>
            <li>Top keywords: <strong>CNN</strong> (126), <strong>SVM</strong> (78), <strong>Turkish language</strong> (71), <strong>bit error rate</strong> (69), <strong>transfer learning</strong> (66), <strong>object detection</strong> (63).</li>
          </ul>
        </div>
      </div>
      <div class="source-note">Source: OpenAlex SIU corpus (2020-2026), N = 2,628 deduplicated papers.</div>
    </div>
  </section>

  <!-- Slide 4: Two Complementary Layers -->
  <section class="slide">
    <h2 class="slide-title">Two Complementary Paper Layers</h2>
    <div class="content" style="justify-content:space-between;">
      <div class="cards cards-2">
        <div class="card">
          <span class="tag">Layer 1: Keyword Overlap</span>
          <h3>Jaccard-Weighted Keyword Graph</h3>
          <ul>
            <li>Edge when two papers share at least 1 normalized keyword.</li>
            <li>Weight: Jaccard index |K_u &cap; K_v| / |K_u &cup; K_v| (normalizes list length).</li>
            <li>Result: 61,575 edges, avg degree 46.86, 52 isolates (97.95% LCC).</li>
          </ul>
        </div>
        <div class="card">
          <span class="tag">Layer 2: Semantic Similarity</span>
          <h3>EmbeddingGemma 2 Symmetric k-NN (k = 10)</h3>
          <ul>
            <li>768-dim L2-normalized embeddings from google/embeddinggemma-2 (title + abstract).</li>
            <li>Edge when v in top-10(u) or u in top-10(v), positive cosine weight.</li>
            <li>Result: 19,692 edges, avg degree 14.99, 100% LCC, weighted Q = 0.755.</li>
          </ul>
        </div>
      </div>
      <div class="card" style="padding:14px 18px;">
        <div style="display:flex;justify-content:space-between;align-items:baseline;">
          <h3>Symmetric k-NN Sensitivity Sweep (N = 2,628)</h3>
          <span style="font-size:11px;color:var(--muted);">k = 10 balances density, 100% LCC, and modularity</span>
        </div>
        <table>
          <thead><tr><th>k</th><th class="num">Edges (M)</th><th class="num">Avg Degree</th><th class="num">LCC (%)</th><th class="num">Avg Clustering</th><th class="num">Louvain Q</th></tr></thead>
          <tbody id="knnTableBody"></tbody>
        </table>
      </div>
      <div class="source-note">Symmetric k-NN avoids dense-embedding cosine anisotropy collapse and keeps 100% giant-component connectivity across all k values.</div>
    </div>
  </section>

  <!-- Slide 5: INTERACTIVE NETWORK ATLAS -->
  <section class="slide" style="padding-top:22px;">
    <h2 class="slide-title" style="margin-bottom:8px;">Interactive SIU Network Atlas (2,628 Papers)</h2>
    <div class="atlas-toolbar">
      <div class="tool-group">
        <span class="group-lbl">Layer</span>
        <button class="pill active" id="btnLayerKw">Keyword</button>
        <button class="pill" id="btnLayerSem">Semantic</button>
      </div>
      <div class="tool-group">
        <span class="group-lbl">Visuals</span>
        <button class="pill active" id="btnHulls">Halos</button>
        <button class="pill" id="btnLabels">Labels: Legend</button>
        <button class="pill" id="btnReset">Reset</button>
      </div>
      <div class="tool-group">
        <span class="group-lbl">Hops</span>
        <button class="pill active hop-btn" data-hop="1">1</button>
        <button class="pill hop-btn" data-hop="2">2</button>
        <button class="pill hop-btn" data-hop="3">3</button>
        <button class="pill hop-btn" data-hop="4">4</button>
        <button class="pill hop-btn" data-hop="5">5</button>
        <button class="pill hop-btn" data-hop="6">6</button>
      </div>
      <div class="tool-group">
        <span class="group-lbl">Year</span>
        <button class="pill active" id="btnYearAll">All</button>
        <input type="range" id="yearSlider" min="2020" max="2026" value="2026" style="width:74px;accent-color:var(--accent);cursor:pointer;" />
        <span id="yearLabel" style="font-size:11px;font-weight:700;color:var(--ink);min-width:34px;">All</span>
        <button class="pill" id="btnYearPlay">Play</button>
      </div>
      <input class="search-box" id="atlasSearch" type="text" placeholder="Search title or keyword..." style="width:145px;" />
      <span id="atlasStatus" style="font-size:11px;color:var(--muted);margin-left:auto;"></span>
    </div>
    <div class="atlas-wrap">
      <canvas id="atlasCanvas"></canvas>
      <div class="atlas-legend" id="atlasLegend"></div>
      <div class="atlas-tooltip" id="atlasTooltip"></div>
      <div class="atlas-badge" id="atlasBadge">Scroll: zoom | Drag: pan | Hover node to test 1-6 degrees of separation</div>
    </div>
  </section>

  <!-- Slide 6: Topology and Null Models -->
  <section class="slide">
    <h2 class="slide-title">Small-World Structure vs Random and Configuration Nulls</h2>
    <div class="content">
      <div class="two-col">
        <div class="v-center">
          <table>
            <thead><tr><th>Metric</th><th class="num">Keyword</th><th class="num">Semantic</th></tr></thead>
            <tbody>
              <tr><td>Edges (M)</td><td class="num">61,575</td><td class="num">19,692</td></tr>
              <tr><td>Avg / Max degree</td><td class="num">46.86 / 305</td><td class="num">14.99 / 77</td></tr>
              <tr><td>LCC coverage</td><td class="num">97.95%</td><td class="num">100.00%</td></tr>
              <tr><td>Avg local clustering</td><td class="num">0.5144</td><td class="num">0.3507</td></tr>
              <tr><td>LCC avg path length / Dia.</td><td class="num">2.95 / 10</td><td class="num">4.54 / 11</td></tr>
              <tr><td>Degree assortativity</td><td class="num">+0.4113</td><td class="num">+0.0117</td></tr>
              <tr><td>Weighted Louvain Q (10 seeds)</td><td class="num">0.5766</td><td class="num">0.7546</td></tr>
            </tbody>
          </table>
          <div class="card" style="margin-top:10px;padding:10px 14px;gap:5px;">
            <span class="tag">Small-World Quotient: sigma = (C / C_ER) / (L / L_ER)</span>
            <div class="bar-row" style="grid-template-columns:115px 1fr 78px;">
              <strong>Semantic</strong>
              <div class="bar-track"><div class="bar-fill" style="width:94%;background:var(--accent);"></div></div>
              <span style="text-align:right;font-weight:800;color:var(--accent);">sigma = 44.1</span>
            </div>
            <div class="bar-row" style="grid-template-columns:115px 1fr 78px;">
              <strong>Keyword</strong>
              <div class="bar-track"><div class="bar-fill" style="width:50%;background:var(--ink);"></div></div>
              <span style="text-align:right;font-weight:800;color:var(--ink);">sigma = 23.6</span>
            </div>
            <div class="source-note" style="margin-top:2px;">Small-world regime requires sigma &gt; 1 (high C/C_ER with short L/L_ER: 1.42 semantic, 1.22 keyword).</div>
          </div>
        </div>
        <div class="card v-center">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <h3>Null-Model z-Scores (20 Runs)</h3>
            <div class="tool-group" style="background:#fff;">
              <button class="pill active" id="nullBtnCfg">Configuration</button>
              <button class="pill" id="nullBtnEr">ER Random</button>
            </div>
          </div>
          <div class="bar-list" id="nullBars" style="margin-top:6px;"></div>
          <div class="source-note" id="nullNote"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- Slide 7: Community Structure -->
  <section class="slide">
    <h2 class="slide-title">Major SIU Research Tracks: Semantic vs Keyword</h2>
    <div class="content" style="gap:10px;">
      <div style="display:flex;flex-direction:column;gap:5px;flex:1;min-height:0;">
        <span style="font-size:11px;font-weight:700;color:var(--accent);text-transform:uppercase;letter-spacing:0.05em;">Semantic Tracks (EmbeddingGemma 2 k=10, Weighted Q = 0.755)</span>
        <div class="cards cards-4" id="commGridSem" style="flex:1;gap:8px;"></div>
      </div>
      <div style="display:flex;flex-direction:column;gap:5px;flex:1;min-height:0;">
        <span style="font-size:11px;font-weight:700;color:var(--ink);text-transform:uppercase;letter-spacing:0.05em;">Keyword Tracks (Jaccard Overlap, Weighted Q = 0.577)</span>
        <div class="cards cards-4" id="commGridKw" style="flex:1;gap:8px;"></div>
      </div>
    </div>
  </section>

  <!-- Slide 8: Cross-Layer Agreement -->
  <section class="slide">
    <h2 class="slide-title">Cross-Layer Agreement: Keyword vs Semantic</h2>
    <div class="content">
      <div class="stat-row">
        <div class="stat"><div class="val">6,229</div><div class="lbl">Shared edges (31.6% of semantic)</div></div>
        <div class="stat"><div class="val">0.083</div><div class="lbl">Edge Jaccard index</div></div>
        <div class="stat"><div class="val">0.303</div><div class="lbl">Community NMI (ARI 0.189)</div></div>
        <div class="stat"><div class="val">+0.280</div><div class="lbl">Spearman degree correlation</div></div>
      </div>
      <div class="card" style="flex:1;justify-content:center;padding:12px 16px;">
        <h3 style="margin-bottom:6px;">Keyword Track (Rows) vs Semantic Track (Columns) Paper Overlap</h3>
        <div id="flowHeatmap"></div>
        <div class="source-note">Note: "Other" groups the remaining smaller niche communities (10 in Semantic, 57 in Keyword + 52 isolates), so papers in niche semantic topics naturally span multiple broad keyword tags.</div>
      </div>
    </div>
  </section>

  <!-- Slide 9: Temporal Evolution -->
  <section class="slide">
    <h2 class="slide-title">2020-2026 Topic Shift: Year-by-Year Trajectories</h2>
    <div class="content">
      <div class="two-col">
        <div style="display:flex;flex-direction:column;gap:10px;min-height:0;">
          <div class="card" style="flex:1;padding:10px 14px;gap:4px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span class="tag">Emerging Keywords (Annual Share %)</span>
              <span id="emLegend" style="font-size:10px;display:flex;gap:8px;flex-wrap:wrap;"></span>
            </div>
            <svg id="trendEmSvg" viewBox="0 0 500 125" style="width:100%;flex:1;"></svg>
          </div>
          <div class="card" style="flex:1;padding:10px 14px;gap:4px;">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span class="tag" style="color:var(--muted);">Declining Keywords (Annual Share %)</span>
              <span id="dcLegend" style="font-size:10px;display:flex;gap:8px;flex-wrap:wrap;"></span>
            </div>
            <svg id="trendDcSvg" viewBox="0 0 500 125" style="width:100%;flex:1;"></svg>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:8px;min-height:0;">
          <div class="card" style="flex:1;padding:9px 13px;gap:3px;justify-content:center;">
            <span class="tag">Top 10 Emerging (2024-2026 minus 2020-2022, pp)</span>
            <div class="bar-list" id="shiftEmBars" style="gap:3px;margin-top:2px;"></div>
          </div>
          <div class="card" style="flex:1;padding:9px 13px;gap:3px;justify-content:center;">
            <span class="tag" style="color:var(--muted);">Top 10 Declining (2024-2026 minus 2020-2022, pp)</span>
            <div class="bar-list" id="shiftDcBars" style="gap:3px;margin-top:2px;"></div>
          </div>
        </div>
      </div>
      <div class="source-note">Annual share = fraction of SIU papers containing each keyword in that year (N = 2,628 total; N_early = 1,121, N_late = 1,248).</div>
    </div>
  </section>

  <!-- Slide 10: Limitations and Next Step -->
  <section class="slide">
    <h2 class="slide-title">Limitations and Immediate Next Step</h2>
    <div class="content v-center">
      <div class="cards cards-3">
        <div class="card">
          <span class="tag">Metadata Proxy</span>
          <h3>OpenAlex Keyphrases</h3>
          <p>OpenAlex generated keywords stand in for IEEE author keywords, creating broad hub cliques such as CNN (126 papers).</p>
        </div>
        <div class="card">
          <span class="tag">Corpus Coverage</span>
          <h3>13 Missing Abstracts</h3>
          <p>0.5% of papers lack abstracts and rely on titles only. Two normalized-title duplicates were removed deterministically.</p>
        </div>
        <div class="card">
          <span class="tag">Future Extension</span>
          <h3>Author Keywords and 2027</h3>
          <p>Replacing OpenAlex keyphrases with complete IEEE Xplore author keywords and adding SIU 2027 will sharpen longitudinal tracking.</p>
        </div>
      </div>
    </div>
  </section>

  <!-- Slide 11: Closing -->
  <section class="slide closing">
    <h1>Thanks for Listening</h1>
    <p>Any Questions?</p>
  </section>

  <div class="footline">
    <span>SIU 2020-2026 Paper Networks</span>
    <span id="pageNum">1 / 11</span>
  </div>
  <div class="nav-controls">
    <button class="nav-btn" id="prevBtn">Prev</button>
    <button class="nav-btn" id="nextBtn">Next</button>
  </div>
  <div class="progress" id="progressBar"></div>
</div>

<script>
const VIZ = __VIZ_DATA_JSON__;

// Canonical color & name alignment across Keyword (ck) and Semantic (cs) layers
const CANON_KW = [
  { name: "Classical ML and Tabular", short: "Classical ML", color: "#F472B6" },     // 0
  { name: "Deep Vision and Segmentation", short: "Deep Vision", color: "#34D399" }, // 1
  { name: "Turkish NLP and LLMs", short: "NLP / LLMs", color: "#F59E0B" },          // 2
  { name: "Anomaly Detection and IoT", short: "Anomaly / IoT", color: "#FB7185" },  // 3
  { name: "Wireless and Optical Comms", short: "Wireless", color: "#38BDF8" },      // 4
  { name: "Reinforcement Learning", short: "RL / VLM", color: "#FACC15" },          // 5
  { name: "Antennas and 5G Radio", short: "5G / Ant", color: "#2DD4BF" },           // 6
  { name: "Object Detection and UAV", short: "UAV / Detect", color: "#A78BFA" },    // 7
  { name: "Smaller / Niche Tracks", short: "Other", color: "#94A3B8" }              // 8
];
const CANON_SEM = [
  { name: "Object Detection and Vision", short: "UAV / Detect", color: "#A78BFA" },  // 0
  { name: "Radar, EW and RIS", short: "Radar / EW", color: "#FB7185" },             // 1
  { name: "Turkish NLP and LLMs", short: "NLP / LLMs", color: "#F59E0B" },          // 2
  { name: "Deep Vision and Segmentation", short: "Deep Vision", color: "#34D399" }, // 3
  { name: "Classical ML and Time Series", short: "Classical ML", color: "#F472B6" },// 4
  { name: "Wireless and Optical Comms", short: "Wireless", color: "#38BDF8" },      // 5
  { name: "5G/6G, WSN and UAV", short: "5G / 6G", color: "#2DD4BF" },               // 6
  { name: "RL and Autonomous Systems", short: "RL / Auto", color: "#FACC15" },      // 7
  { name: "Smaller / Niche Tracks", short: "Other", color: "#94A3B8" }              // 8
];
function canonInfo(ly, idx) {
  const arr = ly === "keyword" ? CANON_KW : CANON_SEM;
  return arr[idx] || arr[8];
}

// --- Slide navigation ---
const slides = Array.from(document.querySelectorAll(".slide"));
let cur = 0;
function showSlide(idx) {
  cur = Math.max(0, Math.min(slides.length - 1, idx));
  slides.forEach((s, i) => s.classList.toggle("active", i === cur));
  document.getElementById("pageNum").textContent = `${cur + 1} / ${slides.length}`;
  document.getElementById("progressBar").style.width = `${((cur + 1) / slides.length) * 100}%`;
  if (cur === 4 && typeof resizeAtlas === "function") resizeAtlas();
}
document.getElementById("prevBtn").onclick = () => showSlide(cur - 1);
document.getElementById("nextBtn").onclick = () => showSlide(cur + 1);
window.addEventListener("keydown", (e) => {
  if (document.activeElement && document.activeElement.tagName === "INPUT") return;
  if (e.key === "ArrowRight" || e.key === "PageDown" || e.key === " ") showSlide(cur + 1);
  if (e.key === "ArrowLeft" || e.key === "PageUp") showSlide(cur - 1);
});

// --- Hero decorative canvas ---
(function drawHero() {
  const c = document.getElementById("heroCanvas");
  const ctx = c.getContext("2d");
  c.width = 1280; c.height = 720;
  const pts = VIZ.nodes.slice(0, 260);
  ctx.strokeStyle = "#B45309";
  ctx.lineWidth = 0.8;
  for (let i = 0; i < pts.length; i++) {
    const a = pts[i];
    for (let j = i + 1; j < Math.min(pts.length, i + 12); j++) {
      const b = pts[j];
      const dx = a.xs - b.xs, dy = a.ys - b.ys;
      if (dx * dx + dy * dy < 0.012) {
        ctx.beginPath();
        ctx.moveTo(a.xs * 1280, a.ys * 720);
        ctx.lineTo(b.xs * 1280, b.ys * 720);
        ctx.stroke();
      }
    }
  }
  pts.forEach((p) => {
    ctx.fillStyle = "#1F2933";
    ctx.beginPath();
    ctx.arc(p.xs * 1280, p.ys * 720, 3, 0, Math.PI * 2);
    ctx.fill();
  });
})();

// --- Slide 3: Year bars ---
(function renderYears() {
  const yc = VIZ.meta.year_counts;
  const maxV = Math.max(...Object.values(yc));
  const box = document.getElementById("yearBars");
  Object.entries(yc).forEach(([yr, cnt]) => {
    const pct = (cnt / maxV) * 100;
    box.innerHTML += `<div class="bar-row" style="grid-template-columns:44px 1fr 44px;">
      <strong>${yr}</strong>
      <div class="bar-track"><div class="bar-fill" style="width:${pct}%;background:var(--accent);"></div></div>
      <span style="text-align:right;font-variant-numeric:tabular-nums;">${cnt}</span>
    </div>`;
  });
})();

// --- Slide 4: k-NN table ---
(function renderKnn() {
  const tb = document.getElementById("knnTableBody");
  VIZ.meta.knn.forEach((r) => {
    const hi = r.k === 10 ? ' style="background:#FFFFFF;font-weight:700;"' : "";
    tb.innerHTML += `<tr${hi}><td>${r.k}</td><td class="num">${r.n_edges.toLocaleString()}</td><td class="num">${r.avg_degree.toFixed(2)}</td><td class="num">${(r.lcc_fraction * 100).toFixed(2)}%</td><td class="num">${r.avg_local_clustering.toFixed(4)}</td><td class="num">${r.louvain_q.toFixed(4)}</td></tr>`;
  });
})();

// --- Slide 6: Null z-score bars (Static row order, smooth animation) ---
const NULL_ROWS = [
  { label: "Keyword clustering z", cfg: 482.0, er: 3581.7, color: "#1F2933" },
  { label: "Semantic clustering z", cfg: 1097.9, er: 1875.1, color: "#B45309" },
  { label: "Keyword Louvain Q z", cfg: 346.3, er: 182.4, color: "#1F2933" },
  { label: "Semantic Louvain Q z", cfg: 70.1, er: 231.5, color: "#B45309" },
  { label: "Keyword path length z", cfg: 92.6, er: 144.0, color: "#1F2933" },
  { label: "Semantic path length z", cfg: 471.8, er: 242.5, color: "#B45309" }
];
(function initNullBars() {
  const box = document.getElementById("nullBars");
  NULL_ROWS.forEach((it, idx) => {
    box.innerHTML += `<div class="bar-row">
      <span>${it.label}</span>
      <div class="bar-track"><div class="bar-fill" id="nullFill${idx}" style="width:0%;background:${it.color};transition:width 0.55s cubic-bezier(0.22,1,0.36,1);"></div></div>
      <span id="nullVal${idx}" style="text-align:right;font-weight:700;font-variant-numeric:tabular-nums;"></span>
    </div>`;
  });
})();
function renderNulls(mode) {
  document.getElementById("nullBtnCfg").classList.toggle("active", mode === "cfg");
  document.getElementById("nullBtnEr").classList.toggle("active", mode === "er");
  const maxV = 3650; // shared scale so ER vs Configuration jump is true-to-scale
  NULL_ROWS.forEach((it, idx) => {
    const val = mode === "cfg" ? it.cfg : it.er;
    document.getElementById(`nullFill${idx}`).style.width = `${Math.max(2.5, (val / maxV) * 100)}%`;
    document.getElementById(`nullVal${idx}`).textContent = val.toFixed(1);
  });
  document.getElementById("nullNote").textContent = mode === "cfg"
    ? "Degree-preserving configuration null (double-edge swaps, nswap = M). Same 0-3650 axis as ER Random."
    : "Erdos-Renyi G(N, M) random graph null (20 runs). Same 0-3650 axis; clustering exceeds ER by 880-3580 SD.";
}
document.getElementById("nullBtnCfg").onclick = () => renderNulls("cfg");
document.getElementById("nullBtnEr").onclick = () => renderNulls("er");
renderNulls("cfg");

// --- Slide 7: Stacked Semantic (top) and Keyword (bottom) tracks with row-by-row bars ---
function fillTrackGrid(ly, gridId) {
  const grid = document.getElementById(gridId);
  grid.innerHTML = "";
  const list = VIZ.meta.clusters[ly].slice(0, 8);
  list.forEach((c) => {
    const ci = canonInfo(ly, c.id);
    const kws = (c.kw || []).slice(0, 3);
    const maxP = 70; // shared global scale across all cards
    const rows = kws.map((x) => {
      const pct = Math.min(100, Math.max(6, (x.papers / maxP) * 100));
      return `<div style="display:flex;flex-direction:column;gap:2px;">
        <div style="display:flex;justify-content:space-between;font-size:10.5px;color:var(--ink);">
          <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:82%;">${x.keyword}</span>
          <strong style="color:var(--muted);">${x.papers}</strong>
        </div>
        <div style="height:6px;background:#E5DFD5;border-radius:3px;overflow:hidden;">
          <div style="width:${pct}%;height:100%;background:${ci.color};border-radius:3px;"></div>
        </div>
      </div>`;
    }).join("");
    grid.innerHTML += `<div class="card" style="border-top:3px solid ${ci.color};padding:8px 10px;gap:6px;justify-content:center;">
      <div style="display:flex;justify-content:space-between;align-items:baseline;gap:4px;">
        <strong style="font-size:12.5px;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${ci.short}</strong>
        <span style="font-size:11px;font-weight:700;color:${ci.color};flex-shrink:0;">${c.size}</span>
      </div>
      <div style="display:flex;flex-direction:column;gap:5px;">${rows}</div>
    </div>`;
  });
}
fillTrackGrid("semantic", "commGridSem");
fillTrackGrid("keyword", "commGridKw");

// --- Slide 8: Cross-layer heatmap ordered for identity diagonal ---
(function renderFlow() {
  const mat = VIZ.meta.flow;
  if (!mat || !mat.length) return;
  // Matching 7 tracks first (same order in rows & cols), then 1 non-matching, then Other (8)
  const KW_ORDER = [2, 4, 1, 0, 7, 6, 5, 3, 8];
  const SEM_ORDER = [2, 5, 3, 4, 0, 6, 7, 1, 8];
  const maxV = Math.max(...mat.flat());
  const wrap = document.getElementById("flowHeatmap");
  wrap.className = "heatmap";
  wrap.style.gridTemplateColumns = `112px repeat(${SEM_ORDER.length}, 1fr)`;
  wrap.innerHTML += `<div></div>` + SEM_ORDER.map((j) => `<div class="hm-hdr">${CANON_SEM[j].short}</div>`).join("");
  KW_ORDER.forEach((i, rIdx) => {
    wrap.innerHTML += `<div style="display:flex;align-items:center;font-weight:700;color:var(--ink);font-size:10px;">${CANON_KW[i].short}</div>`;
    SEM_ORDER.forEach((j, cIdx) => {
      const v = mat[i][j];
      const alpha = maxV ? (v / maxV) * 0.88 : 0;
      const bg = `rgba(180, 83, 9, ${alpha.toFixed(2)})`;
      const fg = alpha > 0.45 ? "#fff" : "#1F2933";
      const diagStyle = (rIdx === cIdx && rIdx < 7) ? "outline:1.5px solid #1F2933;" : "";
      wrap.innerHTML += `<div class="hm-cell" style="background:${bg};color:${fg};${diagStyle}">${v}</div>`;
    });
  });
})();

// --- Slide 9: Separate Emerging & Declining SVG charts + 8+8 shift bars ---
const EM_SERIES = [
  { key: "large language models", label: "LLMs", color: "#B45309" },
  { key: "class imbalance", label: "Class Imbalance", color: "#059669" },
  { key: "vision transformer", label: "Vision Trans.", color: "#D97706" },
  { key: "6g", label: "6G", color: "#7C3AED" }
];
const DC_SERIES = [
  { key: "convolutional neural networks", label: "CNN", color: "#1F2933" },
  { key: "transfer learning", label: "Transfer Learn.", color: "#0284C7" },
  { key: "bit error rate", label: "Bit Error Rate", color: "#E11D48" },
  { key: "5g", label: "5G", color: "#64748B" }
];
function drawMiniTrend(svgId, legId, series, maxY) {
  const svg = document.getElementById(svgId);
  const leg = document.getElementById(legId);
  leg.innerHTML = series.map((s) => `<span style="color:${s.color};font-weight:700;">&#9632; ${s.label}</span>`).join("")
    + `<span style="color:#1F2933;font-weight:700;">&#8226;&#8226;&#8226; Avg</span>`;
  const years = [2020, 2021, 2022, 2023, 2024, 2025, 2026];
  const padL = 32, padR = 14, padT = 10, padB = 20, W = 500, H = 125;
  const xOf = (i) => padL + (i / (years.length - 1)) * (W - padL - padR);
  const yOf = (v) => padT + (1 - v / maxY) * (H - padT - padB);
  let out = "";
  [0, maxY / 2, maxY].forEach((g) => {
    const y = yOf(g);
    out += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#E5DFD5" stroke-dasharray="3,3" />`;
    out += `<text x="${padL - 5}" y="${y + 3}" text-anchor="end" font-size="9" fill="#6B7280">${g.toFixed(0)}%</text>`;
  });
  years.forEach((yr, i) => {
    out += `<text x="${xOf(i)}" y="${H - 5}" text-anchor="middle" font-size="9" fill="#6B7280">${yr}</text>`;
  });
  const avgVals = Array(years.length).fill(0);
  let nValid = 0;
  series.forEach((s) => {
    const vals = (VIZ.meta.kw_yearly && VIZ.meta.kw_yearly[s.key]) || [];
    if (!vals.length) return;
    nValid += 1;
    vals.forEach((v, i) => { avgVals[i] += v; });
    const pts = vals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(v).toFixed(1)}`).join(" ");
    out += `<polyline fill="none" stroke="${s.color}" stroke-width="2.1" points="${pts}" />`;
    vals.forEach((v, i) => {
      out += `<circle cx="${xOf(i).toFixed(1)}" cy="${yOf(v).toFixed(1)}" r="2.5" fill="${s.color}" />`;
    });
  });
  if (nValid > 0) {
    const avgPts = avgVals.map((v, i) => `${xOf(i).toFixed(1)},${yOf(v / nValid).toFixed(1)}`).join(" ");
    out += `<polyline fill="none" stroke="#1F2933" stroke-width="2.5" stroke-dasharray="4,3" points="${avgPts}" />`;
  }
  svg.innerHTML = out;
}
drawMiniTrend("trendEmSvg", "emLegend", EM_SERIES, 8);
drawMiniTrend("trendDcSvg", "dcLegend", DC_SERIES, 8);

(function renderShiftBars() {
  const emBox = document.getElementById("shiftEmBars");
  const dcBox = document.getElementById("shiftDcBars");
  VIZ.meta.shift.emerging.slice(0, 10).forEach((r) => {
    emBox.innerHTML += `<div class="bar-row" style="grid-template-columns:185px 1fr 44px;font-size:10.5px;gap:6px;">
      <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${r.keyword}">${r.keyword}</span>
      <div class="bar-track" style="height:9px;"><div class="bar-fill" style="width:${(r.delta / 5.0) * 100}%;background:var(--accent);"></div></div>
      <span style="text-align:right;font-weight:700;color:var(--accent);">+${r.delta.toFixed(2)}</span>
    </div>`;
  });
  VIZ.meta.shift.declining.slice(0, 10).forEach((r) => {
    dcBox.innerHTML += `<div class="bar-row" style="grid-template-columns:185px 1fr 44px;font-size:10.5px;gap:6px;">
      <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${r.keyword}">${r.keyword}</span>
      <div class="bar-track" style="height:9px;"><div class="bar-fill" style="width:${(Math.abs(r.delta) / 5.0) * 100}%;background:#475569;"></div></div>
      <span style="text-align:right;font-weight:700;color:#475569;">${r.delta.toFixed(2)}</span>
    </div>`;
  });
})();

// --- Slide 5: INTERACTIVE NETWORK ATLAS ---
const canvas = document.getElementById("atlasCanvas");
const ctx = canvas.getContext("2d");
const tooltip = document.getElementById("atlasTooltip");
let layer = "keyword";
let showHulls = true;
let pulseHubs = false;
let labelMode = "legend"; // "legend" or "canvas"
let hopSize = 1;          // 1..6
let yearCutoff = 0;       // 0 = all years, or 2020..2026 (cumulative <= yearCutoff)
let yearPlayTimer = null;
let selectedCluster = -1;
let searchQuery = "";
let morph = 0, targetMorph = 0;
let zoom = 1, panX = 0, panY = 0;
let dragging = false, lastX = 0, lastY = 0;
let hoveredIdx = -1;

const adj = { keyword: new Map(), semantic: new Map() };
["keyword", "semantic"].forEach((ly) => {
  VIZ.edges[ly].forEach(([u, v]) => {
    if (!adj[ly].has(u)) adj[ly].set(u, new Set());
    if (!adj[ly].has(v)) adj[ly].set(v, new Set());
    adj[ly].get(u).add(v);
    adj[ly].get(v).add(u);
  });
});

const HOP_COLORS = ["#FFFFFF", "#F59E0B", "#38BDF8", "#34D399", "#A78BFA", "#FB7185", "#E2E8F0"];
function cleanSubName(s) {
  if (!s) return "Smaller / Niche Track";
  return s === "Convolutional Neural Netwo" ? "CNN & Vision (Niche)" : s;
}
function getHopDistances(ly, startIdx, maxHops) {
  const dist = new Map();
  dist.set(startIdx, 0);
  let frontier = [startIdx];
  for (let d = 1; d <= maxHops; d++) {
    const next = [];
    for (let i = 0; i < frontier.length; i++) {
      const nbrs = adj[ly].get(frontier[i]);
      if (!nbrs) continue;
      nbrs.forEach((v) => {
        if (!dist.has(v)) { dist.set(v, d); next.push(v); }
      });
    }
    frontier = next;
    if (!frontier.length) break;
  }
  return dist;
}

function resizeAtlas() {
  const rect = canvas.parentElement.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.max(1, Math.floor(rect.width * dpr));
  canvas.height = Math.max(1, Math.floor(rect.height * dpr));
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}
window.addEventListener("resize", resizeAtlas);

function updateLegend() {
  const box = document.getElementById("atlasLegend");
  box.style.display = labelMode === "legend" ? "flex" : "none";
  box.innerHTML = "";
  const counts = Array(9).fill(0);
  VIZ.nodes.forEach((n) => {
    if (yearCutoff && n.y !== yearCutoff) return;
    counts[layer === "keyword" ? n.ck : n.cs] += 1;
  });
  for (let i = 0; i < 9; i++) {
    const ci = canonInfo(layer, i);
    const el = document.createElement("div");
    el.className = "legend-item" + (selectedCluster === i ? " selected" : "");
    el.innerHTML = `<span class="legend-dot" style="background:${ci.color};"></span><span>${ci.name} (${counts[i]})</span>`;
    el.onclick = () => { selectedCluster = selectedCluster === i ? -1 : i; updateLegend(); };
    box.appendChild(el);
  }
  document.getElementById("atlasStatus").textContent =
    layer === "keyword"
      ? "Keyword: 3,500 connected backbone / 61,575 edges | Q = 0.577"
      : "Semantic (EmbeddingGemma 2): 3,500 backbone / 19,692 edges | Q = 0.755";
}

function nodePos(n, w, h) {
  const nx = n.xk * (1 - morph) + n.xs * morph;
  const ny = n.yk * (1 - morph) + n.ys * morph;
  const pad = 42;
  const sx = pad + nx * (w - 2 * pad);
  const sy = pad + ny * (h - 2 * pad);
  return [(sx - w / 2) * zoom + w / 2 + panX, (sy - h / 2) * zoom + h / 2 + panY];
}

function drawAtlas(ts) {
  if (cur === 4) {
    morph += (targetMorph - morph) * 0.12;
    if (Math.abs(targetMorph - morph) < 0.002) morph = targetMorph;
    const w = canvas.clientWidth, h = canvas.clientHeight;
    ctx.clearRect(0, 0, w, h);

    // Compute centroids for halos and on-canvas labels
    const sums = Array.from({ length: 9 }, () => ({ x: 0, y: 0, n: 0 }));
    VIZ.nodes.forEach((n) => {
      const c = layer === "keyword" ? n.ck : n.cs;
      const [x, y] = nodePos(n, w, h);
      sums[c].x += x; sums[c].y += y; sums[c].n += 1;
    });

    // 1. Cluster halos
    if (showHulls) {
      sums.forEach((s, i) => {
        if (!s.n || i === 8) return;
        if (selectedCluster !== -1 && selectedCluster !== i) return;
        const cx = s.x / s.n, cy = s.y / s.n;
        const r = 78 * Math.sqrt(zoom);
        const col = canonInfo(layer, i).color;
        const grad = ctx.createRadialGradient(cx, cy, 4, cx, cy, r);
        grad.addColorStop(0, col + "38");
        grad.addColorStop(1, col + "00");
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.arc(cx, cy, r, 0, Math.PI * 2);
        ctx.fill();
      });
    }

    // 2. Backbone edges + track nodes that have >= 1 visible edge
    const edges = VIZ.edges[layer];
    const visibleDeg = new Uint16Array(VIZ.nodes.length);
    const hopDist = hoveredIdx >= 0 ? getHopDistances(layer, hoveredIdx, hopSize) : null;
    const badgeEl = document.getElementById("atlasBadge");
    if (hopDist) {
      const pct = ((hopDist.size / VIZ.nodes.length) * 100).toFixed(1);
      badgeEl.textContent = `Reached in ${hopSize} hop${hopSize > 1 ? "s" : ""}: ${hopDist.size.toLocaleString()} / ${VIZ.nodes.length.toLocaleString()} papers (${pct}%)`;
    } else {
      badgeEl.textContent = "Scroll: zoom | Drag: pan | Hover node to test 1-6 degrees of separation";
    }
    for (let i = 0; i < edges.length; i++) {
      const [u, v] = edges[i];
      const nu = VIZ.nodes[u], nv = VIZ.nodes[v];
      if (yearCutoff && (nu.y !== yearCutoff || nv.y !== yearCutoff)) continue;
      visibleDeg[u] += 1;
      visibleDeg[v] += 1;
      const cu = layer === "keyword" ? nu.ck : nu.cs;
      const du = hopDist ? hopDist.get(u) : undefined;
      const dv = hopDist ? hopDist.get(v) : undefined;
      const inWave = du !== undefined && dv !== undefined;
      if (selectedCluster !== -1 && cu !== selectedCluster && !inWave) continue;
      const [x1, y1] = nodePos(nu, w, h);
      const [x2, y2] = nodePos(nv, w, h);
      if (inWave) {
        const dMax = Math.max(du, dv);
        ctx.strokeStyle = HOP_COLORS[Math.min(6, dMax)] + (dMax === 1 ? "EE" : "88");
        ctx.lineWidth = dMax === 1 ? 1.6 : 1.0;
      } else {
        ctx.strokeStyle = "rgba(148, 163, 184, 0.12)";
        ctx.lineWidth = 0.6;
      }
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
    }

    // 3. Nodes
    const q = searchQuery.trim().toLowerCase();
    const pulse = 0.5 + 0.5 * Math.sin((ts || 0) / 260);
    for (let i = 0; i < VIZ.nodes.length; i++) {
      const n = VIZ.nodes[i];
      if (yearCutoff && n.y !== yearCutoff) continue;
      if (visibleDeg[i] === 0) continue;
      const c = layer === "keyword" ? n.ck : n.cs;
      const deg = layer === "keyword" ? n.dk : n.ds;
      const [x, y] = nodePos(n, w, h);
      const match = q && (n.t.toLowerCase().includes(q) || n.kw.some((k) => k.includes(q)));
      const dHop = hopDist ? hopDist.get(i) : undefined;
      const inHov = !hopDist || dHop !== undefined;
      const inFocus = (selectedCluster === -1 || c === selectedCluster) && (!q || match) && inHov;
      const r = Math.min(7.5, 1.8 + Math.sqrt(deg) * 0.25) * (i === hoveredIdx ? 1.7 : 1);
      ctx.globalAlpha = inFocus ? 0.94 : 0.10;
      ctx.fillStyle = (hopDist && dHop !== undefined) ? HOP_COLORS[Math.min(6, dHop)] : canonInfo(layer, c).color;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();

      if (match) {
        ctx.globalAlpha = 0.9;
        ctx.strokeStyle = "#FFFFFF";
        ctx.lineWidth = 1.6;
        ctx.beginPath();
        ctx.arc(x, y, r + 3 + pulse * 5, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;

    // 4. On-canvas cluster titles (top 8 named tracks only; gray niche tracks stay unlabeled)
    if (labelMode === "canvas") {
      ctx.font = "700 10.5px Inter, Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      const drawPill = (cx, cy, txt, borderCol) => {
        const tw = ctx.measureText(txt).width + 12;
        ctx.fillStyle = "rgba(15, 23, 42, 0.86)";
        ctx.strokeStyle = borderCol;
        ctx.lineWidth = 1.3;
        ctx.beginPath();
        ctx.roundRect(cx - tw / 2, cy - 10, tw, 20, 10);
        ctx.fill();
        ctx.stroke();
        ctx.fillStyle = "#F8FAFC";
        ctx.fillText(txt, cx, cy);
      };
      sums.forEach((s, i) => {
        if (!s.n || i === 8) return;
        if (selectedCluster !== -1 && selectedCluster !== i) return;
        drawPill(s.x / s.n, s.y / s.n, canonInfo(layer, i).short, canonInfo(layer, i).color);
      });
    }
  }
  requestAnimationFrame(drawAtlas);
}
requestAnimationFrame(drawAtlas);

canvas.addEventListener("wheel", (e) => {
  e.preventDefault();
  zoom = Math.max(0.6, Math.min(8, zoom * (e.deltaY < 0 ? 1.15 : 0.87)));
});
canvas.addEventListener("mousedown", (e) => { dragging = true; lastX = e.clientX; lastY = e.clientY; });
window.addEventListener("mouseup", () => { dragging = false; });
canvas.addEventListener("mousemove", (e) => {
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left, my = e.clientY - rect.top;
  if (dragging) {
    panX += e.clientX - lastX; panY += e.clientY - lastY;
    lastX = e.clientX; lastY = e.clientY;
    return;
  }
  let best = -1, bestD = 12 * 12;
  const w = canvas.clientWidth, h = canvas.clientHeight;
  for (let i = 0; i < VIZ.nodes.length; i++) {
    const [x, y] = nodePos(VIZ.nodes[i], w, h);
    const d2 = (x - mx) * (x - mx) + (y - my) * (y - my);
    if (d2 < bestD) { bestD = d2; best = i; }
  }
  hoveredIdx = best;
  if (best >= 0) {
    const n = VIZ.nodes[best];
    const cIdx = layer === "keyword" ? n.ck : n.cs;
    const ci = canonInfo(layer, cIdx);
    const subLabel = ci.name;
    tooltip.style.display = "block";
    tooltip.style.left = Math.min(w - 320, mx + 14) + "px";
    tooltip.style.top = Math.min(h - 115, my + 14) + "px";
    tooltip.innerHTML = `<strong>${n.t}</strong><br/><span style="color:${ci.color};font-weight:700;">${subLabel}</span><br/>Year: ${n.y} | KW deg: ${n.dk} | Sem deg: ${n.ds}<br/><span style="color:#94A3B8;">${n.kw.join(", ")}</span>`;
  } else {
    tooltip.style.display = "none";
  }
});

document.getElementById("btnLayerKw").onclick = () => {
  layer = "keyword"; targetMorph = 0; selectedCluster = -1;
  document.getElementById("btnLayerKw").classList.add("active");
  document.getElementById("btnLayerSem").classList.remove("active");
  updateLegend();
};
document.getElementById("btnLayerSem").onclick = () => {
  layer = "semantic"; targetMorph = 1; selectedCluster = -1;
  document.getElementById("btnLayerSem").classList.add("active");
  document.getElementById("btnLayerKw").classList.remove("active");
  updateLegend();
};
document.getElementById("btnHulls").onclick = (e) => { showHulls = !showHulls; e.target.classList.toggle("active", showHulls); };
document.getElementById("btnLabels").onclick = (e) => {
  labelMode = labelMode === "legend" ? "canvas" : "legend";
  e.target.textContent = labelMode === "legend" ? "Labels: Legend" : "Labels: On-Canvas";
  e.target.classList.toggle("active", labelMode === "canvas");
  updateLegend();
};
document.querySelectorAll(".hop-btn").forEach((btn) => {
  btn.onclick = () => {
    hopSize = parseInt(btn.dataset.hop, 10);
    document.querySelectorAll(".hop-btn").forEach((b) => b.classList.toggle("active", b === btn));
  };
});
document.getElementById("btnReset").onclick = () => {
  zoom = 1; panX = 0; panY = 0; selectedCluster = -1; searchQuery = "";
  document.getElementById("atlasSearch").value = "";
  updateLegend();
};
document.getElementById("atlasSearch").oninput = (e) => { searchQuery = e.target.value; };

function setYearCutoff(yr) {
  yearCutoff = yr;
  document.getElementById("btnYearAll").classList.toggle("active", yr === 0);
  document.getElementById("yearLabel").textContent = yr === 0 ? "All" : `${yr}`;
  if (yr > 0) document.getElementById("yearSlider").value = yr;
  updateLegend();
}
document.getElementById("btnYearAll").onclick = () => {
  if (yearPlayTimer) { clearInterval(yearPlayTimer); yearPlayTimer = null; document.getElementById("btnYearPlay").textContent = "Play"; }
  setYearCutoff(0);
};
document.getElementById("yearSlider").oninput = (e) => {
  if (yearPlayTimer) { clearInterval(yearPlayTimer); yearPlayTimer = null; document.getElementById("btnYearPlay").textContent = "Play"; }
  setYearCutoff(parseInt(e.target.value, 10));
};
document.getElementById("btnYearPlay").onclick = (e) => {
  if (yearPlayTimer) {
    clearInterval(yearPlayTimer); yearPlayTimer = null; e.target.textContent = "Play";
    return;
  }
  let y = 2020;
  setYearCutoff(y);
  e.target.textContent = "Stop";
  yearPlayTimer = setInterval(() => {
    y += 1;
    if (y > 2026) { clearInterval(yearPlayTimer); yearPlayTimer = null; e.target.textContent = "Play"; return; }
    setYearCutoff(y);
  }, 950);
};

updateLegend();
showSlide(0);
</script>
</body>
</html>
"""


def main() -> None:
    viz_text = VIZ_JSON.read_text(encoding="utf-8")
    json.loads(viz_text)
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    html = HTML_TEMPLATE.replace("__VIZ_DATA_JSON__", viz_text)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
