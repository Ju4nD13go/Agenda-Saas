import { useMutation } from '@tanstack/react-query'
import { isAxiosError } from 'axios'
import { useState } from 'react'
import toast from 'react-hot-toast'

import { usersMeConfirmEmailResendCreate } from '@/api/generated/users/users'
import ChangeEmailForm from '@/components/ChangeEmailForm'
import { Button } from '@/components/ui/button'
import { suggestEmail } from '@/lib/emailSuggestion'

// Until the email is confirmed: a friendly reminder, nothing is blocked. A mistyped email
// never gets the link, so this is where the person notices and fixes it.
export default function EmailReminder({ email }: { email: string }) {
  const [fixing, setFixing] = useState(false)
  const suggestion = suggestEmail(email)
  const resend = useMutation({
    mutationFn: () => usersMeConfirmEmailResendCreate(),
    onSuccess: () => toast.success(`Te enviamos el correo a ${email}. Si no lo ves, mira en la carpeta de spam.`),
    onError: (error) =>
      toast.error(
        !isAxiosError(error) || !error.response
          ? 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
          : error.response.status === 429
            ? 'Ya te enviamos varios correos. Espera un rato y revisa también la carpeta de spam.'
            : 'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.',
      ),
  })

  return (
    <section
      aria-label="Confirma tu correo"
      className="mb-6 max-w-2xl space-y-3 rounded-xl border border-status-pending bg-status-pending-bg p-4 text-status-pending-fg"
    >
      <p>
        <strong>Confirma tu correo</strong> para recibir los avisos de tus citas y recuperar tu contraseña. Te
        escribimos a <strong className="break-words">{email}</strong>.
      </p>
      {fixing ? (
        <ChangeEmailForm
          initialEmail={suggestion ?? email}
          onDone={(data: { message: string }) => {
            setFixing(false)
            toast.success(data.message)
          }}
          onCancel={() => setFixing(false)}
        />
      ) : (
        <>
          {/* A likely typo: fixing it comes first, sending again would go to the wrong inbox */}
          {suggestion && (
            <p>
              ¿Quisiste decir <strong className="break-words">{suggestion}</strong>?
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            {suggestion && <Button onClick={() => setFixing(true)}>Sí, corregirlo</Button>}
            <Button
              variant={suggestion ? 'ghost' : 'outline'}
              onClick={() => resend.mutate()}
              disabled={resend.isPending || resend.isSuccess}
            >
              {resend.isPending
                ? 'Enviando…'
                : resend.isSuccess
                  ? 'Enviado, revisa tu correo'
                  : 'Enviarme el correo otra vez'}
            </Button>
            {!suggestion && (
              <Button variant="outline" onClick={() => setFixing(true)}>
                Corregir mi correo
              </Button>
            )}
          </div>
        </>
      )}
    </section>
  )
}
