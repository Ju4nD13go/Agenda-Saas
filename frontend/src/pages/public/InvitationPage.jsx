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
import { useMe } from '../../hooks/useMe'
import PasswordInput from '../../components/PasswordInput'
import EmailSuggestion from '../../components/EmailSuggestion'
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
    message: 'A tu contraseña le falta algo. Mira la lista de abajo.',
  }),
})

// A link shared on WhatsApp has no email: the person writes their own
const openLinkSchema = schema.extend({
  email: z.string().trim().email('Escribe un correo completo, como nombre@gmail.com'),
})

const loginLink = (token, email) =>
  `/login?next=${encodeURIComponent(`/invitacion/${token}`)}` +
  (email ? `&email=${encodeURIComponent(email)}` : '')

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
        {!gone && (
          <Button className="w-full min-h-11" onClick={() => invitation.refetch()}>
            Intentar de nuevo
          </Button>
        )}
      </Frame>
    )
  }

  const { business_name: business, invited_by: inviter, name, email, has_account } = invitation.data
  const title = `Únete a ${business}`
  const hello = name ? `Hola, ${name}. ` : ''
  const description = `${hello}${inviter || business} te invitó a unirte al equipo de ${business} y ver tus citas.`
  return (
    <Frame title={title} description={description}>
      <Choice token={token} email={email} hasAccount={has_account} onJoined={joined} />
    </Frame>
  )
}

function Choice({ token, email, hasAccount, onJoined }) {
  const loggedIn = useAuthStore((state) => state.status) === 'in'
  if (!email) {
    // An open link: join with the account already open here, or create one
    return loggedIn ? (
      <JoinWithMyAccount token={token} onJoined={onJoined} />
    ) : (
      <NewAccount token={token} onJoined={onJoined} />
    )
  }
  if (!hasAccount) return <NewAccount token={token} email={email} onJoined={onJoined} />
  if (!loggedIn) {
    return (
      <>
        <p className="text-gray-700">
          Ya tienes una cuenta con <strong>{email}</strong>. Inicia sesión para aceptar.
        </p>
        <Button asChild className="w-full min-h-11">
          <Link to={loginLink(token, email)}>Entrar para aceptar</Link>
        </Button>
      </>
    )
  }
  return (
    <AcceptAs token={token} onJoined={onJoined}>
      Esta invitación es para <strong className="break-words">{email}</strong>. ¿Es tu cuenta?
    </AcceptAs>
  )
}

function JoinWithMyAccount({ token, onJoined }) {
  const { data: me } = useMe()
  return (
    <AcceptAs token={token} onJoined={onJoined}>
      Vas a unirte con tu cuenta <strong className="break-words">{me?.email ?? '…'}</strong>. Si no
      es la tuya, toca «No soy yo».
    </AcceptAs>
  )
}

function AcceptAs({ token, onJoined, children }) {
  const [loading, setLoading] = useState(false)
  const [problem, setProblem] = useState('')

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
      <p className="text-gray-700">{children}</p>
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
  const open = !email // the person writes their own email
  const fieldsSchema = open ? openLinkSchema : schema
  const [loading, setLoading] = useState(false)
  const { register, handleSubmit, setError, setValue, control, formState: { errors, touchedFields } } = useForm({
    resolver: zodResolver(fieldsSchema),
  })
  const password = useWatch({ control, name: 'password', defaultValue: '' })
  const typedEmail = useWatch({ control, name: 'email', defaultValue: '' })

  const onSubmit = async (data) => {
    setLoading(true)
    try {
      const response = await api.post(`/invitations/${token}/accept/`, data)
      useAuthStore.getState().setSession(response.data.access)
      onJoined('¡Listo! Ya eres parte del equipo.')
    } catch (error) {
      setLoading(false)
      if (error.response?.status === 429) {
        toast.error('Hiciste varios intentos seguidos. Espera un rato e inténtalo de nuevo.')
        return
      }
      const serverErrors = error.response?.data ?? {}
      if (serverErrors.email && !open) {
        // Someone created an account with this email a moment ago
        toast.error('Ya existe una cuenta con este correo. Recarga la página e inicia sesión.')
        return
      }
      const fields = Object.keys(fieldsSchema.shape).filter((field) =>
        Array.isArray(serverErrors[field])
      )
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
        {open ? (
          'Crea tu cuenta para entrar. Solo toma un minuto.'
        ) : (
          <>
            Tu cuenta será para <strong className="break-words">{email}</strong>. Solo toma un
            minuto.
          </>
        )}
      </p>
      {open && (
        <p className="text-sm text-gray-600">
          ¿Ya tienes una cuenta en Agenda?{' '}
          <Link
            to={loginLink(token, typedEmail.trim())}
            className="inline-flex min-h-11 items-center font-medium text-gray-900 underline"
          >
            Entra para aceptar
          </Link>
        </p>
      )}
      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <Label htmlFor="first_name">Nombre</Label>
          <Input id="first_name" autoComplete="given-name" autoCapitalize="words" className="h-11" aria-invalid={!!errors.first_name} {...register('first_name')} />
          {errors.first_name && <p role="alert" className="text-sm text-red-600">{errors.first_name.message}</p>}
        </div>
        <div className="space-y-2">
          <Label htmlFor="last_name">Apellido</Label>
          <Input id="last_name" autoComplete="family-name" autoCapitalize="words" className="h-11" aria-invalid={!!errors.last_name} {...register('last_name')} />
          {errors.last_name && <p role="alert" className="text-sm text-red-600">{errors.last_name.message}</p>}
        </div>
      </div>
      {open && (
        <div className="space-y-2">
          <Label htmlFor="email">Tu correo</Label>
          <Input
            id="email"
            type="email"
            inputMode="email"
            autoComplete="email"
            autoCapitalize="none"
            autoCorrect="off"
            placeholder="nombre@gmail.com"
            className="h-11"
            aria-invalid={!!errors.email}
            aria-describedby="email-hint"
            {...register('email')}
          />
          <p id="email-hint" className="text-sm text-gray-600">
            Con él entras a Agenda. Te enviaremos un enlace para confirmarlo.
          </p>
          <EmailSuggestion
            email={touchedFields.email ? typedEmail : ''}
            onUse={(suggestion) => setValue('email', suggestion, { shouldValidate: true })}
          />
          {errors.email && (
            <p role="alert" className="text-sm text-red-600">{errors.email.message}</p>
          )}
        </div>
      )}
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
