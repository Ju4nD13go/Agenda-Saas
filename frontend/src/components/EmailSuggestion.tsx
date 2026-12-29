import { suggestEmail } from '@/lib/emailSuggestion'

// Under an email field, once the person leaves it. It never blocks: some people do use an
// unusual address.
export default function EmailSuggestion({ email, onUse }: { email: string; onUse: (suggestion: string) => void }) {
  const suggestion = suggestEmail(email)
  return (
    <div aria-live="polite">
      {suggestion && (
        <p className="text-sm text-status-pending-fg">
          ¿Quisiste decir <strong className="break-words">{suggestion}</strong>?{' '}
          <button
            type="button"
            className="inline-flex min-h-11 items-center rounded font-semibold underline outline-none focus-visible:ring-2 focus-visible:ring-ring"
            onClick={() => onUse(suggestion)}
          >
            Sí, usar ese
          </button>
        </p>
      )}
    </div>
  )
}
