import type { ReactNode } from 'react'

interface LoadingStateProps {
  label?: string
}

export function LoadingState({ label = 'Cargando contenido' }: LoadingStateProps) {
  return (
    <div className="state-message" aria-live="polite" role="status">
      <span className="state-spinner" aria-hidden="true" />
      <span>{label}</span>
    </div>
  )
}

interface EmptyStateProps {
  title: string
  children?: ReactNode
}

export function EmptyState({ title, children }: EmptyStateProps) {
  return (
    <section className="state-panel" aria-live="polite" role="status">
      <h2>{title}</h2>
      {children && <p>{children}</p>}
    </section>
  )
}

interface ErrorStateProps {
  message: string
  onRetry?: () => void
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <section className="state-panel state-panel-error" role="alert">
      <h2>No pudimos completar la solicitud</h2>
      <p>{message}</p>
      {onRetry && (
        <button className="state-button" onClick={onRetry} type="button">
          Intentar de nuevo
        </button>
      )}
    </section>
  )
}
