<script setup lang="ts">
import { computed, ref } from 'vue'
import { clusterColor, useVizData } from '../composables/useVizData'

const props = defineProps<{
  kind:
    | 'corpus-years'
    | 'weight-vs-degree'
    | 'degree-diagnostics'
    | 'null-validation'
    | 'tracks-15'
    | 'cross-alignment'
    | 'centrality-heatmap'
    | 'ga-roles'
    | 'rq3-yearly'
    | 'rq3-controls'
    | 'rq3-shifts'
    | 'rq3-drift'
}>()

const { data } = useVizData()

// Interactive local toggles per chart kind
const degTab = ref<'ccdf' | 'knn' | 'ck' | 'rich'>('ccdf')
const nullMode = ref<'effect' | 'zscore'>('effect')
const nullModel = ref<'configuration' | 'er'>('configuration')
const alignMode = ref<'heatmap' | 'sankey'>('heatmap')
const centLayer = ref<'keyword' | 'semantic'>('semantic')
const gaLayer = ref<'keyword' | 'semantic'>('keyword')
const yearlyMode = ref<'size_matched' | 'full'>('size_matched')
const shiftTab = ref<'keywords' | 'tracks'>('keywords')

const INK = '#1F2933'
const MUTED = '#6B7280'
const ACCENT = '#B45309'
const SLATE = '#334E68'
const TEAL = '#0F766E'

const baseFont = { fontFamily: 'Inter, Segoe UI, sans-serif', color: INK }

