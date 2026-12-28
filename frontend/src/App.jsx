import { lazy, Suspense, useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { queryClient } from './lib/queryClient'
import { Toaster } from 'react-hot-toast'
import useAuthStore from './store/authStore'
import { startSession } from './services/session'
import { Button } from './components/ui/button'

// Auth
import LoginPage from './pages/auth/LoginPage'
import RegisterPage from './pages/auth/RegisterPage'
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage'
import ResetPasswordPage from './pages/auth/ResetPasswordPage'
import ConfirmEmailPage from './pages/auth/ConfirmEmailPage'

// Dashboard
import DashboardLayout from './components/layout/DashboardLayout'
import AgendaPage from './pages/dashboard/AgendaPage'
import ServicesPage from './pages/dashboard/ServicesPage'
import ProfessionalsPage from './pages/dashboard/ProfessionalsPage'
import ReportsPage from './pages/dashboard/ReportsPage'
import SettingsPage from './pages/dashboard/SettingsPage'

// Public
import BookingPage from './pages/public/BookingPage'
import { useMe } from './hooks/useMe'
import InvitationPage from './pages/public/InvitationPage'
import { nextPage } from './lib/next'

// /dev/ui shows the design's base pieces. Only with npm run dev: in the build,
// import.meta.env.DEV is false, so this page and its code are left out.
const UiPage = import.meta.env.DEV ? lazy(() => import('./pages/dev/UiPage')) : null


function SessionGate({ children }) {
  const status = useAuthStore((state) => state.status)
  useEffect(() => {
    if (status === 'idle') startSession()
  }, [status])
  if (status === 'idle' || status === 'checking') {
    return (
      <div className="min-h-screen flex items-center justify-center text-gray-500" role="status">
        Cargando...
      </div>
    )
  }
  if (status === 'offline') {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 p-6 text-center">
        <p className="text-gray-700">
          No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.
        </p>
        <Button onClick={startSession}>Intentar de nuevo</Button>
      </div>
    )
  }
  return children
}

function PrivateRoute({ children }) {
  const status = useAuthStore((state) => state.status)
  return <SessionGate>{status === 'in' ? children : <Navigate to="/login" />}</SessionGate>
}

// Pages only the owner uses; a professional who opens one goes back to their agenda
function OwnerRoute({ children }) {
  const { data: me, isLoading } = useMe()
  if (isLoading) return null
  return me?.role === 'owner' ? children : <Navigate to="/dashboard" replace />
}

function PublicRoute({ children }) {
  const status = useAuthStore((state) => state.status)
  const { search } = useLocation()
  return <SessionGate>{status === 'in' ? <Navigate to={nextPage(search)} /> : children}</SessionGate>
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Toaster position="top-right" />
        <Routes>
          {/* Rutas públicas */}
          <Route path="/login" element={<PublicRoute><LoginPage /></PublicRoute>} />
          <Route path="/register" element={<PublicRoute><RegisterPage /></PublicRoute>} />
          <Route path="/book/:slug" element={<BookingPage />} />
          <Route path="/invitacion/:token" element={<SessionGate><InvitationPage /></SessionGate>} />
          {/* Links we email: they work with or without a session open */}
          <Route path="/recuperar-clave" element={<ForgotPasswordPage />} />
          <Route path="/recuperar-clave/nueva" element={<ResetPasswordPage />} />
          <Route path="/confirmar-correo/:token" element={<SessionGate><ConfirmEmailPage /></SessionGate>} />

          {/* Rutas privadas */}
          <Route path="/dashboard" element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
            <Route index element={<AgendaPage />} />
            <Route path="services" element={<OwnerRoute><ServicesPage /></OwnerRoute>} />
            <Route path="professionals" element={<OwnerRoute><ProfessionalsPage /></OwnerRoute>} />
            <Route path="reports" element={<OwnerRoute><ReportsPage /></OwnerRoute>} />
            <Route path="settings" element={<OwnerRoute><SettingsPage /></OwnerRoute>} />
          </Route>

          {UiPage && (
            <Route path="/dev/ui" element={<Suspense fallback={null}><UiPage /></Suspense>} />
          )}

          {/* Redireccion raiz */}
          <Route path="/" element={<Navigate to="/dashboard" />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
