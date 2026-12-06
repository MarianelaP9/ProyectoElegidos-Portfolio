import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, descargarAuditoria, obtenerAuditoria, type DescargaAuditoria } from '../api/client'
import type { AuditoriaEvento, AuditoriaPanel } from '../api/contracts'
import { ErrorState, LoadingState } from '../components/AsyncState'
import { EventTime } from '../components/EventTime'
import { useSession } from '../session/useSession'
import './AuditoriaPage.css'
import './ConteoPage.css'

const INTERVALO_MS = 5000

const DESCARGAS: { clave: DescargaAuditoria; titulo: string; detalle: string }[] = [
  { clave: 'estudiantes', titulo: 'Estudiantes inscritos', detalle: 'Nombre, correo, carrera, ramo y si ya puede votar.' },
  { clave: 'invitados', titulo: 'Invitados inscritos', detalle: 'Nombre, correo, teléfono e institución.' },
  { clave: 'consultoria', titulo: 'Votos de Consultoría', detalle: 'Nombre, correo y el proyecto de consultoría por el que votó.' },
  { clave: 'especialidad', titulo: 'Votos de Especialidad 03', detalle: 'Nombre, correo y el proyecto de especialidad por el que votó.' },
  { clave: 'iot', titulo: 'Votos de la Feria IoT', detalle: 'Nombre, correo y el proyecto de la feria por el que votó.' },
]

function porcentaje(votos: number, total: number): number {
  if (total <= 0) return 0
  return (votos / total) * 100
}

function textoPorcentaje(valor: number): string {
  return new Intl.NumberFormat('es-CL', { maximumFractionDigits: 1 }).format(valor)
}

function textoVotos(total: number): string {
  return total === 1 ? '1 voto registrado' : `${total} votos registrados`
}

