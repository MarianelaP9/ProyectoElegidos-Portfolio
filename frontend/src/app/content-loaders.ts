import { redirect, type LoaderFunctionArgs } from 'react-router-dom'
import { apiClient } from '../api/client'
import { catalogPath, projectPath } from './content-paths'

const pageParams = ['page', 'page_size']
const catalogFilters = ['search', 'career_id', 'course_id', 'is_eligible']

function queryParams(request: Request, keys: string[]): URLSearchParams {
  const query = new URLSearchParams()
  new URL(request.url).searchParams.forEach((value, key) => {
    const trimmed = value.trim()
    if (keys.includes(key) && trimmed) query.append(key, trimmed)
  })
  return query
}

function routeId(value: string | undefined): string {
  if (!value) throw new Response(null, { status: 404 })
  return value
}

export function loadEvents({ request }: LoaderFunctionArgs) {
  return apiClient.listEvents(queryParams(request, pageParams), request.signal)
}

export async function loadCatalogIndex(args: LoaderFunctionArgs) {
  const events = await loadEvents(args)
  if (events.count === 1 && events.results[0]) {
    const query = queryParams(args.request, catalogFilters).toString()
    return redirect(`${catalogPath(events.results[0].event_id)}${query ? `?${query}` : ''}`)
  }
  return events
}

export async function loadEvent({ params, request }: LoaderFunctionArgs) {
  const eventId = routeId(params.eventId)
  const event = await apiClient.getEvent(eventId, request.signal)
  return { event }
}

export async function loadCatalog({ params, request }: LoaderFunctionArgs) {
  const eventId = routeId(params.eventId)
  const [event, projects] = await Promise.all([
    apiClient.getEvent(eventId, request.signal),
    apiClient.listProjects(eventId, queryParams(request, [...pageParams, ...catalogFilters]), request.signal),
  ])
  return { event, projects }
}

export async function loadProject({ params, request }: LoaderFunctionArgs) {
  const eventId = routeId(params.eventId)
  const [event, project] = await Promise.all([
    apiClient.getEvent(eventId, request.signal),
    apiClient.getProject(eventId, routeId(params.id), request.signal),
  ])
  return { event, project }
}

export function loadLegacyProject({ params, request }: LoaderFunctionArgs) {
  const eventId = new URL(request.url).searchParams.get('evento')
  return eventId ? redirect(projectPath(eventId, routeId(params.id))) : null
}
