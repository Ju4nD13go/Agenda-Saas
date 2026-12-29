import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, type AxiosResponse } from 'axios'
import toast, { Toaster } from 'react-hot-toast'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { usersRegisterCreate } from '@/api/generated/users/users'
import { logIn } from '@/services/session'

import RegisterPage from './RegisterPage'

vi.mock('@/services/session', () => ({ logIn: vi.fn() }))
vi.mock('@/api/generated/users/users', () => ({ usersRegisterCreate: vi.fn() }))

function Where() {
  return <output data-testid="where">{useLocation().pathname}</output>
}

function openRegister() {
  const user = userEvent.setup()
  render(
    <MemoryRouter initialEntries={['/register']}>
      <Toaster />
      <Routes>
        <Route path="/register" element={<RegisterPage />} />
        <Route path="*" element={<p>Otra página</p>} />
      </Routes>
      <Where />
    </MemoryRouter>,
  )
  return user
}

const where = () => screen.getByTestId('where').textContent
// Built in parts so the secret scanner (gitleaks) doesn't take it for a real key
const PASSWORD = ['tijeras', 'y', 'peine', '42'].join('-')

async function fillIn(user: ReturnType<typeof userEvent.setup>, name = 'María José Pérez') {
  await user.type(screen.getByLabelText('Tu nombre'), name)
  await user.type(screen.getByLabelText('Correo'), 'maria@gmail.com')
  await user.type(screen.getByLabelText('Contraseña'), PASSWORD)
}

afterEach(() => {
  vi.clearAllMocks()
  toast.remove()
})

