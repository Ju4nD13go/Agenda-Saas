import { afterEach, describe, expect, it, vi } from 'vitest'

import { bookingLink, shortLink } from './bookingLink'

describe('bookingLink: the address of a business page', () => {
  afterEach(() => vi.unstubAllEnvs())

  it('is the app’s address plus /book/ and the business slug', () => {
    expect(bookingLink('la-esquina', 'https://agenda.co')).toBe('https://agenda.co/book/la-esquina')
  })

  it('uses the address the app is open on, while developing', () => {
    expect(bookingLink('la-esquina')).toBe(`${window.location.origin}/book/la-esquina`)
  })

  it('uses the public address when the build has one: a printed QR must not point to a test address', () => {
    vi.stubEnv('VITE_PUBLIC_URL', 'https://agenda.co/')
    expect(bookingLink('la-esquina')).toBe('https://agenda.co/book/la-esquina')
  })

  it('keeps a strange slug inside its own page', () => {
    expect(bookingLink('a/../../admin', 'https://agenda.co')).toBe('https://agenda.co/book/a%2F..%2F..%2Fadmin')
  })

  it('reads shorter without https://', () => {
    expect(shortLink('https://agenda.co/book/la-esquina')).toBe('agenda.co/book/la-esquina')
    expect(shortLink('http://localhost:5173/book/x')).toBe('localhost:5173/book/x')
  })
})
