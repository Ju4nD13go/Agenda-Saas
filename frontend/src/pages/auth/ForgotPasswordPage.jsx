import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import api from '../../services/api'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Label } from '../../components/ui/label'
import { Card, CardContent, CardDescription, CardHeader } from '../../components/ui/card'

const schema = z.object({
  email: z.string().trim().email('Escribe un correo completo, como nombre@gmail.com'),
})

function problemMessage(error) {
  if (!error.response) return 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
  if (error.response.status === 429) {
    return 'Pediste varios enlaces seguidos. Usa el del correo más reciente (mira también en spam) o espera hasta una hora para pedir otro.'
  }
  return (
    error.response.data?.email?.[0] ??
    'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.'
  )
}

export default function ForgotPasswordPage() {
  const { state } = useLocation()
  const [sentTo, setSentTo] = useState(null)
  const [problem, setProblem] = useState('')
  const title = useRef(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({
    resolver: zodResolver(schema),
    // The login page passes along the email the person already typed
    defaultValues: { email: state?.email ?? '' },
  })

  // The screen changes in place: move the focus to its title so screen readers announce it
  const changed = useRef(false)
  useEffect(() => {
    if (changed.current) title.current?.focus()
    changed.current = true
  }, [sentTo])

  const onSubmit = async ({ email }) => {
    setProblem('')
    try {
      await api.post('/auth/password/forgot/', { email })
      setSentTo(email)
    } catch (error) {
      setProblem(problemMessage(error))
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <Card className="w-full max-w-md">
        {sentTo ? (
          <>
            <CardHeader>
              <h1
                ref={title}
                tabIndex={-1}
                className="text-2xl font-semibold text-gray-900 outline-none"
              >
                Revisa tu correo
              </h1>
              <CardDescription>
                Te escribimos a <strong className="break-words">{sentTo}</strong>, si ese correo
                tiene una cuenta. Abre el correo y toca el botón para crear tu contraseña nueva.
                Sirve durante 1 hora.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <p className="text-sm text-gray-600">
                ¿No te llegó en unos minutos? Mira en la carpeta de spam o correo no deseado.
              </p>
              <Button
                variant="outline"
                className="w-full min-h-11"
                onClick={() => setSentTo(null)}
              >
                ¿Escribiste mal el correo? Corrígelo
              </Button>
              <Button asChild variant="ghost" className="w-full min-h-11">
                <Link to="/login">Volver a iniciar sesión</Link>
              </Button>
            </CardContent>
          </>
        ) : (
          <>
            <CardHeader>
              <h1
                ref={title}
                tabIndex={-1}
                className="text-2xl font-semibold text-gray-900 outline-none"
              >
                ¿Olvidaste tu contraseña?
              </h1>
              <CardDescription>
                Escribe el correo con el que entras. Te enviaremos un enlace para crear una
                contraseña nueva.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
                <div className="space-y-2">
                  <Label htmlFor="email">Correo electrónico</Label>
                  <Input
                    id="email"
                    type="email"
                    inputMode="email"
                    autoCapitalize="none"
                    placeholder="nombre@gmail.com"
                    autoComplete="email"
                    aria-invalid={!!errors.email}
                    {...register('email')}
                  />
                  {errors.email && (
                    <p role="alert" className="text-sm text-red-600">
                      {errors.email.message}
                    </p>
                  )}
                </div>
                {problem && (
                  <p role="alert" className="text-sm text-red-600">
                    {problem}
                  </p>
                )}
                <Button type="submit" className="w-full min-h-11" disabled={isSubmitting}>
                  {isSubmitting ? 'Enviando…' : 'Enviarme el enlace'}
                </Button>
                <p className="text-center text-sm text-gray-600">
                  ¿Ya la recordaste?{' '}
                  <Link
                    to="/login"
                    className="inline-flex min-h-11 items-center text-blue-600 hover:underline"
                  >
                    Inicia sesión
                  </Link>
                </p>
              </form>
            </CardContent>
          </>
        )}
      </Card>
    </div>
  )
}
