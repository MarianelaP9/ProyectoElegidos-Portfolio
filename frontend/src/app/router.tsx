import { createBrowserRouter } from 'react-router-dom'
import { LoadingState } from '../components/AsyncState'
import { ContentRouteError } from '../components/ContentRouteError'
import { SiteLayout } from '../layouts/SiteLayout'
import { AccessPage } from '../pages/AccessPage'
import { AuditoriaPage } from '../pages/AuditoriaPage'
import { GestionInvitadosPage } from '../pages/GestionInvitadosPage'
import { GestionVotacionPage } from '../pages/GestionVotacionPage'
import { RegistrationPage } from '../pages/RegistrationPage'
import { ConfirmRegistrationPage } from '../pages/ConfirmRegistrationPage'
import { CatalogIndexPage, CatalogPage } from '../pages/CatalogPage'
import { EventPage } from '../pages/EventPage'
import { ConteoPage } from '../pages/ConteoPage'
import { HomePage } from '../pages/HomePage'
import { RutaConfirmar, RutaParticipacion, RutaRecibo, RutaVotar } from './vote-routes'
import { loadHomeEvents } from './home-loaders'
import { NotFoundPage } from '../pages/NotFoundPage'
import { LegacyProjectPage, ProjectPage } from '../pages/ProjectPage'
import { loadCatalog, loadCatalogIndex, loadEvent, loadLegacyProject, loadProject } from './content-loaders'
import ResultadosPage from '../pages/ResultadosPage'

const contentRoute = {
  errorElement: <ContentRouteError />,
  hydrateFallbackElement: <LoadingState label="Cargando la muestra" />,
}

export const router = createBrowserRouter([
  {
    path: '/',
    element: <SiteLayout />,
    children: [
      { ...contentRoute, index: true, element: <HomePage />, loader: loadHomeEvents },
      { ...contentRoute, path: 'catalogo', element: <CatalogIndexPage />, loader: loadCatalogIndex },
      { ...contentRoute, path: 'eventos/:eventId', element: <EventPage />, loader: loadEvent },
      { ...contentRoute, path: 'eventos/:eventId/proyectos', element: <CatalogPage />, loader: loadCatalog },
      { ...contentRoute, path: 'eventos/:eventId/proyectos/:id', element: <ProjectPage />, loader: loadProject },
      { path: 'eventos/:eventId/votar', element: <RutaVotar /> },
      { path: 'eventos/:eventId/confirmar/:projectId', element: <RutaConfirmar /> },
      { path: 'eventos/:eventId/voto-registrado', element: <RutaRecibo /> },
      { path: 'eventos/:eventId/participacion', element: <RutaParticipacion /> },
      { ...contentRoute, path: 'ficha/:id', element: <LegacyProjectPage />, loader: loadLegacyProject },
      { path: 'conteo', element: <ConteoPage /> },
      { path: 'acceso', element: <AccessPage /> },
      { path: 'auditoria', element: <AuditoriaPage /> },
      { path: 'gestion-invitados', element: <GestionInvitadosPage /> },
      { path: 'gestion-votacion', element: <GestionVotacionPage /> },
      { path: 'inscripcion', element: <RegistrationPage /> },
      { path: 'confirmar-inscripcion', element: <ConfirmRegistrationPage /> },
      { path: '*', element: <NotFoundPage /> },
      { ...contentRoute, path: 'eventos/:eventId/resultados', element: <ResultadosPage /> },
    ],
  },
])
