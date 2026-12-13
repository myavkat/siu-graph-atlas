<script setup lang="ts">
import { useIsSlideActive } from '@slidev/client'
import Graph from 'graphology'
import Sigma from 'sigma'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { clusterColor, useVizData } from '../composables/useVizData'

const isSlideActive = useIsSlideActive()
const { data } = useVizData()
const selectedKey = ref('S1')
const hoveredNode = ref<any | null>(null)
const activeSubfield = ref<number | null>(null)

const containerEl = ref<HTMLDivElement | null>(null)
let sigma: Sigma | null = null

const currentTrack = computed(() => {
  const list = data.value?.subfields || []
  return list.find((s: any) => s.key === selectedKey.value) || list[0] || null
})

function destroyGraph() {
  sigma?.kill()
  sigma = null
  hoveredNode.value = null
}

async function buildGraph() {
  destroyGraph()
  const track = currentTrack.value
  if (!isSlideActive.value || !track) return
  await nextTick()
  requestAnimationFrame(() => {
    if (!isSlideActive.value || !containerEl.value) return
    const g = new Graph({ multi: false, allowSelfLoops: false })
    for (let i = 0; i < track.nodes.length; i++) {
      const n = track.nodes[i]
      const dimmed = activeSubfield.value !== null && n.sf !== activeSubfield.value
      g.addNode(String(i), {
        x: n.x,
        y: 1 - n.y_pos,
        size: dimmed ? 2.0 : 3.0 + Math.min(4.0, Math.sqrt(n.d) * 0.45),
        color: dimmed ? '#E2E8F0' : clusterColor(n.sf),
        label: n.t,
      })
    }
    for (let i = 0; i < track.edges.length; i++) {
      const [a, b] = track.edges[i]
      if (!g.hasEdge(String(a), String(b))) {
        const sameSf = track.nodes[a].sf === track.nodes[b].sf
        const active = activeSubfield.value === null || (track.nodes[a].sf === activeSubfield.value && sameSf)
        g.addEdge(String(a), String(b), {
          color: active ? 'rgba(51,78,104,0.22)' : 'rgba(203,213,225,0.08)',
          size: active ? 0.65 : 0.35,
        })
      }
    }

    sigma = new Sigma(g, containerEl.value, {
      renderLabels: false,
      allowInvalidContainer: true,
      labelFont: 'Inter, sans-serif',
      labelColor: { color: '#1F2933' },
    })

    sigma.on('enterNode', ({ node }) => {
      hoveredNode.value = track.nodes[Number(node)]
    })
    sigma.on('leaveNode', () => {
      hoveredNode.value = null
    })
  })
}

watch(selectedKey, () => {
  activeSubfield.value = null
  buildGraph()
})
watch([isSlideActive, data, activeSubfield], ([active]) => {
  if (active) buildGraph()
  else destroyGraph()
})
onMounted(() => {
  if (isSlideActive.value && data.value) buildGraph()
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
        {{ t.key === 'NICHE' ? 'Tracks #9-15 (792)' : `${t.key} (${t.size})` }}
      </button>
      <span v-if="currentTrack" class="ml-auto text-[11px] text-[#6B7280] tabular-nums">
        Internal Q = <b class="text-[#1F2933]">{{ currentTrack.internal_q }}</b> |
        Norm. Fiedler = <b class="text-[#1F2933]">{{ currentTrack.norm_fiedler }}</b> |
        Subfields = <b class="text-[#1F2933]">{{ currentTrack.n_subfields }}</b>
      </span>
    </div>

    <div class="grid grid-cols-12 gap-3 flex-1 min-h-0">
      <div class="col-span-7 flex flex-col min-h-0">
        <div class="stage-card flex-1 min-h-0 relative overflow-hidden">
          <div ref="containerEl" class="w-full h-full" />
          <div
            v-if="hoveredNode"
            class="absolute left-2.5 bottom-2.5 right-2.5 bg-white/95 border border-[#B45309] rounded-md px-2.5 py-1.5 text-[10.5px] text-[#1F2933] shadow-sm pointer-events-none"
          >
            <b>{{ hoveredNode.t }}</b> ({{ hoveredNode.y }}) | internal degree {{ hoveredNode.d }}
          </div>
        </div>
        <div class="fig-cap">Subfield WebGL Subgraph</div>
      </div>

      <div class="col-span-5 flex flex-col min-h-0 overflow-y-auto pr-1 gap-1">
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
