import { useEffect, useRef, useState } from 'react'
import { Form, Link, useLoaderData, useSearchParams, useSubmit } from 'react-router-dom'
import { contentImageUrl } from '../api/client'
import type { ProjectSummary } from '../api/contracts'
import type { loadCatalog, loadCatalogIndex } from '../app/content-loaders'
import { catalogPath, projectPath, confirmVotePath } from '../app/content-paths'
import { EmptyState } from '../components/AsyncState'
import { ContentPagination } from '../components/ContentPagination'
import { EventList } from '../components/EventList'
import { HomeIcon } from '../components/home/HomeIcon'
import campusArt from '../assets/campus-ilustracion.svg'
import './CatalogPage.css'
import '../components/home/ProjectCardsClickable.css'

const academicFilters = [
  { name: 'career_id', label: 'carrera' },
  { name: 'course_id', label: 'ramo' },
]

function ProjectCover({ project }: { project: ProjectSummary }) {
  const [imageFailed, setImageFailed] = useState(false)
  return project.cover_image_url && !imageFailed ? (
    <img
      className="pe-catalog-cover"
      src={contentImageUrl(project.cover_image_url)}
      alt=""
      loading="lazy"
      onError={() => setImageFailed(true)}
    />
  ) : (
    <div className="pe-catalog-cover pe-catalog-cover-empty" aria-label="Sin imagen publicada">
      <span className="pe-catalog-cover-orbit" aria-hidden="true" />
      <HomeIcon name="proyectos" size={52} />
      <span>Proyecto académico</span>
    </div>
  )
}

function GalleryHero({ description }: { description: string }) {
  return (
    <section className="pe-hero" aria-labelledby="catalog-title">
      <div className="pe-hero-copy">
        <p className="pe-hero-kicker">INNOVACIÓN Y TECNOLOGÍA · INGENIERÍA CIVIL INFORMÁTICA</p>
        <h1 id="catalog-title">Galería de proyectos</h1>
        <p>{description}</p>
        <div className="pe-hero-actions">
          <Link className="pe-hero-button pe-button-light" to="/"><span aria-hidden="true">←</span> Volver al inicio</Link>
          <Link className="pe-hero-button pe-button-clear" to="/#votacion"><HomeIcon name="votacion" size={19} />Conocer la votación</Link>
        </div>
      </div>
      <div className="pe-hero-visual" aria-hidden="true">
        <img className="pe-hero-campus-art" src={campusArt} alt="" />
        <span className="pe-hero-sticker">Ideas que transforman</span>
      </div>
    </section>
  )
}

export function CatalogIndexPage() {
  const events = useLoaderData<typeof loadCatalogIndex>()

  return (
    <div className="pe-catalog-screen">
      <GalleryHero
        description="Descubre el talento, la creatividad y las soluciones tecnológicas de nuestra comunidad estudiantil. Selecciona una convocatoria para explorar sus proyectos."
      />
      <section className="pe-catalog-section" aria-labelledby="pe-events-heading">
        <div className="pe-catalog-section-heading">
          <h2 id="pe-events-heading">Convocatorias disponibles</h2>
          <span>{events.count === 1 ? '1 convocatoria' : `${events.count} convocatorias`}</span>
        </div>
        {events.results.length ? (
          <div className="pe-event-list-wrap"><EventList events={events} /></div>
        ) : (
          <div className="pe-catalog-empty-panel" role="status">
            <span className="pe-catalog-empty-icon"><HomeIcon name="agenda" size={30} /></span>
            <h3>Aún no hay convocatorias publicadas</h3>
            <p>Cuando la organización publique un evento, podrás seleccionarlo aquí y explorar sus proyectos.</p>
            <Link className="pe-catalog-outline-link" to="/">Volver al inicio <HomeIcon name="flecha" size={17} /></Link>
          </div>
        )}
      </section>
    </div>
  )
}

