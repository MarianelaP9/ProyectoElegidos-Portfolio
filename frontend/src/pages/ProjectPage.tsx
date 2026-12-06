import { useId, useRef, useState } from 'react'
import { Link, useLoaderData, useLocation } from 'react-router-dom'
import { contentImageUrl } from '../api/client'
import type { loadProject } from '../app/content-loaders'
import { catalogPath, eventPath, confirmVotePath } from '../app/content-paths'
import { EmptyState } from '../components/AsyncState'
import { EventTime } from '../components/EventTime'
import { ProjectVotePanel } from '../components/ProjectVotePanel'
import { HomeIcon } from '../components/home/HomeIcon'
import './CatalogPage.css'
import './ProjectGalleryModal.css'
import './VotePage.css'

export function LegacyProjectPage() {
  return (
    <div className="pe-catalog-screen pe-project-screen" aria-labelledby="project-title">
      <Link className="pe-catalog-back" to="/catalogo">← Volver al catálogo</Link>
      <h1 id="project-title">Ficha del proyecto</h1>
      <EmptyState title="Selecciona una convocatoria">
        Abre la ficha desde el catálogo del evento para consultar su información pública.
      </EmptyState>
    </div>
  )
}

export function ProjectPage() {
  const { event, project } = useLoaderData<typeof loadProject>()
  const { state } = useLocation()
  const catalogSearch = typeof state?.catalogSearch === 'string' ? state.catalogSearch : ''
  const backToCatalog = { pathname: catalogPath(event.event_id), search: catalogSearch }
  const stand = project.stand
  const esConsultoria = event.title.localeCompare('Consultoria', 'es', { sensitivity: 'base' }) === 0
  const imageDialogRef = useRef<HTMLDialogElement>(null)
  const galleryTitleId = useId()
  const [activeImageIndex, setActiveImageIndex] = useState(0)
  const activeImage = project.images[activeImageIndex] ?? project.images[0]

  function openImage(index: number) {
    setActiveImageIndex(index)
    imageDialogRef.current?.showModal()
  }

  function closeImage() {
    imageDialogRef.current?.close()
  }

  function moveImage(delta: number) {
    setActiveImageIndex(current => (current + delta + project.images.length) % project.images.length)
  }

  return (
    <article className="pe-catalog-screen pe-project-screen" aria-labelledby="project-title">
      <div className="pe-project-breadcrumb">
        <Link to="/catalogo">Catálogo</Link><span aria-hidden="true">/</span>
        <Link to={eventPath(event.event_id)}>{event.title}</Link><span aria-hidden="true">/</span>
        <span aria-current="page">Ficha del proyecto</span>
      </div>
      <Link className="pe-catalog-back" to={backToCatalog}>← Volver al catálogo</Link>

      <header className="pe-project-header">
        <div>
          <p className="pe-catalog-kicker">FICHA PÚBLICA DEL PROYECTO</p>
          <h1 id="project-title">{project.title}</h1>
          <p>{project.summary}</p>
          <span className="pe-project-status">{project.is_eligible ? 'Elegible para votación' : 'Sin votación'}</span>
          {project.is_eligible && <div className="pe-project-header-action"><Link className="pe-hero-button pe-button-light" to={confirmVotePath(event.event_id, project.project_id)}><HomeIcon name="votacion" size={18} />Ir a la votación</Link></div>}
        </div>
        <span className="pe-project-header-emblem" aria-hidden="true"><HomeIcon name="proyectos" size={82} /></span>
      </header>

      <div className="pe-project-detail-layout">
        <div className="pe-project-detail-main">
          <section className="pe-project-panel" aria-labelledby="project-description">
            <h2 id="project-description">Sobre el proyecto</h2>
            <p className="pe-project-description">{project.description}</p>
            {project.team_members.length > 0 && (
              <div className="pe-project-team">
                <h3>Integrantes</h3>
                <ul>{project.team_members.map(({ display_name }, index) => <li key={`${display_name}-${index}`}>{display_name}</li>)}</ul>
              </div>
            )}
          </section>

          <section className="pe-project-panel" aria-labelledby="project-gallery">
            <div className="pe-project-panel-heading">
              <h2 id="project-gallery">Galería del proyecto</h2>
              <span>{project.images.length === 1 ? '1 imagen' : `${project.images.length} imágenes`}</span>
            </div>
            {project.images.length ? (
              <ul className="pe-detail-gallery">
                {project.images.map((image, index) => (
                  <li key={image.image_id}>
                    <button
                      type="button"
                      className="pe-gallery-image-button"
                      onClick={() => openImage(index)}
                      aria-haspopup="dialog"
                      aria-label={`Ampliar imagen ${index + 1} de ${project.images.length}: ${image.alt_text || 'imagen del proyecto'}`}
                    >
                      <img alt={image.alt_text || 'Imagen del proyecto'} loading="lazy" src={contentImageUrl(image.url)} />
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="pe-detail-gallery-empty"><HomeIcon name="proyectos" size={34} /><p>Este proyecto todavía no tiene imágenes publicadas.</p></div>
            )}
          </section>
        </div>

        <aside className="pe-project-detail-aside" aria-label="Información adicional">
          <ProjectVotePanel event={event} project={project} />
          {!esConsultoria && (
            <section className="pe-project-panel pe-project-stand" aria-labelledby="project-visit">
              <div className="pe-project-panel-dark-heading"><HomeIcon name="lugar" size={20} /><h2 id="project-visit">Visita el stand</h2></div>
              <div className="pe-project-aside-body">
                {event.venue ? (
                  <>
                    <h3>{event.venue}</h3>
                    <p>La muestra se realiza en este lugar.</p>
                  </>
                ) : stand ? (
                  <>
                    <h3>{stand.label}</h3>
                    <p>{stand.location}</p>
                  </>
                ) : (
                  <p>No hay información de stand publicada.</p>
                )}
                {event.venue && stand && <p><strong>Stand:</strong> {stand.label}</p>}
                {stand?.presentation_starts_at && stand.presentation_ends_at && (
                  <p><strong>Presentación:</strong> <EventTime value={stand.presentation_starts_at} timeZone={event.timezone} /> a <EventTime value={stand.presentation_ends_at} timeZone={event.timezone} /></p>
                )}
              </div>
            </section>
          )}
          {project.links.length > 0 && (
            <section className="pe-project-panel pe-project-links-panel" aria-labelledby="project-links">
              <h2 id="project-links">Enlaces del proyecto</h2>
              <ul className="pe-project-links-list">
                {project.links.map((link, index) => (
                  <li key={`${link.url}-${index}`}>
                    <span className="pe-project-link-label">{link.link_type === 'demo' ? 'Demostración' : 'Enlace real'}</span>
                    <a href={link.url} target="_blank" rel="noopener noreferrer">{link.label}<HomeIcon name="externo" size={15} /><span className="pe-visually-hidden"> (abre en otra pestaña)</span></a>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <Link className="pe-project-return-link" to={backToCatalog}><HomeIcon name="flecha" size={17} /> Volver a los proyectos</Link>
        </aside>
      </div>

      {activeImage && (
        <dialog
          ref={imageDialogRef}
          className="pe-gallery-modal"
          aria-labelledby={galleryTitleId}
          onClick={event => {
            if (event.target === event.currentTarget) closeImage()
          }}
          onKeyDown={event => {
            if (event.key === 'ArrowLeft') {
              event.preventDefault()
              moveImage(-1)
            } else if (event.key === 'ArrowRight') {
              event.preventDefault()
              moveImage(1)
            }
          }}
        >
          <div className="pe-gallery-modal-panel">
            <header className="pe-gallery-modal-toolbar">
              <div>
                <h2 id={galleryTitleId}>Galería: {project.title}</h2>
                <span aria-live="polite">Imagen {activeImageIndex + 1} de {project.images.length}</span>
              </div>
              <button type="button" className="pe-gallery-modal-close" onClick={closeImage} aria-label="Cerrar imagen ampliada">×</button>
            </header>
            <figure className="pe-gallery-modal-figure">
              <img
                src={contentImageUrl(activeImage.url)}
                alt={activeImage.alt_text || `Imagen ${activeImageIndex + 1} del proyecto ${project.title}`}
              />
              {activeImage.alt_text && <figcaption>{activeImage.alt_text}</figcaption>}
            </figure>
            {project.images.length > 1 && (
              <nav className="pe-gallery-modal-navigation" aria-label="Navegación entre imágenes">
                <button type="button" onClick={() => moveImage(-1)} aria-label="Imagen anterior">← Anterior</button>
                <span>Usa las flechas del teclado para navegar</span>
                <button type="button" onClick={() => moveImage(1)} aria-label="Imagen siguiente">Siguiente →</button>
              </nav>
            )}
          </div>
        </dialog>
      )}
    </article>
  )
}
