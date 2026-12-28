import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import KpiCard from './KpiCard'

describe('KpiCard', () => {
  it('shows what the number means, the number and its note', () => {
    render(<KpiCard label="Reservadas por el link" value="7" note="3 más que ayer" good />)

    expect(screen.getByText('Reservadas por el link')).toBeInTheDocument()
    expect(screen.getByText('7')).toBeInTheDocument()
    expect(screen.getByText('3 más que ayer')).toHaveAttribute('data-good', 'true')
  })
})
