import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { Eligibility, PublicEvent, VoteReceipt } from '../api/contracts'
import { eventPath, votePath } from '../app/content-paths'
import { ErrorState, LoadingState } from '../components/AsyncState'
import { ExplicacionVoto } from '../components/vote/ExplicacionVoto'
import { ReciboVoto } from '../components/vote/ReciboVoto'
import { VoteFrame } from '../components/vote/VoteFrame'
import { mensajeDeError } from '../voting/messages'
import './VotePage.css'

interface ParticipacionLista {
  event: PublicEvent
  eligibility: Eligibility
  vote: VoteReceipt | null
}

export function ParticipationPage() {
  const { eventId = '' } = useParams()
  const location = useLocation()
  const [estado, setEstado] = useState<'loading' | 'ready' | 'error'>('loading')
  const [error, setError] = useState<string | null>(null)
  const [errorCode, setErrorCode] = useState<string | null>(null)
  const [datos, setDatos] = useState<ParticipacionLista | null>(null)
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function cargar() {
      setEstado('loading')
      try {
        const [event, eligibility, participation] = await Promise.all([
          apiClient.getEvent(eventId, controller.signal),
          apiClient.getEligibility(eventId, controller.signal),
          apiClient.getParticipation(eventId, controller.signal),
        ])
        if (controller.signal.aborted) return
        setDatos({
          event,
          eligibility,
          vote: participation.has_voted ? participation.vote : null,
        })
        setEstado('ready')
      } catch (cause) {
        if (controller.signal.aborted) return
        setError(mensajeDeError(cause))
        setErrorCode(cause instanceof ApiError ? cause.code : null)
        setEstado('error')
      }
    }

    void cargar()
    return () => controller.abort()
  }, [eventId, intento])

  if (estado === 'loading') {
    return (
      <VoteFrame title="Tu participación">
        <LoadingState label="Consultando tu participación" />
      </VoteFrame>
    )
  }

  if (estado === 'error' || !datos) {
    if (errorCode === 'AUTH_REQUIRED') {
      return <Navigate to="/acceso" replace state={{ from: location }} />
    }
    if (errorCode === 'NOT_FOUND') {
      return (
        <VoteFrame title="Tu participación" backTo="/" backLabel="← Volver al inicio">
          <p className="vote-lead">No encontramos esta convocatoria.</p>
        </VoteFrame>
      )
    }
    return (
      <VoteFrame title="Tu participación">
        <ErrorState message={error ?? 'No se pudo consultar tu participación.'} onRetry={() => setIntento((valor) => valor + 1)} />
      </VoteFrame>
    )
  }

  const { event, eligibility, vote } = datos

  if (vote) {
    return (
      <VoteFrame title="Ya participaste" backTo={eventPath(event.event_id)} backLabel="← Volver a la convocatoria">
        <p className="vote-lead">
          Esta cuenta ya registró su voto en {event.title}. No se puede emitir otro ni modificar el anterior.
        </p>
        <ReciboVoto event={event} vote={vote} />
        <div className="vote-actions">
          <Link className="state-button" to={eventPath(event.event_id)}>Volver a la convocatoria</Link>
        </div>
      </VoteFrame>
    )
  }

  return (
    <VoteFrame title="Aún no votas" backTo={eventPath(event.event_id)} backLabel="← Volver a la convocatoria">
      <p className="vote-lead">No hay un voto registrado de esta cuenta en {event.title}.</p>
      {!eligibility.can_vote && <ExplicacionVoto codes={eligibility.reason_codes} />}
      {eligibility.can_vote && (
        <div className="vote-actions">
          <Link className="state-button" to={votePath(event.event_id)}>Elegir un proyecto</Link>
        </div>
      )}
    </VoteFrame>
  )
}
