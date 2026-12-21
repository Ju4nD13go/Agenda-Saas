import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import toast from 'react-hot-toast'
import api from '../../services/api'
import { logOut } from '../../services/session'
import { queryClient } from '../../lib/queryClient'
import useAuthStore from '../../store/authStore'
import PasswordInput from '../../components/PasswordInput'
import PasswordRules from '../../components/PasswordRules'
import { meetsPasswordRules } from '../../lib/passwordRules'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Label } from '../../components/ui/label'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/card'

const schema = z.object({
  first_name: z.string().trim().min(2, 'Escribe tu nombre'),
  last_name: z.string().trim().min(2, 'Escribe tu apellido'),
  password: z.string().refine(meetsPasswordRules, {
    message: 'Tu contraseña todavía no cumple los criterios',
  }),
})

function Frame({ title, description, children }) {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl">
            <h1>{title}</h1>
          </CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </CardHeader>
        <CardContent className="space-y-4">{children}</CardContent>
      </Card>
    </div>
  )
}

function serverMessage(error, fallback) {
  return error.response?.data?.error ?? fallback
}

export default function InvitationPage() {
  const { token } = useParams()
  const navigate = useNavigate()
  const invitation = useQuery({
    queryKey: ['invitation', token],
    queryFn: async () => (await api.get(`/invitations/${token}/`)).data,
    retry: false,
  })

  const joined = (message) => {
    // Nothing from a previous account on this device may stay on screen
    queryClient.clear()
    toast.success(message)
    navigate('/dashboard')
  }

  if (invitation.isLoading) {
    return (
      <div role="status">
        <Frame title="Un momento…" description="Estamos revisando tu invitación." />
      </div>
    )
  }
  if (invitation.isError) {
    const gone = invitation.error.response?.status === 404
    return (
      <Frame title={gone ? 'Esta invitación ya no sirve' : 'No pudimos abrir tu invitación'}>
        <p className="text-gray-700" role="alert">
          {gone
            ? serverMessage(
                invitation.error,
                'Puede que haya vencido o que ya la hayan usado. Pídele a quien te invitó que te envíe una nueva.'
              )
            : 'Revisa tu internet e inténtalo de nuevo.'}
        </p>
        {!gone && <Button onClick={() => invitation.refetch()}>Intentar de nuevo</Button>}
      </Frame>
    )
  }

  const { business_name: business, invited_by: inviter, email, has_account } = invitation.data
  const title = `Únete a ${business}`
  const description = `${inviter || business} te invitó a unirte al equipo de ${business} y ver tus citas.`
  return has_account ? (
    <Frame title={title} description={description}>
      <ExistingAccount token={token} email={email} onJoined={joined} />
    </Frame>
  ) : (
    <Frame title={title} description={description}>
      <NewAccount token={token} email={email} onJoined={joined} />
    </Frame>
  )
}

function ExistingAccount({ token, email, onJoined }) {
  const status = useAuthStore((state) => state.status)
  const [loading, setLoading] = useState(false)
  const [problem, setProblem] = useState('')
  const loginLink = `/login?next=${encodeURIComponent(`/invitacion/${token}`)}&email=${encodeURIComponent(email)}`

  if (status !== 'in') {
    return (
      <>
        <p className="text-gray-700">
          Ya tienes una cuenta con <strong>{email}</strong>. Inicia sesión para aceptar.
        </p>
        <Button asChild className="w-full min-h-11">
          <Link to={loginLink}>Entrar para aceptar</Link>
        </Button>
      </>
    )
  }

  const accept = async () => {
    setLoading(true)
    try {
      const { data } = await api.post(`/invitations/${token}/accept/`, {})
      onJoined(data.message)
    } catch (error) {
      setLoading(false)
      setProblem(
        error.response
          ? serverMessage(error, 'No pudimos aceptar la invitación. Inténtalo de nuevo.')
          : 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
      )
    }
  }

  const switchAccount = async () => {
    try {
      await logOut()
    } catch {
      toast.error('No pudimos cerrar tu sesión. Revisa tu internet e inténtalo de nuevo.')
    }
  }

  return (
    <>
      <p className="text-gray-700">
        Esta invitación es para <strong className="break-all">{email}</strong>. ¿Es tu cuenta?
      </p>
      {problem && (
        <p role="alert" className="text-sm text-red-700">{problem}</p>
      )}
      <Button className="w-full min-h-11" onClick={accept} disabled={loading}>
        {loading ? 'Aceptando…' : 'Sí, aceptar y unirme'}
      </Button>
      <Button variant="ghost" className="w-full min-h-11" onClick={switchAccount}>
        No soy yo, entrar con otra cuenta
      </Button>
    </>
  )
}

function NewAccount({ token, email, onJoined }) {
  const [loading, setLoading] = useState(false)
  const { register, handleSubmit, setError, control, formState: { errors } } = useForm({
    resolver: zodResolver(schema),
  })
  const password = useWatch({ control, name: 'password', defaultValue: '' })

  const onSubmit = async (data) => {
    setLoading(true)
    try {
      const response = await api.post(`/invitations/${token}/accept/`, data)
      useAuthStore.getState().setSession(response.data.access)
      onJoined('¡Listo! Ya eres parte del equipo.')
    } catch (error) {
      setLoading(false)
      const serverErrors = error.response?.data ?? {}
      if (serverErrors.email) {
        // Someone created an account with this email a moment ago
        toast.error('Ya existe una cuenta con este correo. Recarga la página e inicia sesión.')
        return
      }
      const fields = Object.keys(schema.shape).filter((field) => Array.isArray(serverErrors[field]))
      fields.forEach((field, index) => {
        setError(field, { message: serverErrors[field].join(' ') }, { shouldFocus: index === 0 })
      })
      toast.error(
        fields.length > 0
          ? 'Revisa los campos marcados'
          : error.response
            ? serverMessage(error, 'No pudimos crear tu cuenta. Inténtalo de nuevo.')
            : 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
      )
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
      <p className="text-gray-700">
        Tu cuenta será para <strong className="break-all">{email}</strong>. Solo toma un minuto.
      </p>
      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <Label htmlFor="first_name">Nombre</Label>
          <Input id="first_name" autoComplete="given-name" className="h-11" aria-invalid={!!errors.first_name} {...register('first_name')} />
          {errors.first_name && <p role="alert" className="text-sm text-red-600">{errors.first_name.message}</p>}
        </div>
        <div className="space-y-2">
          <Label htmlFor="last_name">Apellido</Label>
          <Input id="last_name" autoComplete="family-name" className="h-11" aria-invalid={!!errors.last_name} {...register('last_name')} />
          {errors.last_name && <p role="alert" className="text-sm text-red-600">{errors.last_name.message}</p>}
        </div>
      </div>
      <div className="space-y-2">
        <Label htmlFor="password">Crea una contraseña</Label>
        <PasswordInput
          id="password"
          autoComplete="new-password"
          aria-describedby="password-rules"
          aria-invalid={!!errors.password}
          {...register('password')}
        />
        {errors.password && (
          <p role="alert" className="text-sm text-red-600">{errors.password.message}</p>
        )}
        <PasswordRules id="password-rules" password={password} />
      </div>
      <Button type="submit" className="w-full min-h-11" disabled={loading}>
        {loading ? 'Creando tu cuenta…' : 'Crear mi cuenta y unirme'}
      </Button>
    </form>
  )
}
