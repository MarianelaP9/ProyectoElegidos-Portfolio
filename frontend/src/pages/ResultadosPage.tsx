import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ApiError, obtenerResultadosPublicos } from '../api/client'
import type { EventResults } from '../api/contracts'
import { eventPath } from '../app/content-paths'
import { EmptyState, ErrorState, LoadingState } from '../components/AsyncState'

export default function ResultadosPage() {
  const { eventId = '' } = useParams()
  const [estado, setEstado] = useState<{
    eventId: string
    datos?: EventResults
    error?: string
    code?: string
  } | null>(null)
  const [intento, setIntento] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    void obtenerResultadosPublicos(eventId, controller.signal).then(
      datos => { if (!controller.signal.aborted) setEstado({ eventId, datos }) },
      (cause: unknown) => {
        if (!controller.signal.aborted) setEstado({ eventId,
          error: cause instanceof Error ? cause.message : 'No se pudieron consultar los resultados.',
          code: cause instanceof ApiError ? cause.code : undefined,
        })
      },
    )
    return () => controller.abort()
  }, [eventId, intento])

  const actual = estado?.eventId === eventId ? estado : null
  const datos = actual?.datos
  const empate = (datos?.results.filter(fila => fila.rank === 1).length ?? 0) > 1
  const privados = actual?.code === 'RESULTS_PRIVATE' || actual?.code === 'AUTH_REQUIRED'

  return (
    <section className="content-page results-page" aria-labelledby="results-title">
      <Link className="back-link" to={eventPath(eventId)}>← Volver a la convocatoria</Link>
      <p className="eyebrow">Participación en la muestra</p>
      <h1 id="results-title">Resultados del evento</h1>
      {!actual ? <LoadingState label="Cargando resultados" /> : privados ? (
        <EmptyState title="Resultados aún no publicados">La organización publicará los resultados de esta convocatoria cuando estén disponibles.</EmptyState>
      ) : actual.error ? (
        <ErrorState message={actual.error} onRetry={() => { setEstado(null); setIntento(value => value + 1) }} />
      ) : datos && (
        <>
          {datos.results_visibility === 'private' && <p className="conteo-aviso">Resultados privados de esta convocatoria.</p>}
          {empate && <p className="conteo-empate" role="status">Hay un empate en la primera posición.</p>}
          {datos.results.length === 0 ? <EmptyState title="Aún no hay resultados">Los proyectos aparecerán aquí cuando haya resultados disponibles.</EmptyState> : (
            <div className="results-table-region" role="region" aria-label="Resultados por proyecto" tabIndex={0}>
              <table className="results-table">
                <caption className="pe-visually-hidden">Posición y votos de cada proyecto de la convocatoria</caption>
                <thead><tr><th scope="col">Posición</th><th scope="col">Proyecto</th><th scope="col">Votos</th></tr></thead>
                <tbody>
                  {datos.results.map(fila => (
                    <tr key={fila.project_id}>
                      <td>{fila.rank ?? 'Sin posición'}{fila.rank !== null && datos.results.filter(otra => otra.rank === fila.rank).length > 1 ? ' · Empate' : ''}</td>
                      <th scope="row">{fila.title}</th><td>{fila.vote_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  )
}
