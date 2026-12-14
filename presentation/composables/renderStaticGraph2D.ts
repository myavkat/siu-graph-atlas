export interface StaticGraphNode {
  x: number
  y: number
  size: number
  color: string
  zOrder?: number
}

export interface StaticGraphEdge {
  a: number
  b: number
  color: string
  size: number
}

/**
 * High-DPI 2D Canvas renderer used when Slidev is in print/export mode
 * (`isPrintMode === true`: PDF, PPTX, PNG export, or `?print`).
 *
 * Unlike WebGL (which clears buffers when `preserveDrawingBuffer` is false and
 * hits Chromium's 16-context cap when all slides mount simultaneously), 2D
 * Canvas is retained in the DOM backing store and exports crisply in Playwright
 * PDF and PPTX captures.
 */
export function renderStaticGraph2D(
  canvas: HTMLCanvasElement,
  nodes: StaticGraphNode[],
  edges: StaticGraphEdge[],
  opts?: { bg?: string; pad?: number; dpr?: number }
) {
  const rect = canvas.getBoundingClientRect()
  const cssW = Math.max(300, Math.round(canvas.clientWidth || rect.width || 800))
  const cssH = Math.max(200, Math.round(canvas.clientHeight || rect.height || 400))
  const dpr = opts?.dpr ?? 3

  canvas.width = cssW * dpr
  canvas.height = cssH * dpr

  const ctx = canvas.getContext('2d')
  if (!ctx) return

  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.fillStyle = opts?.bg ?? '#FBF9F5'
  ctx.fillRect(0, 0, cssW, cssH)

  if (!nodes.length) return

  let minX = Infinity
  let maxX = -Infinity
  let minY = Infinity
  let maxY = -Infinity
  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i]
    if (n.x < minX) minX = n.x
    if (n.x > maxX) maxX = n.x
    if (n.y < minY) minY = n.y
    if (n.y > maxY) maxY = n.y
  }

  const spanX = Math.max(1e-6, maxX - minX)
  const spanY = Math.max(1e-6, maxY - minY)
  const pad = opts?.pad ?? 28
  const availW = Math.max(40, cssW - pad * 2)
  const availH = Math.max(40, cssH - pad * 2)
  const scale = Math.min(availW / spanX, availH / spanY)
  const offX = (cssW - spanX * scale) / 2
  const offY = (cssH - spanY * scale) / 2

  const px = new Float32Array(nodes.length)
  const py = new Float32Array(nodes.length)
  for (let i = 0; i < nodes.length; i++) {
    px[i] = offX + (nodes[i].x - minX) * scale
    // Sigma flips y upwards; match Sigma's screen orientation (top = maxY)
    py[i] = offY + (maxY - nodes[i].y) * scale
  }

  // Draw edges
  ctx.lineCap = 'round'
  for (let i = 0; i < edges.length; i++) {
    const e = edges[i]
    if (e.a < 0 || e.b < 0 || e.a >= nodes.length || e.b >= nodes.length) continue
    ctx.strokeStyle = e.color
    ctx.lineWidth = Math.max(0.35, e.size * 0.75)
    ctx.beginPath()
    ctx.moveTo(px[e.a], py[e.a])
    ctx.lineTo(px[e.b], py[e.b])
    ctx.stroke()
  }

  // Sort nodes ascending by zOrder so top hubs draw strictly on top
  const order = Array.from({ length: nodes.length }, (_, i) => i)
  order.sort((i, j) => (nodes[i].zOrder ?? 1) - (nodes[j].zOrder ?? 1))

  for (let k = 0; k < order.length; k++) {
    const i = order[k]
    const n = nodes[i]
    ctx.fillStyle = n.color
    ctx.beginPath()
    ctx.arc(px[i], py[i], Math.max(1.2, n.size * 0.9), 0, Math.PI * 2)
    ctx.fill()
  }
}
