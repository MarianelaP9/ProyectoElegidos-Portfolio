export function eventPath(eventId: string): string {
  return `/eventos/${encodeURIComponent(eventId)}`
}

export function catalogPath(eventId: string): string {
  return `${eventPath(eventId)}/proyectos`
}

export function projectPath(eventId: string, projectId: string): string {
  return `${catalogPath(eventId)}/${encodeURIComponent(projectId)}`
}

export function votePath(eventId: string): string {
  return `${eventPath(eventId)}/votar`
}

export function confirmVotePath(eventId: string, projectId: string): string {
  return `${eventPath(eventId)}/confirmar/${encodeURIComponent(projectId)}`
}

export function voteReceiptPath(eventId: string): string {
  return `${eventPath(eventId)}/voto-registrado`
}

export function participationPath(eventId: string): string {
  return `${eventPath(eventId)}/participacion`
}
