import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import StatusBadge from './StatusBadge'

describe('StatusBadge', () => {
  it.each([
    ['confirmed', 'Confirmada'],
    ['pending', 'Pendiente'],
    ['completed', 'Atendida'],
    ['no_show', 'No llegó'],
    ['cancelled', 'Cancelada'],
  ] as const)('shows %s as “%s”, in words and not only in color', (status, label) => {
    render(<StatusBadge status={status} />)

    expect(screen.getByText(label)).toHaveAttribute('data-status', status)
  })

  it('shows a state it doesn’t know in Spanish, instead of breaking or showing English', () => {
    render(<StatusBadge status="rescheduled" />)

    expect(screen.getByText('Otro estado')).toHaveAttribute('data-status', 'rescheduled')
  })

  it('doesn’t mistake a name of JavaScript for a state', () => {
    render(<StatusBadge status="constructor" />)

    expect(screen.getByText('Otro estado')).toBeInTheDocument()
  })
})
