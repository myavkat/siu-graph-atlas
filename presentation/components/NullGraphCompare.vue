<script setup lang="ts">
import { useIsSlideActive } from '@slidev/client'
import Graph from 'graphology'
import Sigma from 'sigma'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { clusterColor, useVizData } from '../composables/useVizData'

const isSlideActive = useIsSlideActive()
const { data } = useVizData()
const layer = ref<'semantic' | 'keyword'>('semantic')
const nullKind = ref<'er' | 'cfg'>('er')

const leftEl = ref<HTMLDivElement | null>(null)
const rightEl = ref<HTMLDivElement | null>(null)
let leftSigma: Sigma | null = null
let rightSigma: Sigma | null = null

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
}

function buildRenderer(container: HTMLDivElement, isNull: boolean): Sigma | null {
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
      size: 1.7 + Math.min(3.4, Math.sqrt(deg) * 0.25),
      color: isNull ? '#64748B' : clusterColor(n[cKey]),
      label: n.t,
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
        color: isNull ? 'rgba(100,116,139,0.14)' : 'rgba(51,78,104,0.14)',
        size: 0.45,
      })
    }
  }

  return new Sigma(g, container, {
    renderLabels: false,
    allowInvalidContainer: true,
    defaultEdgeColor: 'rgba(100,116,139,0.14)',
    labelFont: 'Inter, sans-serif',
    labelColor: { color: '#1F2933' },
  })
}

async function rebuild() {
  destroyRenderers()
  if (!isSlideActive.value || !data.value) return
  await nextTick()
  requestAnimationFrame(() => {
    if (!isSlideActive.value || !leftEl.value || !rightEl.value) return
    leftSigma = buildRenderer(leftEl.value, false)
    rightSigma = buildRenderer(rightEl.value, true)
  })
}

onMounted(() => {
  if (isSlideActive.value && data.value) rebuild()
})

watch([isSlideActive, data, layer, nullKind], ([active]) => {
  if (active) rebuild()
  else destroyRenderers()
})

onBeforeUnmount(() => destroyRenderers())
</script>

<template>
  <div class="flex flex-col h-full gap-2">
    <div class="flex items-center justify-between flex-wrap gap-2">
      <div class="flex items-center gap-1.5">
        <span class="text-[11px] font-bold uppercase text-[#6B7280] mr-1">Observed Layer</span>
        <button class="pill-btn" :class="{ active: layer === 'semantic' }" @click="layer = 'semantic'">Semantic (G_sem)</button>
        <button class="pill-btn" :class="{ active: layer === 'keyword' }" @click="layer = 'keyword'">Keyword (G_kw)</button>
      </div>
      <div class="flex items-center gap-1.5">
        <span class="text-[11px] font-bold uppercase text-[#6B7280] mr-1">Null Baseline</span>
        <button class="pill-btn" :class="{ active: nullKind === 'er' }" @click="nullKind = 'er'">ER Random G(N, M)</button>
        <button class="pill-btn" :class="{ active: nullKind === 'cfg' }" @click="nullKind = 'cfg'">Configuration (2M swaps)</button>
      </div>
    </div>

    <div class="grid grid-cols-2 gap-3 flex-1 min-h-0">
      <div class="flex flex-col min-h-0">
        <div class="stage-card flex-1 min-h-0 relative overflow-hidden">
          <div ref="leftEl" class="w-full h-full" />
          <div v-if="metricsStrip" class="absolute top-2 left-2 bg-white/90 border border-[#E5DFD5] rounded px-2 py-1 text-[10.5px] text-[#1F2933] shadow-sm">
            C = <b>{{ metricsStrip.obsC }}</b> | Q = <b>{{ metricsStrip.obsQ }}</b> | L = <b>{{ metricsStrip.obsL }}</b> | sigma = <b>{{ metricsStrip.sigma }}</b>
          </div>
        </div>
        <div class="fig-cap">Observed SIU Layer</div>
      </div>

      <div class="flex flex-col min-h-0">
        <div class="stage-card flex-1 min-h-0 relative overflow-hidden">
          <div ref="rightEl" class="w-full h-full" />
          <div v-if="metricsStrip" class="absolute top-2 left-2 bg-white/90 border border-[#E5DFD5] rounded px-2 py-1 text-[10.5px] text-[#1F2933] shadow-sm">
            C = <b>{{ metricsStrip.nullC }}</b> | Q = <b>{{ metricsStrip.nullQ }}</b> | L = <b>{{ metricsStrip.nullL }}</b>
          </div>
        </div>
        <div class="fig-cap">{{ nullKind === 'er' ? 'ER Random Graph' : 'Configuration Null Graph' }}</div>
      </div>
    </div>
  </div>
</template>
