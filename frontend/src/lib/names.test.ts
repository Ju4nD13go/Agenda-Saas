import { describe, expect, it } from 'vitest'

import { splitName } from './names'

describe('splitName: one "Tu nombre" field, two names for the account', () => {
  it('takes the first word as the name and the rest as the surname', () => {
    expect(splitName('María José Pérez')).toEqual({ first_name: 'María', last_name: 'José Pérez' })
  })

  it('leaves the surname empty when there is a single word', () => {
    expect(splitName('Camilo')).toEqual({ first_name: 'Camilo', last_name: '' })
  })

  it('ignores extra spaces, so the full name reads the same', () => {
    expect(splitName('  Camilo   Rosero  ')).toEqual({ first_name: 'Camilo', last_name: 'Rosero' })
  })
})
