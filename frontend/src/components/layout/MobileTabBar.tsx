import { NavLink } from 'react-router-dom'

import { cn } from '@/lib/utils'

import type { Section } from './sections'

// The 5 sections at the bottom of the phone (below 768 px), where the thumb reaches.
// DESIGN.md: MobileTabBar. The "+" for a new appointment comes with the agenda (design PR 6).
export default function MobileTabBar({ sections }: { sections: Section[] }) {
  return (
    <nav
      data-slot="mobile-tab-bar"
      aria-label="Menú principal"
      // pb: the bottom edge of the iPhone (home bar) never covers a tab
      className="fixed inset-x-0 bottom-0 z-30 flex border-t border-border bg-card px-2 pt-1.5 pb-[max(env(safe-area-inset-bottom),0.5rem)] md:hidden"
    >
      {sections.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            cn(
              'group flex min-h-11 min-w-0 flex-1 flex-col items-center gap-[3px] rounded-lg py-1 text-[11.5px] font-semibold outline-none focus-visible:ring-2 focus-visible:ring-ring',
              isActive ? 'text-accent-foreground' : 'text-muted-foreground',
            )
          }
        >
          {/* The pill behind the icon marks where you are without relying on color alone */}
          <span className="flex h-7 w-12 items-center justify-center rounded-full group-aria-[current=page]:bg-accent">
            <Icon aria-hidden="true" className="size-[22px]" />
          </span>
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
