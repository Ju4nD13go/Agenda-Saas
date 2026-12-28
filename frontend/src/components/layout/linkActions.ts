import toast from 'react-hot-toast'

export const COPIED = 'Copiamos tu link. Pégalo en WhatsApp o donde quieras.'
export const COPY_FAILED = 'No pudimos copiarlo. Selecciona el link y cópialo a mano.'

// Copies the booking link and says so. Some browsers don't let a page copy (an old phone,
// a page without https): then it returns false so the screen can show the link to copy by hand.
export async function copyLink(link: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(link)
    toast.success(COPIED)
    return true
  } catch {
    toast.error(COPY_FAILED, { duration: 6000 }) // it has instructions: time to read them
    return false
  }
}

// Opens the phone's share menu (WhatsApp, Instagram…) with the link ready.
// Without that menu (most computers) it copies the link instead.
// 'failed': nothing worked and the screen should show the link.
export async function shareLink(name: string, link: string): Promise<'done' | 'failed'> {
  if (typeof navigator.share !== 'function') {
    return (await copyLink(link)) ? 'done' : 'failed'
  }
  try {
    await navigator.share({ title: name, text: `Reserva tu cita en ${name}:`, url: link })
  } catch (error) {
    // The person closed the menu: that is a choice, not a problem
    if (error instanceof DOMException && error.name === 'AbortError') return 'done'
    return (await copyLink(link)) ? 'done' : 'failed'
  }
  return 'done'
}
