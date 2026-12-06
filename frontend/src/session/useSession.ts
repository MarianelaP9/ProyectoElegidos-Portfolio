import { useContext } from 'react'
import { SessionContext } from './session-context'

export function useSession() {
  const context = useContext(SessionContext)
  if (context === null) {
    throw new Error('useSession debe utilizarse dentro de SessionProvider.')
  }
  return context
}
