// Typesets plain-text math names (G_kw, rho, Q_ER, ...) as symbols.
// symHtml: for HTML (tooltips). symRich: for ECharts rich text (legends, axes, labels).

const GREEK: Record<string, string> = {
  sigma: 'σ',
  rho: 'ρ',
  alpha: 'α',
  gamma: 'γ',
  lambda: 'λ',
  omega: 'ω',
  phi: 'φ',
  Delta: 'Δ',
}

// 1: Greek name, 2: its subscript, 3: Latin letter, 4: its subscript, 5: operators and <k>
const TOKEN =
  /\b(sigma|rho|alpha|gamma|lambda|omega|phi|Delta)(?:_([A-Za-z0-9]+))?\b|\b([A-Za-z])_([A-Za-z0-9]+)\b|(<k>|&lt;k&gt;|\|dP\||>=|<=)/g

type Piece = { text: string; kind: 'plain' | 'italic' | 'sub' }

function pieces(s: string): Piece[] {
  const out: Piece[] = []
  let last = 0
  for (const m of s.matchAll(new RegExp(TOKEN.source, 'g'))) {
    const i = m.index ?? 0
    if (i > last) out.push({ text: s.slice(last, i), kind: 'plain' })
    if (m[1]) {
      out.push({ text: GREEK[m[1]], kind: 'plain' })
      if (m[2]) out.push({ text: m[2], kind: 'sub' })
    } else if (m[3]) {
      out.push({ text: m[3], kind: 'italic' })
      out.push({ text: m[4], kind: 'sub' })
    } else {
      const op = m[5]
      if (op === '>=') out.push({ text: '≥', kind: 'plain' })
      else if (op === '<=') out.push({ text: '≤', kind: 'plain' })
      else if (op === '|dP|') out.push({ text: '|ΔP|', kind: 'plain' })
      else {
        out.push({ text: '⟨', kind: 'plain' })
        out.push({ text: 'k', kind: 'italic' })
        out.push({ text: '⟩', kind: 'plain' })
      }
    }
    last = i + m[0].length
  }
  if (last < s.length) out.push({ text: s.slice(last), kind: 'plain' })
  return out
}

export function hasSymbols(s: unknown): boolean {
  if (typeof s !== 'string') return false
  return new RegExp(TOKEN.source).test(s)
}

const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Plain text in, HTML out. */
export function symHtml(s: string): string {
  return pieces(s)
    .map((p) => (p.kind === 'italic' ? `<i>${esc(p.text)}</i>` : p.kind === 'sub' ? `<sub>${esc(p.text)}</sub>` : esc(p.text)))
    .join('')
}

/** HTML in, HTML out: converts text between tags only. */
export function symHtmlInHtml(html: string): string {
  return html
    .split(/(<\/?[a-zA-Z][^>]*>)/)
    .map((part, i) =>
      i % 2 === 1
        ? part
        : pieces(part)
            .map((p) => (p.kind === 'italic' ? `<i>${p.text}</i>` : p.kind === 'sub' ? `<sub>${p.text}</sub>` : p.text))
            .join('')
    )
    .join('')
}

const richEsc = (s: string) => s.replace(/[{}]/g, '')

/** Plain text in, ECharts rich-text markup out. */
export function symRich(s: string): string {
  return pieces(s)
    .map((p) =>
      p.kind === 'italic' ? `{symI|${richEsc(p.text)}}` : p.kind === 'sub' ? `{symS|${richEsc(p.text)}}` : p.text.replace(/[{}]/g, '')
    )
    .join('')
}

/** Rich styles for a given base font size. */
export function richStyles(fontSize = 12): Record<string, any> {
  return {
    symI: { fontStyle: 'italic', fontSize },
    symS: { fontSize: Math.round(fontSize * 0.72 * 10) / 10, verticalAlign: 'bottom', padding: [0, 0, -Math.round(fontSize * 0.25), 0] },
  }
}
