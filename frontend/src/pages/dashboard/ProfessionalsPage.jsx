import { useEffect, useRef, useState } from 'react'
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

// Big enough for a thumb on a phone
const TAP = 'min-h-11'

const schema = z.object({
  email: z.string().trim().email('Escribe un correo completo, como nombre@gmail.com'),
  service_ids: z.array(z.string()).default([]),
})

// Compares two moments in time, so it works in any time zone.
const hasExpired = (iso) => new Date(iso) <= new Date()

const shortDate = (value) =>
  new Date(value).toLocaleDateString('es-CO', {
    day: 'numeric',
    month: 'long',
  })

const NO_INTERNET = 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'

const firstError = (error, fallback) => {
  const data = error.response?.data
  if (!data) return NO_INTERNET
  if (data.error) return data.error
  const messages = Object.values(data).flat()
  return typeof messages[0] === 'string' ? messages[0] : fallback
}

export default function ProfessionalsPage() {
  const queryClient = useQueryClient()
  const { data: me } = useMe()
  const [sent, setSent] = useState(null) // { email, link } of the invitation just sent
  const [leaving, setLeaving] = useState(null) // professional the owner wants to remove
  const [choosing, setChoosing] = useState(null) // professional whose services are being chosen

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

  const {
    register,
    handleSubmit,
    reset,
    setValue,
    setError,
    formState: { errors },
  } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { email: '', service_ids: [] },
  })

  // With a single service there is nothing to choose: mark it
  const onlyService = activeServices.length === 1 ? String(activeServices[0].id) : null
  useEffect(() => {
    if (onlyService) setValue('service_ids', [onlyService])
  }, [onlyService, setValue])

  const invite = useMutation({
    mutationFn: (data) =>
      api.post('/businesses/me/invitations/', {
        email: data.email,
        service_ids: data.service_ids.map(Number),
      }),
    onSuccess: ({ data }) => {
      setSent({ email: data.email, link: data.link })
      reset({ email: '', service_ids: onlyService ? [onlyService] : [] })
      refresh()
    },
    onError: (error) => {
      const message = firstError(error, 'No pudimos enviar la invitación.')
      if (error.response) setError('email', { message }, { shouldFocus: true })
      else toast.error(message)
    },
  })

  const resend = useMutation({
    mutationFn: (invitation) => api.post(`/businesses/me/invitations/${invitation.id}/resend/`),
    onSuccess: ({ data }) => {
      setSent({ email: data.email, link: data.link })
      refresh()
      window.scrollTo({ top: 0, behavior: 'smooth' })
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos enviar de nuevo la invitación.')),
  })

  const cancel = useMutation({
    mutationFn: (invitation) => api.delete(`/businesses/me/invitations/${invitation.id}/`),
    onSuccess: () => {
      toast.success('Invitación cancelada. El enlace ya no sirve.')
      refresh()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos cancelar la invitación.')),
  })

  const remove = useMutation({
    mutationFn: (professional) => api.delete(`/businesses/me/professionals/${professional.id}/`),
    onSuccess: () => {
      toast.success('Listo. Ya no puede entrar a la app ni recibir reservas nuevas.')
      setLeaving(null)
      refresh()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos quitarlo del equipo.')),
  })

  const joinMyself = useMutation({
    mutationFn: () => api.post('/businesses/me/professionals/', { email: me.email }),
    onSuccess: ({ data }) => {
      refresh()
      if (activeServices.length > 0) {
        toast.success('Listo, ya apareces en tu equipo. Elige tus servicios para recibir reservas.')
        setChoosing(data)
      } else {
        toast.success('Listo, ya apareces en tu equipo.')
      }
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos agregarte al equipo.')),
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
            Le llega un correo con un enlace para unirse. Solo verá sus propias citas.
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
                  autoComplete="off"
                  autoCapitalize="none"
                  autoCorrect="off"
                  className="h-11"
                  aria-invalid={!!errors.email}
                  aria-describedby={errors.email ? 'invite-email-error' : undefined}
                  {...register('email')}
                />
                {errors.email && (
                  <p id="invite-email-error" role="alert" className="text-sm text-red-600">
                    {errors.email.message}
                  </p>
                )}
              </div>
              <fieldset className="space-y-1">
                <legend className="text-sm font-medium">
                  ¿Qué servicios hace?{' '}
                  <span className="font-normal text-gray-600">(puedes cambiarlo después)</span>
                </legend>
                {activeServices.length === 0 ? (
                  <p className="text-sm text-gray-600">
                    Todavía no tienes servicios. Puedes invitarlo ahora y asignárselos después.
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
              <Button type="submit" className={`w-full gap-2 ${TAP}`} disabled={invite.isPending}>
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
            Invitaciones enviadas
          </h2>
          {pending.data.map((invitation) => (
            <div key={invitation.id} className="bg-white border rounded-lg p-4 space-y-3">
              <div>
                <p className="font-medium break-all">{invitation.email}</p>
                {hasExpired(invitation.expires_at) ? (
                  <p className="text-sm text-amber-800">
                    El enlace venció sin que la aceptara. Envíala de nuevo si todavía quieres
                    sumarla.
                  </p>
                ) : (
                  <p className="text-sm text-gray-600">
                    Todavía no la acepta. El enlace sirve hasta el{' '}
                    {shortDate(invitation.expires_at)}.
                  </p>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  className={TAP}
                  aria-label={`Enviar de nuevo la invitación a ${invitation.email}`}
                  onClick={() => resend.mutate(invitation)}
                  disabled={resend.isPending}
                >
                  Enviar de nuevo
                </Button>
                <Button
                  variant="ghost"
                  className={`text-red-700 ${TAP}`}
                  aria-label={`Cancelar la invitación a ${invitation.email}`}
                  onClick={() => cancel.mutate(invitation)}
                  disabled={cancel.isPending}
                >
                  Cancelar invitación
                </Button>
              </div>
            </div>
          ))}
        </section>
      )}

      {me && !me.professional_id && (
        <div className="bg-white border rounded-lg p-4 space-y-3">
          <p className="text-gray-700">
            ¿Tú también atiendes clientes? Agrégate a tu equipo para que te reserven citas.
          </p>
          <Button
            variant="outline"
            className={`w-full ${TAP}`}
            onClick={() => joinMyself.mutate()}
            disabled={joinMyself.isPending}
          >
            Agregarme al equipo
          </Button>
        </div>
      )}

      <section className="space-y-3" aria-labelledby="team-title">
        <h2 id="team-title" className="text-lg font-semibold text-gray-900">
          En tu equipo
        </h2>
        {team.isLoading && (
          <p className="text-gray-600" role="status">
            Cargando…
          </p>
        )}
        {team.data?.length === 0 && (
          <p className="text-gray-600">
            Todavía no hay nadie en tu equipo. Escribe un correo arriba para invitar a tu primer
            profesional.
          </p>
        )}
        {team.data?.map((professional) => {
          const isMe = professional.email === me?.email
          return (
            <div key={professional.id} className="bg-white border rounded-lg p-4 space-y-3">
              <div>
                <p className="font-medium">
                  {professional.full_name}
                  {isMe && <span className="text-gray-600 font-normal"> (tú)</span>}
                </p>
                <p className="text-sm text-gray-600">
                  {professional.services.length > 0
                    ? professional.services.map((service) => service.name).join(', ')
                    : 'Todavía no tiene servicios, por eso no recibe reservas.'}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {activeServices.length > 0 && (
                  <Button
                    variant="outline"
                    className={TAP}
                    aria-label={`Elegir los servicios de ${professional.full_name}`}
                    onClick={() => setChoosing(professional)}
                  >
                    Elegir servicios
                  </Button>
                )}
                {!isMe && (
                  <Button
                    variant="ghost"
                    className={`text-red-700 ${TAP}`}
                    aria-label={`Quitar a ${professional.full_name} del equipo`}
                    onClick={() => setLeaving(professional)}
                  >
                    Quitar del equipo
                  </Button>
                )}
              </div>
            </div>
          )
        })}
      </section>

      <ServicesDialog
        key={choosing?.id ?? 'none'}
        professional={choosing}
        services={activeServices}
        onClose={() => setChoosing(null)}
        onSaved={refresh}
      />

      <Dialog open={!!leaving} onOpenChange={(open) => !open && setLeaving(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>¿Quitar a {leaving?.full_name} del equipo?</DialogTitle>
            <DialogDescription>
              Ya no podrá entrar a la app ni recibir reservas nuevas. Las citas que ya tiene
              agendadas siguen en tu agenda. Si quieres que vuelva, invítalo otra vez.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <DialogClose asChild>
              <Button variant="outline" className={TAP}>
                No, dejarlo
              </Button>
            </DialogClose>
            <Button
              variant="destructive"
              className={TAP}
              onClick={() => remove.mutate(leaving)}
              disabled={remove.isPending}
            >
              Sí, quitar
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function ServicesDialog({ professional, services, onClose, onSaved }) {
  // A new dialog per professional (key below), so it starts from their current services
  const [picked, setPicked] = useState(
    () => professional?.services.map((service) => service.id) ?? [],
  )

  const save = useMutation({
    mutationFn: () =>
      api.put(`/businesses/me/professionals/${professional.id}/`, {
        service_ids: picked,
      }),
    onSuccess: () => {
      toast.success('Servicios guardados.')
      onSaved()
      onClose()
    },
    onError: (error) => toast.error(firstError(error, 'No pudimos guardar los servicios.')),
  })

  const toggle = (id) =>
    setPicked((current) =>
      current.includes(id) ? current.filter((x) => x !== id) : [...current, id],
    )

  return (
    <Dialog open={!!professional} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Servicios de {professional?.full_name}</DialogTitle>
          <DialogDescription>
            Marca lo que hace. Los clientes solo podrán reservarle estos servicios.
          </DialogDescription>
        </DialogHeader>
        <fieldset className="space-y-1">
          <legend className="sr-only">Servicios</legend>
          {services.map((service) => (
            <label key={service.id} className="flex items-center gap-3 text-sm min-h-11">
              <input
                type="checkbox"
                className="size-5"
                checked={picked.includes(service.id)}
                onChange={() => toggle(service.id)}
              />
              {service.name}
            </label>
          ))}
        </fieldset>
        <DialogFooter>
          <DialogClose asChild>
            <Button variant="outline" className={TAP}>
              Cancelar
            </Button>
          </DialogClose>
          <Button className={TAP} onClick={() => save.mutate()} disabled={save.isPending}>
            {save.isPending ? 'Guardando…' : 'Guardar'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}

// After sending: the email is on its way, and WhatsApp is one tap away (wa.me, no API)
function SentCard({ sent, business, onDone }) {
  const heading = useRef(null)
  useEffect(() => heading.current?.focus(), [])
  const message = `Hola, soy de ${business ?? 'mi negocio'}. Te invito a unirte al equipo en Agenda para ver tus citas. Abre este enlace y crea tu cuenta: ${sent.link}`
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(sent.link)
      toast.success('Enlace copiado. Pégalo en WhatsApp.')
    } catch {
      toast.error('No pudimos copiarlo. Usa el botón de WhatsApp.')
    }
  }
  return (
    <div className="space-y-4" role="status">
      <p ref={heading} tabIndex={-1} className="text-gray-700 outline-none">
        Listo, le enviamos la invitación a <strong className="break-all">{sent.email}</strong>.
      </p>
      <p className="text-gray-700">¿Quieres avisarle también? Mándale el enlace por WhatsApp:</p>
      <div className="space-y-1">
        <Button
          asChild
          className={`w-full gap-2 bg-green-700 hover:bg-green-800 text-white ${TAP}`}
        >
          <a
            href={`https://wa.me/?text=${encodeURIComponent(message)}`}
            target="_blank"
            rel="noreferrer"
          >
            <MessageCircle size={18} aria-hidden="true" />
            Enviar por WhatsApp
          </a>
        </Button>
        <p className="text-sm text-gray-600 text-center">
          Elige el contacto en WhatsApp y toca enviar.
        </p>
      </div>
      <Button variant="outline" className={`w-full gap-2 ${TAP}`} onClick={copy}>
        <Copy size={18} aria-hidden="true" />
        Copiar enlace
      </Button>
      <p className="text-sm text-gray-600">
        El enlace sirve 7 días y es solo para esta persona: con él crea su cuenta en tu equipo.
      </p>
      <Button variant="ghost" className={`w-full ${TAP}`} onClick={onDone}>
        Invitar a otra persona
      </Button>
    </div>
  )
}
