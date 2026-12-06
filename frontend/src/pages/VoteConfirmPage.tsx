import { useEffect, useRef, useState } from 'react'
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { Eligibility, ProjectDetail, PublicEvent } from '../api/contracts'
import { participationPath, projectPath, votePath, voteReceiptPath } from '../app/content-paths'
import { ErrorState, LoadingState } from '../components/AsyncState'
import { ExplicacionVoto } from '../components/vote/ExplicacionVoto'
import { VoteFrame } from '../components/vote/VoteFrame'
import { useSession } from '../session/useSession'
import { claveDeIntencion } from '../voting/intention'
import { mensajeDeError, respuestaIncierta } from '../voting/messages'
import { esAbortado, esperar } from '../voting/wait'
import './VotePage.css'

type Fase = 'cargando' | 'lista' | 'enviando' | 'verificando' | 'incierta' | 'error'

interface ConfirmacionLista {
  event: PublicEvent
  project: ProjectDetail
  eligibility: Eligibility
}

export function VoteConfirmPage() {
  const { eventId = '', projectId = '' } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const { user } = useSession()
  const [fase, setFase] = useState<Fase>('cargando')
  const [mensaje, setMensaje] = useState<string | null>(null)
  const [codigo, setCodigo] = useState<string | null>(null)
  const [datos, setDatos] = useState<ConfirmacionLista | null>(null)
  const [yaVoto, setYaVoto] = useState<string | null>(null)
  const [para, setPara] = useState('')
  const [intento, setIntento] = useState(0)
  const ocupado = useRef(false)
  const montado = useRef(true)
  const verificacion = useRef<AbortController | null>(null)
  const alertaRef = useRef<HTMLParagraphElement>(null)

  useEffect(() => {
    montado.current = true
    return () => {
      montado.current = false
      verificacion.current?.abort()
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()

    async function cargar() {
      setFase('cargando')
      setMensaje(null)
      setCodigo(null)
      try {
        const [event, project, eligibility, participation] = await Promise.all([
          apiClient.getEvent(eventId, controller.signal),
          apiClient.getProject(eventId, projectId, controller.signal),
          apiClient.getEligibility(eventId, controller.signal),
          apiClient.getParticipation(eventId, controller.signal),
        ])
        if (controller.signal.aborted) return
        if (participation.has_voted || eligibility.participation_status === 'voted') {
          setYaVoto(`${eventId}:${projectId}`)
          setPara(`${eventId}:${projectId}`)
          setFase('lista')
          return
        }
        setDatos({ event, project, eligibility })
        setPara(`${eventId}:${projectId}`)
        setFase('lista')
      } catch (cause) {
        if (controller.signal.aborted) return
        setMensaje(mensajeDeError(cause))
        setCodigo(cause instanceof ApiError ? cause.code : null)
        setPara(`${eventId}:${projectId}`)
        setFase('error')
      }
    }

    void cargar()
    return () => controller.abort()
  }, [eventId, projectId, intento])

  useEffect(() => {
    if (mensaje) alertaRef.current?.focus()
  }, [mensaje, fase])

  async function consultarParticipacion(signal: AbortSignal): Promise<'voted' | 'not_voted' | 'auth' | 'unknown'> {
    try {
      const participation = await apiClient.getParticipation(eventId, signal)
      return participation.has_voted ? 'voted' : 'not_voted'
    } catch (cause) {
      if (esAbortado(cause) || signal.aborted) return 'unknown'
      if (cause instanceof ApiError && cause.code === 'AUTH_REQUIRED') return 'auth'
      return 'unknown'
    }
  }

  async function verificarConEspera(signal: AbortSignal) {
    if (montado.current) setFase('verificando')
    const esperas = [0, 1000, 2000, 4000]
    for (const pausa of esperas) {
      if (pausa > 0) await esperar(pausa, signal)
      const resultado = await consultarParticipacion(signal)
      if (!montado.current || signal.aborted) return
      if (resultado === 'voted') {
        navigate(voteReceiptPath(eventId), { replace: true })
        return
      }
      if (resultado === 'auth') {
        navigate('/acceso', { replace: true, state: { from: location } })
        return
      }
    }
    if (montado.current && !signal.aborted) {
      setMensaje('No pudimos confirmar si el voto quedó registrado. Puedes verificar otra vez o reintentar el mismo envío.')
      setFase('incierta')
    }
  }

  async function confirmar() {
    if (!user || ocupado.current || !datos) return
    ocupado.current = true
    setMensaje(null)
    setFase('enviando')
    const clave = claveDeIntencion(user.user_id, eventId, projectId)
    try {
      await apiClient.castVote(eventId, projectId, clave)
      if (!montado.current) return
      navigate(voteReceiptPath(eventId), { replace: true })
    } catch (cause) {
      if (!montado.current) return
      if (cause instanceof ApiError && cause.code === 'AUTH_REQUIRED') {
        navigate('/acceso', { state: { from: location } })
        return
      }
      if (cause instanceof ApiError && cause.code === 'ALREADY_VOTED') {
        navigate(participationPath(eventId), { replace: true })
        return
      }
      if (respuestaIncierta(cause)) {
        const controller = new AbortController()
        verificacion.current = controller
        try {
          await verificarConEspera(controller.signal)
        } catch (espera) {
          if (!esAbortado(espera) && montado.current) {
            setMensaje('No pudimos verificar el estado de tu voto. Puedes intentarlo otra vez.')
            setFase('incierta')
          }
        }
        return
      }
      setMensaje(mensajeDeError(cause))
      setCodigo(cause instanceof ApiError ? cause.code : null)
      setFase('lista')
    } finally {
      ocupado.current = false
    }
  }

  async function verificarManual() {
    if (ocupado.current) return
    ocupado.current = true
    setFase('verificando')
    setMensaje(null)
    const controller = new AbortController()
    verificacion.current = controller
    try {
      const resultado = await consultarParticipacion(controller.signal)
      if (!montado.current) return
      if (resultado === 'voted') {
        navigate(voteReceiptPath(eventId), { replace: true })
        return
      }
      if (resultado === 'auth') {
        navigate('/acceso', { replace: true, state: { from: location } })
        return
      }
      setMensaje(
        resultado === 'not_voted'
          ? 'Todavía no aparece una participación registrada. Si acabas de enviar el voto, espera un momento y verifica otra vez.'
          : 'No pudimos consultar tu participación. Verifica otra vez antes de reenviar.',
      )
      setFase('incierta')
    } finally {
      ocupado.current = false
    }
  }

  const consulta = `${eventId}:${projectId}`
  if (para !== consulta || fase === 'cargando') {
    return (
      <VoteFrame title="Confirmar voto">
        <LoadingState label="Revisando si puedes votar" />
      </VoteFrame>
    )
  }

  if (yaVoto === consulta) return <Navigate to={participationPath(eventId)} replace />

  if (fase === 'error' || !datos) {
    if (codigo === 'AUTH_REQUIRED') {
      return <Navigate to="/acceso" replace state={{ from: location }} />
    }
    if (codigo === 'NOT_FOUND') {
      return (
        <VoteFrame title="Confirmar voto" backTo={votePath(eventId)} backLabel="← Volver a la selección">
          <p className="vote-lead">No encontramos esta convocatoria o este proyecto.</p>
        </VoteFrame>
      )
    }
    return (
      <VoteFrame title="Confirmar voto">
        <ErrorState message={mensaje ?? 'No se pudo preparar la confirmación.'} onRetry={() => setIntento((valor) => valor + 1)} />
      </VoteFrame>
    )
  }

  const { event, project, eligibility } = datos
  const puedeConfirmar = eligibility.can_vote && project.is_eligible && codigo !== 'IDEMPOTENCY_CONFLICT'
  const bloqueado = fase === 'enviando' || fase === 'verificando'

  return (
    <VoteFrame
      title="Confirmar voto"
      backTo={votePath(event.event_id)}
      backLabel="← Volver a la selección"
    >
      <p className="vote-lead">
        Revisa la convocatoria y el proyecto. El voto solo se registra si pulsas confirmar.
      </p>
      <div className="vote-summary">
        <p className="eyebrow">{event.title}</p>
        <h2>{project.title}</h2>
        {project.summary && <p>{project.summary}</p>}
        <p>
          <Link to={projectPath(event.event_id, project.project_id)}>Volver a leer la ficha</Link>
        </p>
      </div>
      <p className="vote-warning">
        Esta acción no se puede deshacer ni modificar. Cada cuenta vota una sola vez en esta convocatoria.
      </p>

      {!eligibility.can_vote && <ExplicacionVoto codes={eligibility.reason_codes} />}
      {eligibility.can_vote && !project.is_eligible && (
        <ExplicacionVoto codes={['PROJECT_NOT_ELIGIBLE']} />
      )}
      {mensaje && (
        <p className="vote-alert" role="alert" tabIndex={-1} ref={alertaRef}>{mensaje}</p>
      )}
      {fase === 'verificando' && (
        <p className="vote-lead" role="status">Verificando participación…</p>
      )}

      <div className="vote-actions">
        {puedeConfirmar && (
          <button className="state-button" type="button" onClick={() => void confirmar()} disabled={bloqueado}>
            {fase === 'enviando' ? 'Registrando…' : fase === 'incierta' ? 'Reintentar el mismo envío' : 'Sí, confirmar voto'}
          </button>
        )}
        {fase === 'incierta' && (
          <button className="vote-secondary" type="button" onClick={() => void verificarManual()} disabled={bloqueado}>
            Verificar participación
          </button>
        )}
        {bloqueado ? (
          <span>Espera un momento. No cierres esta pantalla.</span>
        ) : (
          <Link className="vote-secondary" to={votePath(event.event_id)}>Cancelar</Link>
        )}
      </div>
    </VoteFrame>
  )
}
