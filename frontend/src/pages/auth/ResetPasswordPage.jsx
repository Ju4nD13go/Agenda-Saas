import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import toast from 'react-hot-toast'
import api from '../../services/api'
import { beginSession } from '../../services/session'
import PasswordInput from '../../components/PasswordInput'
import PasswordRules from '../../components/PasswordRules'
import { meetsPasswordRules } from '../../lib/passwordRules'
import { Button } from '../../components/ui/button'
import { Label } from '../../components/ui/label'
import { Card, CardContent, CardDescription, CardHeader } from '../../components/ui/card'

const schema = z.object({
  password: z.string().refine(meetsPasswordRules, {
    message: 'A tu contraseña le falta algo. Mira la lista de abajo.',
  }),
})

// The emailed link carries uid/token after the # (browsers never send it to a server).
// Once read, they live in the history state, so a reload still works.
function linkFrom(location) {
  if (location.state?.link) return location.state.link
  const [uid, token, ...rest] = location.hash.slice(1).split('/')
  return uid && token && rest.length === 0 ? { uid, token } : null
}

export default function ResetPasswordPage() {
  const location = useLocation()
  const navigate = useNavigate()
  const link = linkFrom(location)
  const [linkBroken, setLinkBroken] = useState(false)
  const [problem, setProblem] = useState('')
  const brokenTitle = useRef(null)

  const {
    register,
    handleSubmit,
    setError,
    control,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema) })
  const password = useWatch({ control, name: 'password', defaultValue: '' })

  // Take the key out of the address bar right away, so it isn't left on screen
  useEffect(() => {
    if (location.hash) navigate(location.pathname, { replace: true, state: { link } })
  }, [location.hash, location.pathname, link, navigate])

  // The screen changes in place: move the focus to its title so screen readers announce it
  useEffect(() => {
    if (linkBroken) brokenTitle.current?.focus()
  }, [linkBroken])

  const onSubmit = async ({ password }) => {
    setProblem('')
    try {
      const { data } = await api.post('/auth/password/reset/', { ...link, password })
      beginSession(data.access)
      toast.success('Listo, tu contraseña nueva quedó guardada.')
      // replace: the link must not stay in the back button
      navigate('/dashboard', { replace: true })
    } catch (error) {
      const answer = error.response?.data
      if (!error.response) {
        setProblem('No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.')
      } else if (error.response.status === 429) {
        setProblem('Hiciste muchos intentos. Espera un rato e inténtalo de nuevo.')
      } else if (answer?.password) {
        // The server's reason ("demasiado común", "parecida a tu nombre") plus what to do
        setError('password', {
          message: `${answer.password.join(' ')} Prueba con otra, por ejemplo una frase corta con números.`,
        })
      } else if (answer?.error) {
        setLinkBroken(true)
      } else {
        setProblem('Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.')
      }
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <Card className="w-full max-w-md">
        {linkBroken || !link ? (
          <>
            <CardHeader>
              <h1
                ref={brokenTitle}
                tabIndex={-1}
                className="text-2xl font-semibold text-gray-900 outline-none"
              >
                Este enlace ya no sirve
              </h1>
              <CardDescription>
                Puede que haya pasado más de 1 hora o que ya lo hayas usado. Pide uno nuevo y abre
                el último correo que te llegue.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button asChild className="w-full min-h-11">
                <Link to="/recuperar-clave">Pedir un enlace nuevo</Link>
              </Button>
            </CardContent>
          </>
        ) : (
          <>
            <CardHeader>
              <h1 className="text-2xl font-semibold text-gray-900">Crea tu contraseña nueva</h1>
              <CardDescription>
                Escríbela una vez. Al guardarla entras directo a tu cuenta.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
                <div className="space-y-2">
                  <Label htmlFor="password">Contraseña nueva</Label>
                  <PasswordInput
                    id="password"
                    autoComplete="new-password"
                    aria-describedby="password-rules"
                    aria-invalid={!!errors.password}
                    {...register('password')}
                  />
                  {errors.password && (
                    <p role="alert" className="text-sm text-red-600">
                      {errors.password.message}
                    </p>
                  )}
                  <PasswordRules id="password-rules" password={password} />
                </div>
                {problem && (
                  <p role="alert" className="text-sm text-red-600">
                    {problem}
                  </p>
                )}
                <Button type="submit" className="w-full min-h-11" disabled={isSubmitting}>
                  {isSubmitting ? 'Guardando…' : 'Guardar y entrar'}
                </Button>
              </form>
            </CardContent>
          </>
        )}
      </Card>
    </div>
  )
}
