import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'

import ChoiceChip from './ChoiceChip'

function Durations() {
  const [minutes, setMinutes] = useState(30)
  return (
    <>
      {[30, 45].map((m) => (
        <ChoiceChip key={m} selected={minutes === m} onClick={() => setMinutes(m)}>
          {m} min
        </ChoiceChip>
      ))}
    </>
  )
}

describe('ChoiceChip', () => {
  it('says which option is chosen, and changes when tapped', async () => {
    render(<Durations />)
    const thirty = screen.getByRole('button', { name: '30 min' })
    const fortyFive = screen.getByRole('button', { name: '45 min' })
    expect(thirty).toHaveAttribute('aria-pressed', 'true')
    expect(fortyFive).toHaveAttribute('aria-pressed', 'false')

    await userEvent.click(fortyFive)

    expect(thirty).toHaveAttribute('aria-pressed', 'false')
    expect(fortyFive).toHaveAttribute('aria-pressed', 'true')
  })

  it('works with the keyboard', async () => {
    render(<Durations />)

    await userEvent.tab()
    await userEvent.tab()
    await userEvent.keyboard('{Enter}')

    expect(screen.getByRole('button', { name: '45 min' })).toHaveAttribute('aria-pressed', 'true')
  })
})
