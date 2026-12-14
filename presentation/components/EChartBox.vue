<script setup lang="ts">
import * as echarts from 'echarts'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { hasSymbols, richStyles, symHtml, symHtmlInHtml, symRich } from '../composables/symbols'

const props = defineProps<{
  option: echarts.EChartsCoreOption | null
  height?: string
}>()

// Typeset G_kw, rho, Q_ER, ... as symbols in legends, axes, labels and tooltips.
const asList = (x: any) => (Array.isArray(x) ? x : x ? [x] : [])
const fsOf = (style: any, fallback = 12) => (style && typeof style.fontSize === 'number' ? style.fontSize : fallback)

function richText(target: any, key: string, styleKey = 'textStyle', fallback = 12) {
  if (!target || !hasSymbols(target[key])) return
  target[key] = symRich(target[key])
  target[styleKey] = { ...(target[styleKey] || {}) }
  target[styleKey].rich = { ...richStyles(fsOf(target[styleKey], fallback)), ...(target[styleKey].rich || {}) }
}

function richFormatter(label: any, fallback = 12) {
  if (!label) return
  const f = label.formatter
  if (typeof f === 'function') {
    label.formatter = (...a: any[]) => {
      const out = f(...a)
      return typeof out === 'string' && hasSymbols(out) ? symRich(out) : out
    }
  } else if (typeof f === 'string' && !f.includes('{') && hasSymbols(f)) {
    label.formatter = symRich(f)
  } else return
  label.rich = { ...richStyles(fsOf(label, fallback)), ...(label.rich || {}) }
}

function defaultTooltip(trigger: string) {
  const val = (v: any) => (Array.isArray(v) ? v.join(', ') : typeof v === 'number' ? v.toLocaleString('en-US') : v ?? '-')
  return (params: any) => {
    const ps = Array.isArray(params) ? params : [params]
    if (trigger === 'axis') {
      const head = symHtml(String(ps[0]?.axisValueLabel ?? ps[0]?.name ?? ''))
      const rows = ps.map(
        (p: any) => `<div style="display:flex;justify-content:space-between;gap:14px">${p.marker}<span style="flex:1">${symHtml(String(p.seriesName ?? ''))}</span><b>${val(p.value)}</b></div>`
      )
      return `${head}${rows.join('')}`
    }
    const p = ps[0]
    return `${symHtml(String(p.seriesName ?? ''))}<br/>${p.marker}${symHtml(String(p.name ?? ''))} <b>${val(p.value)}</b>`
  }
}

function typesetSymbols(src: Record<string, any>): Record<string, any> {
  const o: Record<string, any> = { ...src }
  const series = asList(o.series).map((s: any) => ({ ...s }))
  const needed =
    series.some((s: any) => hasSymbols(s.name)) ||
    ['xAxis', 'yAxis'].some((k) => asList(o[k]).some((ax: any) => hasSymbols(ax?.name) || (ax?.data || []).some(hasSymbols)))

  if (o.legend) {
    o.legend = asList(o.legend).map((lg: any) => {
      const l = { ...lg, textStyle: { ...(lg.textStyle || {}) } }
      const f = l.formatter
      l.formatter = (name: string) => {
        const out = typeof f === 'function' ? f(name) : name
        return hasSymbols(out) ? symRich(out) : out
      }
      l.textStyle.rich = { ...richStyles(fsOf(l.textStyle)), ...(l.textStyle.rich || {}) }
      return l
    })
  }

  for (const k of ['xAxis', 'yAxis']) {
    if (!o[k]) continue
    const axes = asList(o[k]).map((a: any) => {
      const ax = { ...a, axisLabel: { ...(a.axisLabel || {}) } }
      richText(ax, 'name', 'nameTextStyle')
      if (ax.type === 'category' || typeof ax.axisLabel.formatter === 'function') {
        const f = ax.axisLabel.formatter
        if (typeof f !== 'string') {
          ax.axisLabel.formatter = (v: any, i: number) => {
            const out = typeof f === 'function' ? f(v, i) : String(v)
            return hasSymbols(out) ? symRich(out) : out
          }
          ax.axisLabel.rich = { ...richStyles(fsOf(ax.axisLabel)), ...(ax.axisLabel.rich || {}) }
        }
      }
      return ax
    })
    o[k] = Array.isArray(o[k]) ? axes : axes[0]
  }

  for (const s of series) {
    if (s.label) {
      s.label = { ...s.label }
      richFormatter(s.label)
    }
    for (const mk of ['markLine', 'markPoint', 'markArea']) {
      if (!s[mk]?.data) continue
      s[mk] = {
        ...s[mk],
        data: s[mk].data.map((d: any) => {
          if (Array.isArray(d) || !d?.label) return d
          const nd = { ...d, label: { ...d.label } }
          richFormatter(nd.label)
          return nd
        }),
      }
    }
  }
  if (o.series) o.series = Array.isArray(o.series) ? series : series[0]

  if (o.title) {
    o.title = asList(o.title).map((t: any) => {
      const nt = { ...t }
      richText(nt, 'text')
      return nt
    })
  }

  if (o.tooltip && typeof o.tooltip === 'object' && !Array.isArray(o.tooltip)) {
    const tt = { ...o.tooltip }
    const f = tt.formatter
    if (typeof f === 'function') {
      tt.formatter = (...a: any[]) => {
        const out = f(...a)
        return typeof out === 'string' ? symHtmlInHtml(out) : out
      }
    } else if (f === undefined && needed) {
      tt.formatter = defaultTooltip(tt.trigger || 'item')
    }
    o.tooltip = tt
  }
  return o
}

const el = ref<HTMLDivElement | null>(null)
let chart: echarts.ECharts | null = null
let ro: ResizeObserver | null = null

function render() {
  if (!el.value || !props.option) return
  if (!chart) {
    chart = echarts.init(el.value, undefined, { renderer: 'svg' })
  }
  const raw = typesetSymbols(props.option as Record<string, any>)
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
