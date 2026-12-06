import type { LoaderFunctionArgs } from 'react-router-dom'
import { loadEvents } from './content-loaders'

/** La portada es pública y sigue visible cuando la API no responde.
 * Los demás loaders conservan su manejo de errores. */
export async function loadHomeEvents(args: LoaderFunctionArgs) {
  try {
    return { events: await loadEvents(args), error: null as string | null }
  } catch (cause) {
    if (args.request.signal.aborted) throw cause
    return { events: null, error: 'No pudimos consultar los contenidos del evento. La portada permanece disponible.' }
  }
}
