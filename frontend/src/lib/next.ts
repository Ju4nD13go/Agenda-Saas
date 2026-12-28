// Where to go after logging in. Only pages of this app that ask to log in first are accepted
// (an invitation, confirming the email), so a link like /login?next=https://otro-sitio.com
// can't send people somewhere else.
const ALLOWED = [/^\/invitacion\/[\w-]+$/, /^\/confirmar-correo\/[\w:-]+$/]

export function nextPage(search: string): string {
  const next = new URLSearchParams(search).get('next') ?? ''
  return ALLOWED.some((page) => page.test(next)) ? next : '/dashboard'
}
