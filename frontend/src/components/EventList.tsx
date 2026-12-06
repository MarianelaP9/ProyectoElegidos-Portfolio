import { Link } from 'react-router-dom'
import type { ContentPage, PublicEvent } from '../api/contracts'
import { eventPath, catalogPath } from '../app/content-paths'
import { EmptyState } from './AsyncState'
import { ContentPagination } from './ContentPagination'

export function EventList({ events }: { events: ContentPage<PublicEvent> }) {
  if (!events.results.length) {
    return (
      <EmptyState title="Aún no hay eventos publicados">
        Las convocatorias aparecerán aquí cuando la organización las publique.
      </EmptyState>
    )
  }

  return (
    <>
      <ul className="content-grid">
        {events.results.map((event) => (
          <li className="content-card event-card" key={event.event_id}>
            <p className="card-eyebrow">Convocatoria</p>
            <h3><Link to={eventPath(event.event_id)}>{event.title}</Link></h3>
            <p>{event.description}</p>
            {event.venue && <p className="content-note">{event.venue}</p>}
            <div className="event-card-actions"><Link className="vote-secondary" to={catalogPath(event.event_id)}>Explorar proyectos <span aria-hidden="true">→</span></Link></div>
          </li>
        ))}
      </ul>
      <ContentPagination label="Páginas de convocatorias" page={events} />
    </>
  )
}
