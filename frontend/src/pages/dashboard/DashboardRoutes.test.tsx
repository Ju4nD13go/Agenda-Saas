import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import toast, { Toaster } from 'react-hot-toast'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { Business, Me } from '@/api/generated/model'
import { businessesMeRetrieve } from '@/api/generated/businesses/businesses'
import { useMe } from '@/hooks/useMe'
import { logOut } from '@/services/session'

import DashboardRoutes from './DashboardRoutes'

vi.mock('@/hooks/useMe', () => ({ useMe: vi.fn() }))
vi.mock('@/services/session', () => ({ logOut: vi.fn() }))
vi.mock('@/api/generated/businesses/businesses', () => ({ businessesMeRetrieve: vi.fn() }))
vi.mock('@/api/generated/users/users', () => ({ usersMeConfirmEmailResendCreate: vi.fn() }))
// The agenda and the team have their own design PRs: here only their title matters
vi.mock('./AgendaPage', () => ({ default: () => <h1>Agenda de hoy</h1> }))
vi.mock('./ProfessionalsPage', () => ({ default: () => <h1>Tu equipo</h1> }))

const OWNER: Me = {
  email: 'juan@gmail.com',
  full_name: 'Juan Díaz',
  email_verified: true,
  role: 'owner',
  business_name: 'Barbería La Esquina',
  professional_id: 1,
}
const STAFF: Me = { ...OWNER, email: 'pedro@gmail.com', full_name: 'Pedro Gómez', role: 'staff', professional_id: 2 }
const BUSINESS = { id: 1, name: 'Barbería La Esquina', slug: 'la-esquina', logo_url: '' } as Business
const LINK = `${window.location.origin}/book/la-esquina`

function signedInAs(me: Me | undefined) {
  vi.mocked(useMe).mockReturnValue({ data: me, isError: false, isLoading: !me, refetch: vi.fn() } as unknown as ReturnType<
    typeof useMe
  >)
}

function Where() {
  return <output data-testid="where">{useLocation().pathname}</output>
}

function openPanel(path = '/dashboard') {
  const user = userEvent.setup()
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const view = render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Toaster />
        <Routes>
          <Route path="/dashboard/*" element={<DashboardRoutes />} />
          <Route path="/login" element={<h1>Entrar</h1>} />
        </Routes>
        <Where />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  const part = (slot: string) => view.container.querySelector<HTMLElement>(`[data-slot="${slot}"]`)
  return { user, part }
}

const where = () => screen.getByTestId('where').textContent

function clipboard(writeText: (text: string) => Promise<void>) {
  const spy = vi.fn(writeText)
  Object.defineProperty(window.navigator, 'clipboard', { configurable: true, value: { writeText: spy } })
  return spy
}

beforeEach(() => {
  vi.mocked(businessesMeRetrieve).mockResolvedValue(BUSINESS)
})

afterEach(() => {
  vi.clearAllMocks()
  toast.remove() // the messages live outside React: one test's must not reach the next
  Reflect.deleteProperty(window.navigator, 'share')
})

