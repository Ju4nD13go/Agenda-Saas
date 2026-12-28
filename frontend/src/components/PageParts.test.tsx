import { render, screen } from '@testing-library/react'
import { Scissors } from 'lucide-react'
import { describe, expect, it } from 'vitest'

import EmptyState from './EmptyState'
import PageHeader from './PageHeader'
import { Button } from './ui/button'

describe('PageHeader', () => {
  it('shows the title of the page, what it is for and its actions', () => {
    render(<PageHeader title="Servicios" description="Lo que ofreces." actions={<Button>Nuevo servicio</Button>} />)

    expect(screen.getByRole('heading', { level: 1, name: 'Servicios' })).toBeInTheDocument()
    expect(screen.getByText('Lo que ofreces.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Nuevo servicio' })).toBeInTheDocument()
  })
})

describe('EmptyState', () => {
  it('explains what goes here and offers the next step', () => {
    render(
      <EmptyState icon={Scissors} title="Todavía no tienes servicios" action={<Button>Agrega tu primer servicio</Button>}>
        Tus clientes los ven en tu página de reservas.
      </EmptyState>,
    )

    expect(screen.getByRole('heading', { name: 'Todavía no tienes servicios' })).toBeInTheDocument()
    expect(screen.getByText('Tus clientes los ven en tu página de reservas.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Agrega tu primer servicio' })).toBeInTheDocument()
  })
})
