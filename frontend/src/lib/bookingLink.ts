// The address of a business's public booking page: the one link the owner shares with clients.
// It is built here only, so the sidebar, the share button and the QR always agree.
export function bookingLink(slug: string, origin: string = publicAddress()): string {
  // encodeURIComponent: a slug stays one piece of the address (a "/" in it can't add more)
  return `${origin}/book/${encodeURIComponent(slug)}`
}

// The same link without "https://": easier to read, and it still works when typed
export function shortLink(link: string): string {
  return link.replace(/^https?:\/\//, '')
}

// A printed QR stays up for years: in production it must carry the app's real address
// (VITE_PUBLIC_URL, given when building), not the one the panel happened to be opened on.
// While developing, the address in the browser.
function publicAddress(): string {
  const configured: string | undefined = import.meta.env.VITE_PUBLIC_URL
  return (configured || window.location.origin).replace(/\/+$/, '')
}
