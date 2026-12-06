import { STUDENT_EMAIL_DOMAIN, academicEmailAllowed } from '../academic/portfolioIdentity'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { ApiError, apiClient } from '../api/client'
import type { RegistrationOptions, RegistrationRequest } from '../api/contracts'
import { PasswordInput } from '../components/PasswordInput'
import { FieldErrors } from '../components/AcademicSelectionFields'
import { ErrorState, LoadingState } from '../components/AsyncState'
import { useSession } from '../session/useSession'
import { ConfirmationEmailNotice, ESPERA_REENVIO_SEGUNDOS } from '../components/ConfirmationEmailNotice'

const ORDEN_ASIGNATURAS = [
  'Consultoría Informática',
  'Desarrollo Web',
  'Base de Datos',
  'Especialidad 03',
  'Algoritmos y estructuras de datos',
]

function ordenAsignatura(nombre: string) {
  const indice = ORDEN_ASIGNATURAS.findIndex(item => item.localeCompare(nombre, 'es', { sensitivity: 'base' }) === 0)
  return indice === -1 ? ORDEN_ASIGNATURAS.length : indice
}

export function RegistrationPage() {
  const { status } = useSession()
  const location = useLocation()
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [courseId, setCourseId] = useState('')
  const [options, setOptions] = useState<RegistrationOptions | null>(null)
  const [catalogError, setCatalogError] = useState<string | null>(null)
  const [retry, setRetry] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [errors, setErrors] = useState<Record<string, string[]>>({})
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [registered, setRegistered] = useState(false)
  const [pendingEmail, setPendingEmail] = useState<string | null>(null)
  // Momento desde el cual el servidor acepta un reenvío del correo de confirmación.
  const [resendAt, setResendAt] = useState(0)
  const [resendMessage, setResendMessage] = useState<string | null>(null)
  const [resendError, setResendError] = useState<string | null>(null)
  const errorRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const controller = new AbortController()
    void apiClient.getRegistrationOptions(controller.signal).then(data => {
      if (controller.signal.aborted) return
      setOptions(data)
      setCatalogError(null)
    }).catch((cause: unknown) => {
      if (!controller.signal.aborted) setCatalogError(cause instanceof Error ? cause.message : 'No se pudo cargar el catálogo.')
    })
    return () => controller.abort()
  }, [retry])

  const carrera = options?.careers.find(career => career.code === 'UA-ICI-PROV') ?? options?.careers[0]
  const periodo = options?.academic_terms.find(term =>
    options.courses.some(course => course.career_id === carrera?.career_id && course.academic_term_id === term.academic_term_id),
  ) ?? options?.academic_terms[0]
  const courses = (options?.courses ?? [])
    .filter(course => course.career_id === carrera?.career_id && course.academic_term_id === periodo?.academic_term_id)
    .sort((a, b) => ordenAsignatura(a.name) - ordenAsignatura(b.name) || a.name.localeCompare(b.name, 'es'))
  const studentReady = !!periodo && !!carrera && !!courseId && !!options && !catalogError

  function fieldState(field: string) {
    return {
      'aria-invalid': !!errors[field]?.length,
      'aria-describedby': errors[field]?.length ? `register-${field}-error` : undefined,
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (isSubmitting) return
    setError(null)
    setErrors({})
    setPendingEmail(null)
    if (!academicEmailAllowed(email)) {
      setErrors({ email: [`Debes ingresar un correo académico válido @${STUDENT_EMAIL_DOMAIN}.`] })
      setError('Usa tu correo institucional para inscribirte como estudiante.')
      requestAnimationFrame(() => errorRef.current?.focus())
      return
    }
    if (password !== confirmation) {
      setErrors({ password_confirmation: ['Las contraseñas no coinciden.'] })
      setError('Revisa la confirmación de tu contraseña.')
      requestAnimationFrame(() => errorRef.current?.focus())
      return
    }
    const common = { display_name: name, email, password, password_confirmation: confirmation }
    const data: RegistrationRequest = { ...common, academic_term_id: periodo?.academic_term_id ?? '', career_id: carrera?.career_id ?? '', course_id: courseId }
    setIsSubmitting(true)
    try {
      await apiClient.register(data)
      mostrarConfirmacion(email.trim(), ESPERA_REENVIO_SEGUNDOS)
    } catch (cause) {
      // Ya inscrito y pendiente: se muestra el mismo aviso, con o sin espera según el servidor.
      if (cause instanceof ApiError && cause.code === 'EMAIL_CONFIRMATION_PENDING') {
        mostrarConfirmacion(email.trim(), 0)
        return
      }
      if (cause instanceof ApiError && cause.code === 'EMAIL_COOLDOWN') {
        mostrarConfirmacion(email.trim(), cause.retryAfter ?? ESPERA_REENVIO_SEGUNDOS)
        return
      }
      setError(cause instanceof Error ? cause.message : 'No se pudo completar la inscripción.')
      if (cause instanceof ApiError) setErrors(cause.details)
      requestAnimationFrame(() => errorRef.current?.focus())
    } finally {
      setIsSubmitting(false)
    }
  }

  function mostrarConfirmacion(correo: string, esperaSegundos: number) {
    setPendingEmail(correo)
    setEmail(correo)
    setPassword(''); setConfirmation('')
    setResendAt(Date.now() + esperaSegundos * 1000)
    setResendMessage(null); setResendError(null)
    setRegistered(true)
  }

  async function reenviarCorreo() {
    if (!pendingEmail || isSubmitting) return
    setIsSubmitting(true); setResendError(null); setResendMessage(null)
    try {
      await apiClient.resendRegistration(pendingEmail)
      setResendAt(Date.now() + ESPERA_REENVIO_SEGUNDOS * 1000)
      setResendMessage('Te enviamos un correo nuevo. Usa el enlace del correo más reciente: el anterior ya no sirve.')
    } catch (cause) {
      if (cause instanceof ApiError && cause.code === 'EMAIL_COOLDOWN') {
        setResendAt(Date.now() + (cause.retryAfter ?? ESPERA_REENVIO_SEGUNDOS) * 1000)
      }
      setResendError(cause instanceof Error ? cause.message : 'No se pudo reenviar el correo.')
    } finally { setIsSubmitting(false) }
  }

  if (status === 'loading') return <LoadingState label="Comprobando tu sesión" />
  if (status === 'authenticated') {
    return (
      <section className="content-page access-page">
        <p className="eyebrow">Participación en la muestra</p>
        <h1>Ya tienes una sesión iniciada</h1>
        <p>Revisa tu cuenta para continuar. Para inscribir a otra persona, primero cierra tu sesión.</p>
        <Link className="button" to="/acceso" state={location.state}>Ir a mi cuenta</Link>
      </section>
    )
  }
  if (registered) {
    return (
      <section className="content-page access-page" aria-labelledby="registration-title">
        <p className="eyebrow">Participación en la muestra</p>
        <h1 id="registration-title">Inscripción recibida</h1>
        <ConfirmationEmailNotice email={email.trim()} availableAt={resendAt} sending={isSubmitting}
          message={resendMessage} error={resendError} onResend={() => void reenviarCorreo()} />
        <p className="registration-help">Si ya te habías inscrito antes, se conservan tus datos y la contraseña de esa primera inscripción.</p>
        <Link className="button" to="/acceso" state={{ ...location.state, registeredEmail: email.trim() }}>Iniciar sesión</Link>
        <p><Link to="/catalogo">Explorar los proyectos</Link></p>
      </section>
    )
  }

  return (
    <section className="content-page access-page registration-page" aria-labelledby="registration-title">
      <p className="eyebrow">Participación en la muestra</p>
      <h1 id="registration-title">Inscríbete para participar</h1>
      <p className="access-intro">Inscripción exclusiva para estudiantes. Usa tu correo @{STUDENT_EMAIL_DOMAIN} y confírmalo desde la invitación que recibirás.</p>
      <p>¿Ya tienes una cuenta? <Link to="/acceso" state={location.state}>Inicia sesión</Link></p>
      <form className="access-form registration-form" onSubmit={handleSubmit} aria-busy={isSubmitting}>
        <fieldset disabled={isSubmitting} className="registration-fields">
          <legend className="pe-visually-hidden">Datos de inscripción</legend>
          <label htmlFor="register-name">Nombre completo</label>
          <input id="register-name" name="display_name" autoComplete="name" required maxLength={160} value={name} onChange={e => setName(e.target.value)} {...fieldState('display_name')} />
          <FieldErrors id="register-display_name-error" messages={errors.display_name} />
          <label htmlFor="register-email">Correo académico (@{STUDENT_EMAIL_DOMAIN})</label>
          <input id="register-email" name="email" type="email" autoComplete="email" autoCapitalize="none" spellCheck={false} required maxLength={254} value={email} onChange={e => setEmail(e.target.value)} {...fieldState('email')} />
          <FieldErrors id="register-email-error" messages={errors.email} />

          <fieldset className="registration-academic">
              <legend className="pe-visually-hidden">Asignatura</legend>
              <p className="registration-help">Indica la asignatura en la que participas. Esta información no acredita matrícula ni reemplaza la revisión manual.</p>
              {catalogError ? <ErrorState message={catalogError} onRetry={() => setRetry(value => value + 1)} /> : !options ? <LoadingState label="Cargando asignaturas" /> : courses.length === 0 ? <p role="status">Aún no hay asignaturas disponibles. Contacta a la organización para inscribirte como estudiante.</p> : (
                <>
                  <label htmlFor="register-course">Asignatura</label>
                  <select id="register-course" name="course_id" required value={courseId} onChange={e => setCourseId(e.target.value)} {...fieldState('course_id')}>
                    <option value="">Selecciona una asignatura</option>
                    {courses.map(course => <option key={course.course_id} value={course.course_id}>{course.name}</option>)}
                  </select>
                  <FieldErrors id="register-course_id-error" messages={errors.course_id} />
                  <FieldErrors id="register-academic_term_id-error" messages={errors.academic_term_id} />
                  <FieldErrors id="register-career_id-error" messages={errors.career_id} />
                </>
              )}
          </fieldset>

          <label htmlFor="register-password">Contraseña</label>
          <PasswordInput id="register-password" name="password" autoComplete="new-password" required minLength={8} maxLength={1024} value={password} onChange={e => setPassword(e.target.value)} {...fieldState('password')}
            aria-describedby={errors.password?.length ? 'register-password-help register-password-error' : 'register-password-help'} />
          <div id="register-password-help" className="registration-help">
            {options?.password_help.length ? <ul>{options.password_help.map(rule => <li key={rule}>{rule}</li>)}</ul> : <p>Usa al menos 8 caracteres. Evita contraseñas comunes, solo numéricas o similares a tus datos personales.</p>}
          </div>
          <FieldErrors id="register-password-error" messages={errors.password} />
          <label htmlFor="register-confirmation">Confirmar contraseña</label>
          <PasswordInput id="register-confirmation" name="password_confirmation" autoComplete="new-password" required maxLength={1024} value={confirmation} onChange={e => setConfirmation(e.target.value)} {...fieldState('password_confirmation')} />
          <FieldErrors id="register-password_confirmation-error" messages={errors.password_confirmation} />
        </fieldset>
        {error && <div className="form-error" role="alert" tabIndex={-1} ref={errorRef}><p>{error}</p><FieldErrors id="register-general-error" messages={errors.__all__} /></div>}
        <p className="registration-help">Confirma tu correo desde la invitación para activar tu cuenta. Durante la votación podrás elegir un proyecto por cada convocatoria de la muestra.</p>
        <button className="button" type="submit" disabled={isSubmitting || !studentReady}>
          {isSubmitting ? 'Enviando inscripción…' : 'Crear mi cuenta'}
        </button>
      </form>
    </section>
  )
}
