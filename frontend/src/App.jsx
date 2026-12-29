import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Navigate, useLocation } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { queryClient } from './lib/queryClient'
import { Toaster } from 'react-hot-toast'
import useAuthStore from './store/authStore'
import SessionGate from './components/SessionGate'

// Auth
import LoginPage from './pages/auth/LoginPage'
import RegisterPage from './pages/auth/RegisterPage'
import ForgotPasswordPage from './pages/auth/ForgotPasswordPage'
import ResetPasswordPage from './pages/auth/ResetPasswordPage'
import ConfirmEmailPage from './pages/auth/ConfirmEmailPage'

// Dashboard: its frame and its sections
import DashboardRoutes from './pages/dashboard/DashboardRoutes'

// Public
import BookingPage from './pages/public/BookingPage'
import InvitationPage from './pages/public/InvitationPage'
import { nextPage } from './lib/next'

// /dev/ui shows the design's base pieces. Only with npm run dev: in the build,
// import.meta.env.DEV is false, so this page and its code are left out.
const UiPage = import.meta.env.DEV ? lazy(() => import('./pages/dev/UiPage')) : null

function PrivateRoute({ children }) {
  const status = useAuthStore((state) => state.status)
  return <SessionGate>{status === 'in' ? children : <Navigate to="/login" />}</SessionGate>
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
          <Route path="/dashboard/*" element={<PrivateRoute><DashboardRoutes /></PrivateRoute>} />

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
