import type { Career, Course } from '../api/contracts'

export function FieldErrors({ id, messages }: { id: string; messages?: string[] }) {
  if (!messages?.length) return null
  return <div id={id} className="form-error">{messages.map(message => <p key={message}>{message}</p>)}</div>
}

interface Props {
  idPrefix: string
  careers: Career[]
  courses: Course[]
  careerId: string
  courseId: string
  onCareerChange: (id: string) => void
  onCourseChange: (id: string) => void
  disabled?: boolean
  isLoadingCourses?: boolean
  errors?: Record<string, string[]>
}

/** Mismos campos y accesibilidad en inscripción y declaración académica. */
export function AcademicSelectionFields({
  idPrefix, careers, courses, careerId, courseId, onCareerChange, onCourseChange,
  disabled = false, isLoadingCourses = false, errors = {},
}: Props) {
  return (
    <>
      <label htmlFor={`${idPrefix}-career`}>Carrera</label>
      <select
        id={`${idPrefix}-career`} name="career" required value={careerId} disabled={disabled}
        onChange={event => onCareerChange(event.target.value)}
        aria-invalid={!!errors.career_id?.length}
        aria-describedby={errors.career_id?.length ? `${idPrefix}-career-error` : undefined}
      >
        <option value="">Selecciona una carrera</option>
        {careers.map(career => <option key={career.career_id} value={career.career_id}>{career.name}</option>)}
      </select>
      <FieldErrors id={`${idPrefix}-career-error`} messages={errors.career_id} />
      <label htmlFor={`${idPrefix}-course`}>Ramo declarado</label>
      <select
        id={`${idPrefix}-course`} name="course" required value={courseId}
        disabled={disabled || !careerId || isLoadingCourses || courses.length === 0}
        onChange={event => onCourseChange(event.target.value)}
        aria-invalid={!!errors.course_id?.length}
        aria-describedby={errors.course_id?.length ? `${idPrefix}-course-error` : undefined}
      >
        <option value="">{isLoadingCourses ? 'Cargando ramos…' : careerId && !courses.length ? 'No hay ramos disponibles' : 'Selecciona un ramo'}</option>
        {courses.map(course => <option key={course.course_id} value={course.course_id}>{course.name}</option>)}
      </select>
      <FieldErrors id={`${idPrefix}-course-error`} messages={errors.course_id} />
    </>
  )
}
