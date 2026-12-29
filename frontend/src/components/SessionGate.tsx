import { useEffect, type ReactNode } from 'react'

import AppLogo from '@/components/AppLogo'
import { Button } from '@/components/ui/button'
import { startSession } from '@/services/session'
import useAuthStore from '@/store/authStore'

// The first thing anyone sees when opening the app: it finds out whether there is a
// session before showing a page that depends on it.
export default function SessionGate({ children }: { children: ReactNode }) {
  const status = useAuthStore((state) => state.status)

  useEffect(() => {
    if (status === 'idle') startSession()
  }, [status])

  if (status === 'idle' || status === 'checking') {
    return (
      <Screen>
        <p role="status" className="text-muted-foreground">
          Cargando…
        </p>
      </Screen>
    )
  }

  if (status === 'offline') {
    return (
      <Screen>
        <div role="alert" className="max-w-sm space-y-1">
          <h1 className="font-heading text-xl font-bold tracking-[-0.01em]">No pudimos conectarnos</h1>
          <p className="text-muted-foreground">Revisa tu internet e inténtalo de nuevo.</p>
        </div>
        <Button size="lg" onClick={() => startSession()}>
          Intentar de nuevo
        </Button>
      </Screen>
    )
  }

  return children
}

function Screen({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-svh flex-col items-center justify-center gap-6 bg-background p-6 text-center">
      <AppLogo />
      {children}
    </main>
  )
}
