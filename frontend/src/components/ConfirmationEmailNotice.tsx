import { useEffect, useRef, useState } from 'react'
import './ConfirmationEmailNotice.css'

export const ESPERA_REENVIO_SEGUNDOS = 5 * 60
export const VIGENCIA_ENLACE_MINUTOS = 30

interface Props {
  email: string
  /** Momento (ms desde epoch) en que el servidor permite reenviar. */
  availableAt: number
  sending: boolean
  message?: string | null
  error?: string | null
  onResend: () => void
}

function formato(segundos: number) {
  const m = Math.floor(segundos / 60)
  const s = segundos % 60
  return `${m}:${String(s).padStart(2, '0')}`
}

export function ConfirmationEmailNotice({ email, availableAt, sending, message, error, onResend }: Props) {
  const [ahora, setAhora] = useState(() => Date.now())
  const titulo = useRef<HTMLHeadingElement>(null)

  // Lleva el foco (y la vista en móviles) al aviso apenas aparece.
  useEffect(() => { titulo.current?.focus() }, [])

  useEffect(() => {
    const intervalo = window.setInterval(() => setAhora(Date.now()), 1000)
    return () => window.clearInterval(intervalo)
  }, [])

  const restante = Math.min(ESPERA_REENVIO_SEGUNDOS, Math.max(0, Math.ceil((availableAt - ahora) / 1000)))

  const disponible = restante === 0
  const progreso = Math.min(100, Math.round(((ESPERA_REENVIO_SEGUNDOS - restante) / ESPERA_REENVIO_SEGUNDOS) * 100))

  return (
    <div className="confirm-notice">
      <div className="confirm-notice-alert" role="alert">
        <p className="confirm-notice-kicker">Último paso: confirma tu correo</p>
        <h2 ref={titulo} tabIndex={-1}>Revisa tu correo institucional ahora</h2>
        <p className="confirm-notice-email">Enviamos el enlace a <strong>{email}</strong></p>
      </div>

      <ol className="confirm-notice-steps">
        <li><strong>Abre tu bandeja de entrada</strong> de {email}.</li>
        <li><strong>¿No aparece? Revisa la carpeta de Spam o Correo no deseado.</strong> Muchas veces el correo llega ahí.</li>
        <li><strong>Abre el enlace antes de {VIGENCIA_ENLACE_MINUTOS} minutos</strong> y pulsa “Confirmar mi cuenta”. Después de ese tiempo el enlace deja de servir.</li>
        <li>Luego inicia sesión con tu correo y la contraseña que elegiste.</li>
      </ol>

      <div className="confirm-notice-resend">
        <p className="confirm-notice-resend-title">¿No te llegó el correo?</p>
        {disponible ? (
          <p role="status">Ya puedes pedir un nuevo correo. El enlace anterior dejará de funcionar.</p>
        ) : (
          <>
            <p>
              Podrás reenviarlo en <span className="confirm-notice-timer" aria-hidden="true">{formato(restante)}</span>
              <span className="pe-visually-hidden">{Math.ceil(restante / 60)} minutos</span>
            </p>
            <div className="confirm-notice-bar" aria-hidden="true"><span style={{ width: `${progreso}%` }} /></div>
          </>
        )}
        <button className="button confirm-notice-button" type="button" disabled={!disponible || sending} onClick={onResend}>
          {sending ? 'Enviando…' : disponible ? 'Reenviar correo' : `Reenviar correo (${formato(restante)})`}
        </button>
        {message && <p className="confirm-notice-ok" role="status">{message}</p>}
        {error && <p className="form-error" role="alert">{error}</p>}
      </div>
    </div>
  )
}
