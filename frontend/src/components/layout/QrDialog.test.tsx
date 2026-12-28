import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import toast, { Toaster } from 'react-hot-toast'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import QrDialog from './QrDialog'

// jsdom draws nothing: the picture, the canvas and the file are stand-ins that record what was asked
const drawn: unknown[][] = []
let loads = true

class FakeImage {
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  src = ''
  constructor() {
    queueMicrotask(() => (loads ? this.onload?.() : this.onerror?.()))
  }
}

let saved: { name: string; href: string; inPage: boolean } | null = null

beforeEach(() => {
  drawn.length = 0
  loads = true
  saved = null
  vi.stubGlobal('Image', FakeImage)
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
    fillRect: () => {},
    drawImage: (...args: unknown[]) => drawn.push(args),
  } as unknown as CanvasRenderingContext2D)
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => done(new Blob(['png'])))
  URL.createObjectURL = vi.fn(() => 'blob:qr')
  URL.revokeObjectURL = vi.fn()
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    saved = { name: this.download, href: this.href, inPage: this.isConnected }
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  toast.remove()
})

function openQr() {
  const user = userEvent.setup()
  render(
    <>
      <Toaster />
      <QrDialog link="https://agenda.co/book/la-esquina" slug="la-esquina" open onOpenChange={() => {}} />
    </>,
  )
  return user
}

describe('QrDialog: "Descargar imagen"', () => {
  it('saves the QR as a big PNG, named after the business', async () => {
    const user = openQr()

    await user.click(screen.getByRole('button', { name: 'Descargar imagen' }))

    await vi.waitFor(() => expect(saved).not.toBeNull())
    // Some browsers only download a link that is on the page
    expect(saved).toEqual({ name: 'codigo-qr-la-esquina.png', href: 'blob:qr', inPage: true })
    expect(drawn[0]?.slice(1)).toEqual([96, 96, 1024, 1024]) // with a white border to print
    expect(document.querySelector('a[download]')).toBeNull() // and nothing left behind
  })

  it('says what to do when the image can’t be made', async () => {
    loads = false
    const user = openQr()

    await user.click(screen.getByRole('button', { name: 'Descargar imagen' }))

    expect(
      await screen.findByText('No pudimos crear la imagen. Toma una captura de pantalla del código.'),
    ).toBeInTheDocument()
    expect(saved).toBeNull()
  })
})
