import { ApiError } from '../api/client'

const TEXTOS: Record<string, string> = {
  NOT_ENABLED: 'Tu cuenta no está habilitada para votar. Los estudiantes se habilitan al confirmar su correo y los invitados al ingresar con las credenciales recibidas. Si ya completaste ese paso, contacta a la organización.',
  PROFILE_REQUIRED: 'Confirma tu carrera y ramo para este período.',
  EVENT_CLOSED: 'La votación no está abierta.',
  ALREADY_VOTED: 'Ya existe una participación registrada para este evento.',
  PROJECT_NOT_ELIGIBLE: 'El proyecto no es elegible para recibir votos.',
  NOT_FOUND: 'No encontramos esta convocatoria o este proyecto.',
  IDEMPOTENCY_CONFLICT: 'La clave ya fue utilizada con otro proyecto.',
  AUTH_REQUIRED: 'Se requiere una sesión válida.',
  CSRF_FAILED: 'No se pudo confirmar la solicitud. Vuelve a intentarlo.',
}

export function textoDeCodigo(code: string): string {
  return TEXTOS[code] ?? 'No se puede votar con el estado actual de tu cuenta.'
}

export function textosDeRazones(codes: string[]): string[] {
  return [...new Set(codes.map(textoDeCodigo))]
}

export function mensajeDeError(cause: unknown): string {
  if (cause instanceof ApiError) return cause.message || textoDeCodigo(cause.code)
  if (cause instanceof Error && cause.message) return cause.message
  return 'No se pudo completar la votación.'
}

/** Un corte de red o un fallo del servidor no demuestra que el voto no exista. */
export function respuestaIncierta(cause: unknown): boolean {
  if (!(cause instanceof ApiError)) return true
  return (
    cause.status === 0
    || cause.status >= 500
    || cause.code === 'NETWORK_ERROR'
    || cause.code === 'INVALID_RESPONSE'
    || cause.code === 'SERVICE_UNAVAILABLE'
    || cause.code === 'INTERNAL_ERROR'
  )
}
