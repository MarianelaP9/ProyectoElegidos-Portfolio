import { useState, type InputHTMLAttributes } from 'react'

export function PasswordInput({ id, ...props }: Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> & { id: string }) {
  const [visible, setVisible] = useState(false)
  return (
    <div className="password-field">
      <input {...props} id={id} type={visible ? 'text' : 'password'} />
      <button className="password-toggle" type="button" aria-controls={id} aria-pressed={visible}
        aria-label={`${visible ? 'Ocultar' : 'Mostrar'} ${props.name === 'password_confirmation' ? 'confirmación de contraseña' : 'contraseña'}`}
        disabled={props.disabled} onClick={() => setVisible(value => !value)}>
        {visible ? 'Ocultar' : 'Mostrar'}
      </button>
    </div>
  )
}
