import { useId, useRef } from 'react'

import { Button } from '@/components/ui/button'
import { useBusiness } from '@/hooks/useBusiness'
import { bookingLink, shortLink } from '@/lib/bookingLink'
import { cn } from '@/lib/utils'

import { copyLink } from './linkActions'
import QrDialog from './QrDialog'

// "Tu link de reservas" at the bottom of the sidebar: always at hand to paste in a chat
export default function BookingLinkCard({ className }: { className?: string }) {
  const { data: business, isError } = useBusiness()
  const text = useRef<HTMLSpanElement>(null)
  const titleId = useId()
  const link = business ? bookingLink(business.slug) : null

  return (
    <section
      data-slot="booking-link-card"
      aria-labelledby={titleId}
      className={cn('flex flex-col gap-2.5 rounded-[14px] bg-muted p-3.5', className)}
    >
      <h2 id={titleId} className="font-sans text-[13px] font-semibold text-foreground">
        Tu link de reservas
      </h2>
      {business && link ? (
        <>
          {/* select-all: one tap selects the whole link, to copy it by hand */}
          <span ref={text} className="text-[13px] break-all text-foreground select-all">
            {shortLink(link)}
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              className="flex-1 px-2"
              onClick={async () => {
                if (!(await copyLink(link)) && text.current) window.getSelection()?.selectAllChildren(text.current)
              }}
            >
              Copiar
            </Button>
            <QrDialog
              link={link}
              slug={business.slug}
              trigger={
                <Button variant="outline" className="flex-1 px-2">
                  Ver QR
                </Button>
              }
            />
          </div>
        </>
      ) : (
        <p role="status" className="text-[13px] text-muted-foreground">
          {isError ? 'No pudimos cargarlo. Revisa tu internet.' : 'Cargando…'}
        </p>
      )}
    </section>
  )
}
