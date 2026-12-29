import { Check } from 'lucide-react'
import type { ReactNode } from 'react'

import AppLogo from '@/components/AppLogo'

// Only what is true today in the beta: change them when the app does more
const BENEFITS = [
  'Tus clientes reservan solos desde un link, a cualquier hora.',
  'Cero citas cruzadas entre tu equipo.',
  'Te avisamos por correo de cada reserva nueva.',
]

// The frame of "Entrar" and "Crear cuenta" (DESIGN.md §4.1, Login.dc.html and Registro.dc.html).
// Computer: the green panel on the left, the form on the right.
// Phone: the form first, so whoever comes back doesn't scroll to find it, and the panel below.
export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col bg-background lg:flex-row">
      <main className="flex flex-col px-5 pt-6 pb-10 lg:order-2 lg:flex-1 lg:items-center lg:justify-center lg:px-6 lg:py-10">
        <AppLogo className="mb-8 lg:hidden" />
        <div className="mx-auto w-full max-w-[400px]">{children}</div>
      </main>
      <BrandPanel />
    </div>
  )
}

function BrandPanel() {
  return (
    <section
      aria-label="Qué es agenda"
      className="flex flex-col gap-8 bg-primary px-6 py-8 text-primary-foreground lg:order-1 lg:flex-1 lg:px-12 lg:py-10"
    >
      <AppLogo onPrimary className="hidden lg:flex" />
      <div className="flex flex-col gap-6 lg:my-auto lg:max-w-[520px] lg:gap-7">
        <span className="self-start rounded-full bg-primary-foreground/10 px-3 py-[5px] text-[13px] font-semibold">
          Beta gratuita
        </span>
        <p className="font-heading text-[28px] leading-[1.1] font-extrabold tracking-[-0.02em] lg:text-[40px]">
          Tu agenda llena, sin perseguir clientes por chat.
        </p>
        <ul className="flex flex-col gap-3.5">
          {BENEFITS.map((benefit) => (
            <li key={benefit} className="flex items-start gap-3 text-base leading-[1.45]">
              <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary-foreground/20">
                <Check aria-hidden="true" className="size-3.5" strokeWidth={3} />
              </span>
              {benefit}
            </li>
          ))}
        </ul>
        {/* An example of what arrives: a picture, not information, so it is not read aloud */}
        <div
          aria-hidden="true"
          className="hidden items-center gap-3 self-start rounded-2xl bg-card p-3.5 pr-5 text-foreground shadow-[0_10px_30px_rgba(0,0,0,0.18)] lg:flex"
        >
          <span className="flex size-10 items-center justify-center rounded-xl bg-joy text-primary-foreground">
            <Check className="size-3.5" strokeWidth={3} />
          </span>
          <span className="flex flex-col gap-0.5">
            <span className="text-sm font-semibold">Nueva reserva · Andrés</span>
            <span className="text-[13px] text-muted-foreground">Corte + barba · mar 22, 10:30 a. m.</span>
          </span>
        </div>
      </div>
    </section>
  )
}
