import { useState } from 'react'
import { CalendarCheck, Plus } from 'lucide-react'

import ChoiceChip from '@/components/ChoiceChip'
import Field from '@/components/Field'
import KpiCard from '@/components/KpiCard'
import StatusBadge from '@/components/StatusBadge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'

/*
 * /dev/ui: the base pieces of the design, in light and dark, to compare with
 * docs/design/mockups/Main.dc.html. Only exists with `npm run dev` (see App.jsx).
 * CI looks for `data-dev-ui-page` in the production build to prove this page is not there:
 * don't remove that attribute.
 */

// The example error says what happened and how to fix it, with an example
function phoneError(value: string): string | undefined {
  const digits = value.replace(/\D/g, '').length
  if (digits === 10) return undefined
  if (digits < 10) return `Te faltan ${10 - digits} números. El celular tiene 10, como 300 123 4567.`
  return `Sobran ${digits - 10} números. El celular tiene 10, como 300 123 4567.`
}

const SWATCHES = [
  { name: 'Confianza', hex: '#0E6B63', className: 'bg-primary' },
  { name: 'Confianza suave', hex: '#E3F1EE', className: 'bg-primary-soft' },
  { name: 'Alegría', hex: '#E8603C', className: 'bg-joy' },
  { name: 'Tinta', hex: '#1B1A17', className: 'bg-foreground' },
  { name: 'Crema', hex: '#FAF8F4', className: 'bg-background border border-border-strong' },
  { name: 'Superficie', hex: '#FFFFFF', className: 'bg-card border border-border-strong' },
]

const PRINCIPLES = [
  ['Rápida.', 'El cliente reserva en 3 toques y el dueño configura todo en 5 minutos.'],
  ['Cálida.', 'Habla como el negocio del barrio: "Tu cita quedó lista", nunca "Operación exitosa".'],
  ['De cada negocio.', 'La página de reserva toma el logo y el color de cada negocio; nuestra marca queda discreta.'],
]

function SectionTitle({ children }: { children: string }) {
  return (
    <h2 className="font-sans text-[13px] font-semibold tracking-[0.08em] text-muted-foreground uppercase">
      {children}
    </h2>
  )
}

function Brand() {
  return (
    <div className="flex flex-col gap-7">
      <div className="flex flex-wrap items-center gap-3">
        <span className="flex size-12 items-center justify-center rounded-[14px] bg-primary text-primary-foreground">
          <CalendarCheck aria-hidden="true" className="size-[26px]" />
        </span>
        <span className="font-heading text-[30px] font-extrabold tracking-[-0.02em]">agenda</span>
        <span className="rounded-full border border-border-strong px-2.5 py-[3px] text-xs font-semibold text-muted-foreground">
          nombre de trabajo
        </span>
      </div>
      <h1 className="text-[34px] leading-[1.08] font-extrabold tracking-[-0.025em] md:text-[44px]">
        Tu agenda llena, sin perseguir clientes por chat.
      </h1>
      <p className="text-[17px] leading-[1.55] text-muted-foreground">
        Una dirección cálida y confiable: crema de fondo para que se sienta cercana, verde azulado para la
        confianza y coral solo en los momentos de alegría, como una reserva confirmada.
      </p>
      <ol className="mt-1 flex flex-col gap-3.5">
        {PRINCIPLES.map(([title, text], i) => (
          <li key={title} className="flex items-start gap-3.5">
            <span className="flex size-7 flex-none items-center justify-center rounded-lg bg-primary-soft text-sm font-bold text-primary">
              {i + 1}
            </span>
            <p>
              <strong>{title}</strong> {text}
            </p>
          </li>
        ))}
      </ol>
    </div>
  )
}

function Colors() {
  return (
    <section className="flex flex-col gap-3.5">
      <SectionTitle>Color</SectionTitle>
      <div className="grid grid-cols-3 gap-3 md:grid-cols-6">
        {SWATCHES.map((swatch) => (
          <div key={swatch.name} className="flex flex-col gap-2">
            <div className={`h-[72px] rounded-lg ${swatch.className}`} />
            <span className="text-[13px] font-semibold">{swatch.name}</span>
            <span className="text-xs text-muted-foreground">{swatch.hex}</span>
          </div>
        ))}
      </div>
    </section>
  )
}

