import { isRouteErrorResponse, Link, useRevalidator, useRouteError } from 'react-router-dom'
import { ApiError } from '../api/client'
import { EmptyState, ErrorState, LoadingState } from './AsyncState'

export function ContentRouteError() {
  const error = useRouteError()
  const { revalidate, state } = useRevalidator()
  const status = error instanceof ApiError || isRouteErrorResponse(error) ? error.status : null

  return (
    <section className="content-page public-content" aria-labelledby="content-error-title">
      <Link className="back-link" to="/catalogo">← Ir al catálogo</Link>
      <h1 id="content-error-title">Contenido de la muestra</h1>
      {state === 'loading' ? (
        <LoadingState label="Volviendo a consultar el contenido" />
      ) : status === 404 ? (
        <EmptyState title="Contenido no disponible">
          Este contenido ya no está publicado o la página solicitada no existe.
        </EmptyState>
      ) : (
        <ErrorState
          message={error instanceof ApiError ? error.message : 'El contenido no se pudo cargar.'}
          onRetry={() => void revalidate()}
        />
      )}
    </section>
  )
}
