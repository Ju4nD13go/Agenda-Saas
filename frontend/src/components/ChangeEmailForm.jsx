import { useEffect, useId } from 'react'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import api from '../services/api'
import EmailSuggestion from './EmailSuggestion'
import PasswordInput from './PasswordInput'
import { Button } from './ui/button'
import { Input } from './ui/input'
import { Label } from './ui/label'

const schema = z.object({
  email: z.string().trim().email('Escribe un correo completo, como nombre@gmail.com'),
  password: z.string().min(1, 'Escribe tu contraseña'),
})

function problem(error) {
  if (!error.response) return 'No pudimos conectarnos. Revisa tu internet e inténtalo de nuevo.'
  if (error.response.status === 429) {
    return 'Hiciste varios intentos seguidos. Inténtalo más tarde.'
  }
  return (
    error.response.data?.error ??
    'Tuvimos un problema de nuestro lado. Inténtalo de nuevo en unos minutos.'
  )
}

// Fixes a mistyped email while it is unconfirmed. The password is asked again, so a session
// left open on someone else's phone can't move the account to another address.
export default function ChangeEmailForm({ initialEmail = '', onDone, onCancel }) {
  const id = useId()
  const queryClient = useQueryClient()
  const {
    register,
    handleSubmit,
    setError,
    setValue,
    setFocus,
    control,
    formState: { errors, touchedFields },
  } = useForm({
    resolver: zodResolver(schema),
    defaultValues: { email: initialEmail, password: '' },
  })
  const email = useWatch({ control, name: 'email' })
  // The button that opened the form is gone: the focus goes to the first field
  useEffect(() => setFocus('email'), [setFocus])

  const save = useMutation({
    mutationFn: async (data) => (await api.post('/users/me/email/', data)).data,
    // Waits for the account to reload, so the old email never flashes back on screen
    onSuccess: async (data) => {
      await queryClient.invalidateQueries({ queryKey: ['me'] })
      onDone(data)
    },
    onError: (error) => {
      const answer = error.response?.data ?? {}
      if (answer.email) {
        setError('email', { message: answer.email.join(' ') }, { shouldFocus: true })
      } else if (answer.password) {
        setError('password', { message: answer.password.join(' ') }, { shouldFocus: true })
      } else {
        setError('root', { message: problem(error) })
      }
    },
  })

  return (
    <form onSubmit={handleSubmit((data) => save.mutate(data))} className="space-y-4" noValidate>
      <div className="space-y-2">
        <Label htmlFor={`${id}-email`}>Tu correo correcto</Label>
        <Input
          id={`${id}-email`}
          type="email"
          inputMode="email"
          autoComplete="email"
          autoCapitalize="none"
          autoCorrect="off"
          placeholder="nombre@gmail.com"
          className="h-11 bg-white"
          aria-invalid={!!errors.email}
          aria-describedby={errors.email ? `${id}-email-error` : undefined}
          {...register('email')}
        />
        <EmailSuggestion
          email={touchedFields.email ? email : ''}
          onUse={(suggestion) => setValue('email', suggestion, { shouldValidate: true })}
        />
        {errors.email && (
          <p id={`${id}-email-error`} role="alert" className="text-sm text-red-700">
            {errors.email.message}
          </p>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor={`${id}-password`}>Tu contraseña</Label>
        <PasswordInput
          id={`${id}-password`}
          autoComplete="current-password"
          className="h-11 bg-white pr-24"
          aria-invalid={!!errors.password}
          aria-describedby={`${id}-password-hint`}
          {...register('password')}
        />
        <p id={`${id}-password-hint`} className="text-sm text-gray-700">
          Por seguridad, escribe la contraseña con la que entras a Agenda.
        </p>
        {errors.password && (
          <p role="alert" className="text-sm text-red-700">
            {errors.password.message}
          </p>
        )}
      </div>
      {errors.root && (
        <p role="alert" className="text-sm text-red-700">
          {errors.root.message}
        </p>
      )}
      <div className="flex flex-col gap-2 sm:flex-row">
        <Button type="submit" className="min-h-11" disabled={save.isPending}>
          {save.isPending ? 'Guardando…' : 'Guardar y enviarme el enlace'}
        </Button>
        <Button type="button" variant="ghost" className="min-h-11" onClick={onCancel}>
          Cancelar
        </Button>
      </div>
    </form>
  )
}
