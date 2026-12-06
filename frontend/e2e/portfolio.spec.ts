import { test, expect, type APIRequestContext, type Page } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { randomUUID } from 'node:crypto'
const env = Object.fromEntries(readFileSync(resolve('..', '.env'), 'utf8').split(/\r?\n/).filter(line => /^[A-Z_]+=/.test(line)).map(line => { const i = line.indexOf('='); return [line.slice(0, i), line.slice(i + 1)] }))
const domain = env.STUDENT_EMAIL_DOMAIN
const mailpit = 'http://127.0.0.1:' + env.MAILPIT_PORT
async function csrf(request: APIRequestContext) { const response = await request.get('/api/auth/csrf/'); expect(response.status()).toBe(200); return (await response.json()).csrf_token as string }
async function write(request: APIRequestContext, path: string, data: object, key?: string) { return request.post(path, { data, headers: { 'X-CSRFToken': await csrf(request), ...(key ? { 'Idempotency-Key': key } : {}) } }) }
async function eventData(request: APIRequestContext) {
  const response = await request.get('/api/events/'); expect(response.status()).toBe(200)
  const events = (await response.json()).results as { event_id: string; title: string; voting_status: string; results_visibility: string }[]
  const event = events.find(e => e.title === 'Proyecto de consultoría DEMO')!
  expect(event).toBeTruthy()
  const projects = (await (await request.get(`/api/events/${event.event_id}/projects/`)).json()).results as { project_id: string; title: string }[]
  return { events, event, projects }
}
async function confirmEmail(page: Page, email: string) {
  let messageId = ''
  await expect.poll(async () => {
    const list = await (await page.request.get(mailpit + '/api/v1/messages?limit=100')).json()
    const match = list.messages.find((m: { To: { Address: string }[] }) => m.To.some(to => to.Address.toLowerCase() === email.toLowerCase()))
    messageId = match?.ID ?? ''; return !!messageId
  }, { timeout: 20_000 }).toBe(true)
  const message = await (await page.request.get(mailpit + '/api/v1/message/' + messageId)).json()
  const content = String(message.Text ?? '') + ' ' + String(message.HTML ?? '')
  const match = content.match(/https?:\/\/[^\s"'<>]+\/confirmar-inscripcion#[^\s"'<>]+/)
  expect(match).toBeTruthy()
  const link = new URL(match![0].replaceAll('&amp;', '&'))
  await page.goto(link.pathname + link.search + link.hash)
  await page.getByRole('button', { name: 'Confirmar mi cuenta', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Cuenta confirmada', exact: true })).toBeVisible()
}
async function registerStudent(page: Page, throughUI = false) {
  const email = 'qa-' + randomUUID().slice(0, 12) + '@' + domain
  const password = env.DEMO_STUDENT_PASSWORD
  if (throughUI) {
    await page.goto('/inscripcion')
    await page.getByLabel('Nombre completo', { exact: true }).fill('Estudiante ficticio QA')
    await page.locator('#register-email').fill(email)
    await page.locator('#register-course').selectOption({ label: 'Consultoría Informática' })
    await page.locator('#register-password').fill(password)
    await page.locator('#register-confirmation').fill(password)
    const registered = page.waitForResponse(r => r.url().endsWith('/api/auth/register/') && r.request().method() === 'POST')
    await page.getByRole('button', { name: 'Crear mi cuenta', exact: true }).click()
    expect((await registered).status()).toBe(201)
  } else {
    const options = await (await page.request.get('/api/auth/registration-options/')).json()
    const course = options.courses[0]
    const response = await write(page.request, '/api/auth/register/', { display_name: 'Estudiante ficticio QA', email, password, password_confirmation: password, academic_term_id: course.academic_term_id, career_id: course.career_id, course_id: course.course_id })
    expect(response.status()).toBe(201)
  }
  await confirmEmail(page, email)
  return { email, password }
}
async function browserLogin(page: Page, login: string, password: string) {
  await page.goto('/acceso')
  await page.getByLabel('Correo o identificador', { exact: true }).fill(login)
  await page.getByLabel('Contraseña', { exact: true }).fill(password)
  const response = page.waitForResponse(r => r.url().endsWith('/api/auth/login/') && r.request().method() === 'POST')
  await page.getByRole('button', { name: 'Ingresar', exact: true }).click()
  expect((await response).status()).toBe(200)
  await expect.poll(async () => (await (await page.request.get('/api/auth/session/')).json()).session_status).toBe('authenticated')
}
test.beforeEach(async ({ page }) => {
  page.on('dialog', dialog => dialog.accept())
  await page.route('**/*', route => { const u = new URL(route.request().url()); return ['localhost','127.0.0.1'].includes(u.hostname) || ['data:','blob:'].includes(u.protocol) ? route.continue() : route.abort() })
})
test('contenido real, galería, responsive y accesibilidad pública', async ({ page }) => {
  const { event, projects, events } = await eventData(page.request)
  const closed = events.find(e => e.title === 'Muestra académica finalizada DEMO')!
  const errors: string[] = []; page.on('pageerror', e => errors.push(e.message))
  const paths = ['/', '/catalogo', `/eventos/${event.event_id}/proyectos/${projects[0].project_id}`, '/acceso', '/inscripcion', '/conteo', `/eventos/${closed.event_id}/resultados`]
  const accessibility = []
  for (const path of paths) {
    await page.goto(path); await expect(page.locator('main h1').first()).toBeVisible()
    await expect.poll(() => page.locator('main').innerText()).not.toMatch(/^Cargando/)
    expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)).toBe(false)
    await page.evaluate(async () => { for (const image of document.images) image.loading = 'eager'; await Promise.all([...document.images].map(i => i.decode().catch(() => {}))) })
    await expect.poll(async () => page.locator('img').evaluateAll(async images => { await Promise.all(images.map(i => i.decode().catch(() => {}))); return images.filter(i => i.getBoundingClientRect().width && i.getAttribute('src') && (!i.complete || !i.naturalWidth)).map(i => i.getAttribute('src')) })).toEqual([])
    const result = await new AxeBuilder({ page }).analyze(); accessibility.push({ path, violations: result.violations })
  }
  await test.info().attach('accessibility', { body: JSON.stringify(accessibility), contentType: 'application/json' })
  expect(accessibility.flatMap(entry => entry.violations).filter(v => v.impact === 'critical' || v.impact === 'serious')).toEqual([])
  await page.goto(`/eventos/${event.event_id}/proyectos/${projects[0].project_id}`)
  await page.getByRole('button', { name: /Ampliar imagen 1/ }).click()
  await expect(page.getByRole('dialog')).toBeVisible(); await page.keyboard.press('Escape'); await expect(page.getByRole('dialog')).not.toBeVisible()
  expect(errors).toEqual([])
})
test('inscripción, confirmación de correo y papeleta real sin votos duplicados', async ({ page }) => {
  const person = await registerStudent(page, true); await browserLogin(page, person.email, person.password)
  const { event } = await eventData(page.request)
  const ballot = await (await page.request.get(`/api/events/${event.event_id}/ballot/`)).json()
  await page.goto(`/eventos/${event.event_id}/votar`)
  await expect(page.getByRole('heading', { name: 'Elige tus proyectos', exact: true })).toBeVisible()
  const choices: Record<string,string> = {}
  for (const category of ballot.categories) { choices[category.key] = category.projects[0].project_id; await page.locator('#ballot-' + category.key).selectOption(category.projects[0].project_id) }
  let key = ''; page.on('request', r => { if (r.url().endsWith('/ballot/votes/') && r.method() === 'POST') key = r.headers()['idempotency-key'] ?? '' })
  await page.getByRole('button', { name: 'Votar en conjunto', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Resumen de tu votación', exact: true })).toBeVisible()
  expect(key).toBeTruthy()
  const repeat = await write(page.request, `/api/events/${event.event_id}/ballot/votes/`, choices, key); expect(repeat.status()).toBe(200)
  const changed = { ...choices }; const first = ballot.categories[0]; changed[first.key] = first.projects[1].project_id
  const duplicate = await write(page.request, `/api/events/${event.event_id}/ballot/votes/`, changed, randomUUID()); expect(duplicate.status()).toBe(409); expect((await duplicate.json()).error.code).toBe('ALREADY_VOTED')
  await page.reload(); await expect(page.getByRole('heading', { name: 'Resumen de tu votación', exact: true })).toBeVisible()
  const stored = await (await page.request.get(`/api/events/${event.event_id}/ballot/`)).json(); expect(stored.categories.every((c: {vote: object | null}) => c.vote !== null)).toBe(true)
})
test('concurrencia HTTP, permisos y privacidad de resultados', async ({ page }) => {
  const person = await registerStudent(page)
  const login = await write(page.request, '/api/auth/login/', { login: person.email, password: person.password }); expect(login.status()).toBe(200)
  const { event, projects, events } = await eventData(page.request)
  const token = await csrf(page.request)
  const responses = await Promise.all(projects.slice(0,2).map(project => page.request.post(`/api/events/${event.event_id}/votes/`, { data: { project_id: project.project_id }, headers: { 'X-CSRFToken': token, 'Idempotency-Key': randomUUID() } })))
  expect(responses.map(r => r.status()).sort()).toEqual([201,409])
  const participation = await (await page.request.get(`/api/events/${event.event_id}/participation/`)).json(); expect(participation.has_voted).toBe(true)
  const privateEvent = events.find(e => e.title === 'Proyecto de especialidad III DEMO')!
  expect((await page.request.get(`/api/events/${privateEvent.event_id}/results/`)).status()).toBe(403)
  expect((await page.request.get('/api/gestion-invitados/')).status()).toBe(403)
  const published = await page.request.get(`/api/events/${event.event_id}/results/`); expect(published.status()).toBe(200); expect(await published.text()).not.toContain(person.email)
})
test('administración original, auditoría y gestión', async ({ page }) => {
  await browserLogin(page, env.DEMO_ADMIN_EMAIL, env.DEMO_ADMIN_PASSWORD)
  for (const path of ['/auditoria','/gestion-invitados','/gestion-votacion']) { await page.goto(path); await expect(page.locator('main h1').first()).toBeVisible(); expect(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1)).toBe(false) }
  await page.goto('/admin/'); if (await page.locator('#id_username').count()) { await page.locator('#id_username').fill(env.DEMO_ADMIN_EMAIL); await page.locator('#id_password').fill(env.DEMO_ADMIN_PASSWORD); await page.locator('input[type=submit]').click() }
  await expect(page.getByRole('link', { name: 'Eventos', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Proyectos', exact: true })).toBeVisible()
})
