import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import PasswordInput from './PasswordInput'

function openForm() {
  const user = userEvent.setup()
  render(
    <form onSubmit={(event) => event.preventDefault()}>
      <label htmlFor="password">Contraseña</label>
      <PasswordInput id="password" type="text" />
      <button type="submit">Enviar</button>
    </form>,
  )
  return { user, field: screen.getByLabelText('Contraseña') }
}

describe('PasswordInput', () => {
  it('hides the password unless the person asks to see it', async () => {
    const { user, field } = openForm()
    // Nobody using it can turn it into a plain text field by mistake
    expect(field).toHaveAttribute('type', 'password')

    await user.click(screen.getByRole('button', { name: 'Mostrar contraseña' }))
    expect(field).toHaveAttribute('type', 'text')

    await user.click(screen.getByRole('button', { name: 'Ocultar contraseña' }))
    expect(field).toHaveAttribute('type', 'password')
  })

  it('hides it again when the form is sent, so the browser does not keep it as plain text', async () => {
    const { user, field } = openForm()
    await user.click(screen.getByRole('button', { name: 'Mostrar contraseña' }))

    await user.click(screen.getByRole('button', { name: 'Enviar' }))

    expect(field).toHaveAttribute('type', 'password')
  })

  it('while shown, the phone keyboard does not change it (capitals, corrections)', async () => {
    const { user, field } = openForm()
    await user.click(screen.getByRole('button', { name: 'Mostrar contraseña' }))

    expect(field).toHaveAttribute('autocapitalize', 'none')
    expect(field).toHaveAttribute('autocorrect', 'off')
    expect(field).toHaveAttribute('spellcheck', 'false')
  })

  it('keeps the cursor in the field when «Mostrar» is tapped', async () => {
    const { user, field } = openForm()
    await user.click(field)

    await user.click(screen.getByRole('button', { name: 'Mostrar contraseña' }))

    expect(field).toHaveFocus()
  })
})
