import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { apiClient } from '../api/client'

export function ConfirmRegistrationPage() {
  const location = useLocation()
  const token = new URLSearchParams(location.hash.slice(1)).get('token') ?? ''
  const [estado, setEstado] = useState<'pending' | 'sending' | 'done'>('pending')
  const [error, setError] = useState('')
  async function confirmar() {
    setEstado('sending'); setError('')
    try {
      await apiClient.confirmRegistration(token)
      setEstado('done')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'No se pudo confirmar la cuenta.')
      setEstado('pending')
    }
  }
  return <section className="content-page access-page">
    <h1>{estado === 'done' ? 'Cuenta confirmada' : 'Confirma tu cuenta de estudiante'}</h1>
    {estado === 'done' ? <><p>Tu correo institucional está confirmado. Ya puedes ingresar con la contraseña elegida al inscribirte.</p><Link className="button" to="/acceso">Iniciar sesión</Link></> : <>
      <p>Confirma tu correo institucional para activar tu cuenta. El enlace tiene una vigencia de 30 minutos.</p>
      {!token && <p role="alert">Falta el enlace de confirmación. Abre el enlace recibido en tu correo institucional.</p>}
      {error && <p role="alert">{error}</p>}
      {error && <p><Link to="/inscripcion">Volver a inscripción para solicitar otro correo</Link></p>}
      <button className="button" disabled={!token || estado === 'sending'} onClick={() => void confirmar()}>{estado === 'sending' ? 'Confirmando…' : 'Confirmar mi cuenta'}</button>
    </>}
  </section>
}
