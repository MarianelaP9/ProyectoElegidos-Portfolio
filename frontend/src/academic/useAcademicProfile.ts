import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError, apiClient } from '../api/client'
import type { AcademicProfile, Career, Course } from '../api/contracts'

type LoadStatus = 'loading' | 'ready' | 'error'

function errorMessage(cause: unknown): string {
  return cause instanceof Error
    ? cause.message
    : 'No se pudo cargar el catálogo académico.'
}

export function useAcademicProfile(eventId?: string) {
  const [status, setStatus] = useState<LoadStatus>('loading')
  const [error, setError] = useState<string | null>(null)
  const [coursesError, setCoursesError] = useState<string | null>(null)
  const [academicTermId, setAcademicTermId] = useState<string | null>(null)
  const [careers, setCareers] = useState<Career[]>([])
  const [courses, setCourses] = useState<Course[]>([])
  const [profile, setProfile] = useState<AcademicProfile | null>(null)
  const [careerId, setCareerId] = useState('')
  const [courseId, setCourseId] = useState('')
  const [isLoadingCourses, setIsLoadingCourses] = useState(false)
  const [isSaving, setIsSaving] = useState(false)
  const [retryCount, setRetryCount] = useState(0)
  const courseRequest = useRef<AbortController | null>(null)

  useEffect(() => {
    const controller = new AbortController()

    async function loadProfile() {
      try {
        let contextEvent
        if (eventId) {
          contextEvent = await apiClient.getEvent(eventId, controller.signal)
        } else {
          const events = await apiClient.listEvents(
            new URLSearchParams({ page_size: '100' }),
            controller.signal,
          )
          const openEvents = events.results.filter((event) => event.voting_status === 'open')
          contextEvent = openEvents.length === 1 ? openEvents[0] : events.results[0]
        }
        if (!contextEvent) {
          throw new ApiError(
            'No hay eventos publicados para determinar el período académico vigente.',
            404,
            'ACADEMIC_TERM_NOT_FOUND',
          )
        }

        const [academicProfile, careerPage] = await Promise.all([
          apiClient.getAcademicProfile(contextEvent.academic_term_id, controller.signal),
          apiClient.listCareers(controller.signal),
        ])
        let initialCourses: Course[] = []
        if (academicProfile.career_id) {
          const coursePage = await apiClient.listCourses(
            academicProfile.career_id,
            contextEvent.academic_term_id,
            controller.signal,
          )
          initialCourses = coursePage.results
        }
        if (controller.signal.aborted) return

        setAcademicTermId(contextEvent.academic_term_id)
        setProfile(academicProfile)
        setCareers(careerPage.results)
        setCourses(initialCourses)
        setCareerId(academicProfile.career_id ?? '')
        setCourseId(academicProfile.course_id ?? '')
        setStatus('ready')
      } catch (cause) {
        if (controller.signal.aborted) return
        setError(errorMessage(cause))
        setStatus('error')
      }
    }

    void loadProfile()
    return () => {
      controller.abort()
      courseRequest.current?.abort()
    }
  }, [retryCount, eventId])

  const selectCareer = useCallback(async (nextCareerId: string) => {
    setCareerId(nextCareerId)
    setCourseId('')
    setCourses([])
    setCoursesError(null)
    courseRequest.current?.abort()

    if (!nextCareerId || !academicTermId) {
      setIsLoadingCourses(false)
      return
    }

    const controller = new AbortController()
    courseRequest.current = controller
    setIsLoadingCourses(true)
    try {
      const page = await apiClient.listCourses(nextCareerId, academicTermId, controller.signal)
      if (!controller.signal.aborted) setCourses(page.results)
    } catch (cause) {
      if (!controller.signal.aborted) setCoursesError(errorMessage(cause))
    } finally {
      if (!controller.signal.aborted) setIsLoadingCourses(false)
    }
  }, [academicTermId])

  const confirmSelection = useCallback(async () => {
    if (!academicTermId || !careerId || !courseId) return
    const selectedCourse = courses.find((course) => course.course_id === courseId)
    const selectedCareer = careers.find((career) => career.career_id === careerId)
    if (
      !selectedCareer?.is_active
      || !selectedCourse?.is_active
      || selectedCourse.career_id !== careerId
      || selectedCourse.academic_term_id !== academicTermId
    ) {
      setCoursesError('Selecciona un ramo válido de la carrera elegida.')
      return
    }

    setError(null)
    setIsSaving(true)
    try {
      const confirmedProfile = await apiClient.confirmAcademicProfile(
        academicTermId,
        careerId,
        courseId,
      )
      setProfile(confirmedProfile)
      setCareerId(confirmedProfile.career_id ?? '')
      setCourseId(confirmedProfile.course_id ?? '')
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setIsSaving(false)
    }
  }, [academicTermId, careerId, careers, courseId, courses])

  const retry = useCallback(() => {
    setError(null)
    setCoursesError(null)
    setStatus('loading')
    setRetryCount((count) => count + 1)
  }, [])

  return {
    status,
    error,
    coursesError,
    academicTermId,
    careers,
    courses,
    profile,
    careerId,
    courseId,
    isLoadingCourses,
    isSaving,
    isLocked: profile?.profile_status === 'confirmed' || profile?.editable === false,
    selectCareer,
    selectCourse: setCourseId,
    confirmSelection,
    retry,
  }
}
