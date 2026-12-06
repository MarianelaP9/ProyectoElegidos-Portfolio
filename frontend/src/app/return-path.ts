interface ReturnLocation {
  pathname?: string
  search?: string
  hash?: string
}

function piezaSegura(value: unknown, marca: '?' | '#'): string {
  if (typeof value !== 'string' || !value.startsWith(marca) || value.includes('\\') || value.includes('//')) {
    return ''
  }
  return value
}

/** Ruta interna guardada al pedir acceso. Rechaza direcciones externas. */
export function destinoInterno(state: unknown): string | null {
  if (!state || typeof state !== 'object' || !('from' in state)) return null
  const from = (state as { from?: ReturnLocation }).from
  const pathname = from?.pathname
  if (!pathname || !pathname.startsWith('/') || pathname.startsWith('//') || pathname.includes('\\')) {
    return null
  }
  return `${pathname}${piezaSegura(from.search, '?')}${piezaSegura(from.hash, '#')}`
}
