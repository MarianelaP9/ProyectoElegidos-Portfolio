import { Link, useLocation } from 'react-router-dom'
import { textosDeRazones } from '../../voting/messages'

export function ExplicacionVoto({ codes }: { codes: string[] }) {
  const location = useLocation()
  const textos = textosDeRazones(codes)
  if (textos.length === 0) return null

  return (
    <div className="vote-reasons" role="status">
      <ul>
        {textos.map((texto) => <li key={texto}>{texto}</li>)}
      </ul>
      {codes.includes('PROFILE_REQUIRED') && (
        <Link className="state-button" to="/acceso" state={{ from: location }}>
          Confirmar declaración académica
        </Link>
      )}
    </div>
  )
}
