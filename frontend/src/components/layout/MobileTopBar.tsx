import { Share2 } from 'lucide-react'
import { useRef, useState } from 'react'

import AppLogo from '@/components/AppLogo'
import { Button } from '@/components/ui/button'
import { useBusiness } from '@/hooks/useBusiness'
import { useMe } from '@/hooks/useMe'
import { bookingLink } from '@/lib/bookingLink'

import AccountMenu from './AccountMenu'
import { shareLink } from './linkActions'
import QrDialog from './QrDialog'

// The top of the phone (below 768 px): the business, "Compartir" for the booking link,
// and your account (with the QR and "Cerrar sesión").
export default function MobileTopBar() {
  const { data: me } = useMe()
  const { data: business } = useBusiness()
  const [qr, setQr] = useState<{ open: boolean; selectLink?: boolean }>({ open: false })
  const [sharing, setSharing] = useState(false)
  // The button that opened the QR gets the focus back when it closes
  const opener = useRef<HTMLElement | null>(null)
  const link = business ? bookingLink(business.slug) : null
  const name = business?.name ?? me?.business_name

  const openQr = (from: HTMLElement | null, selectLink = false) => {
    opener.current = from
    setQr({ open: true, selectLink })
  }

  return (
    <header
      data-slot="mobile-top-bar"
      className="sticky top-0 z-30 flex items-center gap-2 border-b border-border bg-background px-4 pt-[max(env(safe-area-inset-top),0.625rem)] pb-2.5 md:hidden"
    >
      {/* With a business, its name says where you are: the room goes to the name */}
      {name ? <p className="min-w-0 flex-1 truncate font-semibold">{name}</p> : <AppLogo className="flex-1" />}
      {business && link && (
        <>
          <Button
            variant="outline"
            disabled={sharing}
            onClick={async (event) => {
              const button = event.currentTarget
              setSharing(true)
              // Nothing worked (no share menu, no copying): the QR window shows the link to copy by hand
              if ((await shareLink(business.name, link)) === 'failed') openQr(button, true)
              setSharing(false)
            }}
          >
            <Share2 aria-hidden="true" />
            Compartir
          </Button>
          <QrDialog
            link={link}
            slug={business.slug}
            open={qr.open}
            onOpenChange={(open) => setQr({ open })}
            selectLink={qr.selectLink}
            returnFocus={() => opener.current}
          />
        </>
      )}
      {me && (
        <AccountMenu
          me={me}
          business={business}
          variant="top"
          onShowQr={link ? (trigger) => openQr(trigger) : undefined}
        />
      )}
    </header>
  )
}
