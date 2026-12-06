import { STUDENT_EMAIL_DOMAIN } from '../../academic/portfolioIdentity'
import { Link } from 'react-router-dom'
import { HomeIcon } from './HomeIcon'
import './ParticipationGuide.css'

const studentSteps = [
  { title: 'Inscríbete con tu correo institucional', text: <>Completa tus datos en “Inscripción estudiante”. Usa tu correo <strong>@{STUDENT_EMAIL_DOMAIN}</strong> y elige una contraseña.</> },
  { title: 'Confirma tu cuenta', text: <>Recibirás una invitación con un enlace para activar tu cuenta. Ábrelo y confirma dentro de <strong>30 minutos</strong>. Revisa también la carpeta de spam.</> },
  { title: 'Conoce los proyectos', text: <>Ingresa con tu correo y la contraseña que elegiste. Explora las propuestas y visita sus stands para conocerlas mejor.</> },
  { title: 'Elige tus favoritos', text: <>Durante la votación, elige un proyecto por cada convocatoria de la muestra. Revisa tus elecciones antes de confirmar.</> },
]

const guestSteps = [
  { title: 'Recibe tu invitación', text: <>La organización registrará tu participación y enviará tus datos de acceso al correo que proporcionaste. No necesitas completar la inscripción de estudiantes.</> },
  { title: 'Accede a la plataforma', text: <>Abre el enlace de la invitación e ingresa con el correo y la contraseña temporal recibidos. La contraseña vence <strong>una hora después del envío</strong>.</> },
  { title: 'Descubre las propuestas', text: <>Explora los proyectos y conversa con sus equipos en los stands antes de elegir.</> },
  { title: 'Participa en la votación', text: <>Cuando la votación esté abierta, elige un proyecto por cada convocatoria de la muestra. Revisa tu selección y confirma tu participación.</> },
]

export function ParticipationGuide() {
  return <section className="pe-guide" id="como-participar" aria-labelledby="pe-guide-title">
    <header className="pe-guide-heading">
      <p className="pe-guide-eyebrow">TU RECORRIDO EN LA MUESTRA</p>
      <h2 id="pe-guide-title">¿Cómo participar?</h2>
      <p>Conoce los proyectos y sé parte de la elección. Encuentra tu forma de acceso y sigue estos pasos para participar.</p>
    </header>
    <div className="pe-guide-grid">
      <article className="pe-guide-card" aria-labelledby="pe-guide-students">
        <header className="pe-guide-card-heading">
          <span className="pe-guide-icon"><HomeIcon name="acceso" size={24} /></span>
          <div><p className="pe-guide-label">INSCRIPCIÓN INSTITUCIONAL</p><h3 id="pe-guide-students">Para estudiantes</h3></div>
        </header>
        <ol className="pe-guide-steps">
          {studentSteps.map((step, index) => <li key={step.title}>
            <span className="pe-guide-step-number" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
            <div><h4>{step.title}</h4><p>{step.text}</p></div>
          </li>)}
        </ol>
        <aside className="pe-guide-help" aria-label="Ayuda para estudiantes">
          <HomeIcon name="reloj" size={19} />
          <div><h4>¿Venció tu enlace?</h4><p>Después de inscribirte verás el botón “Reenviar correo”, que se habilita a los 5 minutos de cada envío. Si cerraste esa pantalla, vuelve a inscribirte con el mismo correo. Conserva la contraseña de tu primera inscripción.</p></div>
        </aside>
        <Link className="pe-guide-button" to="/inscripcion">Inscribirme como estudiante <HomeIcon name="flecha" size={18} /></Link>
      </article>
      <article className="pe-guide-card pe-guide-card-guests" aria-labelledby="pe-guide-guests">
        <header className="pe-guide-card-heading">
          <span className="pe-guide-icon"><HomeIcon name="invitados" size={24} /></span>
          <div><p className="pe-guide-label">ACCESO POR INVITACIÓN</p><h3 id="pe-guide-guests">Para invitados</h3></div>
        </header>
        <ol className="pe-guide-steps">
          {guestSteps.map((step, index) => <li key={step.title}>
            <span className="pe-guide-step-number" aria-hidden="true">{String(index + 1).padStart(2, '0')}</span>
            <div><h4>{step.title}</h4><p>{step.text}</p></div>
          </li>)}
        </ol>
        <aside className="pe-guide-help" aria-label="Ayuda para invitados">
          <HomeIcon name="info" size={19} />
          <div><h4>¿Necesitas tu invitación?</h4><p>Si no la recibiste o venció tu contraseña, revisa la carpeta de spam y contacta a la organización para solicitar un nuevo envío.</p></div>
        </aside>
        <Link className="pe-guide-button" to="/acceso">Acceder con mi invitación <HomeIcon name="flecha" size={18} /></Link>
      </article>
    </div>
    <div className="pe-guide-reminder">
      <span className="pe-guide-reminder-icon"><HomeIcon name="votacion" size={23} /></span>
      <div><h3>Tu elección cuenta</h3><p>Puedes registrar una elección por categoría durante la votación. Antes de confirmar, revisa tu selección: <strong>los votos registrados no se pueden cambiar</strong>.</p></div>
    </div>
  </section>
}
