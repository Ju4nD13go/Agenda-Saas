import { isAxiosError } from 'axios'

// The same words for the same problem on every screen
export const NO_CONNECTION = 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
export const OUR_SIDE = 'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.'

// The server's answer (401, 429…), or undefined when it never answered (no internet)
export function statusOf(error: unknown): number | undefined {
  return isAxiosError(error) ? error.response?.status : undefined
}
