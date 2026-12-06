export interface SessionUser {
  user_id: string
  display_name: string
  role: 'student' | 'entrepreneur' | 'client'
  is_staff: boolean
  is_auditor: boolean
  can_manage_guests: boolean
  can_manage_voting: boolean
}

export type SessionResponse =
  | {
      session_status: 'anonymous'
      expires_at: null
      user: null
    }
  | {
      session_status: 'authenticated'
      expires_at: string
      user: SessionUser
    }

export interface AuditoriaProyecto {
  project_id: string
  title: string
  vote_count: number
  rank: number | null
}

export interface AuditoriaEvento {
  event_id: string
  title: string
  timezone: string
  voting_status: 'scheduled' | 'open' | 'closed'
  total_votes: number
  calculated_at: string
  results: AuditoriaProyecto[]
}

export interface AuditoriaCategoria {
  key: BallotCategoryKey
  label: string
  events: AuditoriaEvento[]
}

export interface AuditoriaPanel {
  students_count: number
  guests_count: number
  categories: AuditoriaCategoria[]
}

export interface CsrfResponse {
  csrf_token: string
}

export interface LoginRequest {
  login: string
  password: string
}

export interface RegistrationRequest {
  display_name: string
  email: string
  password: string
  password_confirmation: string
  academic_term_id: string
  career_id: string
  course_id: string
}

export interface RegistrationOptions {
  academic_terms: { academic_term_id: string; name: string }[]
  careers: Career[]
  courses: Course[]
  password_help: string[]
}

export interface ApiErrorResponse {
  error: {
    code: string
    message: string
    details?: unknown
  }
}

export interface ContentPage<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface PublicEvent {
  event_id: string
  title: string
  description: string
  academic_term_id: string
  voting_status: 'scheduled' | 'open' | 'closed'
  voting_opens_at: string
  voting_closes_at: string
  timezone: string
  venue: string | null
  public_vote: boolean
}

export interface VotingControlEvent {
  event_id: string
  title: string
  category: BallotCategoryKey
  control: 'auto' | 'open' | 'closed'
  voting_status: 'scheduled' | 'open' | 'closed'
  voting_opens_at: string
  voting_closes_at: string
  timezone: string
}

export interface VotingControlResponse {
  events: VotingControlEvent[]
}

export interface Career {
  career_id: string
  code: string
  name: string
  is_active: boolean
}

export interface Course {
  course_id: string
  career_id: string
  academic_term_id: string
  code: string
  name: string
  is_active: boolean
}

export interface AcademicProfile {
  academic_term_id: string
  career_id: string | null
  course_id: string | null
  profile_status: 'pending' | 'confirmed'
  confirmed_at: string | null
  editable: boolean
}

export interface ProjectSummary {
  project_id: string
  event_id: string
  title: string
  summary: string
  is_eligible: boolean
  cover_image_url: string | null
}

export interface ProjectDetail extends ProjectSummary {
  description: string
  team_members: { display_name: string }[]
  links: { label: string; url: string; link_type: 'real' | 'demo' }[]
  images: { image_id: string; url: string; alt_text: string }[]
  stand: {
    label: string
    location: string
    presentation_starts_at: string | null
    presentation_ends_at: string | null
  } | null
}

export interface VoteReceipt {
  vote_id: string
  event_id: string
  vote_status: 'registered'
  registered_at: string
}

export interface Participation {
  event_id: string
  participation_status: 'not_voted' | 'voted'
  has_voted: boolean
  vote: VoteReceipt | null
}

export interface Eligibility {
  event_id: string
  is_enabled: boolean
  requires_academic_profile: boolean
  profile_status: 'pending' | 'confirmed' | 'not_required'
  participation_status: 'not_voted' | 'voted'
  can_vote: boolean
  reason_codes: string[]
}

export interface EventResults {
  event_id: string
  results_visibility: 'private' | 'published'
  calculated_at: string
  methodology: { weighting_rule: string | null; tie_rule: string | null }
  results: {
    project_id: string
    title: string
    vote_count: number
    weighted_score: number | null
    rank: number | null
  }[]
}

export type BallotCategoryKey = 'consultoria' | 'especialidad' | 'iot'

export interface Ballot {
  display_name: string
  completed: boolean
  can_vote: boolean
  messages: string[]
  categories: {
    key: BallotCategoryKey
    label: string
    event_id: string
    event_title: string
    voting_status: 'scheduled' | 'open' | 'closed'
    can_vote: boolean
    projects: { project_id: string; title: string }[]
    vote: { project_id: string; project_title: string; registered_at: string } | null
  }[]
}
