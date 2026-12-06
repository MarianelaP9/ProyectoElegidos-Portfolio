import type { PublicEvent, VoteReceipt } from '../../api/contracts'
import { EventTime } from '../EventTime'

export function ReciboVoto({ event, vote }: { event: PublicEvent; vote: VoteReceipt }) {
  return (
    <dl className="vote-receipt">
      <div>
        <dt>Convocatoria</dt>
        <dd>{event.title}</dd>
      </div>
      <div>
        <dt>Estado</dt>
        <dd>Registrado</dd>
      </div>
      <div>
        <dt>Fecha de registro</dt>
        <dd><EventTime value={vote.registered_at} timeZone={event.timezone} /></dd>
      </div>
      <div>
        <dt>Recibo</dt>
        <dd><code>{vote.vote_id}</code></dd>
      </div>
    </dl>
  )
}
