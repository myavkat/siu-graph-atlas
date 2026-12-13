<script setup lang="ts">
import { useIsSlideActive } from '@slidev/client'
import Graph from 'graphology'
import Sigma from 'sigma'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { clusterColor, useVizData } from '../composables/useVizData'

const props = defineProps<{
  mode: 'construction' | 'atlas' | 'centrality'
}>()

const isSlideActive = useIsSlideActive()
const { data } = useVizData()
const containerEl = ref<HTMLDivElement | null>(null)
let sigma: Sigma | null = null
let graph: Graph | null = null
let animRaf: number | null = null
let playTimer: ReturnType<typeof setInterval> | null = null

// Mode-specific controls
const constructionRegime = ref<'semantic' | 'mutual' | 'clr' | 'cosine85' | 'keyword'>('semantic')
const atlasView = ref<'keyword' | 'semantic' | 'overlap' | 'multiplex'>('semantic')
const centralityLayer = ref<'semantic' | 'keyword'>('semantic')
const centralityMetric = ref<'deg' | 'pr' | 'btw' | 'eig' | 'mpr'>('pr')

// Atlas interactive state
const maxHops = ref(1)
const selectedNode = ref<number | null>(null)
const hoveredNode = ref<number | null>(null)
const activeCluster = ref<number | null>(null)
const yearFilter = ref<number | null>(null)
const searchQuery = ref('')
const isPlaying = ref(false)

// Adjacency list for instant 1-6 hop BFS in atlas mode
const adjList = computed<number[][]>(() => {
  if (!data.value) return []
  const n = data.value.nodes.length
  const adj: number[][] = Array.from({ length: n }, () => [])
  const eKey =
    props.mode === 'construction'
      ? constructionRegime.value
      : props.mode === 'centrality'
        ? centralityLayer.value
        : atlasView.value === 'keyword'
          ? 'keyword'
          : atlasView.value === 'overlap'
            ? 'shared'
            : 'semantic'
  const edges = data.value.edges[eKey] || []
  for (let i = 0; i < edges.length; i++) {
    const [a, b] = edges[i]
    adj[a].push(b)
    adj[b].push(a)
  }
  return adj
})

const hopDistances = computed<Map<number, number> | null>(() => {
  if (props.mode !== 'atlas' || selectedNode.value === null) return null
  const start = selectedNode.value
  const adj = adjList.value
  const dist = new Map<number, number>([[start, 0]])
  const queue = [start]
  let head = 0
  while (head < queue.length) {
    const u = queue[head++]
    const d = dist.get(u)!
    if (d >= maxHops.value) continue
    for (const v of adj[u] || []) {
      if (!dist.has(v)) {
        dist.set(v, d + 1)
        queue.push(v)
      }
    }
  }
  return dist
})

const constructionStats = computed(() => {
  const map: Record<string, { label: string; m: string; k: string; iso: string; lcc: string; r: string; q: string }> = {
    semantic: { label: 'Symmetric k-NN (k = 10)', m: '19,692', k: '14.99', iso: '0', lcc: '100.0%', r: '+0.012', q: '0.755' },
    mutual: { label: 'Mutual k-NN (k = 10)', m: '6,588', k: '5.01', iso: '141', lcc: '92.2%', r: '+0.439', q: '0.880' },
    clr: { label: 'Dynamic CLR (z >= 2.5)', m: '32,908', k: '25.04', iso: '30', lcc: '98.3%', r: '+0.659', q: '0.793' },
    cosine85: { label: 'Static Cosine (>= 0.85)', m: '123,493', k: '93.98', iso: '51', lcc: '98.1%', r: '+0.455', q: '0.628' },
    keyword: { label: 'Cleaned Keyword (G_kw)', m: '62,371', k: '47.47', iso: '52', lcc: '98.0%', r: '+0.401', q: '0.575' },
  }
  return map[constructionRegime.value]
})

