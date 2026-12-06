import { HomeIcon } from './HomeIcon'

/** Espacios vacíos rotulados: no representan proyectos reales. */
const projectSlots = [
  { title: 'Proyectos por publicar', description: 'Las fichas públicas de los equipos aparecerán en este espacio.', tone: 'rose' },
  { title: 'Explora las iniciativas', description: 'Cada proyecto publicado tendrá su propia ficha y detalles.', tone: 'mint' },
  { title: 'Conoce a los equipos', description: 'Podrás descubrir las propuestas cuando estén disponibles.', tone: 'slate' },
] as const

export function ProjectPlaceholders({ detail }: { detail: string }) {
  return (
    <>
      <div className="pe-unavailable-note" role="status">{detail}</div>
      <div className="pe-projects-grid">
        {projectSlots.map((slot) => (
          <article className="pe-project-card pe-empty-tile" key={slot.title}>
            <div className={`pe-placeholder-art pe-project-placeholder pe-placeholder-${slot.tone}`} aria-hidden="true">
              <span className="pe-placeholder-shape pe-placeholder-shape-1" />
              <span className="pe-placeholder-shape pe-placeholder-shape-2" />
              <span className="pe-placeholder-device"><HomeIcon name="proyectos" size={44} /></span>
            </div>
            <div className="pe-project-body">
              <h3>{slot.title}</h3>
              <p>{slot.description}</p>
              <div className="pe-project-bottom"><span className="pe-topic">Ficha pendiente</span><span className="pe-card-arrow pe-card-arrow-inactive" aria-hidden="true"><HomeIcon name="flecha" size={20} /></span></div>
            </div>
          </article>
        ))}
      </div>
    </>
  )
}
