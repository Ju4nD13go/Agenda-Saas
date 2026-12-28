import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

type EmptyStateProps = {
  icon: LucideIcon
  title: string
  // One or two sentences: what will be here and why it matters
  children?: ReactNode
  // The next step ("Agrega tu primer servicio"), so the page is never a dead end
  action?: ReactNode
  className?: string
}

// What a list shows while it has nothing in it
export default function EmptyState({ icon: Icon, title, children, action, className }: EmptyStateProps) {
  return (
    <section
      className={cn(
        'flex flex-col items-center gap-3 rounded-2xl border border-border bg-card px-6 py-10 text-center',
        className,
      )}
    >
      <span className="flex size-14 items-center justify-center rounded-2xl bg-accent text-accent-foreground">
        <Icon className="size-7" aria-hidden="true" />
      </span>
      <h2 className="font-heading text-lg font-bold">{title}</h2>
      {children && <p className="max-w-sm text-muted-foreground">{children}</p>}
      {action && <div className="mt-2">{action}</div>}
    </section>
  )
}
