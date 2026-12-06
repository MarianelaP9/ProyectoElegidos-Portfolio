import type {
  ApiErrorResponse,
  Ballot,
  BallotCategoryKey,
  AcademicProfile,
  Career,
  ContentPage,
  Course,
  CsrfResponse,
  Eligibility,
  AuditoriaPanel,
  EventResults,
  LoginRequest,
  RegistrationOptions,
  RegistrationRequest,
  Participation,
  ProjectDetail,
  ProjectSummary,
  PublicEvent,
  VotingControlResponse,
  SessionResponse,
  VoteReceipt,
} from './contracts'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '/api').replace(/\/$/, '')

export function contentImageUrl(path: string): string {
  return new URL(path, new URL(API_BASE_URL, window.location.origin)).href
}

export const SESSION_EXPIRED_EVENT = 'pe-session-expired'

export class ApiError extends Error {
  public readonly status: number
  public readonly code: string
  public readonly details: Record<string, string[]>
  /** Segundos de espera indicados por el servidor en Retry-After, si los hay. */
  public readonly retryAfter: number | null

  constructor(
    message: string,
    status: number,
    code: string,
    details?: unknown,
    retryAfter?: number | null,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.retryAfter = retryAfter ?? null
    this.details = {}
    if (details && typeof details === 'object') {
      for (const [field, messages] of Object.entries(details)) {
        if (Array.isArray(messages) && messages.every(message => typeof message === 'string')) {
          this.details[field] = messages
        }
      }
    }
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  csrfToken?: string,
): Promise<T> {
  const headers = new Headers(options.headers)
  headers.set('Accept', 'application/json')

  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json')
  }
  if (csrfToken) {
    headers.set('X-CSRFToken', csrfToken)
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      credentials: 'include',
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(
      'No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.',
      0,
      'NETWORK_ERROR',
    )
  }

  let body: unknown
  try {
    body = await response.json()
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(
      'El servidor devolvió una respuesta no válida.',
      response.status,
      'INVALID_RESPONSE',
    )
  }

  if (!response.ok) {
    const apiError = body as ApiErrorResponse | null
    if (response.status === 401 && apiError?.error?.code === 'AUTH_REQUIRED') {
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
    }
    throw new ApiError(
      apiError?.error?.message ?? 'Ocurrió un error al procesar la solicitud.',
      response.status,
      apiError?.error?.code ?? 'HTTP_ERROR',
      apiError?.error?.details,
      Number.parseInt(response.headers.get('Retry-After') ?? '', 10) || null,
    )
  }

  return body as T
}

async function getCsrfToken(): Promise<string> {
  const response = await request<CsrfResponse>('/auth/csrf/')
  return response.csrf_token
}

function getContent<T>(path: string, signal: AbortSignal, query?: URLSearchParams): Promise<T> {
  const suffix = query?.toString()
  return request<T>(suffix ? `${path}?${suffix}` : path, { signal })
}

function eventEndpoint(eventId: string): string {
  return `/events/${encodeURIComponent(eventId)}/`
}

