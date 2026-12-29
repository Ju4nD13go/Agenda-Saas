// "Crear cuenta" asks for one "Tu nombre" field (fewer things to fill in); the account keeps
// a name and a surname. The first word is the name and the rest the surname, so the full
// name reads exactly as the person wrote it.
export function splitName(value: string): { first_name: string; last_name: string } {
  const [first = '', ...rest] = value.trim().split(/\s+/)
  return { first_name: first, last_name: rest.join(' ') }
}
