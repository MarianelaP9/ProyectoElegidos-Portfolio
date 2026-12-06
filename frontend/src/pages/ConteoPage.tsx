import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, apiClient, obtenerResultadosPublicos } from '../api/client'
import type { EventResults, PublicEvent } from '../api/contracts'
import { EventTime } from '../components/EventTime'
import { ErrorState, LoadingState } from '../components/AsyncState'
import './ConteoPage.css'

const INTERVALO_MS = 5000

function porcentaje(votos: number, total: number): number {
  if (total <= 0) return 0
  return (votos / total) * 100
}

function textoPorcentaje(valor: number): string {
  return new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 }).format(valor)
}

function Corona({ empate }: { empate: boolean }) {
  const texto = empate ? 'Empate en el primer lugar' : 'Va primero'
  return (
    <span className="conteo-corona" title={texto}>
      <svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22">
        <path d="M3 17.5h18v3H3v-3Zm1.2-1.2 2.2-8.2 4.1 3.6L12 5l1.5 6.7 4.1-3.6 2.2 8.2H4.2Z" />
      </svg>
      <span className="pe-visually-hidden">{texto}</span>
    </span>
  )
}

export function ConteoPage() {
  const [eventos, setEventos] = useState<PublicEvent[] | null>(null)
  const [errorEventos, setErrorEventos] = useState<string | null>(null)
  const [eventoId, setEventoId] = useState<string | null>(null)
  const [conteo, setConteo] = useState<EventResults | null>(null)
  const [errorConteo, setErrorConteo] = useState<{ message: string; code: string } | null>(null)
  const [cargandoLista, setCargandoLista] = useState(true)
  const [cargandoConteo, setCargandoConteo] = useState(false)
  const [conteoDe, setConteoDe] = useState<string | null>(null)
  const [intento, setIntento] = useState(0)

  if (conteoDe !== eventoId) {
    setConteoDe(eventoId)
    setConteo(null)
    setErrorConteo(null)
    setCargandoConteo(Boolean(eventoId))
  }

  useEffect(() => {
    const controller = new AbortController()
    async function cargarEventos() {
      setCargandoLista(true)
      setErrorEventos(null)
      try {
        const pagina = await apiClient.listEvents(new URLSearchParams({ page_size: '100' }), controller.signal)
        if (controller.signal.aborted) return
        const lista = pagina.results
        setEventos(lista)
        setEventoId((actual) => {
          if (actual && lista.some((evento) => evento.event_id === actual)) return actual
          return lista.find((evento) => evento.voting_status === 'open')?.event_id ?? lista[0]?.event_id ?? null
        })
      } catch (cause) {
        if (controller.signal.aborted) return
        setErrorEventos(cause instanceof Error ? cause.message : 'No se pudieron consultar las convocatorias.')
      } finally {
        if (!controller.signal.aborted) setCargandoLista(false)
      }
    }
    void cargarEventos()
    return () => controller.abort()
  }, [intento])

  useEffect(() => {
    if (!eventoId) return undefined
    const controller = new AbortController()
    let timer = 0
    let activo = true

    async function cargar() {
      try {
        const datos = await obtenerResultadosPublicos(eventoId!, controller.signal)
        if (!activo || controller.signal.aborted) return
        setConteo(datos)
        setConteoDe(eventoId)
        setErrorConteo(null)
      } catch (cause) {
        if (!activo || controller.signal.aborted) return
        const codigo = cause instanceof ApiError ? cause.code : 'NETWORK_ERROR'
        const mensaje = cause instanceof Error ? cause.message : 'No se pudo consultar el conteo.'
        setErrorConteo({ message: mensaje, code: codigo })
        if (codigo === 'AUTH_REQUIRED' || codigo === 'RESULTS_PRIVATE' || codigo === 'NOT_FOUND') {
          setConteo(null)
        }
      } finally {
        if (activo && !controller.signal.aborted) setCargandoConteo(false)
      }
    }

    function programar() {
      window.clearTimeout(timer)
      if (!activo || document.hidden) return
      timer = window.setTimeout(() => {
        if (!activo) return
        void cargar().finally(programar)
      }, INTERVALO_MS)
    }

    void cargar().finally(programar)

    function alVolver() {
      if (document.hidden) return
      window.clearTimeout(timer)
      void cargar().finally(programar)
    }
    document.addEventListener('visibilitychange', alVolver)
    return () => {
      activo = false
      controller.abort()
      window.clearTimeout(timer)
      document.removeEventListener('visibilitychange', alVolver)
    }
  }, [eventoId, intento])

  const evento = eventos?.find((item) => item.event_id === eventoId) ?? null
  const filas = conteo?.results ?? []
  const total = filas.reduce((suma, fila) => suma + fila.vote_count, 0)
  const lideres = filas.filter((fila) => fila.rank === 1)
  const hayEmpate = lideres.length > 1

  return (
    <section className="content-page conteo-page" aria-labelledby="conteo-title">
      <p className="eyebrow">Conteo en vivo</p>
      <h1 id="conteo-title">Conteo de votos</h1>
      <p className="conteo-lead">
        Cada voto vale uno. El gráfico muestra cuántos votos lleva cada proyecto y qué parte del total es.
        Quien va primero lleva una corona. Si empatan, la llevan todos los empatados. No se muestra quién votó.
      </p>

      {cargandoLista && <LoadingState label="Cargando convocatorias" />}
      {errorEventos && (
        <ErrorState message={errorEventos} onRetry={() => setIntento((valor) => valor + 1)} />
      )}
      {eventos && eventos.length === 0 && (
        <p className="conteo-lead">Aún no hay convocatorias publicadas.</p>
      )}
      {eventos && eventos.length > 1 && (
        <label className="conteo-selector">
          Convocatoria
          <select
            value={eventoId ?? ''}
            onChange={(event) => setEventoId(event.target.value)}
          >
            {eventos.map((item) => (
              <option key={item.event_id} value={item.event_id}>{item.title}</option>
            ))}
          </select>
        </label>
      )}

      {evento && conteo?.results_visibility === 'private' && (
        <p className="conteo-aviso">Conteo privado de esta convocatoria. Todavía no está publicado para todo el público.</p>
      )}

      {eventoId && cargandoConteo && !conteo && !errorConteo && (
        <LoadingState label="Consultando el conteo" />
      )}

      {errorConteo && !conteo && (
        <div className="conteo-bloqueado">
          <p>{errorConteo.code === 'AUTH_REQUIRED' || errorConteo.code === 'RESULTS_PRIVATE' ? 'El conteo de esta convocatoria todavía no es público.' : errorConteo.message}</p>
          {errorConteo.code === 'AUTH_REQUIRED' && (
            <Link className="state-button" to="/acceso" state={{ from: { pathname: '/conteo' } }}>
              Ingresar
            </Link>
          )}
          {errorConteo.code === 'RESULTS_PRIVATE' && (
            <p>
              Podrás consultarlo aquí cuando la organización publique los resultados.
            </p>
          )}
          {errorConteo.code !== 'AUTH_REQUIRED' && errorConteo.code !== 'RESULTS_PRIVATE' && (
            <button className="state-button" type="button" onClick={() => setIntento((valor) => valor + 1)}>
              Reintentar
            </button>
          )}
        </div>
      )}

      {conteo && evento && (
        <>
          <div className="conteo-resumen">
            <p><strong>{evento.title}</strong></p>
            <p>{total === 1 ? '1 voto registrado' : `${total} votos registrados`}</p>
            <p>
              Actualizado <EventTime value={conteo.calculated_at} timeZone={evento.timezone} />. Se vuelve a consultar solo.
            </p>
            {errorConteo && <p className="conteo-aviso">{errorConteo.message} Se muestran los últimos conteos recibidos.</p>}
          </div>
          {hayEmpate && <p className="conteo-empate" role="status">Hay un empate en el primer lugar.</p>}
          {filas.length === 0 ? (
            <p className="conteo-lead">Esta convocatoria todavía no tiene proyectos en el conteo.</p>
          ) : (
            <ol className="conteo-lista" aria-label="Votos por proyecto">
              {filas.map((fila) => {
                const lider = fila.rank === 1
                const parte = porcentaje(fila.vote_count, total)
                return (
                  <li key={fila.project_id} className={lider ? 'conteo-fila conteo-fila-lider' : 'conteo-fila'}>
                    <div className="conteo-fila-cabeza">
                      {lider && <Corona empate={hayEmpate} />}
                      <h2>{fila.title}</h2>
                    </div>
                    <div className="conteo-pista" aria-hidden="true">
                      <span style={{ width: `${parte}%` }} />
                    </div>
                    <p>
                      <strong>{fila.vote_count}</strong>
                      {fila.vote_count === 1 ? ' voto' : ' votos'}
                      <span aria-hidden="true"> · </span>
                      <span>{textoPorcentaje(parte)}%</span>
                    </p>
                  </li>
                )
              })}
            </ol>
          )}
        </>
      )}
    </section>
  )
}
