import { describe, expect, it } from 'vitest'

import css from '../index.css?raw'

// The colors of index.css must stay readable (WCAG AA): 4.5:1 for text and 3:1 for the
// edges you need to see to use something (a field, a switch that is off, the focus ring).
// If someone changes a color and breaks this, the test says which pair and how much it gives.

function tokens(selector: ':root' | '.dark'): Record<string, string> {
  const start = css.search(new RegExp(`^${selector.replace('.', '\\.')}\\s*\\{`, 'm'))
  const block = css.slice(start, css.indexOf('}', start))
  return Object.fromEntries([...block.matchAll(/--([\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]))
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
  const linear = (c: number) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)
  return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
}

function contrast(a: string, b: string): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (light + 0.05) / (dark + 0.05)
}

const STATUSES = ['confirmed', 'pending', 'completed', 'noshow', 'cancelled']

// [text, background]
const TEXT: [string, string][] = [
  ['foreground', 'background'],
  ['foreground', 'card'],
  ['muted-foreground', 'background'],
  ['muted-foreground', 'card'],
  ['muted-foreground', 'muted'],
  ['primary-foreground', 'primary'],
  ['primary-foreground', 'primary-hover'],
  ['primary', 'background'], // links and the "ghost" button
  ['primary', 'card'],
  ['primary', 'accent'], // "ghost" button under the pointer
  ['primary-hover', 'background'], // a link under the pointer
  ['foreground', 'muted'], // "outline" button under the pointer
  ['accent-foreground', 'accent'],
  ['background', 'foreground'], // the "dark" button
  ['destructive', 'card'],
  ['destructive', 'background'],
  ['error', 'card'],
  ['error', 'background'],
  ['status-completed-fg', 'card'], // good news under a number
  ['status-completed-fg', 'background'], // a password rule that is met
  ['status-pending-fg', 'background'], // "¿Quisiste decir…?" under an email
  ['status-pending-fg', 'card'],
  ['sidebar-foreground', 'sidebar'],
  ['sidebar-accent-foreground', 'sidebar-accent'],
  ['brand-foreground', 'brand'], // a business's initials
  ...STATUSES.map((s): [string, string] => [`status-${s}-fg`, `status-${s}-bg`]),
]

// [edge, what is next to it]
const EDGES: [string, string][] = [
  ['input', 'card'],
  ['input', 'background'],
  ['ring', 'card'],
  ['ring', 'background'],
  ['primary', 'card'], // a switch that is on
  ['switch-thumb', 'primary'], // its knob, on
  ['switch-thumb', 'input'], // its knob, off
  ['joy', 'card'], // the check of a confirmed booking
]

describe.each([
  ['light', ':root'],
  ['dark', '.dark'],
] as const)('colors of the %s mode', (_mode, selector) => {
  const colors = tokens(selector)
  const hex = (name: string) => {
    const value = colors[name] ?? tokens(':root')[name]
    expect(value, `--${name} must be a #RRGGBB color`).toMatch(/^#[0-9A-Fa-f]{6}$/)
    return value
  }

  it.each(TEXT)('text --%s on --%s reads at 4.5:1 or more', (text, background) => {
    expect(contrast(hex(text), hex(background))).toBeGreaterThanOrEqual(4.5)
  })

  it.each(EDGES)('--%s stands out from --%s at 3:1 or more', (edge, background) => {
    expect(contrast(hex(edge), hex(background))).toBeGreaterThanOrEqual(3)
  })
})
