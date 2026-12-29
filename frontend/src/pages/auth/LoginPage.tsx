import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { z } from 'zod'

import AuthLayout from '@/components/auth/AuthLayout'
import Field from '@/components/Field'
import FormProblem from '@/components/FormProblem'
import PasswordInput from '@/components/PasswordInput'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { nextPage } from '@/lib/next'
import { NO_CONNECTION, OUR_SIDE, statusOf } from '@/lib/problems'
import { logIn } from '@/services/session'

const schema = z.object({
  email: z.string().trim().email('Escribe un correo completo, como nombre@gmail.com'),
  password: z.string().min(1, 'Escribe tu contraseña'),
})
type Values = z.infer<typeof schema>

function problemWith(error: unknown): string {
  const status = statusOf(error)
  // The same words whether the email exists or not: nobody learns who has an account here
  if (status === 401) return 'El correo o la contraseña no coinciden. Revísalos e inténtalo de nuevo.'
  // Creating a new password opens the session, so the real person is never locked out
  if (status === 429)
    return 'Hubo muchos intentos seguidos. Espera una hora o crea una contraseña nueva con «¿Olvidaste tu contraseña?».'
  return status ? OUR_SIDE : NO_CONNECTION
}

// "Entrar" (DESIGN.md §4.1, Login.dc.html)
export default function LoginPage() {
  const navigate = useNavigate()
  const { search } = useLocation()
  const next = nextPage(search)
  // Sent here by a page that needs a session first: say why
  const why = next.startsWith('/invitacion/')
    ? ' para aceptar la invitación'
    : next.startsWith('/confirmar-correo/')
      ? ' para confirmar tu correo'
      : ''
  const [problem, setProblem] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    control,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    // Coming from an invitation, the email is already known
    defaultValues: { email: new URLSearchParams(search).get('email') ?? '', password: '' },
  })
  const email = useWatch({ control, name: 'email' })

  const onSubmit = async (data: Values) => {
    setProblem(null)
    try {
      await logIn(data)
      navigate(next)
    } catch (error) {
      setProblem(problemWith(error))
    }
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
            Entra a tu cuenta
          </h1>
          <p className="text-[0.9375rem] text-muted-foreground">
            {why ? `Entra con tu correo y tu contraseña${why}.` : 'Qué bueno verte de nuevo.'}
          </p>
        </div>

        <Field id="email" label="Correo" error={errors.email?.message}>
          <Input type="email" autoComplete="username" inputMode="email" className="h-12" {...register('email')} />
        </Field>
        <div className="flex flex-col gap-1">
          <Field id="password" label="Contraseña" error={errors.password?.message}>
            <PasswordInput autoComplete="current-password" className="h-12" {...register('password')} />
          </Field>
          {/* The email goes in the router state, not the address, so it stays out of logs */}
          <Link
            to="/recuperar-clave"
            state={{ email: email?.trim() ?? '' }}
            className="inline-flex min-h-11 items-center self-start rounded text-sm font-semibold text-primary outline-none hover:text-primary-hover hover:underline focus-visible:ring-2 focus-visible:ring-ring"
          >
            ¿Olvidaste tu contraseña?
          </Link>
        </div>

        {problem && <FormProblem>{problem}</FormProblem>}

        {/* aria-disabled, not disabled: a disabled button drops the keyboard focus */}
        <Button type="submit" size="xl" className="w-full" aria-disabled={isSubmitting || undefined}>
          {isSubmitting ? 'Entrando…' : 'Entrar'}
        </Button>

        {/* An invited professional must not end up creating a new business, and someone
            confirming their email already has an account */}
        {next === '/dashboard' && (
          <p className="text-center text-[0.9375rem] text-muted-foreground">
            ¿Todavía no tienes cuenta?{' '}
            <Link
              to="/register"
              className="inline-flex min-h-11 items-center rounded font-semibold text-primary outline-none hover:text-primary-hover hover:underline focus-visible:ring-2 focus-visible:ring-ring"
            >
              Créala gratis
            </Link>
          </p>
        )}
      </form>
    </AuthLayout>
  )
}
