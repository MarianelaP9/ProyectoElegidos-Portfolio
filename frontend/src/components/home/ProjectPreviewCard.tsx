import { useState } from 'react'
import { Link } from 'react-router-dom'
import { contentImageUrl } from '../../api/client'
import type { ProjectSummary } from '../../api/contracts'
import { projectPath } from '../../app/content-paths'
import { HomeIcon } from './HomeIcon'

export function ProjectPreviewCard({ project, eventId }: { project: ProjectSummary; eventId: string }) {
  const [failed, setFailed] = useState(false)
  const target = projectPath(eventId, project.project_id)
  return (
    <article className="pe-project-card">
      {project.cover_image_url && !failed
        ? <img className="pe-card-image" loading="lazy" alt="" src={contentImageUrl(project.cover_image_url)} onError={() => setFailed(true)} />
        : <div className="pe-project-cover-fallback" aria-hidden="true"><div className="pe-device"><HomeIcon name="codigo" size={51} /></div><span>Proyecto de estudiantes</span></div>}
      <div className="pe-project-body">
        <h3><Link to={target}>{project.title}</Link></h3>
        <p>{project.summary || 'Conoce más sobre este proyecto en su ficha pública.'}</p>
        <div className="pe-project-bottom"><span className="pe-topic">{project.is_eligible ? 'Elegible para votación' : 'Proyecto publicado'}</span><span className="pe-card-arrow" aria-hidden="true"><HomeIcon name="flecha" size={20} /></span></div>
      </div>
    </article>
  )
}
