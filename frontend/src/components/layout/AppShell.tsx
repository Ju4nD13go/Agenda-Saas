import { Outlet } from 'react-router-dom'

import type { Me } from '@/api/generated/model'
import { Button } from '@/components/ui/button'
import { useMe } from '@/hooks/useMe'
import { cn } from '@/lib/utils'

import AppSidebar from './AppSidebar'
import EmailReminder from './EmailReminder'
import MobileTabBar from './MobileTabBar'
import MobileTopBar from './MobileTopBar'
import { sectionsFor } from './sections'

// The frame of the panel: the sidebar on a computer, the top bar and the tab bar on a phone,
// and the page in the middle. DESIGN.md, design PR 2.
export default function AppShell() {
  const { data: me, isError, refetch } = useMe()
  const sections = sectionsFor(me)
  // A bar with a single tab helps nobody: a professional only has their agenda
  const tabBar = sections.length > 1

  return (
    <div className="min-h-dvh bg-background md:flex">
      {/* The first Tab goes here: whoever uses the keyboard skips the menu */}
      <a
        href="#contenido"
        onClick={(event) => {
          event.preventDefault()
          document.getElementById('contenido')?.focus()
        }}
        className="sr-only z-50 rounded-lg bg-card px-4 py-3 font-semibold text-foreground shadow-md focus:not-sr-only focus:fixed focus:top-3 focus:left-3"
      >
        Saltar al contenido
      </a>
      <AppSidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <MobileTopBar />
        <main
          id="contenido"
          tabIndex={-1}
          className={cn(
            'flex-1 px-5 pt-5 outline-none md:px-8 md:pt-6 md:pb-8',
            // Room at the bottom so the tab bar never covers the end of the page
            tabBar ? 'pb-[calc(env(safe-area-inset-bottom)+6rem)]' : 'pb-8',
          )}
        >
          {/* key: a corrected email starts the reminder over ("Enviarme…" usable again) */}
          {me?.email_verified === false && <EmailReminder key={me.email} email={me.email} />}
          <AccountState me={me} isError={isError} retry={() => refetch()} />
        </main>
      </div>
      {tabBar && <MobileTabBar sections={sections} />}
    </div>
  )
}

// What the page area shows: the page once we know who you are, or a clear message otherwise
function AccountState({ me, isError, retry }: { me: Me | undefined; isError: boolean; retry: () => void }) {
  if (isError) {
    return (
      <div className="max-w-sm space-y-3" role="alert">
        <p>No pudimos cargar tu cuenta. Revisa tu internet e inténtalo de nuevo.</p>
        <Button onClick={retry}>Intentar de nuevo</Button>
      </div>
    )
  }
  if (!me) {
    return (
      <p role="status" className="text-muted-foreground">
        Cargando…
      </p>
    )
  }
  if (!me.role) {
    return (
      <div className="max-w-sm space-y-2">
        <h1 className="font-heading text-[22px] font-extrabold tracking-[-0.02em]">
          Tu cuenta todavía no está en un negocio
        </h1>
        <p className="text-muted-foreground">
          Si trabajas en un negocio, pídele al dueño que te agregue con este correo:{' '}
          <strong className="break-words text-foreground">{me.email}</strong>
        </p>
      </div>
    )
  }
  return <Outlet />
}
