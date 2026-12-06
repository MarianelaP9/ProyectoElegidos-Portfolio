export function EventTime({ value, timeZone }: { value: string; timeZone: string }) {
  const formatter = new Intl.DateTimeFormat('es-CL', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone,
  })
  return <time dateTime={value}>{formatter.format(new Date(value))}</time>
}
