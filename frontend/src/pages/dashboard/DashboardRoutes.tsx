import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'

import AppShell from '@/components/layout/AppShell'
import { useMe } from '@/hooks/useMe'

import AgendaPage from './AgendaPage'
import ProfessionalsPage from './ProfessionalsPage'
import ReportsPage from './ReportsPage'
import ServicesPage from './ServicesPage'
import SettingsPage from './SettingsPage'

// Pages only the owner uses; a professional who opens one goes back to their agenda
function OwnerRoute({ children }: { children: ReactNode }) {
  const { data: me, isLoading } = useMe()
  if (isLoading) return null
  return me?.role === 'owner' ? children : <Navigate to="/dashboard" replace />
}

// The addresses of the panel, in Spanish like the menu. Everything under /dashboard/.
export default function DashboardRoutes() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route index element={<AgendaPage />} />
        <Route path="servicios" element={<OwnerRoute><ServicesPage /></OwnerRoute>} />
        <Route path="equipo" element={<OwnerRoute><ProfessionalsPage /></OwnerRoute>} />
        <Route path="reportes" element={<OwnerRoute><ReportsPage /></OwnerRoute>} />
        <Route path="ajustes" element={<OwnerRoute><SettingsPage /></OwnerRoute>} />
        {/* The old addresses (in English), for whoever saved them */}
        <Route path="services" element={<Navigate to="/dashboard/servicios" replace />} />
        <Route path="professionals" element={<Navigate to="/dashboard/equipo" replace />} />
        <Route path="reports" element={<Navigate to="/dashboard/reportes" replace />} />
        <Route path="settings" element={<Navigate to="/dashboard/ajustes" replace />} />
        {/* A mistyped address goes to the agenda instead of an empty page */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Route>
    </Routes>
  )
}
