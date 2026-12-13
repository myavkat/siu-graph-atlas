import { onBeforeUnmount, onMounted, ref, type Ref } from 'vue'

/**
 * Counter-scales an inner WebGL/Canvas container inside Slidev's CSS-transformed
 * slide canvas (`transform: scale(S)`).
 *
 * By sizing `innerEl` to `outerEl * S` and applying `transform: scale(1 / S)`
 * from `0 0`, the net CSS transform on `innerEl` becomes `1.0`. This gives:
 *   1. Native physical-pixel WebGL resolution (no upscaling pixelation).
 *   2. Exact 1:1 mouse/wheel coordinates in Sigma.js (no hover/zoom drift).
 */
export function useCounterScale(
  outerEl: Ref<HTMLDivElement | null>,
  innerEl: Ref<HTMLDivElement | null>,
  onResize?: (scale: number) => void
) {
  const scale = ref(1)
  let ro: ResizeObserver | null = null

  function sync(): number {
    const outer = outerEl.value
    const inner = innerEl.value
    if (!outer || !inner) return scale.value
    const ow = outer.offsetWidth
    const oh = outer.offsetHeight
    if (ow <= 0 || oh <= 0) return scale.value

    const rect = outer.getBoundingClientRect()
    const raw = rect.width > 0 ? rect.width / ow : 1
    const s = Math.max(0.5, Math.min(4, raw))
    scale.value = s

    inner.style.position = 'absolute'
    inner.style.top = '0px'
    inner.style.left = '0px'
    inner.style.width = `${Math.round(ow * s)}px`
    inner.style.height = `${Math.round(oh * s)}px`
    inner.style.transform = `scale(${1 / s})`
    inner.style.transformOrigin = '0 0'

    onResize?.(s)
    return s
  }

  onMounted(() => {
    sync()
    if (outerEl.value && typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(() => sync())
      ro.observe(outerEl.value)
    }
    window.addEventListener('resize', sync)
  })

  onBeforeUnmount(() => {
    ro?.disconnect()
    ro = null
    window.removeEventListener('resize', sync)
  })

  return { scale, sync }
}
