<script setup lang="ts">
import { computed, ref } from 'vue'
import { useVizData } from '../composables/useVizData'

const { data } = useVizData()
const viewMode = ref<'bipartite' | 'projected'>('bipartite')
const dropTurkey = ref(false)

const option = computed(() => {
  const demo = data.value?.bipartite_demo
  if (!demo) return null

  const papers = demo.papers as any[]
  const keywords = (demo.keywords as any[]).filter((k) => !(dropTurkey.value && k.is_stopword))

  const nodes: any[] = []
  const links: any[] = []

  if (viewMode.value === 'bipartite') {
    papers.forEach((p, i) => {
      const y = 18 + (i * 364) / Math.max(papers.length - 1, 1)
      nodes.push({
        id: p.id,
        name: `${p.id} (${p.year})`,
        x: 165,
        y,
        symbol: 'circle',
        symbolSize: 13,
        itemStyle: {
          color: p.has_turkey ? (dropTurkey.value ? '#9CA3AF' : '#DC2626') : '#334E68',
          borderColor: '#FFFFFF',
          borderWidth: 1.5,
        },
        label: { show: true, position: 'left', distance: 6, fontSize: 9, color: '#1F2933', formatter: () => p.title.slice(0, 22) },
        tooltip: { formatter: () => `<b>${p.title}</b><br/>Year: ${p.year} | Total tags: ${p.n_kw_total}<br/>Shown tags: ${p.kws.join(', ')}` },
      })
    })
    keywords.forEach((k, i) => {
      const y = 46 + (i * 308) / Math.max(keywords.length - 1, 1)
      nodes.push({
        id: k.id,
        name: k.label,
        x: 410,
        y,
        symbol: 'roundRect',
        symbolSize: [16, 13],
        itemStyle: {
          color: k.is_stopword ? '#DC2626' : '#B45309',
          borderColor: '#FFFFFF',
          borderWidth: 1.5,
        },
        label: {
          show: true,
          position: 'right',
          distance: 6,
          fontSize: 9.8,
          fontWeight: 700,
          color: k.is_stopword ? '#B91C1C' : '#1F2933',
          formatter: () => (k.is_stopword ? 'turkey (noise)' : k.label === 'convolutional neural networks' ? 'CNN' : k.label),
        },
        tooltip: { formatter: () => `<b>Keyword: ${k.label}</b><br/>${k.is_stopword ? 'Dropped venue-country stopword (16 papers, 120 false clique edges)' : 'Technical keyphrase creating a projected paper clique'}` },
      })
    })
    for (const e of demo.bipartite_edges) {
      if (dropTurkey.value && e.is_stopword) continue
      links.push({
        source: e.source,
        target: e.target,
        lineStyle: {
          color: e.is_stopword ? '#DC2626' : '#475569',
          width: e.is_stopword ? 2.3 : 1.7,
          type: e.is_stopword ? 'dashed' : 'solid',
          opacity: e.is_stopword ? 0.92 : 0.85,
          curveness: 0.08,
        },
      })
    }
  } else {
    // 1-mode Jaccard projection on a clean ring (keep aspect ratio square)
    const cx = 300
    const cy = 200
    const r = 138
    papers.forEach((p, i) => {
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / papers.length
      nodes.push({
        id: p.id,
        name: p.id,
        x: cx + r * Math.cos(ang),
        y: cy + r * Math.sin(ang),
        symbol: 'circle',
        symbolSize: 14,
        itemStyle: {
          color: p.has_turkey ? (dropTurkey.value ? '#9CA3AF' : '#DC2626') : '#334E68',
          borderColor: '#FFFFFF',
          borderWidth: 1.5,
        },
        label: {
          show: true,
          position: Math.cos(ang) >= 0 ? 'right' : 'left',
          distance: 5,
          fontSize: 8.6,
          color: p.has_turkey && dropTurkey.value ? '#6B7280' : '#1F2933',
          formatter: () => p.title.slice(0, 18),
        },
        tooltip: { formatter: () => `<b>${p.title}</b><br/>Year: ${p.year}<br/>Tags: ${p.kws.join(', ')}` },
      })
    })
    for (const e of demo.projected_edges) {
      if (dropTurkey.value && e.only_turkey) continue
      links.push({
        source: e.source,
        target: e.target,
        lineStyle: {
          color: e.only_turkey ? '#DC2626' : '#B45309',
          width: e.only_turkey ? 2.4 : Math.max(1.6, Math.min(4.2, e.weight * 14)),
          type: e.only_turkey ? 'dashed' : 'solid',
          opacity: e.only_turkey ? 0.92 : 0.8,
          curveness: 0.14,
        },
        tooltip: { formatter: () => `Shared: <b>${e.shared.join(', ')}</b><br/>Jaccard weight: ${e.weight}` },
      })
    }
  }

  return {
    backgroundColor: '#FFFFFF',
    tooltip: { trigger: 'item', confine: true, textStyle: { fontSize: 11 } },
    animationDurationUpdate: 500,
    series: [
      {
        type: 'graph',
        layout: 'none',
        roam: false,
        left: viewMode.value === 'bipartite' ? '26%' : '26%',
        right: viewMode.value === 'bipartite' ? '20%' : '26%',
        top: '7%',
        bottom: '7%',
        data: nodes,
        links,
        emphasis: { focus: 'adjacency', lineStyle: { width: 3 } },
      },
    ],
  }
})
</script>

<template>
  <div class="flex flex-col h-full gap-2">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div class="flex items-center gap-1.5">
        <button class="pill-btn" :class="{ active: viewMode === 'bipartite' }" @click="viewMode = 'bipartite'">
          2-Mode Bipartite
        </button>
        <button class="pill-btn" :class="{ active: viewMode === 'projected' }" @click="viewMode = 'projected'">
          1-Mode Jaccard Projection
        </button>
      </div>
      <div class="flex items-center gap-1.5">
        <button class="pill-btn" :class="{ active: !dropTurkey }" @click="dropTurkey = false">
          Raw (Keep "turkey")
        </button>
        <button class="pill-btn" :class="{ active: dropTurkey }" @click="dropTurkey = true">
          Cleaned (Drop "turkey")
        </button>
      </div>
    </div>
    <div class="stage-card flex-1 min-h-0 overflow-hidden">
      <EChartBox :option="option" height="100%" />
    </div>
  </div>
</template>
