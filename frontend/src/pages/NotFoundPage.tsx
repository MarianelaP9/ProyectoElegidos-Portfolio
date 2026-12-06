import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return (
    <section className="state-page" aria-labelledby="not-found-title">
      <p className="eyebrow">Error 404</p>
      <h1 id="not-found-title">No encontramos esta página</h1>
      <p>La dirección puede haber cambiado o no estar disponible.</p>
      <Link className="button" to="/">Volver a la portada</Link>
    </section>
  )
}
