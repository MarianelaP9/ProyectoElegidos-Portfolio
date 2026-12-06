import { Link, useSearchParams } from 'react-router-dom'
import type { ContentPage } from '../api/contracts'

interface PaginationProps {
  page: Pick<ContentPage<unknown>, 'previous' | 'next'>
  label: string
}

export function ContentPagination({ page, label }: PaginationProps) {
  const [searchParams] = useSearchParams()
  if (!page.previous && !page.next) return null

  function searchFor(href: string) {
    const query = new URLSearchParams(searchParams)
    const targetPage = new URL(href, window.location.origin).searchParams.get('page')
    if (targetPage) query.set('page', targetPage)
    return `?${query.toString()}`
  }

  return (
    <nav aria-label={label} className="content-pagination">
      {page.previous && <Link to={{ search: searchFor(page.previous) }}>← Anterior</Link>}
      <span>Página {searchParams.get('page') || 1}</span>
      {page.next && <Link to={{ search: searchFor(page.next) }}>Siguiente →</Link>}
    </nav>
  )
}
