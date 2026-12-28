import { NavLink } from 'react-router-dom'

import AppLogo from '@/components/AppLogo'
import { useBusiness } from '@/hooks/useBusiness'
import { useMe } from '@/hooks/useMe'
import { cn } from '@/lib/utils'

import AccountMenu from './AccountMenu'
import BookingLinkCard from './BookingLinkCard'
import { sectionsFor } from './sections'

// The menu on the left, from 768 px (tablet and computer). DESIGN.md: AppSidebar.
export default function AppSidebar() {
  const { data: me } = useMe()
  const { data: business } = useBusiness()
  const sections = sectionsFor(me)

  return (
    <aside
      data-slot="app-sidebar"
      className="sticky top-0 hidden h-dvh w-[232px] shrink-0 flex-col gap-[22px] overflow-y-auto border-r border-sidebar-border bg-sidebar px-4 py-[22px] text-sidebar-foreground md:flex"
    >
      <AppLogo className="px-2 text-foreground" />
      {me && <AccountMenu me={me} business={business} variant="sidebar" />}
      {sections.length > 0 && (
        <nav aria-label="Menú principal" className="flex flex-col gap-0.5">
          {sections.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  'flex h-11 items-center gap-3 rounded-[10px] px-3 text-[15px] transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring',
                  isActive
                    ? 'bg-sidebar-accent font-semibold text-sidebar-accent-foreground'
                    : 'font-medium hover:bg-muted',
                )
              }
            >
              <Icon aria-hidden="true" className="size-[18px] shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>
      )}
      {me?.role && <BookingLinkCard className="mt-auto" />}
    </aside>
  )
}
