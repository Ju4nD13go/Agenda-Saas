// "¿Quisiste decir…?": catches common typos in the big email providers (gmial.com,
// hotmial.com, gmail.co) before they become an account whose emails nobody receives.

const PROVIDERS = [
  'gmail.com',
  'hotmail.com',
  'outlook.com',
  'yahoo.com',
  'icloud.com',
  'hotmail.es',
  'outlook.es',
  'yahoo.es',
]

// Real domains that look like a typo of the ones above: never "corrected"
const REAL = new Set([
  ...PROVIDERS,
  'mail.com',
  'email.com',
  'ymail.com',
  'gmx.com',
  'live.com',
  'msn.com',
  'me.com',
  'aol.com',
  'cloud.com',
  'proton.me',
  'protonmail.com',
  'yahoo.com.co',
])

// Edits (add, remove, change or swap two letters) that turn a into b
function distance(a: string, b: string): number {
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)])
  for (let j = 1; j <= b.length; j++) d[0][j] = j
  for (let i = 1; i <= a.length; i++) {
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1)
      }
    }
  }
  return d[a.length][b.length]
}

// How far a domain is from a provider. The name (gmail) and the ending (.com) are compared
// apart, so a real domain with another ending (outlook.de, hotmail.it) is left alone.
function score(domain: string, provider: string): number {
  const dot = domain.indexOf('.')
  if (dot === -1) return distance(domain, provider) // gmailcom
  const [name, ending] = [domain.slice(0, dot), domain.slice(dot + 1)]
  const [providerName, providerEnding] = provider.split('.')
  const endingScore =
    ending === providerEnding
      ? 0
      : ending === `${providerEnding}.co` || distance(ending, providerEnding) === 1
        ? 1 // gmail.com.co, gmail.co, gmail.con
        : Infinity
  return distance(name, providerName) + endingScore
}

/** The same email with the provider written right, or null if it looks fine. */
export function suggestEmail(value: string | null | undefined): string | null {
  const email = (value ?? '').trim()
  const at = email.lastIndexOf('@')
  if (at < 1) return null
  const domain = email.slice(at + 1).toLowerCase()
  if (domain.length < 4 || REAL.has(domain)) return null
  let best: string | null = null
  let bestScore = 3 // at most two mistakes
  for (const provider of PROVIDERS) {
    const s = score(domain, provider)
    if (s < bestScore) [best, bestScore] = [provider, s]
  }
  return best && `${email.slice(0, at)}@${best}`
}
