import { describe, expect, it } from 'vitest'

import { suggestEmail } from './emailSuggestion'

describe('suggestEmail: "¿Quisiste decir…?"', () => {
  it.each([
    ['laura@gmial.com', 'laura@gmail.com'],
    ['laura@gamil.com', 'laura@gmail.com'],
    ['laura@gmail.co', 'laura@gmail.com'], // the Colombian ending by mistake
    ['laura@gmail.con', 'laura@gmail.com'],
    ['laura@gmailcom', 'laura@gmail.com'],
    ['laura@gmail.com.co', 'laura@gmail.com'],
    ['laura@gmial.co', 'laura@gmail.com'],
    ['laura@hotmial.com', 'laura@hotmail.com'],
    ['laura@hotmail.co', 'laura@hotmail.com'],
    ['laura@hotmal.es', 'laura@hotmail.es'],
    ['laura@outlok.com', 'laura@outlook.com'],
    ['laura@yaho.com', 'laura@yahoo.com'],
    ['laura@icloud.co', 'laura@icloud.com'],
  ])('fixes %s', (typed, fixed) => {
    expect(suggestEmail(typed)).toBe(fixed)
  })

  it('keeps what comes before the @ as it was typed', () => {
    expect(suggestEmail('Laura.Gil@GMIAL.COM')).toBe('Laura.Gil@gmail.com')
  })

  it('ignores spaces around the email', () => {
    expect(suggestEmail(' laura@gmial.com ')).toBe('laura@gmail.com')
  })

  it.each([
    'laura@gmail.com',
    'laura@hotmail.es',
    'laura@yahoo.es',
    'laura@yahoo.com.co',
  ])('leaves a well written provider alone: %s', (email) => {
    expect(suggestEmail(email)).toBeNull()
  })

  it.each([
    'laura@mail.com',
    'laura@ymail.com',
    'laura@gmx.com',
    'laura@live.com',
    'laura@me.com',
  ])('never "corrects" a real domain that looks like a typo: %s', (email) => {
    expect(suggestEmail(email)).toBeNull()
  })

  it.each([
    'laura@outlook.de',
    'laura@hotmail.it',
    'laura@hotmail.fr',
    'laura@yahoo.de',
  ])('leaves a provider with another country ending alone: %s', (email) => {
    expect(suggestEmail(email)).toBeNull()
  })

  it.each([
    'pedro@barberiasol.com',
    'pedro@barberiasol.co',
    'pedro@une.net.co',
    'pedro@unal.edu.co',
    'pedro@etb.net.co',
  ])('leaves a business or university domain alone: %s', (email) => {
    expect(suggestEmail(email)).toBeNull()
  })

  it.each(['laura@', '@gmail.com', 'laura', '', null, undefined])(
    'says nothing while the email is incomplete: %j',
    (value) => {
      expect(suggestEmail(value)).toBeNull()
    },
  )
})
