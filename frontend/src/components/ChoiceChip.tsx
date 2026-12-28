import type { ComponentProps, ReactNode } from 'react'

import { cn } from '@/lib/utils'

type Props = Omit<ComponentProps<'button'>, 'aria-pressed'> & {
  selected: boolean
  /** A small photo or initials, for a professional */
  avatar?: ReactNode
}

/**
 * One option among several: a professional, a duration, a category (docs/design/DESIGN.md §3).
 * 40 px high, the minimum for a finger. When chosen, a 2 px edge (one pixel less of padding,
 * so the text doesn't move) and aria-pressed, so a screen reader says it is chosen.
 */
export default function ChoiceChip({ selected, avatar, className, children, type = 'button', ...props }: Props) {
  return (
    <button
      type={type}
      aria-pressed={selected}
      className={cn(
        'inline-flex h-10 shrink-0 items-center gap-2 rounded-full border text-sm transition-colors duration-150 outline-none',
        'focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background',
        'disabled:pointer-events-none disabled:opacity-50',
        selected
          ? 'border-2 border-primary bg-accent px-[13px] font-semibold text-accent-foreground'
          : 'border-border-strong bg-card px-3.5 font-medium text-foreground hover:bg-muted',
        avatar ? (selected ? 'pl-[5px]' : 'pl-1.5') : '',
        className,
      )}
      {...props}
    >
      {avatar}
      {children}
    </button>
  )
}