const legendClusters = computed(() => {
  if (!data.value || props.mode !== 'atlas') return []
  if (atlasView.value === 'keyword') {
    return (data.value.meta.tracks.keyword_10 || []).slice(0, 8).map((c: any, idx: number) => ({
      id: idx,
      label: c.short,
      size: c.size,
    }))
  }
  return (data.value.meta.tracks.semantic_15 || []).slice(0, 8).map((c: any, idx: number) => ({
    id: idx,
    label: c.short,
    size: c.size,
  }))
})

const inspectedPaper = computed(() => {
  const idx = hoveredNode.value ?? selectedNode.value
  if (idx === null || !data.value) return null
  return data.value.nodes[idx] || null
})

function activeCoordKeys(): [string, string] {
  if (props.mode === 'construction') {
    if (constructionRegime.value === 'clr') return ['xclr', 'yclr']
    if (constructionRegime.value === 'mutual') return ['xmut', 'ymut']
    if (constructionRegime.value === 'cosine85') return ['xcos', 'ycos']
    if (constructionRegime.value === 'keyword') return ['xk', 'yk']
    return ['xs', 'ys']
  }
  if (props.mode === 'centrality') {
    return centralityLayer.value === 'keyword' ? ['xk', 'yk'] : ['xs', 'ys']
  }
  return atlasView.value === 'keyword' ? ['xk', 'yk'] : ['xs', 'ys']
}

function heatColor(t: number): string {
  // Smooth ivory-slate-amber heat ramp legible on #FBF9F5
  const clamped = Math.max(0, Math.min(1, t))
  if (clamped < 0.35) return '#CBD5E1'
  if (clamped < 0.6) return '#64748B'
  if (clamped < 0.8) return '#D97706'
  return '#9A3412'
}

function pnormColor(p: number): string {
  if (p < 0.33) return '#94A3B8' // single-layer focused
  if (p < 0.66) return '#334E68' // mixed
  return '#B45309' // truly multiplex
}

function computeNodeStyle(n: any, idx: number): { color: string; size: number } {
  if (props.mode === 'construction') {
    const r = constructionRegime.value
    const dKey = r === 'clr' ? 'dclr' : r === 'mutual' ? 'dmut' : r === 'cosine85' ? 'dcos' : r === 'keyword' ? 'dk' : 'ds'
    const cKey = r === 'clr' ? 'cclr' : r === 'mutual' ? 'cmut' : r === 'keyword' ? 'ck' : 'cs'
    const deg = n[dKey] || 0
    if (deg === 0) return { color: '#DC2626', size: 2.5 }
    return {
      color: r === 'cosine85' ? '#334E68' : clusterColor(n[cKey]),
      size: 1.8 + Math.min(3.6, Math.sqrt(deg) * 0.28),
    }
  }

  if (props.mode === 'centrality') {
    const isSem = centralityLayer.value === 'semantic'
    const keyMap: Record<string, string> = {
      deg: isSem ? 'ds' : 'dk',
      pr: isSem ? 'prs' : 'prk',
      btw: isSem ? 'bts' : 'btk',
      eig: isSem ? 'egs' : 'egk',
      mpr: 'mpr1',
    }
    const maxMap: Record<string, number> = {
      ds: 82, dk: 320, prs: 18.1, prk: 16.4, bts: 233, btk: 132, egs: 260, egk: 220, mpr1: 12.4,
    }
    const k = keyMap[centralityMetric.value]
    const val = n[k] || 0
    const norm = Math.pow(Math.min(1, val / (maxMap[k] || 1)), 0.52)
    return {
      color: heatColor(norm),
      size: 1.4 + norm * 6.8,
    }
  }

  // Atlas mode
  const q = searchQuery.value.trim().toLowerCase()
  const matchSearch = !q || n.t.toLowerCase().includes(q) || (n.kw || []).some((w: string) => w.toLowerCase().includes(q))
  const matchYear = yearFilter.value === null || n.y <= yearFilter.value
  const cKey = atlasView.value === 'keyword' ? 'ck' : 'cs'
  const matchCluster = activeCluster.value === null || n[cKey] === activeCluster.value
  const hops = hopDistances.value
  const inHop = !hops || hops.has(idx)

  if (!matchSearch || !matchYear || !matchCluster || !inHop) {
    return { color: '#E5E7EB', size: 1.3 }
  }
  if (hops && idx === selectedNode.value) {
    return { color: '#B45309', size: 6.2 }
  }
  if (atlasView.value === 'multiplex') {
    return {
      color: pnormColor(n.pnorm),
      size: 1.6 + Math.min(5.2, Math.sqrt(n.mpr1 || 1) * 1.1),
    }
  }
  const dKey = atlasView.value === 'keyword' ? 'dk' : 'ds'
  return {
    color: clusterColor(n[cKey]),
    size: 1.8 + Math.min(3.8, Math.sqrt(n[dKey] || 1) * 0.28),
  }
}

