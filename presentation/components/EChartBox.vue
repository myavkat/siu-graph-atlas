<script setup lang="ts">
import * as echarts from 'echarts'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{
  option: echarts.EChartsCoreOption | null
  height?: string
}>()

const el = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null
let ro: ResizeObserver | null = null

function render() {
  if (!el.value || !props.option) return
  if (!chart) {
    chart = echarts.init(el.value, undefined, { renderer: 'svg' })
  }
  const raw = props.option as Record<string, any>
  const merged =
    raw.tooltip && typeof raw.tooltip === 'object' && !Array.isArray(raw.tooltip)
      ? {
          ...raw,
          tooltip: {
            confine: true,
            padding: [6, 8],
            textStyle: { fontSize: 10.5, color: '#1F2933', ...(raw.tooltip.textStyle || {}) },
            extraCssText:
              'max-width: 240px; white-space: normal; word-break: break-word; line-height: 1.35;',
            ...raw.tooltip,
          },
        }
      : raw
  chart.setOption(merged, { notMerge: true })
  chart.resize()
}

onMounted(() => {
  render()
  if (el.value && typeof ResizeObserver !== 'undefined') {
    ro = new ResizeObserver(() => {
      if (chart && el.value && el.value.clientWidth > 0 && el.value.clientHeight > 0) {
        chart.resize()
      }
    })
    ro.observe(el.value)
  }
})

watch(
  () => props.option,
  () => {
    render()
  },
  { deep: true }
)

onBeforeUnmount(() => {
  ro?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<template>
  <div ref="el" class="w-full" :style="{ height: height || '100%' }" />
</template>
