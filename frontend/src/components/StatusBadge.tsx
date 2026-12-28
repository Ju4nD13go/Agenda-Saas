import type { StatusEnum } from '@/api/generated/model'
import { cn } from '@/lib/utils'

// docs/design/DESIGN.md §2.2: always words and color, never only color.
// Typed with the API's states, so a new state on the backend asks for its label here.
const LOOKS: Record<StatusEnum, { label: string; className: string }> = {
  confirmed: { label: 'Confirmada', className: 'bg-status-confirmed-bg text-status-confirmed-fg' },
  pending: { label: 'Pendiente', className: 'bg-status-pending-bg text-status-pending-fg' },
  completed: { label: 'Atendida', className: 'bg-status-completed-bg text-status-completed-fg' },
  no_show: { label: 'No llegó', className: 'bg-status-noshow-bg text-status-noshow-fg' },
  cancelled: { label: 'Cancelada', className: 'bg-status-cancelled-bg text-status-cancelled-fg' },
}

type Props = {
  // A state this screen doesn't know yet still shows, in Spanish, instead of breaking
  status: StatusEnum | (string & {})
  className?: string
}

export default function StatusBadge({ status, className }: Props) {
  const look = Object.hasOwn(LOOKS, status)
    ? LOOKS[status as StatusEnum]
    : { label: 'Otro estado', className: 'bg-muted text-foreground' }

  return (
    <span
      data-status={status}
      className={cn(
        'inline-flex w-fit items-center rounded-full px-3 py-[5px] text-[13px] leading-4 font-semibold whitespace-nowrap',
        look.className,
        className,
      )}
    >
      {look.label}
    </span>
  )
}
