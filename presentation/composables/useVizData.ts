import { ref } from 'vue'

export interface VizData {
  meta: any
  nodes: any[]
  edges: Record<string, [number, number][]>
  bipartite_demo: any
  multiplex_ego: any[]
  subfields: any[]
}

const cached = ref<VizData | null>(null)
let pending: Promise<VizData> | null = null

export function useVizData() {
  const loading = ref(!cached.value)
  const error = ref<string | null>(null)

  if (!cached.value) {
    if (!pending) {
      pending = fetch('./viz_data.json')
        .then((res) => {
          if (!res.ok) throw new Error(`HTTP ${res.status}`)
          return res.json()
        })
        .then((json: VizData) => {
          cached.value = json
          return json
        })
    }
    pending
      .then(() => {
        loading.value = false
      })
      .catch((err) => {
        error.value = String(err)
        loading.value = false
      })
  }

  return { data: cached, loading, error }
}

// Curated light-journal color palette (high legibility on #FFFFFF and #FBF9F5 ivory)
export const JOURNAL_PALETTE = [
  '#B45309', // accent amber
  '#334E68', // deep slate
  '#0F766E', // deep teal
  '#9A3412', // burnt sienna
  '#1D4ED8', // journal cobalt
  '#6D28D9', // deep violet
  '#15803D', // forest green
  '#BE185D', // crimson rose
  '#0369A1', // ocean blue
  '#A16207', // ochre gold
  '#4338CA', // indigo
  '#047857', // emerald
  '#B91C1C', // brick red
  '#7C2D12', // umber
  '#475569', // cool grey-slate
  '#9CA3AF', // muted neutral (isolates / minor)
]

export function clusterColor(cid: number): string {
  if (cid < 0 || cid >= JOURNAL_PALETTE.length - 1) return JOURNAL_PALETTE[JOURNAL_PALETTE.length - 1]
  return JOURNAL_PALETTE[cid]
}
