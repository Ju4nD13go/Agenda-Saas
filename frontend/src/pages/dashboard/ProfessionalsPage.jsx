import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import toast from 'react-hot-toast'
import { Copy, MessageCircle, UserPlus } from 'lucide-react'
import api from '../../services/api'
import { useMe } from '../../hooks/useMe'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Label } from '../../components/ui/label'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../../components/ui/card'
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '../../components/ui/dialog'

const schema = z.object({
  email: z.string().trim().email('Escribe un correo completo, como nombre@gmail.com'),
  service_ids: z.array(z.string()).default([]),
})

const shortDate = (value) =>
  new Date(value).toLocaleDateString('es-CO', { day: 'numeric', month: 'long' })

const firstError = (error, fallback) => {
  const data = error.response?.data
  if (!data) return 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
  if (data.error) return data.error
  const messages = Object.values(data).flat()
  return typeof messages[0] === 'string' ? messages[0] : fallback
}

export default function ProfessionalsPage() {
  const queryClient = useQueryClient()
  const { data: me } = useMe()
  const [sent, setSent] = useState(null) // { email, link } of the invitation just sent
  const [leaving, setLeaving] = useState(null) // professional the owner wants to remove

  const team = useQuery({
    queryKey: ['professionals'],
    queryFn: async () => (await api.get('/businesses/me/professionals/')).data,
  })
  const pending = useQuery({
    queryKey: ['invitations'],
    queryFn: async () => (await api.get('/businesses/me/invitations/')).data,
  })
  const services = useQuery({
    queryKey: ['services'],
    queryFn: async () => (await api.get('/businesses/me/services/')).data,
  })
  const activeServices = (services.data ?? []).filter((service) => service.is_active)

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['professionals'] })
    queryClient.invalidateQueries({ queryKey: ['invitations'] })
    queryClient.invalidateQueries({ queryKey: ['me'] })
  }

  const { register, handleSubmit, reset, formState: { errors } } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { email: '', service_ids: [] },
  })

  const invite = useMutation({
    mutationFn: (data) =>
      api.post('/businesses/me/invitations/', {
        email: data.email,
        service_ids: data.service_ids.map(Number),
      }),
    onSuccess: ({ data }) => {
      setSent({ email: data.email, link: data.link })
      reset()
      refresh()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos enviar la invitación.')),
  })

  const resend = useMutation({
    mutationFn: (invitation) => api.post(`/businesses/me/invitations/${invitation.id}/resend/`),
    onSuccess: ({ data }) => {
      setSent({ email: data.email, link: data.link })
      refresh()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos reenviar la invitación.')),
  })

  const cancel = useMutation({
    mutationFn: (invitation) => api.delete(`/businesses/me/invitations/${invitation.id}/`),
    onSuccess: () => {
      toast.success('Invitación cancelada: el enlace ya no sirve.')
      refresh()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos cancelar la invitación.')),
  })

  const remove = useMutation({
    mutationFn: (professional) => api.delete(`/businesses/me/professionals/${professional.id}/`),
    onSuccess: () => {
      toast.success('Listo. Ya no puede entrar al panel ni recibir reservas.')
      setLeaving(null)
      refresh()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos quitarlo del equipo.')),
  })

  const joinMyself = useMutation({
    mutationFn: () => api.post('/businesses/me/professionals/', { email: me.email }),
    onSuccess: () => {
      toast.success('Listo. Ahora también apareces como profesional.')
      refresh()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos agregarte.')),
  })

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-gray-900">Tu equipo</h1>
        <p className="text-gray-600 mt-1">Las personas que atienden en tu negocio.</p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Invitar a un profesional</CardTitle>
          <CardDescription>
            Le llega un correo con un enlace para crear su cuenta. Solo verá su propia agenda.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {sent ? (
            <SentCard sent={sent} business={me?.business_name} onDone={() => setSent(null)} />
          ) : (
            <form onSubmit={handleSubmit((data) => invite.mutate(data))} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="invite-email">Correo del profesional</Label>
                <Input
                  id="invite-email"
                  type="email"
                  placeholder="nombre@gmail.com"
                  aria-invalid={!!errors.email}
                  {...register('email')}
                />
                {errors.email && <p className="text-sm text-red-600">{errors.email.message}</p>}
              </div>
              <fieldset className="space-y-2">
                <legend className="text-sm font-medium">¿Qué servicios hace?</legend>
                {activeServices.length === 0 ? (
                  <p className="text-sm text-gray-500">
                    Todavía no tienes servicios. Puedes invitarlo ahora y asignarlos después.
                  </p>
                ) : (
                  activeServices.map((service) => (
                    <label key={service.id} className="flex items-center gap-3 text-sm min-h-11">
                      <input
                        type="checkbox"
                        value={String(service.id)}
                        className="size-5"
                        {...register('service_ids')}
                      />
                      {service.name}
                    </label>
                  ))
                )}
              </fieldset>
              <Button type="submit" className="w-full gap-2" disabled={invite.isPending}>
                <UserPlus size={18} aria-hidden="true" />
                {invite.isPending ? 'Enviando…' : 'Enviar invitación'}
              </Button>
            </form>
          )}
        </CardContent>
      </Card>

      {pending.data?.length > 0 && (
        <section className="space-y-3" aria-labelledby="pending-title">
          <h2 id="pending-title" className="text-lg font-semibold text-gray-900">
            Esperando respuesta
          </h2>
          {pending.data.map((invitation) => (
            <div key={invitation.id} className="bg-white border rounded-lg p-4 space-y-3">
              <div>
                <p className="font-medium break-all">{invitation.email}</p>
                <p className="text-sm text-gray-500">
                  El enlace sirve hasta el {shortDate(invitation.expires_at)}.
                </p>
              </div>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  onClick={() => resend.mutate(invitation)}
                  disabled={resend.isPending}
                >
                  Enviar de nuevo
                </Button>
                <Button
                  variant="ghost"
                  className="text-red-600"
                  onClick={() => cancel.mutate(invitation)}
                  disabled={cancel.isPending}
                >
                  Cancelar
                </Button>
              </div>
            </div>
          ))}
        </section>
      )}

      <section className="space-y-3" aria-labelledby="team-title">
        <h2 id="team-title" className="text-lg font-semibold text-gray-900">En tu equipo</h2>
        {team.isLoading && <p className="text-gray-500">Cargando…</p>}
        {team.data?.length === 0 && (
          <p className="text-gray-600">Todavía no hay nadie. Invita a tu primer profesional.</p>
        )}
        {team.data?.map((professional) => (
          <div
            key={professional.id}
            className="bg-white border rounded-lg p-4 flex items-start justify-between gap-3"
          >
            <div className="min-w-0">
              <p className="font-medium">{professional.full_name}</p>
              <p className="text-sm text-gray-500">
                {professional.services.length > 0
                  ? professional.services.map((service) => service.name).join(', ')
                  : 'Sin servicios asignados: todavía no recibe reservas.'}
              </p>
            </div>
            {professional.email !== me?.email && (
              <Button variant="ghost" className="text-red-600 shrink-0" onClick={() => setLeaving(professional)}>
                Quitar
              </Button>
            )}
          </div>
        ))}
        {me && !me.professional_id && (
          <Button variant="outline" className="w-full" onClick={() => joinMyself.mutate()}>
            Yo también atiendo clientes
          </Button>
        )}
      </section>

      <Dialog open={!!leaving} onOpenChange={(open) => !open && setLeaving(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>¿Quitar a {leaving?.full_name} del equipo?</DialogTitle>
            <DialogDescription>
              Ya no podrá entrar al panel ni recibir reservas. Sus citas pasadas se guardan. Si
              vuelve, invítalo de nuevo.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="outline">No, dejarlo</Button>
            </DialogClose>
            <Button
              variant="destructive"
              onClick={() => remove.mutate(leaving)}
              disabled={remove.isPending}
            >
              Sí, quitarlo
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

// After sending: the email is on its way, and WhatsApp is one tap away (wa.me, no API)
function SentCard({ sent, business, onDone }) {
  const message = `Hola, te invito a manejar tu agenda de citas en ${business ?? 'mi negocio'}. Abre este enlace para unirte: ${sent.link}`
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(sent.link)
      toast.success('Enlace copiado')
    } catch {
      toast.error('No pudimos copiarlo. Usa el botón de WhatsApp.')
    }
  }
  return (
    <div className="space-y-4" role="status">
      <p className="text-gray-700">
        Listo. Le enviamos un correo a <strong className="break-all">{sent.email}</strong>. Si no
        suele revisar su correo, mándale el enlace por WhatsApp:
      </p>
      <Button asChild className="w-full gap-2 bg-green-600 hover:bg-green-700">
        <a href={`https://wa.me/?text=${encodeURIComponent(message)}`} target="_blank" rel="noreferrer">
          <MessageCircle size={18} aria-hidden="true" />
          Enviar por WhatsApp
        </a>
      </Button>
      <Button variant="outline" className="w-full gap-2" onClick={copy}>
        <Copy size={18} aria-hidden="true" />
        Copiar enlace
      </Button>
      <p className="text-sm text-gray-500">
        El enlace sirve durante 7 días y solo una vez. No lo compartas con nadie más.
      </p>
      <Button variant="ghost" className="w-full" onClick={onDone}>
        Invitar a otra persona
      </Button>
    </div>
  )
}
