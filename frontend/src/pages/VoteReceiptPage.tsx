import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { PublicEvent, VoteReceipt } from '../api/contracts'
import { catalogPath, eventPath, votePath } from '../app/content-paths'
import { ErrorState, LoadingState } from '../components/AsyncState'
import { ReciboVoto } from '../components/vote/ReciboVoto'
import { VoteFrame } from '../components/vote/VoteFrame'
import { mensajeDeError } from '../voting/messages'
import './VotePage.css'

export function VoteReceiptPage() {
  const { eventId = '' } = useParams()
  const location = useLocation()
  const [estado, setEstado] = useState<'loading' | 'ready' | 'missing' | 'error'>('loading')
  const [error, setError] = useState<string | null>(null)
  const [errorCode, setErrorCode] = useState<string | null>(null)
  const [event, setEvent] = useState<PublicEvent | null>(null)
  const [vote, setVote] = useState<VoteReceipt | null>(null)
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function cargar() {
      setEstado('loading')
      try {
        const [evento, participation] = await Promise.all([
          apiClient.getEvent(eventId, controller.signal),
          apiClient.getParticipation(eventId, controller.signal),
        ])
        if (controller.signal.aborted) return
        if (!participation.has_voted || !participation.vote) {
          setEstado('missing')
          return
        }
        setEvent(evento)
        setVote(participation.vote)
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

  if (estado === 'missing') return <Navigate to={votePath(eventId)} replace />

  if (estado === 'loading') {
    return (
      <VoteFrame title="Voto registrado">
        <LoadingState label="Consultando tu participación" />
      </VoteFrame>
    )
  }

  if (estado === 'error' || !event || !vote) {
    if (errorCode === 'AUTH_REQUIRED') {
      return <Navigate to="/acceso" replace state={{ from: location }} />
    }
    if (errorCode === 'NOT_FOUND') {
      return (
        <VoteFrame title="Voto registrado" backTo="/" backLabel="← Volver al inicio">
          <p className="vote-lead">No encontramos esta convocatoria.</p>
        </VoteFrame>
      )
    }
    return (
      <VoteFrame title="Voto registrado">
        <ErrorState message={error ?? 'No se pudo consultar tu participación.'} onRetry={() => setIntento((valor) => valor + 1)} />
      </VoteFrame>
    )
  }

  return (
    <VoteFrame title="Voto registrado" backTo={eventPath(event.event_id)} backLabel="← Volver a la convocatoria">
      <p className="vote-lead">Tu participación quedó registrada. Recargar esta página no envía otro voto.</p>
      <ReciboVoto event={event} vote={vote} />
      <div className="vote-actions">
        <Link className="state-button" to={eventPath(event.event_id)}>Volver a la convocatoria</Link>
        <Link className="vote-secondary" to={catalogPath(event.event_id)}>Ver proyectos</Link>
      </div>
    </VoteFrame>
  )
}
