import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import toast from 'react-hot-toast'
import { Link, useNavigate } from 'react-router-dom'
import { z } from 'zod'

import { usersRegisterCreate } from '@/api/generated/users/users'
import AuthLayout from '@/components/auth/AuthLayout'
import EmailSuggestion from '@/components/EmailSuggestion'
import Field from '@/components/Field'
import FormProblem from '@/components/FormProblem'
import PasswordInput from '@/components/PasswordInput'
import PasswordRules from '@/components/PasswordRules'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { splitName } from '@/lib/names'
import { meetsPasswordRules } from '@/lib/passwordRules'
import { NO_CONNECTION, OUR_SIDE, statusOf } from '@/lib/problems'
import { logIn } from '@/services/session'

const schema = z.object({
  name: z
    .string()
    .trim()
    .min(2, 'Escribe tu nombre, como Camilo Rosero')
    .max(150, 'Tu nombre es muy largo: usa máximo 150 letras.'),
  email: z.string().trim().email('Escribe un correo completo, como nombre@gmail.com'),
  password: z
    .string()
    .min(1, 'Escribe una contraseña')
    .refine(meetsPasswordRules, 'A tu contraseña le falta algo. Mira la lista de abajo.'),
})
type Values = z.infer<typeof schema>

// Where each field of the server's answer shows on this form (name and surname come from one field)
const FIELD_OF: Record<string, keyof Values> = {
  first_name: 'name',
  last_name: 'name',
  email: 'email',
  password: 'password',
}
const ORDER: (keyof Values)[] = ['name', 'email', 'password']

// "Crear cuenta" (DESIGN.md §4.1, Registro.dc.html). The terms checkbox comes in week 6,
// with the privacy notice it points to.
export default function RegisterPage() {
  const navigate = useNavigate()
  const [problem, setProblem] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    setError,
    setValue,
    control,
    formState: { errors, touchedFields, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { name: '', email: '', password: '' } })
  const password = useWatch({ control, name: 'password' })
  const email = useWatch({ control, name: 'email' })

  const onSubmit = async ({ name, email, password }: Values) => {
    setProblem(null)
    try {
      await usersRegisterCreate({ ...splitName(name), email, password })
    } catch (error) {
      if (!showOnFields(error)) setProblem(problemWith(error))
      return
    }

    // The account exists from here on: a failure below must not suggest signing up again
    try {
      await logIn({ email, password })
      toast.success('¡Listo! Tu cuenta está creada.')
      navigate('/dashboard')
    } catch {
      toast.success('Tu cuenta está creada. Ahora entra con tu correo y tu contraseña.', { duration: 6000 })
      navigate('/login')
    }
  }

  // The server's "this email already has an account", "too similar to your name"… go under their field
  function showOnFields(error: unknown): boolean {
    if (statusOf(error) !== 400) return false
    const answer = (error as { response: { data: Record<string, unknown> } }).response.data ?? {}
    const messages = new Map<keyof Values, string>()
    for (const [key, value] of Object.entries(answer)) {
      const field = FIELD_OF[key]
      if (field && Array.isArray(value)) messages.set(field, [messages.get(field), ...value].filter(Boolean).join(' '))
    }
    const fields = ORDER.filter((field) => messages.has(field))
    fields.forEach((field, index) => setError(field, { message: messages.get(field) }, { shouldFocus: index === 0 }))
    return fields.length > 0
  }

  // A field to fix now takes the place of an old problem from the server
  const send = handleSubmit(onSubmit, () => setProblem(null))

  return (
    <AuthLayout>
      <form
        onSubmit={(event) => {
          // While it is sending, a second tap or Enter does nothing
          if (isSubmitting) event.preventDefault()
          else send(event)
        }}
        noValidate
        className="flex flex-col gap-[18px]"
      >
        <div className="flex flex-col gap-1.5">
          <h1 className="font-heading text-[26px] leading-tight font-extrabold tracking-[-0.02em] md:text-[30px]">
            Crea tu cuenta gratis
          </h1>
          {/* The mockup says "En 5 minutos tienes tu página de reservas lista.": it comes back
              with the onboarding (PR 4), when it is true */}
          <p className="text-[0.9375rem] text-muted-foreground">Solo necesitas tu nombre, tu correo y una contraseña.</p>
        </div>

        <Field id="name" label="Tu nombre" error={errors.name?.message}>
          <Input autoComplete="name" autoCapitalize="words" className="h-12" {...register('name')} />
        </Field>
        <div className="flex flex-col gap-1">
          <Field id="email" label="Correo" error={errors.email?.message}>
            <Input type="email" autoComplete="email" inputMode="email" className="h-12" {...register('email')} />
          </Field>
          {/* A typo here means the confirmation email never arrives */}
          <EmailSuggestion
            email={touchedFields.email ? email : ''}
            onUse={(suggestion) => setValue('email', suggestion, { shouldValidate: true })}
          />
        </div>
        <div className="flex flex-col gap-2">
          <Field id="password" label="Contraseña" error={errors.password?.message} describedBy="password-rules">
            <PasswordInput autoComplete="new-password" className="h-12" {...register('password')} />
          </Field>
          <PasswordRules id="password-rules" password={password} />
        </div>

        {problem && <FormProblem>{problem}</FormProblem>}

        {/* aria-disabled, not disabled: a disabled button drops the keyboard focus */}
        <Button type="submit" size="xl" className="w-full" aria-disabled={isSubmitting || undefined}>
          {isSubmitting ? 'Creando tu cuenta…' : 'Crear mi cuenta'}
        </Button>
        <p className="text-center text-[0.9375rem] text-muted-foreground">
          {/* Two lines on purpose: in one, «Entra» ended up alone on the second line */}
          <span className="block">Gratis durante la beta, sin tarjeta.</span>
          ¿Ya tienes cuenta?{' '}
          <Link
            to="/login"
            className="inline-flex min-h-11 items-center rounded font-semibold text-primary outline-none hover:text-primary-hover hover:underline focus-visible:ring-2 focus-visible:ring-ring"
          >
            Entra
          </Link>
        </p>
      </form>
    </AuthLayout>
  )
}

function problemWith(error: unknown): string {
  const status = statusOf(error)
  if (status === 429) return 'Hubo muchos intentos seguidos desde esta conexión. Espera una hora e inténtalo de nuevo.'
  if (status === 400) return 'No pudimos crear tu cuenta con esos datos. Revísalos e inténtalo de nuevo.'
  return status ? OUR_SIDE : NO_CONNECTION
}
