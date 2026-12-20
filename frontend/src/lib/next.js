// Where to go after logging in. Only an invitation page of this app is accepted, so a link
// like /login?next=https://otro-sitio.com can't send people somewhere else.
export function nextPage(search) {
  const next = new URLSearchParams(search).get('next') ?? ''
  return /^\/invitacion\/[\w-]+$/.test(next) ? next : '/dashboard'
}