function destroySigma() {
  if (animRaf !== null) {
    cancelAnimationFrame(animRaf)
    animRaf = null
  }
  if (playTimer) {
    clearInterval(playTimer)
    playTimer = null
    isPlaying.value = false
  }
  sigma?.kill()
  sigma = null
  graph = null
}

function buildGraph(animateMorph = false) {
  if (!isSlideActive.value || !data.value || !containerEl.value) return
  const nodes = data.value.nodes
  const [xKey, yKey] = activeCoordKeys()

  const eKey =
    props.mode === 'construction'
      ? constructionRegime.value
      : props.mode === 'centrality'
        ? centralityLayer.value
        : atlasView.value === 'keyword'
          ? 'keyword'
          : atlasView.value === 'overlap'
            ? 'shared'
            : 'semantic'

  if (!sigma || !graph) {
    graph = new Graph({ multi: false, allowSelfLoops: false })
    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i]
      const st = computeNodeStyle(n, i)
      graph.addNode(String(i), {
        x: n[xKey],
        y: 1 - n[yKey],
        size: st.size,
        color: st.color,
        label: n.t,
      })
    }
    const edges = data.value.edges[eKey] || []
    const edgeColor =
      atlasView.value === 'overlap' ? 'rgba(180,83,9,0.36)' : 'rgba(51,78,104,0.14)'
    for (let i = 0; i < edges.length; i++) {
      const [a, b] = edges[i]
      if (!graph.hasEdge(String(a), String(b))) {
        graph.addEdge(String(a), String(b), { color: edgeColor, size: atlasView.value === 'overlap' ? 0.75 : 0.45 })
      }
    }

    sigma = new Sigma(graph, containerEl.value, {
      renderLabels: false,
      allowInvalidContainer: true,
      labelFont: 'Inter, sans-serif',
      labelColor: { color: '#1F2933' },
    })

    sigma.on('enterNode', ({ node }) => {
      hoveredNode.value = Number(node)
    })
    sigma.on('leaveNode', () => {
      hoveredNode.value = null
    })
    sigma.on('clickNode', ({ node }) => {
      const idx = Number(node)
      selectedNode.value = selectedNode.value === idx ? null : idx
    })
    sigma.on('clickStage', () => {
      selectedNode.value = null
    })
    return
  }

  // Update edges and smoothly morph positions
  graph.clearEdges()
  const edges = data.value.edges[eKey] || []
  const hops = hopDistances.value
  const baseEdgeColor =
    props.mode === 'atlas' && atlasView.value === 'overlap'
      ? 'rgba(180,83,9,0.40)'
      : props.mode === 'construction' && constructionRegime.value === 'cosine85'
        ? 'rgba(51,78,104,0.08)'
        : 'rgba(51,78,104,0.14)'

  for (let i = 0; i < edges.length; i++) {
    const [a, b] = edges[i]
    if (!graph.hasEdge(String(a), String(b))) {
      const hi = hops && hops.has(a) && hops.has(b)
      graph.addEdge(String(a), String(b), {
        color: hops ? (hi ? 'rgba(180,83,9,0.55)' : 'rgba(203,213,225,0.06)') : baseEdgeColor,
        size: hi ? 0.95 : props.mode === 'atlas' && atlasView.value === 'overlap' ? 0.75 : 0.45,
      })
    }
  }

  const startPos: [number, number][] = []
  const endPos: [number, number][] = []
  for (let i = 0; i < nodes.length; i++) {
    const id = String(i)
    const attrs = graph.getNodeAttributes(id)
    startPos.push([attrs.x, attrs.y])
    endPos.push([nodes[i][xKey], 1 - nodes[i][yKey]])
    const st = computeNodeStyle(nodes[i], i)
    graph.setNodeAttribute(id, 'color', st.color)
    graph.setNodeAttribute(id, 'size', st.size)
  }

  if (animRaf !== null) cancelAnimationFrame(animRaf)
  if (!animateMorph) {
    for (let i = 0; i < nodes.length; i++) {
      graph.setNodeAttribute(String(i), 'x', endPos[i][0])
      graph.setNodeAttribute(String(i), 'y', endPos[i][1])
    }
    sigma.refresh()
    return
  }

  const tStart = performance.now()
  const duration = 520
  const step = (now: number) => {
    const u = Math.min(1, (now - tStart) / duration)
    const ease = 1 - Math.pow(1 - u, 3)
    if (graph && sigma) {
      for (let i = 0; i < nodes.length; i++) {
        const id = String(i)
        graph.setNodeAttribute(id, 'x', startPos[i][0] + (endPos[i][0] - startPos[i][0]) * ease)
        graph.setNodeAttribute(id, 'y', startPos[i][1] + (endPos[i][1] - startPos[i][1]) * ease)
      }
      sigma.refresh()
    }
    if (u < 1) animRaf = requestAnimationFrame(step)
  }
  animRaf = requestAnimationFrame(step)
}

