import { useRef, useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { destinoInterno } from '../app/return-path'
import { AcademicProfileSelector } from '../components/AcademicProfileSelector'
import { PasswordInput } from '../components/PasswordInput'
import { LoadingState } from '../components/AsyncState'
import { HomeIcon } from '../components/home/HomeIcon'
import { useSession } from '../session/useSession'

function AccountActions({
  isAuditor = false,
  canManageGuests = false,
  returnTo = null,
  showLogout = false,
  isSubmitting,
  onLogout,
}: {
  isAuditor?: boolean
  canManageGuests?: boolean
  returnTo?: string | null
  showLogout?: boolean
  isSubmitting: boolean
  onLogout: () => void
}) {
  if (!isAuditor && !canManageGuests && !returnTo && !showLogout) return null
  return (
    <div className="access-actions">
      {isAuditor && (
        <Link className="button" to="/auditoria">
          <HomeIcon name="auditoria" size={18} />
          Ir al área de auditoría
          <HomeIcon name="flecha" size={16} />
        </Link>
      )}
      {canManageGuests && (
        <Link className="button" to="/gestion-invitados">
          <HomeIcon name="invitados" size={18} />
          Gestionar invitados
          <HomeIcon name="flecha" size={16} />
        </Link>
      )}
      {returnTo && (
        <Link className="button" to={returnTo}>
          Continuar
          <HomeIcon name="flecha" size={16} />
        </Link>
      )}
      {showLogout && (
        <button className="vote-secondary" type="button" disabled={isSubmitting} onClick={onLogout}>
          <HomeIcon name="salir" size={18} />
          {isSubmitting ? 'Cerrando sesión…' : 'Cerrar sesión'}
        </button>
      )}
    </div>
  )
}

export function AccessPage() {
  const { login, logout, status, user } = useSession()
  const location = useLocation()
  const navigate = useNavigate()
  const returnTo = destinoInterno(location.state)
  const [loginName, setLoginName] = useState(typeof location.state?.registeredEmail === 'string' ? location.state.registeredEmail : '')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const errorRef = useRef<HTMLParagraphElement>(null)

  async function cerrarSesion() {
    setError(null)
    setIsSubmitting(true)
    try {
      await logout()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'No se pudo cerrar la sesión.')
      requestAnimationFrame(() => errorRef.current?.focus())
    } finally {
      setIsSubmitting(false)
    }
  }

  if (status === 'loading') {
    return <LoadingState label="Comprobando tu sesión" />
  }

  if (status === 'authenticated') {
    return (
      <section className="content-page access-page" aria-labelledby="access-title">
        <p className="eyebrow">Tu cuenta</p>
        <h1 id="access-title">Hola, {user?.display_name}</h1>
        <div className="access-statuses" aria-label="Estado de sesión y habilitación">
          <section className="access-status access-status-session" aria-labelledby="session-status-title">
            <h2 id="session-status-title">Estado de sesión</h2>
            <p>Sesión iniciada</p>
          </section>
          <section className="access-status access-status-voting" aria-labelledby="voting-status-title">
            <h2 id="voting-status-title">Habilitación para votar</h2>
            <p>Requiere inscripción confirmada</p>
            <small>Los estudiantes quedan habilitados al confirmar su correo y los invitados al ingresar con las credenciales recibidas por correo. Durante la votación puedes elegir un proyecto por cada convocatoria de la muestra.</small>
          </section>
        </div>
        <AccountActions
          isAuditor={user?.is_auditor === true}
          canManageGuests={user?.can_manage_guests === true}
          returnTo={returnTo}
          showLogout={user?.role !== 'student'}
          isSubmitting={isSubmitting}
          onLogout={() => void cerrarSesion()}
        />
        {user?.role === 'student' && <AcademicProfileSelector />}
        {error && <p className="form-error" role="alert" tabIndex={-1} ref={errorRef}>{error}</p>}
        {user?.role === 'student' && (
          <AccountActions showLogout isSubmitting={isSubmitting} onLogout={() => void cerrarSesion()} />
        )}
      </section>
    )
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setIsSubmitting(true)
    try {
      await login({ login: loginName, password })
      navigate(returnTo ?? '/', { replace: true })
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'No se pudo iniciar sesión.')
      requestAnimationFrame(() => errorRef.current?.focus())
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <section className="content-page access-page" aria-labelledby="access-title">
      <p className="eyebrow">Tu cuenta</p>
      <h1 id="access-title">Acceso</h1>
      <p className="access-intro">
        Inicia sesión con tu correo y contraseña. Si eres estudiante, confirma primero tu correo. Si eres invitado, tu primer ingreso con las credenciales recibidas te habilita para votar.
      </p>
      <p>¿Eres estudiante UA y aún no tienes cuenta? <Link to="/inscripcion" state={location.state}>Inscríbete como estudiante</Link></p>
      <form className="access-form" onSubmit={handleSubmit}>
        <label htmlFor="login">Correo o identificador</label>
        <input
          autoCapitalize="none"
          autoComplete="username"
          id="login"
          name="login"
          onChange={(event) => setLoginName(event.target.value)}
          required
          spellCheck={false}
          value={loginName}
        />
        <label htmlFor="password">Contraseña</label>
        <PasswordInput
          autoComplete="current-password"
          id="password"
          name="password"
          onChange={(event) => setPassword(event.target.value)}
          required
          value={password}
        />
        {error && <p className="form-error" role="alert" tabIndex={-1} ref={errorRef}>{error}</p>}
        <button className="button" disabled={isSubmitting} type="submit">
          {isSubmitting ? 'Ingresando…' : 'Ingresar'}
        </button>
      </form>
      <aside className="recovery-notice" aria-labelledby="recovery-title">
        <h2 id="recovery-title">¿Problemas para acceder?</h2>
        <p>
          La recuperación es manual y requiere validar tu identidad con el equipo administrador
          institucional. Esta pantalla no permite restablecer la cuenta ni enviar códigos
          automáticamente.
        </p>
      </aside>
    </section>
  )
}
