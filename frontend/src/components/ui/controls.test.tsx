import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Link } from 'react-router-dom'
import { describe, expect, it } from 'vitest'

import { Button } from './button'
import { Switch } from './switch'

describe('Switch', () => {
  it('is a switch with a name, and Space turns it on and off', async () => {
    render(<Switch aria-label="Visible en tu página: Corte clásico" defaultChecked />)
    const visible = screen.getByRole('switch', { name: 'Visible en tu página: Corte clásico' })
    expect(visible).toHaveAttribute('aria-checked', 'true')

    visible.focus()
    await userEvent.keyboard(' ')

    expect(visible).toHaveAttribute('aria-checked', 'false')
  })
})

describe('Button', () => {
  it('is 44 px high by default, big enough for a finger', () => {
    render(<Button>Guardar cambios</Button>)

    expect(screen.getByRole('button', { name: 'Guardar cambios' })).toHaveClass('h-11')
  })

  it('can be a link and keep its look (asChild)', () => {
    render(
      <MemoryRouter>
        <Button asChild variant="outline">
          <Link to="/login">Entrar</Link>
        </Button>
      </MemoryRouter>,
    )

    const link = screen.getByRole('link', { name: 'Entrar' })
    expect(link).toHaveAttribute('href', '/login')
    expect(link).toHaveAttribute('data-variant', 'outline')
  })
})
