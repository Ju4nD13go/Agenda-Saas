import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { startSession } from '@/services/session'
import useAuthStore from '@/store/authStore'

import SessionGate from './SessionGate'

vi.mock('@/services/session', () => ({ startSession: vi.fn() }))

function openGate() {
  render(
    <SessionGate>
      <p>La página</p>
    </SessionGate>,
  )
}

// Before each test, not after: the page from the last test is still open in afterEach,
// and going back to 'idle' would make it look for the session again
beforeEach(() => {
  useAuthStore.setState({ status: 'idle', accessToken: null })
  vi.clearAllMocks()
})

describe('SessionGate', () => {
  it('looks for the session once and says it is loading, with the app logo', () => {
    openGate()

    expect(startSession).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('status')).toHaveTextContent('Cargando…')
    expect(screen.getByText('agenda')).toBeInTheDocument()
    expect(screen.queryByText('La página')).not.toBeInTheDocument()
  })

  it('shows the page once it knows whether there is a session', () => {
    useAuthStore.setState({ status: 'out' })
    openGate()

    expect(screen.getByText('La página')).toBeInTheDocument()
    expect(startSession).not.toHaveBeenCalled()
  })

  it('without internet: says what happened and lets you try again', async () => {
    useAuthStore.setState({ status: 'offline' })
    const user = userEvent.setup()
    openGate()

    expect(screen.getByRole('alert')).toHaveTextContent('No pudimos conectarnos')
    expect(screen.getByRole('heading', { level: 1, name: 'No pudimos conectarnos' })).toBeInTheDocument()
    expect(screen.getByText('Revisa tu internet e inténtalo de nuevo.')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Intentar de nuevo' }))
    expect(startSession).toHaveBeenCalledTimes(1)
  })
})
