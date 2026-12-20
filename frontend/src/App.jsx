import { useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClientProvider } from '@tanstack/react-query'
import { queryClient } from './lib/queryClient'
import { Toaster } from 'react-hot-toast'
import useAuthStore from './store/authStore'
import { startSession } from './services/session'
import { Button } from './components/ui/button'

// Auth
import LoginPage from './pages/auth/LoginPage'
import RegisterPage from './pages/auth/RegisterPage'

// Dashboard
import DashboardLayout from './components/layout/DashboardLayout'
import AgendaPage from './pages/dashboard/AgendaPage'
import ServicesPage from './pages/dashboard/ServicesPage'
import ProfessionalsPage from './pages/dashboard/ProfessionalsPage'
import ReportsPage from './pages/dashboard/ReportsPage'
import SettingsPage from './pages/dashboard/SettingsPage'

// Public
import BookingPage from './pages/public/BookingPage'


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

function PublicRoute({ children }) {
  const status = useAuthStore((state) => state.status)
  return <SessionGate>{status === 'in' ? <Navigate to="/dashboard" /> : children}</SessionGate>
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

          {/* Rutas privadas */}
          <Route path="/dashboard" element={<PrivateRoute><DashboardLayout /></PrivateRoute>}>
            <Route index element={<AgendaPage />} />
            <Route path="services" element={<ServicesPage />} />
            <Route path="professionals" element={<ProfessionalsPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="settings" element={<SettingsPage />} />
          </Route>

          {/* Redireccion raiz */}
          <Route path="/" element={<Navigate to="/dashboard" />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
