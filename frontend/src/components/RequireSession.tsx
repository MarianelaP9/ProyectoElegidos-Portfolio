import { Navigate, useLocation } from 'react-router-dom'
import { LoadingState } from './AsyncState'
import { useSession } from '../session/useSession'
import type { ReactNode } from 'react'

interface RequireSessionProps {
  children: ReactNode
}

export function RequireSession({ children }: RequireSessionProps) {
  const { status } = useSession()
  const location = useLocation()

  if (status === 'loading') {
    return <LoadingState label="Verificando acceso" />
  }

  if (status === 'error') {
    return (
      <p className="state-panel state-panel-error" role="alert">
        No se pudo verificar tu sesión. Recarga la página o inténtalo nuevamente.
      </p>
    )
  }

  if (status !== 'authenticated') {
    return <Navigate to="/acceso" replace state={{ from: location }} />
  }

  return children
}
