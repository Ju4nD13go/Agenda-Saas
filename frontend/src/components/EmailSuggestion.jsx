import { suggestEmail } from '../lib/emailSuggestion'

// Under an email field, once the person leaves it. It never blocks: some people do use an
// unusual address.
export default function EmailSuggestion({ email, onUse }) {
  const suggestion = suggestEmail(email)
  return (
    <div aria-live="polite">
      {suggestion && (
        <p className="text-sm text-amber-800">
          ¿Quisiste decir <strong className="break-words">{suggestion}</strong>?{' '}
          <button
            type="button"
            className="inline-flex min-h-11 items-center font-semibold underline"
            onClick={() => onUse(suggestion)}
          >
            Sí, usar ese
          </button>
        </p>
      )}
    </div>
  )
}
