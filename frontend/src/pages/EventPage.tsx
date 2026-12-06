import { Link, useLoaderData } from 'react-router-dom'
import type { loadEvent } from '../app/content-loaders'
import { catalogPath, votePath } from '../app/content-paths'
import { EventTime } from '../components/EventTime'
import './VotePage.css'

const votingStatus = {
  scheduled: 'Votación programada',
  open: 'Votación abierta',
  closed: 'Votación cerrada',
}

export function EventPage() {
  const { event } = useLoaderData<typeof loadEvent>()

  return (
    <article className="content-page public-content" aria-labelledby="event-title">
      <Link className="back-link" to="/">← Volver a las convocatorias</Link>
      <p className="eyebrow">Convocatoria</p>
      <h1 id="event-title">{event.title}</h1>
      <p className="content-lead content-prose">{event.description}</p>

      <div className="content-card event-facts">
        <span className="content-label">{votingStatus[event.voting_status]}</span>
        <dl>
          {event.venue && <div><dt>Lugar</dt><dd>{event.venue}</dd></div>}
          <div>
            <dt>Apertura de votación</dt>
            <dd><EventTime value={event.voting_opens_at} timeZone={event.timezone} /></dd>
          </div>
          <div>
            <dt>Cierre de votación</dt>
            <dd><EventTime value={event.voting_closes_at} timeZone={event.timezone} /></dd>
          </div>
          <div><dt>Zona horaria</dt><dd>{event.timezone}</dd></div>
        </dl>
      </div>

      <div className="vote-entry-links">
        <Link className="button" to={catalogPath(event.event_id)}>Ver proyectos <span aria-hidden="true">→</span></Link>
        <Link className="button" to={votePath(event.event_id)}>Ir a votar <span aria-hidden="true">→</span></Link>
      </div>
    </article>
  )
}
