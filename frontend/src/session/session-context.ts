import { createContext } from 'react'
import type { LoginRequest, SessionUser } from '../api/contracts'

export type SessionStatus =
  | 'loading'
  | 'anonymous'
  | 'authenticated'
  | 'error'

export interface SessionContextValue {
  status: SessionStatus
  user: SessionUser | null
  expiresAt: string | null
  error: string | null
  refreshSession: () => Promise<void>
  login: (credentials: LoginRequest) => Promise<SessionUser>
  logout: () => Promise<void>
  clearError: () => void
}

export const SessionContext = createContext<SessionContextValue | null>(null)
