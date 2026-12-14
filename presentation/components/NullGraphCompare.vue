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
const layer = ref<'semantic' | 'keyword'>('semantic')
const nullKind = ref<'er' | 'cfg'>('er')
const hoveredPaper = ref<any | null>(null)

const leftStageEl = ref<HTMLDivElement | null>(null)
const leftEl = ref<HTMLDivElement | null>(null)
const rightStageEl = ref<HTMLDivElement | null>(null)
const rightEl = ref<HTMLDivElement | null>(null)
const leftStaticEl = ref<HTMLCanvasElement | null>(null)
const rightStaticEl = ref<HTMLCanvasElement | null>(null)
let leftSigma: Sigma | null = null
let rightSigma: Sigma | null = null

const { scale: leftScale, sync: syncLeft } = useCounterScale(leftStageEl, leftEl, (s) => {
  if (leftSigma) {
    leftSigma.setSetting('labelSize', Math.round(12 * s))
    leftSigma.resize()
    leftSigma.refresh({ skipIndexation: true })
  }
})
const { scale: rightScale, sync: syncRight } = useCounterScale(rightStageEl, rightEl, (s) => {
  if (rightSigma) {
    rightSigma.setSetting('labelSize', Math.round(12 * s))
    rightSigma.resize()
    rightSigma.refresh({ skipIndexation: true })
  }
})

const metricsStrip = computed(() => {
  const m = data.value?.meta
  if (!m) return null
  const nl = m.nulls[layer.value]
  const nBlock = nullKind.value === 'er' ? nl.er.metrics : nl.configuration.metrics
  return {
    obsC: nBlock.avg_local_clustering.observed.toFixed(3),
    nullC: nBlock.avg_local_clustering.mean.toFixed(3),
    obsQ: nBlock.louvain_q.observed.toFixed(3),
    nullQ: nBlock.louvain_q.mean.toFixed(3),
    obsL: nBlock.lcc_avg_path_length.observed.toFixed(2),
    nullL: nBlock.lcc_avg_path_length.mean.toFixed(2),
    sigma: nl.small_world.sigma.toFixed(1),
  }
})

function destroyRenderers() {
  leftSigma?.kill()
  rightSigma?.kill()
  leftSigma = null
  rightSigma = null
  hoveredPaper.value = null
}

function buildRenderer(container: HTMLDivElement, isNull: boolean, s: number): Sigma | null {
  if (!data.value) return null
  const g = new Graph({ multi: false, allowSelfLoops: false })
  const nodes = data.value.nodes
  const isSem = layer.value === 'semantic'
  const xKey = isNull ? (nullKind.value === 'er' ? 'xer' : 'xcfg') : (isSem ? 'xs' : 'xk')
  const yKey = isNull ? (nullKind.value === 'er' ? 'yer' : 'ycfg') : (isSem ? 'ys' : 'yk')
  const dKey = isSem ? 'ds' : 'dk'
  const cKey = isSem ? 'cs' : 'ck'

  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i]
    const deg = n[dKey] || 1
    g.addNode(String(i), {
      x: n[xKey],
      y: 1 - n[yKey],
      size: 2.0 + Math.min(3.6, Math.sqrt(deg) * 0.28),
      color: isNull ? '#64748B' : clusterColor(n[cKey]),
      label: isNull ? `Null node #${i + 1}` : (n.t.length > 36 ? `${n.t.slice(0, 33)}...` : n.t),
    })
  }

  const edgeKey = isNull
    ? (nullKind.value === 'er' ? (isSem ? 'er_sem' : 'er_kw') : (isSem ? 'cfg_sem' : 'cfg_kw'))
    : (isSem ? 'semantic' : 'keyword')
  const edges = data.value.edges[edgeKey] || []
  for (let i = 0; i < edges.length; i++) {
    const [a, b] = edges[i]
    if (!g.hasEdge(String(a), String(b))) {
      g.addEdge(String(a), String(b), {
        color: isNull ? 'rgba(71,85,105,0.20)' : 'rgba(30,41,59,0.22)',
        size: 0.6,
      })
    }
  }

  const scaleRef = isNull ? rightScale : leftScale
  const renderer = new Sigma(g, container, {
    renderLabels: false,
    allowInvalidContainer: true,
    defaultEdgeColor: 'rgba(71,85,105,0.20)',
    labelFont: 'Inter, Segoe UI, sans-serif',
    labelSize: Math.round(12 * s),
    labelWeight: '600',
    labelColor: { color: '#1F2933' },
    nodeReducer: (_node, attrs) => ({ ...attrs, size: attrs.size * scaleRef.value }),
    edgeReducer: (_edge, attrs) => ({ ...attrs, size: attrs.size * scaleRef.value }),
  })

  if (!isNull) {
    renderer.on('enterNode', ({ node }) => {
      hoveredPaper.value = data.value?.nodes[Number(node)] || null
      container.style.cursor = 'pointer'
    })
    renderer.on('leaveNode', () => {
      hoveredPaper.value = null
      container.style.cursor = 'default'
    })
  }

  return renderer
}

