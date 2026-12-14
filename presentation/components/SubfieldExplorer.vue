<script setup lang="ts">
import { useIsSlideActive, useNav } from '@slidev/client'
import Graph from 'graphology'
import Sigma from 'sigma'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { renderStaticGraph2D } from '../composables/renderStaticGraph2D'
import { useCounterScale } from '../composables/useCounterScale'
import { clusterColor, useVizData } from '../composables/useVizData'

const isSlideActive = useIsSlideActive()
const { isPrintMode } = useNav()
const { data } = useVizData()
const selectedKey = ref('S1')
const hoveredNode = ref<any | null>(null)
const hoveredIdx = ref<number | null>(null)
const activeSubfield = ref<number | null>(null)

const stageEl = ref<HTMLDivElement | null>(null)
const containerEl = ref<HTMLDivElement | null>(null)
const staticCanvasEl = ref<HTMLCanvasElement | null>(null)
let sigma: Sigma | null = null

const { scale, sync: syncScale } = useCounterScale(stageEl, containerEl, (s) => {
  if (sigma) {
    sigma.setSetting('labelSize', Math.round(12 * s))
    sigma.resize()
    sigma.refresh({ skipIndexation: true })
  }
})

function shortLabel(text: string, max = 36): string {
  if (!text) return ''
  return text.length <= max ? text : `${text.slice(0, max - 3)}...`
}