function estadoVotacion(estado: AuditoriaEvento['voting_status']): string {
  if (estado === 'open') return 'La votación está abierta.'
  if (estado === 'closed') return 'La votación está cerrada.'
  return 'La votación aún no abre.'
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

function ConteoEvento({ evento }: { evento: AuditoriaEvento }) {
  const filas = evento.results
  const lideres = filas.filter((fila) => fila.rank === 1 && fila.vote_count > 0)
  const hayEmpate = lideres.length > 1
  return (
    <article className="auditoria-evento" aria-labelledby={`evento-${evento.event_id}`}>
      <h3 id={`evento-${evento.event_id}`}>{evento.title}</h3>
      <p>{textoVotos(evento.total_votes)}. {estadoVotacion(evento.voting_status)}</p>
      <p>Actualizado <EventTime value={evento.calculated_at} timeZone={evento.timezone} />.</p>
      {hayEmpate && <p className="conteo-empate" role="status">Hay un empate en el primer lugar.</p>}
      {filas.length === 0 ? (
        <p>Esta convocatoria todavía no tiene proyectos.</p>
      ) : (
        <ol className="conteo-lista" aria-label={`Votos de ${evento.title}`}>
          {filas.map((fila) => {
            const lider = fila.rank === 1 && fila.vote_count > 0
            const parte = porcentaje(fila.vote_count, evento.total_votes)
            return (
              <li key={fila.project_id} className={lider ? 'conteo-fila conteo-fila-lider' : 'conteo-fila'}>
                <div className="conteo-fila-cabeza">
                  {lider && <Corona empate={hayEmpate} />}
                  <h4>{fila.title}</h4>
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
    </article>
  )
}

export function AuditoriaPage() {
  const { status, user } = useSession()
  const [panel, setPanel] = useState<AuditoriaPanel | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [cargando, setCargando] = useState(true)
  const [intento, setIntento] = useState(0)
  const [descarga, setDescarga] = useState<DescargaAuditoria | null>(null)
  const [errorDescarga, setErrorDescarga] = useState<string | null>(null)

  useEffect(() => {
    if (status !== 'authenticated' || !user?.is_auditor) return undefined
    const controller = new AbortController()
    let timer = 0
    let activo = true

    async function cargar() {
      try {
        const datos = await obtenerAuditoria(controller.signal)
        if (!activo || controller.signal.aborted) return
        setPanel(datos)
        setError(null)
      } catch (cause) {
        if (!activo || controller.signal.aborted) return
        setError(cause instanceof Error ? cause.message : 'No se pudo consultar la auditoría.')
      } finally {
        if (activo && !controller.signal.aborted) setCargando(false)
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
  }, [status, user?.is_auditor, intento])

  async function bajar(clave: DescargaAuditoria) {
    setErrorDescarga(null)
    setDescarga(clave)
    try {
      await descargarAuditoria(clave)
    } catch (cause) {
      setErrorDescarga(cause instanceof ApiError ? cause.message : 'No se pudo descargar el archivo.')
    } finally {
      setDescarga(null)
    }
  }

  if (status === 'loading') {
    return <LoadingState label="Comprobando tu sesión" />
  }

  if (status !== 'authenticated') {
    return (
      <section className="content-page auditoria-page" aria-labelledby="auditoria-title">
        <p className="eyebrow">Auditoría</p>
        <h1 id="auditoria-title">Área de auditoría</h1>
        <p className="auditoria-lead">Inicia sesión con una cuenta del equipo de auditoría para ver los resultados y descargar los listados.</p>
        <Link className="button" to="/acceso" state={{ from: { pathname: '/auditoria' } }}>Ingresar</Link>
      </section>
    )
  }

  if (!user?.is_auditor) {
    return (
      <section className="content-page auditoria-page" aria-labelledby="auditoria-title">
        <p className="eyebrow">Auditoría</p>
        <h1 id="auditoria-title">Área reservada</h1>
        <p className="auditoria-lead">Esta área es solo para el equipo de auditoría de la muestra. Tu cuenta no tiene ese acceso.</p>
        <Link className="button" to="/">Volver al inicio</Link>
      </section>
    )
  }

  const consultoriaPublicada = panel?.categories.some((categoria) => categoria.key === 'consultoria' && categoria.events.length > 0) ?? false
  const especialidadPublicada = panel?.categories.some((categoria) => categoria.key === 'especialidad' && categoria.events.length > 0) ?? false
  const feriaPublicada = panel?.categories.some((categoria) => categoria.key === 'iot' && categoria.events.length > 0) ?? false

  return (
    <section className="content-page auditoria-page" aria-labelledby="auditoria-title">
      <p className="eyebrow">Equipo de auditoría</p>
      <h1 id="auditoria-title">Auditoría de la muestra</h1>
      <p className="auditoria-lead">
        Aquí ves quién va primero en cada convocatoria. Los archivos Excel sirven para revisar,
        persona por persona, que la inscripción y el voto correspondan a un estudiante o a un invitado real.
        Quien no ha votado aparece como «Sin voto».
      </p>

      {cargando && !panel && <LoadingState label="Consultando la auditoría" />}
      {error && !panel && <ErrorState message={error} onRetry={() => { setCargando(true); setIntento((valor) => valor + 1) }} />}

      {panel && (
        <>
          <div className="auditoria-cifras" aria-label="Inscripciones">
            <p><strong>{panel.students_count}</strong> {panel.students_count === 1 ? 'estudiante inscrito' : 'estudiantes inscritos'}</p>
            <p><strong>{panel.guests_count}</strong> {panel.guests_count === 1 ? 'invitado inscrito' : 'invitados inscritos'}</p>
          </div>

          <div className="auditoria-descargas">
            <h2>Descargas</h2>
            {errorDescarga && <p className="form-error" role="alert">{errorDescarga}</p>}
            <ul>
              {DESCARGAS.filter(item => item.clave !== 'iot' || feriaPublicada).map((item) => {
                const bloqueada = (item.clave === 'consultoria' && !consultoriaPublicada) || (item.clave === 'especialidad' && !especialidadPublicada)
                return (
                  <li key={item.clave}>
                    <h3>{item.titulo}</h3>
                    <p>{bloqueada ? 'Todavía no hay una convocatoria publicada para este archivo.' : item.detalle}</p>
                    <button className="button" type="button" disabled={descarga !== null || bloqueada} onClick={() => void bajar(item.clave)}>
                      {descarga === item.clave ? 'Preparando archivo…' : 'Descargar Excel'}
                    </button>
                  </li>
                )
              })}
            </ul>
          </div>

          <div className="auditoria-resultados">
            {panel.categories.map((categoria) => (
              <section key={categoria.key} aria-labelledby={`categoria-${categoria.key}`}>
                <h2 id={`categoria-${categoria.key}`}>{categoria.label}</h2>
                {categoria.events.length === 0 ? (
                  <p className="auditoria-lead">Todavía no hay una convocatoria publicada.</p>
                ) : (
                  categoria.events.map((evento) => <ConteoEvento key={evento.event_id} evento={evento} />)
                )}
              </section>
            ))}
          </div>
          {error && <p className="conteo-aviso">{error} Se muestran los últimos datos recibidos.</p>}
        </>
      )}
    </section>
  )
}