export function CatalogPage() {
  const { event, projects } = useLoaderData<typeof loadCatalog>()
  const [searchParams] = useSearchParams()
  const submit = useSubmit()
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const formRef = useRef<HTMLFormElement>(null)
  const search = searchParams.get('search') || ''
  const eligibility = searchParams.get('is_eligible') || ''

  // Cancelar una búsqueda pendiente si se abandona el catálogo.
  useEffect(() => () => {
    if (debounceRef.current !== null) clearTimeout(debounceRef.current)
  }, [])

  // Mantener el formulario sincronizado al volver desde una ficha o limpiar filtros,
  // sin remontarlo después de cada búsqueda (lo que quitaría el foco al escribir).
  useEffect(() => {
    const form = formRef.current
    if (!form) return
    const input = form.elements.namedItem('search')
    const select = form.elements.namedItem('is_eligible')
    if (input instanceof HTMLInputElement && document.activeElement !== input) input.value = search
    if (select instanceof HTMLSelectElement && document.activeElement !== select) select.value = eligibility
  }, [search, eligibility])

  function submitFilters(form: HTMLFormElement) {
    const next = new FormData(form)
    // Una búsqueda nueva siempre empieza en la primera página.
    next.delete('page')
    if (!String(next.get('search') || '').trim()) next.delete('search')
    if (!String(next.get('is_eligible') || '').trim()) next.delete('is_eligible')
    submit(next, {
      method: 'get',
      action: catalogPath(event.event_id),
      replace: true,
      preventScrollReset: true,
    })
  }

  function scheduleFilters(form: HTMLFormElement, delay: number) {
    if (debounceRef.current !== null) clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(() => {
      debounceRef.current = null
      submitFilters(form)
    }, delay)
  }
  const activeAcademicFilters = academicFilters.flatMap(filter => {
    const value = searchParams.get(filter.name)
    return value ? [{ ...filter, value }] : []
  })
  const pageSize = searchParams.get('page_size')
  const isFiltered = Boolean(search || eligibility || activeAcademicFilters.length)

  function removeFilter(name: string) {
    const next = new URLSearchParams(searchParams)
    next.delete(name)
    next.delete('page')
    return { search: next.toString() }
  }

  return (
    <div className="pe-catalog-screen">
      <GalleryHero
        description="Descubre el talento, la creatividad y las soluciones tecnológicas desarrolladas por estudiantes de Ingeniería Civil Informática."
      />

      <section className="pe-catalog-section" aria-labelledby="pe-filters-heading">
        <div className="pe-catalog-section-heading">
          <h2 id="pe-filters-heading">Descubre nuestros proyectos</h2>
          <span>{projects.count === 1 ? '1 proyecto' : `${projects.count} proyectos`}</span>
        </div>
        <Form
          action={catalogPath(event.event_id)}
          aria-label="Buscar y filtrar proyectos"
          className="pe-catalog-filters"
          ref={formRef}
          method="get"
          role="search"
          onChange={event => {
            const field = event.target
            if (field instanceof HTMLInputElement && field.name === 'search') {
              scheduleFilters(event.currentTarget, 450)
            }
            if (field instanceof HTMLSelectElement && field.name === 'is_eligible') {
              scheduleFilters(event.currentTarget, 0)
            }
          }}
          onSubmit={event => {
            event.preventDefault()
            if (debounceRef.current !== null) clearTimeout(debounceRef.current)
            debounceRef.current = null
            submitFilters(event.currentTarget)
          }}
        >
          <label>
            <span>Buscar proyecto</span>
            <input defaultValue={search} maxLength={100} name="search" placeholder="Nombre o resumen del proyecto" type="search" />
          </label>
          <label>
            <span>Participación en votación</span>
            <select defaultValue={eligibility} name="is_eligible">
              <option value="">Todos los proyectos</option>
              <option value="true">Elegibles para votación</option>
              <option value="false">Sin votación</option>
            </select>
          </label>
          {activeAcademicFilters.map(({ name, value }) => <input key={name} name={name} type="hidden" value={value} />)}
          {pageSize && <input name="page_size" type="hidden" value={pageSize} />}
          <button className="pe-catalog-filter-button" type="submit">Buscar <HomeIcon name="flecha" size={16} /></button>
        </Form>
        {isFiltered && (
          <nav aria-label="Filtros aplicados" className="pe-filter-active">
            {activeAcademicFilters.map(({ name, label }) => <Link key={name} to={removeFilter(name)}>Quitar filtro de {label} ×</Link>)}
            <Link to={catalogPath(event.event_id)}>Limpiar filtros ×</Link>
          </nav>
        )}

        {projects.results.length ? (
          <ul className="pe-catalog-cards" aria-label="Proyectos publicados">
            {projects.results.map(project => (
              <li className="pe-catalog-card" key={project.project_id}>
                <Link
                  className="pe-catalog-card-full-link"
                  state={{ catalogSearch: searchParams.toString() }}
                  to={projectPath(event.event_id, project.project_id)}
                  aria-label={`Ver ficha de ${project.title}`}
                >
                  <ProjectCover project={project} />
                  <div className="pe-catalog-card-body">
                    <span className="pe-catalog-chip">{project.is_eligible ? 'Elegible para votación' : 'Sin votación'}</span>
                    <h3>{project.title}</h3>
                    <p>{project.summary}</p>
                    <span className="pe-catalog-card-action">
                      Ver ficha del proyecto <HomeIcon name="flecha" size={17} />
                    </span>
                  </div>
                </Link>
                {project.is_eligible && <div className="pe-catalog-vote-action">
                  <Link className="state-button" to={confirmVotePath(event.event_id, project.project_id)} aria-label={`Votar por ${project.title}`}>Votar por este proyecto</Link>
                </div>}
              </li>
            ))}
          </ul>
        ) : (
          <div className="pe-catalog-empty-wrap">
            <EmptyState title={isFiltered ? 'No hay proyectos con estos filtros' : 'Aún no hay proyectos publicados'}>
              {isFiltered ? 'Prueba otra búsqueda o limpia los filtros.' : 'Las fichas aparecerán cuando el equipo organizador las publique.'}
            </EmptyState>
            {isFiltered && <Link className="pe-catalog-outline-link" to={catalogPath(event.event_id)}>Ver todos los proyectos</Link>}
          </div>
        )}
        <ContentPagination label="Páginas de proyectos" page={projects} />
      </section>
    </div>
  )
}