describe('the panel menu', () => {
  it('shows the owner the 5 sections, with their addresses in Spanish, and marks where they are', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const sidebar = within(part('app-sidebar')!)

    const links = sidebar.getAllByRole('link').filter((a) => a.closest('nav'))
    expect(links.map((a) => [a.textContent, a.getAttribute('href')])).toEqual([
      ['Agenda', '/dashboard'],
      ['Servicios', '/dashboard/servicios'],
      ['Equipo', '/dashboard/equipo'],
      ['Reportes', '/dashboard/reportes'],
      ['Ajustes', '/dashboard/ajustes'],
    ])
    expect(sidebar.getByRole('link', { name: 'Agenda' })).toHaveAttribute('aria-current', 'page')

    await user.click(sidebar.getByRole('link', { name: 'Servicios' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Servicios' })).toBeInTheDocument()
    expect(sidebar.getByRole('link', { name: 'Servicios' })).toHaveAttribute('aria-current', 'page')
    expect(sidebar.getByRole('link', { name: 'Agenda' })).not.toHaveAttribute('aria-current')
  })

  it('gives the owner the same 5 sections in the bar at the bottom of the phone', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const tabs = within(part('mobile-tab-bar')!)

    expect(tabs.getAllByRole('link').map((a) => a.textContent)).toEqual([
      'Agenda',
      'Servicios',
      'Equipo',
      'Reportes',
      'Ajustes',
    ])
    await user.click(tabs.getByRole('link', { name: 'Equipo' }))

    expect(await screen.findByRole('heading', { level: 1, name: 'Tu equipo' })).toBeInTheDocument()
    expect(where()).toBe('/dashboard/equipo')
  })

  it('shows a professional only their agenda, without the bar of sections', () => {
    signedInAs(STAFF)
    const { part } = openPanel()

    const links = within(part('app-sidebar')!).getAllByRole('link').filter((a) => a.closest('nav'))
    expect(links.map((a) => a.textContent)).toEqual(['Mi agenda'])
    expect(part('mobile-tab-bar')).toBeNull()
  })

  it('sends a professional who types an owner section back to their agenda', async () => {
    signedInAs(STAFF)
    openPanel('/dashboard/reportes')

    expect(await screen.findByRole('heading', { level: 1, name: 'Agenda de hoy' })).toBeInTheDocument()
    expect(where()).toBe('/dashboard')
  })

  it('shows no menu until it knows who you are', () => {
    signedInAs(undefined)
    openPanel()

    expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
  })

  it.each([
    ['/dashboard/services', '/dashboard/servicios', 'Servicios'],
    ['/dashboard/professionals', '/dashboard/equipo', 'Tu equipo'],
    ['/dashboard/reports', '/dashboard/reportes', 'Reportes'],
    ['/dashboard/settings', '/dashboard/ajustes', 'Ajustes'],
  ])('takes the old address %s to %s', async (old, now, title) => {
    signedInAs(OWNER)
    openPanel(old)

    expect(await screen.findByRole('heading', { level: 1, name: title })).toBeInTheDocument()
    expect(where()).toBe(now)
  })
})

describe('the account menu', () => {
  it('says whose account it is, and signs out', async () => {
    signedInAs(OWNER)
    vi.mocked(logOut).mockResolvedValue(undefined)
    const { user, part } = openPanel()

    await user.click(within(part('app-sidebar')!).getByRole('button', { name: /Tu cuenta/ }))
    const menu = await screen.findByRole('menu')
    expect(within(menu).getByText('Juan Díaz')).toBeInTheDocument()
    expect(within(menu).getByText('juan@gmail.com')).toBeInTheDocument()

    await user.click(within(menu).getByRole('menuitem', { name: 'Cerrar sesión' }))

    expect(logOut).toHaveBeenCalledOnce()
    await waitFor(() => expect(where()).toBe('/login'))
  })

  it('says what to do when it can’t sign out', async () => {
    signedInAs(OWNER)
    vi.mocked(logOut).mockRejectedValue(new Error('Network Error'))
    const { user, part } = openPanel()

    await user.click(within(part('mobile-top-bar')!).getByRole('button', { name: /Tu cuenta/ }))
    await user.click(await screen.findByRole('menuitem', { name: 'Cerrar sesión' }))

    expect(
      await screen.findByText('No pudimos cerrar tu sesión. Revisa tu internet e inténtalo de nuevo.'),
    ).toBeInTheDocument()
    expect(where()).toBe('/dashboard')
  })

  it('lets someone without a business yet sign out too', async () => {
    signedInAs({ ...OWNER, role: null, business_name: null, professional_id: null })
    const { user, part } = openPanel()

    expect(screen.getByText('Tu cuenta todavía no está en un negocio')).toBeInTheDocument()
    expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
    await user.click(within(part('mobile-top-bar')!).getByRole('button', { name: /Tu cuenta/ }))
    expect(await screen.findByRole('menuitem', { name: 'Cerrar sesión' })).toBeInTheDocument()
  })
})

describe('the booking link', () => {
  it('copies the link of the business page', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const card = within(part('booking-link-card')!)
    expect(await card.findByText(LINK.replace(/^https?:\/\//, ''))).toBeInTheDocument()
    const writeText = clipboard(async () => {})

    await user.click(card.getByRole('button', { name: 'Copiar' }))

    expect(writeText).toHaveBeenCalledWith(LINK)
    expect(await screen.findByText('Copiamos tu link. Pégalo en WhatsApp o donde quieras.')).toBeInTheDocument()
  })

  it('selects the link to copy by hand when the browser doesn’t let us copy', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const card = within(part('booking-link-card')!)
    await card.findByText(LINK.replace(/^https?:\/\//, ''))
    clipboard(async () => Promise.reject(new Error('not allowed')))

    await user.click(card.getByRole('button', { name: 'Copiar' }))

    expect(await screen.findByText('No pudimos copiarlo. Selecciona el link y cópialo a mano.')).toBeInTheDocument()
    expect(window.getSelection()?.toString()).toBe(LINK.replace(/^https?:\/\//, ''))
  })

  it('opens the phone’s share menu with the link', async () => {
    signedInAs(OWNER)
    const share = vi.fn(async () => {})
    Object.defineProperty(window.navigator, 'share', { configurable: true, value: share })
    const { user, part } = openPanel()
    const top = within(part('mobile-top-bar')!)

    await user.click(await top.findByRole('button', { name: 'Compartir' }))

    expect(share).toHaveBeenCalledWith({
      title: 'Barbería La Esquina',
      text: 'Reserva tu cita en Barbería La Esquina:',
      url: LINK,
    })
  })

  it('copies the link when the phone has no share menu', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const share = await within(part('mobile-top-bar')!).findByRole('button', { name: 'Compartir' })
    const writeText = clipboard(async () => {})

    await user.click(share)

    expect(writeText).toHaveBeenCalledWith(LINK)
    expect(await screen.findByText('Copiamos tu link. Pégalo en WhatsApp o donde quieras.')).toBeInTheDocument()
  })

  it('says nothing when the person closes the share menu', async () => {
    signedInAs(OWNER)
    const share = vi.fn(async () => Promise.reject(new DOMException('Share canceled', 'AbortError')))
    Object.defineProperty(window.navigator, 'share', { configurable: true, value: share })
    const writeText = clipboard(async () => {})
    const { user, part } = openPanel()

    await user.click(await within(part('mobile-top-bar')!).findByRole('button', { name: 'Compartir' }))

    expect(share).toHaveBeenCalled()
    expect(writeText).not.toHaveBeenCalled()
    expect(screen.queryByText(/No pudimos/)).not.toBeInTheDocument()
  })

  it('shows the QR code, and Escape closes it and goes back to the button', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const open = await within(part('booking-link-card')!).findByRole('button', { name: 'Ver QR' })

    await user.click(open)

    const dialog = await screen.findByRole('dialog', { name: 'Tu código QR' })
    expect(within(dialog).getByRole('img', { name: 'Código QR de tu página de reservas' })).toBeInTheDocument()
    const field = within(dialog).getByRole('textbox', { name: 'Tu link de reservas' })
    expect(field).toHaveValue(LINK)
    // On a phone a selected text pops up its handles: only when there is a reason to copy by hand
    expect(field).not.toHaveFocus()

    await user.keyboard('{Escape}')

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(open).toHaveFocus()
  })

  it('shows the QR from the account menu on the phone, and gives the focus back', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const top = within(part('mobile-top-bar')!)
    await top.findByRole('button', { name: 'Compartir' })
    const account = top.getByRole('button', { name: 'Tu cuenta' })

    await user.click(account)
    await user.click(await screen.findByRole('menuitem', { name: 'Ver el QR de tu página' }))

    const dialog = await screen.findByRole('dialog', { name: 'Tu código QR' })
    expect(within(dialog).getByRole('img', { name: 'Código QR de tu página de reservas' })).toBeInTheDocument()
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(account).toHaveFocus()
    // The page still answers taps: no menu left the screen blocked
    expect(document.body.style.pointerEvents).not.toBe('none')
  })

  it('shows the link ready to copy by hand when the phone can neither share nor copy', async () => {
    signedInAs(OWNER)
    const { user, part } = openPanel()
    const share = await within(part('mobile-top-bar')!).findByRole('button', { name: 'Compartir' })
    clipboard(async () => Promise.reject(new Error('not allowed')))

    await user.click(share)

    const dialog = await screen.findByRole('dialog', { name: 'Tu código QR' })
    const field = within(dialog).getByRole<HTMLInputElement>('textbox', { name: 'Tu link de reservas' })
    await waitFor(() => expect(field).toHaveFocus())
    expect([field.selectionStart, field.selectionEnd]).toEqual([0, LINK.length])
    expect(screen.getAllByText('No pudimos copiarlo. Selecciona el link y cópialo a mano.')).toHaveLength(1)
  })

  it('does nothing more on a second tap while the share menu is open', async () => {
    signedInAs(OWNER)
    let close = () => {}
    const share = vi.fn(() => new Promise<void>((resolve) => (close = resolve)))
    Object.defineProperty(window.navigator, 'share', { configurable: true, value: share })
    const { user, part } = openPanel()
    const button = await within(part('mobile-top-bar')!).findByRole('button', { name: 'Compartir' })

    await user.click(button)
    expect(button).toBeDisabled()
    close()

    await waitFor(() => expect(button).toBeEnabled())
    expect(share).toHaveBeenCalledOnce()
  })
})