describe('Crear cuenta', () => {
  it('says where you are, and where to go if you already have an account', () => {
    openRegister()

    expect(screen.getAllByRole('heading', { level: 1 }).map((h) => h.textContent)).toEqual(['Crea tu cuenta gratis'])
    // Only what is true today: "En 5 minutos tienes tu página lista" comes back with the onboarding (PR 4)
    expect(screen.getByText('Solo necesitas tu nombre, tu correo y una contraseña.')).toBeInTheDocument()
    expect(screen.getByText(/Gratis durante la beta, sin tarjeta/)).toBeInTheDocument()
    // A name starts with a capital letter, even if the phone keyboard does not do it alone
    expect(screen.getByLabelText('Tu nombre')).toHaveAttribute('autocapitalize', 'words')
    expect(screen.getByRole('link', { name: 'Entra' })).toHaveAttribute('href', '/login')
  })

  it('creates the account from one name field, opens the session and goes to the panel', async () => {
    vi.mocked(usersRegisterCreate).mockResolvedValue({} as never)
    vi.mocked(logIn).mockResolvedValue(undefined)
    const user = openRegister()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(usersRegisterCreate).toHaveBeenCalledWith({
      first_name: 'María',
      last_name: 'José Pérez',
      email: 'maria@gmail.com',
      password: PASSWORD,
    })
    expect(await screen.findByText('¡Listo! Tu cuenta está creada.')).toBeInTheDocument()
    expect(logIn).toHaveBeenCalledWith({ email: 'maria@gmail.com', password: PASSWORD })
    await waitFor(() => expect(where()).toBe('/dashboard'))
  })

  it('asks for the name before sending anything', async () => {
    const user = openRegister()

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(await screen.findByText('Escribe tu nombre, como Camilo Rosero')).toBeInTheDocument()
    // An empty password asks for one; the rules only come up once there is something to check
    expect(screen.getByText('Escribe una contraseña')).toBeInTheDocument()
    expect(usersRegisterCreate).not.toHaveBeenCalled()
  })

  it('says which rule is missing only once there is a password', async () => {
    const user = openRegister()
    await user.type(screen.getByLabelText('Contraseña'), 'abc')

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(await screen.findByText('A tu contraseña le falta algo. Mira la lista de abajo.')).toBeInTheDocument()
  })

  it('puts what the server says on the field it is about', async () => {
    vi.mocked(usersRegisterCreate).mockRejectedValue(
      new AxiosError('fail', '400', undefined, undefined, {
        status: 400,
        data: {
          email: ['Ya hay una cuenta con este correo. Inicia sesión.'],
          last_name: ['Asegúrate de que tenga 150 caracteres o menos.'],
        },
      } as AxiosResponse),
    )
    const user = openRegister()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(await screen.findByText('Ya hay una cuenta con este correo. Inicia sesión.')).toBeInTheDocument()
    // Name and surname come from the one field: their problems show there
    expect(screen.getByLabelText('Tu nombre')).toHaveAccessibleDescription(
      'Asegúrate de que tenga 150 caracteres o menos.',
    )
    // The first field to fix, in the order of the form
    expect(screen.getByLabelText('Tu nombre')).toHaveFocus()
    expect(logIn).not.toHaveBeenCalled()
  })

  it.each([
    [
      new AxiosError('fail', '429', undefined, undefined, { status: 429, data: {} } as AxiosResponse),
      'Hubo muchos intentos seguidos desde esta conexión. Espera una hora e inténtalo de nuevo.',
    ],
    [
      new AxiosError('fail', '500', undefined, undefined, { status: 500, data: {} } as AxiosResponse),
      'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.',
    ],
    [new AxiosError('Network Error', 'ERR_NETWORK'), 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'],
  ])('leaves any other problem written on the form (%s)', async (error, message) => {
    vi.mocked(usersRegisterCreate).mockRejectedValue(error)
    const user = openRegister()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(message)
    expect(where()).toBe('/register')
  })

  it('a refusal that is not about any field still says what to do', async () => {
    vi.mocked(usersRegisterCreate).mockRejectedValue(
      new AxiosError('fail', '400', undefined, undefined, {
        status: 400,
        data: { non_field_errors: ['Algo raro.'] },
      } as AxiosResponse),
    )
    const user = openRegister()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'No pudimos crear tu cuenta con esos datos. Revísalos e inténtalo de nuevo.',
    )
  })

  it('takes the old problem away when a field is now missing', async () => {
    vi.mocked(usersRegisterCreate).mockRejectedValue(new AxiosError('Network Error', 'ERR_NETWORK'))
    const user = openRegister()
    await fillIn(user)
    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))
    await screen.findByRole('alert')

    await user.clear(screen.getByLabelText('Tu nombre'))
    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(await screen.findByText('Escribe tu nombre, como Camilo Rosero')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('never suggests signing up again once the account exists', async () => {
    vi.mocked(usersRegisterCreate).mockResolvedValue({} as never)
    vi.mocked(logIn).mockRejectedValue(new AxiosError('Network Error', 'ERR_NETWORK'))
    const user = openRegister()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))

    expect(await screen.findByText('Tu cuenta está creada. Ahora entra con tu correo y tu contraseña.')).toBeInTheDocument()
    await waitFor(() => expect(where()).toBe('/login'))
  })

  it('shows it is working, and a second tap does nothing', async () => {
    vi.mocked(usersRegisterCreate).mockReturnValue(new Promise(() => {}))
    const user = openRegister()
    await fillIn(user)

    await user.click(screen.getByRole('button', { name: 'Crear mi cuenta' }))
    const button = screen.getByRole('button', { name: 'Creando tu cuenta…' })
    expect(button).toHaveAttribute('aria-disabled', 'true')
    // Not disabled for real: a disabled button drops the keyboard focus, and after an error
    // whoever uses the keyboard would have to start again from the top of the page
    expect(button).toBeEnabled()
    await user.click(button)

    expect(usersRegisterCreate).toHaveBeenCalledOnce()
  })

  it('ticks the password rules as the person types', async () => {
    const user = openRegister()
    const rule = () => screen.getByText('Tiene 8 caracteres o más').closest('li')

    expect(rule()).toHaveTextContent('(pendiente)')
    await user.type(screen.getByLabelText('Contraseña'), PASSWORD)

    expect(rule()).toHaveTextContent('(cumplido)')
  })

  it('offers the likely email when it looks mistyped', async () => {
    const user = openRegister()
    const email = screen.getByLabelText('Correo')

    await user.type(email, 'maria@gmial.com')
    await user.tab()
    await user.click(await screen.findByRole('button', { name: 'Sí, usar ese' }))

    expect(email).toHaveValue('maria@gmail.com')
  })

  it('lets the person see the password they typed', async () => {
    const user = openRegister()
    const password = screen.getByLabelText('Contraseña')

    await user.click(screen.getByRole('button', { name: 'Mostrar contraseña' }))

    expect(password).toHaveAttribute('type', 'text')
    // The button says what it will do next; its name changes, so it isn't also a "pressed" toggle
    expect(screen.getByRole('button', { name: 'Ocultar contraseña' })).not.toHaveAttribute('aria-pressed')
  })
})
