import { useEffect, useState } from 'react'
import { Link, Navigate, useLocation, useParams, useSearchParams } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { ContentPage, Eligibility, ProjectSummary, PublicEvent } from '../api/contracts'
import { eventPath, participationPath, projectPath, confirmVotePath } from '../app/content-paths'
import { ContentPagination } from '../components/ContentPagination'
import { EmptyState, ErrorState, LoadingState } from '../components/AsyncState'
import { ExplicacionVoto } from '../components/vote/ExplicacionVoto'
import { VoteFrame } from '../components/vote/VoteFrame'
import { mensajeDeError } from '../voting/messages'
import './VotePage.css'

interface SeleccionLista {
  event: PublicEvent
  eligibility: Eligibility
  projects: ContentPage<ProjectSummary> | null
  projectsMessage: string | null
}

export function VoteSelectPage() {
  const { eventId = '' } = useParams()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const [estado, setEstado] = useState<'loading' | 'ready' | 'error'>('loading')
  const [error, setError] = useState<string | null>(null)
  const [errorCode, setErrorCode] = useState<string | null>(null)
  const [datos, setDatos] = useState<SeleccionLista | null>(null)
  const [yaVoto, setYaVoto] = useState<string | null>(null)
  const [para, setPara] = useState('')
  const [intento, setIntento] = useState(0)
  const pagina = searchParams.get('page') ?? ''

  useEffect(() => {
    const controller = new AbortController()
    const query = new URLSearchParams({ is_eligible: 'true' })
    if (/^[1-9]\d*$/.test(pagina)) query.set('page', pagina)

    async function cargar() {
      setEstado('loading')
      setError(null)
      setErrorCode(null)
      try {
        const [event, eligibility, participation] = await Promise.all([
          apiClient.getEvent(eventId, controller.signal),
          apiClient.getEligibility(eventId, controller.signal),
          apiClient.getParticipation(eventId, controller.signal),
        ])
        if (controller.signal.aborted) return
        if (participation.has_voted || eligibility.participation_status === 'voted') {
          setYaVoto(eventId)
          setPara(eventId)
          setEstado('ready')
          return
        }
        let projects: ContentPage<ProjectSummary> | null = null
        let projectsMessage: string | null = null
        try {
          projects = await apiClient.listProjects(eventId, query, controller.signal)
        } catch (cause) {
          if (controller.signal.aborted) return
          if (cause instanceof ApiError && cause.code === 'PAGE_NOT_FOUND') {
            projectsMessage = cause.message
          } else {
            throw cause
          }
        }
        if (controller.signal.aborted) return
        setDatos({ event, eligibility, projects, projectsMessage })
        setPara(eventId)
        setEstado('ready')
      } catch (cause) {
        if (controller.signal.aborted) return
        setError(mensajeDeError(cause))
        setErrorCode(cause instanceof ApiError ? cause.code : null)
        setPara(eventId)
        setEstado('error')
      }
    }

    void cargar()
    return () => controller.abort()
  }, [eventId, pagina, intento])

  if (para !== eventId || estado === 'loading') {
    return (
      <VoteFrame title="Elige un proyecto">
        <LoadingState label="Cargando la votación" />
      </VoteFrame>
    )
  }

  if (yaVoto === eventId) return <Navigate to={participationPath(eventId)} replace />

  if (estado === 'error' || !datos) {
    if (errorCode === 'AUTH_REQUIRED') {
      return <Navigate to="/acceso" replace state={{ from: location }} />
    }
    if (errorCode === 'NOT_FOUND') {
      return (
        <VoteFrame title="Votación" backTo="/" backLabel="← Volver al inicio">
          <EmptyState title="No encontramos esta convocatoria">
            La convocatoria no está disponible.
          </EmptyState>
        </VoteFrame>
      )
    }
    return (
      <VoteFrame title="Elige un proyecto">
        <ErrorState message={error ?? 'No se pudo cargar la votación.'} onRetry={() => setIntento((valor) => valor + 1)} />
      </VoteFrame>
    )
  }

  const { event, eligibility, projects, projectsMessage } = datos
  const puedeElegir = eligibility.can_vote

  return (
    <VoteFrame
      title="Elige un proyecto"
      backTo={eventPath(event.event_id)}
      backLabel="← Volver a la convocatoria"
    >
      <p className="vote-lead">
        Elegir un proyecto no registra el voto. Cada cuenta puede votar una sola vez en esta
        convocatoria, y el voto no se puede cambiar después.
      </p>
      {puedeElegir ? (
        <p className="vote-lead">Puedes votar en {event.title}.</p>
      ) : (
        <ExplicacionVoto codes={eligibility.reason_codes} />
      )}
      {eligibility.requires_academic_profile && puedeElegir && (
        <p className="vote-lead">
          Puedes elegir cualquier proyecto elegible. No tiene que coincidir con el ramo que declaraste.
        </p>
      )}

      {projectsMessage && (
        <ErrorState message={projectsMessage} onRetry={() => setIntento((valor) => valor + 1)} />
      )}
      {projects && projects.results.length === 0 && (
        <EmptyState title="No hay proyectos elegibles">
          Cuando la organización marque proyectos como elegibles, podrás elegir uno aquí.
        </EmptyState>
      )}
      {projects && projects.results.length > 0 && (
        <ul className="vote-project-list" aria-label="Proyectos elegibles">
          {projects.results.map((project) => (
            <li key={project.project_id}>
              <h2>{project.title}</h2>
              <p>{project.summary || 'Puedes leer la ficha antes de continuar.'}</p>
              <div className="vote-actions">
                <Link className="vote-secondary" to={projectPath(event.event_id, project.project_id)}>
                  Ver ficha
                </Link>
                {puedeElegir && (
                  <Link className="state-button" to={confirmVotePath(event.event_id, project.project_id)}>
                    Continuar con este proyecto
                  </Link>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      {projects && <ContentPagination label="Páginas de proyectos elegibles" page={projects} />}
    </VoteFrame>
  )
}
