import { BallotPage } from '../pages/BallotPage'
import { useParams } from 'react-router-dom'
import { RequireSession } from '../components/RequireSession'
import { ParticipationPage } from '../pages/ParticipationPage'
import { VoteConfirmPage } from '../pages/VoteConfirmPage'
import { VoteReceiptPage } from '../pages/VoteReceiptPage'
import { VoteSelectPage } from '../pages/VoteSelectPage'

export function RutaVotar() {
  const { eventId = '' } = useParams()
  return <RequireSession><BallotPage key={eventId} fallback={<VoteSelectPage />} /></RequireSession>
}

export function RutaConfirmar() {
  const { eventId = '', projectId = '' } = useParams()
  return <RequireSession><BallotPage key={`${eventId}:${projectId}`} fallback={<VoteConfirmPage />} /></RequireSession>
}

export function RutaRecibo() {
  const { eventId = '' } = useParams()
  return <RequireSession><BallotPage key={eventId} fallback={<VoteReceiptPage />} /></RequireSession>
}

export function RutaParticipacion() {
  const { eventId = '' } = useParams()
  return <RequireSession><BallotPage key={eventId} fallback={<ParticipationPage />} /></RequireSession>
}
