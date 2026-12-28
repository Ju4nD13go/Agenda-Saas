import { describe, expect, it } from 'vitest'

import { nextPage } from './next'

const after = (next: string) => nextPage(`?next=${encodeURIComponent(next)}`)

describe('nextPage: where to go after logging in', () => {
  it('goes to the panel when nothing is asked', () => {
    expect(nextPage('')).toBe('/dashboard')
  })

  it.each(['/invitacion/abc-123_X', '/confirmar-correo/MQ:1tA2b3:Xy-z_9'])(
    'returns to a page of the app that asked to log in first: %s',
    (page) => {
      expect(after(page)).toBe(page)
    },
  )

  // A link like /login?next=https://otro-sitio.com must not send people somewhere else
  it.each([
    'https://otro-sitio.com',
    '//otro-sitio.com',
    '/\\otro-sitio.com',
    'javascript:alert(1)',
    '/invitacion/abc/../../otro',
    '/invitacion/abc?x=//otro-sitio.com',
    '/invitacion/',
    '/dashboard/../admin',
    '/reportes',
    '/%2F%2Fotro-sitio.com',
    '/invitacion/abc\n//otro-sitio.com',
    '/invitacion/abc\t',
    '/invitacion/abc\n',
    ' /invitacion/abc',
  ])('never leaves for an unknown place: %j', (next) => {
    expect(after(next)).toBe('/dashboard')
  })

  // The same tricks, written as they arrive in the address bar
  it.each([
    '?next=%252F%252Fotro-sitio.com', // encoded twice
    '?next=//otro-sitio.com&next=/invitacion/a', // two answers: the first one counts
    '?next=/INVITACION/abc',
    '?next=/invitacion/%C3%A1bc', // letters outside a-z
    '?next=%EF%BC%8F%EF%BC%8Fotro-sitio.com', // slashes that only look like slashes
    '?next=/%09/otro-sitio.com',
    '?next=/invitacion/abc%0A',
  ])('never leaves for an unknown place: %s', (search) => {
    expect(nextPage(search)).toBe('/dashboard')
  })
})
