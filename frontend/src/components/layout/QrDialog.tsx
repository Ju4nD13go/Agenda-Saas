import { Download } from 'lucide-react'
import { QRCodeSVG } from 'qrcode.react'
import { useId, useRef, type ReactNode } from 'react'
import toast from 'react-hot-toast'

import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'

import { copyLink } from './linkActions'

type QrDialogProps = {
  link: string
  slug: string
  // The button that opens it; without one, open and onOpenChange control it
  trigger?: ReactNode
  open?: boolean
  onOpenChange?: (open: boolean) => void
  // Opens with the link selected, ready to copy by hand (when copying didn't work)
  selectLink?: boolean
  // Without a trigger, where the focus goes back when it closes
  returnFocus?: () => HTMLElement | null
}

// The QR code of the booking page, to print or put up in the shop.
// Settings (design PR 8) uses it too.
export default function QrDialog({ link, slug, trigger, open, onOpenChange, selectLink, returnFocus }: QrDialogProps) {
  const content = useRef<HTMLDivElement>(null)
  const qr = useRef<SVGSVGElement>(null)
  const field = useRef<HTMLInputElement>(null)
  const fieldId = useId()

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      {trigger && <DialogTrigger asChild>{trigger}</DialogTrigger>}
      <DialogContent
        ref={content}
        className="gap-5 p-6 sm:max-w-sm"
        onOpenAutoFocus={(event: Event) => {
          // By default the focus would land on the link and select it: on a phone that pops up
          // the selection handles for no reason. Only when the link has to be copied by hand.
          event.preventDefault()
          if (selectLink) field.current?.focus()
          else content.current?.focus()
        }}
        onCloseAutoFocus={(event: Event) => {
          const to = returnFocus?.()
          if (!to) return
          event.preventDefault()
          to.focus()
        }}
      >
        <DialogHeader>
          <DialogTitle className="text-xl font-bold">Tu código QR</DialogTitle>
          <DialogDescription className="text-[0.9375rem] text-muted-foreground">
            Imprímelo y pégalo en tu local. Tus clientes lo escanean con la cámara del celular y llegan a tu página
            para reservar.
          </DialogDescription>
        </DialogHeader>

        {/* Always dark on white, in light or dark mode: it is what phone cameras read best */}
        <div className="mx-auto rounded-2xl border border-border bg-white p-4">
          <QRCodeSVG
            ref={qr}
            value={link}
            size={208}
            level="M"
            marginSize={0}
            fgColor="#1B1A17"
            bgColor="#FFFFFF"
            role="img"
            aria-label="Código QR de tu página de reservas"
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <label htmlFor={fieldId} className="text-sm font-semibold">
            Tu link de reservas
          </label>
          <div className="flex gap-2">
            <Input
              ref={field}
              id={fieldId}
              value={link}
              readOnly
              onFocus={(event) => event.currentTarget.select()}
              className="min-w-0 flex-1"
            />
            <Button
              variant="outline"
              onClick={async () => {
                if (!(await copyLink(link))) field.current?.select()
              }}
            >
              Copiar
            </Button>
          </div>
        </div>

        <Button size="lg" onClick={() => qr.current && downloadQr(qr.current, `codigo-qr-${slug}.png`)}>
          <Download aria-hidden="true" />
          Descargar imagen
        </Button>
      </DialogContent>
    </Dialog>
  )
}

// Draws the QR big, on white with a border, and saves it as a PNG that prints sharp
function downloadQr(svg: SVGSVGElement, fileName: string) {
  const failed = () => toast.error('No pudimos crear la imagen. Toma una captura de pantalla del código.')
  const image = new Image()
  image.onerror = failed
  image.onload = () => {
    const size = 1024
    const border = 96
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = size + 2 * border
    const context = canvas.getContext('2d')
    if (!context) return failed()
    context.fillStyle = '#FFFFFF'
    context.fillRect(0, 0, canvas.width, canvas.height)
    context.drawImage(image, border, border, size, size)
    canvas.toBlob((blob) => {
      if (!blob) return failed()
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = fileName
      // Some browsers only download from a link that is on the page
      document.body.append(anchor)
      anchor.click()
      anchor.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    }, 'image/png')
  }
  image.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(new XMLSerializer().serializeToString(svg))}`
}
