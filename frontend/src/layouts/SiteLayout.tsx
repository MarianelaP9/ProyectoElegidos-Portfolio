import { Link, Outlet, ScrollRestoration, useLocation, useNavigation } from 'react-router-dom'
import { useEffect, useRef } from 'react'
import { LoadingState } from '../components/AsyncState'
import { SessionNotice } from '../components/SessionNotice'
import { HomeIcon } from '../components/home/HomeIcon'
import logoUa from '../assets/logo-academico-neutral.svg'
import { useSession } from '../session/useSession'
import '../pages/HomePage.css'

// Navegación compartida: mismos menús para portada, catálogo, fichas y acceso.
const mainNav = [
  { label: 'Inicio', to: '/', icon: 'inicio' as const },
  { label: 'Proyectos', to: '/catalogo', icon: 'proyectos' as const },
  { label: 'Agenda', to: '/#agenda', icon: 'agenda' as const },
  { label: 'Votación', to: '/#votacion', icon: 'votacion' as const },
  { label: 'Conteo', to: '/conteo', icon: 'conteo' as const },
]

export function SiteLayout() {
  const { pathname, hash } = useLocation()
  const { status, user } = useSession()
  const navegacion = user?.is_auditor
    ? [...mainNav, { label: 'Auditoría', to: '/auditoria', icon: 'auditoria' as const }]
    : mainNav
  const menu = [
    ...(user?.can_manage_guests ? [{ label: 'Invitados', to: '/gestion-invitados', icon: 'auditoria' as const }] : []),
    ...(user?.can_manage_voting ? [{ label: 'Votación Config', to: '/gestion-votacion', icon: 'tuerca' as const }] : []),
  ].reduce((items, item) => items.some(existing => existing.to === item.to) ? items : [...items, item], navegacion)
  const isLoading = useNavigation().state === 'loading'
  const mainRef = useRef<HTMLElement>(null)
  const previousPath = useRef(pathname)
  useEffect(() => {
    if (!isLoading && previousPath.current !== pathname) {
      previousPath.current = pathname
      mainRef.current?.focus()
    }
  }, [pathname, isLoading])
  const isHome = pathname === '/'
  const isProjectArea = pathname === '/catalogo' || pathname.startsWith('/eventos/') || pathname.startsWith('/ficha/')
  const isConteo = pathname === '/conteo'
  const isVoting = /\/(votar|confirmar|voto-registrado|participacion)(\/|$)/.test(pathname)

  function activeNavigation(to: string) {
    if (to === '/') return isHome && !hash
    if (to === '/catalogo') return isProjectArea && !isVoting
    if (to === '/#agenda') return isHome && hash === '#agenda'
    if (to === '/#votacion') return isVoting || (isHome && hash === '#votacion')
    if (to === '/conteo') return isConteo
    if (to === '/auditoria') return pathname === '/auditoria'
    if (to === '/gestion-invitados') return pathname === '/gestion-invitados'
    if (to === '/gestion-votacion') return pathname === '/gestion-votacion'
    return false
  }

  return (
    <div className="site-shell pe-site-shell">
      <a className="pe-skip-link" href="#pe-main">Saltar al contenido</a>
      <aside className="pe-site-sidebar" aria-label="Menú de la muestra académica">
        <Link className="pe-side-brand" to="/" aria-label="Muestra de Proyectos, ir al inicio">
          <span className="pe-side-logo-frame">
            <img className="pe-side-ua-logo" src={logoUa} alt="Muestra académica de proyectos" width="176" height="91" />
          </span>
          <span className="pe-side-title">Muestra de<br />Proyectos</span>
        </Link>
        <p className="pe-sidebar-caption">Ingeniería Civil Informática<br />Exhibición académica</p>
        <div className="pe-sidebar-separator" />
        <nav className="pe-side-nav" aria-label="Navegación de la plataforma">
          {menu.map(item => (
            <Link
              key={item.to}
              to={item.to}
              className={activeNavigation(item.to) ? 'pe-is-active' : undefined}
              aria-current={activeNavigation(item.to) ? 'page' : undefined}
            >
              <HomeIcon name={item.icon} size={20} /><span>{item.label}</span>
            </Link>
          ))}
        </nav>
        <div className="pe-sidebar-separator" />
        <p className="pe-sidebar-group-title">Accesos rápidos</p>
        <nav className="pe-quick-nav" aria-label="Accesos rápidos">
          <Link to="/inscripcion"><HomeIcon name="acceso" size={18} />Inscripción estudiante<HomeIcon name="flecha" size={16} /></Link>
          <Link to="/#como-participar"><HomeIcon name="info" size={18} />¿Cómo participar?<HomeIcon name="flecha" size={16} /></Link>
          <Link to="/catalogo"><HomeIcon name="proyectos" size={18} />Explorar proyectos<HomeIcon name="flecha" size={16} /></Link>
        </nav>
        <p className="pe-sidebar-legal">Plataforma académica de proyectos</p>
      </aside>

      <div className="pe-shell-workspace">
        <header className="pe-topbar">
          <div className="pe-top-identity">
            <span className="pe-top-project">
              <strong>Muestra de Proyectos</strong>
              <small>Ingeniería Civil Informática · Plataforma académica</small>
            </span>
          </div>
          <nav className="pe-top-nav" aria-label="Navegación principal">
            {menu.map(item => (
              <Link
                key={item.to}
                to={item.to}
                className={activeNavigation(item.to) ? 'pe-top-current' : undefined}
                aria-current={activeNavigation(item.to) ? 'page' : undefined}
              >
                <HomeIcon name={item.icon} size={18} />{item.label}
              </Link>
            ))}
          </nav>
          <Link className="pe-account-link" to="/acceso" aria-label={status === 'authenticated' ? 'Ir a mi cuenta' : 'Acceder al área de usuarios'}>
            <HomeIcon name="acceso" size={20} /><span>{status === 'authenticated' ? 'Mi cuenta' : 'Acceder'}</span>
          </Link>
        </header>
        <SessionNotice />
        {isLoading && <div className="navigation-status"><LoadingState label="Cargando contenido" /></div>}
        <main id="pe-main" ref={mainRef} tabIndex={-1} className="pe-dashboard-main" aria-busy={isLoading}>
          <Outlet />
        </main>
        <footer className="pe-dashboard-footer">
          <div><strong>Muestra de Proyectos</strong><small>Ingeniería Civil Informática · Exhibición y votación académica</small></div>
          <div>
            <a href="/#como-participar" target="_blank" rel="noopener noreferrer">
              Información de la muestra académica <HomeIcon name="externo" size={14} />
              <span className="pe-visually-hidden"> (abre en otra pestaña)</span>
            </a>
            <small>Proyecto académico; no implica aval oficial institucional.</small>
          </div>
        </footer>
      </div>
      <ScrollRestoration />
    </div>
  )
}
