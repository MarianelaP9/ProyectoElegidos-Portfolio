import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Navigate, useLocation, useParams } from 'react-router-dom'
import { apiClient, ApiError } from '../api/client'
import type { Ballot, BallotCategoryKey } from '../api/contracts'
import { LoadingState, ErrorState } from '../components/AsyncState'
import { VoteFrame } from '../components/vote/VoteFrame'
import { mensajeDeError } from '../voting/messages'
import './VotePage.css'

type Selections = Partial<Record<BallotCategoryKey, string>>
type Category = Ballot['categories'][number]
type Submission = { key: string; choices: Selections } & (
  | { kind: 'joint' }
  | { kind: 'individual'; category: Category; project: Category['projects'][number] }
)

const votingStatus = {
  open: 'Votación abierta',
  scheduled: 'Votación programada',
  closed: 'Votación cerrada',
}

export function BallotPage({ fallback }: { fallback: ReactNode }) {
  const { eventId = '', projectId } = useParams()
  const location = useLocation()
  const [ballot, setBallot] = useState<Ballot | null>(null)
  const [selection, setSelection] = useState<Selections>({})
  const [state, setState] = useState<'loading' | 'ready' | 'legacy' | 'error' | 'auth'>('loading')
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [sending, setSending] = useState(false)
  const [retry, setRetry] = useState<Submission | null>(null)
  const [notice, setNotice] = useState('')
  const busy = useRef(false)
  const alertRef = useRef<HTMLParagraphElement>(null)

  useEffect(() => { if (error) alertRef.current?.focus() }, [error])

  useEffect(() => {
    const controller = new AbortController()
    apiClient.getBallot(eventId, controller.signal).then(data => {
      if (controller.signal.aborted) return
      setBallot(data)
      setSelection(previous => Object.fromEntries(data.categories.map(category => [
        category.key,
        category.projects.find(project => project.project_id === previous[category.key])?.project_id ??
          category.projects.find(project => project.project_id === projectId)?.project_id ?? '',
      ])))
      setError(null)
      setState('ready')
    }).catch(cause => {
      if (controller.signal.aborted) return
      if (cause instanceof ApiError && cause.code === 'BALLOT_NOT_APPLICABLE') setState('legacy')
      else if (cause instanceof ApiError && cause.code === 'AUTH_REQUIRED') setState('auth')
      else { setError(mensajeDeError(cause)); setState('error') }
    })
    return () => controller.abort()
  }, [eventId, projectId, attempt])

  const pending = ballot?.categories.filter(category => !category.vote) ?? []
  const registered = (ballot?.categories.length ?? 0) - pending.length
  const jointAvailable = pending.length > 1 && pending.every(category => category.can_vote)
  const jointReady = jointAvailable && pending.every(category =>
    category.projects.some(project => project.project_id === selection[category.key]),
  )

  async function send(submission: Submission) {
    if (!ballot || busy.current) return
    busy.current = true
    setSending(true)
    setError(null)
    setNotice('')
    try {
      if (submission.kind === 'joint') {
        setBallot(await apiClient.castBallot(eventId, submission.choices, submission.key))
      } else {
        const { category, project } = submission
        const receipt = await apiClient.castVote(category.event_id, project.project_id, submission.key)
        const categories = ballot.categories.map(entry => entry.key === category.key ? {
          ...entry,
          can_vote: false,
          vote: {
            project_id: project.project_id,
            project_title: project.title,
            registered_at: receipt.registered_at,
          },
        } : entry)
        setBallot({ ...ballot, categories, completed: categories.every(entry => entry.vote !== null) })
        setNotice(`Voto registrado en ${category.event_title}.`)
      }
      setRetry(null)
    } catch (cause) {
      if (cause instanceof ApiError && cause.code === 'AUTH_REQUIRED') { setState('auth'); return }
      // Consultar el servidor antes de reintentar un envío que pudo haberse guardado.
      try {
        const latest = await apiClient.getBallot(eventId)
        setBallot(latest)
        setRetry(null)
        const saved = Object.entries(submission.choices).every(([key, projectId]) =>
          latest.categories.some(category => category.key === key && category.vote?.project_id === projectId),
        )
        if (saved && submission.kind === 'individual') {
          setNotice(`Voto registrado en ${submission.category.event_title}.`)
        } else if (!saved) {
          setError(mensajeDeError(cause))
        }
      } catch (refreshError) {
        if (refreshError instanceof ApiError && refreshError.code === 'AUTH_REQUIRED') { setState('auth'); return }
        setRetry(submission)
        setError('No pudimos confirmar el envío. Puedes reintentar las mismas elecciones de forma segura.')
      }
    } finally {
      busy.current = false
      setSending(false)
    }
  }

  function submitJoint(event: FormEvent) {
    event.preventDefault()
    if (!ballot || !jointReady || retry || busy.current) return
    const choices = Object.fromEntries(ballot.categories.map(category => [
      category.key, category.vote?.project_id ?? selection[category.key],
    ]))
    void send({ kind: 'joint', choices, key: crypto.randomUUID() })
  }

  function refreshBallot() {
    if (busy.current || retry) return
    setState('loading')
    setAttempt(previous => previous + 1)
  }

  if (state === 'legacy') return fallback
  if (state === 'auth') return <Navigate to="/acceso" replace state={{ from: location }} />
  if (state === 'loading') return <VoteFrame title="Tu votación"><LoadingState label="Cargando tu papeleta" /></VoteFrame>
  if (state === 'error' || !ballot) return <VoteFrame title="Tu votación"><ErrorState message={error ?? 'No se pudo cargar la votación.'} onRetry={refreshBallot} /></VoteFrame>

  return (
    <VoteFrame title={ballot.completed ? 'Resumen de tu votación' : 'Elige tus proyectos'} backTo="/catalogo" backLabel="← Volver a los proyectos">
      {ballot.completed ? (
        <>
          <p className="vote-lead" role="status">Tu votación está registrada. Ya no puedes votar nuevamente ni cambiar tus elecciones.</p>
          <dl className="vote-receipt ballot-receipt">
            {ballot.categories.map(category => (
              <div key={category.key}>
                <dt>{category.label}</dt>
                <dd><strong>{category.vote?.project_title}</strong></dd>
                <dd>Registrado el {new Date(category.vote!.registered_at).toLocaleString('es-CL', { timeZone: 'America/Santiago' })} (hora de Chile).</dd>
              </div>
            ))}
          </dl>
        </>
      ) : (
        <>
          <p className="vote-lead">Puedes votar en cada convocatoria abierta por separado. Para enviar juntos tus votos pendientes, elige un proyecto en cada una.</p>
          {ballot.messages.map(message => <p className="vote-reasons" key={message}>{message}</p>)}
          <div className="ballot-progress">
            <span role="status">{registered} de {ballot.categories.length} votos registrados</span>
            <button className="vote-secondary" type="button" disabled={sending || !!retry} onClick={refreshBallot}>
              Actualizar estado
            </button>
          </div>
          <form className="ballot-form" aria-busy={sending} onSubmit={submitJoint}>
            {ballot.categories.map(category => {
              const project = category.projects.find(item => item.project_id === selection[category.key])
              const selectId = `ballot-${category.key}`
              return (
                <section className="ballot-field" key={category.key} aria-labelledby={`${selectId}-title`}>
                  <div className="ballot-field-header">
                    <h2 id={`${selectId}-title`}>{category.event_title}</h2>
                    <p className="ballot-selection">{category.vote ? 'Voto registrado' : votingStatus[category.voting_status]}</p>
                  </div>
                  {category.vote ? (
                    <p className="ballot-choice"><strong>{category.vote.project_title}</strong></p>
                  ) : category.projects.length ? (
                    <div className="ballot-field-actions">
                      <label className="pe-visually-hidden" htmlFor={selectId}>{category.label}</label>
                      <select id={selectId} name={category.key} value={project?.project_id ?? ''}
                        disabled={sending || !!retry || !category.can_vote}
                        onChange={event => setSelection(previous => ({ ...previous, [category.key]: event.target.value }))}>
                        <option value="">Selecciona un proyecto</option>
                        {category.projects.map(item => <option key={item.project_id} value={item.project_id}>{item.title}</option>)}
                      </select>
                      <button className="state-button" type="button" disabled={sending || !!retry || !category.can_vote || !project}
                        aria-describedby={`${selectId}-title`}
                        onClick={() => project && void send({
                          kind: 'individual', category, project,
                          choices: { [category.key]: project.project_id },
                          key: crypto.randomUUID(),
                        })}>
                        Votar en este evento
                      </button>
                    </div>
                  ) : <p className="ballot-selection">Todavía no hay proyectos elegibles.</p>}
                  {project && !category.vote && <p className="ballot-selection">{project.title}</p>}
                </section>
              )
            })}
            <p className="vote-warning">Los votos registrados son definitivos.</p>
            {pending.length > 1 && !retry && (
              <>
                {!jointAvailable && <p className="ballot-selection">El voto conjunto se habilita cuando todas tus convocatorias pendientes están abiertas y tienen proyectos elegibles.</p>}
                <button className="state-button" type="submit" disabled={sending || !jointReady}>
                  Votar en conjunto
                </button>
              </>
            )}
          </form>
        </>
      )}
      {notice && !ballot.completed && <p className="ballot-notice" role="status">{notice}</p>}
      {error && <p className="vote-alert" role="alert" tabIndex={-1} ref={alertRef}>{error}</p>}
      {retry && <button className="state-button" type="button" disabled={sending} onClick={() => void send(retry)}>
        {sending ? 'Comprobando el envío…' : 'Reintentar el mismo envío'}
      </button>}
    </VoteFrame>
  )
}
