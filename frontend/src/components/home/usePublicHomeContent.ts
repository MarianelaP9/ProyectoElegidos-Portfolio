import { useEffect, useState } from 'react'
import { apiClient } from '../../api/client'
import type { ProjectSummary } from '../../api/contracts'

type LoadStatus = 'loading' | 'ready' | 'error'

type HomeFeed = {
  key: string
  projectsStatus: LoadStatus
  projects: ProjectSummary[]
}

function loadingFeed(key: string): HomeFeed {
  return { key, projectsStatus: 'loading', projects: [] }
}

/** Consulta la API compartida de KAN-14 sin duplicar el cliente HTTP ni alterar los loaders. */
export function usePublicHomeContent(eventId: string | null) {
  const [revision, setRevision] = useState(0)
  const [savedFeed, setSavedFeed] = useState<HomeFeed | null>(null)
  const key = `${eventId ?? ''}:${revision}`
  const feed = savedFeed?.key === key ? savedFeed : loadingFeed(key)

  useEffect(() => {
    if (!eventId) return
    const controller = new AbortController()
    const query = new URLSearchParams({ page_size: '3' })

    void apiClient.listProjects(eventId, query, controller.signal).then(
      page => {
        if (!controller.signal.aborted) setSavedFeed(previous => ({
          ...(previous?.key === key ? previous : loadingFeed(key)),
          projectsStatus: 'ready', projects: page.results,
        }))
      },
      () => {
        if (!controller.signal.aborted) setSavedFeed(previous => ({
          ...(previous?.key === key ? previous : loadingFeed(key)),
          projectsStatus: 'error',
        }))
      },
    )
    return () => controller.abort()
  }, [eventId, key])

  return { ...feed, retry: () => setRevision(value => value + 1) }
}
