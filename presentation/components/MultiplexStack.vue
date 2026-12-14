<script setup lang="ts">
import { computed, ref } from 'vue'
import { clusterColor, useVizData } from '../composables/useVizData'

const { data } = useVizData()
const selectedIdx = ref(0)
const omega = ref<'0.1' | '1.0' | '10.0'>('1.0')
const hoveredId = ref<string | null>(null)

const ego = computed(() => {
  const list = data.value?.multiplex_ego || []
  return list[selectedIdx.value] || null
})

const omegaStats = computed(() => {
  const mp = data.value?.meta?.centrality_and_roles?.multilayer?.multiplex_pagerank
  if (!mp) return null
  return mp[omega.value]
})

// Isometric projection helper: maps (x, y) in [-1, 1] onto an oblique parallelogram plane
function isoPoint(x: number, y: number, layerY: number): [number, number] {
  const cx = 290
  const rx = 180
  const ry = 56
  const px = cx + x * rx + y * 44
  const py = layerY + y * ry
  return [px, py]
}

const planeUpperY = 92
const planeLowerY = 236

const upperNodes = computed(() => {
  if (!ego.value) return []
  return ego.value.nodes
    .filter((n: any) => n.in_kw)
    .map((n: any) => {
      const [px, py] = isoPoint(n.x, n.y, planeUpperY)
      return { ...n, px, py }
    })
})

const lowerNodes = computed(() => {
  if (!ego.value) return []
  return ego.value.nodes
    .filter((n: any) => n.in_sem)
    .map((n: any) => {
      const [px, py] = isoPoint(n.x, n.y, planeLowerY)
      return { ...n, px, py }
    })
})

const interLayerLinks = computed(() => {
  if (!ego.value) return []
  return ego.value.nodes
    .filter((n: any) => n.in_kw && n.in_sem)
    .map((n: any) => {
      const [x1, y1] = isoPoint(n.x, n.y, planeUpperY)
      const [x2, y2] = isoPoint(n.x, n.y, planeLowerY)
      return { id: n.id, is_ego: n.is_ego, x1, y1, x2, y2 }
    })
})

const upperPosMap = computed(() => {
  const m = new Map<string, [number, number]>()
  for (const n of upperNodes.value) m.set(n.id, [n.px, n.py])
  return m
})

const lowerPosMap = computed(() => {
  const m = new Map<string, [number, number]>()
  for (const n of lowerNodes.value) m.set(n.id, [n.px, n.py])
  return m
})

const hoveredPaper = computed(() => {
  if (!hoveredId.value || !ego.value) return null
  return ego.value.nodes.find((n: any) => n.id === hoveredId.value) || null
})
</script>

