import { CircleAlert } from 'lucide-react'
import type { ReactNode } from 'react'

// A problem with the whole form (wrong password, no internet). It stays written until the
// next try, so the person has time to read what to do; a screen reader says it right away.
export default function FormProblem({ children }: { children: ReactNode }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-2.5 rounded-xl border border-status-cancelled/40 bg-status-cancelled-bg px-3.5 py-3 text-[0.9375rem] text-status-cancelled-fg"
    >
      <CircleAlert aria-hidden="true" className="mt-0.5 size-[18px] shrink-0" />
      <p>{children}</p>
    </div>
  )
}