function renderStaticSide(canvas: HTMLCanvasElement, isNull: boolean) {
  if (!data.value) return
  const nodes = data.value.nodes
  const isSem = layer.value === 'semantic'
  const xKey = isNull ? (nullKind.value === 'er' ? 'xer' : 'xcfg') : (isSem ? 'xs' : 'xk')
  const yKey = isNull ? (nullKind.value === 'er' ? 'yer' : 'ycfg') : (isSem ? 'ys' : 'yk')
  const dKey = isSem ? 'ds' : 'dk'
  const cKey = isSem ? 'cs' : 'ck'

  const staticNodes = nodes.map((n: any) => ({
    x: n[xKey],
    y: 1 - n[yKey],
    size: 2.0 + Math.min(3.6, Math.sqrt(n[dKey] || 1) * 0.28),
    color: isNull ? '#64748B' : clusterColor(n[cKey]),
    zOrder: 1,
  }))
  const edgeKey = isNull
    ? (nullKind.value === 'er' ? (isSem ? 'er_sem' : 'er_kw') : (isSem ? 'cfg_sem' : 'cfg_kw'))
    : (isSem ? 'semantic' : 'keyword')
  const rawEdges = data.value.edges[edgeKey] || []
  const color = isNull ? 'rgba(71,85,105,0.20)' : 'rgba(30,41,59,0.22)'
  const staticEdges = rawEdges.map(([a, b]: [number, number]) => ({ a, b, color, size: 0.6 }))
  renderStaticGraph2D(canvas, staticNodes, staticEdges)
}

async function rebuild() {
  destroyRenderers()
  if (!data.value) return
  if (isPrintMode.value) {
    await nextTick()
    requestAnimationFrame(() => {
      if (leftStaticEl.value) renderStaticSide(leftStaticEl.value, false)
      if (rightStaticEl.value) renderStaticSide(rightStaticEl.value, true)
    })
    return
  }
  if (!isSlideActive.value) return
  await nextTick()
  requestAnimationFrame(() => {
    if (!isSlideActive.value || !leftEl.value || !rightEl.value) return
    const sl = syncLeft()
    const sr = syncRight()
    leftSigma = buildRenderer(leftEl.value, false, sl)
    rightSigma = buildRenderer(rightEl.value, true, sr)
  })
}

onMounted(() => {
  if (data.value && (isPrintMode.value || isSlideActive.value)) rebuild()
})

watch([isSlideActive, isPrintMode, data, layer, nullKind], ([active, printing]) => {
  if (printing || active) rebuild()
  else destroyRenderers()
})

onBeforeUnmount(() => destroyRenderers())
</script>

<template>
  <div class="flex flex-col h-full gap-2">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div class="flex items-center gap-1.5">
        <span class="text-[11px] font-bold uppercase text-[#6B7280] mr-1">Observed Layer</span>
        <button class="pill-btn" :class="{ active: layer === 'semantic' }" @click="layer = 'semantic'">Semantic (<i>G</i><sub>sem</sub>)</button>
        <button class="pill-btn" :class="{ active: layer === 'keyword' }" @click="layer = 'keyword'">Keyword (<i>G</i><sub>kw</sub>)</button>
      </div>
      <div class="flex items-center gap-1.5">
        <span class="text-[11px] font-bold uppercase text-[#6B7280] mr-1">Null Baseline</span>
        <button class="pill-btn" :class="{ active: nullKind === 'er' }" @click="nullKind = 'er'">ER Random G(N, M)</button>
        <button class="pill-btn" :class="{ active: nullKind === 'cfg' }" @click="nullKind = 'cfg'">Configuration (2M swaps)</button>
      </div>
    </div>

    <div class="grid grid-cols-2 gap-3 flex-1 min-h-0">
      <div class="flex flex-col min-h-0">
        <div ref="leftStageEl" class="stage-card flex-1 min-h-0 relative overflow-hidden">
          <canvas v-if="isPrintMode" ref="leftStaticEl" class="w-full h-full block" />
          <div v-else ref="leftEl" class="absolute top-0 left-0 w-full h-full" />
          <div v-if="metricsStrip" class="absolute top-2 left-2 bg-white/92 border border-[#E5DFD5] rounded px-2 py-1 text-[10.5px] text-[#1F2933] shadow-sm z-10">
            C = <b>{{ metricsStrip.obsC }}</b> | Q = <b>{{ metricsStrip.obsQ }}</b> | L = <b>{{ metricsStrip.obsL }}</b> | &sigma; = <b>{{ metricsStrip.sigma }}</b>
          </div>
          <div
            v-if="hoveredPaper"
            class="absolute left-2 right-2 bottom-2 bg-white/95 border border-[#B45309] rounded px-2 py-1 text-[10px] text-[#1F2933] shadow-sm pointer-events-none z-10 leading-snug"
          >
            <b>{{ hoveredPaper.t }}</b> ({{ hoveredPaper.y }})
          </div>
        </div>
        <div class="fig-cap">Observed SIU Layer</div>
      </div>

      <div class="flex flex-col min-h-0">
        <div ref="rightStageEl" class="stage-card flex-1 min-h-0 relative overflow-hidden">
          <canvas v-if="isPrintMode" ref="rightStaticEl" class="w-full h-full block" />
          <div v-else ref="rightEl" class="absolute top-0 left-0 w-full h-full" />
          <div v-if="metricsStrip" class="absolute top-2 left-2 bg-white/92 border border-[#E5DFD5] rounded px-2 py-1 text-[10.5px] text-[#1F2933] shadow-sm z-10">
            C = <b>{{ metricsStrip.nullC }}</b> | Q = <b>{{ metricsStrip.nullQ }}</b> | L = <b>{{ metricsStrip.nullL }}</b>
          </div>
        </div>
        <div class="fig-cap">{{ nullKind === 'er' ? 'ER Random Graph' : 'Configuration Null Graph' }}</div>
      </div>
    </div>
  </div>
</template>
