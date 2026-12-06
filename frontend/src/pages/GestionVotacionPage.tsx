import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { VotingControlEvent } from '../api/contracts'
import { LoadingState } from '../components/AsyncState'
import { HomeIcon } from '../components/home/HomeIcon'
import { useSession } from '../session/useSession'
import './GestionVotacionPage.css'

const categorias: Record<VotingControlEvent['category'], string> = {
  consultoria: 'Consultoría',
  especialidad: 'Especialidad III',
  iot: 'Feria IoT',
}

function textoEstado(evento: VotingControlEvent): string {
  if (evento.voting_status === 'open') return 'Votación abierta'
  if (evento.control === 'closed') return 'Cerrada manualmente'
  if (evento.voting_status === 'scheduled') return 'Programada'
  return 'Cerrada por calendario'
}

function textoControl(evento: VotingControlEvent): string {
  return evento.voting_status === 'open' ? 'Cerrar votación' : 'Iniciar votación'
}

function claseTarjeta(evento: VotingControlEvent): string {
  if (evento.voting_status === 'open') return 'gestion-votacion-card is-open'
  if (evento.voting_status === 'closed' || evento.control === 'closed') return 'gestion-votacion-card is-closed'
  return 'gestion-votacion-card'
}

function textoEfecto(evento: VotingControlEvent): string {
  if (evento.control === 'open') return 'Abierta a mano. Sigue abierta hasta que pulses Cerrar votación, aunque pase la hora de cierre.'
  if (evento.control === 'closed') return 'Cerrada a mano. Sigue cerrada hasta que pulses Iniciar votación, aunque el horario siga vigente.'
  return 'Sigue el horario guardado. Al pulsar el botón, ese horario deja de decidir.'
}

function fecha(valor: string, zona: string): string {
  const momento = new Date(valor)
  const opciones: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }
  try {
    return new Intl.DateTimeFormat('es-CL', { ...opciones, timeZone: zona }).format(momento)
  } catch {
    return new Intl.DateTimeFormat('es-CL', opciones).format(momento)
  }
}

export function GestionVotacionPage() {
  const { status, user } = useSession()
  const [eventos, setEventos] = useState<VotingControlEvent[]>([])
  const [cargando, setCargando] = useState(true)
  const [procesando, setProcesando] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [mensaje, setMensaje] = useState('')

  async function cargar() {
    try {
      const respuesta = await apiClient.getVotingControl()
      setEventos(respuesta.events)
      setError('')
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'No se pudo cargar el control de votación.')
    } finally {
      setCargando(false)
    }
  }

  useEffect(() => {
    if (status !== 'authenticated' || !user?.can_manage_voting) return undefined
    let activo = true
    apiClient.getVotingControl()
      .then(respuesta => {
        if (!activo) return
        setEventos(respuesta.events)
        setError('')
      })
      .catch(cause => {
        if (!activo) return
        setError(cause instanceof ApiError ? cause.message : 'No se pudo cargar el control de votación.')
      })
      .finally(() => {
        if (activo) setCargando(false)
      })
    return () => { activo = false }
  }, [status, user?.can_manage_voting])

  async function cambiar(evento: VotingControlEvent) {
    const action = evento.voting_status === 'open' ? 'close' : 'open'
    setProcesando(evento.event_id)
    setError('')
    setMensaje('')
    try {
      await apiClient.setVotingControl(evento.event_id, action)
      setMensaje(`${evento.title}: ${action === 'open' ? 'votación iniciada' : 'votación cerrada'}.`)
      setCargando(true)
      await cargar()
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : 'No se pudo cambiar el estado de la votación.')
    } finally {
      setProcesando(null)
    }
  }

  if (status === 'loading') return <LoadingState label="Comprobando tu sesión" />
  if (status !== 'authenticated') return <p>Inicia sesión para gestionar la votación. <Link to="/acceso">Ir al acceso</Link></p>
  if (!user?.can_manage_voting) return <p>No tienes permiso para gestionar la votación.</p>

  return (
    <section className="content-page gestion-votacion-page" aria-labelledby="gestion-votacion-title">
      <p className="eyebrow">Administración</p>
      <h1 id="gestion-votacion-title" className="gestion-votacion-title"><HomeIcon name="tuerca" size={28} />Votación Config</h1>
      <p className="gestion-votacion-lead">Desde aquí inicias o cierras cada votación cuando lo necesites.</p>
      <aside className="gestion-votacion-rules" aria-labelledby="gestion-votacion-rules-title">
        <h2 id="gestion-votacion-rules-title">Cómo funciona</h2>
        <ul>
          <li>El botón manda sobre el horario guardado. Esas fechas siguen visibles y dejan de abrir o cerrar la votación solas.</li>
          <li>Iniciar votación la deja abierta desde ese instante, aunque falte para el inicio o ya haya pasado el cierre. Sigue abierta hasta que pulses Cerrar votación.</li>
          <li>Cerrar votación la deja cerrada desde ese instante, aunque el horario siga vigente. Sigue cerrada hasta que pulses Iniciar votación.</li>
          <li>Cada convocatoria abierta acepta votos individuales. Para votar en conjunto, todas las convocatorias pendientes de la persona deben estar abiertas.</li>
        </ul>
      </aside>
      {mensaje && <p className="gestion-votacion-message" role="status">{mensaje}</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {cargando ? <LoadingState label="Cargando eventos" /> : eventos.length === 0 ? <p>No hay convocatorias disponibles.</p> : (
        <div className="gestion-votacion-grid">
          {eventos.map(evento => (
            <article className={claseTarjeta(evento)} key={evento.event_id}>
              <p className="gestion-votacion-category">{categorias[evento.category]}</p>
              <h2>{evento.title}</h2>
              <p className="gestion-votacion-status" role="status">{textoEstado(evento)}</p>
              <p className="gestion-votacion-schedule">Horario guardado: {fecha(evento.voting_opens_at, evento.timezone)} a {fecha(evento.voting_closes_at, evento.timezone)}.</p>
              <p className="gestion-votacion-effect">{textoEfecto(evento)}</p>
              <button className="gestion-votacion-action" type="button" disabled={procesando !== null} onClick={() => void cambiar(evento)}>
                {procesando === evento.event_id ? 'Actualizando…' : textoControl(evento)}
              </button>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
