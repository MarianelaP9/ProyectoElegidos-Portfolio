import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { ApiError, apiClient, SESSION_EXPIRED_EVENT } from '../api/client'
import type { LoginRequest, SessionUser } from '../api/contracts'
import { SessionContext } from './session-context'
import type { SessionStatus } from './session-context'

interface SessionProviderProps {
  children: ReactNode
}

export function SessionProvider({ children }: SessionProviderProps) {
  const [status, setStatus] = useState<SessionStatus>('loading')
  const [user, setUser] = useState<SessionUser | null>(null)
  const [expiresAt, setExpiresAt] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const applySession = useCallback((session: Awaited<ReturnType<typeof apiClient.getSession>>) => {
    if (session.session_status === 'authenticated') {
      setStatus('authenticated')
      setUser(session.user)
      setExpiresAt(session.expires_at)
    } else {
      setStatus('anonymous')
      setUser(null)
      setExpiresAt(null)
    }
    setError(null)
  }, [])

  const setFailure = useCallback((cause: unknown) => {
    setStatus('error')
    setUser(null)
    setExpiresAt(null)
    setError(
      cause instanceof ApiError
        ? cause.message
        : 'No se pudo verificar el estado de la sesión.',
    )
  }, [])

  const refreshSession = useCallback(async () => {
    try {
      applySession(await apiClient.getSession())
    } catch (cause) {
      setFailure(cause)
    }
  }, [applySession, setFailure])

  const login = useCallback(async (credentials: LoginRequest) => {
    setError(null)
    try {
      const session = await apiClient.login(credentials)
      if (session.session_status !== 'authenticated') {
        throw new Error('El servidor no inició la sesión.')
      }
      applySession(session)
      return session.user
    } catch (cause) {
      setFailure(cause)
      throw cause
    }
  }, [applySession, setFailure])

  const logout = useCallback(async () => {
    setError(null)
    try {
      applySession(await apiClient.logout())
    } catch (cause) {
      setFailure(cause)
      throw cause
    }
  }, [applySession, setFailure])

  const clearError = useCallback(() => setError(null), [])

  useEffect(() => {
    const expire = () => applySession({ session_status: 'anonymous', user: null, expires_at: null })
    window.addEventListener(SESSION_EXPIRED_EVENT, expire)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, expire)
  }, [applySession])

  useEffect(() => {
    let active = true
    void apiClient.getSession()
      .then((session) => {
        if (active) {
          applySession(session)
        }
      })
      .catch((cause: unknown) => {
        if (active) {
          setFailure(cause)
        }
      })

    return () => {
      active = false
    }
  }, [applySession, setFailure])

  useEffect(() => {
    if (status !== 'authenticated' || expiresAt === null) {
      return
    }

    const delay = Math.max(0, Date.parse(expiresAt) - Date.now())
    const timeoutId = window.setTimeout(() => {
      void apiClient.getSession()
        .then(applySession)
        .catch(setFailure)
    }, delay)
    return () => window.clearTimeout(timeoutId)
  }, [applySession, expiresAt, setFailure, status])

  const value = useMemo(
    () => ({
      status,
      user,
      expiresAt,
      error,
      refreshSession,
      login,
      logout,
      clearError,
    }),
    [status, user, expiresAt, error, refreshSession, login, logout, clearError],
  )

  return (
    <SessionContext.Provider value={value}>
      {children}
    </SessionContext.Provider>
  )
}
