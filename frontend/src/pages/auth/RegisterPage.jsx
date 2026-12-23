import { useState } from 'react'
import { useNavigate, Link } from 'react-router-dom'
import { useForm, useWatch } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import toast from 'react-hot-toast'
import api from '../../services/api'
import { logIn } from '../../services/session'
import PasswordInput from '../../components/PasswordInput'
import EmailSuggestion from '../../components/EmailSuggestion'
import PasswordRules from '../../components/PasswordRules'
import { meetsPasswordRules } from '../../lib/passwordRules'
import { Button } from '../../components/ui/button'
import { Input } from '../../components/ui/input'
import { Label } from '../../components/ui/label'
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../../components/ui/card'

const schema = z.object({
  first_name: z.string().trim().min(2, 'Escribe tu nombre'),
  last_name: z.string().trim().min(2, 'Escribe tu apellido'),
  email: z.string().email('Escribe un correo completo, como nombre@gmail.com'),
  password: z
    .string()
    .refine(meetsPasswordRules, {
      message: 'Tu contraseña todavía no cumple los criterios',
    }),
})

export default function RegisterPage() {
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)

  const { register, handleSubmit, setError, setValue, control, formState: { errors, touchedFields } } = useForm({
    resolver: zodResolver(schema)
  })
  const password = useWatch({ control, name: 'password', defaultValue: '' })
  const email = useWatch({ control, name: 'email', defaultValue: '' })

  const onSubmit = async (data) => {
    setLoading(true)
    try {
      await api.post('/users/register/', data)
    } catch (error) {
      const serverErrors = error.response?.data ?? {}
      const fields = Object.keys(schema.shape).filter((field) => Array.isArray(serverErrors[field]))
      fields.forEach((field, index) => {
        setError(field, { message: serverErrors[field].join(' ') }, { shouldFocus: index === 0 })
      })
      toast.error(
        fields.length > 0
          ? 'Revisa los campos marcados'
          : 'No pudimos crear tu cuenta. Inténtalo de nuevo.'
      )
      setLoading(false)
      return
    }

    // The account exists from here on: a failure below must not suggest signing up again
    try {
      const { email, password } = data
      await logIn({ email, password })
      toast.success('¡Listo! Tu cuenta está creada.')
      navigate('/dashboard')
    } catch {
      toast.success('Tu cuenta está creada. Ahora inicia sesión.')
      navigate('/login')
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <Card className="w-full max-w-md">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl">Crear cuenta</CardTitle>
          <CardDescription>Registra tu negocio en Agenda SaaS</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-2">
                <Label htmlFor="first_name">Nombre</Label>
                <Input
                  id="first_name"
                  placeholder="Juan"
                  {...register('first_name')}
                />
                {errors.first_name && <p className="text-sm text-red-600">{errors.first_name.message}</p>}
              </div>
              <div className="space-y-2">
                <Label htmlFor="last_name">Apellido</Label>
                <Input
                  id="last_name"
                  placeholder="Pérez"
                  {...register('last_name')}
                />
                {errors.last_name && <p className="text-sm text-red-600">{errors.last_name.message}</p>}
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="email">Correo electrónico</Label>
              <Input
                id="email"
                type="email"
                placeholder="nombre@gmail.com"
                autoComplete="email"
                {...register('email')}
              />
              {/* A typo here means the confirmation email never arrives */}
              <EmailSuggestion
                email={touchedFields.email ? email : ''}
                onUse={(suggestion) => setValue('email', suggestion, { shouldValidate: true })}
              />
              {errors.email && <p className="text-sm text-red-600">{errors.email.message}</p>}
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Contraseña</Label>
              <PasswordInput
                id="password"
                autoComplete="new-password"
                aria-describedby="password-rules"
                aria-invalid={!!errors.password}
                {...register('password')}
              />
              {errors.password && (
                <p role="alert" className="text-sm text-red-600">{errors.password.message}</p>
              )}
              <PasswordRules id="password-rules" password={password} />
            </div>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? 'Creando cuenta...' : 'Crear cuenta'}
            </Button>
            <p className="text-center text-sm text-gray-600">
              ¿Ya tienes cuenta?{' '}
              <Link to="/login" className="text-blue-600 hover:underline">
                Inicia sesión
              </Link>
            </p>
          </form>
        </CardContent>
      </Card>
    </div>
  )
}
