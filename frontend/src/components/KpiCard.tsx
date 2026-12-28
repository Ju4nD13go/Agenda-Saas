import type { ReactNode } from 'react'

import { cn } from '@/lib/utils'

type Props = {
  label: string
  value: ReactNode
  /** A line of context: "3 más que ayer" */
  note?: string
  /** The note is good news (shown in green) */
  good?: boolean
  className?: string
}

/** A number that matters, with what it means (docs/design/DESIGN.md §3, mockups/Agenda.dc.html). */
export default function KpiCard({ label, value, note, good = false, className }: Props) {
  return (
    <div className={cn('flex flex-col gap-1 rounded-[14px] border border-border bg-card px-4 py-3.5', className)}>
      <span className="text-[13px] text-muted-foreground">{label}</span>
      <span className="font-heading text-[26px] leading-tight font-extrabold tracking-[-0.02em] text-foreground">
        {value}
      </span>
      {note && (
        <span
          data-good={good ? 'true' : undefined}
          className={cn('text-[13px]', good ? 'font-medium text-status-completed-fg' : 'text-muted-foreground')}
        >
          {note}
        </span>
      )}
    </div>
  )
}
