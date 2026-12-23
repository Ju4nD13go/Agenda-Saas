import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import { Calendar, Scissors, Users, BarChart2, Settings, LogOut, Menu, X } from 'lucide-react'
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import api from '../../services/api'
import { logOut } from '../../services/session'
import { useMe } from '../../hooks/useMe'
import { suggestEmail } from '../../lib/emailSuggestion'
import ChangeEmailForm from '../ChangeEmailForm'
import { Button } from '../ui/button'
import { Separator } from '../ui/separator'

const ownerItems = [
  { to: '/dashboard', label: 'Agenda', icon: Calendar, end: true },
  { to: '/dashboard/services', label: 'Servicios', icon: Scissors },
  { to: '/dashboard/professionals', label: 'Profesionales', icon: Users },
  { to: '/dashboard/reports', label: 'Reportes', icon: BarChart2 },
  { to: '/dashboard/settings', label: 'Configuración', icon: Settings },
]

// A professional only manages their own agenda
const staffItems = [{ to: '/dashboard', label: 'Mi agenda', icon: Calendar, end: true }]

export default function DashboardLayout() {
  const navigate = useNavigate()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const { data: me, isError, refetch } = useMe()
  // Nothing until the role is known, so an owner never sees the short menu flash by
  const navItems = !me ? [] : me.role === 'owner' ? ownerItems : staffItems

  const handleLogout = async () => {
    try {
      await logOut()
      navigate('/login')
    } catch {
      toast.error('No pudimos cerrar tu sesión. Revisa tu internet e inténtalo de nuevo.')
    }
  }

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <aside className={`
        fixed inset-y-0 left-0 z-50 w-64 bg-white border-r flex flex-col
        transform transition-transform duration-200
        ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
        md:relative md:translate-x-0
      `}>
        <div className="p-6">
          <h1 className="text-xl font-semibold text-gray-900">Agenda SaaS</h1>
          <p className="text-sm text-gray-500 mt-1">{me?.business_name ?? 'Panel de gestión'}</p>
        </div>
        <Separator />
        <nav className="flex-1 p-4 space-y-1">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? 'bg-blue-50 text-blue-700 font-medium'
                    : 'text-gray-600 hover:bg-gray-100'
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
        <Separator />
        <div className="p-4">
          <Button
            variant="ghost"
            className="w-full justify-start gap-3 text-red-600 hover:text-red-700 hover:bg-red-50"
            onClick={handleLogout}
          >
            <LogOut size={18} />
            Cerrar sesión
          </Button>
        </div>
      </aside>

      {/* Overlay mobile */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top bar mobile */}
        <header className="md:hidden flex items-center gap-4 px-4 py-3 bg-white border-b">
          <Button
            variant="ghost"
            size="icon"
            aria-label={sidebarOpen ? 'Cerrar menú' : 'Abrir menú'}
            onClick={() => setSidebarOpen(!sidebarOpen)}
          >
            {sidebarOpen ? <X size={20} /> : <Menu size={20} />}
          </Button>
          <h1 className="font-semibold">Agenda SaaS</h1>
        </header>

        {/* Page content */}
        <main className="flex-1 overflow-auto p-6">
          {/* key: a corrected email starts the reminder over ("Enviarme…" usable again) */}
          {me?.email_verified === false && <EmailReminder key={me.email} email={me.email} />}
          <AccountState me={me} isError={isError} retry={refetch} />
        </main>
      </div>
    </div>
  )
}

// What the main area shows: the page once we know who you are, or a clear message otherwise
function AccountState({ me, isError, retry }) {
  if (isError) {
    return (
      <div className="max-w-sm space-y-3" role="alert">
        <p className="text-gray-700">No pudimos cargar tu cuenta. Revisa tu internet e inténtalo de nuevo.</p>
        <Button onClick={() => retry()}>Intentar de nuevo</Button>
      </div>
    )
  }
  if (!me) return <p className="text-gray-500">Cargando…</p>
  if (!me.role) {
    return (
      <div className="max-w-sm space-y-2">
        <h2 className="text-lg font-semibold text-gray-900">Tu cuenta todavía no está en un negocio</h2>
        <p className="text-gray-600">
          Si trabajas en un negocio, pídele al dueño que te agregue con este correo: <strong>{me.email}</strong>
        </p>
      </div>
    )
  }
  return <Outlet />
}

// Until the email is confirmed: a friendly reminder, nothing is blocked. A mistyped email
// never gets the link, so this is where the person notices and fixes it.
function EmailReminder({ email }) {
  const [fixing, setFixing] = useState(false)
  const suggestion = suggestEmail(email)
  const resend = useMutation({
    mutationFn: () => api.post('/users/me/confirm-email/resend/'),
    onSuccess: () =>
      toast.success(`Te enviamos el correo a ${email}. Si no lo ves, mira en la carpeta de spam.`),
    onError: (error) =>
      toast.error(
        !error.response
          ? 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
          : error.response.status === 429
            ? 'Ya te enviamos varios correos. Espera un rato y revisa también la carpeta de spam.'
            : 'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.'
      ),
  })

  return (
    <section
      aria-label="Confirma tu correo"
      className="mb-6 max-w-2xl space-y-3 rounded-lg border border-amber-300 bg-amber-50 p-4 text-amber-900"
    >
      <p>
        <strong>Confirma tu correo</strong> para recibir los avisos de tus citas y recuperar tu
        contraseña. Te escribimos a <strong className="break-words">{email}</strong>.
      </p>
      {fixing ? (
        <ChangeEmailForm
          initialEmail={suggestion ?? email}
          onDone={(data) => {
            setFixing(false)
            toast.success(data.message)
          }}
          onCancel={() => setFixing(false)}
        />
      ) : (
        <>
          {/* A likely typo: fixing it comes first, sending again would go to the wrong inbox */}
          {suggestion && (
            <p>
              ¿Quisiste decir <strong className="break-words">{suggestion}</strong>?
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            {suggestion && (
              <Button className="min-h-11" onClick={() => setFixing(true)}>
                Sí, corregirlo
              </Button>
            )}
            <Button
              variant={suggestion ? 'ghost' : 'outline'}
              className={suggestion ? 'min-h-11' : 'min-h-11 bg-white'}
              onClick={() => resend.mutate()}
              disabled={resend.isPending || resend.isSuccess}
            >
              {resend.isPending
                ? 'Enviando…'
                : resend.isSuccess
                  ? 'Enviado, revisa tu correo'
                  : 'Enviarme el correo otra vez'}
            </Button>
            {!suggestion && (
              <Button variant="outline" className="min-h-11 bg-white" onClick={() => setFixing(true)}>
                Corregir mi correo
              </Button>
            )}
          </div>
        </>
      )}
    </section>
  )
}