function togglePlay() {
  if (isPlaying.value) {
    isPlaying.value = false
    if (playTimer) clearInterval(playTimer)
    return
  }
  isPlaying.value = true
  yearFilter.value = 2020
  playTimer = setInterval(() => {
    if (yearFilter.value === null || yearFilter.value >= 2026) {
      isPlaying.value = false
      if (playTimer) clearInterval(playTimer)
      return
    }
    yearFilter.value += 1
  }, 750)
}

function resetAtlas() {
  selectedNode.value = null
  activeCluster.value = null
  yearFilter.value = null
  searchQuery.value = ''
  if (playTimer) clearInterval(playTimer)
  isPlaying.value = false
  sigma?.getCamera().animatedReset({ duration: 300 })
}

watch([isSlideActive, data], async ([active]) => {
  if (!active) {
    destroySigma()
    return
  }
  if (data.value) {
    await nextTick()
    requestAnimationFrame(() => buildGraph(false))
  }
})
watch([constructionRegime, atlasView, centralityLayer], () => {
  activeCluster.value = null
  selectedNode.value = null
  buildGraph(true)
})
watch([centralityMetric, maxHops, selectedNode, activeCluster, yearFilter, searchQuery], () => {
  buildGraph(false)
})

onMounted(async () => {
  if (isSlideActive.value && data.value) {
    await nextTick()
    requestAnimationFrame(() => buildGraph(false))
  }
})

onBeforeUnmount(() => destroySigma())
</script>

