import { describe, expect, it } from 'vitest'

import { meetsPasswordRules, passwordRules } from './passwordRules'

describe('password rules shown while typing', () => {
  it('asks for 8 characters or more', () => {
    const [length] = passwordRules
    expect(length.test('1234567')).toBe(false)
    expect(length.test('12345678')).toBe(true)
  })

  it('asks for at least one letter, accents included', () => {
    const [, letter] = passwordRules
    expect(letter.test('12345678')).toBe(false)
    expect(letter.test('1234567ñ')).toBe(true)
  })

  it('passes only when every rule passes', () => {
    expect(meetsPasswordRules('tijeras-y-peine')).toBe(true)
    expect(meetsPasswordRules('corta')).toBe(false)
    expect(meetsPasswordRules('123456789')).toBe(false)
  })
})
