import { Link } from 'react-router-dom'
import type { ProjectDetail, PublicEvent } from '../api/contracts'
import { confirmVotePath } from '../app/content-paths'
import { useSession } from '../session/useSession'

export function ProjectVotePanel({ event, project }: { event: PublicEvent; project: ProjectDetail }) {
  const { status } = useSession()
  const destination = confirmVotePath(event.event_id, project.project_id)
  return (
    <section className="pe-project-panel pe-project-vote" aria-labelledby="project-vote">
      <h2 id="project-vote">Votación</h2>
      <div className="pe-project-aside-body">
        {!project.is_eligible ? <p>Este proyecto no recibe votos.</p> : (
          <>
            <p>Revisa tus elecciones antes de votar. Si ya participaste, podrás consultar tu resumen.</p>
            {event.voting_status !== 'open' && <p>La votación no está abierta. Puedes revisar tu participación y las convocatorias.</p>}
            <div className="vote-actions">
              <Link className="state-button" to={status === 'authenticated' ? destination : '/acceso'}
                state={status === 'authenticated' ? undefined : { from: { pathname: destination } }}>
                {status === 'authenticated' ? 'Votar por este proyecto' : 'Ingresar para votar'}
              </Link>
            </div>
          </>
        )}
      </div>
    </section>
  )
}
