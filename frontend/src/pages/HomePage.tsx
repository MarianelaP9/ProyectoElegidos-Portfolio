import { useState } from 'react'
import { Link, useLoaderData, useRevalidator } from 'react-router-dom'
import type { PublicEvent } from '../api/contracts'
import type { loadHomeEvents } from '../app/home-loaders'
import { catalogPath, eventPath, votePath } from '../app/content-paths'
import { HomeIcon } from '../components/home/HomeIcon'
import { ParticipationGuide } from '../components/home/ParticipationGuide'
import { ProjectPreviewCard } from '../components/home/ProjectPreviewCard'
import { ProjectPlaceholders } from '../components/home/PlaceholderCards'
import campusArt from '../assets/campus-ilustracion.svg'
import { usePublicHomeContent } from '../components/home/usePublicHomeContent'

const votingStatusLabels = {
  scheduled: 'Programada',
  open: 'Abierta',
  closed: 'Cerrada',
}

function eventDate(value: string, timeZone: string) {
  if (Number.isNaN(Date.parse(value))) return 'Por confirmar'
  try {
    return new Intl.DateTimeFormat('es-CL', { day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit', timeZone }).format(new Date(value))
  } catch {
    return 'Por confirmar'
  }
}

function EventAgenda({ event }: { event: PublicEvent | null }) {
  return (
    <aside className="pe-agenda-card" id="agenda" aria-labelledby="pe-agenda-heading">
      <div className="pe-agenda-title"><HomeIcon name="calendario" size={23} /><h2 id="pe-agenda-heading">Agenda e información</h2></div>
      <div className="pe-agenda-content">
        {event ? (
          <>
            <h3 className="pe-agenda-event-title">{event.title}</h3>
            <p className="pe-agenda-description">{event.description}</p>
            <dl className="pe-agenda-facts">
              <div><dt><HomeIcon name="lugar" size={18} />Lugar informado</dt><dd>{event.venue || 'Lugar por confirmar'}</dd></div>
              <div><dt><HomeIcon name="votacion" size={18} />Estado de votación</dt><dd>{votingStatusLabels[event.voting_status]}</dd></div>
              <div><dt><HomeIcon name="calendario" size={18} />Inicio de votación</dt><dd>{eventDate(event.voting_opens_at, event.timezone)}</dd></div>
              <div><dt><HomeIcon name="calendario" size={18} />Cierre de votación</dt><dd>{eventDate(event.voting_closes_at, event.timezone)}</dd></div>
            </dl>
            <Link className="pe-agenda-link" to={eventPath(event.event_id)}>Ver detalles de la convocatoria <HomeIcon name="flecha" size={16} /></Link>
          </>
        ) : (
          <>
            <p className="pe-agenda-intro">Cuando se publique la información de la muestra, aparecerá aquí.</p>
            <dl className="pe-agenda-facts pe-agenda-facts-empty">
              <div><dt><HomeIcon name="lugar" size={18} />Lugar</dt><dd>Por confirmar</dd></div>
            </dl>
          </>
        )}
      </div>
    </aside>
  )
}

function Feedback({ heading, text, retry }: { heading: string; text: string; retry?: () => void }) {
  return (
    <div className="pe-feedback" role="status">
      <div className="pe-feedback-icon"><HomeIcon name="info" size={24} /></div>
      <h3>{heading}</h3>
      <p>{text}</p>
      {retry && <button className="pe-inline-action" type="button" onClick={retry}>Volver a intentar <HomeIcon name="flecha" size={16} /></button>}
    </div>
  )
}

export function HomePage() {
  const { events, error } = useLoaderData<typeof loadHomeEvents>()
  const revalidator = useRevalidator()
  const [selectedEventId, setSelectedEventId] = useState<string | null>(null)
  const publishedEvents = events?.results ?? []
  const selectedEvent = publishedEvents.find(event => event.event_id === selectedEventId) ?? publishedEvents[0] ?? null
  const feed = usePublicHomeContent(selectedEvent?.event_id ?? null)
  const catalogTarget = selectedEvent ? catalogPath(selectedEvent.event_id) : '/catalogo'

  return (
    <div className="pe-home-page">
      <section id="inicio" className="pe-hero" aria-labelledby="pe-home-title">
        <div className="pe-hero-copy">
          <p className="pe-hero-kicker">MUESTRA ACADÉMICA · INGENIERÍA CIVIL INFORMÁTICA</p>
          <h1 id="pe-home-title">Muestra de Proyectos de<br className="pe-break-desktop" /> Ingeniería Civil Informática</h1>
          <p>Un espacio para conocer las propuestas de estudiantes, descubrir soluciones tecnológicas y acercarse a las ideas que transforman nuestro entorno.</p>
          <div className="pe-hero-actions">
            <Link className="pe-hero-button pe-button-light" to={catalogTarget}><HomeIcon name="proyectos" size={19} />Ver proyectos <HomeIcon name="flecha" size={17} /></Link>
            <a className="pe-hero-button pe-button-clear" href="#votacion"><HomeIcon name="votacion" size={19} />Conocer la votación</a>
          </div>
        </div>
        <div className="pe-hero-visual" aria-hidden="true">
          <img className="pe-hero-campus-art" src={campusArt} alt="" />
          <span className="pe-hero-sticker">Ideas que transforman</span>
        </div>
      </section>

      {error && (
        <div className="pe-api-alert" role="status">
          <span><HomeIcon name="info" size={18} /> {error}</span>
          <button type="button" onClick={() => void revalidator.revalidate()}>Reintentar</button>
        </div>
      )}

      {publishedEvents.length > 1 && (
        <div className="pe-event-selector">
          <label htmlFor="pe-event-select">Convocatoria que deseas explorar</label>
          <select id="pe-event-select" value={selectedEvent?.event_id ?? ''} onChange={e => setSelectedEventId(e.target.value)}>
            {publishedEvents.map(item => <option key={item.event_id} value={item.event_id}>{item.title}</option>)}
          </select>
          <Link to="/catalogo">Ver todas las convocatorias</Link>
        </div>
      )}

      <div className="pe-projects-and-agenda">
        <section id="proyectos" className="pe-projects-section" aria-labelledby="pe-projects-heading">
          <div className="pe-section-heading"><h2 id="pe-projects-heading">Explora proyectos</h2><Link className="pe-more-link" to={catalogTarget}>Ver todos los proyectos <HomeIcon name="flecha" size={17} /></Link></div>
          {selectedEvent === null ? (
            <ProjectPlaceholders detail={error ? 'Vista previa: los proyectos no pueden consultarse mientras la API esté desconectada.' : 'Aún no hay proyectos públicos para mostrar.'} />
          ) : feed.projectsStatus === 'loading' ? (
            <Feedback heading="Cargando proyectos" text="Estamos consultando las fichas públicas del catálogo." />
          ) : feed.projectsStatus === 'error' ? (
            <><ProjectPlaceholders detail="El catálogo no respondió; las fichas publicadas se mostrarán cuando vuelva a estar disponible." /><button className="pe-retry-link" type="button" onClick={feed.retry}>Volver a consultar proyectos</button></>
          ) : feed.projects.length > 0 ? (
            <div className="pe-projects-grid">{feed.projects.map(project => <ProjectPreviewCard project={project} eventId={selectedEvent.event_id} key={project.project_id} />)}</div>
          ) : (
            <ProjectPlaceholders detail="Las fichas reales de proyectos aparecerán aquí cuando sean publicadas." />
          )}
        </section>

        <EventAgenda event={selectedEvent} />
      </div>

      <ParticipationGuide />

      <section id="votacion" className="pe-participation" aria-labelledby="pe-vote-heading">
        <div><p className="pe-participation-kicker">TU PARTICIPACIÓN IMPORTA</p><h2 id="pe-vote-heading">Conoce los proyectos. Participa de la muestra.</h2><p>Cada estudiante o invitado con inscripción confirmada elige un proyecto por cada convocatoria de la muestra. Ingresa para votar o revisar tu resumen.</p></div>
        <div className="pe-participation-action">
          <Link className="pe-hero-button pe-button-light" to="/inscripcion"><HomeIcon name="acceso" size={18} />Inscripción estudiante <HomeIcon name="flecha" size={17} /></Link>
          {selectedEvent && <Link className="pe-hero-button pe-button-light" to={votePath(selectedEvent.event_id)}><HomeIcon name="votacion" size={18} />Ir a votar <HomeIcon name="flecha" size={17} /></Link>}
          <Link className="pe-hero-button pe-button-light" to="/acceso"><HomeIcon name="acceso" size={18} />Acceder a mi cuenta <HomeIcon name="flecha" size={17} /></Link>
          <small>El acceso no garantiza que la votación esté abierta o que tu cuenta sea elegible.</small>
        </div>
      </section>
    </div>
  )
}