<template>
  <div class="flex flex-col h-full gap-2">
    <div class="flex items-center justify-between gap-1">
      <div class="flex items-center gap-1">
        <button
          v-for="(item, idx) in data?.multiplex_ego || []"
          :key="item.id"
          class="pill-btn !px-2 !py-0.5 !text-[10px]"
          :class="{ active: selectedIdx === idx }"
          @click="selectedIdx = idx"
        >
          {{ item.label.split(' (')[0] }}
        </button>
      </div>
      <div class="flex items-center gap-1 bg-[#F3EEE5] border border-[#E5DFD5] rounded-full px-2 py-0.5 text-[10px] shrink-0">
        <span class="font-bold text-[#6B7280] uppercase mr-0.5"><span class="sym">&omega;</span></span>
        <button v-for="w in (['0.1', '1.0', '10.0'] as const)" :key="w" class="pill-btn !px-1.5 !py-0 !text-[10px]" :class="{ active: omega === w }" @click="omega = w">{{ w }}</button>
      </div>
    </div>

    <div class="grid grid-cols-12 gap-3 flex-1 min-h-0">
      <!-- 2.5D Isometric Stacked Planes -->
      <div class="col-span-7 flex flex-col min-h-0">
        <div class="stage-card flex-1 min-h-0 relative overflow-hidden flex items-center justify-center">
          <svg v-if="ego" viewBox="0 0 600 326" preserveAspectRatio="xMidYMid meet" class="w-full h-full">
            <!-- Upper Plane Parallelogram (Keyword Layer) -->
            <polygon
              points="100,28 545,28 492,156 47,156"
              fill="#F3EEE5"
              fill-opacity="0.72"
              stroke="#D6CFC2"
              stroke-width="1.3"
            />
            <text x="60" y="145" style="font-size: 11px; font-weight: 700; fill: #334E68; font-family: Inter, sans-serif;">Upper: Keyword Overlap (<tspan font-style="italic">G</tspan><tspan dy="3" style="font-size: 8px">kw</tspan><tspan dy="-3">)</tspan></text>

            <!-- Lower Plane Parallelogram (Semantic Layer) -->
            <polygon
              points="100,172 545,172 492,300 47,300"
              fill="#EEF2F6"
              fill-opacity="0.78"
              stroke="#CBD5E1"
              stroke-width="1.3"
            />
            <text x="60" y="289" style="font-size: 11px; font-weight: 700; fill: #B45309; font-family: Inter, sans-serif;">Lower: Semantic k-NN (<tspan font-style="italic">G</tspan><tspan dy="3" style="font-size: 8px">sem</tspan><tspan dy="-3">)</tspan></text>

            <!-- Vertical Inter-Layer Identity Links -->
            <line
              v-for="l in interLayerLinks"
              :key="`inter-${l.id}`"
              :x1="l.x1"
              :y1="l.y1"
              :x2="l.x2"
              :y2="l.y2"
              :stroke="l.is_ego ? '#B45309' : '#6B7280'"
              :stroke-width="l.is_ego ? 2.4 : 1.25"
              stroke-dasharray="4 3"
              :opacity="l.is_ego ? 0.95 : 0.65"
            />

            <!-- Lower Intra-Layer Edges -->
            <line
              v-for="(e, idx) in ego.sem_edges"
              :key="`se-${idx}`"
              :x1="lowerPosMap.get(e.source)?.[0]"
              :y1="lowerPosMap.get(e.source)?.[1]"
              :x2="lowerPosMap.get(e.target)?.[0]"
              :y2="lowerPosMap.get(e.target)?.[1]"
              stroke="#B45309"
              stroke-width="1.15"
              opacity="0.45"
            />

            <!-- Upper Intra-Layer Edges -->
            <line
              v-for="(e, idx) in ego.kw_edges"
              :key="`ke-${idx}`"
              :x1="upperPosMap.get(e.source)?.[0]"
              :y1="upperPosMap.get(e.source)?.[1]"
              :x2="upperPosMap.get(e.target)?.[0]"
              :y2="upperPosMap.get(e.target)?.[1]"
              stroke="#334E68"
              stroke-width="1.1"
              opacity="0.42"
            />

            <!-- Lower Layer Nodes -->
            <circle
              v-for="n in lowerNodes"
              :key="`ln-${n.id}`"
              :cx="n.px"
              :cy="n.py"
              :r="n.is_ego ? 8 : (n.in_kw ? 5.2 : 4.1)"
              :fill="n.is_ego ? '#B45309' : clusterColor(n.cs)"
              stroke="#FFFFFF"
              stroke-width="1.4"
              class="cursor-pointer"
              @mouseenter="hoveredId = n.id"
              @mouseleave="hoveredId = null"
            />

            <!-- Upper Layer Nodes -->
            <circle
              v-for="n in upperNodes"
              :key="`un-${n.id}`"
              :cx="n.px"
              :cy="n.py"
              :r="n.is_ego ? 8 : (n.in_sem ? 5.2 : 4.1)"
              :fill="n.is_ego ? '#B45309' : clusterColor(n.ck)"
              stroke="#FFFFFF"
              stroke-width="1.4"
              class="cursor-pointer"
              @mouseenter="hoveredId = n.id"
              @mouseleave="hoveredId = null"
            />

            <!-- Compact Ego Labels -->
            <text x="303" y="88" style="font-size: 10px; font-weight: 700; fill: #1F2933; font-family: Inter, sans-serif;">Focal (<tspan font-style="italic">G</tspan><tspan dy="3" style="font-size: 7.5px">kw</tspan><tspan dy="-3">)</tspan></text>
            <text x="303" y="232" style="font-size: 10px; font-weight: 700; fill: #1F2933; font-family: Inter, sans-serif;">Focal (<tspan font-style="italic">G</tspan><tspan dy="3" style="font-size: 7.5px">sem</tspan><tspan dy="-3">)</tspan></text>
          </svg>

          <div
            v-if="hoveredPaper"
            class="absolute left-2 top-2 bg-white/95 border border-[#B45309] rounded px-2 py-0.5 text-[9.5px] text-[#1F2933] shadow-sm pointer-events-none"
          >
            <b>{{ hoveredPaper.title }}</b> ({{ hoveredPaper.year }}) | <i>k</i><sub>kw</sub>={{ hoveredPaper.dk }}, <i>k</i><sub>sem</sub>={{ hoveredPaper.ds }}, <i>P</i><sub>norm</sub>={{ hoveredPaper.pnorm }}
          </div>
        </div>
        <div class="fig-cap">Stacked Multiplex Ego</div>
      </div>

      <!-- Right Metrics & Omega Coupling Card -->
      <div v-if="ego" class="col-span-5 flex flex-col gap-1.5 min-h-0">
        <div class="soft-card !py-2 !px-2.5 flex flex-col gap-1">
          <div class="text-[9.5px] font-bold uppercase tracking-wider text-[#B45309]">Selected Anchor Paper</div>
          <div class="text-[11px] font-bold text-[#1F2933] leading-tight line-clamp-2">{{ ego.full_title }}</div>
          <div class="text-[9.8px] text-[#6B7280]">{{ ego.caption }} ({{ ego.year }})</div>
          <div class="grid grid-cols-2 gap-1 pt-0.5 text-[10px] tabular-nums">
            <div class="bg-white rounded px-1.5 py-0.5 border border-[#E5DFD5]">
              <div class="text-[8.8px] text-[#6B7280]"><i>k</i><sub>kw</sub> / <i>k</i><sub>sem</sub></div>
              <div class="font-bold text-[#1F2933]">{{ ego.dk }} / {{ ego.ds }}</div>
            </div>
            <div class="bg-white rounded px-1.5 py-0.5 border border-[#E5DFD5]">
              <div class="text-[8.8px] text-[#6B7280]">Kivela <i>P</i><sub>norm</sub></div>
              <div class="font-bold text-[#B45309]">{{ ego.pnorm }}</div>
            </div>
            <div class="bg-white rounded px-1.5 py-0.5 border border-[#E5DFD5]">
              <div class="text-[8.8px] text-[#6B7280]">Shared top-10 nbrs</div>
              <div class="font-bold text-[#1F2933]">{{ ego.shared_neighbors }} of 10</div>
            </div>
            <div class="bg-white rounded px-1.5 py-0.5 border border-[#E5DFD5]">
              <div class="text-[8.8px] text-[#6B7280]">MPR (&omega; = {{ omega }})</div>
              <div class="font-bold text-[#334E68]">{{ ego.mpr[omega] }}e-4</div>
            </div>
          </div>
        </div>

        <div v-if="omegaStats" class="soft-card !py-1.5 !px-2.5 flex-1 flex flex-col justify-between min-h-0 overflow-hidden">
          <div class="text-[9.5px] font-bold uppercase tracking-wider text-[#6B7280]">Global Coupling (<span class="sym">&omega;</span> = {{ omega }})</div>
          <div class="text-[9.8px] text-[#1F2933] leading-tight">
            Single-layer PageRank &rho; = +0.248; supra-adjacency resolves the gap:
          </div>
          <div class="space-y-1 text-[10px] tabular-nums">
            <div>
              <div class="flex justify-between"><span>vs. Keyword PageRank</span><b>&rho; = {{ omegaStats.spearman_vs_kw_pr.toFixed(3) }}</b></div>
              <div class="h-1.5 bg-white rounded overflow-hidden border border-[#E5DFD5]">
                <div class="h-full bg-[#334E68] transition-all duration-300" :style="{ width: `${omegaStats.spearman_vs_kw_pr * 100}%` }" />
              </div>
            </div>
            <div>
              <div class="flex justify-between"><span>vs. Semantic PageRank</span><b>&rho; = {{ omegaStats.spearman_vs_sem_pr.toFixed(3) }}</b></div>
              <div class="h-1.5 bg-white rounded overflow-hidden border border-[#E5DFD5]">
                <div class="h-full bg-[#B45309] transition-all duration-300" :style="{ width: `${omegaStats.spearman_vs_sem_pr * 100}%` }" />
              </div>
            </div>
          </div>
          <div class="text-[9px] text-[#6B7280]">Dashed vertical links connect identical papers across planes.</div>
        </div>
      </div>
    </div>
  </div>
</template>