const option = computed<any>(() => {
  const m = data.value?.meta
  if (!m) return null

  if (props.kind === 'corpus-years') {
    const yrs = Object.keys(m.corpus.year_counts).sort()
    const vals = yrs.map((y) => m.corpus.year_counts[y])
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { trigger: 'axis' },
      grid: { left: 42, right: 18, top: 24, bottom: 28 },
      xAxis: { type: 'category', data: yrs, axisLabel: { fontSize: 11, color: INK } },
      yAxis: { type: 'value', name: 'Papers', nameTextStyle: { fontSize: 10, color: MUTED }, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      series: [
        {
          type: 'bar',
          data: vals.map((v, i) => ({ value: v, itemStyle: { color: i === 3 ? MUTED : i === 6 ? ACCENT : SLATE, borderRadius: [4, 4, 0, 0] } })),
          barWidth: '52%',
          label: { show: true, position: 'top', fontSize: 10.5, fontWeight: 700, color: INK },
        },
      ],
    }
  }

  if (props.kind === 'weight-vs-degree') {
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { trigger: 'item', formatter: (p: any) => `${p.seriesName}<br/>Mean degree: ${p.value[0]}<br/>Mean weight: ${p.value[1]}` },
      legend: { top: 4, textStyle: { fontSize: 10.5 } },
      grid: { left: 60, right: 62, top: 38, bottom: 40 },
      xAxis: { type: 'log', name: 'Node Degree k (log)', nameLocation: 'middle', nameGap: 24, axisLabel: { fontSize: 10 }, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      yAxis: [
        { type: 'value', name: 'G_kw Mean Jaccard', nameLocation: 'middle', nameGap: 42, min: 0.04, max: 0.16, axisLabel: { fontSize: 10, color: SLATE }, nameTextStyle: { fontSize: 10, color: SLATE }, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        { type: 'value', name: 'G_sem Mean Cosine', nameLocation: 'middle', nameGap: 44, min: 0.85, max: 0.93, axisLabel: { fontSize: 10, color: ACCENT }, nameTextStyle: { fontSize: 10, color: ACCENT }, splitLine: { show: false } },
      ],
      series: [
        { name: 'Keyword G_kw (rho = -0.299)', type: 'line', yAxisIndex: 0, smooth: true, symbolSize: 6, itemStyle: { color: SLATE }, lineStyle: { width: 2.2 }, data: m.topology.keyword.weight_bins },
        { name: 'Semantic G_sem (rho = +0.450)', type: 'line', yAxisIndex: 1, smooth: true, symbolSize: 6, itemStyle: { color: ACCENT }, lineStyle: { width: 2.2 }, data: m.topology.semantic.weight_bins },
      ],
    }
  }

  if (props.kind === 'degree-diagnostics') {
    const dd = m.degree_diagnostics
    if (degTab.value === 'ccdf') {
      return {
        backgroundColor: '#FBF9F5',
        textStyle: baseFont,
        tooltip: { trigger: 'item', formatter: (p: any) => `${p.seriesName}<br/>k = ${p.value[0]}<br/>P(K >= k) = ${p.value[1].toFixed(4)}` },
        legend: { top: 4, textStyle: { fontSize: 10.5 } },
        grid: { left: 64, right: 24, top: 38, bottom: 40 },
        xAxis: { type: 'log', name: 'Degree k', nameLocation: 'middle', nameGap: 24, min: 1, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        yAxis: { type: 'log', name: 'CCDF P(K >= k)', nameLocation: 'middle', nameGap: 46, min: 0.0003, max: 1.05, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        series: [
          { name: 'Keyword G_kw (alpha = 4.78, exp p = 0.0006)', type: 'line', symbolSize: 4, itemStyle: { color: SLATE }, lineStyle: { width: 2.2 }, data: dd.keyword.ccdf.map((r: any) => [r.k, r.ccdf]) },
          {
            name: 'Semantic G_sem (alpha = 4.85, k >= 10 floor)',
            type: 'line',
            symbolSize: 4,
            itemStyle: { color: ACCENT },
            lineStyle: { width: 2.2 },
            data: dd.semantic.ccdf.map((r: any) => [r.k, r.ccdf]),
            markLine: { silent: true, symbol: 'none', lineStyle: { color: ACCENT, type: 'dashed' }, data: [{ xAxis: 10, label: { formatter: 'k >= 10 floor', fontSize: 10 } }] },
          },
        ],
      }
    }
    if (degTab.value === 'knn') {
      return {
        backgroundColor: '#FBF9F5',
        textStyle: baseFont,
        tooltip: { trigger: 'item' },
        legend: { top: 4, textStyle: { fontSize: 10.5 } },
        grid: { left: 64, right: 24, top: 38, bottom: 40 },
        xAxis: { type: 'log', name: 'Degree k', nameLocation: 'middle', nameGap: 24, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        yAxis: { type: 'log', name: 'Mean Neighbor Degree k_nn(k)', nameLocation: 'middle', nameGap: 44, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        series: [
          { name: 'Keyword G_kw (r = +0.401)', type: 'scatter', symbolSize: 6, itemStyle: { color: SLATE, opacity: 0.78 }, data: dd.keyword.knn_of_k.filter((r: any) => r.count >= 2).map((r: any) => [r.k, r.mean_knn]) },
          { name: 'Semantic G_sem (r = +0.012)', type: 'scatter', symbolSize: 6, itemStyle: { color: ACCENT, opacity: 0.85 }, data: dd.semantic.knn_of_k.filter((r: any) => r.count >= 2).map((r: any) => [r.k, r.mean_knn]) },
        ],
      }
    }
    if (degTab.value === 'ck') {
      return {
        backgroundColor: '#FBF9F5',
        textStyle: baseFont,
        tooltip: { trigger: 'item' },
        legend: { top: 4, textStyle: { fontSize: 10.5 } },
        grid: { left: 60, right: 24, top: 38, bottom: 40 },
        xAxis: { type: 'log', name: 'Degree k', nameLocation: 'middle', nameGap: 24, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        yAxis: { type: 'value', name: 'Mean Local Clustering C(k)', nameLocation: 'middle', nameGap: 42, min: 0, max: 1.0, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        series: [
          { name: 'Keyword G_kw', type: 'scatter', symbolSize: 6, itemStyle: { color: SLATE, opacity: 0.78 }, data: dd.keyword.c_of_k.filter((r: any) => r.count >= 2).map((r: any) => [r.k, r.mean_c]) },
          { name: 'Semantic G_sem', type: 'scatter', symbolSize: 6, itemStyle: { color: ACCENT, opacity: 0.85 }, data: dd.semantic.c_of_k.filter((r: any) => r.count >= 2).map((r: any) => [r.k, r.mean_c]) },
        ],
      }
    }
    // Rich club
    const pctLabels = dd.keyword.rich_club.map((_: any, i: number, arr: any[]) => `${Math.round(50 + (49 * i) / Math.max(arr.length - 1, 1))}th`)
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { trigger: 'axis' },
      legend: { top: 4, textStyle: { fontSize: 10.5 } },
      grid: { left: 60, right: 24, top: 38, bottom: 40 },
      xAxis: { type: 'category', name: 'Degree Percentile', nameLocation: 'middle', nameGap: 24, data: pctLabels },
      yAxis: { type: 'value', name: 'Normalized Rich-Club phi_norm(k)', nameLocation: 'middle', nameGap: 42, min: 0.8, max: 2.35, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      series: [
        { name: 'Keyword G_kw (p99 = 2.18)', type: 'line', symbolSize: 7, itemStyle: { color: SLATE }, lineStyle: { width: 2.4 }, data: dd.keyword.rich_club.map((r: any) => r.phi_norm) },
        {
          name: 'Semantic G_sem (p99 = 1.90)',
          type: 'line',
          symbolSize: 7,
          itemStyle: { color: ACCENT },
          lineStyle: { width: 2.4 },
          data: dd.semantic.rich_club.map((r: any) => r.phi_norm),
          markLine: { silent: true, symbol: 'none', lineStyle: { color: MUTED, type: 'dashed' }, data: [{ yAxis: 1.0, label: { formatter: 'Null baseline = 1.0', fontSize: 10 } }] },
        },
      ],
    }
  }

  if (props.kind === 'null-validation') {
    const kwM = m.nulls.keyword[nullModel.value].metrics
    const semM = m.nulls.semantic[nullModel.value].metrics
    if (nullMode.value === 'effect') {
      const cats = ['Transitivity T', 'Clustering C', 'Louvain Q (unw.)']
      const keys = ['transitivity', 'avg_local_clustering', 'louvain_q']
      return {
        backgroundColor: '#FBF9F5',
        textStyle: baseFont,
        tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
        legend: { top: 4, textStyle: { fontSize: 10.5 } },
        grid: { left: 118, right: 28, top: 34, bottom: 26 },
        xAxis: { type: 'value', max: 0.85, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        yAxis: { type: 'category', data: cats, axisLabel: { fontSize: 11, fontWeight: 600 } },
        series: [
          { name: 'G_kw Observed', type: 'bar', data: keys.map((k) => Number(kwM[k].observed.toFixed(3))), itemStyle: { color: SLATE }, label: { show: true, position: 'right', fontSize: 9.5 } },
          { name: 'G_kw Null Mean', type: 'bar', data: keys.map((k) => Number(kwM[k].mean.toFixed(3))), itemStyle: { color: '#CBD5E1' }, label: { show: true, position: 'right', fontSize: 9.5 } },
          { name: 'G_sem Observed', type: 'bar', data: keys.map((k) => Number(semM[k].observed.toFixed(3))), itemStyle: { color: ACCENT }, label: { show: true, position: 'right', fontSize: 9.5 } },
          { name: 'G_sem Null Mean', type: 'bar', data: keys.map((k) => Number(semM[k].mean.toFixed(3))), itemStyle: { color: '#FDE68A' }, label: { show: true, position: 'right', fontSize: 9.5 } },
        ],
      }
    }
    // z-score mode (log scale for huge z-scores)
    const cats = nullModel.value === 'configuration'
      ? ['Transitivity T', 'Clustering C', 'Path Length L', 'Louvain Q', 'Assortativity r']
      : ['Transitivity T', 'Clustering C', 'Path Length L', 'Louvain Q']
    const keys = nullModel.value === 'configuration'
      ? ['transitivity', 'avg_local_clustering', 'lcc_avg_path_length', 'louvain_q', 'degree_assortativity']
      : ['transitivity', 'avg_local_clustering', 'lcc_avg_path_length', 'louvain_q']
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { top: 4, textStyle: { fontSize: 10.5 } },
      grid: { left: 105, right: 42, top: 32, bottom: 28 },
      xAxis: { type: 'log', name: 'z-score (log scale)', nameLocation: 'middle', nameGap: 18, min: 1, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      yAxis: { type: 'category', data: cats, axisLabel: { fontSize: 10.5, fontWeight: 600 } },
      series: [
        { name: 'Keyword G_kw', type: 'bar', data: keys.map((k) => Number(kwM[k].z.toFixed(1))), itemStyle: { color: SLATE }, label: { show: true, position: 'right', fontSize: 9.5 } },
        { name: 'Semantic G_sem', type: 'bar', data: keys.map((k) => Number(semM[k].z.toFixed(1))), itemStyle: { color: ACCENT }, label: { show: true, position: 'right', fontSize: 9.5 } },
      ],
    }
  }

  if (props.kind === 'tracks-15') {
    const list = [...m.tracks.semantic_15].reverse()
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        formatter: (ps: any) => {
          const item = list[ps[0].dataIndex]
          return `<b>S#${item.id}: ${item.terms}</b><br/>Size: ${item.size} papers | Centroid cosine: ${item.cos}<br/>2024-26 vs 2020-23: ${item.delta_pp > 0 ? '+' : ''}${item.delta_pp} pp<br/>Prototype: ${item.proto}`
        },
      },
      grid: { left: 195, right: 52, top: 14, bottom: 26 },
      xAxis: { type: 'value', name: 'Papers', nameTextStyle: { fontSize: 10 }, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      yAxis: { type: 'category', data: list.map((r: any) => r.short), axisLabel: { fontSize: 9.6, color: INK } },
      series: [
        {
          type: 'bar',
          data: list.map((r: any) => ({
            value: r.size,
            itemStyle: { color: r.id <= 8 ? SLATE : ACCENT, borderRadius: [0, 3, 3, 0] },
          })),
          label: { show: true, position: 'right', fontSize: 9.5, formatter: (p: any) => `${p.value} (${list[p.dataIndex].cos})` },
        },
      ],
    }
  }

  if (props.kind === 'cross-alignment') {
    const cl = m.cross_layer
    if (alignMode.value === 'heatmap') {
      const counts: number[][] = cl.diag_counts
      const rows: string[] = cl.diag_kw_labels
      const cols: string[] = cl.diag_sem_labels
      const heatData: any[] = []
      for (let i = 0; i < rows.length; i++) {
        const rowSum = Math.max(1, counts[i].reduce((a, b) => a + b, 0))
        for (let j = 0; j < cols.length; j++) {
          const c = counts[i][j]
          heatData.push({ value: [j, rows.length - 1 - i, Number((c / rowSum).toFixed(3))], rawCount: c, rowName: rows[i], colName: cols[j] })
        }
      }
      return {
        backgroundColor: '#FBF9F5',
        textStyle: baseFont,
        tooltip: { formatter: (p: any) => `<b>${p.data.rowName}</b> -> <b>${p.data.colName}</b><br/>Shared papers: <b>${p.data.rawCount}</b> (${(p.value[2] * 100).toFixed(1)}% of KW row)` },
        grid: { left: 158, right: 20, top: 14, bottom: 92 },
        xAxis: [
          { type: 'category', data: cols, axisLabel: { rotate: 34, fontSize: 9.2, color: INK }, splitArea: { show: true } },
          { type: 'value', min: 0, max: cols.length, show: false },
        ],
        yAxis: { type: 'category', data: [...rows].reverse(), axisLabel: { fontSize: 9.2, color: INK }, splitArea: { show: true } },
        visualMap: { show: false, min: 0, max: 0.78, inRange: { color: ['#FBF9F5', '#DBEAFE', '#60A5FA', '#1E40AF', '#1E3A8A'] } },
        series: [
          {
            type: 'heatmap',
            xAxisIndex: 0,
            data: heatData,
            label: {
              show: true,
              fontSize: 9.2,
              formatter: (p: any) => String(p.data.rawCount),
              color: (p: any) => (p.value[2] > 0.42 ? '#FFFFFF' : p.data.rawCount === 0 ? '#9CA3AF' : INK),
            },
          },
          {
            type: 'line',
            xAxisIndex: 1,
            data: [],
            silent: true,
            markLine: {
              silent: true,
              symbol: 'none',
              label: { show: false },
              lineStyle: { color: ACCENT, width: 1.8, type: 'dashed' },
              data: [{ xAxis: 10 }],
            },
          },
        ],
      }
    }
    // Sankey flow mode
    const kwNodes = cl.diag_kw_labels.map((name: string, i: number) => ({ name, itemStyle: { color: SLATE }, depth: 0 }))
    const semNodes = cl.diag_sem_labels.map((name: string, i: number) => ({ name, itemStyle: { color: clusterColor(i) }, depth: 1 }))
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { trigger: 'item', formatter: (p: any) => (p.dataType === 'edge' ? `${p.data.source} -> ${p.data.target}: <b>${p.data.value} papers</b>` : p.name) },
      series: [
        {
          type: 'sankey',
          left: 10,
          right: 145,
          top: 10,
          bottom: 10,
          nodeWidth: 14,
          nodeGap: 8,
          draggable: false,
          emphasis: { focus: 'adjacency' },
          lineStyle: { color: 'gradient', curveness: 0.5, opacity: 0.42 },
          label: { fontSize: 9.5, color: INK },
          data: [...kwNodes, ...semNodes],
          links: cl.sankey_links,
        },
      ],
    }
  }

  if (props.kind === 'centrality-heatmap') {
    const order = ['degree', 'strength', 'pagerank', 'eigenvector_lcc', 'katz', 'harmonic', 'betweenness_exact', 'betweenness_weighted']
    const labels = ['Deg', 'Str', 'PR', 'Eig', 'Katz', 'Harm', 'Btw', 'WBtw']
    const mat = m.centrality_and_roles[centLayer.value].spearman
    const cells: any[] = []
    for (let i = 0; i < order.length; i++) {
      for (let j = 0; j < order.length; j++) {
        cells.push([j, order.length - 1 - i, Number(mat[order[i]][order[j]].toFixed(2))])
      }
    }
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { formatter: (p: any) => `${labels[order.length - 1 - p.value[1]]} vs. ${labels[p.value[0]]}: <b>rho = ${p.value[2]}</b>` },
      grid: { left: 42, right: 12, top: 12, bottom: 32 },
      xAxis: { type: 'category', data: labels, axisLabel: { fontSize: 10 } },
      yAxis: { type: 'category', data: [...labels].reverse(), axisLabel: { fontSize: 10 } },
      visualMap: { show: false, min: 0, max: 1, inRange: { color: ['#FEFCE8', '#FDE68A', '#D97706', '#92400E', '#451A03'] } },
      series: [
        {
          type: 'heatmap',
          data: cells,
          label: { show: true, fontSize: 9, fontWeight: 600, color: (p: any) => (p.value[2] > 0.44 ? '#FFFFFF' : INK) },
        },
      ],
    }
  }

  if (props.kind === 'ga-roles') {
    const nodes = data.value?.nodes || []
    const isKw = gaLayer.value === 'keyword'
    const roleColors: Record<string, string> = {
      R1: '#94A3B8',
      R2: '#64748B',
      R3: '#0F766E',
      R4: '#7C3AED',
      R5: '#334E68',
      R6: '#B45309',
      R7: '#DC2626',
    }
    const roleNames: Record<string, string> = {
      R1: 'R1 Ultra-peripheral',
      R2: 'R2 Peripheral',
      R3: 'R3 Non-hub connector',
      R4: 'R4 Kinless',
      R5: 'R5 Provincial hub',
      R6: 'R6 Connector hub',
    }
    const buckets: Record<string, any[]> = { R1: [], R2: [], R3: [], R4: [], R5: [], R6: [] }
    for (const n of nodes) {
      const r = isKw ? n.rk : n.rs
      const pVal = isKw ? n.pk : n.ps
      const zVal = isKw ? n.zk : n.zs
      if (buckets[r]) {
        buckets[r].push({ value: [pVal, zVal], title: n.t, year: n.y, deg: isKw ? n.dk : n.ds })
      }
    }
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: {
        trigger: 'item',
        formatter: (p: any) => `<b>${p.data.title}</b> (${p.data.year})<br/>${p.seriesName}<br/>P = ${p.value[0]}, z = ${p.value[1]}, deg = ${p.data.deg}`,
      },
      legend: { top: 2, itemWidth: 10, itemHeight: 10, textStyle: { fontSize: 9.2 } },
      grid: { left: 52, right: 20, top: 54, bottom: 38 },
      xAxis: { type: 'value', name: 'Participation Coefficient P_i', nameLocation: 'middle', nameGap: 23, min: -0.02, max: 0.88, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      yAxis: { type: 'value', name: 'Within-Module z_i', nameLocation: 'middle', nameGap: 34, nameTextStyle: { fontSize: 10 }, min: -2.2, max: isKw ? 5.2 : 9.8, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      series: Object.keys(buckets).map((r) => ({
        name: `${roleNames[r]} (${buckets[r].length})`,
        type: 'scatter',
        symbolSize: r === 'R5' || r === 'R6' ? 7.5 : 4.2,
        itemStyle: { color: roleColors[r], opacity: r === 'R5' || r === 'R6' ? 0.92 : 0.45 },
        data: buckets[r],
        markLine:
          r === 'R6'
            ? {
                silent: true,
                symbol: 'none',
                lineStyle: { color: ACCENT, type: 'dashed', width: 1.2 },
                data: [
                  { yAxis: 2.5, label: { position: 'insideEndTop', formatter: 'Hub cutoff z = 2.5', fontSize: 9.2, color: ACCENT } },
                  { xAxis: 0.3, label: { position: 'insideStartTop', formatter: 'P = 0.30', fontSize: 9.2, color: ACCENT } },
                ],
              }
            : undefined,
      })),
    }
  }

  if (props.kind === 'rq3-yearly') {
    const yrs = Object.keys(m.rq3.yearly_full).sort()
    if (yearlyMode.value === 'full') {
      return {
        backgroundColor: '#FBF9F5',
        textStyle: baseFont,
        tooltip: { trigger: 'axis' },
        legend: { top: 4, textStyle: { fontSize: 10.5 } },
        grid: { left: 56, right: 56, top: 38, bottom: 28 },
        xAxis: { type: 'category', data: yrs },
        yAxis: [
          { type: 'value', name: 'G_kw Avg Degree <k>', nameLocation: 'middle', nameGap: 36, min: 0, max: 13, axisLabel: { color: SLATE }, nameTextStyle: { fontSize: 10, color: SLATE }, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
          { type: 'value', name: 'Edition Papers (N)', nameLocation: 'middle', nameGap: 38, min: 0, max: 600, axisLabel: { color: MUTED }, nameTextStyle: { fontSize: 10, color: MUTED }, splitLine: { show: false } },
        ],
        series: [
          { name: 'Edition size N', type: 'bar', yAxisIndex: 1, barWidth: '42%', itemStyle: { color: '#E5DFD5' }, data: yrs.map((y) => m.rq3.yearly_full[y].keyword.n_nodes) },
          { name: 'G_kw Full <k> (tracks N)', type: 'line', yAxisIndex: 0, symbolSize: 7, itemStyle: { color: SLATE }, lineStyle: { width: 2.6 }, data: yrs.map((y) => Number(m.rq3.yearly_full[y].keyword.avg_degree.toFixed(2))) },
        ],
      }
    }
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { trigger: 'axis' },
      legend: { top: 2, itemGap: 8, itemWidth: 18, textStyle: { fontSize: 9.5 } },
      grid: { left: 58, right: 56, top: 52, bottom: 28 },
      xAxis: { type: 'category', data: yrs },
      yAxis: [
        { type: 'value', name: 'Size-Matched Q and C (N=259)', nameLocation: 'middle', nameGap: 40, min: 0.3, max: 0.8, axisLabel: { color: ACCENT }, nameTextStyle: { fontSize: 10, color: ACCENT }, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        { type: 'value', name: 'Q / Q_ER Ratio', nameLocation: 'middle', nameGap: 36, min: 1.0, max: 3.2, axisLabel: { color: TEAL }, nameTextStyle: { fontSize: 10, color: TEAL }, splitLine: { show: false } },
      ],
      series: [
        { name: 'G_kw Size-Matched Q', type: 'line', yAxisIndex: 0, symbolSize: 7, itemStyle: { color: SLATE }, lineStyle: { width: 2.3 }, data: yrs.map((y) => Number(m.rq3.yearly_size_matched[y].keyword.louvain_q.toFixed(3))) },
        { name: 'G_sem Size-Matched Q', type: 'line', yAxisIndex: 0, symbolSize: 7, itemStyle: { color: ACCENT }, lineStyle: { width: 2.5 }, data: yrs.map((y) => Number(m.rq3.yearly_size_matched[y].semantic.louvain_q.toFixed(3))) },
        { name: 'G_kw Size-Matched C', type: 'line', yAxisIndex: 0, symbol: 'rect', symbolSize: 6, itemStyle: { color: SLATE }, lineStyle: { width: 2, type: 'dotted' }, data: yrs.map((y) => Number(m.rq3.yearly_size_matched[y].keyword.avg_local_clustering.toFixed(3))) },
        { name: 'G_sem Size-Matched C', type: 'line', yAxisIndex: 0, symbol: 'rect', symbolSize: 6, itemStyle: { color: ACCENT }, lineStyle: { width: 2, type: 'dotted' }, data: yrs.map((y) => Number(m.rq3.yearly_size_matched[y].semantic.avg_local_clustering.toFixed(3))) },
        { name: 'G_kw Q / Q_ER', type: 'line', yAxisIndex: 1, symbol: 'triangle', symbolSize: 7, itemStyle: { color: MUTED }, lineStyle: { width: 2, type: 'dashed' }, data: yrs.map((y) => Number(m.rq3.yearly_er_ratios[y].keyword.louvain_q.ratio.toFixed(2))) },
        { name: 'G_sem Q / Q_ER (stable 2.71-2.88)', type: 'line', yAxisIndex: 1, symbolSize: 6, itemStyle: { color: TEAL }, lineStyle: { width: 2, type: 'dashed' }, data: yrs.map((y) => Number(m.rq3.yearly_er_ratios[y].semantic.louvain_q.ratio.toFixed(2))) },
      ],
    }
  }

  if (props.kind === 'rq3-controls') {
    const ck = m.rq3.controls.keyword
    const cs = m.rq3.controls.semantic
    const rows = [
      { lbl: 'G_kw Central retained', z: ck.retention.z },
      { lbl: 'G_kw Keyword |dP|', z: ck.kw_shift.z },
      { lbl: 'G_kw Comm continued', z: ck.communities.continued.z },
      { lbl: 'G_kw Comm split', z: ck.communities.split.z },
      { lbl: 'G_kw Comm merged', z: ck.communities.merged.z },
      { lbl: 'G_kw Partition NMI', z: ck.communities.nmi.z },
      { lbl: 'G_sem Central retained', z: cs.retention.z },
      { lbl: 'G_sem Keyword |dP|', z: cs.kw_shift.z },
      { lbl: 'G_sem Comm continued', z: cs.communities.continued.z },
      { lbl: 'G_sem Comm split', z: cs.communities.split.z },
      { lbl: 'G_sem Comm merged', z: cs.communities.merged.z },
      { lbl: 'G_sem Partition NMI', z: cs.communities.nmi.z },
    ].reverse()
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: { trigger: 'axis', formatter: (p: any) => `${p[0].name}: <b>z = ${p[0].value > 0 ? '+' : ''}${p[0].value}</b>` },
      grid: { left: 155, right: 32, top: 18, bottom: 32 },
      xAxis: { type: 'value', name: 'z-score vs. 50-Run Control Without Time Order', nameLocation: 'middle', nameGap: 20, min: -3, max: 3, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      yAxis: { type: 'category', data: rows.map((r) => r.lbl), axisLabel: { fontSize: 10 } },
      series: [
        {
          type: 'bar',
          barWidth: 11,
          data: rows.map((r) => ({
            value: Number(r.z.toFixed(2)),
            itemStyle: { color: r.lbl.startsWith('G_kw') ? SLATE : ACCENT, borderRadius: 3 },
          })),
          label: { show: true, position: 'right', fontSize: 9.5, formatter: (p: any) => `${p.value > 0 ? '+' : ''}${p.value}` },
          markArea: {
            silent: true,
            itemStyle: { color: 'rgba(15, 118, 110, 0.08)' },
            data: [[{ xAxis: -2 }, { xAxis: 2 }]],
          },
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { color: MUTED, type: 'dashed' },
            data: [{ xAxis: -2 }, { xAxis: 0 }, { xAxis: 2 }],
          },
        },
      ],
    }
  }

  if (props.kind === 'rq3-shifts') {
    if (shiftTab.value === 'keywords') {
      const dec = [...m.rq3.keywords_declining.slice(0, 5)].reverse()
      const inc = [...m.rq3.keywords_emerging.slice(0, 5)].reverse()
      const items = [...dec, ...inc]
      return {
        backgroundColor: '#FBF9F5',
        textStyle: baseFont,
        tooltip: {
          trigger: 'axis',
          formatter: (ps: any) => {
            const it = items[ps[0].dataIndex]
            return `<b>${it.keyword}</b><br/>2020-23: ${it.early_count} -> 2024-26: ${it.late_count}<br/>Shift: ${(it.delta * 100).toFixed(2)} pp | Holm p = ${it.p_holm.toExponential(1)}`
          },
        },
        grid: { left: 165, right: 48, top: 14, bottom: 32 },
        xAxis: { type: 'value', name: 'Share Change, 2024-2026 minus 2020-2023 (pp)', nameLocation: 'middle', nameGap: 20, min: -3.2, max: 5.8, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
        yAxis: { type: 'category', data: items.map((r: any) => `${r.keyword}${r.significant ? ' *' : ''}`), axisLabel: { fontSize: 10.2 } },
        series: [
          {
            type: 'bar',
            barWidth: 14,
            data: items.map((r: any) => ({
              value: Number((r.delta * 100).toFixed(2)),
              itemStyle: { color: r.delta >= 0 ? ACCENT : SLATE, borderRadius: 3 },
            })),
            label: { show: true, position: 'right', fontSize: 9.8, formatter: (p: any) => `${p.value > 0 ? '+' : ''}${p.value}` },
          },
        ],
      }
    }
    const tracks = [...m.tracks.semantic_15].sort((a: any, b: any) => a.delta_pp - b.delta_pp)
    return {
      backgroundColor: '#FBF9F5',
      textStyle: baseFont,
      tooltip: {
        trigger: 'axis',
        formatter: (ps: any) => {
          const it = tracks[ps[0].dataIndex]
          return `<b>S#${it.id}: ${it.terms}</b><br/>Early: ${it.early} -> Late: ${it.late}<br/>Shift: ${it.delta_pp > 0 ? '+' : ''}${it.delta_pp} pp`
        },
      },
      grid: { left: 192, right: 44, top: 10, bottom: 30 },
      xAxis: { type: 'value', name: 'Track Share Shift (pp)', nameLocation: 'middle', nameGap: 18, min: -6.2, max: 4.0, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      yAxis: { type: 'category', data: tracks.map((r: any) => r.short), axisLabel: { fontSize: 9.3 } },
      series: [
        {
          type: 'bar',
          barWidth: 10,
          data: tracks.map((r: any) => ({
            value: r.delta_pp,
            itemStyle: { color: r.delta_pp >= 0 ? ACCENT : SLATE, borderRadius: 2 },
          })),
          label: { show: true, position: 'right', fontSize: 8.8, formatter: (p: any) => `${p.value > 0 ? '+' : ''}${p.value}` },
        },
      ],
    }
  }

  // rq3-drift
  const dy = m.rq3.drift_yearly
  const noT3 = m.rq3.cross_track_drift.centroid_drift_excluding_track3
  const mk = m.rq3.mccreery_markers.yearly
  const yrs = dy.map((r: any) => String(r.year))
  return {
    backgroundColor: '#FBF9F5',
    textStyle: baseFont,
    tooltip: { trigger: 'axis' },
    legend: { top: 2, textStyle: { fontSize: 9.8 } },
    grid: { left: 54, right: 54, top: 52, bottom: 26 },
    xAxis: { type: 'category', data: yrs },
    yAxis: [
      { type: 'value', name: 'Drift (x10^-3)', nameGap: 10, min: 0, max: 4.4, axisLabel: { color: SLATE }, nameTextStyle: { color: SLATE, fontSize: 9.8 }, splitLine: { lineStyle: { color: '#E5DFD5', type: 'dashed' } } },
      { type: 'value', name: 'Elevated (%)', nameGap: 10, min: 0, max: 50, axisLabel: { color: ACCENT }, nameTextStyle: { color: ACCENT, fontSize: 9.8 }, splitLine: { show: false } },
    ],
    series: [
      {
        name: 'Elevated Abstracts >= p95 (%)',
        type: 'bar',
        yAxisIndex: 1,
        barWidth: '40%',
        itemStyle: { color: 'rgba(180,83,9,0.24)', borderColor: ACCENT, borderWidth: 1.2, borderRadius: [4, 4, 0, 0] },
        label: { show: true, position: 'insideTop', distance: 3, fontSize: 9.2, fontWeight: 700, color: '#92400E', formatter: (p: any) => (p.value >= 15 ? `${p.value}%` : '') },
        data: mk.map((r: any) => r.pct_above_paper_p95),
      },
      {
        name: 'All-Corpus Centroid Drift',
        type: 'line',
        yAxisIndex: 0,
        symbolSize: 8,
        itemStyle: { color: SLATE },
        lineStyle: { width: 2.6 },
        data: dy.map((r: any) => (r.centroid_cosine_drift_from_prev === null ? null : Number((r.centroid_cosine_drift_from_prev * 1000).toFixed(2)))),
      },
      {
        name: 'Excluding Track #3 (Turkish NLP/LLMs)',
        type: 'line',
        yAxisIndex: 0,
        symbolSize: 6,
        itemStyle: { color: TEAL },
        lineStyle: { width: 2, type: 'dashed' },
        data: yrs.map((y: string) => (noT3[y] !== undefined ? Number((noT3[y] * 1000).toFixed(2)) : null)),
      },
    ],
  }
})
</script>

<template>
  <div class="flex flex-col h-full gap-1.5">
    <!-- Optional interactive controls per chart kind -->
    <div v-if="kind === 'degree-diagnostics'" class="flex items-center gap-1.5 flex-wrap">
      <button class="pill-btn" :class="{ active: degTab === 'ccdf' }" @click="degTab = 'ccdf'">CCDF P(K &ge; k)</button>
      <button class="pill-btn" :class="{ active: degTab === 'knn' }" @click="degTab = 'knn'">Neighbor Degree <i>k</i><sub>nn</sub>(<i>k</i>)</button>
      <button class="pill-btn" :class="{ active: degTab === 'ck' }" @click="degTab = 'ck'">Clustering C(k)</button>
      <button class="pill-btn" :class="{ active: degTab === 'rich' }" @click="degTab = 'rich'">Rich-Club &phi;<sub>norm</sub>(<i>k</i>)</button>
    </div>

    <div v-else-if="kind === 'null-validation'" class="flex items-center justify-between flex-wrap gap-1.5">
      <div class="flex items-center gap-1">
        <button class="pill-btn" :class="{ active: nullModel === 'configuration' }" @click="nullModel = 'configuration'">Configuration (2M swaps)</button>
        <button class="pill-btn" :class="{ active: nullModel === 'er' }" @click="nullModel = 'er'">ER Random G(N, M)</button>
      </div>
      <div class="flex items-center gap-1">
        <button class="pill-btn" :class="{ active: nullMode === 'effect' }" @click="nullMode = 'effect'">Observed vs. Null Mean</button>
        <button class="pill-btn" :class="{ active: nullMode === 'zscore' }" @click="nullMode = 'zscore'">50-Run z-Scores</button>
      </div>
    </div>

    <div v-else-if="kind === 'cross-alignment'" class="flex items-center justify-between flex-wrap gap-1.5">
      <div class="flex items-center gap-1.5">
        <button class="pill-btn" :class="{ active: alignMode === 'heatmap' }" @click="alignMode = 'heatmap'">Diagonal Alignment Matrix</button>
        <button class="pill-btn" :class="{ active: alignMode === 'sankey' }" @click="alignMode = 'sankey'">Cross-Layer Sankey Flow</button>
      </div>
      <span class="text-[11px] text-[#6B7280] tabular-nums">
        Shared edges: <b class="text-[#1F2933]">6,244</b> (31.7% overlap) | NMI = <b class="text-[#1F2933]">0.289</b> | ARI = <b class="text-[#1F2933]">0.175</b>
      </span>
    </div>

    <div v-else-if="kind === 'centrality-heatmap'" class="flex items-center justify-between gap-1">
      <span class="text-[10.5px] font-bold text-[#6B7280] uppercase">8x8 Spearman Matrix</span>
      <div class="flex items-center gap-1">
        <button class="pill-btn" :class="{ active: centLayer === 'semantic' }" @click="centLayer = 'semantic'"><i>G</i><sub>sem</sub></button>
        <button class="pill-btn" :class="{ active: centLayer === 'keyword' }" @click="centLayer = 'keyword'"><i>G</i><sub>kw</sub></button>
      </div>
    </div>

    <div v-else-if="kind === 'ga-roles'" class="flex items-center justify-between flex-wrap gap-1.5">
      <div class="flex items-center gap-1.5">
        <button class="pill-btn" :class="{ active: gaLayer === 'keyword' }" @click="gaLayer = 'keyword'">Keyword <i>G</i><sub>kw</sub> (27 Connector Hubs)</button>
        <button class="pill-btn" :class="{ active: gaLayer === 'semantic' }" @click="gaLayer = 'semantic'">Semantic <i>G</i><sub>sem</sub> (81 Provincial Hubs)</button>
      </div>
      <span class="text-[10.5px] text-[#6B7280]">Hover any dot to inspect paper title</span>
    </div>

    <div v-else-if="kind === 'rq3-yearly'" class="flex items-center justify-between flex-wrap gap-1.5">
      <div class="flex items-center gap-1.5">
        <button class="pill-btn" :class="{ active: yearlyMode === 'size_matched' }" @click="yearlyMode = 'size_matched'">Size-Matched (N = 259, 50 draws)</button>
        <button class="pill-btn" :class="{ active: yearlyMode === 'full' }" @click="yearlyMode = 'full'">Full Edition Illusion</button>
      </div>
      <span class="text-[10.5px] text-[#6B7280]">Rolling 2-yr <i>G</i><sub>sem</sub> Q: 0.685-0.713 (100% LCC)</span>
    </div>

    <div v-else-if="kind === 'rq3-shifts'" class="flex items-center justify-between flex-wrap gap-1.5">
      <div class="flex items-center gap-1.5">
        <button class="pill-btn" :class="{ active: shiftTab === 'keywords' }" @click="shiftTab = 'keywords'">Holm-Corrected Keywords (326 tested)</button>
        <button class="pill-btn" :class="{ active: shiftTab === 'tracks' }" @click="shiftTab = 'tracks'">All 15 Semantic Tracks</button>
      </div>
      <span class="text-[10.5px] text-[#6B7280]">2024-2026 (N=1,248) minus 2020-2023 (N=1,380)</span>
    </div>

    <div class="stage-card flex-1 min-h-0 overflow-hidden">
      <EChartBox :option="option" height="100%" />
    </div>
  </div>
</template>