<template>
  <div class="flex flex-col h-full gap-1.5">
    <!-- Toolbar: Construction Comparator -->
    <div v-if="mode === 'construction'" class="flex items-center justify-between flex-wrap gap-1.5">
      <div class="flex items-center gap-1 flex-wrap">
        <button class="pill-btn" :class="{ active: constructionRegime === 'semantic' }" @click="constructionRegime = 'semantic'">Sym k-NN (k=10)</button>
        <button class="pill-btn" :class="{ active: constructionRegime === 'mutual' }" @click="constructionRegime = 'mutual'">Mutual k-NN</button>
        <button class="pill-btn" :class="{ active: constructionRegime === 'clr' }" @click="constructionRegime = 'clr'">Dynamic CLR (z>=2.5)</button>
        <button class="pill-btn" :class="{ active: constructionRegime === 'cosine85' }" @click="constructionRegime = 'cosine85'">Static Cosine >=0.85</button>
        <button class="pill-btn" :class="{ active: constructionRegime === 'keyword' }" @click="constructionRegime = 'keyword'">Keyword (G_kw)</button>
      </div>
      <div class="flex items-center gap-2.5 text-[11px] text-[#1F2933] bg-[#F3EEE5] border border-[#E5DFD5] rounded-full px-3 py-0.5 tabular-nums">
        <span>M = <b>{{ constructionStats.m }}</b></span>
        <span>&lt;k&gt; = <b>{{ constructionStats.k }}</b></span>
        <span>Iso = <b :class="constructionStats.iso === '0' ? 'text-[#15803D]' : 'text-[#B91C1C]'">{{ constructionStats.iso }}</b></span>
        <span>LCC = <b>{{ constructionStats.lcc }}</b></span>
        <span>r_deg = <b>{{ constructionStats.r }}</b></span>
        <span>Q = <b>{{ constructionStats.q }}</b></span>
      </div>
    </div>

    <!-- Toolbar: Full Atlas & Overlap -->
    <div v-else-if="mode === 'atlas'" class="flex items-center gap-1.5 flex-wrap">
      <div class="flex items-center gap-1 bg-[#F3EEE5] border border-[#E5DFD5] rounded-full px-1.5 py-0.5">
        <button class="pill-btn" :class="{ active: atlasView === 'keyword' }" @click="atlasView = 'keyword'">Keyword</button>
        <button class="pill-btn" :class="{ active: atlasView === 'semantic' }" @click="atlasView = 'semantic'">Semantic</button>
        <button class="pill-btn" :class="{ active: atlasView === 'overlap' }" @click="atlasView = 'overlap'">Shared Edges (6,244)</button>
        <button class="pill-btn" :class="{ active: atlasView === 'multiplex' }" @click="atlasView = 'multiplex'">Multiplex P_norm</button>
      </div>
      <div class="flex items-center gap-1 bg-[#F3EEE5] border border-[#E5DFD5] rounded-full px-2 py-0.5 text-[10.5px]">
        <span class="font-bold text-[#6B7280] uppercase">Hops</span>
        <button v-for="h in [1, 2, 3, 4]" :key="h" class="pill-btn !px-2 !py-0" :class="{ active: maxHops === h }" @click="maxHops = h">{{ h }}</button>
      </div>
      <div class="flex items-center gap-1.5 bg-[#F3EEE5] border border-[#E5DFD5] rounded-full px-2 py-0.5 text-[10.5px]">
        <button class="pill-btn !py-0" :class="{ active: yearFilter === null }" @click="yearFilter = null">All</button>
        <input
          type="range"
          min="2020"
          max="2026"
          :value="yearFilter ?? 2026"
          class="w-16 accent-[#B45309] cursor-pointer"
          @input="yearFilter = Number(($event.target as HTMLInputElement).value)"
        />
        <span class="font-bold text-[#1F2933] w-8 tabular-nums">{{ yearFilter ?? 'All' }}</span>
        <button class="pill-btn !py-0" :class="{ active: isPlaying }" @click="togglePlay">{{ isPlaying ? 'Stop' : 'Play' }}</button>
      </div>
      <input
        v-model="searchQuery"
        type="text"
        placeholder="Search title or tag..."
        class="text-[11px] px-2.5 py-0.5 rounded-full border border-[#E5DFD5] bg-white text-[#1F2933] w-36 focus:outline-none focus:border-[#B45309]"
      />
      <button class="pill-btn ml-auto" @click="resetAtlas">Reset</button>
    </div>

    <!-- Toolbar: Centrality Switcher -->
    <div v-else class="flex items-center justify-between flex-wrap gap-1.5">
      <div class="flex items-center gap-1">
        <button class="pill-btn" :class="{ active: centralityLayer === 'semantic' }" @click="centralityLayer = 'semantic'">G_sem</button>
        <button class="pill-btn" :class="{ active: centralityLayer === 'keyword' }" @click="centralityLayer = 'keyword'">G_kw</button>
      </div>
      <div class="flex items-center gap-1 flex-wrap">
        <button class="pill-btn" :class="{ active: centralityMetric === 'deg' }" @click="centralityMetric = 'deg'">Degree</button>
        <button class="pill-btn" :class="{ active: centralityMetric === 'pr' }" @click="centralityMetric = 'pr'">PageRank</button>
        <button class="pill-btn" :class="{ active: centralityMetric === 'btw' }" @click="centralityMetric = 'btw'">Betweenness</button>
        <button class="pill-btn" :class="{ active: centralityMetric === 'eig' }" @click="centralityMetric = 'eig'">Eigenvector</button>
        <button class="pill-btn" :class="{ active: centralityMetric === 'mpr' }" @click="centralityMetric = 'mpr'">Multiplex PR</button>
      </div>
    </div>

    <!-- WebGL Stage -->
    <div class="stage-card flex-1 min-h-0 relative overflow-hidden">
      <div ref="containerEl" class="w-full h-full" />

      <!-- Compact Atlas Legend (left overlay) -->
      <div
        v-if="mode === 'atlas' && atlasView !== 'multiplex'"
        class="absolute left-2.5 top-2.5 bg-white/92 backdrop-blur-sm border border-[#E5DFD5] rounded-lg px-2 py-1.5 flex flex-col gap-0.5 max-w-[200px] shadow-sm"
      >
        <div
          v-for="item in legendClusters"
          :key="item.id"
          class="flex items-center gap-1.5 text-[10px] cursor-pointer px-1 py-0.5 rounded transition"
          :class="activeCluster === item.id ? 'bg-[#F3EEE5] font-bold' : 'hover:bg-[#FBF9F5]'"
          @click="activeCluster = activeCluster === item.id ? null : item.id"
        >
          <span class="w-2 h-2 rounded-full shrink-0" :style="{ background: clusterColor(item.id) }" />
          <span class="truncate text-[#1F2933]">{{ item.label }}</span>
        </div>
      </div>

      <div
        v-else-if="mode === 'atlas' && atlasView === 'multiplex'"
        class="absolute left-2.5 top-2.5 bg-white/92 border border-[#E5DFD5] rounded-lg px-2.5 py-1.5 text-[10px] text-[#1F2933] shadow-sm space-y-1"
      >
        <div class="font-bold">Kivela P_norm Roles</div>
        <div class="flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-full bg-[#B45309]" /> Truly multiplex (&gt;0.66): 68.2%</div>
        <div class="flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-full bg-[#334E68]" /> Mixed (0.33-0.66): 19.5%</div>
        <div class="flex items-center gap-1.5"><span class="w-2.5 h-2.5 rounded-full bg-[#94A3B8]" /> Single-layer (&lt;0.33): 12.3%</div>
      </div>

      <!-- Red isolate badge for construction mode -->
      <div
        v-if="mode === 'construction' && constructionStats.iso !== '0'"
        class="absolute left-2.5 top-2.5 bg-white/92 border border-[#E5DFD5] rounded-md px-2 py-1 text-[10px] text-[#1F2933] shadow-sm flex items-center gap-1.5"
      >
        <span class="w-2.5 h-2.5 rounded-full bg-[#DC2626]" />
        Red perimeter dots: {{ constructionStats.iso }} isolated papers
      </div>

      <!-- Hover / Click Paper Card -->
      <div
        v-if="inspectedPaper"
        class="absolute right-2.5 bottom-2.5 max-w-[330px] bg-white/96 border border-[#B45309] rounded-lg px-2.5 py-1.5 text-[10.5px] text-[#1F2933] shadow-md pointer-events-none"
      >
        <div class="font-bold leading-snug">{{ inspectedPaper.t }}</div>
        <div class="text-[#6B7280] text-[9.8px] mt-0.5 tabular-nums">
          {{ inspectedPaper.y }} | k_kw = {{ inspectedPaper.dk }} | k_sem = {{ inspectedPaper.ds }} | P_norm = {{ inspectedPaper.pnorm }}
        </div>
        <div v-if="hopDistances" class="text-[#B45309] text-[9.8px] font-semibold mt-0.5">
          {{ hopDistances.size - 1 }} papers reachable within {{ maxHops }} hop(s)
        </div>
      </div>
    </div>
  </div>
</template>
