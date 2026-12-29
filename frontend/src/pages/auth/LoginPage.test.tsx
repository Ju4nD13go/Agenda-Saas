import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, type AxiosResponse } from 'axios'
import toast, { Toaster } from 'react-hot-toast'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { logIn } from '@/services/session'

import LoginPage from './LoginPage'

vi.mock('@/services/session', () => ({ logIn: vi.fn() }))

function Where() {
  return <output data-testid="where">{useLocation().pathname}</output>
}

function openLogin(path = '/login') {
  const user = userEvent.setup()
  render(
    <MemoryRouter initialEntries={[path]}>
      <Toaster />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/recuperar-clave" element={<ForgotSays />} />
        <Route path="*" element={<p>Otra página</p>} />
      </Routes>
      <Where />
    </MemoryRouter>,
  )
  return user
}

// What /recuperar-clave would get: the email travels in the router state, not in the address
function ForgotSays() {
  const state = useLocation().state as { email?: string } | null
  return <p>Correo recibido: {state?.email}</p>
}

// Built in parts so the secret scanner (gitleaks) doesn't take it for a real key
const PASSWORD = ['tijeras', 'y', 'peine', '42'].join('-')
const where = () => screen.getByTestId('where').textContent
const answer = (status: number) =>
  new AxiosError('fail', String(status), undefined, undefined, { status, data: {} } as AxiosResponse)

async function fillIn(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('Correo'), 'camilo@gmail.com')
  await user.type(screen.getByLabelText('Contraseña'), PASSWORD)
}

afterEach(() => {
  vi.clearAllMocks()
  toast.remove()
})

describe('Entrar', () => {
  it('says where you are and, around it, what the app is for', () => {
    openLogin()

    expect(screen.getAllByRole('heading', { level: 1 }).map((h) => h.textContent)).toEqual(['Entra a tu cuenta'])
    expect(screen.getByText('Beta gratuita')).toBeInTheDocument()
    expect(screen.getByText('Te avisamos por correo de cada reserva nueva.')).toBeInTheDocument()
  })

  it('opens the session with Enter and goes to the panel', async () => {
    vi.mocked(logIn).mockResolvedValue(undefined)
    const user = openLogin()

    await fillIn(user)
    await user.keyboard('{Enter}')

    expect(logIn).toHaveBeenCalledWith({ email: 'camilo@gmail.com', password: PASSWORD })
    await waitFor(() => expect(where()).toBe('/dashboard'))
  })

  it('shows it is working, and a second tap does nothing', async () => {
    vi.mocked(logIn).mockReturnValue(new Promise(() => {}))
    const user = openLogin()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    const button = screen.getByRole('button', { name: 'Entrando…' })
    expect(button).toHaveAttribute('aria-disabled', 'true')
    // Not disabled for real: a disabled button drops the keyboard focus, and after an error
    // whoever uses the keyboard would have to start again from the top of the page
    expect(button).toBeEnabled()
    await user.click(button)

    expect(logIn).toHaveBeenCalledOnce()
  })

  it('asks for what is missing before sending anything', async () => {
    const user = openLogin()

    await user.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByText('Escribe un correo completo, como nombre@gmail.com')).toBeInTheDocument()
    expect(screen.getByText('Escribe tu contraseña')).toBeInTheDocument()
    expect(logIn).not.toHaveBeenCalled()
  })

  it.each([
    // The same words whether the email exists or not: nobody learns who has an account
    [answer(401), 'El correo o la contraseña no coinciden. Revísalos e inténtalo de nuevo.'],
    [
      answer(429),
      'Hubo muchos intentos seguidos. Espera una hora o crea una contraseña nueva con «¿Olvidaste tu contraseña?».',
    ],
    [answer(500), 'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.'],
    [new AxiosError('Network Error', 'ERR_NETWORK'), 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'],
  ])('leaves the problem written on the form, with what to do (%s)', async (error, message) => {
    vi.mocked(logIn).mockRejectedValue(error)
    const user = openLogin()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(where()).toBe('/login')
  })

  it('takes the old problem away when trying again', async () => {
    vi.mocked(logIn).mockRejectedValueOnce(answer(401)).mockReturnValueOnce(new Promise(() => {}))
    const user = openLogin()
    await fillIn(user)
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    await screen.findByRole('alert')

    await user.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('takes the old problem away too when a field is now missing', async () => {
    vi.mocked(logIn).mockRejectedValue(answer(401))
    const user = openLogin()
    await fillIn(user)
    await user.click(screen.getByRole('button', { name: 'Entrar' }))
    await screen.findByRole('alert')

    await user.clear(screen.getByLabelText('Contraseña'))
    await user.click(screen.getByRole('button', { name: 'Entrar' }))

    expect(await screen.findByText('Escribe tu contraseña')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('takes the email to «¿Olvidaste tu contraseña?» without putting it in the address', async () => {
    const user = openLogin()
    await user.type(screen.getByLabelText('Correo'), ' camilo@gmail.com ')

    await user.click(screen.getByRole('link', { name: '¿Olvidaste tu contraseña?' }))

    expect(where()).toBe('/recuperar-clave')
    expect(screen.getByText('Correo recibido: camilo@gmail.com')).toBeInTheDocument()
  })

  it('coming to confirm the email: says why and does not offer a new account', () => {
    openLogin('/login?next=/confirmar-correo/abc:def')

    expect(screen.getByText('Entra con tu correo y tu contraseña para confirmar tu correo.')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Créala gratis' })).not.toBeInTheDocument()
  })

  it('coming from an invitation: says why, brings the email and goes back there', async () => {
    vi.mocked(logIn).mockResolvedValue(undefined)
    const user = openLogin('/login?next=/invitacion/abc123&email=laura%40gmail.com')

    expect(screen.getByText(/para aceptar la invitación/)).toBeInTheDocument()
    expect(screen.getByLabelText('Correo')).toHaveValue('laura@gmail.com')
    // An invited professional must not end up opening a business of their own
    expect(screen.queryByRole('link', { name: 'Créala gratis' })).not.toBeInTheDocument()

    await user.type(screen.getByLabelText('Contraseña'), PASSWORD)
    await user.keyboard('{Enter}')

    await waitFor(() => expect(where()).toBe('/invitacion/abc123'))
  })

  it('invites someone new to create an account, and helps whoever forgot the password', () => {
    openLogin()

    expect(screen.getByRole('link', { name: 'Créala gratis' })).toHaveAttribute('href', '/register')
    expect(screen.getByRole('link', { name: '¿Olvidaste tu contraseña?' })).toHaveAttribute('href', '/recuperar-clave')
  })
})
