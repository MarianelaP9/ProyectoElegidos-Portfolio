import { Link } from 'react-router-dom'
import { useAcademicProfile } from '../academic/useAcademicProfile'
import { ErrorState, LoadingState } from './AsyncState'
import { AcademicSelectionFields } from './AcademicSelectionFields'
import { HomeIcon } from './home/HomeIcon'

export function AcademicProfileSelector({ continueTo = null }: { continueTo?: string | null }) {
  const eventId = continueTo?.match(/^\/eventos\/([^/]+)(?:\/|$)/)?.[1]
  const academic = useAcademicProfile(eventId)

  if (academic.status === 'loading') {
    return <LoadingState label="Cargando tu perfil académico" />
  }

  if (academic.status === 'error') {
    return <ErrorState message={academic.error ?? 'No se pudo cargar tu perfil académico.'} onRetry={academic.retry} />
  }

  const selectedCareer = academic.careers.find((career) => career.career_id === academic.careerId)
  const selectedCourse = academic.courses.find((course) => course.course_id === academic.courseId)

  return (
    <section className="state-panel academic-selector" aria-labelledby="academic-title">
      <h2 id="academic-title">Tu declaración académica</h2>
      <p>
        Esta declaración es opcional para votar y no acredita matrícula. La validación de tu cuenta
        la realiza el equipo administrador.
      </p>

      {academic.isLocked ? (
        <dl className="academic-summary">
          <div>
            <dt>Carrera declarada</dt>
            <dd>{selectedCareer?.name ?? `Registro ${academic.profile?.career_id ?? 'no disponible'}`}</dd>
          </div>
          <div>
            <dt>Ramo declarado</dt>
            <dd>{selectedCourse?.name ?? `Registro ${academic.profile?.course_id ?? 'no disponible'}`}</dd>
          </div>
          <div>
            <dt>Estado</dt>
            <dd>Confirmado y bloqueado para edición</dd>
          </div>
        </dl>
      ) : (
        <form
          className="academic-form"
          onSubmit={(event) => {
            event.preventDefault()
            void academic.confirmSelection()
          }}
        >
          <AcademicSelectionFields
            idPrefix="academic"
            careers={academic.careers}
            courses={academic.courses}
            careerId={academic.careerId}
            courseId={academic.courseId}
            disabled={academic.isSaving}
            isLoadingCourses={academic.isLoadingCourses}
            onCareerChange={id => void academic.selectCareer(id)}
            onCourseChange={academic.selectCourse}
          />
          {academic.coursesError && (
            <div className="form-error" role="alert">
              <p>{academic.coursesError}</p>
              <button
                className="state-button"
                onClick={() => void academic.selectCareer(academic.careerId)}
                type="button"
              >
                Reintentar carga de ramos
              </button>
            </div>
          )}
          {academic.error && (
            <p className="form-error" role="alert">{academic.error}</p>
          )}
          <button
            className="button"
            disabled={academic.isSaving || academic.isLoadingCourses || !academic.careerId || !academic.courseId}
            type="submit"
          >
            {academic.isSaving ? 'Confirmando…' : 'Confirmar declaración'}
          </button>
        </form>
      )}
      {academic.isLocked && continueTo && (
        <Link className="button" to={continueTo}>
          {/\/(votar|confirmar|voto-registrado|participacion)(\/|$)/.test(continueTo)
            ? 'Continuar a la votación'
            : 'Continuar'}
          <HomeIcon name="flecha" size={16} />
        </Link>
      )}
    </section>
  )
}