function Type() {
  const row = 'flex flex-col gap-1 border-b border-border pb-2.5 md:flex-row md:items-baseline md:gap-5'
  const name = 'w-[150px] flex-none text-xs text-muted-foreground'
  return (
    <section className="flex flex-col gap-3">
      <SectionTitle>Tipografía</SectionTitle>
      <div className={row}>
        <span className={name}>Plus Jakarta Sans 800</span>
        <span className="font-heading text-[32px] font-extrabold tracking-[-0.02em]">Agenda de hoy</span>
      </div>
      <div className={row}>
        <span className={name}>Plus Jakarta Sans 700</span>
        <span className="font-heading text-xl font-bold">Corte clásico · 30 min</span>
      </div>
      <div className="flex flex-col gap-1 md:flex-row md:items-baseline md:gap-5">
        <span className={name}>Inter 400 / 500</span>
        <span>Te enviamos un recordatorio un día antes de tu cita.</span>
      </div>
    </section>
  )
}

/** Every base piece, so the same block can be shown in light and in dark */
function Components() {
  const [duration, setDuration] = useState(30)
  const [phone, setPhone] = useState('300 123')
  return (
    <section className="flex flex-col gap-3.5">
      <SectionTitle>Componentes</SectionTitle>

      <div className="flex flex-wrap items-center gap-3">
        <Button size="lg">Reservar cita</Button>
        <Button size="lg" variant="outline">
          Reprogramar
        </Button>
        <Button size="lg" variant="ghost" className="px-[18px]">
          Ver detalles
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Button size="sm" variant="outline">
          Pequeño · 40 px
        </Button>
        <Button>Normal · 44 px</Button>
        <Button size="xl">
          <Plus aria-hidden="true" /> Grande · 52 px
        </Button>
        <Button variant="dark">Ir a mi agenda</Button>
        <Button variant="destructive">Cancelar cita</Button>
        <Button variant="link">Ver mi página</Button>
        <Button disabled>No disponible</Button>
      </div>

      <div className="flex flex-wrap gap-2.5">
        {(['confirmed', 'pending', 'completed', 'no_show', 'cancelled'] as const).map((status) => (
          <StatusBadge key={status} status={status} />
        ))}
      </div>

      <div className="flex flex-wrap gap-2">
        {[30, 45, 60].map((minutes) => (
          <ChoiceChip key={minutes} selected={duration === minutes} onClick={() => setDuration(minutes)}>
            {minutes} min
          </ChoiceChip>
        ))}
        <ChoiceChip
          selected={false}
          avatar={
            <span className="flex size-7 items-center justify-center rounded-full bg-sand text-xs font-bold text-foreground">
              CR
            </span>
          }
        >
          Camilo
        </ChoiceChip>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Tu celular" help="Solo lo usamos para avisarte de tu cita.">
          <Input type="tel" inputMode="tel" defaultValue="300 123 4567" />
        </Field>
        <Field label="Celular de tu negocio" error={phoneError(phone)}>
          <Input type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
        </Field>
      </div>

      <div className="flex flex-col gap-3">
        <label className="flex items-center justify-between gap-4 rounded-xl border border-border bg-card px-4 py-3">
          <span>
            <span className="block font-semibold">Corte clásico</span>
            <span className="text-[13px] text-muted-foreground">Visible en tu página</span>
          </span>
          <Switch defaultChecked aria-label="Visible en tu página: Corte clásico" />
        </label>
        <label className="flex items-center justify-between gap-4 rounded-xl border border-border bg-card px-4 py-3">
          <span>
            <span className="block font-semibold text-muted-foreground">Tinte completo</span>
            <span className="text-[13px] text-muted-foreground">Oculto: no aparece en tu página</span>
          </span>
          <Switch aria-label="Visible en tu página: Tinte completo" />
        </label>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <KpiCard label="Citas de hoy" value="11" />
        <KpiCard label="Reservadas por el link" value="7" note="3 más que ayer" good />
        <KpiCard label="Ingresos esperados" value="$385.000" />
        <KpiCard label="Espacios libres" value="6" note="Entre 2 y 5 p. m." />
      </div>
    </section>
  )
}

export default function UiPage() {
  return (
    <main data-dev-ui-page="" className="min-h-screen bg-background text-foreground">
      <div className="mx-auto grid max-w-[1280px] gap-10 px-5 py-10 md:px-16 md:py-14 lg:grid-cols-[440px_minmax(0,1fr)] lg:gap-16">
        <Brand />
        <div className="flex min-w-0 flex-col gap-8">
          <Colors />
          <Type />
          <Components />
        </div>
      </div>

      <div className="dark bg-background text-foreground">
        <div className="mx-auto flex max-w-[1280px] flex-col gap-8 px-5 py-10 md:px-16 md:py-14">
          <p className="font-heading text-2xl font-extrabold">Modo oscuro</p>
          <Components />
        </div>
      </div>
    </main>
  )
}
