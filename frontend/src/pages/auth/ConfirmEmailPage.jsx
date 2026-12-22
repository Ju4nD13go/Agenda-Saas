import { Link, useParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import api from '../../services/api'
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
        {action && <CardContent>{action}</CardContent>}
      </Card>
    </div>
  )
}

const goToAgenda = (label) => (
  <Button asChild className="w-full min-h-11">
    <Link to="/dashboard">{label}</Link>
  </Button>
)

export default function ConfirmEmailPage() {
  const { token } = useParams()
  const queryClient = useQueryClient()
  // Confirms as soon as the page opens. Confirming twice is harmless (the server answers
  // "ya estaba confirmado"), so a query is safe here and survives React's double mount.
  const confirm = useQuery({
    queryKey: ['confirm-email', token],
    queryFn: async () => {
      const { data } = await api.post('/users/confirm-email/', { token })
      // The reminder in the panel disappears right away
      queryClient.invalidateQueries({ queryKey: ['me'] })
      return data
    },
    retry: false,
    staleTime: Infinity,
  })

  if (confirm.isSuccess) {
    return (
      <Frame title="¡Listo! Tu correo está confirmado" action={goToAgenda('Ir a mi agenda')}>
        Ahora te llegan los avisos de tus citas y puedes recuperar tu clave si la olvidas.
      </Frame>
    )
  }

  if (confirm.isError) {
    const { response } = confirm.error
    if (!response) {
      return (
        <Frame
          title="No pudimos conectarnos"
          action={
            <Button className="w-full min-h-11" onClick={() => confirm.refetch()}>
              Intentar de nuevo
            </Button>
          }
        >
          Revisa tu internet e inténtalo de nuevo.
        </Frame>
      )
    }
    if (response.status === 429) {
      return (
        <Frame title="Espera un momento">
          Hiciste muchos intentos. Espera un rato y vuelve a abrir el enlace.
        </Frame>
      )
    }
    return (
      <Frame title="Este enlace ya no sirve" action={goToAgenda('Entrar a mi cuenta')}>
        Los enlaces para confirmar el correo sirven 3 días. Entra a tu cuenta y pulsa «Enviar de
        nuevo» en el aviso de arriba para recibir uno nuevo.
      </Frame>
    )
  }

  return (
    <div
      className="min-h-screen flex items-center justify-center text-gray-500"
      role="status"
    >
      Confirmando tu correo…
    </div>
  )
}