function trackButtonLabel(t: any): string {
  if (t.key === 'NICHE') return `Tracks #9-15 (${t.size})`
  const cleanTitle = String(t.title || '').replace(/^S#\d+:\s*/, '')
  const shortTopic = cleanTitle.split(',').slice(0, 2).map((s: string) => s.trim()).join('/')
  return `${t.key}: ${shortTopic} (${t.size})`
}

const currentTrack = computed(() => {
  const list = data.value?.subfields || []
  return list.find((s: any) => s.key === selectedKey.value) || list[0] || null
})

function destroyGraph() {
  sigma?.kill()
  sigma = null
  hoveredNode.value = null
  hoveredIdx.value = null
}

async function buildGraph() {
  destroyGraph()
  const track = currentTrack.value
  if (!track) return
  if (isPrintMode.value) {
    await nextTick()
    requestAnimationFrame(() => {
      if (!staticCanvasEl.value) return
      const staticNodes = track.nodes.map((n: any) => ({
        x: n.x,
        y: 1 - n.y_pos,
        size: 3.2 + Math.min(4.2, Math.sqrt(n.d) * 0.48),
        color: clusterColor(n.sf),
        zOrder: 1,
      }))
      const staticEdges = track.edges.map(([a, b]: [number, number]) => ({
        a,
        b,
        color: 'rgba(30,41,59,0.28)',
        size: 0.8,
      }))
      renderStaticGraph2D(staticCanvasEl.value, staticNodes, staticEdges)
    })
    return
  }
  if (!isSlideActive.value) return
  await nextTick()
  requestAnimationFrame(() => {
    if (!isSlideActive.value || !containerEl.value) return
    const s = syncScale()
    const g = new Graph({ multi: false, allowSelfLoops: false })
    for (let i = 0; i < track.nodes.length; i++) {
      const n = track.nodes[i]
      g.addNode(String(i), {
        x: n.x,
        y: 1 - n.y_pos,
        size: 3.2 + Math.min(4.2, Math.sqrt(n.d) * 0.48),
        color: clusterColor(n.sf),
        label: shortLabel(n.t),
      })
    }
    for (let i = 0; i < track.edges.length; i++) {
      const [a, b] = track.edges[i]
      if (!g.hasEdge(String(a), String(b))) {
        g.addEdge(String(a), String(b), {
          color: 'rgba(30,41,59,0.28)',
          size: 0.8,
        })
      }
    }

    sigma = new Sigma(g, containerEl.value, {
      renderLabels: false,
      allowInvalidContainer: true,
      labelFont: 'Inter, Segoe UI, sans-serif',
      labelSize: Math.round(12 * s),
      labelWeight: '600',
      labelColor: { color: '#1F2933' },
      nodeReducer: (node, attrs) => {
        const idx = Number(node)
        const n = track.nodes[idx]
        const curScale = scale.value
        const dimmed = activeSubfield.value !== null && n && n.sf !== activeSubfield.value
        if (dimmed) return { ...attrs, color: '#E2E8F0', size: 2.0 * curScale, zIndex: 0 }
        if (idx === hoveredIdx.value) return { ...attrs, size: Math.max(attrs.size * 1.3, 6.0) * curScale, zIndex: 2, highlighted: true }
        return { ...attrs, size: attrs.size * curScale }
      },
      edgeReducer: (edge, attrs) => {
        const curScale = scale.value
        const a = Number(g.source(edge))
        const b = Number(g.target(edge))
        if (hoveredIdx.value !== null) {
          if (a === hoveredIdx.value || b === hoveredIdx.value) {
            return { ...attrs, color: 'rgba(180,83,9,0.72)', size: 1.3 * curScale, zIndex: 1 }
          }
          return { ...attrs, color: 'rgba(203,213,225,0.12)', size: 0.4 * curScale }
        }
        if (activeSubfield.value !== null) {
          const same = track.nodes[a]?.sf === activeSubfield.value && track.nodes[b]?.sf === activeSubfield.value
          return {
            ...attrs,
            color: same ? 'rgba(30,41,59,0.34)' : 'rgba(203,213,225,0.10)',
            size: (same ? 0.9 : 0.4) * curScale,
          }
        }
        return { ...attrs, size: attrs.size * curScale }
      },
    })

    sigma.on('enterNode', ({ node }) => {
      const idx = Number(node)
      hoveredIdx.value = idx
      hoveredNode.value = track.nodes[idx]
      if (containerEl.value) containerEl.value.style.cursor = 'pointer'
    })
    sigma.on('leaveNode', () => {
      hoveredIdx.value = null
      hoveredNode.value = null
      if (containerEl.value) containerEl.value.style.cursor = 'default'
    })
  })
}

watch(selectedKey, () => {
  activeSubfield.value = null
  buildGraph()
})
watch([isSlideActive, isPrintMode, data], ([active, printing]) => {
  if (printing || active) buildGraph()
  else destroyGraph()
})
watch([activeSubfield, hoveredIdx], () => {
  sigma?.refresh({ skipIndexation: true })
})
onMounted(() => {
  if (data.value && (isPrintMode.value || isSlideActive.value)) buildGraph()
})
onBeforeUnmount(() => destroyGraph())
</script>

<template>
  <div class="flex flex-col h-full gap-2">
    <div class="flex items-center gap-1.5 flex-wrap">
      <button
        v-for="t in data?.subfields || []"
        :key="t.key"
        class="pill-btn"
        :class="{ active: selectedKey === t.key }"
        @click="selectedKey = t.key"
      >
        {{ trackButtonLabel(t) }}
      </button>
      <span v-if="currentTrack" class="ml-auto text-[11px] text-[#6B7280] tabular-nums">
        Internal Q = <b class="text-[#1F2933]">{{ currentTrack.internal_q }}</b> |
        Norm. Fiedler = <b class="text-[#1F2933]">{{ currentTrack.norm_fiedler }}</b> |
        Subfields = <b class="text-[#1F2933]">{{ currentTrack.n_subfields }}</b>
      </span>
    </div>

    <div class="grid grid-cols-12 gap-3 flex-1 min-h-0">
      <div class="col-span-7 flex flex-col min-h-0">
        <div ref="stageEl" class="stage-card flex-1 min-h-0 relative overflow-hidden">
          <canvas v-if="isPrintMode" ref="staticCanvasEl" class="w-full h-full block" />
          <div v-else ref="containerEl" class="absolute top-0 left-0 w-full h-full" />
          <div
            v-if="hoveredNode"
            class="absolute left-2.5 bottom-2.5 right-2.5 bg-white/95 border border-[#B45309] rounded-md px-2.5 py-1.5 text-[10.5px] text-[#1F2933] shadow-sm pointer-events-none z-10"
          >
            <b>{{ hoveredNode.t }}</b> ({{ hoveredNode.y }}) | internal degree {{ hoveredNode.d }}
          </div>
        </div>
        <div class="fig-cap">{{ currentTrack ? currentTrack.title : 'Subfield WebGL Subgraph' }}</div>
      </div>

      <div class="col-span-5 flex flex-col min-h-0 overflow-y-auto pr-1 gap-1">
        <div v-if="currentTrack" class="text-[10.5px] font-bold text-[#B45309] uppercase tracking-wide px-1 pb-0.5 border-b border-[#E5DFD5]">
          Parent: {{ currentTrack.title }} ({{ currentTrack.size }} papers)
        </div>
        <div
          v-for="sf in currentTrack?.subfields || []"
          :key="sf.sub_id"
          class="soft-card !py-1 !px-2 cursor-pointer transition-all"
          :class="activeSubfield === sf.id ? 'ring-2 ring-[#B45309]' : 'hover:border-[#B45309]'"
          @click="activeSubfield = activeSubfield === sf.id ? null : sf.id"
        >
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-1.5 min-w-0">
              <span class="w-2.5 h-2.5 rounded-full shrink-0" :style="{ background: clusterColor(sf.id) }" />
              <span class="text-[10.5px] font-bold text-[#1F2933] truncate">{{ sf.sub_id }}: {{ sf.terms }}</span>
            </div>
            <span class="text-[10px] font-semibold text-[#6B7280] tabular-nums shrink-0">{{ sf.size }}</span>
          </div>
          <div class="text-[9.2px] text-[#6B7280] truncate">{{ sf.proto }}</div>
        </div>
      </div>
    </div>
  </div>
</template>
