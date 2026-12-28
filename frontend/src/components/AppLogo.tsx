import { CalendarCheck } from 'lucide-react'

import { cn } from '@/lib/utils'

// The app's mark and name. "agenda" is a working name (DESIGN.md): change it here only.
export default function AppLogo({ className, withName = true }: { className?: string; withName?: boolean }) {
  return (
    <span className={cn('flex items-center gap-2.5', className)}>
      <span className="flex size-[34px] shrink-0 items-center justify-center rounded-[10px] bg-primary text-primary-foreground">
        <CalendarCheck aria-hidden="true" className="size-[18px]" />
      </span>
      {withName && <span className="font-heading text-xl font-extrabold tracking-[-0.02em]">agenda</span>}
    </span>
  )
}