export const apiClient = {
  listEvents(query: URLSearchParams, signal: AbortSignal) {
    return getContent<ContentPage<PublicEvent>>('/events/', signal, query)
  },
  getEvent(eventId: string, signal: AbortSignal) {
    return getContent<PublicEvent>(eventEndpoint(eventId), signal)
  },
  listProjects(eventId: string, query: URLSearchParams, signal: AbortSignal) {
    return getContent<ContentPage<ProjectSummary>>(`${eventEndpoint(eventId)}projects/`, signal, query)
  },
  getProject(eventId: string, projectId: string, signal: AbortSignal) {
    return getContent<ProjectDetail>(`${eventEndpoint(eventId)}projects/${encodeURIComponent(projectId)}/`, signal)
  },
  getSession(): Promise<SessionResponse> {
    return request<SessionResponse>('/auth/session/')
  },

  getRegistrationOptions(signal: AbortSignal) {
    return getContent<RegistrationOptions>('/auth/registration-options/', signal)
  },

  async register(data: RegistrationRequest) {
    const csrfToken = await getCsrfToken()
    return request<{ registration_status: 'pending_email_confirmation' }>(
      '/auth/register/',
      { method: 'POST', body: JSON.stringify(data) },
      csrfToken,
    )
  },

  async resendRegistration(email: string) {
    const csrfToken = await getCsrfToken()
    return request<{ registration_status: 'pending_email_confirmation' }>('/auth/resend-registration/', {
      method: 'POST', body: JSON.stringify({ email }),
    }, csrfToken)
  },

  listCareers(signal: AbortSignal) {
    return getContent<ContentPage<Career>>(
      '/careers/',
      signal,
      new URLSearchParams({ page_size: '100' }),
    )
  },

  listCourses(careerId: string, academicTermId: string, signal: AbortSignal) {
    const query = new URLSearchParams({
      career_id: careerId,
      academic_term_id: academicTermId,
      page_size: '100',
    })
    return getContent<ContentPage<Course>>('/courses/', signal, query)
  },

  getAcademicProfile(academicTermId: string, signal: AbortSignal) {
    return getContent<AcademicProfile>(
      `/me/academic-profiles/${encodeURIComponent(academicTermId)}/`,
      signal,
    )
  },

  async confirmAcademicProfile(
    academicTermId: string,
    careerId: string,
    courseId: string,
  ): Promise<AcademicProfile> {
    const csrfToken = await getCsrfToken()
    return request<AcademicProfile>(
      `/me/academic-profiles/${encodeURIComponent(academicTermId)}/`,
      {
        method: 'PUT',
        body: JSON.stringify({ career_id: careerId, course_id: courseId }),
      },
      csrfToken,
    )
  },

  async confirmRegistration(token: string) {
    const csrfToken = await getCsrfToken()
    return request<{ activated: boolean }>('/auth/confirm-registration/', {
      method: 'POST', body: JSON.stringify({ token }),
    }, csrfToken)
  },

  async login(credentials: LoginRequest): Promise<SessionResponse> {
    const csrfToken = await getCsrfToken()
    return request<SessionResponse>(
      '/auth/login/',
      {
        method: 'POST',
        body: JSON.stringify(credentials),
      },
      csrfToken,
    )
  },

  async logout(): Promise<SessionResponse> {
    const csrfToken = await getCsrfToken()
    return request<SessionResponse>(
      '/auth/logout/',
      {
        method: 'POST',
        body: JSON.stringify({}),
      },
      csrfToken,
    )
  },

  getBallot(eventId: string, signal?: AbortSignal) {
    return request<Ballot>(`${eventEndpoint(eventId)}ballot/`, { signal, cache: 'no-store' })
  },

  async castBallot(eventId: string, selection: Partial<Record<BallotCategoryKey, string>>, key: string) {
    const csrfToken = await getCsrfToken()
    return request<Ballot>(`${eventEndpoint(eventId)}ballot/votes/`, {
      method: 'POST', cache: 'no-store',
      headers: { 'Idempotency-Key': key },
      body: JSON.stringify(selection),
    }, csrfToken)
  },

  getEligibility(eventId: string, signal?: AbortSignal) {
    return request<Eligibility>(`${eventEndpoint(eventId)}eligibility/`, {
      signal,
      cache: 'no-store',
    })
  },

  getParticipation(eventId: string, signal?: AbortSignal) {
    return request<Participation>(`${eventEndpoint(eventId)}participation/`, {
      signal,
      cache: 'no-store',
    })
  },

  async castVote(eventId: string, projectId: string, idempotencyKey: string): Promise<VoteReceipt> {
    const csrfToken = await getCsrfToken()
    return request<VoteReceipt>(
      `${eventEndpoint(eventId)}votes/`,
      {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Idempotency-Key': idempotencyKey },
        body: JSON.stringify({ project_id: projectId }),
      },
      csrfToken,
    )
  },

  getVotingControl(signal?: AbortSignal) {
    return request<VotingControlResponse>('/gestion-votacion/', { signal, cache: 'no-store' })
  },

  async setVotingControl(eventId: string, action: 'open' | 'close') {
    const csrfToken = await getCsrfToken()
    return request<{ event_id: string; control: 'open' | 'closed'; voting_status: 'open' | 'closed' }>(
      `/gestion-votacion/${encodeURIComponent(eventId)}/`,
      { method: 'POST', body: JSON.stringify({ action }) },
      csrfToken,
    )
  },
}

export function obtenerResultadosPublicos(eventId: string, signal?: AbortSignal) {
  return request<EventResults>(`${eventEndpoint(eventId)}results/`, { signal, cache: 'no-store' })
}

export function obtenerAuditoria(signal?: AbortSignal) {
  return request<AuditoriaPanel>('/auditoria/', { signal, cache: 'no-store' })
}

const DESCARGAS_AUDITORIA = {
  estudiantes: { ruta: '/auditoria/estudiantes/', nombre: 'estudiantes-inscritos.xlsx' },
  invitados: { ruta: '/auditoria/invitados/', nombre: 'invitados-inscritos.xlsx' },
  consultoria: { ruta: '/auditoria/votos/consultoria/', nombre: 'auditoria-consultoria.xlsx' },
  especialidad: { ruta: '/auditoria/votos/especialidad/', nombre: 'auditoria-especialidad-03.xlsx' },
  iot: { ruta: '/auditoria/votos/iot/', nombre: 'auditoria-feria-iot.xlsx' },
} as const

export type DescargaAuditoria = keyof typeof DESCARGAS_AUDITORIA

export async function descargarAuditoria(clave: DescargaAuditoria) {
  const archivo = DESCARGAS_AUDITORIA[clave]
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${archivo.ruta}`, {
      credentials: 'include',
      cache: 'no-store',
      headers: { Accept: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' },
    })
  } catch {
    throw new ApiError('No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.', 0, 'NETWORK_ERROR')
  }
  if (!response.ok) {
    let code = 'HTTP_ERROR'
    let message = 'No se pudo descargar el archivo.'
    try {
      const body = await response.json() as ApiErrorResponse
      code = body?.error?.code ?? code
      message = body?.error?.message ?? message
    } catch {
      message = 'No se pudo descargar el archivo.'
    }
    if (response.status === 401 && code === 'AUTH_REQUIRED') {
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
    }
    throw new ApiError(message, response.status, code)
  }
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const enlace = document.createElement('a')
  enlace.href = url
  enlace.download = archivo.nombre
  document.body.appendChild(enlace)
  enlace.click()
  enlace.remove()
  URL.revokeObjectURL(url)
}
