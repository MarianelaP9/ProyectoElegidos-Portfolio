import { useState, useRef } from 'react';

const API_BASE_URL = '/api/events'; 

interface Props {
    eventId: string;
    projectId: string;
    projectTitle: string;
    projectSummary: string;
    csrfToken: string; 
}

type EstadoVoto = 'inactivo' | 'confirmando' | 'procesando' | 'exito' | 'error';

export default function ComponenteVotacion({ eventId, projectId, projectTitle, projectSummary, csrfToken }: Props) {
    const [estado, setEstado] = useState<EstadoVoto>('inactivo');
    const [mensajeError, setMensajeError] = useState<string>('');
    
    const idempotencyKey = useRef(crypto.randomUUID());

    const iniciarVotacion = () => {
        setEstado('confirmando');
        setMensajeError('');
    };

    const cancelarVotacion = () => {
        setEstado('inactivo');
    };

    const verificarEstadoIncierto = async () => {
        try {
            const res = await fetch(`${API_BASE_URL}/${eventId}/participation/`);
            if (!res.ok) throw new Error('Error al verificar participación');
            
            const data = await res.json();
            if (data.has_voted) {
                setEstado('exito');
            } else {
                setEstado('error');
                setMensajeError('Hubo un problema de red y el voto no se recibió. Por favor, intenta de nuevo.');
            }
        } catch {
         setEstado('error');
         setMensajeError('No pudimos verificar el estado de tu voto por un problema de conexión.');
        }
    };

    const confirmarVoto = async () => {
        setEstado('procesando');
        setMensajeError('');

        try {
            const res = await fetch(`${API_BASE_URL}/${eventId}/votes/`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken,
                    'Idempotency-Key': idempotencyKey.current
                },
                body: JSON.stringify({ project_id: projectId })
            });

            if (res.status === 200 || res.status === 201) {
                setEstado('exito');
                return;
            }

            const errorData = await res.json();
            const errorCode = errorData?.error?.code;

            setEstado('error');
            switch (errorCode) {
                case 'ALREADY_VOTED':
                    setMensajeError('Ya has registrado un voto para este evento.');
                    break;
                case 'NOT_ENABLED':
                    setMensajeError('Tu cuenta aún no está validada para votar. Contacta al equipo administrador.');
                    break;
                case 'PROFILE_REQUIRED':
                    setMensajeError('Debes confirmar tu perfil académico (carrera y ramo) antes de votar.');
                    break;
                case 'EVENT_CLOSED':
                    setMensajeError('La ventana de votación para este evento ha cerrado.');
                    break;
                case 'PROJECT_NOT_ELIGIBLE':
                    setMensajeError('Este proyecto no es elegible para recibir votos.');
                    break;
                case 'IDEMPOTENCY_CONFLICT':
                    setMensajeError('Esta solicitud ya fue procesada para otro proyecto. Refresca la página.');
                    break;
                default:
                    await verificarEstadoIncierto();
                    break;
            }
        } catch {
             await verificarEstadoIncierto();
        }   
    };

    if (estado === 'exito') {
        return (
            <div className="alert alert-success">
                <h5 className="alert-heading">¡Voto registrado!</h5>
                <p className="mb-0">Tu voto por <strong>{projectTitle}</strong> se ha guardado correctamente.</p>
            </div>
        );
    }

    return (
        <div className="card mt-3">
            <div className="card-body">
                {estado === 'inactivo' && (
                    <button className="btn btn-primary" onClick={iniciarVotacion}>
                        Votar por este proyecto
                    </button>
                )}

                {(estado === 'confirmando' || estado === 'procesando' || estado === 'error') && (
                    <div className="border p-3 rounded bg-light">
                        <h5>Confirmar Voto</h5>
                        <p>Estás a punto de votar por el proyecto:</p>
                        <blockquote className="blockquote border-start border-3 border-primary ps-3">
                            <p className="mb-1"><strong>{projectTitle}</strong></p>
                            <footer className="blockquote-footer mt-1">{projectSummary}</footer>
                        </blockquote>
                        <p className="text-muted small">Esta acción no se puede deshacer ni modificar posteriormente.</p>

                        {estado === 'error' && (
                            <div className="alert alert-danger py-2">{mensajeError}</div>
                        )}

                        <div className="d-flex gap-2 mt-3">
                            <button 
                                className="btn btn-success" 
                                onClick={confirmarVoto} 
                                disabled={estado === 'procesando'}
                            >
                                {estado === 'procesando' ? 'Registrando...' : 'Sí, confirmar voto'}
                            </button>
                            <button 
                                className="btn btn-outline-secondary" 
                                onClick={cancelarVotacion} 
                                disabled={estado === 'procesando'}
                            >
                                Cancelar
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}