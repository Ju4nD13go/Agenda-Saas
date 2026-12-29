import { useEffect, useRef, useState, type ComponentProps } from 'react'

import { cn } from '@/lib/utils'

import { Input } from './ui/input'

// A password field with "Mostrar": on a phone it is easy to mistype a letter you can't see.
// The button says what it will do next ("Mostrar contraseña" / "Ocultar contraseña").
export default function PasswordInput({ id, className, ref, ...props }: ComponentProps<'input'>) {
  const [visible, setVisible] = useState(false)
  const field = useRef<HTMLInputElement | null>(null)

  // Hidden again when the form is sent: a browser can keep what a text field sent
  // and suggest it later, on a phone or computer the whole business shares
  useEffect(() => {
    const form = field.current?.form
    if (!form) return
    const hide = () => setVisible(false)
    form.addEventListener('submit', hide)
    return () => form.removeEventListener('submit', hide)
  }, [])

  return (
    <div className="relative">
      <Input
        id={id}
        className={cn('pr-24', className)}
        {...props}
        ref={(element) => {
          field.current = element
          if (typeof ref === 'function') ref(element)
          else if (ref) ref.current = element
        }}
        // After the props, so no screen can turn it into a plain text field by mistake
        type={visible ? 'text' : 'password'}
        // While shown, the phone keyboard must not add a capital letter or "correct" it
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
      />
      <button
        type="button"
        aria-controls={id}
        // It contains the word on the button, so whoever says "Mostrar" to their phone can tap it
        aria-label={visible ? 'Ocultar contraseña' : 'Mostrar contraseña'}
        onClick={() => setVisible(!visible)}
        // The cursor stays in the field, so the phone keyboard does not close
        onMouseDown={(event) => event.preventDefault()}
        className="absolute inset-y-0 right-0 flex min-w-11 items-center justify-center rounded-r-lg px-3.5 text-sm font-semibold text-primary outline-none hover:text-primary-hover focus-visible:ring-2 focus-visible:ring-ring"
      >
        {visible ? 'Ocultar' : 'Mostrar'}
      </button>
    </div>
  )
}
