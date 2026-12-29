import { CalendarCheck } from 'lucide-react'

import { cn } from '@/lib/utils'

type AppLogoProps = {
  className?: string
  withName?: boolean
  // On the green panel: a white mark and white letters
  onPrimary?: boolean
}

// The app's mark and name. "agenda" is a working name (DESIGN.md): change it here only.
export default function AppLogo({ className, withName = true, onPrimary = false }: AppLogoProps) {
  return (
    <span className={cn('flex items-center gap-2.5', className)}>
      <span
        className={cn(
          'flex size-[34px] shrink-0 items-center justify-center rounded-[10px]',
          onPrimary ? 'bg-primary-foreground text-primary' : 'bg-primary text-primary-foreground',
        )}
      >
        <CalendarCheck aria-hidden="true" className="size-[18px]" />
      </span>
      {withName && (
        <span
          className={cn(
            'font-heading text-xl font-extrabold tracking-[-0.02em]',
            onPrimary && 'text-primary-foreground',
          )}
        >
          agenda
        </span>
      )}
    </span>
  )
}
