const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const memoria = new Map<string, string>()

function claveGuardada(storageKey: string): string | null {
  const enMemoria = memoria.get(storageKey)
  if (enMemoria && UUID.test(enMemoria)) return enMemoria
  try {
    const previa = sessionStorage.getItem(storageKey)
    if (previa && UUID.test(previa)) {
      memoria.set(storageKey, previa)
      return previa
    }
  } catch {
    // El navegador puede bloquear sessionStorage. La memoria de la pestaña alcanza para reintentar.
  }
  return null
}

/** Misma clave para la misma cuenta, convocatoria y proyecto, también al reingresar. */
export function claveDeIntencion(userId: string, eventId: string, projectId: string): string {
  const storageKey = `pe-voto:${userId}:${eventId}:${projectId}`
  const previa = claveGuardada(storageKey)
  if (previa) return previa
  const nueva = crypto.randomUUID()
  memoria.set(storageKey, nueva)
  try {
    sessionStorage.setItem(storageKey, nueva)
  } catch {
    // Si no se puede persistir, el reintento de esta pestaña sigue usando la memoria.
  }
  return nueva
}
