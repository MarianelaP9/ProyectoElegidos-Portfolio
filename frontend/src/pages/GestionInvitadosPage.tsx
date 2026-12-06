import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useSession } from '../session/useSession'
import { ApiError } from '../api/client'
import './GestionInvitadosPage.css'

type EstadoInvitacion = 'pending' | 'sent' | 'failed'
interface Invitado { id: string; name: string; email: string; phone: string; institution: string; active: boolean; has_logged_in: boolean; status: EstadoInvitacion; invited_at: string | null; resend_available_at: string | null }
interface Listado { count: number; page: number; pages: number; email_enabled: boolean; not_invited: number; items: Invitado[] }
interface Lote { sent: number; failed: number; remaining: number; attempted_ids: string[] }
const base = (import.meta.env.VITE_API_BASE_URL ?? '/api').replace(/\/$/, '')

async function postSinCuerpo<T>(ruta: string, datos?: object): Promise<T> {
  const csrf = await fetch(`${base}/auth/csrf/`, { credentials: 'include' }).then(r => r.json() as Promise<{ csrf_token: string }>)
  const respuesta = await fetch(`${base}${ruta}`, { method: 'POST', credentials: 'include', headers: { 'X-CSRFToken': csrf.csrf_token, 'Content-Type': 'application/json' }, body: datos ? JSON.stringify(datos) : undefined })
  const cuerpo = await respuesta.json()
  if (!respuesta.ok) throw new ApiError(cuerpo.error?.message ?? 'No se pudo enviar.', respuesta.status, cuerpo.error?.code ?? 'ERROR', cuerpo.error?.details)
  return cuerpo as T
}

function textoEstado(i: Invitado) {
  if (!i.active) return 'Cuenta deshabilitada'
  if (i.has_logged_in) return 'Ya hizo ingreso'
  if (i.status === 'sent') return `Enviada${i.invited_at ? ` el ${new Date(i.invited_at).toLocaleString('es-CL', { dateStyle: 'short', timeStyle: 'short' })}` : ''}`
  if (i.status === 'failed') return 'Falló el envío'
  return 'Pendiente'
}

function textoBoton(i: Invitado) {
  if (i.has_logged_in) return 'Ya hizo ingreso'
  if (i.status === 'sent') return 'Reenviar ahora'
  if (i.status === 'failed') return 'Reintentar'
  return 'Enviar invitación'
}

