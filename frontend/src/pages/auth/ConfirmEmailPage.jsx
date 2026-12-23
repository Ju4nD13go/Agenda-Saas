import { Link, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import toast from 'react-hot-toast'
import api from '../../services/api'
import { logOut } from '../../services/session'
import useAuthStore from '../../store/authStore'
import { useMe } from '../../hooks/useMe'
import { Button } from '../../components/ui/button'
import { Card, CardContent, CardDescription, CardHeader } from '../../components/ui/card'

function Frame({ title, children, action }) {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <h1 className="text-2xl font-semibold text-gray-900">{title}</h1>
          <CardDescription>{children}</CardDescription>
        </CardHeader>
        {action && <CardContent className="space-y-3">{action}</CardContent>}
      </Card>
    </div>
  )
}

const goToAgenda = (label, variant) => (
  <Button asChild variant={variant} className="w-full min-h-11">
    <Link to="/dashboard">{label}</Link>
  </Button>
)

// Confirming needs this account's session and a tap. Having the inbox is not enough: whoever
// controls a mistyped address could confirm it and then take the account. A tap also keeps
// link scanners in email apps from confirming on their own.
export default function ConfirmEmailPage() {
  const { token } = useParams()
  const loggedIn = useAuthStore((state) => state.status) === 'in'
  const loginLink = `/login?next=${encodeURIComponent(`/confirmar-correo/${token}`)}`

  if (!loggedIn) {
    return (
      <Frame
        title="Entra para confirmar tu correo"
        action={
          <Button asChild className="w-full min-h-11">
            <Link to={loginLink}>Entrar</Link>
          </Button>
        }
      >
        Para cuidar tu cuenta, confirmamos el correo cuando ya entraste. Entra con tu correo y tu
        contraseña, y luego toca «Sí, confirmar mi correo».
      </Frame>
    )
  }
  return <ConfirmAs token={token} loginLink={loginLink} />
}

function ConfirmAs({ token, loginLink }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { data: me, isError, refetch } = useMe()
  const confirm = useMutation({
    mutationFn: async () => (await api.post('/users/confirm-email/', { token })).data,
    // The reminder in the panel disappears right away
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['me'] }),
  })

  const switchAccount = async () => {
    try {
      await logOut()
      navigate(loginLink)
    } catch {
      toast.error('No pudimos cerrar tu sesión. Revisa tu internet e inténtalo de nuevo.')
    }
  }

  if (confirm.isSuccess) {
    return (
      <Frame title="¡Listo! Tu correo está confirmado" action={goToAgenda('Ir a mi cuenta')}>
        Ahora te llegan los avisos de tus citas y puedes recuperar tu contraseña si la olvidas.
      </Frame>
    )
  }

  if (isError) {
    return (
      <Frame
        title="No pudimos cargar tu cuenta"
        action={
          <Button className="w-full min-h-11" onClick={() => refetch()}>
            Intentar de nuevo
          </Button>
        }
      >
        Revisa tu internet e inténtalo de nuevo.
      </Frame>
    )
  }

  if (!me) {
    return (
      <div className="min-h-screen flex items-center justify-center text-gray-500" role="status">
        Cargando…
      </div>
    )
  }

  if (me.email_verified) {
    return (
      <Frame title="Tu correo ya está confirmado" action={goToAgenda('Ir a mi cuenta')}>
        Tu cuenta <strong className="break-words">{me.email}</strong> ya tiene el correo
        confirmado. No tienes que hacer nada más.
      </Frame>
    )
  }

  const { response } = confirm.error ?? {}
  if (confirm.isError && response?.status === 429) {
    return (
      <Frame title="Espera un momento">
        Hiciste muchos intentos. Espera un rato y vuelve a abrir el enlace.
      </Frame>
    )
  }
  if (confirm.isError && response?.data?.code === 'other_account') {
    return (
      <Frame
        title="Este enlace es de otra cuenta"
        action={
          <>
            <Button className="w-full min-h-11" onClick={switchAccount}>
              Entrar con otra cuenta
            </Button>
            {goToAgenda('Seguir en esta cuenta', 'outline')}
          </>
        }
      >
        Ahora estás en la cuenta <strong className="break-words">{me.email}</strong>. Para
        confirmar el otro correo, entra con esa cuenta.
      </Frame>
    )
  }
  if (confirm.isError && response?.status === 400) {
    return (
      <Frame title="Este enlace ya no sirve" action={goToAgenda('Ir a mi cuenta')}>
        El enlace vence a los 3 días. En tu cuenta, en el aviso amarillo de arriba, toca
        «Enviarme el correo otra vez» para recibir uno nuevo.
      </Frame>
    )
  }

  return (
    <Frame
      title="Confirma tu correo"
      action={
        <>
          {confirm.isError && (
            <p role="alert" className="text-sm text-red-700">
              {response
                ? 'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.'
                : 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'}
            </p>
          )}
          <Button
            className="w-full min-h-11"
            onClick={() => confirm.mutate()}
            disabled={confirm.isPending}
          >
            {confirm.isPending ? 'Confirmando…' : 'Sí, confirmar mi correo'}
          </Button>
        </>
      }
    >
      ¿Este es tu correo? <strong className="break-words">{me.email}</strong>
    </Frame>
  )
}
