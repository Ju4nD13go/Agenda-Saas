import { useState } from 'react'
import { useNavigate, useLocation, Link } from 'react-router-dom'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import toast from 'react-hot-toast'
import { logIn } from '../../services/session'
import { nextPage } from '../../lib/next'
import PasswordInput from '../../components/PasswordInput'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Label } from '../../components/ui/label'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../../components/ui/card'

const schema = z.object({
  email: z.string().email('Escribe un correo completo, como nombre@gmail.com'),
  password: z.string().min(1, 'Escribe tu contraseña'),
})

// Each new problem replaces the last one, so only the latest advice is on screen
const ONE = { id: 'login-problem' }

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
  const [loading, setLoading] = useState(false)

  const { register, handleSubmit, control, formState: { errors } } = useForm({
    resolver: zodResolver(schema),
    // Coming from an invitation, the email is already known
    defaultValues: { email: new URLSearchParams(search).get('email') ?? '' },
  })
  const email = useWatch({ control, name: 'email' })

  const onSubmit = async (data) => {
    setLoading(true)
    try {
      await logIn(data)
      toast.success('Bienvenido de nuevo', ONE)
      navigate(next)
    } catch (error) {
      if (error.response?.status === 401) {
        toast.error('El correo o la contraseña no coinciden. Revísalos e inténtalo de nuevo.', ONE)
      } else if (error.response?.status === 429) {
        // Creating a new password opens the session, so the real person is never locked out
        toast.error(
          'Hubo muchos intentos seguidos. Espera un rato o crea una contraseña nueva con «¿Olvidaste tu contraseña?».',
          { ...ONE, duration: 8000 },
        )
      } else if (error.response) {
        toast.error('Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.', ONE)
      } else {
        toast.error('No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.', ONE)
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl">Agenda SaaS</CardTitle>
          <CardDescription>
            {`Entra con tu correo y tu contraseña${why}.`}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="email">Correo electrónico</Label>
              <Input
                id="email"
                type="email"
                placeholder="nombre@gmail.com"
                autoComplete="email"
                {...register('email')}
              />
              {errors.email && <p className="text-sm text-red-600">{errors.email.message}</p>}
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Contraseña</Label>
              <PasswordInput
                id="password"
                autoComplete="current-password"
                {...register('password')}
              />
              {errors.password && <p className="text-sm text-red-600">{errors.password.message}</p>}
              {/* The email goes in the router state, not the address, so it stays out of logs */}
              <div className="flex justify-end">
                <Link
                  to="/recuperar-clave"
                  state={{ email: email?.trim() ?? '' }}
                  className="inline-flex min-h-11 items-center text-sm font-semibold text-blue-600 hover:underline"
                >
                  ¿Olvidaste tu contraseña?
                </Link>
              </div>
            </div>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? 'Iniciando sesión...' : 'Iniciar sesión'}
            </Button>
            {/* An invited professional must not end up creating a new business, and someone
                confirming their email already has an account */}
            {next === '/dashboard' && (
              <p className="text-center text-sm text-gray-600">
                ¿No tienes cuenta?{' '}
                <Link to="/register" className="text-blue-600 hover:underline">
                  Regístrate
                </Link>
              </p>
            )}
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
