// The backend (AUTH_PASSWORD_VALIDATORS) has the final word: it also rejects common passwords
// and passwords that look like the person's name or email.
type PasswordRule = { label: string; test: (value: string) => boolean }

export const passwordRules: PasswordRule[] = [
  { label: 'Tiene 8 caracteres o más', test: (value) => value.length >= 8 },
  { label: 'Incluye al menos una letra', test: (value) => /\p{L}/u.test(value) },
]

export const meetsPasswordRules = (value: string) =>
  passwordRules.every((rule) => rule.test(value))
