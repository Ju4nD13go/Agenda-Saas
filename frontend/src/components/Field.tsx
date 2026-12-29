import { CircleAlert } from 'lucide-react'
import { Slot } from 'radix-ui'
import { useId, type ReactElement } from 'react'

import { cn } from '@/lib/utils'

type Props = {
  label: string
  /** What we expect, said before the person makes a mistake */
  help?: string
  /** What went wrong and how to fix it, with an example: "Te faltan 4 números. El celular tiene 10, como 300 123 4567." */
  error?: string
  /** Give the id here, not to the field inside */
  id?: string
  /** The id of something else that explains the field, read after the help (the rules of a password) */
  describedBy?: string
  className?: string
  /** One field: <Input {...register('phone')} />, a <select>… */
  children: ReactElement
}

/**
 * A form field: label on top, the field, help and error below (docs/design/DESIGN.md §3).
 * It ties them together (id, aria-describedby, aria-invalid), so a screen reader says
 * the label, the help and the error when the person lands on the field.
 */
export default function Field({ label, help, error, id, describedBy, className, children }: Props) {
  const generated = useId()
  const fieldId = id ?? generated
  const helpId = help ? `${fieldId}-help` : undefined
  const errorId = error ? `${fieldId}-error` : undefined
  const description = [helpId, describedBy, errorId].filter(Boolean).join(' ') || undefined

  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label htmlFor={fieldId} className="text-[13px] font-semibold text-foreground">
        {label}
      </label>
      <Slot.Root id={fieldId} aria-describedby={description} aria-invalid={error ? true : undefined}>
        {children}
      </Slot.Root>
      {help && (
        <p id={helpId} className="text-[13px] text-muted-foreground">
          {help}
        </p>
      )}
      {/* Always there, so a screen reader says the error the moment it appears, without interrupting */}
      <div aria-live="polite">
        {error && (
          <p id={errorId} className="flex items-start gap-1.5 text-sm font-medium text-error">
            <CircleAlert aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
            {error}
          </p>
        )}
      </div>
    </div>
  )
}
