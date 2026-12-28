import { Calendar, ChartColumn, Scissors, Settings, Users, type LucideIcon } from 'lucide-react'

import type { Me } from '@/api/generated/model'

export type Section = { to: string; label: string; icon: LucideIcon; end?: boolean }

// The 5 sections of the panel, in the order of the sidebar and of the bar at the bottom of the phone
const OWNER: Section[] = [
  { to: '/dashboard', label: 'Agenda', icon: Calendar, end: true },
  { to: '/dashboard/servicios', label: 'Servicios', icon: Scissors },
  { to: '/dashboard/equipo', label: 'Equipo', icon: Users },
  { to: '/dashboard/reportes', label: 'Reportes', icon: ChartColumn },
  { to: '/dashboard/ajustes', label: 'Ajustes', icon: Settings },
]

// A professional only manages their own agenda
const STAFF: Section[] = [{ to: '/dashboard', label: 'Mi agenda', icon: Calendar, end: true }]

// Nothing until the role is known, so an owner never sees the short menu flash by
export function sectionsFor(me: Me | undefined): Section[] {
  if (!me?.role) return []
  return me.role === 'owner' ? OWNER : STAFF
}

export const ROLE_NAMES: Record<string, string> = { owner: 'Dueño', staff: 'Profesional' }

// "Barbería La Esquina" → "BL"; "Juan Díaz" → "JD"
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  return words
    .slice(0, 2)
    .map((word) => word[0])
    .join('')
    .toUpperCase()
}
