import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import Field from './Field'
import { Input } from './ui/input'

describe('Field', () => {
  it('ties the label and the help to the field, so a screen reader reads them', () => {
    render(
      <Field label="Tu celular" help="Solo para avisarte de tu cita.">
        <Input type="tel" />
      </Field>,
    )

    const field = screen.getByLabelText('Tu celular')
    expect(field).toHaveAccessibleDescription('Solo para avisarte de tu cita.')
    expect(field).not.toHaveAttribute('aria-invalid')
  })

  it('marks the field and says how to fix it when there is an error', () => {
    render(
      <Field label="Tu celular" help="Solo para avisarte de tu cita." error="Escribe los 10 números de tu celular.">
        <Input type="tel" />
      </Field>,
    )

    const field = screen.getByLabelText('Tu celular')
    expect(field).toHaveAttribute('aria-invalid', 'true')
    expect(field).toHaveAccessibleDescription(
      'Solo para avisarte de tu cita. Escribe los 10 números de tu celular.',
    )
  })

  it('says the error out loud when it appears, without interrupting', () => {
    const { rerender } = render(
      <Field label="Tu celular">
        <Input type="tel" />
      </Field>,
    )
    const notice = screen.getByLabelText('Tu celular').parentElement!.querySelector('[aria-live="polite"]')
    expect(notice).toBeEmptyDOMElement()

    rerender(
      <Field label="Tu celular" error="Te faltan 4 números.">
        <Input type="tel" />
      </Field>,
    )

    expect(notice).toHaveTextContent('Te faltan 4 números.')
  })

  it('keeps the props of the field it wraps, like those of react-hook-form', () => {
    render(
      <Field label="Correo">
        <Input type="email" name="email" placeholder="tu@correo.com" />
      </Field>,
    )

    expect(screen.getByLabelText('Correo')).toHaveAttribute('name', 'email')
    expect(screen.getByPlaceholderText('tu@correo.com')).toBe(screen.getByLabelText('Correo'))
  })

  it('can add another explanation, like the rules of a new password, and keeps the error', () => {
    render(
      <>
        <Field label="Contraseña" error="Tu contraseña todavía no cumple los criterios" describedBy="reglas">
          <Input type="password" />
        </Field>
        <p id="reglas">Tiene 8 caracteres o más</p>
      </>,
    )

    expect(screen.getByLabelText('Contraseña')).toHaveAccessibleDescription(
      'Tiene 8 caracteres o más Tu contraseña todavía no cumple los criterios',
    )
  })
})
