import { Check, Circle } from 'lucide-react'

import { passwordRules } from '@/lib/passwordRules'
import { cn } from '@/lib/utils'

/** The checklist under a new-password field; ticks each rule as the person types. */
export default function PasswordRules({ id, password }: { id?: string; password: string }) {
  return (
    <div id={id} className="space-y-1 text-[13px] text-muted-foreground">
      <p>Tu contraseña debe cumplir esto:</p>
      <ul className="space-y-1">
        {passwordRules.map(({ label, test }) => {
          const met = test(password)
          const Icon = met ? Check : Circle
          return (
            <li key={label} className={cn('flex items-center gap-2', met && 'font-medium text-status-completed-fg')}>
              <Icon className="size-4 shrink-0" aria-hidden="true" />
              <span>
                {label}
                <span className="sr-only">{met ? ' (cumplido)' : ' (pendiente)'}</span>
              </span>
            </li>
          )
        })}
      </ul>
      <p>Evita contraseñas muy comunes, como 12345678, o parecidas a tu nombre.</p>
    </div>
  )
}
