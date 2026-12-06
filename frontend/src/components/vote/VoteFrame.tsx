import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useSession } from '../../session/useSession'

interface VoteFrameProps {
  title: string
  eyebrow?: string
  backTo?: string
  backLabel?: string
  children: ReactNode
}

export function VoteFrame({
  title,
  eyebrow = 'Votación',
  backTo,
  backLabel,
  children,
}: VoteFrameProps) {
  const { user } = useSession()
  return (
    <section className="content-page vote-page" aria-labelledby="vote-title">
      {backTo && backLabel && (
        <Link className="back-link" to={backTo}>{backLabel}</Link>
      )}
      <p className="eyebrow">{eyebrow}</p>
      <h1 id="vote-title">{title}</h1>
      {user && <p className="vote-user">Votante: <strong>{user.display_name}</strong></p>}
      {children}
    </section>
  )
}
