import { useSession } from '../session/useSession'

export function SessionNotice() {
  const { status, error, refreshSession } = useSession()

  if (status === 'error') {
    return (
      <div className="session-notice session-notice-error" role="alert">
        <span>{error}</span>
        <button onClick={() => void refreshSession()} type="button">
          Reintentar
        </button>
      </div>
    )
  }

  return null
}