export function GestionInvitadosPage() {
  const { status, user } = useSession()
  const [listado, setListado] = useState<Listado | null>(null)
  const [pagina, setPagina] = useState(1)
  const [archivo, setArchivo] = useState<File | null>(null)
  const [cargando, setCargando] = useState(false)
  const [mensaje, setMensaje] = useState('')
  const [error, setError] = useState('')
  const [enviando, setEnviando] = useState<string | null>(null)

  async function cargar(page: number) {
    const respuesta = await fetch(`${base}/gestion-invitados/?page=${page}`, { credentials: 'include' })
    if (!respuesta.ok) throw new Error('No se pudo cargar el listado de invitados.')
    setListado(await respuesta.json() as Listado)
  }

  useEffect(() => {
    if (status !== 'authenticated' || !user?.can_manage_guests) return
    let activo = true
    fetch(`${base}/gestion-invitados/?page=${pagina}`, { credentials: 'include' })
      .then(async r => { if (!r.ok) throw new Error('No se pudo cargar el listado de invitados.'); return r.json() as Promise<Listado> })
      .then(data => { if (activo) setListado(data) })
      .catch(e => { if (activo) setError(String(e)) })
    return () => { activo = false }
  }, [status, user?.can_manage_guests, pagina])

  useEffect(() => {
    if (status !== 'authenticated' || !user?.can_manage_guests) return
    const timer = window.setInterval(() => { void cargar(pagina).catch(() => undefined) }, 10000)
    return () => window.clearInterval(timer)
  }, [status, user?.can_manage_guests, pagina])

  if (status === 'loading') return <p>Comprobando sesión…</p>
  if (status !== 'authenticated') return <p>Inicia sesión para gestionar invitados. <Link to="/acceso">Ir al acceso</Link></p>
  if (!user?.can_manage_guests) return <p>No tienes permiso para gestionar invitados.</p>

  async function subir(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    if (!archivo) return
    setCargando(true); setError(''); setMensaje('')
    try {
      const csrf = await fetch(`${base}/auth/csrf/`, { credentials: 'include' }).then(r => r.json() as Promise<{ csrf_token: string }>)
      const datos = new FormData(); datos.append('archivo', archivo)
      const respuesta = await fetch(`${base}/gestion-invitados/importar/`, { method: 'POST', credentials: 'include', headers: { 'X-CSRFToken': csrf.csrf_token }, body: datos })
      const cuerpo = await respuesta.json()
      if (!respuesta.ok) throw new ApiError(cuerpo.error?.message ?? 'No se pudo importar.', respuesta.status, cuerpo.error?.code ?? 'ERROR', cuerpo.error?.details)
      setMensaje(`${cuerpo.created} invitados agregados; ${cuerpo.skipped} existentes y ${cuerpo.duplicate_rows} filas repetidas omitidas.`)
      setArchivo(null)
      const entrada = document.getElementById('archivo-invitados') as HTMLInputElement | null
      if (entrada) entrada.value = ''
      setPagina(1)
      await cargar(1)
    } catch (e) {
      setError(e instanceof ApiError ? [...(e.details.archivo ?? []), e.message].join(' ') : e instanceof Error ? e.message : 'Error al importar.')
    } finally { setCargando(false) }
  }

  async function invitar(invitado: Invitado) {
    if (invitado.has_logged_in || !invitado.active || !envioActivo || enviando !== null) return
    if (invitado.resend_available_at && !window.confirm(`¿Reenviar la invitación a ${invitado.email}? Si se envía, la contraseña nueva reemplazará a la anterior.`)) return
    setEnviando(invitado.id); setError(''); setMensaje('')
    try {
      await postSinCuerpo(`/gestion-invitados/${invitado.id}/invitar/`)
      setMensaje(`Invitación enviada a ${invitado.email}.`)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'No se pudo enviar la invitación.')
    } finally {
      await cargar(pagina).catch(() => undefined)
      setEnviando(null)
    }
  }

  async function invitarTodos() {
    if (!listado || !window.confirm(`¿Enviar la invitación a ${listado.not_invited} invitados disponibles? Se excluirá a quienes ya ingresaron o están habilitados y a quienes recibieron una invitación durante la última hora.`)) return
    setEnviando('todos'); setError(''); setMensaje('')
    let enviados = 0
    let fallidos = 0
    let intentados: string[] = []
    try {
      // El servidor envía por lotes; se repite mientras queden pendientes y el lote avance.
      for (;;) {
        const lote = await postSinCuerpo<Lote>('/gestion-invitados/invitar-pendientes/', { exclude_ids: intentados })
        intentados = lote.attempted_ids
        enviados += lote.sent; fallidos += lote.failed
        setMensaje(`Enviando… ${enviados} enviadas${fallidos ? `, ${fallidos} con error` : ''}.`)
        if (lote.remaining === 0 || lote.sent + lote.failed === 0) break
      }
      setMensaje(`${enviados} invitaciones enviadas${fallidos ? `; ${fallidos} fallaron y pueden reintentarse una a una` : ''}.`)
    } catch (e) {
      setError(`${e instanceof Error ? e.message : 'Se interrumpió el envío.'} Se alcanzaron a enviar ${enviados}.`)
    } finally {
      setEnviando(null)
      await cargar(pagina).catch(() => undefined)
    }
  }

  const envioActivo = Boolean(listado?.email_enabled)
  const motivoDeshabilitado = envioActivo ? undefined : 'Envío de correos pendiente de configuración'

  return <section className="content-page invitados-page">
    <p className="eyebrow">Administración</p><h1>Gestión de invitados</h1>
    <p>Importa una planilla Excel con nombre, correo, teléfono opcional e institución. También puedes usar el Excel de invitados descargado desde Auditoría. Los invitados que ya existen se omiten sin modificar sus datos.</p>
    <p><a className="button invitados-download" href={`${base}/gestion-invitados/plantilla/`}>Descargar plantilla Excel</a></p>
    <form onSubmit={subir} className="invitados-form">
      <label htmlFor="archivo-invitados">Planilla .xlsx (máximo 2 MB y 2.000 invitados)</label>
      <input id="archivo-invitados" type="file" accept=".xlsx" required onChange={e => setArchivo(e.target.files?.[0] ?? null)} />
      <button className="invitados-primary" type="submit" disabled={cargando || !archivo}>{cargando ? 'Importando…' : 'Importar invitados'}</button>
    </form>
    {mensaje && <p role="status">{mensaje}</p>}{error && <p className="form-error" role="alert">{error}</p>}
    <div className="invitados-heading"><h2>Lista de invitados {listado ? `(${listado.count})` : ''}</h2><button className="invitados-primary" type="button" disabled={!envioActivo || enviando !== null || !listado?.not_invited} title={motivoDeshabilitado} onClick={invitarTodos}>{enviando === 'todos' ? 'Enviando…' : `Enviar a todos los disponibles${listado?.not_invited ? ` (${listado.not_invited})` : ''}`}</button></div>
    {listado && !envioActivo && <p>Envío de correos pendiente de configuración.</p>}
    {!listado ? <p>Cargando invitados…</p> : listado.items.length === 0 ? <p>Todavía no hay invitados cargados.</p> : (
      <div className="invitados-table-wrap">
        <table>
          <thead><tr><th>Nombre</th><th>Correo</th><th>Teléfono</th><th>Institución</th><th>Estado</th><th>Invitación</th></tr></thead>
          <tbody>{listado.items.map(i => (
            <tr key={i.id}>
              <td>{i.name}</td><td>{i.email}</td><td>{i.phone || '—'}</td><td>{i.institution}</td><td>{textoEstado(i)}</td>
              <td>
                <button
                  className="invitados-primary"
                  type="button"
                  disabled={i.has_logged_in || !envioActivo || !i.active || enviando !== null}
                  title={i.has_logged_in ? 'El usuario ya hizo ingreso; no necesita otra invitación.' : motivoDeshabilitado}
                  onClick={() => invitar(i)}
                >
                  {enviando === i.id ? 'Enviando…' : textoBoton(i)}
                </button>
              </td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    )}
    {listado && listado.pages > 1 && <nav className="invitados-pages" aria-label="Páginas de invitados"><button disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)}>Anterior</button><span>Página {pagina} de {listado.pages}</span><button disabled={pagina >= listado.pages} onClick={() => setPagina(pagina + 1)}>Siguiente</button></nav>}
  </section>
}
