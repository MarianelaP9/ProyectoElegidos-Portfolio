export const STUDENT_EMAIL_DOMAIN = (import.meta.env.VITE_STUDENT_EMAIL_DOMAIN ?? 'campus.example.test').trim().toLowerCase()
export function academicEmailAllowed(value: string): boolean {
  const email = value.trim()
  return /^[^\s@]+@[^\s@]+$/.test(email) && email.toLowerCase().endsWith('@' + STUDENT_EMAIL_DOMAIN)
}
