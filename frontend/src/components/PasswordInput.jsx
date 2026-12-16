import { useState } from 'react'
import { Input } from './ui/input'
import { Button } from './ui/button'

export default function PasswordInput({ id, ...props }) {
  const [visible, setVisible] = useState(false)

  return (
    <div className="relative">
      <Input id={id} type={visible ? 'text' : 'password'} className="pr-24" {...props} />
      <Button
        type="button"
        variant="ghost"
        size="sm"
        className="absolute inset-y-0 right-0 h-full"
        aria-controls={id}
        aria-label={visible ? 'Ocultar contraseña' : 'Mostrar contraseña'}
        onClick={() => setVisible(!visible)}
      >
        {visible ? 'Ocultar' : 'Mostrar'}
      </Button>
    </div>
  )
}
