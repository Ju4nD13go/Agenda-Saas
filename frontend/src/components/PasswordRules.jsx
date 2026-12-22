import { Check, Circle } from 'lucide-react'

import { passwordRules } from '../lib/passwordRules'

/** The checklist under a new-password field; ticks each rule as the person types. */
export default function PasswordRules({ id, password }) {
  return (
    <div id={id} className="space-y-1 text-sm text-gray-600">
      <p>Tu contraseña debe cumplir esto:</p>
      <ul className="space-y-1">
        {passwordRules.map(({ label, test }) => {
          const met = test(password)
          const Icon = met ? Check : Circle
          return (
            <li key={label} className={`flex items-center gap-2 ${met ? 'text-green-700' : ''}`}>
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
