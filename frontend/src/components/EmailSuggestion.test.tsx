import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import EmailSuggestion from './EmailSuggestion'

describe('EmailSuggestion', () => {
  it('offers the right provider, and "Sí, usar ese" uses it', async () => {
    const onUse = vi.fn()
    render(<EmailSuggestion email="laura@gmial.com" onUse={onUse} />)

    expect(screen.getByText('laura@gmail.com')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Sí, usar ese' }))
    expect(onUse).toHaveBeenCalledWith('laura@gmail.com')
  })

  it('says nothing when the email looks fine', () => {
    render(<EmailSuggestion email="pedro@barberiasol.com" onUse={vi.fn()} />)
    expect(screen.queryByText(/Quisiste decir/)).not.toBeInTheDocument()
    expect(screen.queryByRole('button')).not.toBeInTheDocument()
  })

  it('is announced to screen readers when it appears', () => {
    const { container } = render(<EmailSuggestion email="" onUse={vi.fn()} />)
    expect(container.firstChild).toHaveAttribute('aria-live', 'polite')
  })
})
